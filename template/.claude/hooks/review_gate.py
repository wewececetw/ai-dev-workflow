#!/usr/bin/env python3
"""第 3 層審查關卡：使用者自己打出「看過：…」之後，才准 commit 原始碼改動。

- UserPromptSubmit：收到「看過：<改了什麼>，因為<為什麼>」時檢查格式並記錄。
- PreToolUse：沒有對應目前內容的紀錄就擋 git commit；保護紀錄檔與關卡本身。
- --report：列出這次的原始碼改動、行數與風險。
- --high：把這次改動升級成高風險。
- 使用者回「懂了 …」時，把這句接在已記錄的說明後面。
設定讀 .claude/workflow.json 的 review_gate。
"""
import datetime
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workflow_common import DEFAULTS, is_ignored, load_workflow, matches_any, project_root  # noqa: E402

NOTE = re.compile(r"^看過(?!了)\s*[：:，,、]?\s*(.*)$", re.S)
FOLLOW = re.compile(r"^懂了\s*[：:，,。、]?\s*(.*)$", re.S)
REASON = re.compile(r"因為|因爲|爲了|为了|為了|避免|防止|所以|以免|免得|才能|好讓")
ANSWER = re.compile(r"答案\s*[：:]?\s*(.*)", re.S)
COMMIT = re.compile(r"\bgit\b[^|;&\n]*\bcommit\b")
RUNTIME_FILES = ["*.sqlite", "*.sqlite-*", "*.sqlite3", "*.sqlite3-*", "*.db", "*.db-journal", "*.db-wal", "*.db-shm", "*.pyc", ".DS_Store"]
PROTECTED = [".claude/review-state.json", ".claude/hooks/review_gate.py", ".claude/hooks/review-gate.sh", ".claude/settings.json"]
ALLOWED_CALL = re.compile(r"^(?:cd\s+[^;&|<>$]+\s*&&\s*)?python3\s+(?:-B\s+)?(?:\./)?\.claude/hooks/review_gate\.py\s+--(report|high)$")
READ_ONLY = re.compile(r"^(cat|head|tail|grep|wc|ls|diff|git\s+(diff|show|log|status|add))\s[^<>|;&\x60$]*$")
WRITE_CMD = re.compile(r"(^|[\s;&|(])(rm|mv|cp|touch|truncate|tee|ln|dd|install|patch|python3?|perl|ruby|node)\s"
                       r"|\bsed\b[^|;&]*\s-i|\bgit\s+(checkout|restore|rm|mv)\b")


