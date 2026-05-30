"""OpenAI Chat Completions API Provider。

支持: 任何实现 /v1/chat/completions 的服务
（Kimi/Moonshot, DeepSeek, Qwen, GPT-4, Ollama 等）。

关键转换：
- Anthropic tool 格式 → OpenAI function 格式
- Anthropic messages 格式 → OpenAI messages 格式
- OpenAI tool_calls 响应 → 统一 ToolCall
"""

import json

from openai import OpenAI

from .base import LLMProvider
from ..types import ProviderResponse, ToolCall


def _convert_tools_to_openai(tools: list[dict]) -> list[dict]:
    """将 Anthropic 格式的 tool 定义转为 OpenAI function 格式。

    Anthropic: {"name": "x", "description": "...", "input_schema": {...}}
    OpenAI:    {"type": "function", "function": {"name": "x", "description": "...", "parameters": {...}}}
    """
    result = []
    for tool in tools:
        result.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description", ""),
                "parameters": tool.get("input_schema", {}),
            },
        })
    return result


def _convert_messages_to_openai(
    system_prompt: str,
    messages: list[dict],
) -> list[dict]:
    """将内部消息列表转为 OpenAI Chat Completions 格式。

    内部格式同时兼容 Anthropic 的 content 结构（text block / tool_result block
    和 tool_use block）。转换逻辑：
    - system_prompt → 首条 role=system
    - user role + content 为 str → 直接透传
    - user role + content 为 list → 逐 block 转换
    - assistant role + content 为 str → 直接透传
    - assistant role + content 为 list → 逐 block 转换
      （含 tool_use block → 构造 assistant 消息 + tool_calls）
    """
    openai_msgs: list[dict] = []

    if system_prompt:
        openai_msgs.append({"role": "system", "content": system_prompt})

    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")

        if isinstance(content, str):
            # 简单文本消息，直接透传
            # 注意：Anthropic 的 assistant tool_use 不会是纯字符串
            openai_msgs.append({"role": role, "content": content})
        elif isinstance(content, list):
            # 复合 content（含 tool_use blocks, tool_result blocks 等）
            _convert_complex_message(openai_msgs, role, content)

    return openai_msgs


def _convert_complex_message(
    openai_msgs: list[dict],
    role: str,
    content: list[dict],
) -> None:
    """转换含 blocks 的复杂消息。"""
    text_parts: list[str] = []
    tool_calls: list[dict] = []
    tool_results: list[dict] = []

    for block in content:
        if not isinstance(block, dict):
            continue
        block_type = block.get("type", "")

        if block_type == "text":
            text_parts.append(block.get("text", ""))
        elif block_type == "tool_use":
            tool_calls.append({
                "id": block.get("id", ""),
                "type": "function",
                "function": {
                    "name": block.get("name", ""),
                    "arguments": json.dumps(block.get("input", {}), ensure_ascii=False),
                },
            })
        elif block_type == "tool_result":
            tool_results.append({
                "role": "tool",
                "tool_call_id": block.get("tool_use_id", ""),
                "content": block.get("content", ""),
            })

    # 文本部分 → assistant message
    if text_parts:
        openai_msgs.append({"role": "assistant", "content": "\n".join(text_parts)})

    # tool_calls → assistant message with tool_calls
    if tool_calls:
        openai_msgs.append({
            "role": "assistant",
            "content": None,
            "tool_calls": tool_calls,
        })

    # tool_results → tool messages
    for tr in tool_results:
        openai_msgs.append(tr)


class OpenAICompatProvider(LLMProvider):
    """OpenAI Chat Completions API 格式的 LLM Provider。"""

    def __init__(
        self,
        api_key: str,
        base_url: str | None = None,
        model: str = "gpt-4o",
        temperature: float = 0.7,
    ):
        kwargs: dict = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = OpenAI(**kwargs)
        self._model = model
        self._temperature = temperature

    @property
    def provider_name(self) -> str:
        return "openai"

    def create_message(
        self,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
    ) -> ProviderResponse:
        """调用 OpenAI Chat Completions API。"""
        openai_msgs = _convert_messages_to_openai(system_prompt, messages)
        openai_tools = _convert_tools_to_openai(tools) if tools else None

        try:
            kwargs: dict = {
                "model": self._model,
                "messages": openai_msgs,
                "temperature": self._temperature,
                "max_tokens": 2048,
            }
            if openai_tools:
                kwargs["tools"] = openai_tools
                kwargs["tool_choice"] = "auto"

            response = self._client.chat.completions.create(**kwargs)
        except Exception as e:
            return ProviderResponse(
                stop_reason="error",
                error_message=f"API 调用失败: {e}",
            )

        return self._parse_response(response)

    def _parse_response(self, response) -> ProviderResponse:
        """解析 OpenAI 响应为统一的 ProviderResponse。"""
        choice = response.choices[0] if response.choices else None
        if not choice:
            return ProviderResponse(
                stop_reason="error",
                error_message="API 返回空 choices",
            )

        finish_reason = getattr(choice, "finish_reason", "stop")

        if finish_reason in ("stop", "length"):
            text = choice.message.content or ""
            return ProviderResponse(text=text, stop_reason="end_turn")

        if finish_reason == "tool_calls":
            tool_calls = self._extract_tool_calls(choice)
            return ProviderResponse(tool_calls=tool_calls, stop_reason="tool_use")

        return ProviderResponse(
            stop_reason="error",
            error_message=f"未知的 finish_reason: {finish_reason}",
        )

    def _extract_tool_calls(self, choice) -> list[ToolCall]:
        """从 OpenAI choice 中提取工具调用。"""
        calls: list[ToolCall] = []
        for tc in choice.message.tool_calls or []:
            # 解析 arguments JSON 字符串 → dict
            try:
                args = json.loads(tc.function.arguments) if tc.function.arguments else {}
            except json.JSONDecodeError:
                args = {}

            calls.append(ToolCall(
                id=tc.id or "",
                name=tc.function.name,
                input=args,
            ))
        return calls
