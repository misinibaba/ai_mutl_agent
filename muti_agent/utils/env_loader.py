"""
Environment Variable Loader

环境变量加载器，支持多种方式加载配置：
1. 系统环境变量
2. .env 文件
3. 硬编码配置（开发用）
"""

import os
from typing import Dict, Optional

def load_env_file(file_path: str = ".env") -> Dict[str, str]:
    """
    加载.env文件中的环境变量
    
    Args:
        file_path: .env文件路径
        
    Returns:
        环境变量字典
    """
    env_vars = {}
    
    if not os.path.exists(file_path):
        return env_vars
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                # 跳过注释和空行
                if not line or line.startswith('#'):
                    continue
                
                # 解析 KEY=VALUE 格式
                if '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    env_vars[key] = value
    
    except Exception as e:
        print(f"Warning: Failed to load .env file: {e}")
    
    return env_vars

def ensure_google_api_key() -> Optional[str]:
    """
    确保Google API密钥可用
    
    优先级：
    1. 系统环境变量
    2. .env文件
    3. 硬编码配置（开发用）
    
    Returns:
        Google API密钥或None
    """
    # 1. 检查系统环境变量
    api_key = os.getenv("GOOGLE_API_KEY")
    if api_key:
        print("✅ 使用系统环境变量中的GOOGLE_API_KEY")
        return api_key
    
    # 2. 检查.env文件
    env_vars = load_env_file()
    if "GOOGLE_API_KEY" in env_vars:
        api_key = env_vars["GOOGLE_API_KEY"]
        print("✅ 使用.env文件中的GOOGLE_API_KEY")
        # 设置到环境变量中
        os.environ["GOOGLE_API_KEY"] = api_key
        return api_key
    
    # 3. 硬编码配置（开发用）
    # 注意：生产环境中应该移除这个
    hardcoded_key = "AIzaSyCrhhWbMuF0tI1_BwjA4YJozO3N7srrYXg"
    if hardcoded_key:
        print("⚠️ 使用硬编码的GOOGLE_API_KEY（仅开发用）")
        os.environ["GOOGLE_API_KEY"] = hardcoded_key
        return hardcoded_key
    
    return None

def setup_environment():
    """
    设置完整的环境配置
    """
    print("🔧 正在设置环境配置...")
    
    # 加载.env文件
    env_vars = load_env_file()
    for key, value in env_vars.items():
        if key not in os.environ:  # 不覆盖已有的环境变量
            os.environ[key] = value
            print(f"✅ 设置环境变量: {key}")
    
    # 确保关键的API密钥
    google_key = ensure_google_api_key()
    if not google_key:
        print("❌ 未找到GOOGLE_API_KEY，请设置环境变量或创建.env文件")
        return False
    
    # 设置默认的LLM提供商
    if not os.getenv("LLM_PROVIDER"):
        os.environ["LLM_PROVIDER"] = "gemini"
        print("✅ 设置默认LLM提供商: gemini")
    
    print("🎉 环境配置完成")
    return True

def create_env_file_template():
    """
    创建.env文件模板
    """
    template = """# AI Agent Demo Environment Configuration

# Google Gemini API Configuration (Required)
GOOGLE_API_KEY=your_google_api_key_here

# LLM Provider Configuration
LLM_PROVIDER=gemini

# Optional: OpenAI Configuration
# OPENAI_API_KEY=your_openai_api_key_here
# OPENAI_BASE_URL=https://api.openai.com/v1

# Optional: Model Configuration
# GEMINI_MODEL_NAME=default
# OPENAI_MODEL_NAME=default

# Optional: Local Model Configuration (currently disabled)
# LOCAL_MODEL_NAME=default
"""
    
    if not os.path.exists(".env"):
        try:
            with open(".env", 'w', encoding='utf-8') as f:
                f.write(template)
            print("✅ 创建了.env文件模板，请填入您的API密钥")
            return True
        except Exception as e:
            print(f"❌ 创建.env文件失败: {e}")
            return False
    else:
        print("ℹ️ .env文件已存在")
        return True

if __name__ == "__main__":
    # 测试环境加载
    print("🧪 测试环境变量加载...")
    success = setup_environment()
    
    if success:
        print("\n📊 当前环境变量:")
        print(f"  GOOGLE_API_KEY: {'✅ 已设置' if os.getenv('GOOGLE_API_KEY') else '❌ 未设置'}")
        print(f"  LLM_PROVIDER: {os.getenv('LLM_PROVIDER', '未设置')}")
        print(f"  OPENAI_API_KEY: {'✅ 已设置' if os.getenv('OPENAI_API_KEY') else '❌ 未设置'}")
    else:
        print("❌ 环境配置失败")
        create_env_file_template()
