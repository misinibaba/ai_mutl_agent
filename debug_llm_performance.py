#!/usr/bin/env python3
"""
LLM性能调试工具

分析LLM初始化慢的原因：
1. 模块导入时间
2. 网络连接时间  
3. API密钥验证时间
4. 首次请求时间
"""

import time
import os
import sys
import asyncio
from typing import Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def time_operation(operation_name: str):
    """装饰器：测量操作时间"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            print(f"⏱️ Starting {operation_name}...")
            start_time = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                duration = time.perf_counter() - start_time
                print(f"✅ {operation_name} completed in {duration:.3f}s")
                return result
            except Exception as e:
                duration = time.perf_counter() - start_time
                print(f"❌ {operation_name} failed in {duration:.3f}s: {e}")
                raise
        return wrapper
    return decorator

async def time_async_operation(operation_name: str, func, *args, **kwargs):
    """异步操作计时"""
    print(f"⏱️ Starting {operation_name}...")
    start_time = time.perf_counter()
    try:
        result = await func(*args, **kwargs)
        duration = time.perf_counter() - start_time
        print(f"✅ {operation_name} completed in {duration:.3f}s")
        return result, duration
    except Exception as e:
        duration = time.perf_counter() - start_time
        print(f"❌ {operation_name} failed in {duration:.3f}s: {e}")
        raise

@time_operation("Environment setup")
def setup_environment():
    """设置环境变量"""
    from muti_agent.utils.env_loader import setup_environment
    return setup_environment()

@time_operation("LangChain core imports")
def import_langchain_core():
    """导入LangChain核心模块"""
    from langchain_core.language_models.base import BaseLanguageModel
    from langchain_core.messages import HumanMessage
    return True

@time_operation("OpenAI imports")
def import_openai():
    """导入OpenAI相关模块"""
    try:
        from langchain_openai import ChatOpenAI
        return True
    except ImportError as e:
        print(f"OpenAI not available: {e}")
        return False

@time_operation("Google Gemini imports")
def import_gemini():
    """导入Google Gemini相关模块"""
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
        return True
    except ImportError as e:
        print(f"Gemini not available: {e}")
        return False

@time_operation("LLM module import")
def import_llm_module():
    """导入LLM模块"""
    from muti_agent.core.llm import get_llm, get_gemini_llm, get_current_llm_info
    return get_llm, get_gemini_llm, get_current_llm_info

@time_operation("LLM instance creation")
def create_llm_instance():
    """创建LLM实例"""
    from muti_agent.core.llm import get_llm
    return get_llm()

async def test_llm_performance():
    """完整的LLM性能测试"""
    print("🔍 LLM Performance Analysis")
    print("=" * 50)
    
    # 1. 环境设置
    setup_environment()
    print()
    
    # 2. 模块导入测试
    print("📦 Testing module imports...")
    import_langchain_core()
    openai_available = import_openai()
    gemini_available = import_gemini()
    get_llm, get_gemini_llm, get_current_llm_info = import_llm_module()
    print()
    
    # 3. 获取当前LLM信息
    print("ℹ️ Current LLM configuration:")
    try:
        llm_info = get_current_llm_info()
        print(f"   Provider: {llm_info['provider']}")
        print(f"   Model: {llm_info['model']}")
        print(f"   Available: {llm_info['available']}")
    except Exception as e:
        print(f"   Error getting LLM info: {e}")
    print()
    
    # 4. LLM实例创建测试
    print("🏗️ Testing LLM instance creation...")
    llm = create_llm_instance()
    print()
    
    # 5. 首次API调用测试
    print("🧪 Testing first API call...")
    test_result, test_duration = await time_async_operation(
        "First API call",
        llm.ainvoke,
        "Hello, this is a test message."
    )
    print(f"   Response length: {len(test_result.content)} characters")
    print(f"   Response preview: {test_result.content[:100]}...")
    print()
    
    # 6. 第二次API调用测试（应该更快）
    print("🚀 Testing second API call...")
    second_result, second_duration = await time_async_operation(
        "Second API call",
        llm.ainvoke,
        "This is the second test message."
    )
    print(f"   Response length: {len(second_result.content)} characters")
    print(f"   Speed improvement: {((test_duration - second_duration) / test_duration * 100):.1f}%")
    print()
    
    # 7. 性能总结
    print("📊 Performance Summary:")
    print(f"   First call: {test_duration:.3f}s")
    print(f"   Second call: {second_duration:.3f}s")
    
    if test_duration > 3.0:
        print("⚠️ Performance Issues Detected:")
        if test_duration > 10.0:
            print("   - Extremely slow first call (>10s) - possible network issues")
        elif test_duration > 5.0:
            print("   - Very slow first call (>5s) - possible model loading or network latency")
        else:
            print("   - Moderately slow first call (>3s) - normal for first API call")
        
        print("\n💡 Optimization Suggestions:")
        print("   1. Check internet connection speed")
        print("   2. Verify API endpoint accessibility")
        print("   3. Consider using connection pooling")
        print("   4. Implement API response caching for repeated queries")
    else:
        print("✅ Performance is acceptable")
    
    return {
        'first_call_duration': test_duration,
        'second_call_duration': second_duration,
        'performance_acceptable': test_duration <= 3.0
    }

async def analyze_gemini_specific():
    """专门分析Gemini API的性能"""
    print("\n🤖 Gemini API Specific Analysis")
    print("=" * 50)
    
    try:
        # 直接测试Gemini API
        print("📡 Testing direct Gemini API call...")
        start_time = time.perf_counter()
        
        from langchain_google_genai import ChatGoogleGenerativeAI
        
        # 创建Gemini客户端
        gemini = ChatGoogleGenerativeAI(
            model="gemini-1.5-flash-latest",
            google_api_key=os.getenv("GOOGLE_API_KEY"),
            temperature=0.7
        )
        
        creation_time = time.perf_counter() - start_time
        print(f"✅ Gemini client creation: {creation_time:.3f}s")
        
        # 测试API调用
        api_start = time.perf_counter()
        response = await gemini.ainvoke("Hello Gemini, how are you?")
        api_duration = time.perf_counter() - api_start
        
        print(f"✅ Gemini API call: {api_duration:.3f}s")
        print(f"   Response: {response.content[:100]}...")
        
        return {
            'creation_time': creation_time,
            'api_call_time': api_duration,
            'total_time': creation_time + api_duration
        }
        
    except Exception as e:
        print(f"❌ Gemini API test failed: {e}")
        return None

if __name__ == "__main__":
    async def main():
        print("🚀 Starting LLM Performance Analysis...")
        print(f"🕐 Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print()
        
        # 基本性能测试
        basic_results = await test_llm_performance()
        
        # Gemini特定测试
        gemini_results = await analyze_gemini_specific()
        
        print("\n" + "=" * 50)
        print("🎯 Final Analysis Summary:")
        print("=" * 50)
        
        if basic_results['performance_acceptable']:
            print("✅ Overall performance is acceptable")
        else:
            print("⚠️ Performance issues detected - see suggestions above")
        
        if gemini_results:
            print(f"📊 Gemini API Breakdown:")
            print(f"   Client creation: {gemini_results['creation_time']:.3f}s")
            print(f"   API call: {gemini_results['api_call_time']:.3f}s")
            print(f"   Total: {gemini_results['total_time']:.3f}s")
            
            if gemini_results['api_call_time'] > 2.0:
                print("💡 Gemini API is slow - this might be due to:")
                print("   - Cold start latency")
                print("   - Network latency to Google servers")
                print("   - API rate limiting")
                print("   - Model loading time on Google's side")
        
        print("\n🎉 Analysis complete!")
    
    # 运行异步主函数
    asyncio.run(main())
