"""
智能RAG处理模块
根据向量召回后的数据长度智能选择处理策略，而不是基于用户输入长度
"""
from typing import List, Tuple, Dict, Any, Optional, Callable
from langchain_core.documents import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.chains.summarize import load_summarize_chain
from sentence_transformers import CrossEncoder
import time
from langchain.tools import StructuredTool
from pydantic import BaseModel, Field
from .llm.llm import get_llm
from .storage.vectorstore import get_qdrant_vectorstore_bge
# from . import search_tool  # 需实现search_tool.py并提供search_tool.run

# 长文本处理阈值（字符数）
LONG_TEXT_THRESHOLD = 2000

# 通用文本分割器
text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
    length_function=len,
    separators=["\n\n", "\n", "。", "！", "？", " ", ""]
)

def _is_valid_content(x: Optional[str]) -> bool:
    return isinstance(x, str) and len(x) > 0

def get_retrieved_content_length(docs: List[Document]) -> int:
    """
    计算召回文档的总长度
    :param docs: 召回的文档列表
    :return: 总字符数
    """
    return sum(len(doc.page_content) for doc in docs if _is_valid_content(getattr(doc, "page_content", None)))

def should_use_long_text_processing(docs: List[Document], user_prompt: str) -> bool:
    """
    根据召回内容+用户原始prompt长度判断是否需要长文本处理
    :param docs: 召回的文档列表
    :param user_prompt: 用户原始输入
    :return: 是否需要长文本处理
    """
    total_length = get_retrieved_content_length(docs) + len(user_prompt)
    return total_length > LONG_TEXT_THRESHOLD

def smart_rag_local(query: str, top_k: int = 10) -> str:
    """
    原智能本地RAG处理（本地LLM + BGE + Qdrant）
    """
    return smart_rag_local_with_memory(query, memory_context=None, top_k=top_k)

def smart_rag_local_with_memory(query: str, memory_context: Optional[str], top_k: int = 10) -> str:
    """
    带长期记忆上下文的智能本地RAG处理。
    :param query: 用户查询
    :param memory_context: 来自长期记忆的上下文文本（可为空）
    :param top_k: 召回文档数量
    :return: 处理结果
    """
    # 1. 向量召回
    local_vectorstore_bge = get_qdrant_vectorstore_bge()
    results = local_vectorstore_bge.similarity_search_with_score(query, k=top_k)

    # 1.1 过滤掉无效内容的文档
    results = [(doc, score) for doc, score in results if _is_valid_content(getattr(doc, "page_content", None))]
    
    # 2. 过滤低分文档（降低阈值，避免过度过滤）
    filtered = [(doc, score) for doc, score in results if score > 0.5]
    if not filtered:
        filtered = results
    
    # 3. 如果连原始结果都没有（数据库为空），则需要基于query和记忆生成回答
    if not results:  # 修复：应该检查原始results，而不是filtered
        # 即使没有文档，也应该通过LLM处理query和记忆
        base_parts: List[str] = []
        if memory_context:
            base_parts.append(f"[长期记忆]\n{memory_context}")
        base_parts.append(f"用户问题：{query}")
        
        # 构造一个基本的提示，让LLM基于记忆和常识回答
        fallback_prompt = "\n\n".join(base_parts) + "\n\n请基于以上信息回答用户问题。如果没有相关信息，请基于你的知识给出有帮助的回答。"
        
        # 使用LLM处理而不是直接返回
        from .llm import llm
        try:
            response = llm.invoke(fallback_prompt)
            return response if isinstance(response, str) else str(response)
        except Exception as e:
            # 如果LLM调用失败，才返回基本信息
            return f"抱歉，我无法找到相关信息来回答您的问题：{query}。请尝试重新表述或提供更多上下文。"

    top_docs = rerank_documents_with_discriminator(filtered, query, min(top_k, len(filtered)))

    # 3.1 合成最终文档列表，并将长期记忆作为一条“文档”插入
    docs = [doc for doc, _ in top_docs if _is_valid_content(getattr(doc, "page_content", None))]
    if memory_context:
        memory_doc = Document(page_content=f"[长期记忆]\n{memory_context}", metadata={"source": "long_memory"})
        docs = [memory_doc] + docs

    # 4. 根据召回内容长度决定处理策略
    if should_use_long_text_processing(docs, query):
        return process_long_document_local(docs, query, memory_context=memory_context)
    else:
        return process_standard_rag_local_optimized(query, docs, memory_context=memory_context)


