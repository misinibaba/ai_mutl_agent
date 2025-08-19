#!/usr/bin/env python3
"""
Multi-Agent System Main Entry Point

多代理系统主入口，启动Lead Agent服务
"""

if __name__ == "__main__":
    import os
    import sys
    
    # 确保项目路径在Python路径中
    project_root = os.path.dirname(os.path.abspath(__file__))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    
    # 设置环境配置
    from muti_agent.utils.env_loader import setup_environment
    if not setup_environment():
        print("环境配置失败，无法启动服务")
        sys.exit(1)
    
    # 导入并启动多代理Lead Agent
    from muti_agent.lead_agent.multi_agent_lead import app
    import uvicorn
    from muti_agent.utils.config import DEFAULT_LEAD_AGENT_PORT
    
    print("启动多代理AI系统...")
    print("支持功能:")
    print("  RAG智能问答")
    print("  代码生成和文件操作")
    print("  联网搜索和信息获取")
    print("  ReAct推理模式")
    print("  Plan-And-Execute智能规划")
    print("  动态重规划能力")
    print()
    print(f"服务地址: http://localhost:{DEFAULT_LEAD_AGENT_PORT}")
    print("健康检查: /health")
    print("API文档: /docs")
    print()
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=DEFAULT_LEAD_AGENT_PORT,
        log_level="info"
    )
