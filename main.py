#!/usr/bin/env python3
"""
Multi-Agent System Main Entry Point (Legacy Compatibility)

为了保持向后兼容，这个文件重定向到新的多代理系统
推荐直接使用: python main_multi_agent.py
"""

if __name__ == "__main__":
    import os
    import sys
    
    print("⚠️  main.py 已重定向到新的多代理系统")
    print("🔄 正在启动多代理AI系统...")
    print("💡 推荐直接使用: python main_multi_agent.py")
    print()
    
    # 确保项目路径在Python路径中
    project_root = os.path.dirname(os.path.abspath(__file__))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    
    # 设置环境配置
    from muti_agent.utils.env_loader import setup_environment
    if not setup_environment():
        print("❌ 环境配置失败，无法启动服务")
        sys.exit(1)
    
    # 重定向到新的多代理系统
    os.system(f"{sys.executable} main_multi_agent.py")

