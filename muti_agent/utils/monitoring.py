"""
API性能监控中间件

提供API请求的性能监控，包括：
1. 请求响应时间统计
2. 内存使用监控
3. 错误率统计
4. 请求量统计
"""

import time
import logging
from typing import Dict, Any, List, Optional
from collections import defaultdict, deque
from datetime import datetime, timedelta
import asyncio
import json

from fastapi import Request, Response
try:
    from fastapi.middleware.base import BaseHTTPMiddleware
except ImportError:
    # 兼容旧版本FastAPI
    from starlette.middleware.base import BaseHTTPMiddleware
import psutil

# 设置日志
logger = logging.getLogger("monitoring")

class APIMetrics:
    """API指标收集器"""
    
    def __init__(self, max_history: int = 1000):
        self.max_history = max_history
        
        # 请求历史记录（最近N个请求）
        self.request_history = deque(maxlen=max_history)
        
        # 按端点统计
        self.endpoint_stats = defaultdict(lambda: {
            'count': 0,
            'total_time': 0.0,
            'min_time': float('inf'),
            'max_time': 0.0,
            'error_count': 0,
            'last_request': None
        })
        
        # 系统资源使用
        self.process = psutil.Process()
        
        # 启动时间
        self.start_time = datetime.now()
    
    def record_request(self, method: str, path: str, duration: float, 
                      status_code: int, memory_usage: float):
        """记录单个请求"""
        endpoint = f"{method} {path}"
        
        # 记录到历史
        request_record = {
            'timestamp': datetime.now().isoformat(),
            'endpoint': endpoint,
            'duration': duration,
            'status_code': status_code,
            'memory_usage': memory_usage,
            'success': 200 <= status_code < 400
        }
        self.request_history.append(request_record)
        
        # 更新端点统计
        stats = self.endpoint_stats[endpoint]
        stats['count'] += 1
        stats['total_time'] += duration
        stats['min_time'] = min(stats['min_time'], duration)
        stats['max_time'] = max(stats['max_time'], duration)
        stats['last_request'] = datetime.now().isoformat()
        
        if not request_record['success']:
            stats['error_count'] += 1
        
        # 日志记录（只记录慢请求）
        if duration > 1.0:  # 超过1秒的请求
            logger.warning(
                f"🐌 Slow request: {endpoint} took {duration:.2f}s "
                f"(Status: {status_code}, Memory: {memory_usage:.1f}MB)"
            )
        elif duration > 0.5:  # 超过0.5秒的请求
            logger.info(
                f"⚡ Request: {endpoint} took {duration:.2f}s "
                f"(Status: {status_code})"
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        now = datetime.now()
        uptime = (now - self.start_time).total_seconds()
        
        # 系统资源
        memory_info = self.process.memory_info()
        cpu_percent = self.process.cpu_percent()
        
        # 计算总体统计
        total_requests = len(self.request_history)
        successful_requests = sum(1 for r in self.request_history if r['success'])
        error_rate = (total_requests - successful_requests) / max(total_requests, 1) * 100
        
        # 计算平均响应时间
        if self.request_history:
            avg_response_time = sum(r['duration'] for r in self.request_history) / total_requests
            recent_requests = [r for r in self.request_history 
                             if datetime.fromisoformat(r['timestamp']) > now - timedelta(minutes=5)]
            recent_avg = sum(r['duration'] for r in recent_requests) / max(len(recent_requests), 1)
        else:
            avg_response_time = 0
            recent_avg = 0
        
        # 端点统计
        endpoint_summary = {}
        for endpoint, stats in self.endpoint_stats.items():
            if stats['count'] > 0:
                endpoint_summary[endpoint] = {
                    'count': stats['count'],
                    'avg_time': stats['total_time'] / stats['count'],
                    'min_time': stats['min_time'],
                    'max_time': stats['max_time'],
                    'error_rate': (stats['error_count'] / stats['count']) * 100,
                    'last_request': stats['last_request']
                }
        
        return {
            'uptime_seconds': uptime,
            'system': {
                'memory_mb': memory_info.rss / 1024 / 1024,
                'memory_percent': self.process.memory_percent(),
                'cpu_percent': cpu_percent,
                'threads': self.process.num_threads()
            },
            'requests': {
                'total': total_requests,
                'successful': successful_requests,
                'error_rate_percent': error_rate,
                'avg_response_time': avg_response_time,
                'recent_avg_response_time': recent_avg
            },
            'endpoints': endpoint_summary
        }
    
    def get_recent_requests(self, limit: int = 20) -> List[Dict[str, Any]]:
        """获取最近的请求记录"""
        return list(self.request_history)[-limit:]

# 全局指标收集器
api_metrics = APIMetrics()

class PerformanceMiddleware(BaseHTTPMiddleware):
    """性能监控中间件"""
    
    async def dispatch(self, request: Request, call_next):
        # 记录开始时间和内存
        start_time = time.perf_counter()
        start_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
        
        # 处理请求
        try:
            response = await call_next(request)
            
            # 计算耗时和内存变化
            duration = time.perf_counter() - start_time
            current_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
            
            # 记录指标
            api_metrics.record_request(
                method=request.method,
                path=request.url.path,
                duration=duration,
                status_code=response.status_code,
                memory_usage=current_memory
            )
            
            # 添加性能头信息
            response.headers["X-Response-Time"] = f"{duration:.3f}s"
            response.headers["X-Memory-Usage"] = f"{current_memory:.1f}MB"
            
            return response
            
        except Exception as e:
            # 记录错误请求
            duration = time.perf_counter() - start_time
            current_memory = psutil.Process().memory_info().rss / 1024 / 1024  # MB
            
            api_metrics.record_request(
                method=request.method,
                path=request.url.path,
                duration=duration,
                status_code=500,
                memory_usage=current_memory
            )
            
            logger.error(f"❌ Request failed: {request.method} {request.url.path} - {str(e)}")
            raise

def get_api_metrics() -> Dict[str, Any]:
    """获取API性能指标"""
    return api_metrics.get_stats()

def get_recent_requests(limit: int = 20) -> List[Dict[str, Any]]:
    """获取最近的请求记录"""
    return api_metrics.get_recent_requests(limit)

# ==================== 性能分析工具 ====================

class PerformanceAnalyzer:
    """性能分析工具"""
    
    @staticmethod
    def analyze_slow_endpoints(threshold: float = 1.0) -> List[Dict[str, Any]]:
        """分析慢端点"""
        slow_endpoints = []
        
        for endpoint, stats in api_metrics.endpoint_stats.items():
            if stats['count'] > 0:
                avg_time = stats['total_time'] / stats['count']
                if avg_time > threshold:
                    slow_endpoints.append({
                        'endpoint': endpoint,
                        'avg_time': avg_time,
                        'max_time': stats['max_time'],
                        'count': stats['count'],
                        'error_rate': (stats['error_count'] / stats['count']) * 100
                    })
        
        # 按平均时间排序
        slow_endpoints.sort(key=lambda x: x['avg_time'], reverse=True)
        return slow_endpoints
    
    @staticmethod
    def get_performance_recommendations() -> List[str]:
        """获取性能优化建议"""
        recommendations = []
        stats = api_metrics.get_stats()
        
        # 检查错误率
        if stats['requests']['error_rate_percent'] > 5:
            recommendations.append(
                f"❌ 错误率过高 ({stats['requests']['error_rate_percent']:.1f}%)，"
                "建议检查错误日志并修复问题"
            )
        
        # 检查平均响应时间
        if stats['requests']['avg_response_time'] > 2.0:
            recommendations.append(
                f"🐌 平均响应时间过长 ({stats['requests']['avg_response_time']:.2f}s)，"
                "建议优化慢查询或增加缓存"
            )
        
        # 检查内存使用
        if stats['system']['memory_percent'] > 80:
            recommendations.append(
                f"🧠 内存使用率过高 ({stats['system']['memory_percent']:.1f}%)，"
                "建议检查内存泄漏或增加内存"
            )
        
        # 检查CPU使用
        if stats['system']['cpu_percent'] > 80:
            recommendations.append(
                f"⚡ CPU使用率过高 ({stats['system']['cpu_percent']:.1f}%)，"
                "建议优化计算密集型操作或扩展实例"
            )
        
        # 分析慢端点
        slow_endpoints = PerformanceAnalyzer.analyze_slow_endpoints(1.0)
        if slow_endpoints:
            top_slow = slow_endpoints[0]
            recommendations.append(
                f"🎯 最慢端点: {top_slow['endpoint']} "
                f"(平均 {top_slow['avg_time']:.2f}s)，建议优化"
            )
        
        if not recommendations:
            recommendations.append("✅ 系统性能良好，无需特别优化")
        
        return recommendations

# ==================== 性能报告生成器 ====================

def generate_performance_report() -> Dict[str, Any]:
    """生成完整的性能报告"""
    stats = get_api_metrics()
    slow_endpoints = PerformanceAnalyzer.analyze_slow_endpoints()
    recommendations = PerformanceAnalyzer.get_performance_recommendations()
    recent_requests = get_recent_requests(10)
    
    return {
        'timestamp': datetime.now().isoformat(),
        'summary': stats,
        'slow_endpoints': slow_endpoints,
        'recommendations': recommendations,
        'recent_requests': recent_requests
    }

# ==================== 导出函数 ====================

__all__ = [
    'PerformanceMiddleware',
    'get_api_metrics',
    'get_recent_requests', 
    'generate_performance_report',
    'PerformanceAnalyzer'
]
