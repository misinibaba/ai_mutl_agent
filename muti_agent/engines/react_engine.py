#!/usr/bin/env python3
"""
ReAct推理引擎

实现完整的ReAct (Reasoning and Acting) 模式：
- 思考 (Thought)
- 行动 (Action) 
- 观察 (Observation)
- 循环推理直到得出最终答案

支持动态工具调用和多轮推理
"""

import re
import json
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class StepType(Enum):
    """ReAct步骤类型"""
    THOUGHT = "thought"
    ACTION = "action"
    OBSERVATION = "observation"
    FINAL_ANSWER = "final_answer"

@dataclass
class ReActStep:
    """ReAct步骤"""
    step_type: StepType
    content: str
    tool_name: Optional[str] = None
    tool_args: Optional[Dict[str, Any]] = None
    step_number: Optional[int] = None

@dataclass
class ReActResult:
    """ReAct执行结果"""
    success: bool
    final_answer: str
    steps: List[ReActStep]
    total_steps: int
    error_message: Optional[str] = None

class ReActEngine:
    """ReAct推理引擎"""
    
    def __init__(self, llm, tool_registry: Dict[str, Any], max_steps: int = 10):
        """
        初始化ReAct引擎
        
        Args:
            llm: 语言模型实例
            tool_registry: 工具注册表 {tool_name: (client, tool_info)}
            max_steps: 最大推理步数
        """
        self.llm = llm
        self.tool_registry = tool_registry
        self.max_steps = max_steps
        
    def parse_llm_response(self, response: str) -> Tuple[StepType, str, Optional[str], Optional[Dict[str, Any]]]:
        """
        解析LLM响应，提取思考、行动或最终答案
        
        Returns:
            (step_type, content, tool_name, tool_args)
        """
        response = response.strip()
        
        # 解析最终答案
        final_answer_match = re.search(r'<final_answer>(.*?)</final_answer>', response, re.DOTALL)
        if final_answer_match:
            return StepType.FINAL_ANSWER, final_answer_match.group(1).strip(), None, None
        
        # 解析思考
        thought_match = re.search(r'<thought>(.*?)</thought>', response, re.DOTALL)
        if thought_match:
            thought_content = thought_match.group(1).strip()
            
            # 检查思考后是否有行动
            action_match = re.search(r'<action>(.*?)</action>', response, re.DOTALL)
            if action_match:
                action_content = action_match.group(1).strip()
                tool_name, tool_args = self.parse_action(action_content)
                return StepType.ACTION, action_content, tool_name, tool_args
            else:
                return StepType.THOUGHT, thought_content, None, None
        
        # 解析单独的行动
        action_match = re.search(r'<action>(.*?)</action>', response, re.DOTALL)
        if action_match:
            action_content = action_match.group(1).strip()
            tool_name, tool_args = self.parse_action(action_content)
            return StepType.ACTION, action_content, tool_name, tool_args
        
        # 如果没有标签，当作思考处理
        return StepType.THOUGHT, response, None, None
    
    def parse_action(self, action_content: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """
        解析行动内容，提取工具名称和参数
        
        支持格式：
        - tool_name(arg1="value1", arg2="value2")
        - tool_name("arg1", "arg2")
        - tool_name({"key": "value"})
        """
        try:
            # 匹配工具调用格式
            match = re.match(r'(\w+)\((.*)\)', action_content.strip(), re.DOTALL)
            if not match:
                return None, None
            
            tool_name = match.group(1)
            args_str = match.group(2).strip()
            
            if not args_str:
                return tool_name, {}
            
            # 尝试解析参数
            tool_args = {}
            
            # 方法1: JSON格式 {"key": "value"}
            if args_str.startswith('{') and args_str.endswith('}'):
                try:
                    tool_args = json.loads(args_str)
                    return tool_name, tool_args
                except json.JSONDecodeError:
                    pass
            
            # 方法2: 关键字参数格式 key="value", key2="value2"
            try:
                # 简单的关键字参数解析
                import ast
                # 构造一个函数调用字符串来解析
                func_call = f"func({args_str})"
                tree = ast.parse(func_call, mode='eval')
                call_node = tree.body
                
                if isinstance(call_node, ast.Call):
                    # 解析关键字参数
                    for keyword in call_node.keywords:
                        if isinstance(keyword.value, ast.Constant):
                            tool_args[keyword.arg] = keyword.value.value
                        elif isinstance(keyword.value, ast.Str):  # Python < 3.8
                            tool_args[keyword.arg] = keyword.value.s
                    
                    # 解析位置参数
                    for i, arg in enumerate(call_node.args):
                        if isinstance(arg, ast.Constant):
                            # 根据工具映射参数名
                            if tool_name == "write_to_file" and i == 0:
                                tool_args["file_path"] = arg.value
                            elif tool_name == "write_to_file" and i == 1:
                                tool_args["content"] = arg.value
                            elif tool_name == "read_file" and i == 0:
                                tool_args["file_path"] = arg.value
                            elif tool_name == "create_directory" and i == 0:
                                tool_args["directory_path"] = arg.value
                            elif tool_name == "delete_file" and i == 0:
                                tool_args["file_path"] = arg.value
                            elif tool_name == "list_files" and i == 0:
                                tool_args["directory_path"] = arg.value
                            elif tool_name == "write_code" and i == 0:
                                tool_args["file_path"] = arg.value
                            elif tool_name == "write_code" and i == 1:
                                tool_args["code_description"] = arg.value
                            elif tool_name == "execute_code" and i == 0:
                                tool_args["code"] = arg.value
                            else:
                                tool_args[f"arg_{i}"] = arg.value
                        elif isinstance(arg, ast.Str):  # Python < 3.8
                            # 同样的映射逻辑
                            if tool_name == "write_to_file" and i == 0:
                                tool_args["file_path"] = arg.s
                            elif tool_name == "write_to_file" and i == 1:
                                tool_args["content"] = arg.s
                            elif tool_name == "read_file" and i == 0:
                                tool_args["file_path"] = arg.s
                            elif tool_name == "create_directory" and i == 0:
                                tool_args["directory_path"] = arg.s
                            elif tool_name == "delete_file" and i == 0:
                                tool_args["file_path"] = arg.s
                            elif tool_name == "list_files" and i == 0:
                                tool_args["directory_path"] = arg.s
                            elif tool_name == "write_code" and i == 0:
                                tool_args["file_path"] = arg.s
                            elif tool_name == "write_code" and i == 1:
                                tool_args["code_description"] = arg.s
                            elif tool_name == "execute_code" and i == 0:
                                tool_args["code"] = arg.s
                            else:
                                tool_args[f"arg_{i}"] = arg.s
                
                return tool_name, tool_args
                
            except (SyntaxError, ValueError) as e:
                logger.warning(f"AST parsing failed: {e}")
                # 方法3: 简单字符串分割（备用方案）
                if '"' in args_str:
                    # 提取引号中的内容
                    import re
                    quotes = re.findall(r'"([^"]*)"', args_str)
                    if quotes:
                        # 根据工具类型映射参数
                        if tool_name in ["read_file", "delete_file"] and len(quotes) >= 1:
                            tool_args["file_path"] = quotes[0]
                        elif tool_name == "create_directory" and len(quotes) >= 1:
                            tool_args["directory_path"] = quotes[0]
                        elif tool_name == "list_files" and len(quotes) >= 1:
                            tool_args["directory_path"] = quotes[0]
                        elif tool_name == "write_to_file" and len(quotes) >= 2:
                            tool_args["file_path"] = quotes[0]
                            tool_args["content"] = quotes[1]
                        elif tool_name == "write_code" and len(quotes) >= 2:
                            tool_args["file_path"] = quotes[0]
                            tool_args["code_description"] = quotes[1]
                        elif tool_name == "execute_code" and len(quotes) >= 1:
                            tool_args["code"] = quotes[0]
                        else:
                            tool_args["content"] = quotes[0]
                
                return tool_name, tool_args
        
        except Exception as e:
            logger.warning(f"Failed to parse action: {action_content}, error: {e}")
            return None, None
        
        return None, None
    
    async def execute_tool(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """执行工具调用"""
        try:
            if tool_name not in self.tool_registry:
                return f"❌ 工具 '{tool_name}' 不存在。可用工具: {list(self.tool_registry.keys())}"
            
            client, tool_info = self.tool_registry[tool_name]
            
            # 调用工具
            result = await client.call_tool(tool_name, tool_args)
            
            # 解析结果
            content = result.get("content", [])
            texts = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    texts.append(item.get("text", ""))
                elif hasattr(item, "text"):
                    texts.append(item.text)
            
            response_text = "\n".join(texts) if texts else str(result)
            return response_text
            
        except Exception as e:
            logger.exception(f"Tool execution failed: {tool_name}")
            return f"❌ 工具执行失败: {str(e)}"
    
    def build_prompt(self, task: str, steps: List[ReActStep], available_tools: List[str]) -> str:
        """构建ReAct提示"""
        from data.prompt_template import react_system_prompt_template
        
        # 构建工具列表
        tool_descriptions = []
        for tool_name in available_tools:
            if tool_name in self.tool_registry:
                _, tool_info = self.tool_registry[tool_name]
                description = tool_info.get('description', '无描述')
                tool_descriptions.append(f"- {tool_name}: {description}")
        
        tool_list_str = "\n".join(tool_descriptions)
        
        # 获取环境信息
        import os
        current_dir = "/home/eddy/python/ai-agent-demo"
        try:
            file_list = []
            for item in os.listdir(current_dir):
                if os.path.isdir(os.path.join(current_dir, item)):
                    file_list.append(f"📁 {item}/")
                else:
                    file_list.append(f"📄 {item}")
            file_list_str = "\n".join(file_list[:15])
            if len(os.listdir(current_dir)) > 15:
                file_list_str += "\n... (更多文件)"
        except Exception:
            file_list_str = "无法获取文件列表"
        
        # 构造系统提示
        system_prompt = react_system_prompt_template.replace("${tool_list}", tool_list_str)
        system_prompt = system_prompt.replace("${operating_system}", "Linux (WSL2)")
        system_prompt = system_prompt.replace("${file_list}", file_list_str)
        
        # 构建历史对话
        conversation = f"{system_prompt}\n\n<question>{task}</question>\n"
        
        # 添加历史步骤
        for step in steps:
            if step.step_type == StepType.THOUGHT:
                conversation += f"<thought>{step.content}</thought>\n"
            elif step.step_type == StepType.ACTION:
                conversation += f"<action>{step.content}</action>\n"
            elif step.step_type == StepType.OBSERVATION:
                conversation += f"<observation>{step.content}</observation>\n"
        
        # 如果没有历史步骤，添加引导提示
        if not steps:
            conversation += "\n请开始思考如何解决这个问题，记住必须先用 <thought> 标签思考，然后用 <action> 标签选择工具执行操作。\n"
        
        return conversation
    
    async def run(self, task: str) -> ReActResult:
        """
        运行ReAct推理
        
        Args:
            task: 要完成的任务描述
            
        Returns:
            ReAct执行结果
        """
        steps = []
        step_number = 0
        
        # 获取可用工具列表
        available_tools = list(self.tool_registry.keys())
        
        logger.info(f"Starting ReAct reasoning for task: {task[:50]}...")
        logger.info(f"Available tools: {available_tools}")
        
        try:
            while step_number < self.max_steps:
                step_number += 1
                logger.info(f"ReAct Step {step_number}")
                
                # 构建提示
                prompt = self.build_prompt(task, steps, available_tools)
                
                # 获取LLM响应
                try:
                    if hasattr(self.llm, 'invoke'):
                        response = self.llm.invoke(prompt)
                    else:
                        response = self.llm(prompt)
                    
                    if hasattr(response, 'content'):
                        response = response.content
                    elif not isinstance(response, str):
                        response = str(response)
                        
                except Exception as e:
                    logger.error(f"LLM invocation failed: {e}")
                    return ReActResult(
                        success=False,
                        final_answer="",
                        steps=steps,
                        total_steps=step_number,
                        error_message=f"LLM调用失败: {str(e)}"
                    )
                
                # 解析响应
                step_type, content, tool_name, tool_args = self.parse_llm_response(response)
                
                logger.info(f"Parsed step: {step_type.value}, content: {content[:100]}...")
                
                # 处理不同类型的步骤
                if step_type == StepType.FINAL_ANSWER:
                    # 到达最终答案
                    final_step = ReActStep(
                        step_type=step_type,
                        content=content,
                        step_number=step_number
                    )
                    steps.append(final_step)
                    
                    return ReActResult(
                        success=True,
                        final_answer=content,
                        steps=steps,
                        total_steps=step_number
                    )
                
                elif step_type == StepType.THOUGHT:
                    # 添加思考步骤
                    thought_step = ReActStep(
                        step_type=step_type,
                        content=content,
                        step_number=step_number
                    )
                    steps.append(thought_step)
                
                elif step_type == StepType.ACTION:
                    # 添加行动步骤
                    action_step = ReActStep(
                        step_type=step_type,
                        content=content,
                        tool_name=tool_name,
                        tool_args=tool_args,
                        step_number=step_number
                    )
                    steps.append(action_step)
                    
                    # 执行工具
                    if tool_name and tool_args is not None:
                        logger.info(f"Executing tool: {tool_name} with args: {tool_args}")
                        observation = await self.execute_tool(tool_name, tool_args)
                    else:
                        observation = f"❌ 无法解析工具调用: {content}"
                    
                    # 添加观察步骤
                    observation_step = ReActStep(
                        step_type=StepType.OBSERVATION,
                        content=observation,
                        step_number=step_number
                    )
                    steps.append(observation_step)
                    
                    logger.info(f"Tool result: {observation[:200]}...")
                
                else:
                    # 未知步骤类型，当作思考处理
                    thought_step = ReActStep(
                        step_type=StepType.THOUGHT,
                        content=content,
                        step_number=step_number
                    )
                    steps.append(thought_step)
            
            # 达到最大步数限制
            return ReActResult(
                success=False,
                final_answer="",
                steps=steps,
                total_steps=step_number,
                error_message=f"达到最大步数限制 ({self.max_steps})"
            )
            
        except Exception as e:
            logger.exception("ReAct reasoning failed")
            return ReActResult(
                success=False,
                final_answer="",
                steps=steps,
                total_steps=step_number,
                error_message=f"推理过程出错: {str(e)}"
            )
    
    def format_result(self, result: ReActResult) -> str:
        """格式化ReAct结果为可读文本"""
        output = []
        output.append("🤖 ReAct推理过程")
        output.append("=" * 50)
        
        for step in result.steps:
            if step.step_type == StepType.THOUGHT:
                output.append(f"\n💭 思考 (步骤 {step.step_number}):")
                output.append(step.content)
            elif step.step_type == StepType.ACTION:
                output.append(f"\n🔧 行动 (步骤 {step.step_number}):")
                output.append(step.content)
            elif step.step_type == StepType.OBSERVATION:
                output.append(f"\n👁️ 观察:")
                output.append(step.content)
            elif step.step_type == StepType.FINAL_ANSWER:
                output.append(f"\n✅ 最终答案:")
                output.append(step.content)
        
        if not result.success:
            output.append(f"\n❌ 推理失败: {result.error_message}")
        
        output.append(f"\n📊 总步数: {result.total_steps}")
        
        return "\n".join(output)
