"""LLM Provider 抽象基类 — 统一 Anthropic 和 OpenAI 两种 API 格式。"""

from abc import ABC, abstractmethod

from ..types import ProviderResponse


class LLMProvider(ABC):
    """LLM 服务提供者的抽象接口。

    每种 API 格式（Anthropic Messages / OpenAI Chat Completions）
    各自实现此类，Agent Loop 只依赖此接口。
    """

    @abstractmethod
    def create_message(
        self,
        system_prompt: str,
        messages: list[dict],
        tools: list[dict],
    ) -> ProviderResponse:
        """发送消息到 LLM，返回统一格式的响应。

        Args:
            system_prompt: 系统提示词
            messages: 历史消息列表 (role/content 格式)
            tools: 工具定义列表 (provider 特定格式)

        Returns:
            ProviderResponse: stop_reason 为 "end_turn" | "tool_use" | "error"
        """
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """返回 provider 名称，用于日志和调试。"""
        ...
