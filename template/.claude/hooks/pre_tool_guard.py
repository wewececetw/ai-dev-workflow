#!/usr/bin/env python3
"""第 1 層 PreToolUse 防護：機密檔、危險指令、測試鎖、維護案模式的修改範圍。讀 stdin JSON，擋下時輸出 deny JSON。"""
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
        deny("已擋下：測試鎖仍存在。commit 前請先用單獨一個指令移除 .claude/TEST_LOCK（審查說明記錄後，或經使用者確認後）。")

# ---- 維護案模式（maintenance_mode 為 true 才啟用；沒設定或 false 時完全不影響）----
# 範圍筆記 .claude/maintenance-scope.md 由 Claude 撰寫、使用者確認。
# 筆記裡的機器可讀行：「狀態：已確認」「允許：路徑」「同意保護路徑：路徑」。
SCOPE_FILE = os.path.join(".claude", "maintenance-scope.md")
WRITE_CMD = re.compile(r"(^|[\s;&|(])(rm|mv|cp|touch|truncate|tee|ln|dd|install|patch)\s"
                       r"|\bsed\b[^|;&]*\s-i|\bperl\b[^|;&]*\s-i|\bgit\s+(checkout|restore|rm|mv)\b")


def rel_of(path):
    """轉成相對專案根目錄的路徑；專案外的路徑回傳 None。"""
    p = path if os.path.isabs(path) else os.path.join(cwd, path)
    rel = os.path.relpath(os.path.normpath(p), os.path.normpath(root))
    return None if rel.startswith("..") else rel.replace(os.sep, "/")


def is_source(rel):
    """是否為受維護案範圍限制的原始碼：在 source_dirs 底下，或副檔名在 source_exts 裡。測試目錄不算。"""
    top = rel.split("/")[0]
    if top in (test_dir, "docs", ".claude", ".git"):
        return False
    if top in [d.strip("/").split("/")[0] for d in cfg.get("source_dirs") or []]:
        return True
    name = os.path.basename(rel)
    return any(name.lower().endswith(e.lower()) if e.startswith(".") else name == e
               for e in cfg.get("source_exts") or [])


def covered(rel, rules):
    """rel 是否等於某條規則，或在某條規則的目錄底下。"""
    for r in rules:
        r = r.strip().strip("'\"").replace("\\", "/")
        r = r[2:] if r.startswith("./") else r
        r = r.rstrip("/")
        if r and (rel == r or rel.startswith(r + "/") or fnmatch.fnmatch(rel, r)):
            return True
    return False


def read_scope():
    """讀範圍筆記。回傳 (是否已確認, 允許清單, 同意的保護路徑)。"""
    try:
        with open(os.path.join(root, SCOPE_FILE), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return False, [], []
    confirmed, allowed, approved = False, [], []
    for line in lines:
        s = re.sub(r"^[-*\s\`]*", "", line).replace("**", "").strip()
        m = re.match(r"^(狀態|confirmed)\s*[:：]\s*(.+)$", s, re.I)
        if m and m.group(2).strip().lower() in ("已確認", "yes", "true"):
            confirmed = True
        m = re.match(r"^(允許|allow)\s*[:：]\s*(.+)$", s, re.I)
        if m:
            allowed.append(m.group(2))
        m = re.match(r"^(同意保護路徑|approved-protected)\s*[:：]\s*(.+)$", s, re.I)
        if m:
            approved.append(m.group(2))
    return confirmed, allowed, approved


def check_maintenance(paths):
    confirmed, allowed, approved = read_scope()
    protected = cfg.get("maintenance_protected_paths") or []
    for p in paths:
        rel = rel_of(p)
        if rel is None or not is_source(rel):
            continue
        if not confirmed:
            deny("已擋下：維護案模式已開啟，但還沒有使用者確認過的範圍筆記，不能改原始碼「%s」。"
                 "請先讀相關模組，把筆記寫到 %s：這個功能會經過哪些檔案、原本的商業邏輯寫在哪一層、"
                 "原本的命名與寫法、這次要改的檔案（每個檔案一行「允許：路徑」）。"
                 "請使用者確認範圍後，再把「狀態：已確認」寫進筆記。測試和 docs/ 底下的文件仍可寫。" % (rel, SCOPE_FILE))
        if covered(rel, protected):
            if covered(rel, approved):
                continue  # 使用者已同意這次任務可以動這個保護路徑
            deny("已擋下：「%s」是保護中的核心路徑，這次任務還沒有使用者同意。請停下來說明為什麼需要改它，"
                 "使用者明確同意後，才在 %s 加一行「同意保護路徑：%s」。不要自己加上這一行。" % (rel, SCOPE_FILE, rel))
        if not covered(rel, allowed):
            deny("已擋下：維護案模式只允許修改範圍筆記列出的檔案，「%s」不在這次範圍內。"
                 "如果確實需要改它，請停下來說明原因，使用者同意後再把「允許：%s」加進 %s。不要自行擴大範圍。"
                 % (rel, rel, SCOPE_FILE))


if cfg.get("maintenance_mode") is True:
    import fnmatch
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        check_maintenance(paths)
    elif tool == "Bash":
        cmd = ti.get("command") or ""
        writes = ">" in re.sub(r"\d?>&\s*\d|2>>?\s*\S+", "", cmd) or WRITE_CMD.search(cmd)
        if writes:
            tokens = [t.strip("'\"();") for t in re.split(r"[\s=<>|;&]+", cmd)]
            check_maintenance([t for t in tokens if t and not t.startswith("-")])

sys.exit(0)
