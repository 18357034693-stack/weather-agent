"""首次启动配置引导 — 交互式引导用户完成 .env 配置。

用法: python main.py onboard
"""

from pathlib import Path

from src.config.settings import PROJECT_ROOT


# ── 预设 API 配置 ──

PRESETS: dict[str, dict] = {
    "1": {
        "name": "Claude 官方 (Anthropic)",
        "api_format": "anthropic",
        "base_url": "",
        "help": "前往 https://console.anthropic.com 获取 API Key",
    },
    "2": {
        "name": "Kimi / Moonshot (OpenAI 兼容)",
        "api_format": "openai",
        "base_url": "https://api.moonshot.cn/v1",
        "help": "前往 https://platform.moonshot.cn 获取 API Key",
        "models": "moonshot-v1-8k, moonshot-v1-32k, moonshot-v1-128k",
    },
    "3": {
        "name": "DeepSeek (OpenAI 兼容)",
        "api_format": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "help": "前往 https://platform.deepseek.com 获取 API Key",
        "models": "deepseek-chat, deepseek-reasoner",
    },
    "4": {
        "name": "OpenAI 官方",
        "api_format": "openai",
        "base_url": "",
        "help": "前往 https://platform.openai.com 获取 API Key",
        "models": "gpt-4o, gpt-4o-mini",
    },
    "5": {
        "name": "自定义 Anthropic 兼容代理",
        "api_format": "anthropic",
        "base_url": "",
        "help": "任何实现 /v1/messages 端点的代理服务",
    },
    "6": {
        "name": "自定义 OpenAI 兼容代理",
        "api_format": "openai",
        "base_url": "",
        "help": "任何实现 /v1/chat/completions 端点的服务 (Qwen, Grok, Ollama 等)",
    },
}


def run_onboard() -> None:
    """执行交互式首次配置引导。"""
    print()
    print("=" * 60)
    print("  🦞 Weather Agent — 首次配置引导")
    print("=" * 60)
    print()
    print("  本向导将帮助你配置 LLM API 连接。")
    print("  所有配置保存在项目根目录的 .env 文件中。")
    print()

    # 检查已有配置
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        print(f"  ⚠️  .env 文件已存在: {env_path}")
        overwrite = input("  是否覆盖? [y/N]: ").strip().lower()
        if overwrite != "y":
            print("  已取消。保留现有配置。")
            print()
            return

    # 选择预设
    print()
    print("  请选择 API 服务商:")
    print()
    for key in sorted(PRESETS.keys(), key=int):
        preset = PRESETS[key]
        print(f"  [{key}] {preset['name']}")
    print()

    choice = input(f"  请输入选项 [1-{len(PRESETS)}]: ").strip()
    preset = PRESETS.get(choice)

    if not preset:
        print(f"  无效选项: {choice}，已取消。")
        print()
        return

    print()
    print(f"  已选择: {preset['name']}")
    print(f"  💡 {preset['help']}")
    print()

    # 填写配置
    api_key = input("  API Key: ").strip()
    if not api_key:
        print("  ❌ API Key 不能为空，已取消。")
        print()
        return

    base_url = preset.get("base_url", "")
    if choice in ("5", "6"):  # 自定义代理需要用户输入 URL
        base_url = input("  Base URL: ").strip()

    model_name = input(
        f"  模型名称 [{preset.get('models', 'claude-sonnet-4-20250514')}]: "
    ).strip()

    api_format = preset["api_format"]

    # 生成 .env
    _write_env(api_format, api_key, base_url, model_name)

    print()
    print(f"  ✅ 配置已保存到: {env_path}")
    print()

    # 自动运行 doctor
    run_doctor_now = input("  是否立即运行健康检查? [Y/n]: ").strip().lower()
    if run_doctor_now != "n":
        print()
        print("  正在运行健康检查...")
        from src.cli.doctor import run_doctor, print_doctor_report
        all_pass, checks = run_doctor()
        print_doctor_report(all_pass, checks)

    print()
    print("  配置完成！运行 'python main.py' 启动 Agent。")
    print()


def _write_env(api_format: str, api_key: str, base_url: str, model_name: str) -> None:
    """写入 .env 文件。"""
    lines = [
        "# Weather Agent 配置文件",
        f"# 生成时间: 运行 onboard 向导",
        "",
        f"API_FORMAT={api_format}",
        "",
    ]

    if api_format == "anthropic":
        lines.append(f"ANTHROPIC_API_KEY={api_key}")
        if base_url:
            lines.append(f"ANTHROPIC_BASE_URL={base_url}")
        else:
            lines.append("# ANTHROPIC_BASE_URL=  # 使用官方默认端点")
    else:
        lines.append(f"OPENAI_API_KEY={api_key}")
        if base_url:
            lines.append(f"OPENAI_BASE_URL={base_url}")
        else:
            lines.append("# OPENAI_BASE_URL=  # 使用官方默认端点")

    lines.extend([
        "",
        f"MODEL_NAME={model_name}",
        "TEMPERATURE=0.7",
        "MAX_TURNS=10",
        "",
    ])

    env_path = PROJECT_ROOT / ".env"
    env_path.write_text("\n".join(lines), encoding="utf-8")
