"""
可配置的LLM模块，支持本地模型和OpenAI API切换

配置方式：
1. 通过环境变量：
   - LLM_PROVIDER: "local" 或 "openai"
   - OPENAI_API_KEY: OpenAI API密钥
   - OPENAI_BASE_URL: 可选，自定义OpenAI API基础URL
   - LOCAL_MODEL_NAME: 本地模型名称，默认"default"

2. 通过代码：
   - get_llm(provider="local", model_name="default")
   - get_llm(provider="openai", model_name="gpt-3.5-turbo")
"""

import os
from typing import Union, Optional
from functools import lru_cache

# 本地模型相关导入 (已禁用)
# from langchain_community.llms.huggingface_pipeline import HuggingFacePipeline
# from transformers import AutoTokenizer, AutoModel, AutoModelForCausalLM, pipeline
# import torch
# from threading import Thread
# from transformers import TextIteratorStreamer
# import asyncio
# from langchain_core.outputs import GenerationChunk

# OpenAI相关导入
from langchain_openai import ChatOpenAI

# Google Gemini相关导入
from langchain_google_genai import ChatGoogleGenerativeAI

# 基础类型导入
from langchain_core.language_models.base import BaseLanguageModel

# 其他导入 (嵌入模型已禁用)
# from sentence_transformers import SentenceTransformer

class StreamEnd(Exception):
    """
    自定义异常，用于表示流的结束。
    """
    pass


# ==================== 配置常量 ====================

# LLM提供商配置
LLM_PROVIDERS = {
    "local": "本地模型",
    "openai": "OpenAI API",
    "gemini": "Google Gemini API"
}

# 本地模型路径映射
LOCAL_MODEL_PATH_MAP = {
    "qwen-0.5b": "/home/eddy/model_storage/Qwen1.5-0.5B-Chat",
    "Qwen2.5-1.5B-Instruct": "/home/eddy/model_storage/Qwen2.5-1.5B-Instruct",
    "default": "/home/eddy/model_storage/Qwen2.5-1.5B-Instruct",
}

# OpenAI模型映射
OPENAI_MODEL_MAP = {
    "gpt-3.5-turbo": "gpt-3.5-turbo",
    "gpt-4": "gpt-4",
    "gpt-4-turbo": "gpt-4-turbo-preview",
    "gpt-4o": "gpt-4o",
    "gpt-4o-mini": "gpt-4o-mini",
    "default": "gpt-3.5-turbo",
}

# Google Gemini模型映射
GEMINI_MODEL_MAP = {
    "gemini-1.5-flash": "gemini-1.5-flash-latest",
    "gemini-1.5-pro": "gemini-1.5-pro-latest",
    "gemini-pro": "gemini-pro",
    "gemini-1.0-pro": "gemini-1.0-pro",
    "default": "gemini-1.5-flash-latest",
}

# 默认配置 (禁用本地模型，默认使用Gemini)
DEFAULT_LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini")
DEFAULT_LOCAL_MODEL = os.getenv("LOCAL_MODEL_NAME", "default")
DEFAULT_OPENAI_MODEL = os.getenv("OPENAI_MODEL_NAME", "default")
DEFAULT_GEMINI_MODEL = os.getenv("GEMINI_MODEL_NAME", "default")

# ==================== 嵌入模型 ====================

# 嵌入模型已禁用 - 使用远程API代替
# @lru_cache(maxsize=None)
# def get_embedding_model() -> SentenceTransformer:
#     """
#     加载并缓存一个句子嵌入模型（SentenceTransformer），用于计算语义相似度。
#     推荐使用 BGE 小型中文模型，体积更小、区分度更好。
#     """
#     model_name = "BAAI/bge-small-zh-v1.5"
#     encoder = SentenceTransformer(model_name, device=("cuda" if torch.cuda.is_available() else "cpu"))
#     return encoder

def get_embedding_model():
    """
    嵌入模型已禁用，请使用远程API服务
    """
    raise NotImplementedError(
        "本地嵌入模型已禁用。请使用以下替代方案：\n"
        "1. OpenAI Embeddings API\n"
        "2. Google Vertex AI Embeddings\n"
        "3. 其他云端嵌入服务"
    )


# ==================== OpenAI LLM ====================

def get_openai_llm(model_name: str = "default") -> ChatOpenAI:
    """
    创建OpenAI ChatGPT模型实例
    
    Args:
        model_name: OpenAI模型名称，支持：
            - gpt-3.5-turbo (默认)
            - gpt-4
            - gpt-4-turbo
            - gpt-4o
            - gpt-4o-mini
            - default (使用gpt-3.5-turbo)
    
    Returns:
        ChatOpenAI实例
        
    Raises:
        ValueError: 当API密钥未设置时
    """
    # 检查API密钥
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "OpenAI API密钥未设置。请设置环境变量 OPENAI_API_KEY，"
            "或在.env文件中配置：OPENAI_API_KEY=your_api_key_here"
        )
    
    # 获取模型名称
    openai_model = OPENAI_MODEL_MAP.get(model_name, OPENAI_MODEL_MAP["default"])
    
    # 获取基础URL（可选）
    base_url = os.getenv("OPENAI_BASE_URL")
    
    # 创建配置
    config = {
        "model": openai_model,
        "api_key": api_key,
        "temperature": 0.8,
        "max_tokens": 2048,
        "streaming": True,  # 启用流式输出
    }
    
    # 如果设置了自定义基础URL
    if base_url:
        config["base_url"] = base_url
    
    return ChatOpenAI(**config)


# ==================== Google Gemini LLM ====================

