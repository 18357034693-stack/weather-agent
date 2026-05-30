"""环境健康检查 — 检测配置、依赖、网络连通性。

用法: python main.py doctor
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

import requests


class CheckStatus(Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class CheckItem:
    name: str
    status: CheckStatus
    message: str
    fix: str | None = None


def _check_env_file() -> CheckItem:
    """检查 .env 文件是否存在。"""
    from src.config.settings import PROJECT_ROOT

    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        return CheckItem(
            name=".env 文件",
            status=CheckStatus.PASS,
            message=f"存在: {env_path}",
        )
    else:
        return CheckItem(
            name=".env 文件",
            status=CheckStatus.FAIL,
            message=".env 文件不存在",
            fix="运行 'python main.py onboard' 进行首次配置",
        )


def _check_config_fields() -> CheckItem:
    """检查必要配置字段。"""
    try:
        from src.config.settings import get_settings, ConfigError
        settings = get_settings()
    except ConfigError as e:
        return CheckItem(
            name="配置字段",
            status=CheckStatus.FAIL,
            message=f"配置错误: {e}",
            fix="运行 'python main.py onboard' 重新配置",
        )
    except Exception as e:
        return CheckItem(
            name="配置字段",
            status=CheckStatus.FAIL,
            message=f"加载配置失败: {e}",
            fix="检查 .env 文件格式是否正确",
        )

    issues = []
    if not settings.api_key:
        issues.append("API Key 未设置")
    if not settings.model_name:
        issues.append("MODEL_NAME 未设置")

    if issues:
        return CheckItem(
            name="配置字段",
            status=CheckStatus.FAIL,
            message="; ".join(issues),
            fix="在 .env 中填写缺失字段",
        )

    return CheckItem(
        name="配置字段",
        status=CheckStatus.PASS,
        message=f"格式={settings.api_format}, 模型={settings.model_name}",
    )


def _check_api_connectivity() -> CheckItem:
    """测试 API 连通性。"""
    try:
        from src.config.settings import get_settings, reload_settings

        reload_settings()  # 确保使用最新配置
        settings = get_settings()

        if settings.api_format == "anthropic":
            return _check_anthropic_api(settings)
        else:
            return _check_openai_api(settings)
    except Exception as e:
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.FAIL,
            message=f"测试失败: {e}",
            fix="检查 API Key 和 Base URL 是否正确",
        )


def _check_anthropic_api(settings) -> CheckItem:
    """测试 Anthropic API。"""
    try:
        from anthropic import Anthropic
    except ImportError:
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.FAIL,
            message="anthropic 库未安装",
            fix="运行 'pip install anthropic'",
        )

    try:
        kwargs = {"api_key": settings.api_key}
        if settings.base_url:
            kwargs["base_url"] = settings.base_url
        client = Anthropic(**kwargs)
        response = client.messages.create(
            model=settings.model_name,
            max_tokens=10,
            messages=[{"role": "user", "content": "hi"}],
        )
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.PASS,
            message=f"连接成功 (模型: {settings.model_name})",
        )
    except Exception as e:
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.WARN,
            message=f"API 调用失败: {e}",
            fix="检查 API Key 是否正确、Base URL 是否可访问、模型名是否支持",
        )


def _check_openai_api(settings) -> CheckItem:
    """测试 OpenAI API。"""
    try:
        from openai import OpenAI
    except ImportError:
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.FAIL,
            message="openai 库未安装",
            fix="运行 'pip install openai'",
        )

    try:
        kwargs = {"api_key": settings.api_key}
        if settings.base_url:
            kwargs["base_url"] = settings.base_url
        client = OpenAI(**kwargs)
        response = client.chat.completions.create(
            model=settings.model_name,
            max_tokens=10,
            messages=[{"role": "user", "content": "hi"}],
        )
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.PASS,
            message=f"连接成功 (模型: {settings.model_name})",
        )
    except Exception as e:
        return CheckItem(
            name="API 连通性",
            status=CheckStatus.WARN,
            message=f"API 调用失败: {e}",
            fix="检查 API Key 是否正确、Base URL 是否可访问、模型名是否支持",
        )


def _check_dependencies() -> CheckItem:
    """检查 Python 依赖。"""
    deps = {
        "anthropic": "anthropic",
        "openai": "openai",
        "requests": "requests",
        "dotenv": "python-dotenv",
    }
    missing = []
    for import_name, pip_name in deps.items():
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pip_name)

    if missing:
        return CheckItem(
            name="Python 依赖",
            status=CheckStatus.FAIL,
            message=f"缺少: {', '.join(missing)}",
            fix=f"运行 'pip install {' '.join(missing)}'",
        )

    return CheckItem(
        name="Python 依赖",
        status=CheckStatus.PASS,
        message="所有依赖已安装",
    )


def _check_weather_api() -> CheckItem:
    """检查天气 API 连通性。"""
    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": 39.9,
                "longitude": 116.4,
                "current": "temperature_2m",
            },
            timeout=10,
        )
        resp.raise_for_status()
        return CheckItem(
            name="天气 API (Open-Meteo)",
            status=CheckStatus.PASS,
            message="连接成功",
        )
    except Exception:
        # 尝试备用源
        try:
            resp = requests.get("https://wttr.in/Beijing?format=j1", timeout=15)
            resp.raise_for_status()
            return CheckItem(
                name="天气 API",
                status=CheckStatus.WARN,
                message="Open-Meteo 不可用，备用源 wttr.in 可用",
                fix="Open-Meteo 可能被墙或服务异常，系统将自动使用备用源",
            )
        except Exception:
            return CheckItem(
                name="天气 API",
                status=CheckStatus.FAIL,
                message="Open-Meteo 和 wttr.in 均不可用",
                fix="检查网络连接，或稍后重试",
            )


def run_doctor() -> tuple[bool, list[CheckItem]]:
    """执行全部健康检查。

    Returns:
        (all_pass, results): 是否全部通过, 检查结果列表
    """
    checks = [
        _check_env_file(),
        _check_dependencies(),
        _check_config_fields(),
        _check_api_connectivity(),
        _check_weather_api(),
    ]

    all_pass = all(c.status != CheckStatus.FAIL for c in checks)
    return all_pass, checks


def print_doctor_report(all_pass: bool, checks: list[CheckItem]) -> None:
    """打印健康检查报告。"""
    print()
    print("=" * 60)
    print("  🔍 环境健康检查")
    print("=" * 60)

    for check in checks:
        if check.status == CheckStatus.PASS:
            icon = "✅"
        elif check.status == CheckStatus.WARN:
            icon = "⚠️"
        else:
            icon = "❌"

        print(f"\n  {icon} {check.name}")
        print(f"     {check.message}")
        if check.fix:
            print(f"     💡 修复: {check.fix}")

    print()
    print("-" * 60)
    if all_pass:
        print("  ✅ 所有检查通过，环境就绪！")
    else:
        print("  ❌ 存在问题需要修复。")
        print("  提示: 运行 'python main.py onboard' 可重新配置")
    print("=" * 60)
    print()
