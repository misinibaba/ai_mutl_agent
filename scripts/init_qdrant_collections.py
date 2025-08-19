#!/usr/bin/env python3
"""
初始化 Qdrant 中的两个 collection：
- local_knowledge_bge：企业规章/章程/制度等正式文档（中文为主）
- conversation_memory_bge：用户对话长期记忆

统一配置：
- 向量模型：BAAI/bge-small-zh-v1.5（维度 512）
- 距离度量：COSINE（余弦相似度）

检索建议（在应用侧实现）：
- 文档库（local_knowledge_bge）：Top-K 召回（k≈10）后，使用 CrossEncoder（BAAI/bge-reranker-base）重排序
- 记忆库（conversation_memory_bge）：按 user_id 过滤，Top-K 召回（k≈50），
  在客户端基于相似度×重要性×时间衰减做二次排序（例如 7 天半衰期）
"""

from __future__ import annotations

import argparse
from typing import Optional
from qdrant_client import QdrantClient
from qdrant_client.http.models import VectorParams, Distance


DEFAULT_QDRANT_URL = "http://localhost:6333"

# 企业规章文档集合（沿用现有名称，避免破坏现有代码依赖）
POLICY_COLLECTION = "local_knowledge_bge"

# 长期对话记忆集合
MEMORY_COLLECTION = "conversation_memory_bge"

# BGE-small-zh-v1.5 维度
VECTOR_SIZE = 512


def ensure_collection(
    client: QdrantClient,
    collection_name: str,
    recreate: bool = False,
) -> None:
    if recreate:
        try:
            client.delete_collection(collection_name)
            print(f"已删除原有 collection: {collection_name}")
        except Exception as exc:
            print(f"删除 {collection_name} 时遇到问题（可忽略）: {exc}")

    try:
        client.get_collection(collection_name)
        print(f"collection 已存在: {collection_name}")
    except Exception:
        print(f"创建 collection: {collection_name}")
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE,
            ),
        )


def main(qdrant_url: str, recreate: bool) -> None:
    client = QdrantClient(qdrant_url)
    # 初始化两个集合
    ensure_collection(client, POLICY_COLLECTION, recreate=recreate)
    ensure_collection(client, MEMORY_COLLECTION, recreate=recreate)
    print("Qdrant 两个集合初始化完成：")
    print(f" - 文档库: {POLICY_COLLECTION} (size={VECTOR_SIZE}, distance=COSINE)")
    print(f" - 记忆库: {MEMORY_COLLECTION} (size={VECTOR_SIZE}, distance=COSINE)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="初始化 Qdrant 文档库与长期记忆库")
    parser.add_argument(
        "--qdrant-url",
        default=DEFAULT_QDRANT_URL,
        help=f"Qdrant 服务地址，默认 {DEFAULT_QDRANT_URL}",
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        help="若存在则删除后重建（危险操作）",
    )
    args = parser.parse_args()
    main(args.qdrant_url, args.recreate)


