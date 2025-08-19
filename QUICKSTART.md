# 🚀 AI Agent Demo - 快速开始

## 📋 5分钟快速启动指南

### 1️⃣ 环境准备
```bash
# 激活虚拟环境
source /home/eddy/.virtualenvs/ai-agent-demo/bin/activate

# 确认依赖已安装
pip install -r requirements.txt
```

### 2️⃣ 配置API密钥
```bash
# 方式一：使用.env文件 (推荐)
echo "GOOGLE_API_KEY=your_api_key_here" > .env

# 方式二：环境变量
export GOOGLE_API_KEY=your_api_key_here
```

### 3️⃣ 启动系统
```bash
# 🆕 推荐方式
python main_multi_agent.py

# 🔄 兼容方式
python main.py
```

### 4️⃣ 验证系统
```bash
# 检查健康状态
curl -s http://127.0.0.1:8092/health | python -m json.tool

# 查看API文档
open http://127.0.0.1:8092/docs
```

### 5️⃣ 体验功能
```bash
# RAG智能问答
curl -X POST http://127.0.0.1:8092/rag \
  -H 'Content-Type: application/json' \
  -d '{"query": "介绍一下这个系统", "user_id": "test"}'

# ReAct智能推理
curl -X POST http://127.0.0.1:8092/react \
  -H 'Content-Type: application/json' \
  -d '{"task": "搜索最新AI发展趋势并总结要点"}'
```

## 🎯 核心功能一览

| 功能 | 端点 | 描述 |
|------|------|------|
| 🔍 **RAG问答** | `/rag` | 基于知识库的智能问答 |
| 💻 **代码生成** | `/code` | 智能代码生成和执行 |
| 🌐 **联网搜索** | `/web/*` | 实时信息搜索和获取 |
| 🤔 **ReAct推理** | `/react` | 复杂任务的推理执行 |
| 📋 **智能规划** | `/plan-execute` | 大型任务的分解规划 |

## 🛠️ 管理命令

```bash
# LLM配置管理
python manage_llm.py info        # 查看配置
python manage_llm.py test        # 测试连接
python manage_llm.py switch gemini  # 切换提供商

# 服务管理
pkill -f multi_agent_lead        # 停止服务
python main_multi_agent.py &     # 后台启动

# 环境诊断
python muti_agent/utils/env_loader.py  # 测试环境
```

## ❓ 常见问题

### Q: 为什么有两个main文件？
**A**: `main_multi_agent.py` 是新的推荐入口，`main.py` 保持兼容性会自动重定向。

### Q: API密钥设置失败？
**A**: 
1. 检查 `.env` 文件是否存在且格式正确
2. 运行 `python muti_agent/utils/env_loader.py` 诊断
3. 参考 [环境配置指南](docs/environment-setup-guide.md)

### Q: 服务启动失败？
**A**:
1. 确认端口8092未被占用：`lsof -i :8092`
2. 检查虚拟环境是否激活
3. 查看启动日志中的错误信息

### Q: 代理响应慢？
**A**: 首次启动会加载模型，后续请求会快很多。系统使用持久化代理避免重复加载。

## 📚 更多资源

- 📖 [完整README](README.md) - 详细功能说明
- 🔧 [故障排除](docs/mcp-troubleshooting.md) - 问题解决方案  
- 🤖 [LLM配置](docs/llm-configuration-guide.md) - 模型配置指南
- 🏗️ [架构说明](docs/project-structure.md) - 系统架构详解

---

🎉 **恭喜！您已成功启动AI Agent Demo多代理系统！**

现在可以通过HTTP接口体验RAG问答、代码生成、联网搜索和智能推理等强大功能。