def process_standard_rag_local_optimized(query: str, docs: List[Document], memory_context: Optional[str] = None) -> str:
    """
    优化的标准本地RAG处理（避免重复向量召回），并支持长期记忆前置。
    :param query: 用户查询
    :param docs: 已经召回的文档
    :param memory_context: 长期记忆（可选）
    :return: 处理结果
    """
    # 直接使用已召回的文档，避免重复向量检索
    from langchain.chains import LLMChain
    from langchain.prompts import PromptTemplate
    
    # 构建上下文（跳过无效内容）
    context_parts: List[str] = []
    if memory_context:
        context_parts.append(f"[长期记忆]\n{memory_context}")
    context_parts.extend([
        doc.page_content for doc in docs
        if _is_valid_content(getattr(doc, "page_content", None))
    ])
    context = "\n\n".join(context_parts) or query
    
    # 创建问答提示模板
    qa_template = """
基于以下上下文信息回答问题。如果上下文中没有相关信息，请说明无法从提供的信息中找到答案。

上下文信息：
{context}

问题：{question}

回答：
"""
    
    qa_prompt = PromptTemplate(
        input_variables=["context", "question"],
        template=qa_template
    )
    
    # 创建LLM链
    llm = get_llm()
    qa_chain = LLMChain(llm=llm, prompt=qa_prompt)

    # 执行问答
    result = qa_chain.run({"context": context, "question": query})
    return result


def process_long_document_local(docs: List[Document], query: str, memory_context: Optional[str] = None) -> str:
    """
    本地长文档处理，支持长期记忆拼接
    :param docs: 召回的文档
    :param query: 用户查询
    :param memory_context: 长期记忆（可选）
    :return: 处理结果
    """
    # 1. 拼接文档内容（把长期记忆放在前面，跳过无效内容）
    parts: List[str] = []
    if memory_context:
        parts.append(f"[长期记忆]\n{memory_context}")
    parts.extend([
        doc.page_content for doc in docs
        if _is_valid_content(getattr(doc, "page_content", None))
    ])
    combined_text = "\n\n".join(parts)
    if not combined_text:
        combined_text = query

    # 2. 判断策略（根据metadata）
    strategies = [doc.metadata.get("strategy", "map_reduce") for doc in docs]
    if strategies and all(s == "refine" for s in strategies):
        chosen_strategy = "refine"
    else:
        chosen_strategy = "map_reduce"

    # 3. 切分文本
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
        separators=["\n\n", "\n", ".", "。", ",", "，", " "]
    )
    chunked_docs = text_splitter.create_documents([combined_text])

    # 4. 构建摘要链
    chain = load_summarize_chain(
        get_llm(),
        chain_type=chosen_strategy,
        verbose=True
    )
    # 5. 执行摘要
    summary = chain.run(chunked_docs)
    return summary


def rerank_documents_with_discriminator(
        filtered_docs: List[Tuple[Document, float]],
        query: str, top_k: int) \
        -> List[Tuple[Document, float]]:
    """
    使用判别式模型对初步召回的文档重新排序
    返回 top_k 个最相关的 (Document, float) 元组
    """
    if not filtered_docs:
        return []
    judge_model = CrossEncoder("BAAI/bge-reranker-base")
    # 组装成 (query, doc) 对（跳过无效内容）
    pairs = [
        (query, doc.page_content)
        for doc, _ in filtered_docs
        if _is_valid_content(getattr(doc, "page_content", None))
    ]
    if not pairs:
        return []
    scores = judge_model.predict(pairs)
    # 因为过滤了部分文档，需要重新对应分数
    valid_docs = [doc for doc, _ in filtered_docs if _is_valid_content(getattr(doc, "page_content", None))]
    doc_score_pairs = list(zip([(d, 0.0) for d in valid_docs], scores))
    # 排序并返回 top_k
    doc_score_pairs.sort(key=lambda x: x[1], reverse=True)
    return [(doc, float(score)) for ((doc, _), score) in doc_score_pairs[:top_k]]

# =============== Agent 工具工厂（用于 /agent 接口复用） ===============

class QdrantDocsInput(BaseModel):
    query: str = Field(..., description="用户的问题或查询")

class InternetSearchInput(BaseModel):
    query: str = Field(..., description="需要联网检索的信息")


def build_agent_tools(long_memory_provider: Callable[[str, str, int], str], *, user_id: str) -> List[StructuredTool]:
    """
    构建 Agent 可用的工具列表。
    - long_memory_provider: 一个函数，签名为 (user_id, query, top_k) -> memory_block 文本
      由上层注入，以避免该模块直接依赖具体的记忆实现。
    返回：可直接传给 initialize_agent 的 Tool 列表。
    """
    def tool_qdrant_docs(query: str) -> str:
        # 通过闭包捕获 user_id，避免模型在工具输入里显式提供 user_id
        memory_block = long_memory_provider(user_id, query, 5)
        return smart_rag_local_with_memory(query, memory_context=memory_block)

    def tool_internet_search(query: str) -> str:
        return "[占位] 当前未实现联网搜索，请改用企业知识库查询。"

    return [
        StructuredTool.from_function(
            name="qdrant-docs",
            func=tool_qdrant_docs,
            description=(
                "查询企业知识库并基于结果回答用户问题。适用于需要企业内部知识、规章制度、技术文档的场景。"
            ),
            args_schema=QdrantDocsInput,
        ),
        StructuredTool.from_function(
            name="internet-search",
            func=tool_internet_search,
            description=(
                "当用户的问题需要联网实时信息时使用；当前为占位实现，会提示未实现。"
            ),
            args_schema=InternetSearchInput,
        ),
    ]

# 旧的静态 TOOLS / local_tools 已移除，请使用 build_agent_tools() 工厂按需生成。 