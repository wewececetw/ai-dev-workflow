#!/usr/bin/env python3
"""第 3 層 Stop 收工關卡：收工前自動執行 workflow.json 的 test_cmd。
- stop_hook_active 為 true 時直接 exit 0，避免無限循環。
- Red 階段（.claude/RED_PHASE 存在，且沒有 .claude/TEST_LOCK）時，紅燈是預期的：
  這時要停下來等使用者確認測試清單，所以不擋收工，也不會因為使用者想跳過而卡住。
- test_cmd 為空字串時不做事。
- 測試失敗時輸出 {"decision":"block","reason":...} 並 exit 0，阻止 Claude 收工。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workflow_common import load_workflow, project_root, run_cmd  # noqa: E402

try:
    data = json.load(sys.stdin)
except Exception:
    data = {}

if data.get("stop_hook_active") is True:
    sys.exit(0)

root = project_root(data)
red_phase = os.path.exists(os.path.join(root, ".claude", "RED_PHASE"))
locked = os.path.exists(os.path.join(root, ".claude", "TEST_LOCK"))
if red_phase and not locked:
    sys.exit(0)

cfg = load_workflow(root)
cmd = (cfg.get("test_cmd") or "").strip()
if not cmd:
    sys.exit(0)


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
    sys.exit(0)


code, out = run_cmd(cmd, root, timeout=290)
if code != 0:
    if len(out) > 8000:
        out = out[-8000:]
    block("Stop Hook 擋下收工：%s 沒有全部通過，還不能說做完了。請修正失敗的測試或實作後再結束。"
          "不要修改或刪除測試來讓它變綠；如果認為測試本身有錯，請停下來說明並詢問使用者。\n\n%s" % (cmd, out))

sys.exit(0)
