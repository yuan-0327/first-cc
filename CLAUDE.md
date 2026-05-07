# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

`first-cc` — 桌面番茄钟（Pomodoro Timer），Python tkinter 构建的单文件应用。

## Commands

```bash
# 启动应用
python pomodoro/pomodoro.py

# 或双击 start.bat（后台无窗口启动）
# 快捷键：Space 开始/暂停 | Esc 重置 | Ctrl+S 设置
```

## Architecture

Single-file app (`pomodoro/pomodoro.py`) with three classes:

- **PomodoroTimer** — 核心计时逻辑（状态机：idle/running/paused），与 UI 解耦，通过 callback 通知状态变化
- **PomodoroApp** — tkinter UI 主窗口，canvas 圆形进度条 + 自定义仿按钮 Frame
- **SettingsDialog** — Toplevel 设置弹窗

### Data Flow

```
PomodoroTimer (state machine)
  └─ tick() 每秒被 PomodoroApp._tick_loop() 调用
  └─ _on_complete() → 自动切换 work/short_break/long_break
  └─ _notify() → 触发所有 callbacks → _update_ui()
  └─ _save_config() / _save_stats() → JSON 持久化
```

### File Layout

```
first-cc/
├── pomodoro/
│   ├── pomodoro.py      # 主程序
│   ├── start.bat        # Windows 静默启动脚本
│   ├── config.json      # 用户配置（自动生成）
│   └── stats.json       # 番茄统计（自动生成）
├── .claude/
│   ├── settings.json    # Claude Code 设置
│   ├── settings.local.json
│   └── statusline.sh    # 状态栏脚本
└── CLAUDE.md
```

### Key Design Decisions

- **纯 stdlib**：仅依赖 Python 内置库（tkinter, winsound, json, threading, ctypes），零外部依赖
- **Frame 模拟按钮**：用 Frame + Label 实现自定义样式的可点击控件（hover 效果），避开 tkinter Button 样式限制
- **进度弧**：`canvas.create_arc(style="arc")` 实现圆形倒计时，随 `time_left/total_time` 比例更新 extent
- **暂停精度**：`elapsed_before_pause` 累计已过时间，避免暂停期间 time.time() 持续增长
- **统计持久化**：每日计数自动重置（对比 `last_date`），保留最近 50 条历史记录
- **通知降级**：优先 plyer → win32api → 静默跳过，无强制依赖

## Environment

- Python 3.12+ (no venv required, pure stdlib)
- Windows only（winsound, DPI awareness via ctypes）
- Git remote: `git@github.com:yuan-0327/first-cc.git`
