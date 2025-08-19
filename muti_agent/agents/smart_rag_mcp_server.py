"""
智能RAG Sub-Agent MCP服务器

这是一个MCP (Model Context Protocol) 服务器实现，作为Sub-Agent为Lead Agent提供RAG功能。
主要功能：
1. 企业知识库查询（qdrant-docs工具）
2. 联网搜索（internet-search工具，当前为占位实现）

重要说明：
- 使用FastMCP框架简化MCP服务器开发
- 通过stdio与Lead Agent进行JSON-RPC通信
- 为了避免输出污染MCP协议，严格控制所有日志和标准输出
"""

import asyncio
import os
import sys
import logging
from contextlib import contextmanager
from typing import List

from mcp.server import FastMCP
from mcp.types import TextContent


# ==================== 环境配置 ====================
# 在任何其他导入之前设置环境变量，防止第三方库输出启动信息
# 这些输出会污染MCP的stdio协议，导致通信失败

os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")           # 禁用CUDA，避免GPU相关输出
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")    # Transformers库只输出错误
os.environ.setdefault("BITSANDBYTES_NOWELCOME", "1")        # 禁用BitsAndBytes欢迎信息
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")    # 禁用Tokenizers并行警告
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")      # 禁用HuggingFace遥测

# ==================== 日志配置 ====================
# 将所有日志级别设置为CRITICAL，只记录最严重的错误
# 这是为了防止日志输出干扰MCP的JSON-Line协议

logging.getLogger().setLevel(logging.CRITICAL)              # 根日志器
logging.getLogger("mcp").setLevel(logging.CRITICAL)         # MCP框架日志
for logger_name in logging.Logger.manager.loggerDict:       # 所有其他日志器
    logging.getLogger(logger_name).setLevel(logging.CRITICAL)

# 注意：为了避免导入时的输出污染MCP协议，我们重定向stderr
sys.stderr = open(os.devnull, "w")


# ==================== 辅助函数 ====================

@contextmanager
def suppress_stdout():
    """
    临时抑制stdout输出的上下文管理器
    
    在某些情况下，我们可能需要临时导入会产生输出的库，
    这个上下文管理器可以确保这些输出不会污染MCP协议。
    """
    saved_stdout = sys.stdout
    try:
        sys.stdout = open(os.devnull, "w")
        yield
    finally:
        try:
            sys.stdout.close()
        except Exception:
            pass
        sys.stdout = saved_stdout


# ==================== MCP服务器初始化 ====================

# 创建FastMCP服务器实例，这是我们Sub-Agent的核心

# ==================== 性能优化：模型缓存 ====================
# 缓存模型实例，避免每次重新加载，大幅提升性能

_cached_memory = None
_cached_llm = None

def get_cached_memory():
    """获取缓存的记忆管理器"""
    global _cached_memory
    if _cached_memory is None:
        with suppress_stdout():
            from muti_agent.core.memory import QdrantConversationMemory
        _cached_memory = QdrantConversationMemory()
    return _cached_memory

def get_cached_vectorstore():
    """获取缓存的向量存储"""
    global _cached_vectorstore
    if '_cached_vectorstore' not in globals():
        with suppress_stdout():
            from muti_agent.core.storage import get_qdrant_vectorstore_bge
        globals()['_cached_vectorstore'] = get_qdrant_vectorstore_bge()
    return globals()['_cached_vectorstore']

mcp = FastMCP(name="smart-rag-subagent")

# 长期记忆对象，延迟初始化以避免启动时的依赖问题
# 当前暂时不使用，等后续恢复完整RAG功能时启用
long_memory = None  # type: ignore[assignment]


# ==================== 工具定义 ====================

