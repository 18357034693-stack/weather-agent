"""Anthropic Messages API Provider。

支持: Claude 官方 API 及任何实现 /v1/messages 的兼容代理。
"""

from anthropic import Anthropic

from .base import LLMProvider
from ..types import ProviderResponse, ToolCall


class AnthropicProvider(LLMProvider):
    """Anthropic Messages API 格式的 LLM Provider。"""

    def __init__(self, api_key: str, base_url: str | None = None, model: str = "claude-sonnet-4-20250514", temperature: float = 0.7):
        kwargs = {"api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = Anthropic(**kwargs)
        self._model = model
        self._temperature = temperature

    @property
    def provider_name(self) -> str:
        return "anthropic"

    def create_message(
        self,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
    ) -> ProviderResponse:
        """调用 Anthropic Messages API。"""
        try:
            response = self._client.messages.create(
                model=self._model,
                max_tokens=2048,
                temperature=self._temperature,
                system=system_prompt,
                messages=messages,
                tools=tools,
            )
        except Exception as e:
            return ProviderResponse(
                stop_reason="error",
                error_message=f"API 调用失败: {e}",
            )

        return self._parse_response(response)

    def _parse_response(self, response) -> ProviderResponse:
        """解析 Anthropic 响应为统一的 ProviderResponse。"""
        stop_reason = getattr(response, "stop_reason", "end_turn")

        # end_turn / max_tokens / stop_sequence / refusal → 返回文本
        if stop_reason in ("end_turn", "max_tokens", "stop_sequence", "refusal"):
            text = self._extract_text(response) or f"(对话停止: {stop_reason})"
            return ProviderResponse(text=text, stop_reason="end_turn")

        if stop_reason == "tool_use":
            tool_calls = self._extract_tool_calls(response)
            return ProviderResponse(tool_calls=tool_calls, stop_reason="tool_use")

        return ProviderResponse(
            stop_reason="error",
            error_message=f"未知的 stop_reason: {stop_reason}",
        )

    def _extract_text(self, response) -> str:
        """从响应中提取纯文本。"""
        parts: list[str] = []
        for block in response.content:
            if block.type == "text":
                parts.append(block.text)
            elif block.type == "tool_use":
                # end_turn 时正常情况下不应有 tool_use
                # 但某些模型可能在文本中混入未执行的 tool use
                parts.append(f"[工具调用: {block.name}]")
        return "\n\n".join(parts) if parts else ""

    def _extract_tool_calls(self, response) -> list[ToolCall]:
        """从响应中提取工具调用列表。"""
        calls: list[ToolCall] = []
        for block in response.content:
            if block.type == "tool_use":
                calls.append(ToolCall(
                    id=block.id,
                    name=block.name,
                    input=block.input if isinstance(block.input, dict) else {},
                ))
        return calls
