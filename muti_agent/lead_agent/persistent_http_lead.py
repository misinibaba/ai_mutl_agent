#!/usr/bin/env python3
"""
优化版Lead Agent - 使用持久化Sub-Agent避免重复启动

主要优化：
1. Sub-Agent进程持久化运行，避免每次请求重新启动
2. 模型只加载一次，大幅提升性能
3. 连接池管理，支持并发请求
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from typing import Dict, Any, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from muti_agent.simple_mcp_client import SimpleMCPClient

# ==================== 日志配置 ====================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("persistent-lead-agent")

# ==================== 配置常量 ====================
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUBAGENT_CMD = [
    sys.executable, "-m", "muti_agent.sub_agents.smart_rag_mcp_server"
]

# ==================== 全局变量 ====================
# 持久化的Sub-Agent客户端
persistent_client: Optional[SimpleMCPClient] = None

# ==================== 请求模型 ====================
class RagRequest(BaseModel):
    query: str
    user_id: str = "anonymous"
    top_k: int = 5

class InternetRequest(BaseModel):
    query: str

# ==================== 持久化客户端管理 ====================

async def start_persistent_client():
    """启动持久化的Sub-Agent客户端"""
    global persistent_client
    
    if persistent_client is not None:
        logger.warning("Persistent client already exists")
        return
    
    logger.info("Starting persistent Sub-Agent client...")
    
    # 设置环境变量以优化Sub-Agent性能
    env = os.environ.copy()
    env.update({
        "CUDA_VISIBLE_DEVICES": "",
        "TRANSFORMERS_VERBOSITY": "error",
        "BITSANDBYTES_NOWELCOME": "1",
        "TOKENIZERS_PARALLELISM": "false",
        "HF_HUB_DISABLE_TELEMETRY": "1",
    })
    
    try:
        # 创建持久化客户端
        persistent_client = SimpleMCPClient(SUBAGENT_CMD, cwd=PROJECT_ROOT, env=env)
        await persistent_client.start()
        await persistent_client.initialize()
        
        logger.info("✅ Persistent Sub-Agent client started successfully")
        
        # 测试连接
        tools = await persistent_client.list_tools()
        logger.info(f"Available tools: {[tool['name'] for tool in tools.get('tools', [])]}")
        
    except Exception as e:
        logger.error(f"❌ Failed to start persistent client: {e}")
        persistent_client = None
        raise

async def stop_persistent_client():
    """停止持久化的Sub-Agent客户端"""
    global persistent_client
    
    if persistent_client is not None:
        logger.info("Stopping persistent Sub-Agent client...")
        try:
            await persistent_client.close()
            logger.info("✅ Persistent Sub-Agent client stopped")
        except Exception as e:
            logger.error(f"❌ Error stopping persistent client: {e}")
        finally:
            persistent_client = None

async def get_client() -> SimpleMCPClient:
    """获取持久化客户端，如果不存在则创建"""
    global persistent_client
    
    if persistent_client is None:
        await start_persistent_client()
    
    return persistent_client

# ==================== FastAPI应用 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时：启动持久化客户端
    logger.info("🚀 Starting Persistent Lead Agent...")
    await start_persistent_client()
    
    yield
    
    # 关闭时：停止持久化客户端
    logger.info("🛑 Shutting down Persistent Lead Agent...")
    await stop_persistent_client()

# 创建FastAPI应用，使用生命周期管理
app = FastAPI(
    title="Persistent Lead Agent",
    description="优化版Lead Agent，使用持久化Sub-Agent提升性能",
    version="1.0.0",
    lifespan=lifespan
)

# ==================== API端点 ====================

@app.get("/")
async def root():
    """健康检查端点"""
    return {
        "message": "Persistent Lead Agent is running",
        "client_status": "connected" if persistent_client else "disconnected"
    }

@app.post("/lead/rag")
async def lead_rag(req: RagRequest) -> Dict[str, Any]:
    """
    RAG查询端点（优化版）
    
    优化点：
    1. 使用持久化Sub-Agent，避免重复启动
    2. 模型只加载一次，大幅提升响应速度
    3. 连接复用，减少通信开销
    """
    try:
        logger.info(f"Processing RAG request: {req.query[:50]}...")
        
        # 获取持久化客户端
        client = await get_client()
        if client is None:
            raise HTTPException(status_code=503, detail="Sub-Agent not available")
        
        # 调用RAG工具
        result = await client.call_tool("qdrant-docs", {
            "query": req.query,
            "user_id": req.user_id,
            "top_k": req.top_k,
        })
        
        # 解析结果
        content = result.get("content", [])
        texts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(item.get("text", ""))
            elif hasattr(item, "text"):
                texts.append(item.text)
        
        response_text = "\n".join(texts) if texts else str(result)
        logger.info(f"RAG response length: {len(response_text)}")
        
        return {"result": response_text}
        
    except Exception as exc:
        logger.exception("RAG processing failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/lead/internet")
async def lead_internet(req: InternetRequest) -> Dict[str, Any]:
    """
    联网搜索端点（优化版）
    """
    try:
        logger.info(f"Processing internet request: {req.query[:50]}...")
        
        # 获取持久化客户端
        client = await get_client()
        if client is None:
            raise HTTPException(status_code=503, detail="Sub-Agent not available")
        
        # 调用联网搜索工具
        result = await client.call_tool("internet-search", {
            "query": req.query,
        })
        
        # 解析结果
        content = result.get("content", [])
        texts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                texts.append(item.get("text", ""))
            elif hasattr(item, "text"):
                texts.append(item.text)
        
        response_text = "\n".join(texts) if texts else str(result)
        
        return {"result": response_text}
        
    except Exception as exc:
        logger.exception("Internet search failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/health")
async def health_check():
    """详细的健康检查"""
    try:
        client = await get_client()
        tools = await client.list_tools()
        
        return {
            "status": "healthy",
            "client_connected": True,
            "available_tools": [tool['name'] for tool in tools.get('tools', [])],
            "message": "All systems operational"
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "client_connected": False,
            "error": str(e),
            "message": "Sub-Agent connection failed"
        }

# ==================== 主函数 ====================

if __name__ == "__main__":
    print("🚀 启动持久化Lead Agent...")
    print("优化特性:")
    print("  ✅ Sub-Agent持久化运行")
    print("  ✅ 模型只加载一次")
    print("  ✅ 连接复用")
    print("  ✅ 大幅提升响应速度")
    print()
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8092,  # 使用标准端口
        log_level="info"
    )
