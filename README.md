# AI Agent Demo - 多代理AI系统

一个基于MCP (Model Context Protocol) 的智能多代理系统，实现了Lead Agent与多个专业化Sub-Agent之间的协调通信，支持RAG问答、代码生成、联网搜索和智能规划等功能。

## 最新更新 (2024)

- 完整系统重构 - 从单体应用升级为模块化多代理架构  
- 环境变量自动配置 - 智能加载API密钥，支持多种配置方式  
- ReAct推理模式 - 实现思考-行动循环的智能决策  
- Plan-And-Execute模式 - 支持复杂任务的智能规划和执行  
- 持久化Sub-Agent - 优化性能，避免重复模型加载  
- 代码组织优化 - 模块化结构，易于维护和扩展  

## 系统架构

```
┌─────────────────┐    HTTP     ┌──────────────────────────────────┐
│   Frontend      │────────────▶│        Lead Agent                │
│   /Client       │             │     (FastAPI:8092)               │
└─────────────────┘             │  ┌─────────────────────────────┐  │
                                │  │     ReAct Engine            │  │
                                │  │  ┌─────────────────────────┐│  │
                                │  │  │  Plan-Execute Engine    ││  │
                                │  │  └─────────────────────────┘│  │
                                │  └─────────────────────────────┘  │
                                └──────────────────┬───────────────┘
                                                   │ MCP Protocol
                                                   │ (stdio)
                        ┌──────────────────────────┼──────────────────────────┐
                        │                          │                          │
                        ▼                          ▼                          ▼
                ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
                │   RAG Agent      │    │   Code Agent     │    │   Web Agent      │
                │                  │    │                  │    │                  │
                │ Tools:           │    │ Tools:           │    │ Tools:           │
                │ - qdrant-docs    │    │ - write_code     │    │ - web_search     │
                │ - internet-search│    │ - write_to_file  │    │ - get_webpage    │
                │                  │    │ - read_file      │    │ - search_news    │
                │                  │    │ - execute_code   │    │ - get_weather    │
                └──────────────────┘    └──────────────────┘    └──────────────────┘
```

## 项目结构

```
├── muti_agent/                    # 多代理系统核心
│   ├── core/                     # 核心模块
│   │   ├── llm/                 # LLM配置和管理
│   │   ├── memory/              # 长期记忆管理
│   │   ├── storage/             # 向量存储
│   │   ├── simple_mcp_client.py # MCP客户端
│   │   └── smart_rag.py         # RAG核心功能
│   ├── engines/                  # 推理引擎
│   │   ├── react_engine.py     # ReAct推理引擎
│   │   └── plan_execute_engine.py # 规划执行引擎
│   ├── agents/                   # 专业化代理
│   │   ├── smart_rag_mcp_server.py    # RAG代理
│   │   ├── code_agent_mcp_server.py   # 代码代理
│   │   └── web_search_mcp_server.py   # 搜索代理
│   ├── lead_agent/              # 领导代理
│   │   └── multi_agent_lead.py  # 主控制器
│   └── utils/                   # 工具集
│       ├── config.py           # 配置管理
│       ├── env_loader.py       # 环境加载器
│       └── ingest.py           # 数据摄取
├── data/                        # 数据和模板
│   ├── prompt_template.py      # ReAct提示模板
│   └── plan_prompts.py         # 规划提示模板
├── docs/                        # 文档
│   ├── mcp-troubleshooting.md  # MCP故障排除
│   ├── environment-setup-guide.md # 环境配置指南
│   ├── llm-configuration-guide.md # LLM配置指南
│   ├── plan-and-execute-guide.md  # 规划执行指南
│   └── project-structure.md    # 项目结构说明
├── main.py                      # 主入口 (兼容性)
├── main_multi_agent.py         # 新主入口 (推荐)
├── manage_llm.py               # LLM管理工具
├── .env                        # 环境变量配置
└── requirements.txt            # 依赖管理
```

## 启动文件说明

### 为什么有两个 main 文件？

我们提供了两个启动文件来确保向后兼容性和最佳用户体验：