def get_gemini_llm(model_name: str = "default") -> ChatGoogleGenerativeAI:
    """
    创建Google Gemini模型实例
    
    Args:
        model_name: Gemini模型名称，支持：
            - gemini-1.5-flash (默认，快速且免费额度较多)
            - gemini-1.5-pro (更强大但额度有限)
            - gemini-pro (旧版本)
            - gemini-1.0-pro (旧版本)
            - default (使用gemini-1.5-flash-latest)
    
    Returns:
        ChatGoogleGenerativeAI实例
        
    Raises:
        ValueError: 当API密钥未设置时
    """
    # 检查API密钥
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError(
            "Google API密钥未设置。请设置环境变量 GOOGLE_API_KEY，"
            "或在.env文件中配置：GOOGLE_API_KEY=your_api_key_here\n"
            "获取API密钥：https://makersuite.google.com/app/apikey"
        )
    
    # 获取模型名称
    gemini_model = GEMINI_MODEL_MAP.get(model_name, GEMINI_MODEL_MAP["default"])
    
    # 创建配置
    config = {
        "model": gemini_model,
        "google_api_key": api_key,
        "temperature": 0.8,
        "max_output_tokens": 2048,  # 优化：减少输出长度提高速度
        "convert_system_message_to_human": True,  # Gemini不支持system消息，转换为human消息
    }
    
    return ChatGoogleGenerativeAI(**config)


# ==================== 本地LLM ====================

def get_local_llm(model_name: str = "default"):
    """
    本地模型已禁用，请使用远程API服务
    
    Args:
        model_name: 保留参数以兼容现有代码
    
    Raises:
        NotImplementedError: 本地模型已禁用
    """
    raise NotImplementedError(
        f"本地模型 '{model_name}' 已禁用。请使用以下替代方案：\n"
        "1. get_llm(provider='gemini') - Google Gemini API (推荐)\n"
        "2. get_llm(provider='openai') - OpenAI API\n"
        "3. 设置环境变量 LLM_PROVIDER=gemini 或 openai"
    )


# ==================== 统一LLM接口 ====================

def get_llm(
    provider: Optional[str] = None, 
    model_name: Optional[str] = None
) -> Union[ChatOpenAI, ChatGoogleGenerativeAI]:
    """
    统一的LLM获取接口，支持OpenAI API和Google Gemini API (本地模型已禁用)
    
    Args:
        provider: LLM提供商，"openai" 或 "gemini"。
                 如果为None，则使用环境变量LLM_PROVIDER或默认"gemini"
        model_name: 模型名称。如果为None，则使用对应提供商的默认模型
    
    Returns:
        对应的LLM实例
        
    Examples:
        # 使用默认配置（环境变量或本地模型）
        llm = get_llm()
        
        # 明确使用Gemini模型
        llm = get_llm(provider="gemini", model_name="gemini-1.5-flash")
        
        # 使用OpenAI模型
        llm = get_llm(provider="openai", model_name="gpt-4")
        
        # 使用Gemini模型
        llm = get_llm(provider="gemini", model_name="gemini-1.5-flash")
        
        # 使用环境变量配置
        # export LLM_PROVIDER=gemini
        # export GOOGLE_API_KEY=your_key
        llm = get_llm()
    """
    # 确定提供商
    if provider is None:
        provider = DEFAULT_LLM_PROVIDER
    
    # 验证提供商
    if provider not in LLM_PROVIDERS:
        raise ValueError(f"不支持的LLM提供商: {provider}。支持的提供商: {list(LLM_PROVIDERS.keys())}")
    
    # 根据提供商创建相应的LLM
    if provider == "local":
        # 本地模型已禁用，自动切换到Gemini
        print("⚠️ 本地模型已禁用，自动切换到Gemini API")
        provider = "gemini"
        if model_name is None:
            model_name = DEFAULT_GEMINI_MODEL
        return get_gemini_llm(model_name)
    
    elif provider == "openai":
        if model_name is None:
            model_name = DEFAULT_OPENAI_MODEL
        return get_openai_llm(model_name)
    
    elif provider == "gemini":
        if model_name is None:
            model_name = DEFAULT_GEMINI_MODEL
        return get_gemini_llm(model_name)
    
    else:
        raise ValueError(f"未实现的LLM提供商: {provider}")


def get_current_llm_info() -> dict:
    """
    获取当前LLM配置信息（动态读取环境变量）
    
    Returns:
        包含当前LLM配置的字典
    """
    # 动态读取环境变量
    provider = os.getenv("LLM_PROVIDER", "local")
    
    info = {
        "provider": provider,
        "provider_name": LLM_PROVIDERS.get(provider, "未知"),
        "available_providers": list(LLM_PROVIDERS.keys()),
    }
    
    if provider == "local":
        local_model = os.getenv("LOCAL_MODEL_NAME", "default")
        info.update({
            "model_name": local_model,
            "available_models": list(LOCAL_MODEL_PATH_MAP.keys()),
            "model_path": LOCAL_MODEL_PATH_MAP.get(local_model, "未知")
        })
    elif provider == "openai":
        openai_model = os.getenv("OPENAI_MODEL_NAME", "default")
        info.update({
            "model_name": openai_model,
            "available_models": list(OPENAI_MODEL_MAP.keys()),
            "api_key_set": bool(os.getenv("OPENAI_API_KEY")),
            "base_url": os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        })
    elif provider == "gemini":
        gemini_model = os.getenv("GEMINI_MODEL_NAME", "default")
        info.update({
            "model_name": gemini_model,
            "available_models": list(GEMINI_MODEL_MAP.keys()),
            "api_key_set": bool(os.getenv("GOOGLE_API_KEY")),
            "api_url": "https://generativelanguage.googleapis.com"
        })
    
    return info


# ==================== 向后兼容 ====================

# 为现有导入保留默认导出
llm = get_llm("gemini")
# 向后兼容：某些模块仍然导入 `local_llm`
local_llm = llm

