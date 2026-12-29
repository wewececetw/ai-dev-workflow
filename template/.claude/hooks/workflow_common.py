#!/usr/bin/env python3
"""Hooks 共用工具：讀取 .claude/workflow.json，讓各關卡不綁定特定語言或框架。"""
import fnmatch
import json
import os
import subprocess

DEFAULTS = {
    "stack": "custom",
    "build_cmd": "",
    "test_cmd": "",
    "source_exts": [],
    "source_dirs": ["src"],
    "test_dir": "tests",
    "fingerprint_files": [],
    "ac_marker_regex": r"\b(AC-\d+)\b",
    "skip_regex": r"\bSkip\s*=|@pytest\.mark\.skip|markTestSkipped|\.(skip|todo)\s*\(",
    "ignore_dirs": ["bin", "obj", "vendor", "node_modules", "__pycache__", ".pytest_cache", "TestResults", ".git"],
    "review_gate": {
        "enabled": True,
        "max_lines": 100,
        "high_risk_paths": ["*migrations/*", "*Migrations/*", "deploy/*", "Dockerfile*", "*compose*.y*ml", ".github/workflows/*"],
        "high_risk_keywords": [],
        "exclude": ["*.lock", "package-lock.json", "pnpm-lock.yaml", "*.md"],
    },
}


def project_root(data):
    """取得專案根目錄。"""
    return os.environ.get("CLAUDE_PROJECT_DIR") or (data or {}).get("cwd") or os.getcwd()


def load_workflow(root):
    """讀取 .claude/workflow.json；缺少的欄位用預設值補上。"""
    cfg = dict(DEFAULTS)
    path = os.path.join(root, ".claude", "workflow.json")
    try:
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        if isinstance(user, dict):
            cfg.update({k: v for k, v in user.items() if not k.startswith("_")})
    except FileNotFoundError:
        pass
    return cfg


def run_cmd(cmd, root, timeout):
    """在專案根目錄執行 workflow.json 裡的指令字串。回傳 (returncode, output)；找不到指令時 returncode 為 None。"""
    env = dict(os.environ)
    env["PATH"] = "/usr/local/share/dotnet:/usr/local/bin:/opt/homebrew/bin:" + env.get("PATH", "")
    env.setdefault("DOTNET_CLI_TELEMETRY_OPTOUT", "1")
    env.setdefault("DOTNET_NOLOGO", "1")
    try:
        r = subprocess.run(cmd, shell=True, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return -1, "指令逾時：%s" % cmd
    except OSError as e:
        return None, "無法執行指令 %s：%s" % (cmd, e)
    return r.returncode, ((r.stdout or "") + "\n" + (r.stderr or "")).strip()


def is_ignored(path, cfg):
    """路徑中是否含有要忽略的目錄。"""
    parts = os.path.normpath(path).split(os.sep)
    return any(p in cfg["ignore_dirs"] for p in parts)


def test_files(root, cfg):
    """列出測試目錄底下的檔案（排除忽略目錄）。"""
    base = os.path.join(root, cfg["test_dir"])
    out = []
    for d, dirs, files in os.walk(base):
        dirs[:] = [x for x in dirs if x not in cfg["ignore_dirs"]]
        for f in files:
            out.append(os.path.join(d, f))
    return sorted(out)


def matches_any(name, patterns):
    """檔名是否符合任一 glob。"""
    return any(fnmatch.fnmatch(name, p) for p in patterns)
