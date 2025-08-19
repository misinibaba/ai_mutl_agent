"""
Multi-Agent Core Module

核心组件模块，包含：
- MCP客户端通信
- LLM管理
- 记忆管理
- 存储管理
- RAG核心逻辑
"""

from .simple_mcp_client import SimpleMCPClient
from .smart_rag import smart_rag_local_with_memory

# 子模块导入
from . import llm
from . import memory
from . import storage

__all__ = [
    "SimpleMCPClient",
    "smart_rag_local_with_memory",
    "llm",
    "memory", 
    "storage"
]
