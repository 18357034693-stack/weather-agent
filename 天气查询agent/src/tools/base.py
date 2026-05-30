"""工具基类 — 所有 Tool 的抽象基类。

每个工具自带 JSON Schema 定义，LLM 通过 Schema 理解如何调用。
"""

from abc import ABC, abstractmethod


class BaseTool(ABC):
    """工具的抽象基类。

    子类必须实现: name, description, parameters, execute

    新增工具只需：
    1. 继承 BaseTool
    2. 实现 4 个抽象方法/属性
    3. 在 registry 中注册
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """工具名称（LLM 通过此名称调用）。"""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """工具描述（告知 LLM 何时使用此工具）。"""
        ...

    @property
    @abstractmethod
    def parameters(self) -> dict:
        """工具参数 JSON Schema。

        例如:
        {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称，中文或英文"
                }
            },
            "required": ["city"]
        }
        """
        ...

    @abstractmethod
    def execute(self, params: dict) -> str:
        """执行工具逻辑，返回结果字符串。

        Args:
            params: LLM 传入的参数（已从 JSON Schema 验证过的 dict）

        Returns:
            工具执行结果（通常是 JSON 字符串或人类可读文本）
        """
        ...

    def to_anthropic_format(self) -> dict:
        """生成 Anthropic Messages API 格式的工具定义。"""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.parameters,
        }

    def to_openai_format(self) -> dict:
        """生成 OpenAI Chat Completions API 格式的工具定义。"""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