| 文件 | 用途 | 推荐度 | 说明 |
|------|------|--------|------|
| **main_multi_agent.py** | 新主入口 | 推荐 | 直接启动多代理系统，最佳性能 |
| **main.py** | 兼容入口 | 兼容 | 为保持兼容性，会重定向到新系统 |

### 选择建议

- 新用户：直接使用 `python main_multi_agent.py`
- 升级用户：可以继续使用 `python main.py`，系统会自动处理
- 开发者：推荐使用 `python main_multi_agent.py` 获得最佳体验

## 快速开始

### 1. 环境准备

```bash
# 激活虚拟环境
source /home/eddy/.virtualenvs/ai-agent-demo/bin/activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置API密钥

**方式一：使用.env文件 (推荐)**
```bash
# 创建.env文件 (已自动生成)
cat .env
# GOOGLE_API_KEY=your_api_key_here
# LLM_PROVIDER=gemini
```

**方式二：环境变量**
```bash
export GOOGLE_API_KEY=your_google_api_key_here
export LLM_PROVIDER=gemini
```

### 3. 启动系统

**推荐方式：使用新主入口**
```bash
python main_multi_agent.py
```

**兼容方式：使用原主入口**
```bash
python main.py  # 会自动重定向到新系统
```

**高级方式：直接启动Lead Agent**
```bash
python -m muti_agent.lead_agent.multi_agent_lead
```

服务将在 `http://localhost:8092` 启动

### 4. 验证系统状态

```bash
# 检查服务健康状态
curl -s http://127.0.0.1:8092/health | python -m json.tool

# 查看API文档
open http://127.0.0.1:8092/docs
```

## 功能测试

### 基础功能测试

#### 1. RAG知识库查询
```bash
curl -X POST http://127.0.0.1:8092/rag \
  -H 'Content-Type: application/json' \
  -d '{
    "query": "介绍一下多代理系统的架构",
    "user_id": "user-test", 
    "top_k": 3
  }'
```

#### 2. 代码生成和文件操作
```bash
curl -X POST http://127.0.0.1:8092/code \
  -H 'Content-Type: application/json' \
  -d '{
    "task": "创建一个Python函数计算斐波那契数列",
    "language": "python"
  }'
```

#### 3. 联网搜索
```bash
# 网页搜索
curl -X GET "http://127.0.0.1:8092/web/search?query=最新的AI技术发展&max_results=3"

# 获取网页内容
curl -X GET "http://127.0.0.1:8092/web/page?url=https://example.com"

# 新闻搜索
curl -X GET "http://127.0.0.1:8092/web/news/人工智能"

# 天气查询
curl -X GET "http://127.0.0.1:8092/web/weather/北京"
```

### 高级功能测试

#### 4. ReAct推理模式
```bash
curl -X POST http://127.0.0.1:8092/react \
  -H 'Content-Type: application/json' \
  -d '{
    "task": "帮我查找最新的Python机器学习库，并创建一个示例代码",
    "max_steps": 5
  }'
```

#### 5. Plan-And-Execute智能规划
```bash
curl -X POST http://127.0.0.1:8092/plan-execute \
  -H 'Content-Type: application/json' \
  -d '{
    "task": "研究并实现一个简单的聊天机器人，包括搜索资料、编写代码和测试",
    "max_steps": 10,
    "max_replan_attempts": 2
  }'
```

## 核心特性

### Lead Agent (领导代理)
- 职责：HTTP接口服务，智能任务分发，多代理协调
- 技术栈：FastAPI + 自定义MCP客户端 + ReAct/Plan-Execute引擎
- 端口：8092
- 核心能力：
  - RAG智能问答 - 基于向量数据库的知识检索
  - 代码生成执行 - 智能代码生成和文件操作
  - 联网信息获取 - 实时搜索、新闻、天气等
  - ReAct推理 - 思考-行动循环的复杂任务处理
  - 智能规划执行 - 复杂任务的分解、规划和动态调整

### Sub-Agent (专业代理)

#### RAG Agent
- 功能：知识库查询、长期记忆管理
- 工具：`qdrant-docs`, `internet-search`
- 技术：Qdrant向量数据库 + 智能检索

#### Code Agent  
- 功能：代码生成、文件操作、代码执行
- 工具：`write_code`, `write_to_file`, `read_file`, `execute_code`
- 安全：路径验证、代码沙箱执行

