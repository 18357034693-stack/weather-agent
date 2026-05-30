#!/usr/bin/env python3
"""Weather Agent — 天气 & 穿搭推荐 Agent。

命令:
  python main.py             默认启动 Agent 对话
  python main.py run         启动 Agent 对话
  python main.py onboard     首次配置引导
  python main.py doctor      环境健康检查
"""

import argparse
import sys

# Windows GBK 控制台 Unicode 修复
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="weather-agent",
        description="🌤️ 天气 & 穿搭推荐 Agent — 基于 LLM Tool Use 的智能助手",
    )
    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # run — 启动 Agent 对话
    run_parser = subparsers.add_parser("run", help="启动 Agent 交互对话")

    # onboard — 首次配置引导
    onboard_parser = subparsers.add_parser("onboard", help="首次启动配置引导")

    # doctor — 环境健康检查
    doctor_parser = subparsers.add_parser("doctor", help="环境健康检查")

    args = parser.parse_args()

    if args.command == "onboard":
        from src.cli.onboard import run_onboard
        run_onboard()
    elif args.command == "doctor":
        from src.cli.doctor import run_doctor, print_doctor_report
        all_pass, checks = run_doctor()
        print_doctor_report(all_pass, checks)
        sys.exit(0 if all_pass else 1)
    elif args.command in ("run", None):
        # 默认命令: 启动 Agent 对话
        from src.cli.agent_chat import run_agent_chat
        run_agent_chat()
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