@mcp.tool(name="qdrant-docs", description="查询企业知识库并基于结果回答用户问题；会自动注入该用户的长期记忆。")
async def qdrant_docs_tool(query: str, user_id: str = "anonymous", top_k: int = 5) -> List[TextContent]:
    """
    企业知识库查询工具
    
    这是RAG Sub-Agent的核心功能，用于：
    1. 根据用户查询在Qdrant向量数据库中检索相关文档
    2. 结合用户的长期记忆上下文
    3. 生成智能回答
    
    Args:
        query: 用户查询文本
        user_id: 用户标识，用于获取个性化的长期记忆
        top_k: 检索的文档数量
        
    Returns:
        包含回答文本的TextContent列表
        
    实现说明：
    - 使用suppress_stdout()避免导入时的输出污染MCP协议
    - 延迟导入避免启动时的依赖问题
    - 完整的RAG流程：记忆检索 → 向量召回 → 智能处理 → 生成回答
    """
    try:
        # 使用上下文管理器抑制导入时的输出，防止污染MCP协议
        with suppress_stdout():
            # 延迟导入，避免启动时的依赖问题
            from muti_agent.core.memory import QdrantConversationMemory
            from muti_agent.core import smart_rag_local_with_memory
        
        # 步骤1: 初始化长期记忆管理器
        # 如果Qdrant服务未启动，会在这里失败并返回错误信息
        try:
            memory = get_cached_memory()  # 使用缓存的记忆管理器
        except Exception as e:
            return [TextContent(
                type="text", 
                text=f"❌ 长期记忆服务连接失败，请确保Qdrant服务正在运行。错误: {str(e)}"
            )]
        
        # 步骤2: 构建用户的长期记忆上下文
        # 这会从Qdrant中检索与当前查询相关的历史对话记录
        try:
            memory_context = memory.build_context_block(user_id, query, top_k)
        except Exception as e:
            # 如果记忆检索失败，继续处理但不包含记忆上下文
            memory_context = None
            # 可以记录日志，但不影响主要功能
        
        # 步骤3: 执行完整的RAG处理
        # 这包括：向量召回、文档重排序、长短文本智能处理、LLM生成
        try:
            # 注意：不能使用print输出，会污染MCP协议的JSON通信
            result = smart_rag_local_with_memory(query, memory_context, top_k)
        except Exception as e:
            import traceback
            error_detail = traceback.format_exc()
            # 将错误信息写入stderr（已重定向到/dev/null）而不是stdout
            import sys
            sys.stderr.write(f"[ERROR] RAG处理失败: {str(e)}\n")
            sys.stderr.write(f"[ERROR] 详细错误: {error_detail}\n")
            sys.stderr.flush()
            return [TextContent(
                type="text", 
                text=f"❌ RAG处理失败，请检查向量数据库和模型服务。错误: {str(e)}"
            )]
        
        # 步骤4: 将结果保存到长期记忆（可选）
        # 这样下次查询时可以参考这次的对话
        try:
            if memory is not None:  # 只有在记忆服务正常时才保存
                # 保存用户查询
                memory.store(user_id, "user", query, importance=0.8)
                # 保存AI回答
                memory.store(user_id, "assistant", result, importance=0.7)
        except Exception:
            # 保存失败不影响结果返回，只是无法记忆这次对话
            pass
        
        # 返回处理结果
        return [TextContent(type="text", text=result)]
        
    except Exception as e:
        # 捕获所有未预期的错误，确保工具调用不会崩溃
        import traceback
        error_msg = f"❌ RAG工具执行出现未预期错误: {str(e)}\n详细信息: {traceback.format_exc()}"
        return [TextContent(type="text", text=error_msg)]


@mcp.tool(name="internet-search", description="占位工具：联网搜索当前未实现，调用该工具会返回提示。")
async def internet_search_tool(query: str) -> List[TextContent]:
    """
    联网搜索工具（占位实现）
    
    这个工具用于处理需要实时信息的查询，当企业知识库无法满足需求时使用。
    
    Args:
        query: 搜索查询文本
        
    Returns:
        包含搜索结果或提示信息的TextContent列表
        
    注意：当前为占位实现，未来可以集成：
    - Google搜索API
    - Bing搜索API
    - 其他搜索引擎或实时信息源
    """
    return [TextContent(type="text", text="[占位] 当前未实现联网搜索，请改用企业知识库查询。")]


# ==================== 服务器启动 ====================

def main() -> None:
    """
    启动MCP服务器
    
    使用stdio模式运行，这意味着：
    1. 通过stdin接收Lead Agent的JSON-RPC请求
    2. 通过stdout发送响应
    3. stderr用于错误日志（已被重定向或抑制）
    
    这个函数会阻塞运行，直到stdin关闭或收到终止信号。
    """
    mcp.run("stdio")


if __name__ == "__main__":
    main()


