#!/bin/bash
# 第 3 層 PostToolUse 驗收關卡：記錄 spec-reviewer 與使用者的驗收結果；條件不足就勾「人已核對」時自動取消勾選並 exit 2。
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/acceptance_gate.py"
