from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Qdrant
from qdrant_client import QdrantClient

texts = [
    "公司成立于...",
    "财报如下...",
    "你可以把你的文档内容分段放到这里。"
]

qdrant_client = QdrantClient("http://localhost:6333")
collect_name = "local_knowledge_bge"
# 1. 删除原有 collection（如果存在）
try:
    qdrant_client.delete_collection(collect_name)
    print(f"已删除原有 Qdrant collection: {collect_name}")
except Exception as e:
    print(f"删除 collection 时遇到问题（可忽略）: {e}")

# 2. 用 BAAI/bge-small-zh-v1.5 重新写入数据
bge_embedding = HuggingFaceEmbeddings(model_name="BAAI/bge-small-zh-v1.5")
Qdrant.from_texts(
    texts,
    bge_embedding,
    collection_name=collect_name,
    url="http://localhost:6333",
)
print("BGE embedding Qdrant 文档库初始化完成！")