#!/usr/bin/env python3
"""第 3 層驗收關卡：測試、spec-reviewer、使用者看過 demo，三者都過才准勾「人已核對」。

- spec-reviewer 結束（SubagentStop）、在前景結束（Agent 的 PostToolUse），或它用 SubagentHandback 交報告：
  讀回報中的「驗收結果：通過|不通過 <規格資料夾>」並記錄。背景執行的 spec-reviewer 只在 SubagentStop 才有結論。
- AskUserQuestion 結束：問題含「驗收 <規格資料夾>」時，記錄使用者選「過關」或其他答案。
- 改檔或跑指令後：發現 spec.md 新勾選「人已核對」，就檢查紀錄並實跑 test_cmd；不足則取消勾選。
紀錄綁定程式、測試、建置設定與 spec.md 的內容指紋，勾選提交前任何一處有改動就要重新驗收。
勾選提交後視為已結案，之後的改動屬於新任務，不回頭取消。
測試指令、測試目錄、AC 標記格式都讀 .claude/workflow.json。
"""
import fnmatch
import glob
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from workflow_common import load_workflow, project_root, run_cmd, test_files  # noqa: E402

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)

root = project_root(data)
cfg = load_workflow(root)
STATE = os.path.join(root, ".claude", "acceptance-state.json")
TICKED = re.compile(r"^(\s*[-*+]\s+\[)[xX](\][\s*]*人已核對)", re.M)
tool = data.get("tool_name", "")
event = data.get("hook_event_name", "")
ti = data.get("tool_input") or {}
resp = data.get("tool_response")


