#!/bin/bash
# 第 2 層 PostToolUse 自動 build（Edit|Write|MultiEdit）：依 .claude/workflow.json 的 build_cmd 執行，失敗時 exit 2。
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/post_edit_build.py"