#### Web Agent
- 功能：联网搜索、网页抓取、实时信息
- 工具：`web_search`, `get_webpage`, `search_news`, `get_weather`
- 技术：DuckDuckGo搜索 + BeautifulSoup网页解析

### 推理引擎

#### ReAct Engine
- 模式：Reasoning (推理) + Acting (行动)
- 流程：问题分析 → 工具选择 → 执行行动 → 结果评估 → 循环
- 适用：中等复杂度的单一目标任务

#### Plan-Execute Engine  
- 模式：Planning (规划) + Execution (执行) + Replanning (重规划)
- 流程：任务分解 → 制定计划 → 逐步执行 → 动态调整
- 适用：复杂的多步骤、多目标任务

### MCP通信协议
- 协议版本：2024-11-05
- 通信流程：
  1. `initialize` - 初始化连接
  2. `notifications/initialized` - 初始化完成通知
  3. `tools/list` - 列出可用工具
  4. `tools/call` - 调用具体工具

## 管理工具

### LLM配置管理
```bash
# 查看当前LLM配置
python manage_llm.py info

# 测试LLM连接
python manage_llm.py test

# 切换LLM提供商
python manage_llm.py switch gemini  # 或 openai
```

### 环境诊断
```bash
# 测试环境配置
python muti_agent/utils/env_loader.py

# 数据摄取（如需要）
python muti_agent/utils/ingest.py
```

### 服务管理
```bash
# 启动服务
python main_multi_agent.py

# 停止服务
pkill -f multi_agent_lead

# 重启服务
pkill -f multi_agent_lead && sleep 3 && python main_multi_agent.py &
```

## 使用指南

### 基础使用流程

1. 启动系统
   ```bash
   python main_multi_agent.py
   ```

2. 验证状态
   ```bash
   curl -s http://127.0.0.1:8092/health | python -m json.tool
   ```

3. 选择使用模式：
   - 简单查询 → 使用RAG接口
   - 代码任务 → 使用Code接口
   - 信息搜索 → 使用Web接口
   - 复杂推理 → 使用ReAct模式
   - 复杂规划 → 使用Plan-Execute模式

### 使用场景示例

#### 场景1：知识查询
```bash
# 查询系统相关知识
curl -X POST http://127.0.0.1:8092/rag \
  -H 'Content-Type: application/json' \
  -d '{"query": "如何添加新的代理？", "user_id": "user1"}'
```

#### 场景2：代码开发
```bash
# 生成代码
curl -X POST http://127.0.0.1:8092/code \
  -H 'Content-Type: application/json' \
  -d '{"task": "创建一个REST API服务器", "language": "python"}'
```

#### 场景3：信息搜索
```bash
# 搜索最新信息
curl -X GET "http://127.0.0.1:8092/web/search?query=人工智能最新进展"
```

#### 场景4：复杂任务处理
```bash
# 使用ReAct处理复杂任务
curl -X POST http://127.0.0.1:8092/react \
  -H 'Content-Type: application/json' \
  -d '{"task": "研究并总结2024年AI发展趋势，然后生成一份报告"}'
```

#### 场景5：项目级任务
```bash
# 使用Plan-Execute处理项目级任务
curl -X POST http://127.0.0.1:8092/plan-execute \
  -H 'Content-Type: application/json' \
  -d '{"task": "设计并实现一个微服务架构的在线商城系统"}'
```

## 开发指南

### 添加新的Sub-Agent

1. 创建Sub-Agent文件：
```python
# muti_agent/sub_agents/new_agent.py
from mcp.server import FastMCP
from mcp.types import TextContent

mcp = FastMCP(name="new-agent")

@mcp.tool(name="new-tool", description="新工具描述")
async def new_tool(param: str) -> List[TextContent]:
    # 实现工具逻辑
    return [TextContent(type="text", text=f"处理结果: {param}")]

def main():
    mcp.run("stdio")

if __name__ == "__main__":
    main()
```

