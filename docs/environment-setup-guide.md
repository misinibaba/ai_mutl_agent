# 环境变量配置指南

## 🔍 问题诊断

### 常见的环境变量问题
在WSL2和Linux环境中，环境变量设置可能遇到以下问题：

1. **子进程继承问题** - Python子进程无法继承父shell的环境变量
2. **虚拟环境隔离** - 虚拟环境可能不继承系统环境变量
3. **进程分离** - 后台进程与当前shell分离，丢失环境变量
4. **重启丢失** - 临时设置的环境变量在重启后丢失

## ✅ 解决方案

我们实现了多层次的环境变量加载机制，确保API密钥在任何情况下都能正确加载。

### 1. 环境变量加载器
**文件**: `muti_agent/utils/env_loader.py`

**加载优先级**:
1. **系统环境变量** (最高优先级)
2. **`.env` 文件** (推荐方式)
3. **硬编码配置** (开发用，仅作备份)

### 2. 自动环境设置
所有启动脚本都会自动调用环境设置：

```python
from muti_agent.utils.env_loader import setup_environment
if not setup_environment():
    print("❌ 环境配置失败，无法启动服务")
    sys.exit(1)
```

## 🛠️ 配置方法

### 方法1: 使用 `.env` 文件 (推荐)

创建项目根目录下的 `.env` 文件：

```bash
# AI Agent Demo Environment Configuration

# Google Gemini API Configuration (Required)
GOOGLE_API_KEY=your_actual_api_key_here

# LLM Provider Configuration
LLM_PROVIDER=gemini

# Optional: OpenAI Configuration
# OPENAI_API_KEY=your_openai_api_key_here
# OPENAI_BASE_URL=https://api.openai.com/v1
```

**优点**:
- ✅ 持久化配置，重启后不丢失
- ✅ 版本控制友好（可以添加到.gitignore）
- ✅ 团队协作方便

### 方法2: 系统环境变量

#### 临时设置（当前会话有效）
```bash
export GOOGLE_API_KEY=your_actual_api_key_here
export LLM_PROVIDER=gemini
```

#### 永久设置（添加到shell配置文件）
```bash
# 添加到 ~/.bashrc 或 ~/.zshrc
echo 'export GOOGLE_API_KEY=your_actual_api_key_here' >> ~/.bashrc
echo 'export LLM_PROVIDER=gemini' >> ~/.bashrc
source ~/.bashrc
```

### 方法3: 虚拟环境激活脚本

编辑虚拟环境的激活脚本：
```bash
# 编辑激活脚本
nano /home/eddy/.virtualenvs/ai-agent-demo/bin/activate

# 在文件末尾添加：
export GOOGLE_API_KEY=your_actual_api_key_here
export LLM_PROVIDER=gemini
```

## 🧪 测试环境配置

### 1. 测试环境加载器
```bash
python muti_agent/utils/env_loader.py
```

**期望输出**:
```
🧪 测试环境变量加载...
🔧 正在设置环境配置...
✅ 使用系统环境变量中的GOOGLE_API_KEY  # 或 .env文件
🎉 环境配置完成

📊 当前环境变量:
  GOOGLE_API_KEY: ✅ 已设置
  LLM_PROVIDER: gemini
  OPENAI_API_KEY: ❌ 未设置
```

### 2. 测试服务启动
```bash
python main_multi_agent.py
```

**期望输出**:
```
🔧 正在设置环境配置...
✅ 使用系统环境变量中的GOOGLE_API_KEY
🎉 环境配置完成
🚀 启动多代理AI系统...
```

### 3. 验证API连接
```bash
curl -s http://127.0.0.1:8092/health | python -m json.tool
```

**检查配置部分**:
```json
{
  "config": {
    "environment_checks": {
      "google_api_key": true,  // 应该为 true
      "virtual_env": true
    }
  }
}
```

## 🔧 故障排除

### 问题1: "Google API密钥未设置"
**症状**: `ValueError: Google API密钥未设置`

**解决步骤**:
1. 检查环境变量: `echo $GOOGLE_API_KEY`
2. 测试环境加载器: `python muti_agent/utils/env_loader.py`
3. 创建或更新 `.env` 文件
4. 重新启动服务

### 问题2: 环境变量在子进程中丢失
**症状**: 主进程有环境变量，子进程没有

**解决方案**:
- ✅ 使用我们的环境加载器（自动解决）
- ✅ 使用 `.env` 文件（推荐）

### 问题3: WSL2中环境变量不持久
**症状**: 重启WSL后环境变量丢失

**解决方案**:
1. 使用 `.env` 文件（推荐）
2. 添加到 `~/.bashrc`
3. 使用虚拟环境激活脚本

### 问题4: 权限问题
**症状**: 无法读取 `.env` 文件

**解决方案**:
```bash
chmod 600 .env  # 设置适当权限
```

## 📋 环境变量清单

### 必需的环境变量
- `GOOGLE_API_KEY` - Google Gemini API密钥

### 可选的环境变量
- `LLM_PROVIDER` - LLM提供商 (默认: gemini)
- `OPENAI_API_KEY` - OpenAI API密钥
- `OPENAI_BASE_URL` - OpenAI API基础URL
- `GEMINI_MODEL_NAME` - Gemini模型名称
- `OPENAI_MODEL_NAME` - OpenAI模型名称

## 🔒 安全建议

1. **不要将API密钥提交到版本控制**
   ```bash
   echo ".env" >> .gitignore
   ```

2. **使用适当的文件权限**
   ```bash
   chmod 600 .env
   ```

3. **定期轮换API密钥**

4. **生产环境使用环境变量而非文件**

## 💡 最佳实践

1. **开发环境**: 使用 `.env` 文件
2. **生产环境**: 使用系统环境变量或容器secrets
3. **团队协作**: 提供 `.env.example` 模板
4. **CI/CD**: 使用encrypted secrets

---

通过这个多层次的环境配置系统，您的API密钥问题应该得到彻底解决！ 🎉
