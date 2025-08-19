"""
LLM Core Module

大语言模型核心模块，提供：
- 统一的LLM接口
- 多提供商支持 (OpenAI, Gemini)
- 配置管理
"""

from .llm import (
    get_llm,
    get_openai_llm,
    get_gemini_llm,
    get_current_llm_info,
    LLM_PROVIDERS
)

__all__ = [
    "get_llm",
    "get_openai_llm", 
    "get_gemini_llm",
    "get_current_llm_info",
    "LLM_PROVIDERS"
]
