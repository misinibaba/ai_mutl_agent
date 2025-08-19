from sentence_transformers import SentenceTransformer, CrossEncoder
from langchain.text_splitter import RecursiveCharacterTextSplitter
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct, VectorParams, Distance
import uuid
import os
from langchain_core.documents import Document

from muti_agent.core.storage import BGE_QDRANT_COLLECTION

# 初始化 embedding 模型（中文主，英文也支持）
embedding_model = SentenceTransformer("BAAI/bge-small-zh-v1.5")

# 初始化结构判定轻量级 cross-encoder 模型
structure_model = CrossEncoder("BAAI/bge-reranker-base")

# 初始化 Qdrant 客户端（使用内存模式，不需要外部服务器）
qdrant = QdrantClient("http://localhost:6333")

def detect_structure_with_model(text: str, threshold=0.7) -> str:
    # 拼接前后文本片段避免过长
    # 前段通常是标题/目录/开头部分，后段可能是总结/关键术语，拼起来更具"全貌性"
    # 如果只用前段，可能有些文档"开头结构清晰但后面散乱"，容易误判成 refine；拼接后更能体现整体结构
    if len(text) > 1024:
        sample_text = text[:512] + " ... " + text[-512:]
    else:
        sample_text = text

    # 构造两条候选语句，供判别
    candidates = [
        (sample_text, "这份文档结构清晰，适合用refine策略。"),
        (sample_text, "这份文档结构松散，更适合map_reduce策略。")
    ]

    scores = structure_model.predict(candidates)  # 得分列表，越高越匹配

    score_diff = scores[0] - scores[1]
    if score_diff > threshold:
        return "refine"
    else:
        return "map_reduce"

def chunk_document(text: str, strategy: str):
    # 根据判定的策略调整 chunk 大小和重叠
    if strategy == "refine":
        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=50)
    else:
        splitter = RecursiveCharacterTextSplitter(chunk_size=300, chunk_overlap=100)

    chunks = splitter.split_text(text)
    return [
        {
            "content": chunk,
            "metadata": {
                "chunk_id": str(uuid.uuid4()), # 唯一标识每个 chunk，便于 debug、追踪、日志记录，防止重复写入冲突
                "strategy": strategy, # 记录该 chunk 属于哪种结构策略（refine 或 map_reduce），供 query 阶段判断处理方式
                "source": "manual_doc" # 记录数据来源类型（manual_doc、web_crawl、api_sync），方便未来调试/过滤使用
            }
        } for chunk in chunks
    ]

def ingest(doc_id: str, raw_text: str):
    qdrant.delete_collection(BGE_QDRANT_COLLECTION)
    # 确保集合存在
    try:
        qdrant.get_collection(BGE_QDRANT_COLLECTION)
    except:
        # 如果集合不存在，创建它
        qdrant.create_collection(
            collection_name=BGE_QDRANT_COLLECTION,
            vectors_config=VectorParams(
                size=512,  # BAAI/bge-small-zh-v1.5 的向量维度是 512
                distance=Distance.COSINE
            )
        )

    strategy = detect_structure_with_model(raw_text)
    print(f"[Ingest] 判定策略为: {strategy}")

    chunks = chunk_document(raw_text, strategy)

    points = []
    for i, chunk in enumerate(chunks):
        vector = embedding_model.encode(chunk["content"]).tolist()
        
        # 使用 LangChain 标准格式：page_content + metadata
        metadata = {
            "chunk_id": chunk["metadata"]["chunk_id"],
            "strategy": chunk["metadata"]["strategy"],
            "source": chunk["metadata"]["source"],
            "doc_id": doc_id,
            "index": i
        }
        
        # 直接使用 LangChain 期望的字段名
        points.append(PointStruct(
            id=str(uuid.uuid4()), 
            vector=vector, 
            payload={
                "page_content": chunk["content"],  # LangChain 标准字段
                "metadata": metadata  # 元数据作为嵌套字段
            }
        ))

    # upsert 写入 Qdrant，collection名自定义
    qdrant.upsert(collection_name=BGE_QDRANT_COLLECTION, points=points)
    print(f"[Ingest] 成功写入 {len(points)} 个chunk到Qdrant。")

def query_pipeline(query: str):
    query_vec = embedding_model.encode(query).tolist()

    # 召回 top 20 chunks
    results = qdrant.search(collection_name=BGE_QDRANT_COLLECTION, query_vector=query_vec, limit=20)

    # 简单 rerank：用余弦相似度排序
    from sentence_transformers.util import cos_sim
    reranked = sorted(results, key=lambda x: float(cos_sim([query_vec], [x.vector])[0][0]), reverse=True)
    top_k = reranked[:5]

    # 判断是否所有chunk都是refine
    strategies = [pt.payload.get("strategy", "map_reduce") for pt in top_k]
    if all(s == "refine" for s in strategies):
        # refine chain：整合上下文一次回答
        context = "\n---\n".join([pt.payload.get("page_content", pt.payload.get("content", "")) for pt in top_k])
        prompt = f"请基于以下内容进行整合回答：\n{context}\n\n问题：{query}"
    else:
        # map_reduce chain：分段回答后再汇总
        from muti_agent.core.llm import get_llm

        sub_answers = []
        for pt in top_k:
            chunk_text = pt.payload.get("page_content", pt.payload.get("content", ""))
            sub_prompt = f"根据以下内容回答问题：\n{chunk_text}\n\n问题：{query}"
            llm = get_llm()
            sub_ans = llm.invoke(sub_prompt).content
            sub_answers.append(sub_ans)

        prompt = "请根据以下回答总结一个完整答案：\n" + "\n".join(sub_answers) + f"\n\n问题：{query}"

    # 最终调用 llm 生成答案
    from muti_agent.core.llm import get_llm
    llm = get_llm()
    answer = llm.invoke(prompt).content
    return answer

if __name__ == "__main__":
    # 测试示例，中文为主，有英文
    # 获取项目根目录
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    doc_path = os.path.join(project_root, "docs", "qdrant_doc")
    
    with open(doc_path, "r", encoding="utf-8") as f:
        doc_text = f.read()

    # 先导入数据
    ingest("policy_doc_01", doc_text)

    # query = "如何申请病假？"
    # print("用户问题:", query)
    # response = query_pipeline(query)
    # print("AI 答案:", response)


# 文档结构分析（简单启发式）
def detect_structure(text: str) -> str:
    if text.count("\n") > len(text) / 100:  # 段落密集
        return "refine"
    return "map_reduce"