#!/bin/bash
# 第 3 層 Stop 收工關卡：依 .claude/workflow.json 的 test_cmd 執行，失敗時阻止收工；Red 階段等使用者確認測試時除外。
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/stop_test_gate.py"
