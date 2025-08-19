#!/usr/bin/env python3
"""
联网搜索MCP服务器

提供以下工具：
1. web_search - 联网搜索最新信息
2. get_webpage - 获取网页内容
3. search_news - 搜索最新新闻
4. get_weather - 获取天气信息

使用多种搜索引擎和API
"""

import os
import sys
import json
import asyncio
import aiohttp
import logging
from typing import List, Dict, Any, Optional
from urllib.parse import quote_plus, urljoin
from bs4 import BeautifulSoup
import re

# 环境变量设置
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TRANSFORMERS_VERBOSITY"] = "error"
os.environ["BITSANDBYTES_NOWELCOME"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"

# 重定向stderr
sys.stderr = open(os.devnull, "w")

# 添加项目路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from contextlib import contextmanager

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
mcp = FastMCP(name="web-search")

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ==================== 搜索引擎配置 ====================

class SearchEngine:
    """搜索引擎基类"""
    
    def __init__(self):
        self.session = None
    
    async def get_session(self):
        """获取HTTP会话"""
        if self.session is None:
            timeout = aiohttp.ClientTimeout(total=30)
            self.session = aiohttp.ClientSession(
                timeout=timeout,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
                }
            )
        return self.session
    
    async def close(self):
        """关闭HTTP会话"""
        if self.session:
            await self.session.close()

class DuckDuckGoSearch(SearchEngine):
    """DuckDuckGo搜索引擎"""
    
    async def search(self, query: str, max_results: int = 5) -> List[Dict[str, str]]:
        """搜索查询"""
        try:
            session = await self.get_session()
            
            # DuckDuckGo Instant Answer API
            url = f"https://api.duckduckgo.com/?q={quote_plus(query)}&format=json&no_html=1&skip_disambig=1"
            
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    results = []
                    
                    # 处理即时答案
                    if data.get('AbstractText'):
                        results.append({
                            'title': data.get('Heading', '即时答案'),
                            'snippet': data.get('AbstractText'),
                            'url': data.get('AbstractURL', ''),
                            'source': 'DuckDuckGo Instant Answer'
                        })
                    
                    # 处理相关主题
                    for topic in data.get('RelatedTopics', [])[:max_results-len(results)]:
                        if isinstance(topic, dict) and 'Text' in topic:
                            results.append({
                                'title': topic.get('FirstURL', '').split('/')[-1].replace('_', ' '),
                                'snippet': topic.get('Text', ''),
                                'url': topic.get('FirstURL', ''),
                                'source': 'DuckDuckGo'
                            })
                    
                    return results[:max_results]
                    
        except Exception as e:
            logger.error(f"DuckDuckGo search failed: {e}")
            return []
        
        return []

