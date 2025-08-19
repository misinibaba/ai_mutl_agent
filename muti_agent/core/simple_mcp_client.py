#!/usr/bin/env python3
"""
简单的MCP客户端，基于subprocess直接通信

这个客户端用于Lead Agent与Sub-Agent之间的MCP (Model Context Protocol) 通信。
它通过subprocess启动Sub-Agent进程，使用stdin/stdout进行JSON-RPC通信。

主要功能：
1. 启动和管理Sub-Agent进程
2. 实现MCP协议的初始化握手
3. 提供工具列表查询和工具调用功能
4. 处理异步通信和超时控制
"""
import asyncio
import json
import subprocess
import os
from typing import Dict, Any, List
import logging

logger = logging.getLogger(__name__)

class SimpleMCPClient:
    """
    简单的MCP客户端实现
    
    负责与Sub-Agent进程进行MCP协议通信：
    - 通过subprocess管理Sub-Agent的生命周期
    - 实现完整的MCP初始化流程
    - 提供异步的工具调用接口
    """
    
    def __init__(self, command: List[str], cwd: str = None, env: Dict[str, str] = None):
        """
        初始化MCP客户端
        
        Args:
            command: 启动Sub-Agent的命令行参数列表
            cwd: 工作目录，Sub-Agent将在此目录下运行
            env: 环境变量字典，用于配置Sub-Agent的运行环境
        """
        self.command = command              # Sub-Agent启动命令
        self.cwd = cwd                     # 工作目录
        self.env = env or os.environ.copy() # 环境变量
        self.process = None                # Sub-Agent进程对象
        self.initialized = False           # MCP会话初始化状态
        self.request_id = 0               # JSON-RPC请求ID计数器
    
    async def start(self):
        """
        启动Sub-Agent进程
        
        创建subprocess.Popen进程，配置stdin/stdout/stderr管道：
        - stdin: 用于发送MCP请求到Sub-Agent
        - stdout: 用于接收Sub-Agent的MCP响应
        - stderr: 用于捕获Sub-Agent的错误输出（调试用）
        """
        logger.info(f"Starting subagent: {' '.join(self.command)}")
        self.process = subprocess.Popen(
            self.command,                    # Sub-Agent启动命令
            stdin=subprocess.PIPE,           # 标准输入管道，发送MCP请求
            stdout=subprocess.PIPE,          # 标准输出管道，接收MCP响应
            stderr=subprocess.PIPE,          # 标准错误管道，接收错误信息
            text=True,                       # 使用文本模式而非二进制模式
            cwd=self.cwd,                   # 设置工作目录
            env=self.env                    # 设置环境变量
        )
    
    async def initialize(self):
        """
        初始化MCP会话
        
        执行完整的MCP协议握手流程：
        1. 发送initialize请求，声明客户端能力和协议版本
        2. 等待Sub-Agent响应初始化结果
        3. 发送initialized通知，完成握手（这一步很关键！）
        
        MCP协议要求严格按照此顺序执行，缺少任何一步都会导致通信失败。
        """
        if self.initialized:
            return
        
        # 步骤1: 发送initialize请求
        self.request_id += 1
        init_request = {
            "jsonrpc": "2.0",                           # JSON-RPC协议版本
            "id": self.request_id,                      # 请求ID，用于匹配响应
            "method": "initialize",                     # MCP初始化方法
            "params": {
                "protocolVersion": "2024-11-05",        # MCP协议版本
                "capabilities": {"tools": {}},          # 声明客户端支持工具调用
                "clientInfo": {                         # 客户端信息
                    "name": "lead-agent", 
                    "version": "1.0"
                }
            }
        }
        
        logger.info("Sending initialization request...")
        response = await self._send_request(init_request)
        
        # 检查初始化是否成功
        if "error" in response:
            raise Exception(f"Initialization failed: {response['error']}")
        
        # 步骤2: 发送initialized通知（关键步骤！）
        # 这个通知告诉Sub-Agent客户端已准备就绪，可以开始接收工具调用
        initialized_notification = {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",     # 注意：必须是这个确切的方法名
            "params": {}                               # 空参数
        }
        
        logger.info("Sending initialized notification...")
        # 通知是单向的，不需要等待响应，直接发送即可
        notification_line = json.dumps(initialized_notification) + "\n"
        self.process.stdin.write(notification_line)
        self.process.stdin.flush()
        
        self.initialized = True
        logger.info("MCP session initialized successfully")
    
    async def list_tools(self):
        """
        列出Sub-Agent提供的可用工具
        
        发送tools/list请求，获取Sub-Agent注册的所有工具信息，
        包括工具名称、描述、参数schema等。
        """
        if not self.initialized:
            await self.initialize()
        
        self.request_id += 1
        list_request = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "tools/list",                     # MCP工具列表方法
            "params": {}                               # 无需参数
        }
        
        logger.info("Listing available tools...")
        response = await self._send_request(list_request)
        
        if "error" in response:
            raise Exception(f"List tools failed: {response['error']}")
        
        return response.get("result", {})

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]):
        """
        调用Sub-Agent的指定工具
        
        Args:
            tool_name: 工具名称，必须是list_tools()返回的工具之一
            arguments: 工具参数字典，必须符合工具的参数schema
            
        Returns:
            工具执行结果，通常包含content字段，内容为TextContent列表
        """
        if not self.initialized:
            await self.initialize()
        
        self.request_id += 1
        tool_request = {
            "jsonrpc": "2.0",
            "id": self.request_id,
            "method": "tools/call",                     # MCP工具调用方法
            "params": {
                "name": tool_name,                      # 要调用的工具名称
                "arguments": arguments                  # 工具参数
            }
        }
        
        logger.info(f"Calling tool: {tool_name} with args: {arguments}")
        response = await self._send_request(tool_request)
        
        if "error" in response:
            logger.error(f"Tool call failed. Request: {tool_request}")
            logger.error(f"Response: {response}")
            raise Exception(f"Tool call failed: {response['error']}")
        
        return response.get("result", {})
    
    async def _send_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        发送JSON-RPC请求并接收响应
        
        这是MCP通信的核心方法：
        1. 将请求序列化为JSON并通过stdin发送给Sub-Agent
        2. 从stdout读取Sub-Agent的JSON响应
        3. 处理超时和JSON解析错误
        
        Args:
            request: JSON-RPC请求字典
            
        Returns:
            Sub-Agent的响应字典
        """
        if not self.process:
            raise Exception("Process not started")
        
        # 步骤1: 发送请求
        # MCP协议要求每行一个JSON对象，以换行符结束
        request_line = json.dumps(request) + "\n"
        self.process.stdin.write(request_line)
        self.process.stdin.flush()                      # 确保立即发送，不缓存
        
        # 步骤2: 读取响应
        try:
            # 设置更长超时，OpenAI API调用可能需要更长时间（网络延迟 + 模型推理）
            timeout = 120.0  # 增加到2分钟
            logger.info(f"Waiting for response with timeout {timeout}s...")
            response_line = await asyncio.wait_for(
                self._read_line(),
                timeout=timeout
            )

            if not response_line.strip():
                raise Exception("Empty response from subagent")
            
            # 解析JSON响应
            response = json.loads(response_line)
            return response
            
        except asyncio.TimeoutError:
            raise Exception("Timeout waiting for response from subagent")
        except json.JSONDecodeError as e:
            # 提供部分响应内容用于调试
            raise Exception(f"Invalid JSON response: {response_line[:100]}... Error: {e}")
    
    async def _read_line(self) -> str:
        """
        异步读取stdout的一行数据
        
        由于subprocess.stdout.readline()是同步阻塞的，
        我们使用线程池来异步执行，避免阻塞事件循环。
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.process.stdout.readline)
    
    async def close(self):
        """
        优雅地关闭Sub-Agent进程
        
        1. 首先尝试terminate()发送SIGTERM信号
        2. 等待5秒让进程自行退出
        3. 如果超时则强制kill()发送SIGKILL信号
        """
        if self.process:
            self.process.terminate()                    # 发送SIGTERM信号
            try:
                await asyncio.wait_for(
                    asyncio.create_task(self._wait_for_process()),
                    timeout=5.0
                )
            except asyncio.TimeoutError:
                self.process.kill()                     # 强制终止
            self.process = None
    
    async def _wait_for_process(self):
        """
        异步等待进程结束
        
        使用线程池执行同步的process.wait()方法
        """
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, self.process.wait)

    # 执行async with 调用当前class时会调用这个函数
    async def __aenter__(self):
        """异步上下文管理器入口，自动启动Sub-Agent"""
        await self.start()
        return self

    # async with 结束是时会调用
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """异步上下文管理器出口，自动关闭Sub-Agent"""
        await self.close()
