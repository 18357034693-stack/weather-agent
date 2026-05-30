"""核心类型定义 — Agent Loop 中使用的通用数据结构。"""

from dataclasses import dataclass, field


@dataclass
class ToolCall:
    """LLM 返回的工具调用请求。"""
    id: str
    name: str
    input: dict


@dataclass
class ProviderResponse:
    """LLM Provider 返回的统一响应。

    两种互斥情况：
    - stop_reason == "end_turn": text 有值，tool_calls 为空
    - stop_reason == "tool_use": tool_calls 有值，text 为 None
    - stop_reason == "error": 两者均为 None/空
    """
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    stop_reason: str = "end_turn"  # "end_turn" | "tool_use" | "error"
    error_message: str | None = None


def user_message(text: str) -> dict:
    """构造 user 角色消息。"""
    return {"role": "user", "content": text}


def tool_result_message(tool_call_id: str, content: str) -> dict:
    """构造工具执行结果消息。"""
    return {
        "role": "user",
        "content": [{
            "type": "tool_result",
            "tool_use_id": tool_call_id,
            "content": content,
        }],
    }