class BingSearch(SearchEngine):
    """Bing搜索引擎 (需要API密钥)"""
    
    def __init__(self, api_key: Optional[str] = None):
        super().__init__()
        self.api_key = api_key or os.getenv('BING_SEARCH_API_KEY')
    
    async def search(self, query: str, max_results: int = 5) -> List[Dict[str, str]]:
        """搜索查询"""
        if not self.api_key:
            return []
        
        try:
            session = await self.get_session()
            
            url = "https://api.bing.microsoft.com/v7.0/search"
            headers = {'Ocp-Apim-Subscription-Key': self.api_key}
            params = {
                'q': query,
                'count': max_results,
                'textDecorations': False,
                'textFormat': 'Raw'
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    results = []
                    
                    for item in data.get('webPages', {}).get('value', []):
                        results.append({
                            'title': item.get('name', ''),
                            'snippet': item.get('snippet', ''),
                            'url': item.get('url', ''),
                            'source': 'Bing'
                        })
                    
                    return results
                    
        except Exception as e:
            logger.error(f"Bing search failed: {e}")
            return []
        
        return []

class WebScraper(SearchEngine):
    """网页抓取工具"""
    
    async def get_webpage_content(self, url: str, max_length: int = 2000) -> str:
        """获取网页内容"""
        try:
            session = await self.get_session()
            
            async with session.get(url) as response:
                if response.status == 200:
                    html = await response.text()
                    
                    # 使用BeautifulSoup解析HTML
                    soup = BeautifulSoup(html, 'html.parser')
                    
                    # 移除脚本和样式
                    for script in soup(["script", "style"]):
                        script.decompose()
                    
                    # 提取文本
                    text = soup.get_text()
                    
                    # 清理文本
                    lines = (line.strip() for line in text.splitlines())
                    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                    text = ' '.join(chunk for chunk in chunks if chunk)
                    
                    # 限制长度
                    if len(text) > max_length:
                        text = text[:max_length] + "..."
                    
                    return text
                else:
                    return f"无法访问网页，状态码: {response.status}"
                    
        except Exception as e:
            logger.error(f"Webpage scraping failed: {e}")
            return f"网页抓取失败: {str(e)}"

# 创建搜索引擎实例
search_engines = {
    'duckduckgo': DuckDuckGoSearch(),
    'bing': BingSearch(),
    'scraper': WebScraper()
}

# ==================== MCP工具 ====================

@mcp.tool(name="web_search", description="联网搜索最新信息，支持多种搜索引擎")
async def web_search_tool(
    query: str,
    max_results: int = 5,
    search_engine: str = "duckduckgo"
) -> List[TextContent]:
    """
    联网搜索工具
    
    Args:
        query: 搜索查询
        max_results: 最大结果数量
        search_engine: 搜索引擎 (duckduckgo, bing)
    """
    try:
        if search_engine not in search_engines:
            search_engine = "duckduckgo"
        
        engine = search_engines[search_engine]
        results = await engine.search(query, max_results)
        
        if not results:
            return [TextContent(
                type="text",
                text=f"🔍 搜索查询: {query}\n❌ 未找到相关结果"
            )]
        
        # 格式化结果
        output = [f"🔍 搜索查询: {query}"]
        output.append(f"🌐 搜索引擎: {search_engine.title()}")
        output.append(f"📊 结果数量: {len(results)}")
        output.append("=" * 50)
        
        for i, result in enumerate(results, 1):
            output.append(f"\n{i}. **{result['title']}**")
            output.append(f"   📝 {result['snippet']}")
            output.append(f"   🔗 {result['url']}")
            if result.get('source'):
                output.append(f"   📍 来源: {result['source']}")
        
        return [TextContent(
            type="text",
            text="\n".join(output)
        )]
        
    except Exception as e:
        logger.exception("Web search failed")
        return [TextContent(
            type="text",
            text=f"❌ 搜索失败: {str(e)}"
        )]

@mcp.tool(name="get_webpage", description="获取指定网页的内容")
async def get_webpage_tool(
    url: str,
    max_length: int = 2000
) -> List[TextContent]:
    """
    获取网页内容工具
    
    Args:
        url: 网页URL
        max_length: 最大内容长度
    """
    try:
        scraper = search_engines['scraper']
        content = await scraper.get_webpage_content(url, max_length)
        
        return [TextContent(
            type="text",
            text=f"🌐 网页内容: {url}\n"
                 f"📊 内容长度: {len(content)} 字符\n"
                 f"{'='*50}\n"
                 f"{content}"
        )]
        
    except Exception as e:
        logger.exception("Webpage fetching failed")
        return [TextContent(
            type="text",
            text=f"❌ 获取网页失败: {str(e)}"
        )]

@mcp.tool(name="search_news", description="搜索最新新闻")
async def search_news_tool(
    query: str,
    max_results: int = 5
) -> List[TextContent]:
    """
    搜索新闻工具
    
    Args:
        query: 新闻搜索查询
        max_results: 最大结果数量
    """
    try:
        # 添加新闻相关关键词
        news_query = f"{query} 新闻 最新"
        
        # 使用DuckDuckGo搜索
        engine = search_engines['duckduckgo']
        results = await engine.search(news_query, max_results)
        
        if not results:
            return [TextContent(
                type="text",
                text=f"📰 新闻搜索: {query}\n❌ 未找到相关新闻"
            )]
        
        # 格式化新闻结果
        output = [f"📰 新闻搜索: {query}"]
        output.append(f"📊 结果数量: {len(results)}")
        output.append("=" * 50)
        
        for i, result in enumerate(results, 1):
            output.append(f"\n{i}. **{result['title']}**")
            output.append(f"   📰 {result['snippet']}")
            output.append(f"   🔗 {result['url']}")
        
        return [TextContent(
            type="text",
            text="\n".join(output)
        )]
        
    except Exception as e:
        logger.exception("News search failed")
        return [TextContent(
            type="text",
            text=f"❌ 新闻搜索失败: {str(e)}"
        )]

@mcp.tool(name="get_weather", description="获取指定城市的天气信息")
async def get_weather_tool(
    city: str = "北京"
) -> List[TextContent]:
    """
    获取天气信息工具
    
    Args:
        city: 城市名称
    """
    try:
        # 搜索天气信息
        weather_query = f"{city} 天气 今天"
        
        engine = search_engines['duckduckgo']
        results = await engine.search(weather_query, 3)
        
        if not results:
            return [TextContent(
                type="text",
                text=f"🌤️ 天气查询: {city}\n❌ 未找到天气信息"
            )]
        
        # 格式化天气结果
        output = [f"🌤️ {city} 天气信息"]
        output.append("=" * 30)
        
        for result in results:
            if any(keyword in result['snippet'].lower() for keyword in ['天气', '温度', '气温', 'weather']):
                output.append(f"📊 {result['snippet']}")
                output.append(f"🔗 {result['url']}")
                break
        else:
            # 如果没有找到明确的天气信息，显示第一个结果
            if results:
                output.append(f"📊 {results[0]['snippet']}")
                output.append(f"🔗 {results[0]['url']}")
        
        return [TextContent(
            type="text",
            text="\n".join(output)
        )]
        
    except Exception as e:
        logger.exception("Weather search failed")
        return [TextContent(
            type="text",
            text=f"❌ 天气查询失败: {str(e)}"
        )]

# ==================== 清理资源 ====================

async def cleanup():
    """清理资源"""
    for engine in search_engines.values():
        await engine.close()

# ==================== 启动服务器 ====================

if __name__ == "__main__":
    try:
        mcp.run()
    finally:
        # 清理资源
        import asyncio
        asyncio.run(cleanup())
