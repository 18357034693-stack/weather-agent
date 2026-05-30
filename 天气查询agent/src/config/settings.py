"""配置加载模块 — 从 .env 读取并验证配置。"""

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass
class Settings:
    """Agent 全局配置。"""

    api_format: str  # "anthropic" | "openai"
    api_key: str
    model_name: str
    base_url: str | None = None
    max_turns: int = 10
    temperature: float = 0.7

    # 派生字段
    anthropic_api_key: str | None = None
    anthropic_base_url: str | None = None
    openai_api_key: str | None = None
    openai_base_url: str | None = None


_settings: Settings | None = None


def _find_env_file() -> Path | None:
    """查找 .env 文件（优先项目根目录）。"""
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        return env_path
    return None


def _resolve_api_key(settings: Settings, raw: dict) -> None:
    """根据 api_format 解析对应的 key 和 base_url。"""
    settings.anthropic_api_key = raw.get("ANTHROPIC_API_KEY")
    settings.anthropic_base_url = raw.get("ANTHROPIC_BASE_URL")
    settings.openai_api_key = raw.get("OPENAI_API_KEY")
    settings.openai_base_url = raw.get("OPENAI_BASE_URL")

    fmt = settings.api_format
    if fmt == "anthropic":
        if not settings.anthropic_api_key:
            raise ConfigError("ANTHROPIC_API_KEY 未设置，请在 .env 中配置")
        settings.api_key = settings.anthropic_api_key
        settings.base_url = settings.anthropic_base_url or None
    elif fmt == "openai":
        if not settings.openai_api_key:
            raise ConfigError("OPENAI_API_KEY 未设置，请在 .env 中配置")
        settings.api_key = settings.openai_api_key
        settings.base_url = settings.openai_base_url or None
    else:
        raise ConfigError(f"不支持的 API_FORMAT: {fmt}，仅支持 'anthropic' 或 'openai'")


class ConfigError(Exception):
    """配置错误。"""


def get_settings() -> Settings:
    """获取全局配置单例。首次调用时从 .env 加载。"""
    global _settings
    if _settings is not None:
        return _settings

    env_path = _find_env_file()
    if env_path:
        load_dotenv(env_path)

    raw = dict(os.environ)

    api_format = raw.get("API_FORMAT", "anthropic").strip().lower()
    if api_format not in ("anthropic", "openai"):
        raise ConfigError(
            f"API_FORMAT 必须为 'anthropic' 或 'openai'，当前值: '{api_format}'"
        )

    model_name = raw.get("MODEL_NAME", "").strip()
    if not model_name:
        raise ConfigError("MODEL_NAME 未设置，请在 .env 中配置")

    settings = Settings(
        api_format=api_format,
        api_key="",  # 由 _resolve_api_key 填充
        model_name=model_name,
        max_turns=int(raw.get("MAX_TURNS", "10")),
        temperature=float(raw.get("TEMPERATURE", "0.7")),
    )
    _resolve_api_key(settings, raw)
    _settings = settings
    return _settings


def reload_settings() -> Settings:
    """强制重新加载配置（用于 onboard 后刷新）。"""
    global _settings
    _settings = None
    return get_settings()


# ── 穿搭规则常量（供 system prompt 和 doctor 参考） ──

OUTFIT_RULES = {
    "layers": [
        ("≤5°C", "羽绒服/厚外套 + 保暖内层（毛衣、保暖内衣）"),
        ("6–12°C", "厚外套或毛衣 + 长袖内搭"),
        ("13–18°C", "轻便外套、针织衫或卫衣"),
        ("19–24°C", "长袖衬衫/薄夹克，早晚可加轻薄外套"),
        ("25–30°C", "短袖、连衣裙，清爽透气"),
        (">30°C", "短袖短裤/吊带，轻薄透气面料，注意防晒"),
    ],
    "modifiers": [
        ("降雨/降雪", "必须带伞或穿防水外套、防水鞋"),
        ("风速 > 30 km/h", "穿挡风外套，避免宽松易飘衣物"),
        ("湿度 > 80%", "选择透气材质（棉、麻），避免闷热"),
        ("强日照 + 高温", "戴墨镜、遮阳帽，涂抹防晒霜"),
    ],
}
