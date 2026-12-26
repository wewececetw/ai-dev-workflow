#!/bin/bash
# 第 1 層 PreToolUse 防護（Edit|Write|MultiEdit|Bash）：機密檔、危險指令、測試鎖。實際判斷在 pre_tool_guard.py。
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/pre_tool_guard.py"
