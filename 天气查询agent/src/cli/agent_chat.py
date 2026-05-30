"""主 Agent 交互对话 — OpenClaw 风格的专业终端界面。

用法: python main.py [run]
"""

import sys

from src.config.settings import get_settings, ConfigError
from src.core.agent import run_agent, AgentLoopError
from src.core.providers.anthropic import AnthropicProvider
from src.core.providers.openai_compat import OpenAICompatProvider
from src.prompts.system import build_system_prompt
from src.tools.registry import get_registry
from src.tools.weather import WeatherTool


def run_agent_chat() -> None:
    """启动主 Agent 交互对话循环。"""
    # ── 自动健康检查 ──
    _auto_doctor()

    # ── 加载配置 ──
    try:
        settings = get_settings()
    except ConfigError as e:
        _error(f"配置错误: {e}")
        _hint("运行 'python main.py onboard' 进行首次配置")
        return

    # ── 创建 Provider ──
    try:
        if settings.api_format == "anthropic":
            provider = AnthropicProvider(
                api_key=settings.api_key,
                base_url=settings.base_url,
                model=settings.model_name,
                temperature=settings.temperature,
            )
        else:
            provider = OpenAICompatProvider(
                api_key=settings.api_key,
                base_url=settings.base_url,
                model=settings.model_name,
                temperature=settings.temperature,
            )
    except Exception as e:
        _error(f"初始化 Provider 失败: {e}")
        return

    # ── 注册工具 ──
    registry = get_registry()
    if registry.tool_count == 0:
        registry.register(WeatherTool())

    # ── System Prompt ──
    system_prompt = build_system_prompt()

    # ── 欢迎信息 ──
    _banner(settings)

    # ── 对话循环 ──
    while True:
        try:
            user_input = input("\x1b[1m\x1b[36m❯ \x1b[0m").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            _dim("Goodbye.")
            print()
            break

        if not user_input:
            continue

        # 特殊命令
        if _handle_command(user_input):
            continue

        # ── 执行 Agent ──
        print()
        try:
            result = run_agent(
                user_input=user_input,
                provider=provider,
                registry=registry,
                system_prompt=system_prompt,
                max_turns=settings.max_turns,
                on_tool_call=_on_tool_call,
            )
        except AgentLoopError as e:
            _warn(str(e))
            continue
        except Exception as e:
            _error(f"运行出错: {e}")
            continue

        # 输出结果
        print(f"  \x1b[1m\x1b[35mWeather Agent\x1b[0m")
        print(f"  {_dim_line()}")
        for line in result.split("\n"):
            print(f"  {line}")
        print()


def _on_tool_call(name: str, params: dict) -> None:
    """工具调用回调 — 简洁输出。"""
    label = _dim("tool") + f" \x1b[33m{name}\x1b[0m"
    safe = {k: str(v)[:60] for k, v in params.items()}
    print(f"  {label} {safe}")
    print()


def _handle_command(user_input: str) -> bool:
    """处理特殊命令。"""
    cmd = user_input.lower()

    if cmd in ("/exit", "/quit", "/q"):
        print()
        _dim("Goodbye.")
        print()
        sys.exit(0)

    if cmd in ("/help", "/h"):
        print()
        print("  \x1b[1mCommands\x1b[0m")
        print(f"  {_dim('/help')}       Show this help")
        print(f"  {_dim('/exit')}       Quit")
        print(f"  {_dim('/doctor')}     Run health check")
        print()
        print("  \x1b[1mExamples\x1b[0m")
        print(f"  {_dim('>')} 北京今天天气怎么样？")
        print(f"  {_dim('>')} What should I wear in Tokyo?")
        print(f"  {_dim('>')} 三亚和哈尔滨现在分别什么天气？")
        print()
        return True

    if cmd in ("/doctor", "/d"):
        print()
        _auto_doctor()
        return True

    return False


def _auto_doctor() -> None:
    """快速健康检查，有问题时警告。"""
    from src.cli.doctor import run_doctor, CheckStatus

    try:
        all_pass, checks = run_doctor()
    except Exception as e:
        _warn(f"健康检查失败: {e}")
        return

    failures = [c for c in checks if c.status == CheckStatus.FAIL]
    warnings = [c for c in checks if c.status == CheckStatus.WARN]

    if failures:
        print(f"  \x1b[31m✗\x1b[0m {len(failures)} check(s) failed:")
        for c in failures:
            print(f"    - {c.name}: {c.message}")
            if c.fix:
                print(f"      Fix: {c.fix}")
        print()

    if warnings and not failures:
        print(f"  \x1b[33m!\x1b[0m {len(warnings)} warning(s):")
        for c in warnings:
            print(f"    - {c.name}: {c.message}")
        print()

    if not failures and not warnings:
        _dim("  Health check: all clear")
        print()


def _banner(settings) -> None:
    """OpenClaw 风格 banner。"""
    print()
    print(f"  \x1b[1;36mWeather Agent\x1b[0m  {_dim('·')}  {settings.api_format}  {_dim('·')}  {settings.model_name}")
    print(f"  {_dim('Type /help for commands, Ctrl+C to exit')}")
    print()


# ── Terminal helpers ──

def _dim(text: str) -> str:
    return f"\x1b[2m{text}\x1b[0m"


def _dim_line() -> str:
    return "\x1b[2m──\x1b[0m"


def _error(msg: str) -> None:
    print(f"\n  \x1b[31m✗\x1b[0m {msg}\n")


def _warn(msg: str) -> None:
    print(f"  \x1b[33m!\x1b[0m {msg}\n")


def _hint(msg: str) -> None:
    print(f"  {_dim(msg)}\n")
