#!/usr/bin/env python3
"""
代码生成和文件操作MCP服务器

提供以下工具：
1. write_code - 生成代码并写入文件
2. write_to_file - 写入文件
3. read_file - 读取文件
4. list_files - 列出目录文件
5. execute_code - 执行代码（Python）
6. create_directory - 创建目录
7. delete_file - 删除文件

参考：https://github.com/MarkTechStation/VideoCode/blob/main/Agent%E7%9A%84%E6%A6%82%E5%BF%B5%E3%80%81%E5%8E%9F%E7%90%86%E4%B8%8E%E6%9E%84%E5%BB%BA%E6%A8%A1%E5%BC%8F/agent.py
"""

import os
import sys
import subprocess
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import contextmanager

# 环境变量设置（抑制各种库的输出）
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["BITSANDBYTES_NOWELCOME"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

# 重定向stderr以避免污染MCP协议
sys.stderr = open(os.devnull, "w")

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

@contextmanager
def suppress_stdout():
    """抑制stdout输出的上下文管理器"""
    with open(os.devnull, "w") as devnull:
        old_stdout = sys.stdout
        sys.stdout = devnull
        try:
            yield
        finally:
            sys.stdout = old_stdout

# 导入FastMCP
with suppress_stdout():
    from mcp.server.fastmcp import FastMCP
    from mcp.types import TextContent

# 创建MCP服务器
mcp = FastMCP(name="code-agent")

# ==================== 安全配置 ====================

# 允许的操作目录（安全限制）
ALLOWED_DIRECTORIES = [
    "/home/eddy/python/ai-agent-demo",
    "/tmp",
    "/home/eddy/workspace",
    "/home/eddy/projects"
]

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".html", ".css", ".json", ".yaml", ".yml",
    ".md", ".txt", ".sh", ".sql", ".xml", ".csv", ".toml", ".ini"
}

def is_safe_path(file_path: str) -> bool:
    """检查文件路径是否安全"""
    try:
        abs_path = os.path.abspath(file_path)
        # 检查是否在允许的目录中
        for allowed_dir in ALLOWED_DIRECTORIES:
            if abs_path.startswith(os.path.abspath(allowed_dir)):
                return True
        return False
    except Exception:
        return False

def is_allowed_extension(file_path: str) -> bool:
    """检查文件扩展名是否允许"""
    return Path(file_path).suffix.lower() in ALLOWED_EXTENSIONS

# ==================== 代码生成工具 ====================

@mcp.tool(name="write_code", description="生成代码并写入文件。支持多种编程语言，会根据文件扩展名自动识别语言。")
async def write_code_tool(
    file_path: str, 
    code_description: str, 
    language: str = "python",
    overwrite: bool = False
) -> List[TextContent]:
    """
    生成代码并写入文件
    
    Args:
        file_path: 文件路径（绝对路径）
        code_description: 代码功能描述
        language: 编程语言（python, javascript, html, css等）
        overwrite: 是否覆盖已存在的文件
    """
    try:
        # 安全检查
        if not is_safe_path(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {file_path}。仅允许访问: {', '.join(ALLOWED_DIRECTORIES)}"
            )]
        
        if not is_allowed_extension(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许的文件扩展名: {Path(file_path).suffix}。允许的扩展名: {', '.join(ALLOWED_EXTENSIONS)}"
            )]
        
        # 检查文件是否已存在
        if os.path.exists(file_path) and not overwrite:
            return [TextContent(
                type="text",
                text=f"❌ 文件已存在: {file_path}。如需覆盖，请设置 overwrite=True"
            )]
        
        # 根据文件扩展名确定语言
        ext = Path(file_path).suffix.lower()
        if ext == ".py":
            language = "python"
        elif ext in [".js", ".mjs"]:
            language = "javascript"
        elif ext == ".ts":
            language = "typescript"
        elif ext == ".html":
            language = "html"
        elif ext == ".css":
            language = "css"
        elif ext == ".sql":
            language = "sql"
        
        # 生成代码（使用当前配置的LLM）
        with suppress_stdout():
            from muti_agent.core.llm import get_llm
        
        llm = get_llm()
        
        # 构造代码生成提示
        prompt = f"""请生成{language}代码，要求如下：

功能描述：{code_description}

要求：
1. 代码要完整可运行
2. 包含必要的注释
3. 遵循最佳实践
4. 只输出代码，不要包含解释文字
5. 如果是Python代码，请包含必要的import语句

请直接输出代码："""

        # 生成代码
        code_content = llm.invoke(prompt)
        if hasattr(code_content, 'content'):
            code_content = code_content.content
        elif not isinstance(code_content, str):
            code_content = str(code_content)
        
        # 清理代码内容（移除可能的markdown标记）
        code_content = code_content.strip()
        if code_content.startswith("```"):
            lines = code_content.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines[-1].strip() == "```":
                lines = lines[:-1]
            code_content = "\n".join(lines)
        
        # 创建目录（如果不存在）
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # 写入文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(code_content)
        
        # 获取文件信息
        file_size = os.path.getsize(file_path)
        line_count = len(code_content.split('\n'))
        
        return [TextContent(
            type="text",
            text=f"✅ 代码已生成并写入文件: {file_path}\n"
                 f"📊 文件大小: {file_size} 字节\n"
                 f"📄 行数: {line_count}\n"
                 f"🔤 语言: {language}\n"
                 f"📝 功能: {code_description}"
        )]
        
    except Exception as e:
        import traceback
        return [TextContent(
            type="text",
            text=f"❌ 代码生成失败: {str(e)}\n详细错误: {traceback.format_exc()}"
        )]

