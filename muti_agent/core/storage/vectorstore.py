try:
    from langchain_qdrant import Qdrant  # 新版推荐的Qdrant集成
except ImportError:  # 回退以保证未安装新包时仍可运行（会有弃用警告）
    from langchain_community.vectorstores import Qdrant  # 已弃用
from langchain_huggingface import HuggingFaceEmbeddings
from qdrant_client import QdrantClient

# 本地向量库（Qdrant + BGE Embedding）
bge_embedding = HuggingFaceEmbeddings(model_name="BAAI/bge-small-zh-v1.5")
QDRANT_URL = "http://localhost:6333"
qdrant_client = QdrantClient(QDRANT_URL)
BGE_QDRANT_COLLECTION = "local_knowledge_bge"


def get_qdrant_vectorstore_bge():
    """连接本地 Qdrant 向量数据库，使用 BGE 中文 Embedding"""
    return Qdrant(
        client=qdrant_client,
        collection_name=BGE_QDRANT_COLLECTION,
        embeddings=bge_embedding,
    )