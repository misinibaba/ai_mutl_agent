"""
Multi-Agent Configuration Module

统一的配置管理模块，包含：
- Agent配置
- LLM配置
- API配置
- 路径配置
"""

import os
import sys
from typing import Dict, List

# ==================== 路径配置 ====================

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ==================== Agent配置 ====================

# Sub-Agent命令配置
SUBAGENT_COMMANDS = {
    "rag": [sys.executable, "-m", "muti_agent.agents.smart_rag_mcp_server"],
    "code": [sys.executable, "-m", "muti_agent.agents.code_agent_mcp_server"],
    "web": [sys.executable, "-m", "muti_agent.agents.web_search_mcp_server"]
}

# Agent描述
AGENT_DESCRIPTIONS = {
    "rag": "RAG智能问答代理 - 提供知识库查询和文档检索功能",
    "code": "代码生成代理 - 提供代码生成、文件操作和代码执行功能", 
    "web": "联网搜索代理 - 提供实时搜索、网页抓取和新闻查询功能"
}

# ==================== LLM配置 ====================

# 支持的LLM提供商
SUPPORTED_LLM_PROVIDERS = ["openai", "gemini"]

# 默认LLM配置
DEFAULT_LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
DEFAULT_LLM_MODEL = os.getenv("LLM_MODEL", "default")

# ==================== API配置 ====================

# 默认端口配置
DEFAULT_LEAD_AGENT_PORT = 8092

# 超时配置
DEFAULT_MCP_TIMEOUT = 120
DEFAULT_STEP_TIMEOUT = 300

# ==================== 功能配置 ====================

# ReAct引擎配置
REACT_CONFIG = {
    "max_steps": 10,
    "default_timeout": 60
}

# Plan-Execute引擎配置
PLAN_EXECUTE_CONFIG = {
    "max_steps": 20,
    "max_replan_attempts": 3,
    "step_timeout": 300
}

# ==================== 环境变量检查 ====================

def check_environment() -> Dict[str, bool]:
    """
    检查环境变量配置状态
    
    Returns:
        环境检查结果
    """
    checks = {
        "google_api_key": bool(os.getenv("GOOGLE_API_KEY")),
        "openai_api_key": bool(os.getenv("OPENAI_API_KEY")),
        "llm_provider_set": bool(os.getenv("LLM_PROVIDER")),
        "virtual_env": "VIRTUAL_ENV" in os.environ
    }
    return checks

def get_config_summary() -> Dict[str, any]:
    """
    获取配置摘要
    
    Returns:
        配置摘要信息
    """
    env_checks = check_environment()
    
    return {
        "project_root": PROJECT_ROOT,
        "llm_provider": DEFAULT_LLM_PROVIDER,
        "llm_model": DEFAULT_LLM_MODEL,
        "lead_agent_port": DEFAULT_LEAD_AGENT_PORT,
        "available_agents": list(SUBAGENT_COMMANDS.keys()),
        "supported_llm_providers": SUPPORTED_LLM_PROVIDERS,
        "environment_checks": env_checks,
        "react_config": REACT_CONFIG,
        "plan_execute_config": PLAN_EXECUTE_CONFIG
    }
