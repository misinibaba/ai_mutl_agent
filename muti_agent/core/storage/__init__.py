"""
Storage Core Module

存储管理核心模块，提供：
- 向量存储管理
- Qdrant数据库操作
- 知识库管理
"""

from .vectorstore import (
    get_qdrant_vectorstore_bge,
    BGE_QDRANT_COLLECTION
)

__all__ = [
    "get_qdrant_vectorstore_bge",
    "BGE_QDRANT_COLLECTION"
]