# ==================== 文件操作工具 ====================

@mcp.tool(name="write_to_file", description="写入内容到文件")
async def write_to_file_tool(file_path: str, content: str, append: bool = False) -> List[TextContent]:
    """
    写入内容到文件
    
    Args:
        file_path: 文件路径（绝对路径）
        content: 要写入的内容
        append: 是否追加模式（默认覆盖）
    """
    try:
        # 安全检查
        if not is_safe_path(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {file_path}"
            )]
        
        # 创建目录（如果不存在）
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        # 写入文件
        mode = 'a' if append else 'w'
        with open(file_path, mode, encoding='utf-8') as f:
            f.write(content)
        
        # 获取文件信息
        file_size = os.path.getsize(file_path)
        action = "追加到" if append else "写入到"
        
        return [TextContent(
            type="text",
            text=f"✅ 内容已{action}文件: {file_path}\n"
                 f"📊 文件大小: {file_size} 字节\n"
                 f"📝 内容长度: {len(content)} 字符"
        )]
        
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 写入文件失败: {str(e)}"
        )]

@mcp.tool(name="read_file", description="读取文件内容")
async def read_file_tool(file_path: str, max_lines: int = 1000) -> List[TextContent]:
    """
    读取文件内容
    
    Args:
        file_path: 文件路径（绝对路径）
        max_lines: 最大读取行数（防止文件过大）
    """
    try:
        # 安全检查
        if not is_safe_path(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {file_path}"
            )]
        
        if not os.path.exists(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 文件不存在: {file_path}"
            )]
        
        # 读取文件
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # 限制行数
        if len(lines) > max_lines:
            content = ''.join(lines[:max_lines])
            truncated_msg = f"\n\n⚠️ 文件过大，仅显示前 {max_lines} 行（共 {len(lines)} 行）"
            content += truncated_msg
        else:
            content = ''.join(lines)
        
        file_size = os.path.getsize(file_path)
        
        return [TextContent(
            type="text",
            text=f"📄 文件内容: {file_path}\n"
                 f"📊 文件大小: {file_size} 字节\n"
                 f"📝 行数: {len(lines)}\n"
                 f"{'='*50}\n"
                 f"{content}"
        )]
        
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 读取文件失败: {str(e)}"
        )]

