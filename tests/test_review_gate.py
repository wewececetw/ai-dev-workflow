"""審查關卡的測試：python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOTE = "加上溫度上限檢查，因為超過範圍的資料不該存進去"


class ReviewGateTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(os.path.join(REPO, "template", ".claude"), os.path.join(self.root, ".claude"))
        with open(os.path.join(REPO, "stacks", "laravel", "workflow.json"), encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.save_cfg()
        self.write(".gitignore", ".claude/\n")
        self.git("init", "-q")
        self.write("app/Metric.php", "<?php\n$a = 1;\n")
        self.commit_all()

    def save_cfg(self):
        self.write(".claude/workflow.json", json.dumps(self.cfg))

    def write(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"] + list(args),
                       cwd=self.root, check=True, capture_output=True)

    def commit_all(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "init")

    def run_gate(self, data=None, arg=None):
        cmd = ["python3", "-B", os.path.join(self.root, ".claude/hooks/review_gate.py")] + ([arg] if arg else [])
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root)
        r = subprocess.run(cmd, input=json.dumps(data or {}), capture_output=True, text=True, cwd=self.root, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def prompt(self, text, transcript=None):
        out = self.run_gate({"hook_event_name": "UserPromptSubmit", "prompt": text, "transcript_path": transcript})
        return json.loads(out) if out.strip() else {}

    def tool(self, name, **ti):
        out = self.run_gate({"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": ti, "cwd": self.root})
        return "deny" if out.strip() and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny" else "allow"

    def commit(self, note=NOTE, prefix=""):
        return self.tool("Bash", command="%sgit commit -F - <<'EOF'\nfeat: 檢查溫度\n\n看過：%s\nEOF" % (prefix, note))

    def change(self, path="app/Metric.php", text="<?php\n$a = 2;\n"):
        self.write(path, text)

    def assertBlocked(self, text, transcript=None):
        self.assertEqual(self.prompt(text, transcript).get("decision"), "block")

    def assertRecorded(self, text, transcript=None):
        out = self.prompt(text, transcript)
        self.assertNotIn("decision", out)
        self.assertIn("additionalContext", out["hookSpecificOutput"])

    def test_disabled(self):
        self.cfg["review_gate"]["enabled"] = False
        self.save_cfg()
        self.change()
        self.assertEqual(self.commit(), "allow")
        self.assertEqual(self.prompt("看過：x"), {})

    def test_enabled_when_not_configured(self):
        del self.cfg["review_gate"]
        self.save_cfg()
        self.change()
        self.assertEqual(self.commit(), "deny")

    def test_docs_and_tests_only(self):
        self.write("docs/a.md", "doc\n")
        self.write("tests/ATest.php", "<?php\n")
        self.write("PROGRESS.md", "p\n")
        self.assertEqual(self.commit(), "allow")
        self.assertIn("免審", self.run_gate(arg="--report"))

    def test_commit_needs_note(self):
        self.change()
        self.assertEqual(self.commit(), "deny")
        self.assertEqual(self.commit(prefix="git add app && "), "deny")
        self.assertRecorded("看過：" + NOTE)
        self.assertEqual(self.commit(), "allow")
        self.assertEqual(self.commit(prefix="git add app && "), "allow")

    def test_commit_message_must_include_note(self):
        self.change()
        self.assertRecorded("看過：" + NOTE)
        self.assertEqual(self.tool("Bash", command="git commit -m 'feat: 檢查溫度'"), "deny")
        self.write("msg.txt", "feat: 檢查溫度\n\n看過：" + NOTE + "\n")
        self.assertEqual(self.tool("Bash", command="git commit -F msg.txt"), "allow")

    def test_bad_notes(self):
        self.change()
        self.assertBlocked("看過")
        self.assertBlocked("看過：好")
        self.assertBlocked("看過：這次我改了溫度檢查的那一段程式")
        self.assertEqual(self.commit(), "deny")

    def test_high_risk_path(self):
        self.change("database/migrations/add_col.php", "<?php\n")
        self.assertIn("高風險", self.run_gate(arg="--report"))
        self.assertRecorded("看過：" + NOTE)
        self.assertRecorded("看過：%s。答案：舊資料會保留，新欄位是空的" % NOTE)

    def test_high_risk_keyword_only_in_changed_lines(self):
        self.write("app/Token.php", "<?php\nhash_equals($a, $b);\n$c = 1;\n")
        self.commit_all()
        self.write("app/Token.php", "<?php\nhash_equals($a, $b);\n$c = 2;\n")
        self.assertIn("｜一般", self.run_gate(arg="--report"))
        self.write("app/Token.php", "<?php\nhash_equals($a, $x);\n$c = 2;\n")
        self.assertIn("｜高風險", self.run_gate(arg="--report"))

    def test_upgrade_to_high(self):
        self.change()
        self.run_gate(arg="--high")
        self.assertIn("｜高風險", self.run_gate(arg="--report"))

    def test_too_large(self):
        self.change(text="".join("$v%d = 1;\n" % i for i in range(120)))
        self.assertBlocked("看過：" + NOTE)
        self.assertRecorded("看過：%s。不拆，因為是整批搬移" % NOTE)

    def test_line_count(self):
        self.write("tests/ATest.php", "x\n" * 300)
        self.write("composer.lock", "x\n" * 300)
        self.write("docs/a.md", "x\n" * 300)
        self.write("app/New.php", "a\nb\nc\n")
        out = self.run_gate(arg="--report")
        self.assertIn("原始碼 3 行（上限 100）", out)
        self.assertIn("app/New.php  +3 -0", out)

    def test_change_after_review(self):
        self.change()
        self.assertRecorded("看過：" + NOTE)
        self.write("PROGRESS.md", "next\n")
        self.assertEqual(self.commit(), "allow")
        self.change(text="<?php\n$a = 3;\n")
        self.assertEqual(self.commit(), "deny")

    def test_copied_or_pasted(self):
        self.change()
        self.write("t.jsonl", json.dumps({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "你可以說：" + NOTE}]}}, ensure_ascii=False) + "\n")
        self.assertBlocked("看過：" + NOTE, os.path.join(self.root, "t.jsonl"))
        self.assertBlocked('<pasted_content id="1">\n看過：%s\n</pasted_content id="1">' % NOTE)
        self.assertBlocked('看過：<pasted_content id="1">\n%s\n</pasted_content id="1">' % NOTE)

    def test_other_prompts_pass(self):
        self.change()
        self.assertEqual(self.prompt("繼續"), {})
        self.assertEqual(self.prompt("看過了，沒問題"), {})
        self.assertEqual(self.prompt("Another Claude session sent a message: 看過：" + NOTE), {})
        self.assertEqual(self.commit(), "deny")

    def test_state_file_protected(self):
        path = os.path.join(self.root, ".claude/review-state.json")
        self.assertEqual(self.tool("Edit", file_path=path), "deny")
        self.assertEqual(self.tool("Write", file_path=path), "deny")
        self.assertEqual(self.tool("Bash", command="echo '{}' > .claude/review-state.json"), "deny")
        self.assertEqual(self.tool("Edit", file_path=os.path.join(self.root, ".claude/settings.json")), "deny")
        self.assertEqual(self.tool("Edit", file_path=os.path.join(self.root, "app/Metric.php")), "allow")

    def test_gate_calls(self):
        self.assertEqual(self.tool("Bash", command="echo '{}' | python3 .claude/hooks/review_gate.py"), "deny")
        self.assertEqual(self.tool("Bash", command=".claude/hooks/review-gate.sh < in.json"), "deny")
        for arg in ("--report", "--high"):
            self.assertEqual(self.tool("Bash", command="python3 .claude/hooks/review_gate.py " + arg), "allow")
        self.assertEqual(self.tool("Bash", command="cat .claude/hooks/review_gate.py"), "allow")

    def test_wrap_up_buttons(self):
        self.assertEqual(self.tool("mcp__ccd_turn__wrap_up", actions=[{"label": "看過：" + NOTE}]), "deny")
        self.assertEqual(self.tool("mcp__ccd_turn__wrap_up", actions=[{"label": "可以，開始實作"}, {"action": "commit"}]), "allow")

    def test_loose_format(self):
        self.change()
        self.assertRecorded("看過前後端會讀取不到因為根本沒有查NVME溫度")
        self.assertRecorded("看過 新增nvme溫度欄位前後端都改 為了查當機是不是硬碟過熱 答案整筆會存不進去")
        self.assertRecorded("看過:新增溫度欄位 所以能查硬碟過熱")
        self.assertBlocked("看過 ")
        self.assertBlocked("看過：")

    def test_follow_up(self):
        self.change()
        self.assertEqual(self.prompt("懂了 少了nullable整筆存不進去"), {})
        self.assertRecorded("看過：" + NOTE)
        self.assertBlocked("懂了")
        self.assertRecorded("懂了 少了nullable整筆存不進去")
        both = NOTE + "\n懂了：少了nullable整筆存不進去"
        self.assertIn(both, self.run_gate(arg="--report"))
        self.assertEqual(self.commit(), "deny")
        self.assertEqual(self.commit(both), "allow")

    def test_repo_without_commits(self):
        shutil.rmtree(os.path.join(self.root, ".git"))
        self.git("init", "-q")
        self.assertIn("app/Metric.php  +2 -0", self.run_gate(arg="--report"))
        self.assertEqual(self.commit(), "deny")


if __name__ == "__main__":
    unittest.main()
