#!/usr/bin/env python3
"""第 2 層 PostToolUse：改到原始碼或建置設定時，自動執行 workflow.json 的 build_cmd。
build_cmd 為空字串時不做事。失敗時把錯誤寫到 stderr 並 exit 2，讓 Claude 立刻看到。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workflow_common import load_workflow, project_root, run_cmd  # noqa: E402

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

root = project_root(data)
cfg = load_workflow(root)
cmd = (cfg.get("build_cmd") or "").strip()
if not cmd:
    sys.exit(0)

ti = data.get("tool_input") or {}
paths = []
if ti.get("file_path"):
    paths.append(ti["file_path"])
for e in ti.get("edits") or []:
    if isinstance(e, dict) and e.get("file_path"):
        paths.append(e["file_path"])

exts = tuple(x.lower() for x in cfg.get("source_exts") or [])
if not paths:
    sys.exit(0)
if exts and not any(p.lower().endswith(exts) for p in paths):
    sys.exit(0)

code, out = run_cmd(cmd, root, timeout=170)
if code == 0:
    sys.exit(0)

lines = [l for l in out.splitlines() if "error" in l.lower() or "錯誤" in l or "fatal" in l.lower()]
detail = "\n".join(dict.fromkeys(lines)) or out
if len(detail) > 6000:
    detail = detail[-6000:]
print("PostToolUse 自動 build 失敗（%s）。請先修正以下錯誤再繼續：\n%s" % (cmd, detail), file=sys.stderr)
sys.exit(2)