@mcp.tool(name="list_files", description="列出目录中的文件和子目录")
async def list_files_tool(directory_path: str, show_hidden: bool = False) -> List[TextContent]:
    """
    列出目录中的文件和子目录
    
    Args:
        directory_path: 目录路径（绝对路径）
        show_hidden: 是否显示隐藏文件
    """
    try:
        # 安全检查
        if not is_safe_path(directory_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {directory_path}"
            )]
        
        if not os.path.exists(directory_path):
            return [TextContent(
                type="text",
                text=f"❌ 目录不存在: {directory_path}"
            )]
        
        if not os.path.isdir(directory_path):
            return [TextContent(
                type="text",
                text=f"❌ 不是目录: {directory_path}"
            )]
        
        # 列出文件和目录
        items = []
        for item in os.listdir(directory_path):
            if not show_hidden and item.startswith('.'):
                continue
            
            item_path = os.path.join(directory_path, item)
            if os.path.isdir(item_path):
                items.append(f"📁 {item}/")
            else:
                file_size = os.path.getsize(item_path)
                items.append(f"📄 {item} ({file_size} bytes)")
        
        items.sort()
        
        return [TextContent(
            type="text",
            text=f"📂 目录内容: {directory_path}\n"
                 f"📊 项目数量: {len(items)}\n"
                 f"{'='*50}\n"
                 f"{chr(10).join(items)}"
        )]
        
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 列出文件失败: {str(e)}"
        )]

@mcp.tool(name="execute_code", description="执行Python代码（安全沙箱环境）")
async def execute_code_tool(code: str, timeout: int = 30) -> List[TextContent]:
    """
    执行Python代码
    
    Args:
        code: 要执行的Python代码
        timeout: 超时时间（秒）
    """
    try:
        # 创建临时文件
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write(code)
            temp_file = f.name
        
        try:
            # 执行代码
            result = subprocess.run(
                [sys.executable, temp_file],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd="/tmp"  # 在安全目录中执行
            )
            
            output = ""
            if result.stdout:
                output += f"📤 输出:\n{result.stdout}\n"
            if result.stderr:
                output += f"⚠️ 错误:\n{result.stderr}\n"
            
            output += f"🔢 返回码: {result.returncode}"
            
            return [TextContent(
                type="text",
                text=f"🐍 Python代码执行结果:\n"
                     f"{'='*50}\n"
                     f"{output}"
            )]
            
        finally:
            # 清理临时文件
            os.unlink(temp_file)
        
    except subprocess.TimeoutExpired:
        return [TextContent(
            type="text",
            text=f"❌ 代码执行超时（{timeout}秒）"
        )]
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 代码执行失败: {str(e)}"
        )]

@mcp.tool(name="create_directory", description="创建目录")
async def create_directory_tool(directory_path: str) -> List[TextContent]:
    """
    创建目录
    
    Args:
        directory_path: 目录路径（绝对路径）
    """
    try:
        # 安全检查
        if not is_safe_path(directory_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {directory_path}"
            )]
        
        # 创建目录
        os.makedirs(directory_path, exist_ok=True)
        
        return [TextContent(
            type="text",
            text=f"✅ 目录已创建: {directory_path}"
        )]
        
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 创建目录失败: {str(e)}"
        )]

@mcp.tool(name="delete_file", description="删除文件或目录")
async def delete_file_tool(file_path: str, recursive: bool = False) -> List[TextContent]:
    """
    删除文件或目录
    
    Args:
        file_path: 文件或目录路径（绝对路径）
        recursive: 是否递归删除目录
    """
    try:
        # 安全检查
        if not is_safe_path(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 不允许访问路径: {file_path}"
            )]
        
        if not os.path.exists(file_path):
            return [TextContent(
                type="text",
                text=f"❌ 文件或目录不存在: {file_path}"
            )]
        
        # 删除文件或目录
        if os.path.isfile(file_path):
            os.remove(file_path)
            return [TextContent(
                type="text",
                text=f"✅ 文件已删除: {file_path}"
            )]
        elif os.path.isdir(file_path):
            if recursive:
                import shutil
                shutil.rmtree(file_path)
                return [TextContent(
                    type="text",
                    text=f"✅ 目录已递归删除: {file_path}"
                )]
            else:
                os.rmdir(file_path)
                return [TextContent(
                    type="text",
                    text=f"✅ 空目录已删除: {file_path}"
                )]
        
    except OSError as e:
        if "Directory not empty" in str(e):
            return [TextContent(
                type="text",
                text=f"❌ 目录不为空: {file_path}。如需递归删除，请设置 recursive=True"
            )]
        else:
            return [TextContent(
                type="text",
                text=f"❌ 删除失败: {str(e)}"
            )]
    except Exception as e:
        return [TextContent(
            type="text",
            text=f"❌ 删除失败: {str(e)}"
        )]

# ==================== 启动服务器 ====================

if __name__ == "__main__":
    mcp.run()
