from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any

from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    VectorParams,
    Distance,
    Filter,
    FieldCondition,
    MatchValue,
    PointStruct,
)
from sentence_transformers import SentenceTransformer


MEMORY_COLLECTION = "local_knowledge_bge"
QDRANT_URL = "http://localhost:6333"
EMBEDDING_MODEL = "BAAI/bge-small-zh-v1.5"  # 512-dim


def _now_epoch_seconds() -> int:
    return int(time.time())


def _format_date(epoch_seconds: int) -> str:
    try:
        return datetime.fromtimestamp(epoch_seconds, tz=timezone.utc).strftime("%Y-%m-%d")
    except Exception:
        return ""


class QdrantConversationMemory:
    def __init__(self, qdrant_url: str = QDRANT_URL, model_name: str = EMBEDDING_MODEL) -> None:
        self.client = QdrantClient(qdrant_url)
        # 使用 SentenceTransformer 模型 BAAI/bge-small-zh-v1.5 将消息内容转 512 维向量。
        self.encoder = SentenceTransformer(model_name)
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        # 若存在则直接返回；不存在再创建；创建时即使被并发创建也忽略“已存在”错误
        try:
            self.client.get_collection(MEMORY_COLLECTION)
            return
        except Exception:
            pass

        try:
            self.client.create_collection(
                collection_name=MEMORY_COLLECTION,
                vectors_config=VectorParams(size=512, distance=Distance.COSINE),
            )
        except Exception as exc:
            msg = str(exc)
            if "already exists" in msg.lower():
                return
            raise

    def _encode(self, text: str) -> List[float]:
        return self.encoder.encode(text).tolist()

    def upsert_message(
        self,
        user_id: str,
        role: str,
        content: str,
        importance: float = 0.5,
        created_at: int | None = None,
        turn_id: str | None = None,
    ) -> None:
        if not content:
            return
        created_at = created_at or _now_epoch_seconds()
        turn_id = turn_id or str(uuid.uuid4())
        vector = self._encode(content)
        payload: Dict[str, Any] = {
            "user_id": user_id,
            "role": role,
            "content": content,
            "importance": float(max(0.0, min(1.0, importance))),
            "created_at": int(created_at),
            "turn_id": turn_id,
        }
        self.client.upsert(
            collection_name=MEMORY_COLLECTION,
            points=[
                PointStruct(id=str(uuid.uuid4()), vector=vector, payload=payload)
            ],
        )

    def retrieve(self, user_id: str, query: str, limit: int = 50) -> List[Any]:
        query_vec = self._encode(query)
        memory_filter = Filter(should=[FieldCondition(key="user_id", match=MatchValue(value=user_id))])
        results = self.client.search(
            collection_name=MEMORY_COLLECTION,
            query_vector=query_vec,
            limit=limit,
            query_filter=memory_filter,
        )
        return results

    def build_context_block(
        self,
        user_id: str,
        query: str,
        top_k: int = 5,
        half_life_days: float = 7.0,
    ) -> str:
        # 召回最相似的50条数据
        # 检索时按 user_id 过滤，只在该用户的记忆里搜索，返回相似度分数
        results = self.retrieve(user_id, query, limit=50)
        if not results:
            return ""

            
        # 根据“相似度 × 重要性 × 时间衰减”做二次重排，拿前 top_k 条拼成上下文块。
        # 计算时间衰减
        now = _now_epoch_seconds()
        half_life_seconds = max(1.0, half_life_days * 86400.0)

        # 对每条候选，计算一个综合分数：
        rescored = []
        for pt in results:
            payload = pt.payload or {}
            # Qdrant 返回的向量相似度（余弦相似度）。
            similarity = float(pt.score or 0.0) 
            # 消息的重要性权重，范围 \[0,1]，在计算中被映射为 0.5～1.0 的加权因子
            # 入库时控制重要性，对重排有直接影响。
            importance = float(payload.get("importance", 0.5)) 
            created_at = int(payload.get("created_at", now))
            age_seconds = max(0.0, now - created_at)
            # 指数衰减，半衰期由 half_life_days 控制，越旧的记忆得分越低。越小越偏好近期记忆。
            time_decay = 0.5 ** (age_seconds / half_life_seconds) 
            # 复合分：相似度 × (0.5+importance/2) × 时间衰减
            final_score = similarity * (0.5 + importance * 0.5) * time_decay
            rescored.append((final_score, payload))

        # 按综合分从高到低取前 top_k 条，格式化成多行文本
        rescored.sort(key=lambda x: x[0], reverse=True)
        top = [p for _, p in rescored[:top_k]]
        lines = []
        for p in top:
            role = p.get("role", "user")
            date_str = _format_date(int(p.get("created_at", now)))
            content = p.get("content", "")
            # 每行形如：- [role][YYYY-MM-DD] content
            lines.append(f"- [{role}][{date_str}] {content}")
        if not lines:
            return ""
        return "\n".join(lines)


