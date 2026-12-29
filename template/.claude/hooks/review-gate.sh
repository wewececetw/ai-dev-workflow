#!/bin/bash
# 第 3 層審查關卡（UserPromptSubmit 與 PreToolUse）：記錄使用者的「看過：…」說明；沒有說明就擋下 commit。實際判斷在 review_gate.py。
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$DIR/review_gate.py"
