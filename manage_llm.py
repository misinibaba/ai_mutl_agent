#!/usr/bin/env python3
"""
LLM配置管理工具

用法:
    python manage_llm.py info                    # 显示当前配置
    python manage_llm.py test local             # 测试本地模型
    python manage_llm.py test openai            # 测试OpenAI模型
    python manage_llm.py test gemini            # 测试Gemini模型
    python manage_llm.py switch local           # 切换到本地模型
    python manage_llm.py switch openai          # 切换到OpenAI模型
    python manage_llm.py switch gemini          # 切换到Gemini模型
"""

import os
import sys
import argparse

# 添加项目路径
sys.path.insert(0, os.getcwd())

def show_info():
    """显示当前LLM配置信息"""
    try:
        from muti_agent.core.llm import get_current_llm_info
        
        print("🔍 当前LLM配置:")
        info = get_current_llm_info()
        
        print(f"  提供商: {info['provider']} ({info['provider_name']})")
        print(f"  模型: {info['model_name']}")
        
        if info['provider'] == 'local':
            print(f"  模型路径: {info['model_path']}")
            print(f"  可用模型: {', '.join(info['available_models'])}")
        elif info['provider'] == 'openai':
            print(f"  API密钥: {'已设置' if info['api_key_set'] else '未设置'}")
            print(f"  基础URL: {info['base_url']}")
            print(f"  可用模型: {', '.join(info['available_models'])}")
            
        print(f"  支持的提供商: {', '.join(info['available_providers'])}")
        
    except Exception as e:
        print(f"❌ 获取配置信息失败: {e}")

def test_provider(provider):
    """测试指定的LLM提供商"""
    try:
        from muti_agent.core.llm import get_llm
        
        print(f"🧪 测试 {provider} LLM...")
        
        if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
            print("❌ OpenAI API密钥未设置")
            print("请设置环境变量: export OPENAI_API_KEY=your_key")
            return False
            
        if provider == "gemini" and not os.getenv("GOOGLE_API_KEY"):
            print("❌ Google API密钥未设置")
            print("请设置环境变量: export GOOGLE_API_KEY=your_key")
            print("获取API密钥：https://makersuite.google.com/app/apikey")
            return False
            
        llm = get_llm(provider=provider)
        print(f"✅ {provider} LLM创建成功")
        print(f"   类型: {type(llm)}")
        
        return True
        
    except Exception as e:
        print(f"❌ {provider} LLM测试失败: {e}")
        return False

def switch_provider(provider):
    """切换LLM提供商"""
    if provider not in ["local", "openai", "gemini"]:
        print(f"❌ 不支持的提供商: {provider}")
        print("支持的提供商: local, openai, gemini")
        return
        
    print(f"🔄 切换到 {provider} LLM...")
    
    # 设置环境变量
    os.environ["LLM_PROVIDER"] = provider
    
    # 验证切换
    if test_provider(provider):
        print(f"✅ 成功切换到 {provider}")
        print("\n💡 要永久保存此配置，请设置环境变量:")
        print(f"   export LLM_PROVIDER={provider}")
        
        if provider == "openai":
            print("   export OPENAI_API_KEY=your_api_key")
        elif provider == "gemini":
            print("   export GOOGLE_API_KEY=your_api_key")
    else:
        print(f"❌ 切换到 {provider} 失败")

def main():
    parser = argparse.ArgumentParser(description="LLM配置管理工具")
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # info命令
    subparsers.add_parser("info", help="显示当前LLM配置")
    
    # test命令
    test_parser = subparsers.add_parser("test", help="测试LLM提供商")
    test_parser.add_argument("provider", choices=["local", "openai", "gemini"], help="要测试的提供商")
    
    # switch命令
    switch_parser = subparsers.add_parser("switch", help="切换LLM提供商")
    switch_parser.add_argument("provider", choices=["local", "openai", "gemini"], help="要切换到的提供商")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
        
    if args.command == "info":
        show_info()
    elif args.command == "test":
        test_provider(args.provider)
    elif args.command == "switch":
        switch_provider(args.provider)

if __name__ == "__main__":
    main()
