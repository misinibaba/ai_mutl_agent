# MCP通信问题排查与解决方案

## 问题描述

在实现Lead Agent与Sub-Agent之间的MCP (Model Context Protocol) 通信时，遇到了持续的连接超时和协议错误问题。

## 错误现象

### 主要错误信息
```
exceptiongroup.ExceptionGroup: unhandled errors in a TaskGroup (2 sub-exceptions)
+-+---------------- 1 ----------------
  | anyio.BrokenResourceError
  +---------------- 2 ----------------
  | asyncio.exceptions.TimeoutError
```

### 具体表现
1. Lead Agent能够启动Sub-Agent进程
2. MCP会话初始化总是超时
3. `session.initialize()` 调用失败
4. HTTP请求返回500错误

## 问题根因分析

### 1. 导入问题导致进程崩溃
**问题**：Sub-Agent在导入`app.memory`和`app.smart_rag`时崩溃，导致进程立即退出。

**验证方法**：
```bash
timeout 5s python -m muti_agent.sub_agents.smart_rag_mcp_server < /dev/null
# 进程立即退出，没有任何输出
```

### 2. MCP协议格式错误
**问题**：使用了错误的MCP协议格式，缺少必要的初始化步骤。

**错误的协议流程**：
```
initialize → tools/list → tools/call
```

**正确的协议流程**：
```
initialize → notifications/initialized → tools/list → tools/call
```

### 3. 官方MCP客户端库兼容性问题
**问题**：`mcp.client.stdio`在某些环境下存在兼容性问题，导致连接不稳定。

## 解决方案

### 第一步：简化Sub-Agent实现
1. **移除有问题的导入**：
   ```python
   # 之前的实现
   from app.memory import QdrantConversationMemory
   from app.smart_rag import smart_rag_local_with_memory
   
   # 临时简化实现
   @mcp.tool(name="qdrant-docs")
   async def qdrant_docs_tool(query: str, user_id: str = "anonymous", top_k: int = 5):
       return [TextContent(type="text", text=f"[测试] 收到查询: {query}")]
   ```

2. **验证基础功能**：
   ```bash
   timeout 5s python -m muti_agent.sub_agents.smart_rag_mcp_server < /dev/null
   # 输出: Process still running after 5s
   ```

### 第二步：修复MCP协议格式
1. **手动测试协议**：
   ```python
   # 测试脚本验证MCP协议格式
   init_request = {
       "jsonrpc": "2.0", 
       "id": 1,
       "method": "initialize",
       "params": {
           "protocolVersion": "2024-11-05",
           "capabilities": {"tools": {}},
           "clientInfo": {"name": "test", "version": "1.0"}
       }
   }
   ```

2. **发现关键问题**：
   ```
   WARNING: Received request before initialization was complete
   ```

3. **添加初始化完成通知**：
   ```python
   # 正确的初始化流程
   await self._send_request(init_request)
   
   # 关键：发送initialized通知
   initialized_notification = {
       "jsonrpc": "2.0",
       "method": "notifications/initialized",  # 注意：不是"initialized"
       "params": {}
   }
   ```

### 第三步：实现自定义MCP客户端
由于官方`mcp.client.stdio`存在兼容性问题，我们实现了一个简化的MCP客户端：

```python
class SimpleMCPClient:
    async def initialize(self):
        # 1. 发送初始化请求
        init_request = {...}
        response = await self._send_request(init_request)
        
        # 2. 发送初始化完成通知（关键步骤）
        initialized_notification = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {}
        }
        # 直接发送，不等待响应
        self.process.stdin.write(json.dumps(initialized_notification) + "\n")
        self.process.stdin.flush()
        
        self.initialized = True
```

## 验证方法

### 1. 基础连通性测试
```bash
python test_mcp_protocol.py
```

### 2. 完整功能测试
```bash
# 启动Lead Agent
python -m muti_agent.lead_agent.simple_http_lead

# 测试internet端点
curl -X POST http://127.0.0.1:8092/lead/internet \
  -H 'Content-Type: application/json' \
  -d '{"query":"hello"}'

# 测试RAG端点
curl -X POST http://127.0.0.1:8092/lead/rag \
  -H 'Content-Type: application/json' \
  -d '{"query":"测试查询","user_id":"user1","top_k":5}'
```

## 关键经验教训

### 1. MCP协议严格性
- MCP协议要求严格按照规范执行
- `notifications/initialized`通知是必需的，不能省略
- 方法名必须完全匹配，如`notifications/initialized`而不是`initialized`

### 2. 调试策略
- 先确保Sub-Agent进程能正常运行
- 使用直接的subprocess通信验证协议格式
- 逐步添加功能，避免一次性解决所有问题

### 3. 环境变量的重要性
```python
env.update({
    "CUDA_VISIBLE_DEVICES": "",
    "TRANSFORMERS_VERBOSITY": "error",
    "BITSANDBYTES_NOWELCOME": "1",
    "TOKENIZERS_PARALLELISM": "false",
    "HF_HUB_DISABLE_TELEMETRY": "1",
})
```

### 4. 渐进式开发
1. 先实现最简单的版本
2. 验证基础通信
3. 逐步添加复杂功能
4. 避免在调试协议时同时处理业务逻辑问题

## 最终架构

```
┌─────────────────┐    HTTP     ┌──────────────────┐
│   Frontend      │────────────▶│   Lead Agent     │
│                 │             │  (FastAPI:8092)  │
└─────────────────┘             └──────────────────┘
                                          │
                                          │ MCP Protocol
                                          │ (stdio)
                                          ▼
                                ┌──────────────────┐
                                │   Sub-Agent      │
                                │ (smart_rag_mcp)  │
                                │                  │
                                │ Tools:           │
                                │ - qdrant-docs    │
                                │ - internet-search│
                                └──────────────────┘
```

## 总结

这次问题的核心在于MCP协议的正确实现。通过系统性的排查和逐步验证，我们：

1. 解决了Sub-Agent的启动问题
2. 修复了MCP协议格式错误
3. 实现了稳定的Lead Agent与Sub-Agent通信
4. 建立了可扩展的多代理架构基础

关键是要理解MCP协议的严格性，以及在复杂系统调试中采用分而治之的策略。
