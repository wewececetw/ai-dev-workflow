#!/usr/bin/env python3
"""第 1 層 PreToolUse 防護：機密檔、危險指令、測試鎖。讀 stdin JSON，擋下時輸出 deny JSON。"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workflow_common import load_workflow, project_root  # noqa: E402


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason}}, ensure_ascii=False))
    sys.exit(0)


try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)  # 讀不到輸入就不做決定

root = project_root(data)
cwd = data.get("cwd") or root
cfg = load_workflow(root)
test_dir = cfg["test_dir"].strip("/").split("/")[0]
tool = data.get("tool_name", "")
ti = data.get("tool_input") or {}
lock_on = os.path.exists(os.path.join(root, ".claude", "TEST_LOCK"))

SECRET = re.compile(r"^(\.env(\..*)?|.*credentials.*|.*secrets?\.[a-z0-9]+|id_rsa.*|id_ed25519.*|.*\.pem|.*\.key|.*\.pfx|.*\.p12)$", re.I)


def is_secret(path):
    base = os.path.basename(path.rstrip("/"))
    if base in (".env.example", ".env.sample", ".env.template"):
        return False
    return bool(SECRET.match(base))


def in_tests(path):
    p = path if os.path.isabs(path) else os.path.join(cwd, path)
    rel = os.path.relpath(os.path.normpath(p), os.path.normpath(root))
    return rel.split(os.sep)[0] == test_dir


if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
    paths = []
    for key in ("file_path", "notebook_path"):
        if ti.get(key):
            paths.append(ti[key])
    for e in ti.get("edits") or []:
        if isinstance(e, dict) and e.get("file_path"):
            paths.append(e["file_path"])
    for p in paths:
        if is_secret(p):
            deny("已擋下：不允許修改機密檔「%s」（.env、credentials、secrets、私鑰等）。如需調整請由使用者本人處理。" % os.path.basename(p))
    if lock_on:
        for p in paths:
            if in_tests(p):
                deny("已擋下：目前處於測試鎖定（.claude/TEST_LOCK 存在），實作階段不准修改 %s/ 底下的測試檔「%s」。"
                     "如果測試本身寫錯，請停下來說明原因，由使用者決定是否解除鎖定（刪除 .claude/TEST_LOCK）；"
                     "不要為了讓測試變綠而改測試。" % (test_dir, p))

if tool == "Bash":
    cmd = ti.get("command") or ""
    if re.search(r"(?:^|[\s;&|(])sudo\s", cmd):
        deny("已擋下：不允許使用 sudo。")
    # rm 帶遞迴旗標，且目標是 / 、/* 、~ 、$HOME 或 ..
    for m in re.finditer(r"(?:^|[\s;&|(])(?:sudo\s+)?rm\s+([^;&|]*)", cmd):
        args = m.group(1).split()
        flags = [a for a in args if a.startswith("-")]
        targets = [a.strip("'\"") for a in args if not a.startswith("-")]
        recursive = any(re.search(r"r", f, re.I) for f in flags if not f.startswith("--")) or "--recursive" in flags
        if recursive and any(t in ("/", "/*", "~", "~/", "$HOME", "$HOME/", "..", "../") for t in targets):
            deny("已擋下：危險指令 rm -rf 指向根目錄、家目錄或上層目錄，不允許執行。")
    if re.search(r"\bgit\s+push\b[^|;&]*\s(--force\b|-f\b|--force-with-lease\b)", cmd):
        deny("已擋下：不允許 git push --force（強制推送會覆蓋遠端歷史）。")
    if re.search(r"\bgit\s+reset\b[^|;&]*\s--hard\b", cmd):
        deny("已擋下：不允許 git reset --hard（會丟掉未提交的修改）。需要還原時請先跟使用者確認。")
    if re.search(r"\bgit\s+clean\b[^|;&]*\s-[^\s]*f", cmd):
        deny("已擋下：不允許 git clean -f（會刪除未追蹤的檔案）。")
    # 透過 shell 寫入或刪除機密檔
    if re.search(r"(>>?|\btee\b(\s+-a)?)\s*['\"]?([^\s'\"]*/)?\.env(\.[^\s'\"]*)?($|[\s'\"])", cmd) or \
       re.search(r"\b(rm|mv|cp)\b[^|;&]*\s['\"]?([^\s'\"]*/)?\.env(\.[^\s'\"]*)?($|[\s'\"])", cmd):
        deny("已擋下：不允許透過指令寫入、移動或刪除 .env 機密檔。")
    tdir = re.escape(test_dir) + "/"
    if lock_on and re.search(r"\b" + tdir, cmd) and \
       re.search(r"(>>?|\btee\b|\bsed\b[^|;&]*-i|\bperl\b[^|;&]*-i|\bmv\b|\brm\b|\bcp\b|\btruncate\b|\bgit\s+(checkout|restore|add)\b)", cmd):
        deny("已擋下：目前處於測試鎖定（.claude/TEST_LOCK 存在），不准透過指令修改、還原、暫存或刪除 %s/ 底下的測試檔。"
             "請停下來說明原因，由使用者決定是否解除鎖定。" % test_dir)
    if lock_on and re.search(r"\bgit\s+commit\b", cmd):
        deny("已擋下：測試鎖仍存在。commit 前請先用單獨一個指令移除 .claude/TEST_LOCK（經使用者確認後）。")

sys.exit(0)