2. 在Lead Agent中添加端点：
```python
@app.post("/lead/new-feature")
async def lead_new_feature(req: NewRequest):
    async with SimpleMCPClient(NEW_AGENT_CMD, cwd=PROJECT_ROOT, env=env) as client:
        await client.initialize()
        result = await client.call_tool("new-tool", {"param": req.param})
        return {"result": parse_result(result)}
```

### 扩展现有工具

修改`muti_agent/sub_agents/smart_rag_mcp_server.py`中的工具实现：

```python
@mcp.tool(name="qdrant-docs")
async def qdrant_docs_tool(query: str, user_id: str = "anonymous", top_k: int = 5):
    # 恢复完整的RAG实现
    from app.memory import QdrantConversationMemory
    from app.smart_rag import smart_rag_local_with_memory
    
    # 实现完整的RAG逻辑
    memory = QdrantConversationMemory()
    context = memory.build_context_block(user_id, query, top_k)
    result = smart_rag_local_with_memory(query, context)
    
    return [TextContent(type="text", text=result)]
```

## 故障排除

### 常见问题

1. MCP连接超时
   - 检查Sub-Agent进程是否正常启动
   - 验证MCP协议格式是否正确
   - 参考：[MCP问题排查指南](docs/mcp-troubleshooting.md)

2. 工具调用失败
   - 检查工具名称是否匹配
   - 验证参数格式是否符合schema
   - 查看Sub-Agent日志输出

3. 导入错误
   - 确保虚拟环境已激活
   - 检查依赖是否完整安装
   - 验证PYTHONPATH设置

### 调试命令

```bash
# 测试Sub-Agent是否能正常运行
timeout 5s python -m muti_agent.sub_agents.smart_rag_mcp_server < /dev/null

# 测试MCP协议通信
python test_mcp_protocol.py

# 直接测试MCP通信
python test_direct_mcp.py
```

## 性能监控

### 日志级别
- Lead Agent: INFO级别，包含请求响应时间
- Sub-Agent: CRITICAL级别，避免输出污染MCP协议

### 关键指标
- MCP连接建立时间
- 工具调用响应时间
- Sub-Agent进程生命周期

## 文档资源

### 详细文档
- [环境配置指南](docs/environment-setup-guide.md) - 环境变量和API密钥配置
- [LLM配置指南](docs/llm-configuration-guide.md) - 支持的LLM提供商配置
- [Plan-And-Execute指南](docs/plan-and-execute-guide.md) - 智能规划模式详解
- [项目结构说明](docs/project-structure.md) - 代码组织和模块说明
- [MCP故障排除](docs/mcp-troubleshooting.md) - 常见问题和解决方案
- [系统集成总结](docs/integration-summary.md) - 架构升级和集成说明

### API文档
启动服务后访问：`http://127.0.0.1:8092/docs`

## 版本历史

### v2.0 (2024-当前) - 多代理架构
- 完整重构为多代理系统
- 实现ReAct和Plan-Execute推理模式  
- 添加代码生成和Web搜索代理
- 优化性能和稳定性
- 完善文档和管理工具

### v1.0 (2024-早期) - 单体应用
- 基础RAG功能
- 向量数据库集成
- 基本的LLM集成

## 未来规划

### 即将推出
1. Web UI界面 - 提供友好的图形界面
2. 监控面板 - 实时系统状态和性能监控
3. 插件系统 - 支持第三方代理插件
4. 多语言支持 - 支持更多编程语言的代理

### 长期目标
1. 云原生部署 - 支持Kubernetes和Docker部署
2. 分布式架构 - 支持跨机器的代理部署
3. 自学习能力 - 基于使用反馈的自动优化
4. 企业级功能 - 权限管理、审计日志、SLA保证

## 贡献指南

1. Fork项目
2. 创建功能分支：`git checkout -b feature/new-agent`
3. 提交更改：`git commit -am 'Add new agent'`
4. 推送分支：`git push origin feature/new-agent`
5. 创建Pull Request

## 许可证

MIT License

## 支持

如果您在使用过程中遇到问题，请：

1. 查看[MCP问题排查指南](docs/mcp-troubleshooting.md)
2. 检查项目Issues
3. 创建新的Issue描述问题

---

**注意**：本项目目前Sub-Agent中的RAG功能为简化实现，完整功能正在开发中。
