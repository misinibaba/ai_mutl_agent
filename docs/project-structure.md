# 项目结构文档

## 📁 项目概览

本项目是一个基于多代理架构的AI系统，支持ReAct和Plan-And-Execute两种推理模式。

```
ai-agent-demo/
├── 📂 app/                     # 原始应用模块 (向后兼容)
├── 📂 muti_agent/              # 多代理系统核心
│   ├── 📂 core/                # 核心组件
│   ├── 📂 engines/             # 推理引擎
│   ├── 📂 agents/              # 专业代理
│   ├── 📂 utils/               # 工具模块
│   └── 📂 lead_agent/          # Lead Agent
├── 📂 data/                    # 数据和提示词模板
├── 📂 docs/                    # 文档
└── 📂 qdrant_data/             # 向量数据库
```

## 🏗️ 核心架构

### 1. Lead Agent (主控制器)
**位置**: `muti_agent/lead_agent/multi_agent_lead.py`

**职责**:
- HTTP API接口服务
- Sub-Agent进程管理
- 工具注册和调度
- 推理引擎协调

**API端点**:
```
GET  /health           - 健康检查和配置信息
POST /rag              - RAG智能问答
POST /code             - 代码生成和文件操作
POST /web/search       - 联网搜索
POST /web/page         - 网页内容获取
GET  /web/news/{query} - 新闻搜索
GET  /web/weather/{city} - 天气查询
POST /react            - ReAct推理模式
POST /plan-execute     - Plan-And-Execute规划模式
```

### 2. 核心组件 (Core)
**位置**: `muti_agent/core/`

#### SimpleMCPClient
- **文件**: `simple_mcp_client.py`
- **功能**: MCP协议客户端，负责与Sub-Agent通信
- **特性**: 
  - JSON-RPC over stdio
  - 异步通信
  - 超时保护
  - 错误处理

### 3. 推理引擎 (Engines)
**位置**: `muti_agent/engines/`

#### ReAct Engine
- **文件**: `react_engine.py`
- **功能**: 实现ReAct (Reasoning and Acting) 推理模式
- **特性**:
  - 思考-行动-观察循环
  - 动态工具调用
  - 多轮推理
  - 适合中等复杂度任务

#### Plan-And-Execute Engine  
- **文件**: `plan_execute_engine.py`
- **功能**: 实现Plan-And-Execute智能规划模式
- **特性**:
  - 预先制定详细计划
  - 按步骤执行
  - 动态重规划
  - 适合高复杂度任务

### 4. 专业代理 (Agents)
**位置**: `muti_agent/agents/`

#### RAG Agent
- **文件**: `smart_rag_mcp_server.py`
- **功能**: 智能问答和知识库检索
- **工具**:
  - `qdrant-docs`: 企业知识库查询
  - `internet-search`: 内部搜索

#### Code Agent
- **文件**: `code_agent_mcp_server.py`
- **功能**: 代码生成和文件操作
- **工具**:
  - `write_code`: AI生成代码
  - `write_to_file`: 写入文件
  - `read_file`: 读取文件
  - `list_files`: 列出文件
  - `execute_code`: 执行代码
  - `create_directory`: 创建目录
  - `delete_file`: 删除文件

#### Web Search Agent
- **文件**: `web_search_mcp_server.py`
- **功能**: 联网搜索和信息获取
- **工具**:
  - `web_search`: 联网搜索
  - `get_webpage`: 获取网页内容
  - `search_news`: 搜索新闻
  - `get_weather`: 获取天气

### 5. 工具模块 (Utils)
**位置**: `muti_agent/utils/`

#### 配置管理
- **文件**: `config.py`
- **功能**: 统一配置管理
- **内容**:
  - Agent命令配置
  - LLM提供商配置
  - API端口配置
  - 超时配置
  - 环境检查

## 🔧 配置系统

### LLM配置
**支持的提供商**:
- **Gemini**: Google Gemini API (默认)
- **OpenAI**: OpenAI API
- **Local**: 本地模型 (已禁用)

**环境变量**:
```bash
export LLM_PROVIDER=gemini        # 或 openai
export GOOGLE_API_KEY=your_key    # Gemini API密钥
export OPENAI_API_KEY=your_key    # OpenAI API密钥
```

### Agent配置
**默认端口**: 8092
**MCP超时**: 120秒
**步骤超时**: 300秒

## 🚀 启动方式

### 1. 环境准备
```bash
source /home/eddy/.virtualenvs/ai-agent-demo/bin/activate
export GOOGLE_API_KEY=your_api_key
```

### 2. 启动服务
```bash
python -m muti_agent.lead_agent.multi_agent_lead
```

### 3. 健康检查
```bash
curl http://127.0.0.1:8092/health
```

## 📊 数据流

```mermaid
graph TD
    A[HTTP请求] --> B[Lead Agent]
    B --> C{推理模式}
    C -->|ReAct| D[ReAct Engine]
    C -->|Plan-Execute| E[Plan-Execute Engine]
    D --> F[工具注册表]
    E --> F
    F --> G[RAG Agent]
    F --> H[Code Agent]
    F --> I[Web Agent]
    G --> J[MCP Client]
    H --> J
    I --> J
    J --> K[工具执行]
    K --> L[返回结果]
```

## 🎯 设计原则

### 1. 模块化设计
- 每个组件职责单一
- 松耦合架构
- 可扩展性强

### 2. 配置驱动
- 统一配置管理
- 环境变量配置
- 运行时切换

### 3. 错误处理
- 优雅降级
- 详细错误信息
- 超时保护

### 4. 性能优化
- 持久化连接
- 模型复用
- 并发处理

## 🔮 扩展指南

### 添加新的Agent
1. 在`muti_agent/agents/`创建新的MCP服务器
2. 在`muti_agent/utils/config.py`中添加命令配置
3. 在Lead Agent中注册新的代理

### 添加新的推理引擎
1. 在`muti_agent/engines/`创建新引擎
2. 实现统一接口
3. 在Lead Agent中添加新端点

### 添加新的工具
1. 在相应Agent中实现工具函数
2. 使用`@mcp.tool`装饰器注册
3. 更新工具文档

## 📈 性能特性

### 优化措施
- **持久化连接**: Sub-Agent进程只启动一次
- **模型缓存**: LLM模型加载后复用
- **并发处理**: 支持多个请求并发处理
- **超时控制**: 防止长时间阻塞

### 性能指标
- **启动时间**: ~20秒 (包含模型加载)
- **响应时间**: 2-10秒 (取决于任务复杂度)
- **并发能力**: 支持多个客户端同时访问
- **内存使用**: 优化后显著降低

## 🔒 安全考虑

### 文件操作安全
- 路径验证
- 文件类型限制
- 权限检查

### 代码执行安全
- 沙箱环境
- 超时限制
- 资源控制

### API安全
- 输入验证
- 错误处理
- 日志记录

---

**最后更新**: 2024年1月
**版本**: v2.0 (重构版)
**维护者**: AI Agent Team