def git(*args):
    """在專案根目錄執行 git，回傳輸出。"""
    r = subprocess.run(["git", "-c", "core.quotepath=off"] + list(args), cwd=root, capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def base():
    """比對基準；還沒有任何 commit 時用空樹。"""
    return git("rev-parse", "--verify", "-q", "HEAD").strip() or git("hash-object", "-t", "tree", "/dev/null").strip()


def is_source(path):
    """是否算進審查的原始碼。測試、文件、lock 檔與執行時產生的檔案不算。"""
    name = os.path.basename(path)
    if path.split("/")[0] in ("docs", ".claude", ".git") or path.startswith(cfg["test_dir"].strip("/") + "/"):
        return False
    if is_ignored(path, cfg) or "__pycache__" in path.split("/") or matches_any(name, RUNTIME_FILES):
        return False
    if any(fnmatch.fnmatch(path, g) or fnmatch.fnmatch(name, g) for g in gate["exclude"]):
        return False
    if any(path == d.strip("/") or path.startswith(d.strip("/") + "/") for d in cfg.get("source_dirs") or []):
        return True
    return any(fnmatch.fnmatch(path, g) for g in cfg.get("fingerprint_files") or [])


def read(path):
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def changes():
    """列出相對 HEAD 的原始碼改動：{路徑: (新增行, 刪除行)}，含未追蹤的新檔。"""
    rev = base()
    out = {}
    for p in git("diff", "--name-only", "--no-renames", "-z", rev).split("\0"):
        if not p or not is_source(p):
            continue
        diff = git("diff", "--no-renames", "--no-color", "-U0", rev, "--", p).split("\n@@", 1)
        lines = diff[1].splitlines()[1:] if len(diff) > 1 else []
        out[p] = ([l[1:] for l in lines if l.startswith("+")], [l[1:] for l in lines if l.startswith("-")])
    for p in git("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
        if p and is_source(p) and os.path.isfile(os.path.join(root, p)):
            out[p] = (read(p).splitlines(), [])
    return out


def fingerprint(files):
    """改動內容的指紋；改動之後又變了，指紋就不同。"""
    h = hashlib.sha256(base().encode())
    for p in sorted(files):
        full = os.path.join(root, p)
        h.update(p.encode() + b"\0")
        if os.path.isfile(full):
            with open(full, "rb") as f:
                h.update(hashlib.sha256(f.read()).digest())
        else:
            h.update(b"deleted")
    return h.hexdigest()


def risk_of(path, added, removed):
    """回傳這個檔案被判定為高風險的原因；一般改動回傳空字串。"""
    for g in gate["high_risk_paths"]:
        if fnmatch.fnmatch(path, g):
            return "路徑 " + g
    text = "\n".join(added + removed)
    for k in gate["high_risk_keywords"]:
        m = re.search(k, text)
        if m:
            return m.group(0)
    return ""


def load_state():
    try:
        return json.loads(read(STATE))
    except Exception:
        return {}


def save_state(state):
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def summary():
    """整理這次改動。"""
    files = changes()
    fp = fingerprint(files)
    state = load_state()
    rows = [(p, len(a), len(r), risk_of(p, a, r)) for p, (a, r) in sorted(files.items())]
    high = any(row[3] for row in rows) or state.get("high") == fp
    return {"rows": rows, "lines": sum(a + r for _, a, r, _ in rows), "high": high, "fp": fp, "state": state}


def reviewed(s):
    return bool(s["state"].get("note")) and s["state"].get("fingerprint") == s["fp"]


def report():
    s = summary()
    if not s["rows"]:
        print("免審：沒有原始碼改動。")
        return
    print("原始碼 %d 行（上限 %d）｜%s" % (s["lines"], gate["max_lines"], "高風險" if s["high"] else "一般"))
    for p, a, r, why in s["rows"]:
        print("- %s  +%d -%d  %s" % (p, a, r, "高風險（%s）" % why if why else "一般"))
    if s["lines"] > gate["max_lines"]:
        print("超過上限：先拆小；拆不開時使用者要在說明裡註明「不拆」和原因。")
    if reviewed(s):
        print("已記錄的說明（原文放進 commit 訊息）：\n看過：" + s["state"]["note"])
    else:
        print("尚未記錄使用者的說明。")


def squash(text):
    return re.sub(r"\s+", "", text)


def recent_claude_text(path):
    """取出對話紀錄裡最近幾則 Claude 的回覆和按鈕文字。"""
    if not path:
        return ""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 2000000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return ""
    found = []
    for line in reversed(lines):
        if '"assistant"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant":
            continue
        content = (d.get("message") or {}).get("content")
        for b in content if isinstance(content, list) else []:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text":
                found.append(b.get("text") or "")
            elif b.get("type") == "tool_use" and b.get("name") in ("mcp__ccd_turn__wrap_up", "AskUserQuestion"):
                found.append(json.dumps(b.get("input"), ensure_ascii=False))
        if len(found) >= 12:
            break
    return squash("\n".join(found))


def check_note(note, s, transcript):
    """回傳說明不合格的原因；合格回傳 None。"""
    if len(squash(note)) < 12:
        return "說明太短，請寫出這輪改了什麼、為什麼。"
    if not REASON.search(note):
        return "請補上原因，用「因為」「為了」「避免」「防止」「所以」其中一個詞。"
    answer = ANSWER.search(note)
    if s["lines"] > gate["max_lines"] and "不拆" not in note:
        return "原始碼改了 %d 行，超過上限 %d 行。請先拆小；拆不開就在說明裡註明「不拆」和原因。" % (s["lines"], gate["max_lines"])
    said = recent_claude_text(transcript)
    parts = [note[:answer.start()], answer.group(1)] if answer else [note]
    for part in parts:
        part = squash(part).strip("。，,；;")
        if said and len(part) >= 6 and part in said:
            return "這段說明和 Claude 剛說過的話一樣，請用自己的話重寫。"
    return None


def block(reason):
    print(json.dumps({"decision": "block", "reason": "審查關卡：" + reason}, ensure_ascii=False))
    sys.exit(0)


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "已擋下：" + reason}}, ensure_ascii=False))
    sys.exit(0)


