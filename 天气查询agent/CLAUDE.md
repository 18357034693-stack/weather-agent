# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

天气 & 穿搭推荐 Agent，基于 LLM Tool Use 机制。核心概念：LLM 通过调用 `get_weather` 工具获取实时天气数据，再基于 System Prompt 中的穿搭规则推理穿搭建议。

## 命令

```bash
# 安装依赖
pip install -r requirements.txt

# 运行 Agent（交互式对话）
python main.py

# 配置引导
python main.py onboard

# 环境检查
python main.py doctor

# 快速导入测试
python -c "from src.tools.weather import WeatherTool; import json; print(json.dumps(json.loads(WeatherTool().execute({'city':'Beijing'})), ensure_ascii=False, indent=2))"
```

## 架构

```
main.py → CLI 路由 (argparse)
  ├── onboard → src/cli/onboard.py
  ├── doctor  → src/cli/doctor.py
  └── run     → src/cli/agent_chat.py → src/core/agent.py (Agent Loop)
                   ├── LLMProvider (Anthropic / OpenAI)
                   └── ToolRegistry → WeatherTool
```

### 分层依赖（下层不依赖上层）

1. `config/settings.py` — 无内部依赖
2. `core/types.py` — 无内部依赖
3. `tools/base.py` — 无内部依赖
4. `core/providers/base.py` → types
5. `core/providers/anthropic.py` → base, types
6. `core/providers/openai_compat.py` → base, types
7. `tools/registry.py` → base
8. `tools/weather.py` → base
9. `prompts/system.py` → config
10. `core/agent.py` → providers, types
11. `cli/doctor.py` → config
12. `cli/onboard.py` → config, doctor
13. `cli/agent_chat.py` → agent, providers, config, tools
14. `main.py` → cli

### 核心流程

```
用户输入 → agent_chat.py
         → run_agent(user_msg, provider, registry, system_prompt)
         → for turn in 1..max_turns:
             → provider.create_message(system, messages, tools)
             → if stop_reason == "end_turn": return text
             → if stop_reason == "tool_use":
                 → registry.dispatch(name, params)  # 执行工具
                 → 将 tool_result 追加到 messages
                 → 继续循环（LLM 拿到结果继续推理）
```

## 关键设计决策

1. **Outfit 不做成 Tool**：穿搭规则嵌入 System Prompt（`prompts/system.py`），LLM 拿到天气数据后直接推理穿搭。遵循"Tool 只做 LLM 做不到的事"原则。

2. **天气数据双源容错**：Open-Meteo（主源，免费）→ wttr.in（备用源）。`WeatherTool.execute()` 自动切换。

3. **Provider 模式**：`LLMProvider` 抽象 Anthropic 和 OpenAI 的 API 差异。Agent Loop 只依赖抽象接口，不感知具体 API 格式。

4. **工具注册中心**：`ToolRegistry` 单例管理所有 Tool。新增 Tool 只需继承 `BaseTool` → 注册即可，无需修改 Agent Loop。

## Windows 注意

- `main.py` 入口处已做 `sys.stdout.reconfigure(encoding='utf-8')` 处理控制台编码问题
- 如遇 GBK 编码错误，检查是否通过 `main.py` 启动（而非直接 `python -c`）
