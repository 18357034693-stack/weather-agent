"""工具注册中心 — 统一管理所有 Tool 的注册和调度。

单例模式，全局唯一。Agent Loop 通过此注册中心获取工具列表和分发执行。
"""

from .base import BaseTool


class ToolRegistry:
    """工具注册中心（单例）。

    职责：
    - 注册 Tool 实例
    - 提供 Anthropic / OpenAI 两种格式的工具定义列表
    - 按名称分发执行
    """

    def __init__(self):
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """注册一个工具。

        Raises:
            ValueError: 工具名重复
        """
        if tool.name in self._tools:
            raise ValueError(f"工具名 '{tool.name}' 已被注册")
        self._tools[tool.name] = tool

    def dispatch(self, name: str, params: dict) -> str:
        """按名称分发执行工具。

        Args:
            name: 工具名称
            params: 工具参数

        Returns:
            工具执行结果字符串

        Raises:
            KeyError: 工具名未注册
        """
        tool = self._tools.get(name)
        if not tool:
            available = ", ".join(self._tools.keys()) or "(无)"
            return f"错误: 未找到工具 '{name}'。可用工具: {available}"
        try:
            return tool.execute(params)
        except Exception as e:
            return f"工具执行出错 ({name}): {e}"

    def get_anthropic_tools(self) -> list[dict]:
        """返回 Anthropic 格式的工具定义列表。"""
        return [t.to_anthropic_format() for t in self._tools.values()]

    def get_openai_tools(self) -> list[dict]:
        """返回 OpenAI 格式的工具定义列表。"""
        return [t.to_openai_format() for t in self._tools.values()]

    @property
    def tool_names(self) -> list[str]:
        """已注册的工具名称列表。"""
        return list(self._tools.keys())

    @property
    def tool_count(self) -> int:
        """已注册的工具数量。"""
        return len(self._tools)


# 全局单例
_registry: ToolRegistry | None = None


def get_registry() -> ToolRegistry:
    """获取全局 ToolRegistry 单例。"""
    global _registry
    if _registry is None:
        _registry = ToolRegistry()
    return _registry
