"""
系统初始化管理模块

负责多代理系统的启动初始化，包括：
1. Sub-Agent启动和连接
2. 全局工具注册表初始化
3. 全局LLM实例初始化
4. 性能监控和时间统计
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, List
from contextlib import asynccontextmanager

# 性能监控
import psutil
from datetime import datetime

# 项目导入
from muti_agent.core.simple_mcp_client import SimpleMCPClient
from muti_agent.utils.config import SUBAGENT_COMMANDS, PROJECT_ROOT

# 设置日志
logger = logging.getLogger("initialization")

# ==================== 性能监控类 ====================

class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.metrics = {}
        self.start_time = None
        self.process = psutil.Process()
    
    def start_timer(self, operation: str):
        """开始计时"""
        self.metrics[operation] = {
            'start_time': time.perf_counter(),
            'start_memory': self.process.memory_info().rss / 1024 / 1024,  # MB
            'start_cpu': self.process.cpu_percent()
        }
        logger.info(f"⏱️ Starting {operation}...")
    
    def end_timer(self, operation: str, success: bool = True):
        """结束计时"""
        if operation not in self.metrics:
            logger.warning(f"No start time found for operation: {operation}")
            return
        
        end_time = time.perf_counter()
        end_memory = self.process.memory_info().rss / 1024 / 1024  # MB
        end_cpu = self.process.cpu_percent()
        
        duration = end_time - self.metrics[operation]['start_time']
        memory_delta = end_memory - self.metrics[operation]['start_memory']
        
        self.metrics[operation].update({
            'end_time': end_time,
            'duration': duration,
            'success': success,
            'memory_delta': memory_delta,
            'end_memory': end_memory,
            'cpu_usage': end_cpu
        })
        
        status = "✅" if success else "❌"
        logger.info(
            f"{status} {operation} completed in {duration:.2f}s "
            f"(Memory: {memory_delta:+.1f}MB, CPU: {end_cpu:.1f}%)"
        )
    
    def get_summary(self) -> Dict[str, Any]:
        """获取性能摘要"""
        total_duration = sum(
            m.get('duration', 0) for m in self.metrics.values() 
            if m.get('success', False)
        )
        
        return {
            'total_initialization_time': total_duration,
            'operations': {
                name: {
                    'duration': metrics.get('duration', 0),
                    'success': metrics.get('success', False),
                    'memory_delta': metrics.get('memory_delta', 0),
                    'cpu_usage': metrics.get('cpu_usage', 0)
                }
                for name, metrics in self.metrics.items()
            },
            'system_info': {
                'cpu_count': psutil.cpu_count(),
                'memory_total': psutil.virtual_memory().total / 1024 / 1024 / 1024,  # GB
                'memory_available': psutil.virtual_memory().available / 1024 / 1024 / 1024,  # GB
            }
        }

# 全局性能监控器
performance_monitor = PerformanceMonitor()

# ==================== 初始化管理类 ====================

class SystemInitializer:
    """系统初始化管理器"""
    
    def __init__(self):
        self.persistent_clients: Dict[str, SimpleMCPClient] = {}
        self.global_tool_registry: Dict[str, tuple] = {}
        self.global_llm = None
        self.initialization_complete = False
    
    async def start_persistent_client(self, agent_type: str) -> SimpleMCPClient:
        """启动指定类型的持久化客户端"""
        operation_name = f"start_{agent_type}_agent"
        performance_monitor.start_timer(operation_name)
        
        try:
            if agent_type not in SUBAGENT_COMMANDS:
                raise ValueError(f"不支持的代理类型: {agent_type}")
            
            logger.info(f"🚀 Starting {agent_type} agent...")
            
            # 设置环境变量
            import os
            env = os.environ.copy()
            env.update({
                "CUDA_VISIBLE_DEVICES": "",
                "TRANSFORMERS_VERBOSITY": "error",
                "BITSANDBYTES_NOWELCOME": "1",
                "TOKENIZERS_PARALLELISM": "false",
                "HF_HUB_DISABLE_TELEMETRY": "1",
            })
            
            client = SimpleMCPClient(SUBAGENT_COMMANDS[agent_type], cwd=PROJECT_ROOT, env=env)
            await client.start()
            await client.initialize()
            
            # 测试连接
            tools = await client.list_tools()
            tool_names = [tool['name'] for tool in tools.get('tools', [])]
            
            self.persistent_clients[agent_type] = client
            logger.info(f"✅ {agent_type} agent started with {len(tool_names)} tools: {tool_names}")
            
            performance_monitor.end_timer(operation_name, success=True)
            return client
            
        except Exception as e:
            logger.error(f"❌ Failed to start {agent_type} agent: {e}")
            performance_monitor.end_timer(operation_name, success=False)
            raise
    
    async def initialize_global_tool_registry(self):
        """初始化全局工具注册表"""
        operation_name = "initialize_tool_registry"
        performance_monitor.start_timer(operation_name)
        
        try:
            self.global_tool_registry.clear()
            logger.info("🔧 Initializing global tool registry...")
            
            tool_count = 0
            
            # 注册各代理的工具
            for agent_type in ["rag", "code", "web"]:
                try:
                    client = self.persistent_clients.get(agent_type)
                    if not client:
                        logger.warning(f"⚠️ {agent_type} client not available, skipping tool registration")
                        continue
                    
                    tools = await client.list_tools()
                    agent_tools = []
                    for tool in tools.get("tools", []):
                        self.global_tool_registry[tool['name']] = (client, tool)
                        agent_tools.append(tool['name'])
                        tool_count += 1
                    
                    logger.info(f"✅ Registered {agent_type} tools ({len(agent_tools)}): {agent_tools}")
                    
                except Exception as e:
                    logger.warning(f"⚠️ Failed to register {agent_type} tools: {e}")
            
            logger.info(f"🎯 Tool registry initialized with {tool_count} tools")
            logger.info(f"📋 Available tools: {list(self.global_tool_registry.keys())}")
            
            performance_monitor.end_timer(operation_name, success=True)
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize tool registry: {e}")
            performance_monitor.end_timer(operation_name, success=False)
            raise
    
    async def initialize_global_llm(self):
        """初始化全局LLM实例"""
        operation_name = "initialize_llm"
        performance_monitor.start_timer(operation_name)
        
        try:
            logger.info("🤖 Initializing global LLM instance...")
            
            # 详细计时LLM初始化的各个阶段
            llm_start = time.perf_counter()
            
            # 1. 导入阶段
            import_start = time.perf_counter()
            from muti_agent.core.llm import get_llm
            import_duration = time.perf_counter() - import_start
            logger.info(f"📦 LLM module import: {import_duration:.3f}s")
            
            # 2. 实例创建阶段
            creation_start = time.perf_counter()
            self.global_llm = get_llm()
            creation_duration = time.perf_counter() - creation_start
            logger.info(f"🏗️ LLM instance creation: {creation_duration:.3f}s")
            
            # 3. 连接测试阶段
            test_start = time.perf_counter()
            test_response = await self.global_llm.ainvoke("Hello")
            test_duration = time.perf_counter() - test_start
            logger.info(f"🧪 LLM connection test: {test_duration:.3f}s")
            
            total_llm_duration = time.perf_counter() - llm_start
            
            logger.info(f"✅ Global LLM initialized in {total_llm_duration:.3f}s")
            logger.info(f"📊 Test response length: {len(test_response.content)} characters")
            
            performance_monitor.end_timer(operation_name, success=True)
            
        except Exception as e:
            logger.error(f"❌ Failed to initialize global LLM: {e}")
            performance_monitor.end_timer(operation_name, success=False)
            # 不抛出异常，允许应用继续启动，但功能会受限
            self.global_llm = None
    
    async def initialize_all(self) -> Dict[str, Any]:
        """完整的系统初始化"""
        total_start = time.perf_counter()
        logger.info("🚀 Starting Multi-Agent System Initialization...")
        
        try:
            # 1. 启动所有代理
            agents = ["rag", "code", "web"]
            for agent in agents:
                await self.start_persistent_client(agent)
            
            # 2. 初始化工具注册表
            await self.initialize_global_tool_registry()
            
            # 3. 初始化LLM
            await self.initialize_global_llm()
            
            # 4. 标记初始化完成
            self.initialization_complete = True
            total_duration = time.perf_counter() - total_start
            
            logger.info(f"🎉 System initialization complete in {total_duration:.2f}s!")
            
            # 返回初始化摘要
            summary = performance_monitor.get_summary()
            summary['initialization_complete'] = True
            summary['agents_started'] = list(self.persistent_clients.keys())
            summary['tools_registered'] = len(self.global_tool_registry)
            summary['llm_available'] = self.global_llm is not None
            
            return summary
            
        except Exception as e:
            total_duration = time.perf_counter() - total_start
            logger.error(f"❌ System initialization failed after {total_duration:.2f}s: {e}")
            
            summary = performance_monitor.get_summary()
            summary['initialization_complete'] = False
            summary['error'] = str(e)
            
            return summary
    
    async def shutdown(self):
        """系统关闭清理"""
        logger.info("🛑 Shutting down Multi-Agent System...")
        
        # 关闭所有客户端
        for agent_type, client in self.persistent_clients.items():
            if client is not None:
                try:
                    logger.info(f"Stopping {agent_type} agent...")
                    await client.close()
                    logger.info(f"✅ {agent_type} agent stopped")
                except Exception as e:
                    logger.error(f"❌ Error stopping {agent_type} agent: {e}")
        
        # 清理全局状态
        self.persistent_clients.clear()
        self.global_tool_registry.clear()
        self.global_llm = None
        self.initialization_complete = False
        
        logger.info("🧹 System cleanup complete")
    
    def get_client(self, agent_type: str) -> Optional[SimpleMCPClient]:
        """获取指定类型的客户端"""
        return self.persistent_clients.get(agent_type)
    
    def get_global_tool_registry(self) -> Dict[str, tuple]:
        """获取全局工具注册表副本"""
        return self.global_tool_registry.copy()
    
    def get_global_llm(self):
        """获取全局LLM实例"""
        if self.global_llm is None:
            logger.warning("⚠️ Global LLM not initialized, creating new instance")
            from muti_agent.core.llm import get_llm
            return get_llm()
        return self.global_llm
    
    def get_status(self) -> Dict[str, Any]:
        """获取系统状态"""
        return {
            'initialization_complete': self.initialization_complete,
            'agents': {
                agent_type: client is not None 
                for agent_type, client in self.persistent_clients.items()
            },
            'tool_registry_size': len(self.global_tool_registry),
            'llm_available': self.global_llm is not None,
            'performance_summary': performance_monitor.get_summary()
        }

# ==================== 全局初始化器实例 ====================

# 全局系统初始化器
system_initializer = SystemInitializer()

# ==================== 便捷函数 ====================

async def initialize_system() -> Dict[str, Any]:
    """初始化整个系统"""
    return await system_initializer.initialize_all()

async def shutdown_system():
    """关闭整个系统"""
    await system_initializer.shutdown()

def get_client(agent_type: str) -> Optional[SimpleMCPClient]:
    """获取指定代理的客户端"""
    return system_initializer.get_client(agent_type)

def get_global_tool_registry() -> Dict[str, tuple]:
    """获取全局工具注册表"""
    return system_initializer.get_global_tool_registry()

def get_global_llm():
    """获取全局LLM实例"""
    return system_initializer.get_global_llm()

def get_system_status() -> Dict[str, Any]:
    """获取系统状态"""
    return system_initializer.get_status()

def get_performance_metrics() -> Dict[str, Any]:
    """获取性能指标"""
    return performance_monitor.get_summary()
