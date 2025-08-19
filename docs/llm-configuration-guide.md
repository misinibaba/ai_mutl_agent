# LLM配置指南

本指南介绍如何在本地模型和OpenAI API之间切换LLM提供商。

## 🎯 概述

系统现在支持三种LLM提供商：
- **本地模型**：使用本地部署的Qwen模型
- **OpenAI API**：使用OpenAI的GPT模型
- **Google Gemini API**：使用Google的Gemini模型（推荐，免费额度较多）

## 🔧 配置方式

### 方式1：环境变量配置

```bash
# 使用本地模型（默认）
export LLM_PROVIDER=local
export LOCAL_MODEL_NAME=default  # 可选，默认为default

# 使用OpenAI模型
export LLM_PROVIDER=openai
export OPENAI_API_KEY=your_api_key_here
export OPENAI_MODEL_NAME=gpt-3.5-turbo  # 可选，默认为gpt-3.5-turbo
export OPENAI_BASE_URL=https://api.openai.com/v1  # 可选，自定义API端点

# 使用Google Gemini模型（推荐）
export LLM_PROVIDER=gemini
export GOOGLE_API_KEY=your_api_key_here
export GEMINI_MODEL_NAME=gemini-1.5-flash  # 可选，默认为gemini-1.5-flash-latest
```

### 方式2：代码配置

```python
from app.llm import get_llm

# 使用本地模型
local_llm = get_llm(provider="local", model_name="Qwen2.5-1.5B-Instruct")

# 使用OpenAI模型
openai_llm = get_llm(provider="openai", model_name="gpt-4")

# 使用Gemini模型
gemini_llm = get_llm(provider="gemini", model_name="gemini-1.5-flash")

# 使用默认配置（基于环境变量）
default_llm = get_llm()
```

## 📋 支持的模型

### 本地模型
- `qwen-0.5b`: Qwen1.5-0.5B-Chat
- `Qwen2.5-1.5B-Instruct`: Qwen2.5-1.5B-Instruct
- `default`: 默认使用Qwen2.5-1.5B-Instruct

### OpenAI模型
- `gpt-3.5-turbo`: GPT-3.5 Turbo（默认）
- `gpt-4`: GPT-4
- `gpt-4-turbo`: GPT-4 Turbo
- `gpt-4o`: GPT-4o
- `gpt-4o-mini`: GPT-4o Mini
- `default`: 默认使用gpt-3.5-turbo

### Google Gemini模型
- `gemini-1.5-flash`: Gemini 1.5 Flash（默认，快速且免费额度多）
- `gemini-1.5-pro`: Gemini 1.5 Pro（更强大但额度有限）
- `gemini-pro`: Gemini Pro（旧版本）
- `gemini-1.0-pro`: Gemini 1.0 Pro（旧版本）
- `default`: 默认使用gemini-1.5-flash-latest

## 🛠️ 管理工具

使用`manage_llm.py`脚本进行配置管理：

```bash
# 显示当前配置
python manage_llm.py info

# 测试本地模型
python manage_llm.py test local

# 测试OpenAI模型（需要设置API密钥）
python manage_llm.py test openai

# 测试Gemini模型（需要设置API密钥）
python manage_llm.py test gemini

# 切换到本地模型
python manage_llm.py switch local

# 切换到OpenAI模型
python manage_llm.py switch openai

# 切换到Gemini模型
python manage_llm.py switch gemini
```

## 🚀 快速开始

### 1. 使用本地模型

```bash
# 设置环境变量
export LLM_PROVIDER=local

# 启动服务
python -m muti_agent.lead_agent.simple_http_lead

# 测试RAG接口
curl -X POST http://127.0.0.1:8092/lead/rag \
  -H 'Content-Type: application/json' \
  -d '{"query":"什么是人工智能？","user_id":"test-user","top_k":3}'
```

### 2. 使用OpenAI模型

```bash
# 设置环境变量
export LLM_PROVIDER=openai
export OPENAI_API_KEY=your_api_key_here

# 启动服务
python -m muti_agent.lead_agent.simple_http_lead

# 测试RAG接口
curl -X POST http://127.0.0.1:8092/lead/rag \
  -H 'Content-Type: application/json' \
  -d '{"query":"什么是人工智能？","user_id":"test-user","top_k":3}'
```

### 3. 使用Gemini模型（推荐）

```bash
# 设置环境变量
export LLM_PROVIDER=gemini
export GOOGLE_API_KEY=your_api_key_here

# 启动服务
python -m muti_agent.lead_agent.simple_http_lead

# 测试RAG接口
curl -X POST http://127.0.0.1:8092/lead/rag \
  -H 'Content-Type: application/json' \
  -d '{"query":"什么是人工智能？","user_id":"test-user","top_k":3}'
```

## 📊 配置信息查看

使用代码查看当前配置：

```python
from app.llm import get_current_llm_info

info = get_current_llm_info()
print(f"当前提供商: {info['provider']}")
print(f"当前模型: {info['model_name']}")
print(f"可用提供商: {info['available_providers']}")
```

## 🔄 在RAG系统中的使用

RAG系统会自动使用当前配置的LLM提供商：

```python
from app.smart_rag import smart_rag_local_with_memory
from app.memory import QdrantConversationMemory

# 初始化记忆
memory = QdrantConversationMemory()
context = memory.build_context_block("user_id", "query", 5)

# 执行RAG（会使用当前配置的LLM）
result = smart_rag_local_with_memory("什么是人工智能？", context, 5)
```

## ⚠️ 注意事项

### 本地模型
- 需要足够的GPU内存来加载模型
- 首次加载模型可能需要较长时间
- 推理速度取决于硬件性能

### OpenAI模型
- 需要有效的API密钥
- 需要网络连接
- 会产生API调用费用
- 响应时间取决于网络状况

### 向后兼容性
- 现有代码无需修改，`local_llm`和`llm`变量仍然可用
- 系统默认使用本地模型，保持原有行为

## 🐛 故障排除

### 常见问题

1. **OpenAI API密钥未设置**
   ```
   ValueError: OpenAI API密钥未设置
   ```
   **解决**：设置环境变量`OPENAI_API_KEY`

2. **本地模型加载失败**
   ```
   模型路径不存在或GPU内存不足
   ```
   **解决**：检查模型路径和GPU内存

3. **网络连接问题**
   ```
   OpenAI API连接超时
   ```
   **解决**：检查网络连接或设置`OPENAI_BASE_URL`

### 调试命令

```bash
# 检查当前配置
python manage_llm.py info

# 测试特定提供商
python manage_llm.py test local
python manage_llm.py test openai

# 查看环境变量
env | grep -E "(LLM_|OPENAI_|LOCAL_)"
```

## 📈 性能对比

| 特性 | 本地模型 | OpenAI API |
|------|----------|------------|
| 延迟 | 低（本地推理） | 中等（网络延迟） |
| 成本 | 一次性硬件成本 | 按使用付费 |
| 隐私 | 完全私有 | 数据发送到OpenAI |
| 可用性 | 依赖本地硬件 | 依赖网络连接 |
| 模型更新 | 手动更新 | 自动更新 |

## 🔮 未来扩展

系统设计支持轻松添加新的LLM提供商：
- Anthropic Claude
- Google PaLM
- 其他本地模型（Llama、ChatGLM等）
- 自定义API端点

如需添加新提供商，请参考`app/llm.py`中的实现模式。
