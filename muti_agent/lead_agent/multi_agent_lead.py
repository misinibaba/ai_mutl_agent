#!/usr/bin/env python3
"""
多代理Lead Agent - 支持RAG、代码生成、文件操作等多种功能

支持的Sub-Agent：
1. RAG Agent - 智能问答和知识检索
2. Code Agent - 代码生成和文件操作
3. Web Agent - 联网搜索和信息获取

支持高级推理模式：
1. ReAct - 推理和行动循环
2. Plan-And-Execute - 智能规划和执行

性能特性：
1. 持久化Sub-Agent连接
2. 全局工具注册表缓存
3. 全局LLM实例复用
4. 详细的性能监控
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

# ==================== 导入优化的初始化和监控模块 ====================
from muti_agent.core.initialization import (
    initialize_system,
    shutdown_system,
    get_client,
    get_global_tool_registry,
    get_global_llm,
    get_system_status,
    get_performance_metrics
)

from muti_agent.utils.monitoring import (
    PerformanceMiddleware,
    get_api_metrics,
    generate_performance_report
)

# ==================== 日志配置 ====================
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("multi-agent-lead")

# ==================== 配置导入 ====================
from muti_agent.utils.config import (
    DEFAULT_LEAD_AGENT_PORT,
    get_config_summary
)

# ==================== 请求模型 ====================
class RagRequest(BaseModel):
    query: str
    user_id: str = "anonymous"
    top_k: int = 5

class CodeRequest(BaseModel):
    action: str  # write_code, write_to_file, read_file, list_files, execute_code, create_directory, delete_file
    file_path: str = ""
    content: str = ""
    code_description: str = ""
    language: str = "python"
    overwrite: bool = False
    append: bool = False
    max_lines: int = 1000
    show_hidden: bool = False
    timeout: int = 30
    recursive: bool = False

class ReactRequest(BaseModel):
    """ReAct模式请求"""
    task_description: str
    user_id: str = "anonymous"
    max_steps: int = 10

class PlanExecuteRequest(BaseModel):
    """Plan-And-Execute模式请求"""
    task_description: str
    context: str = ""
    user_id: str = "anonymous"
    max_steps: int = 20
    max_replan_attempts: int = 3
    step_timeout: int = 300

class WebSearchRequest(BaseModel):
    """联网搜索请求"""
    query: str
    max_results: int = 5
    search_engine: str = "duckduckgo"  # duckduckgo, bing

class WebPageRequest(BaseModel):
    """网页获取请求"""
    url: str
    max_length: int = 2000

# ==================== 客户端管理 ====================

# 旧的初始化函数已移动到 muti_agent.core.initialization 模块

# ==================== FastAPI应用 ====================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理 - 使用优化的初始化模块"""
    logger.info("🚀 Starting Multi-Agent Lead with Performance Monitoring...")
    
    # 使用新的初始化系统
    try:
        initialization_summary = await initialize_system()
        logger.info("📊 Initialization Summary:")
        logger.info(f"   ⏱️  Total time: {initialization_summary.get('total_initialization_time', 0):.2f}s")
        logger.info(f"   🤖 Agents: {initialization_summary.get('agents_started', [])}")
        logger.info(f"   🔧 Tools: {initialization_summary.get('tools_registered', 0)}")
        logger.info(f"   🧠 LLM: {'✅' if initialization_summary.get('llm_available') else '❌'}")
        
    except Exception as e:
        logger.error(f"❌ System initialization failed: {e}")
        # 允许应用继续启动，但功能会受限
    
    logger.info("🎉 Multi-Agent Lead startup complete!")
    
    yield
    
    logger.info("🛑 Shutting down Multi-Agent Lead...")
    await shutdown_system()

app = FastAPI(
    title="Multi-Agent Lead",
    description="多代理系统Lead Agent，支持RAG、代码生成、文件操作等功能",
    version="2.0.0",
    lifespan=lifespan
)

# 添加性能监控中间件
app.add_middleware(PerformanceMiddleware)

# ==================== API端点 ====================

@app.get("/")
async def root():
    """根端点 - 基本状态信息"""
    try:
        system_status = get_system_status()
        return {
            "message": "Multi-Agent Lead is running",
            "version": "2.0.0",
            "status": "healthy" if system_status['initialization_complete'] else "initializing",
            "agents": system_status['agents'],
            "tools_available": system_status['tool_registry_size'],
            "llm_available": system_status['llm_available']
        }
    except Exception as e:
        return {
            "message": "Multi-Agent Lead is running",
            "version": "2.0.0", 
            "status": "error",
            "error": str(e)
        }