def on_prompt(data):
    prompt = (data.get("prompt") or "").strip()
    if "<pasted_content" in prompt and re.search(r"^\s*(看過(?!了)|懂了)", prompt, re.M):
        block("審查說明請自己打，不要貼上。")
    f = FOLLOW.match(prompt)
    if f:
        follow_up(f.group(1).strip())
        return
    m = NOTE.match(prompt)
    if not m:
        return
    s = summary()
    if not s["rows"]:
        return
    note = m.group(1).strip()
    problem = check_note(note, s, data.get("transcript_path"))
    if problem:
        block(problem)
    state = {"fingerprint": s["fp"], "note": note, "risk": "high" if s["high"] else "normal", "lines": s["lines"],
             "at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    if s["state"].get("high") == s["fp"]:
        state["high"] = s["fp"]
    save_state(state)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
        "審查關卡已記錄使用者的說明。commit 時把這段原文放進 commit 訊息：\n看過：" + note}}, ensure_ascii=False))


def follow_up(text):
    """答錯後使用者回「懂了 …」，接在已記錄的說明後面。"""
    s = summary()
    if not s["rows"] or not reviewed(s):
        return
    if len(squash(text)) < 4:
        block("請在「懂了」後面用一句話寫出你的理解。")
    state = s["state"]
    state["note"] = state["note"].split("\n懂了：")[0] + "\n懂了：" + text
    save_state(state)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext":
        "審查關卡已記錄。現在直接 commit，訊息最後附上這段原文：\n看過：" + state["note"]}}, ensure_ascii=False))


def check_commit(cmd):
    s = summary()
    if not s["rows"]:
        return
    if not reviewed(s):
        deny("這次的原始碼改動還沒有使用者的審查說明。請照 review-diff 呈現審查卡，"
             "等使用者自己打「看過：<改了什麼>，因為<為什麼>」再 commit。")
    text = cmd
    m = re.search(r"(?:\s-F\s*|--file[=\s])['\"]?([^\s'\"]+)", cmd)
    if m and os.path.isfile(os.path.join(root, m.group(1))):
        text += read(m.group(1))
    if squash(s["state"]["note"]) not in squash(text):
        deny("commit 訊息要附上使用者的審查說明原文。請在訊息最後空一行加上：\n看過：" + s["state"]["note"])


def on_tool(data):
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or root

    if tool == "mcp__ccd_turn__wrap_up":
        for a in ti.get("actions") or []:
            if isinstance(a, dict) and NOTE.match(str(a.get("label") or "").strip()):
                deny("審查說明要由使用者自己打，不能做成按鈕。")
        return

    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        paths = [ti.get("file_path"), ti.get("notebook_path")] + [e.get("file_path") for e in ti.get("edits") or [] if isinstance(e, dict)]
        for p in filter(None, paths):
            rel = os.path.relpath(os.path.realpath(os.path.join(cwd, p)), os.path.realpath(root)).replace(os.sep, "/")
            if rel in PROTECTED:
                deny("「%s」屬於審查關卡，只能由使用者本人修改。" % rel)
        return

    if tool != "Bash":
        return
    cmd = (ti.get("command") or "").strip()
    if ALLOWED_CALL.match(cmd):
        return
    if "review-state.json" in cmd:
        deny("審查紀錄只能由關卡寫入。要看紀錄請執行 python3 .claude/hooks/review_gate.py --report")
    if re.search(r"review[_-]gate\.(py|sh)", cmd) and not READ_ONLY.match(cmd):
        deny("審查關卡只能單獨執行 python3 .claude/hooks/review_gate.py --report 或 --high。")
    if ".claude/settings.json" in cmd and (">" in re.sub(r"\d?>&\s*\d|2>>?\s*\S+", "", cmd) or WRITE_CMD.search(cmd)):
        deny(".claude/settings.json 屬於審查關卡，只能由使用者本人修改。")
    if COMMIT.search(cmd):
        try:
            check_commit(cmd)
        except Exception as e:  # 關卡自己出錯時不可放行
            deny("審查關卡檢查時出錯：%r" % e)


def main():
    global root, cfg, gate, STATE
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    data = {}
    if not arg:
        try:
            data = json.load(sys.stdin)
        except Exception:
            return
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) if arg else project_root(data)
    cfg = load_workflow(root)
    gate = dict(DEFAULTS["review_gate"], **(cfg.get("review_gate") or {}))
    STATE = os.path.join(root, ".claude", "review-state.json")
    if gate.get("enabled") is not True:
        if arg:
            print("審查關卡未開啟。")
        return

    if arg == "--report":
        report()
    elif arg == "--high":
        save_state({"high": summary()["fp"]})
        print("已把這次改動升級成高風險。")
    elif arg:
        sys.exit("用法：review_gate.py --report | --high")
    elif data.get("hook_event_name") == "UserPromptSubmit":
        on_prompt(data)
    else:
        on_tool(data)


if __name__ == "__main__":
    main()