def read(path):
    """讀取文字檔。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def load_state():
    """讀取驗收紀錄；沒有或壞掉就當作沒驗收過。"""
    try:
        return json.loads(read(STATE))
    except Exception:
        return {}


def record(name, key, passed):
    """寫入一筆驗收結果，連同當下的內容指紋。"""
    state = load_state()
    state.setdefault(name, {})[key] = {"passed": passed, "fingerprint": fingerprint(name)}
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def spec_path(name):
    """規格資料夾名稱轉成 spec.md 路徑。"""
    return os.path.join(root, "docs", "specs", name, "spec.md")


# 執行時產生的資料與快取，不是程式內容：開網頁會寫入 SQLite，跑 Python 會產生 __pycache__。
RUNTIME_DIRS = ["__pycache__", ".pytest_cache"]
RUNTIME_FILES = ["*.sqlite", "*.sqlite-*", "*.sqlite3", "*.sqlite3-*", "*.db", "*.db-journal", "*.db-wal", "*.db-shm", "*.pyc"]


def fingerprint(name):
    """計算程式、測試、建置設定與 spec.md 的內容指紋；勾選核取方塊與執行時產生的資料不影響指紋。"""
    h = hashlib.sha256(re.sub(r"\[[xX]\]", "[ ]", read(spec_path(name))).encode())
    for p in sorted({p for g in (cfg.get("fingerprint_files") or []) for p in glob.glob(os.path.join(root, g))}):
        if os.path.isfile(p):
            h.update((os.path.basename(p) + read(p)).encode())
    tops = list(cfg.get("source_dirs") or []) + [cfg["test_dir"]]
    skip_dirs = set(cfg["ignore_dirs"]) | set(RUNTIME_DIRS)
    for top in sorted(set(tops)):
        for d, dirs, files in os.walk(os.path.join(root, top)):
            dirs[:] = sorted(x for x in dirs if x not in skip_dirs)
            for f in sorted(files):
                if f == ".DS_Store" or any(fnmatch.fnmatch(f, g) for g in RUNTIME_FILES):
                    continue
                p = os.path.join(d, f)
                h.update(os.path.relpath(p, root).encode())
                with open(p, "rb") as fh:
                    h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def ok(name, key):
    """該項驗收是否通過，且通過後內容沒再改過。"""
    r = load_state().get(name, {}).get(key, {})
    return r.get("passed") is True and r.get("fingerprint") == fingerprint(name)


def response_text(r):
    """只取 subagent 的回報內容，不取 prompt，避免把派工文字當成結果。"""
    if isinstance(r, str):
        return r
    content = r.get("content") if isinstance(r, dict) else r
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict))


def record_review(report):
    """讀 spec-reviewer 回報中的結論行並記錄；有結論字樣卻讀不懂時，把已記錄的審查結果全部改成未通過。"""
    found = re.findall(r"^[\s>*`-]*驗收結果[：:][\s*`*]*(通過|不通過)[\s*`]+(?:docs/specs/)?([\w.-]+)", report, re.M)
    if "驗收結果" in report and not any(n in names for _, n in found):
        for name in load_state():
            record(name, "reviewer", False)
        print("驗收關卡：讀不懂 spec-reviewer 的結論行，視為未通過。"
              "格式：驗收結果：通過 <規格資料夾>", file=sys.stderr)
        return False
    for name in {n for _, n in found if n in names}:
        record(name, "reviewer", all(v == "通過" for v, n in found if n == name))
    return True


def already_accepted(name):
    """勾選是否早已提交；這次指令才提交的不算，避免勾選和 commit 寫在一起就跳過檢查。"""
    def ticked(rev):
        r = subprocess.run(["git", "show", "%s:docs/specs/%s/spec.md" % (rev, name)],
                           cwd=root, capture_output=True, text=True)
        return r.returncode == 0 and bool(TICKED.search(r.stdout))
    just_committed = tool == "Bash" and re.search(r"\bgit\b[^|;&]*\bcommit\b", ti.get("command") or "")
    return ticked("HEAD") and (not just_committed or ticked("HEAD~1"))


def test_code():
    """合併測試目錄的原始碼，去掉常見的單行註解與區塊註解。"""
    chunks = []
    for p in test_files(root, cfg):
        try:
            chunks.append(read(p))
        except Exception:
            pass
    code = "\n".join(chunks)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.S)
    return re.sub(r"^\s*(//|#(?![!\[])).*?$", "", code, flags=re.M)


def missing_ac(name):
    """列出測試裡沒有標記對應的驗收條件。"""
    acs = re.findall(r"^- \[[ xX]\] (AC-\d+)\b", read(spec_path(name)), re.M)
    found = re.findall(cfg["ac_marker_regex"], test_code())
    have = set((x if isinstance(x, str) else next((g for g in x if g), "")).replace("_", "-") for x in found)
    return [a for a in acs if a not in have] if acs else ["spec 沒有任何 AC"]


def run_tests():
    """實跑 test_cmd；通過回傳 None，失敗回傳原因。"""
    cmd = (cfg.get("test_cmd") or "").strip()
    if not cmd:
        return "workflow.json 沒有設定 test_cmd，無法確認測試"
    code, out = run_cmd(cmd, root, timeout=270)
    if code == 0:
        return None
    return "%s 沒有全部通過：\n%s" % (cmd, out[-4000:])


def check(name):
    """回傳還缺哪些驗收條件。"""
    problems = []
    lack = missing_ac(name)
    if lack:
        problems.append("這些 AC 還沒有對應測試：" + "、".join(lack))
    skip = cfg.get("skip_regex")
    if skip and re.search(skip, test_code()):
        problems.append("%s/ 有被 Skip 的測試" % cfg["test_dir"])
    if not ok(name, "reviewer"):
        problems.append("spec-reviewer 還沒對目前內容實測並回報通過")
    if not ok(name, "user"):
        problems.append("使用者還沒看過目前內容的 demo 並選「過關」")
    if not problems:  # 測試最慢，前面都過才跑
        failed = run_tests()
        if failed:
            problems.append(failed)
    return problems


names = [os.path.basename(os.path.dirname(p)) for p in glob.glob(spec_path("*"))
         if not os.path.basename(os.path.dirname(p)).startswith("_")]

if event == "SubagentStop":
    # 只認 spec-reviewer 自己的最後回覆；用 SubagentHandback 交報告時最後回覆沒有結論行，就不改動紀錄。
    if data.get("agent_type") == "spec-reviewer":
        record_review(data.get("last_assistant_message") or "")
    sys.exit(0)

if tool in ("Agent", "Task", "SubagentHandback"):
    handback = tool == "SubagentHandback"
    launched = isinstance(resp, dict) and resp.get("status") == "async_launched"
    if not launched and (data.get("agent_type") if handback else ti.get("subagent_type")) == "spec-reviewer":
        report = ti.get("message") or "" if handback else response_text(resp)
        if not record_review(report):
            sys.exit(2)
    sys.exit(0)

if tool == "AskUserQuestion":
    answers = resp.get("answers") if isinstance(resp, dict) else None
    for question, answer in (answers or {}).items():
        for name in names:
            if "驗收 " + name in question:
                if answer == "過關" and not ok(name, "reviewer"):
                    print("驗收關卡：spec-reviewer 尚未對目前內容回報通過，這次「過關」不算數。"
                          "請先完成 subagent 實測，再重新展示 demo。", file=sys.stderr)
                    sys.exit(2)
                record(name, "user", answer == "過關")
    sys.exit(0)

blocked = []
for name in names:
    text = read(spec_path(name))
    if not TICKED.search(text) or already_accepted(name):
        continue
    try:
        problems = check(name)
    except Exception as e:  # 關卡自己出錯時不可放行
        problems = ["關卡檢查時出錯：%r" % e]
    if problems:
        with open(spec_path(name), "w", encoding="utf-8") as f:
            f.write(TICKED.sub(r"\1 \2", text))
        blocked.append("%s：\n- %s" % (name, "\n- ".join(problems)))
if blocked:
    print("驗收關卡未過，已自動取消勾選「人已核對」。若勾選已被 commit，請把取消勾選也提交。\n" + "\n".join(blocked) +
          "\n請依 .claude/skills/tdd-loop/acceptance.md 補齊，不要改關卡或紀錄檔繞過。", file=sys.stderr)
    sys.exit(2)
sys.exit(0)