@app.post("/rag")
async def rag_query(req: RagRequest) -> Dict[str, Any]:
    """RAG查询端点"""
    try:
        logger.info(f"Processing RAG request: {req.query[:50]}...")
        
        client = await get_client("rag")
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
        
        return {"result": response_text}
        
    except Exception as exc:
        logger.exception("RAG processing failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/code")
async def code_operation(req: CodeRequest) -> Dict[str, Any]:
    """代码操作端点"""
    try:
        logger.info(f"Processing code request: {req.action}")
        
        client = await get_client("code")
        
        # 根据操作类型调用相应的工具
        if req.action == "write_code":
            result = await client.call_tool("write_code", {
                "file_path": req.file_path,
                "code_description": req.code_description,
                "language": req.language,
                "overwrite": req.overwrite
            })
        elif req.action == "write_to_file":
            result = await client.call_tool("write_to_file", {
                "file_path": req.file_path,
                "content": req.content,
                "append": req.append
            })
        elif req.action == "read_file":
            result = await client.call_tool("read_file", {
                "file_path": req.file_path,
                "max_lines": req.max_lines
            })
        elif req.action == "list_files":
            result = await client.call_tool("list_files", {
                "directory_path": req.file_path,
                "show_hidden": req.show_hidden
            })
        elif req.action == "execute_code":
            result = await client.call_tool("execute_code", {
                "code": req.content,
                "timeout": req.timeout
            })
        elif req.action == "create_directory":
            result = await client.call_tool("create_directory", {
                "directory_path": req.file_path
            })
        elif req.action == "delete_file":
            result = await client.call_tool("delete_file", {
                "file_path": req.file_path,
                "recursive": req.recursive
            })
        else:
            raise HTTPException(status_code=400, detail=f"不支持的操作: {req.action}")
        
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
        logger.exception("Code operation failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/react")
async def react_task(req: ReactRequest) -> Dict[str, Any]:
    """ReAct模式任务处理端点"""
    try:
        logger.info(f"Processing ReAct task: {req.task_description[:50]}...")
        
        # 导入ReAct引擎
        from muti_agent.engines.react_engine import ReActEngine
        
        # 使用全局工具注册表
        tool_registry = get_global_tool_registry()
        
        if not tool_registry:
            raise HTTPException(status_code=500, detail="没有可用的工具，请检查代理状态")
        
        # 使用全局LLM实例
        llm = get_global_llm()
        
        # 创建ReAct引擎
        react_engine = ReActEngine(
            llm=llm,
            tool_registry=tool_registry,
            max_steps=req.max_steps
        )
        
        # 执行ReAct推理
        result = await react_engine.run(req.task_description)
        
        # 格式化结果
        formatted_result = react_engine.format_result(result)
        
        return {
            "success": result.success,
            "result": formatted_result,
            "final_answer": result.final_answer,
            "total_steps": result.total_steps,
            "error_message": result.error_message,
            "steps": [
                {
                    "step_number": step.step_number,
                    "step_type": step.step_type.value,
                    "content": step.content,
                    "tool_name": step.tool_name,
                    "tool_args": step.tool_args
                }
                for step in result.steps
            ],
            "available_tools": list(tool_registry.keys())
        }
        
    except Exception as exc:
        logger.exception("ReAct task failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/plan-execute")
async def plan_execute_task(req: PlanExecuteRequest) -> Dict[str, Any]:
    """Plan-And-Execute模式任务处理端点"""
    try:
        logger.info(f"Processing Plan-Execute task: {req.task_description[:100]}...")
        
        # 使用全局工具注册表
        tool_registry = get_global_tool_registry()
        
        if not tool_registry:
            raise HTTPException(status_code=500, detail="没有可用的工具，请检查代理状态")
        
        # 使用全局LLM实例
        llm = get_global_llm()
        
        # 创建Plan-Execute引擎
        from muti_agent.engines.plan_execute_engine import PlanExecuteEngine
        plan_engine = PlanExecuteEngine(
            llm=llm,
            tool_registry=tool_registry,
            max_steps=req.max_steps,
            max_replan_attempts=req.max_replan_attempts,
            step_timeout=req.step_timeout
        )
        
        # 执行Plan-Execute流程
        result = await plan_engine.run(req.task_description, req.context)
        
        # 格式化返回结果
        return {
            "task_description": result.task_description,
            "success": result.success,
            "final_status": result.final_status,
            "total_time": result.total_time,
            "replan_count": result.replan_count,
            "final_output": result.final_output,
            "error_message": result.error_message,
            "execution_plan": {
                "task_analysis": result.execution_plan.task_analysis if result.execution_plan else "",
                "overall_strategy": result.execution_plan.overall_strategy if result.execution_plan else "",
                "estimated_difficulty": result.execution_plan.estimated_difficulty if result.execution_plan else "",
                "estimated_time": result.execution_plan.estimated_time if result.execution_plan else 0,
                "total_steps": len(result.execution_plan.steps) if result.execution_plan else 0,
                "completed_steps": len([s for s in result.execution_plan.steps if s.status.value == "completed"]) if result.execution_plan else 0,
                "version": result.execution_plan.version if result.execution_plan else 1
            },
            "execution_summary": [
                {
                    "step_id": step.step_id,
                    "title": step.title,
                    "status": step.status.value,
                    "tool_used": step.tool_needed,
                    "execution_time": step.execution_time or 0,
                    "error_message": step.error_message
                }
                for step in result.execution_plan.steps
            ] if result.execution_plan else [],
            "available_tools": list(tool_registry.keys())
        }
        
    except Exception as exc:
        logger.exception("Plan-Execute task failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/web/search")
