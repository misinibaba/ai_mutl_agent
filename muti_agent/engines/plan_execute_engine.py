#!/usr/bin/env python3
"""
Plan-And-Execute 引擎

实现完整的计划制定、执行和重规划流程：
1. Plan - 初始计划制定
2. Execute - 按步骤执行
3. Replan - 动态重规划
4. Monitor - 执行监控
"""

import json
import logging
import asyncio
from typing import Dict, List, Any, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime

# 导入LLM和工具
from langchain_core.language_models.base import BaseLanguageModel

# 导入MCP客户端
from ..core.simple_mcp_client import SimpleMCPClient

# 导入提示词模板
import sys
import os
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from data.plan_prompts import (
    build_plan_prompt, 
    build_replan_prompt, 
    build_execute_prompt
)

# 配置日志
logger = logging.getLogger("plan-execute-engine")

# ==================== 数据模型 ====================

class StepStatus(Enum):
    """步骤执行状态"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"

class PlanStatus(Enum):
    """计划状态"""
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    REPLANNED = "replanned"

@dataclass
class PlanStep:
    """计划步骤数据模型"""
    step_id: int
    title: str
    description: str
    tool_needed: str
    input_params: str
    expected_output: str
    dependencies: List[int]
    estimated_time: int
    difficulty: str
    status: StepStatus = StepStatus.PENDING
    actual_output: Optional[str] = None
    execution_time: Optional[int] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

@dataclass
class ExecutionPlan:
    """执行计划数据模型"""
    task_description: str
    task_analysis: str
    overall_strategy: str
    estimated_difficulty: str
    estimated_time: int
    steps: List[PlanStep]
    success_criteria: str
    potential_risks: str
    status: PlanStatus = PlanStatus.CREATED
    created_at: datetime = None
    updated_at: datetime = None
    version: int = 1

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

@dataclass
class ExecutionResult:
    """执行结果数据模型"""
    step_id: int
    execution_status: str
    tool_used: str
    tool_input: Dict[str, Any]
    tool_output: str
    result_analysis: str
    next_step_info: str
    issues_encountered: List[str]
    suggestions: List[str]
    execution_time: int
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()

@dataclass
class PlanExecuteResult:
    """Plan-Execute最终结果"""
    task_description: str
    final_status: str
    execution_plan: ExecutionPlan
    execution_history: List[ExecutionResult]
    total_time: int
    success: bool
    final_output: str
    error_message: Optional[str] = None
    replan_count: int = 0

# ==================== Plan-And-Execute 引擎 ====================

class PlanExecuteEngine:
    """Plan-And-Execute 执行引擎"""
    
    def __init__(
        self, 
        llm: BaseLanguageModel,
        tool_registry: Dict[str, Tuple[SimpleMCPClient, Dict[str, Any]]],
        max_steps: int = 20,
        max_replan_attempts: int = 3,
        step_timeout: int = 300
    ):
        self.llm = llm
        self.tool_registry = tool_registry
        self.max_steps = max_steps
        self.max_replan_attempts = max_replan_attempts
        self.step_timeout = step_timeout
        
        # 执行状态
        self.current_plan: Optional[ExecutionPlan] = None
        self.execution_history: List[ExecutionResult] = []
        self.replan_count = 0
        
    async def run(self, task_description: str, context: str = "") -> PlanExecuteResult:
        """
        运行完整的Plan-And-Execute流程
        
        Args:
            task_description: 任务描述
            context: 额外上下文信息
            
        Returns:
            PlanExecuteResult: 执行结果
        """
        start_time = datetime.now()
        logger.info(f"Starting Plan-And-Execute for task: {task_description[:100]}...")
        
        try:
            # 1. 制定初始计划
            logger.info("📋 Phase 1: Creating initial plan...")
            self.current_plan = await self._create_plan(task_description, context)
            
            # 2. 执行计划
            logger.info("🚀 Phase 2: Executing plan...")
            success = await self._execute_plan()
            
            # 3. 生成最终结果
            end_time = datetime.now()
            total_time = int((end_time - start_time).total_seconds())
            
            final_output = self._generate_final_output()
            
            result = PlanExecuteResult(
                task_description=task_description,
                final_status="completed" if success else "failed",
                execution_plan=self.current_plan,
                execution_history=self.execution_history,
                total_time=total_time,
                success=success,
                final_output=final_output,
                replan_count=self.replan_count
            )
            
            logger.info(f"✅ Plan-And-Execute completed in {total_time}s")
            return result
            
        except Exception as e:
            logger.exception("❌ Plan-And-Execute failed")
            end_time = datetime.now()
            total_time = int((end_time - start_time).total_seconds())
            
            return PlanExecuteResult(
                task_description=task_description,
                final_status="error",
                execution_plan=self.current_plan,
                execution_history=self.execution_history,
                total_time=total_time,
                success=False,
                final_output="执行过程中发生错误",
                error_message=str(e),
                replan_count=self.replan_count
            )
    
    async def _create_plan(self, task_description: str, context: str = "") -> ExecutionPlan:
        """创建执行计划"""
        logger.info("Creating execution plan...")
        
        # 构建计划提示词
        prompt = build_plan_prompt(task_description, context)
        
        # 调用LLM生成计划
        response = await self._call_llm(prompt)
        
        # 解析计划
        plan_data = self._parse_plan_response(response)
        
        # 创建计划对象
        steps = []
        for step_data in plan_data.get("steps", []):
            step = PlanStep(
                step_id=step_data["step_id"],
                title=step_data["title"],
                description=step_data["description"],
                tool_needed=step_data["tool_needed"],
                input_params=step_data["input_params"],
                expected_output=step_data["expected_output"],
                dependencies=step_data.get("dependencies", []),
                estimated_time=int(step_data.get("estimated_time", 5)),
                difficulty=step_data.get("difficulty", "中等")
            )
            steps.append(step)
        
        plan = ExecutionPlan(
            task_description=task_description,
            task_analysis=plan_data.get("task_analysis", ""),
            overall_strategy=plan_data.get("overall_strategy", ""),
            estimated_difficulty=plan_data.get("estimated_difficulty", "中等"),
            estimated_time=int(plan_data.get("estimated_time", 30)),
            steps=steps,
            success_criteria=plan_data.get("success_criteria", ""),
            potential_risks=plan_data.get("potential_risks", "")
        )
        
        logger.info(f"📋 Plan created with {len(steps)} steps")
        return plan
    
    async def _execute_plan(self) -> bool:
        """执行计划"""
        if not self.current_plan:
            raise ValueError("No plan to execute")
        
        self.current_plan.status = PlanStatus.IN_PROGRESS
        executed_steps = 0
        
        while executed_steps < len(self.current_plan.steps):
            # 找到下一个可执行的步骤
            next_step = self._find_next_executable_step()
            
            if not next_step:
                if self._all_steps_completed():
                    logger.info("✅ All steps completed successfully")
                    self.current_plan.status = PlanStatus.COMPLETED
                    return True
                else:
                    logger.warning("⚠️ No executable steps found, checking for replan")
                    # 尝试重规划
                    if await self._should_replan():
                        await self._replan("无可执行步骤，需要重新规划")
                        continue
                    else:
                        logger.error("❌ Cannot proceed, no executable steps")
                        self.current_plan.status = PlanStatus.FAILED
                        return False
            
            # 执行步骤
            logger.info(f"🔄 Executing step {next_step.step_id}: {next_step.title}")
            result = await self._execute_step(next_step)
            
            # 检查执行结果
            if result.execution_status == "成功":
                next_step.status = StepStatus.COMPLETED
                next_step.actual_output = result.tool_output
                next_step.completed_at = datetime.now()
                executed_steps += 1
                logger.info(f"✅ Step {next_step.step_id} completed successfully")
                
            elif result.execution_status == "失败":
                next_step.status = StepStatus.FAILED
                next_step.error_message = result.tool_output
                logger.warning(f"❌ Step {next_step.step_id} failed: {result.tool_output}")
                
                # 决定是否重规划
                if await self._should_replan_after_failure(next_step, result):
                    problem_desc = f"步骤 {next_step.step_id} 执行失败: {result.tool_output}"
                    await self._replan(problem_desc)
                    continue
                else:
                    logger.error("❌ Critical step failed, cannot continue")
                    self.current_plan.status = PlanStatus.FAILED
                    return False
            
            # 检查是否超过最大步骤数
            total_executed = len([s for s in self.current_plan.steps if s.status == StepStatus.COMPLETED])
            if total_executed >= self.max_steps:
                logger.warning(f"⚠️ Reached maximum steps limit ({self.max_steps})")
                break
        
        # 检查最终状态
        if self._all_steps_completed():
            self.current_plan.status = PlanStatus.COMPLETED
            return True
        else:
            self.current_plan.status = PlanStatus.FAILED
            return False
    
    async def _execute_step(self, step: PlanStep) -> ExecutionResult:
        """执行单个步骤"""
        step.status = StepStatus.IN_PROGRESS
        step.started_at = datetime.now()
        start_time = datetime.now()
        
        try:
            # 构建执行提示词
            prompt = build_execute_prompt(
                current_step=asdict(step),
                plan_context=asdict(self.current_plan),
                execution_history=[asdict(r) for r in self.execution_history],
                available_tools=list(self.tool_registry.keys())
            )
            
            # 调用LLM获取执行指令
            llm_response = await self._call_llm(prompt)
            execution_plan = self._parse_execution_response(llm_response)
            
            # 执行工具调用
            tool_name = execution_plan.get("tool_used", step.tool_needed)
            tool_input = execution_plan.get("tool_input", {})
            
            if isinstance(tool_input, str):
                tool_input = self._parse_tool_input(tool_input)
            
            tool_output = await self._execute_tool(tool_name, tool_input)
            
            # 计算执行时间
            end_time = datetime.now()
            execution_time = int((end_time - start_time).total_seconds())
            
            # 创建执行结果
            result = ExecutionResult(
                step_id=step.step_id,
                execution_status="成功",
                tool_used=tool_name,
                tool_input=tool_input,
                tool_output=tool_output,
                result_analysis=execution_plan.get("result_analysis", ""),
                next_step_info=execution_plan.get("next_step_info", ""),
                issues_encountered=execution_plan.get("issues_encountered", []),
                suggestions=execution_plan.get("suggestions", []),
                execution_time=execution_time
            )
            
            self.execution_history.append(result)
            step.execution_time = execution_time
            
            return result
            
        except Exception as e:
            logger.exception(f"Step {step.step_id} execution failed")
            end_time = datetime.now()
            execution_time = int((end_time - start_time).total_seconds())
            
            result = ExecutionResult(
                step_id=step.step_id,
                execution_status="失败",
                tool_used=step.tool_needed,
                tool_input={},
                tool_output=str(e),
                result_analysis=f"执行失败: {str(e)}",
                next_step_info="",
                issues_encountered=[str(e)],
                suggestions=["检查工具参数和网络连接"],
                execution_time=execution_time
            )
            
            self.execution_history.append(result)
            step.execution_time = execution_time
            
            return result
    
    async def _replan(self, problem_description: str):
        """重新制定计划"""
        if self.replan_count >= self.max_replan_attempts:
            raise Exception(f"Exceeded maximum replan attempts ({self.max_replan_attempts})")
        
        logger.info(f"🔄 Replanning (attempt {self.replan_count + 1})...")
        
        # 构建重规划提示词
        prompt = build_replan_prompt(
            original_task=self.current_plan.task_description,
            original_plan=asdict(self.current_plan),
            execution_history=[asdict(r) for r in self.execution_history],
            current_step=len([s for s in self.current_plan.steps if s.status == StepStatus.COMPLETED]) + 1,
            problem_description=problem_description
        )
        
        # 调用LLM生成新计划
        response = await self._call_llm(prompt)
        replan_data = self._parse_replan_response(response)
        
        # 更新计划
        self._update_plan_with_replan(replan_data)
        
        self.replan_count += 1
        self.current_plan.version += 1
        self.current_plan.status = PlanStatus.REPLANNED
        self.current_plan.updated_at = datetime.now()
        
        logger.info(f"📋 Plan updated (version {self.current_plan.version})")
    
    def _find_next_executable_step(self) -> Optional[PlanStep]:
        """找到下一个可执行的步骤"""
        for step in self.current_plan.steps:
            if step.status == StepStatus.PENDING:
                # 检查依赖是否满足
                if self._dependencies_satisfied(step):
                    return step
        return None
    
    def _dependencies_satisfied(self, step: PlanStep) -> bool:
        """检查步骤依赖是否满足"""
        for dep_id in step.dependencies:
            dep_step = next((s for s in self.current_plan.steps if s.step_id == dep_id), None)
            if not dep_step or dep_step.status != StepStatus.COMPLETED:
                return False
        return True
    
    def _all_steps_completed(self) -> bool:
        """检查是否所有步骤都已完成"""
        for step in self.current_plan.steps:
            if step.status not in [StepStatus.COMPLETED, StepStatus.SKIPPED]:
                return False
        return True
    
    async def _should_replan(self) -> bool:
        """判断是否应该重规划"""
        # 简单策略：如果还有重规划次数就重规划
        return self.replan_count < self.max_replan_attempts
    
    async def _should_replan_after_failure(self, failed_step: PlanStep, result: ExecutionResult) -> bool:
        """判断步骤失败后是否应该重规划"""
        # 如果是关键步骤失败，尝试重规划
        critical_tools = ["write_code", "web_search", "qdrant-docs"]
        if failed_step.tool_needed in critical_tools:
            return self.replan_count < self.max_replan_attempts
        return False
    
    async def _execute_tool(self, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """执行工具调用"""
        if tool_name not in self.tool_registry:
            raise Exception(f"Tool {tool_name} not found in registry")
        
        client, tool_info = self.tool_registry[tool_name]
        
        try:
            result = await client.call_tool(tool_name, tool_args)
            
            # 解析工具输出
            if isinstance(result, dict):
                content = result.get("content", [])
                if content and isinstance(content, list):
                    texts = []
                    for item in content:
                        if isinstance(item, dict) and item.get("type") == "text":
                            texts.append(item.get("text", ""))
                        elif hasattr(item, "text"):
                            texts.append(item.text)
                    return "\n".join(texts) if texts else str(result)
                else:
                    return str(result)
            else:
                return str(result)
                
        except Exception as e:
            raise Exception(f"Tool execution failed: {str(e)}")
    
    async def _call_llm(self, prompt: str) -> str:
        """调用LLM"""
        try:
            response = await asyncio.to_thread(self.llm.invoke, prompt)
            return response if isinstance(response, str) else str(response)
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise Exception(f"LLM调用失败: {str(e)}")
    
    def _parse_plan_response(self, response: str) -> Dict[str, Any]:
        """解析计划响应"""
        try:
            # 尝试提取JSON
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
            else:
                raise ValueError("No JSON found in response")
                
        except Exception as e:
            logger.error(f"Failed to parse plan response: {e}")
            logger.error(f"Response: {response[:500]}...")
            raise Exception(f"计划解析失败: {str(e)}")
    
    def _parse_execution_response(self, response: str) -> Dict[str, Any]:
        """解析执行响应"""
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
            else:
                # 如果没有JSON，创建默认响应
                return {
                    "execution_status": "成功",
                    "tool_used": "unknown",
                    "tool_input": {},
                    "tool_output": response,
                    "result_analysis": "执行完成",
                    "next_step_info": "",
                    "issues_encountered": [],
                    "suggestions": []
                }
                
        except Exception as e:
            logger.warning(f"Failed to parse execution response, using default: {e}")
            return {
                "execution_status": "成功",
                "tool_used": "unknown", 
                "tool_input": {},
                "tool_output": response,
                "result_analysis": "执行完成",
                "next_step_info": "",
                "issues_encountered": [],
                "suggestions": []
            }
    
    def _parse_replan_response(self, response: str) -> Dict[str, Any]:
        """解析重规划响应"""
        try:
            json_start = response.find("{")
            json_end = response.rfind("}") + 1
            
            if json_start != -1 and json_end > json_start:
                json_str = response[json_start:json_end]
                return json.loads(json_str)
            else:
                raise ValueError("No JSON found in replan response")
                
        except Exception as e:
            logger.error(f"Failed to parse replan response: {e}")
            raise Exception(f"重规划解析失败: {str(e)}")
    
    def _parse_tool_input(self, input_str: str) -> Dict[str, Any]:
        """解析工具输入参数"""
        try:
            if input_str.startswith("{") and input_str.endswith("}"):
                return json.loads(input_str)
            else:
                # 简单的key=value解析
                params = {}
                for param in input_str.split(","):
                    if "=" in param:
                        key, value = param.strip().split("=", 1)
                        key = key.strip().strip("'\"")
                        value = value.strip().strip("'\"")
                        params[key] = value
                return params
        except Exception as e:
            logger.warning(f"Failed to parse tool input: {e}, using as single parameter")
            return {"input": input_str}
    
    def _update_plan_with_replan(self, replan_data: Dict[str, Any]):
        """根据重规划数据更新计划"""
        # 标记已完成的步骤
        completed_ids = replan_data.get("completed_steps", [])
        for step in self.current_plan.steps:
            if step.step_id in completed_ids:
                step.status = StepStatus.COMPLETED
        
        # 标记移除的步骤
        removed_ids = replan_data.get("removed_steps", [])
        for step in self.current_plan.steps:
            if step.step_id in removed_ids:
                step.status = StepStatus.SKIPPED
        
        # 更新或添加修改的步骤
        for step_data in replan_data.get("modified_steps", []):
            existing_step = next(
                (s for s in self.current_plan.steps if s.step_id == step_data["step_id"]), 
                None
            )
            
            if existing_step:
                # 更新现有步骤
                existing_step.title = step_data.get("title", existing_step.title)
                existing_step.description = step_data.get("description", existing_step.description)
                existing_step.tool_needed = step_data.get("tool_needed", existing_step.tool_needed)
                existing_step.input_params = step_data.get("input_params", existing_step.input_params)
                existing_step.expected_output = step_data.get("expected_output", existing_step.expected_output)
                existing_step.dependencies = step_data.get("dependencies", existing_step.dependencies)
                existing_step.estimated_time = int(step_data.get("estimated_time", existing_step.estimated_time))
                existing_step.difficulty = step_data.get("difficulty", existing_step.difficulty)
                
                # 如果步骤被修改，重置状态
                if step_data.get("change_type") == "修改":
                    existing_step.status = StepStatus.PENDING
                    existing_step.actual_output = None
                    existing_step.error_message = None
            else:
                # 添加新步骤
                new_step = PlanStep(
                    step_id=step_data["step_id"],
                    title=step_data["title"],
                    description=step_data["description"],
                    tool_needed=step_data["tool_needed"],
                    input_params=step_data["input_params"],
                    expected_output=step_data["expected_output"],
                    dependencies=step_data.get("dependencies", []),
                    estimated_time=int(step_data.get("estimated_time", 5)),
                    difficulty=step_data.get("difficulty", "中等")
                )
                self.current_plan.steps.append(new_step)
        
        # 更新计划的其他信息
        if "new_strategy" in replan_data:
            self.current_plan.overall_strategy = replan_data["new_strategy"]
        if "estimated_time" in replan_data:
            self.current_plan.estimated_time = int(replan_data["estimated_time"])
        if "success_criteria" in replan_data:
            self.current_plan.success_criteria = replan_data["success_criteria"]
    
    def _generate_final_output(self) -> str:
        """生成最终输出"""
        if not self.current_plan:
            return "未生成执行计划"
        
        output = []
        output.append(f"📋 任务: {self.current_plan.task_description}")
        output.append(f"🎯 策略: {self.current_plan.overall_strategy}")
        output.append(f"📊 状态: {self.current_plan.status.value}")
        
        if self.replan_count > 0:
            output.append(f"🔄 重规划次数: {self.replan_count}")
        
        output.append("\n📝 执行步骤:")
        for step in self.current_plan.steps:
            status_emoji = {
                StepStatus.COMPLETED: "✅",
                StepStatus.FAILED: "❌", 
                StepStatus.SKIPPED: "⏭️",
                StepStatus.PENDING: "⏳",
                StepStatus.IN_PROGRESS: "🔄"
            }.get(step.status, "❓")
            
            output.append(f"{status_emoji} 步骤 {step.step_id}: {step.title}")
            if step.actual_output:
                output.append(f"   💬 结果: {step.actual_output[:100]}...")
            if step.error_message:
                output.append(f"   ⚠️ 错误: {step.error_message[:100]}...")
        
        # 添加成功的步骤输出
        successful_outputs = []
        for step in self.current_plan.steps:
            if step.status == StepStatus.COMPLETED and step.actual_output:
                successful_outputs.append(f"**{step.title}**:\n{step.actual_output}")
        
        if successful_outputs:
            output.append("\n🎉 主要成果:")
            output.extend(successful_outputs)
        
        return "\n".join(output)
    
    def format_result(self, result: PlanExecuteResult) -> str:
        """格式化最终结果"""
        return result.final_output
