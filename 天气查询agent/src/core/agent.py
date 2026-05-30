"""Agent Loop — 核心 Tool Use 循环。

provider 无关，只依赖 LLMProvider 接口和 ToolRegistry。
"""

from collections.abc import Callable

from .providers.base import LLMProvider
from .types import ProviderResponse, tool_result_message, user_message


def _assistant_tool_use_message(tool_calls) -> dict:
    """构造 assistant 的工具调用消息（Anthropic 格式）。"""
    content: list[dict] = []
    for tc in tool_calls:
        content.append({
            "type": "tool_use",
            "id": tc.id,
            "name": tc.name,
            "input": tc.input,
        })
    return {"role": "assistant", "content": content}


class AgentLoopError(Exception):
    """Agent Loop 错误。"""


def run_agent(
    user_input: str,
    provider: LLMProvider,
    registry,
    system_prompt: str,
    *,
    max_turns: int = 10,
    on_tool_call: Callable[[str, dict], None] | None = None,
) -> str:
    """执行 Agent Tool Use 循环。

    Args:
        user_input: 用户输入
        provider: LLM Provider 实例
        registry: ToolRegistry 实例
        system_prompt: 系统提示词
        max_turns: 最大轮数（安全上限，防止死循环）
        on_tool_call: 工具调用回调 (tool_name, params) → None

    Returns:
        Agent 最终回复文本

    Raises:
        AgentLoopError: 超过最大轮数或发生错误
    """
    # 准备 Anthropic 格式的 tools（两个 provider 都接受此格式）
    tools = registry.get_anthropic_tools()

    # 消息历史
    messages: list[dict] = [user_message(user_input)]

    for turn in range(1, max_turns + 1):
        response: ProviderResponse = provider.create_message(
            system_prompt=system_prompt,
            messages=messages,
            tools=tools,
        )

        # ── 错误处理 ──
        if response.stop_reason == "error":
            return f"抱歉，请求出错: {response.error_message}"

        # ── 对话结束 ──
        if response.stop_reason == "end_turn":
            return response.text or "（模型未返回文本）"

        # ── 工具调用 ──
        if response.stop_reason == "tool_use" and response.tool_calls:
            # 1. 将 assistant 的工具调用加入历史
            messages.append(_assistant_tool_use_message(response.tool_calls))

            # 2. 执行每个工具调用并加入历史
            for tc in response.tool_calls:
                if on_tool_call:
                    on_tool_call(tc.name, tc.input)

                result_str = registry.dispatch(tc.name, tc.input)

                messages.append(tool_result_message(tc.id, result_str))

            # 3. 继续下一轮（LLM 拿到工具结果后继续推理）
            continue

        # ── 未知状态 ──
        return f"未知的 stop_reason: {response.stop_reason}"

    raise AgentLoopError(f"Agent 超过最大轮数 ({max_turns})，可能存在循环调用问题。")