async def web_search(req: WebSearchRequest) -> Dict[str, Any]:
    """联网搜索端点"""
    try:
        logger.info(f"Processing web search: {req.query[:50]}...")
        
        client = get_client("web")
        result = await client.call_tool("web_search", {
            "query": req.query,
            "max_results": req.max_results,
            "search_engine": req.search_engine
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
        logger.exception("Web search failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.post("/web/page")
async def get_webpage(req: WebPageRequest) -> Dict[str, Any]:
    """获取网页内容端点"""
    try:
        logger.info(f"Fetching webpage: {req.url}")
        
        client = await get_client("web")
        result = await client.call_tool("get_webpage", {
            "url": req.url,
            "max_length": req.max_length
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
        logger.exception("Webpage fetching failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/web/news/{query}")
async def search_news(query: str, max_results: int = 5) -> Dict[str, Any]:
    """搜索新闻端点"""
    try:
        logger.info(f"Searching news: {query}")
        
        client = await get_client("web")
        result = await client.call_tool("search_news", {
            "query": query,
            "max_results": max_results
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
        logger.exception("News search failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/web/weather/{city}")
async def get_weather(city: str = "北京") -> Dict[str, Any]:
    """获取天气信息端点"""
    try:
        logger.info(f"Getting weather for: {city}")
        
        client = await get_client("web")
        result = await client.call_tool("get_weather", {
            "city": city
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
        logger.exception("Weather query failed")
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/health")
async def health_check():
    """详细的健康检查 - 使用优化的状态获取"""
    try:
        # 使用新的系统状态获取
        system_status = get_system_status()
        
        # 构建健康检查响应
        status = {
            "status": "healthy" if system_status['initialization_complete'] else "initializing",
            "agents": {},
            "global_state": {
                "tool_registry_size": system_status['tool_registry_size'],
                "llm_available": system_status['llm_available'],
                "initialization_complete": system_status['initialization_complete']
            },
            "config": get_config_summary()
        }
        
        # 构建代理状态
        tool_registry = get_global_tool_registry()
        for agent_type in ["rag", "code", "web"]:
            connected = system_status['agents'].get(agent_type, False)
            if connected:
                # 从全局工具注册表获取该代理的工具
                agent_tools = []
                client = get_client(agent_type)
                for tool_name, (tool_client, tool_info) in tool_registry.items():
                    if tool_client == client:
                        agent_tools.append(tool_name)
                
                status["agents"][agent_type] = {
                    "connected": True,
                    "tools": agent_tools
                }
            else:
                status["agents"][agent_type] = {
                    "connected": False,
                    "error": "Client not initialized"
                }
        
        return status
        
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "config": get_config_summary()
        }

@app.get("/metrics")
async def get_metrics():
    """获取系统性能指标"""
    try:
        return {
            "api_metrics": get_api_metrics(),
            "system_metrics": get_performance_metrics(),
            "system_status": get_system_status()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get metrics: {str(e)}")

@app.get("/performance-report")
async def get_performance_report():
    """获取完整的性能报告"""
    try:
        return generate_performance_report()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate performance report: {str(e)}")

# ==================== 主函数 ====================

if __name__ == "__main__":
    print("🚀 启动多代理Lead Agent...")
    print("支持功能:")
    print("  ✅ RAG智能问答")
    print("  ✅ 代码生成")
    print("  ✅ 文件操作")
    print("  ✅ 联网搜索")
    print("  ✅ ReAct模式任务处理")
    print("  ✅ Plan-And-Execute智能规划")
    print("  ✅ 动态重规划能力")
    print()
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=DEFAULT_LEAD_AGENT_PORT,
        log_level="info"
    )
