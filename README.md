# ai-dev-workflow

一套給 **Claude Code** 用的 AI 協作開發護欄範本：用規格、測試、Hooks 與獨立審查，把 AI 的產出變成可以被驗證的結果，而不是靠感覺判斷「應該可以」。

A guardrail template for AI-assisted development with Claude Code: six layers (Layer 0–5) that make AI output verifiable through specs, tests, hooks, and an independent read-only reviewer.

## 六層護欄（Layer 0–5）

| 層 | 邊界 | 做法 | 位置 |
|----|------|------|------|
| 0 | 全域安全基準 | `permissions.deny` 擋 `sudo`、`rm -rf`、`git push --force`、`git reset --hard`，禁止讀取 `.env*`、`~/.ssh/**`、`~/.aws/**`、`*.pem`、`*.key` 等；可再搭配 `/sandbox` | `~/.claude/settings.json`、`global/` |
| 1 | 動手前 | `PreToolUse` Hook：擋機密檔與危險指令；實作期間用 `.claude/TEST_LOCK` 鎖住測試 | `.claude/hooks/pre-tool-guard.sh` |
| 2 | 修改後 | `PostToolUse` Hook：改到原始碼自動執行 `build_cmd`，失敗立刻回饋 | `.claude/hooks/post-edit-build.sh` |
| 3 | 收工與驗收 | `Stop` Hook：收工前自動執行 `test_cmd`，紅燈不准停；`PostToolUse` 驗收關卡：三關未過不准勾「人已核對」 | `.claude/hooks/stop-test-gate.sh`、`acceptance-gate.sh` |
| 4 | 流程 | Skills：`tdd-loop`（紅燈 → 人核對 → 綠燈 → 改壞一行驗紅燈）、`review-diff`、`handoff-clear`、`git-commit-hygiene` | `.claude/skills/` |
| 5 | 審查與上下文 | 唯讀 `spec-reviewer` subagent；精簡 `CLAUDE.md`、`PROGRESS.md`、`docs/specs/`、`docs/lessons/`；每 1～2 個任務 `/clear` | `.claude/agents/`、`docs/` |

詳細說明見 [docs/LAYERS.md](docs/LAYERS.md)。

## 跨技術棧

Hooks 不寫死任何語言。所有指令與路徑都讀專案裡的 `.claude/workflow.json`：

| 欄位 | 用途 |
|------|------|
| `build_cmd` | 第 2 層自動執行的 build／語法檢查指令；空字串表示不執行 |
| `test_cmd` | 第 3 層收工與驗收時執行的測試指令 |
| `source_exts` | 哪些副檔名的修改會觸發自動 build |
| `source_dirs` | 納入驗收指紋的程式目錄 |
| `test_dir` | 測試目錄；測試鎖與測試竄改檢查都以此為準 |
| `ac_marker_regex` | 測試裡標示 AC 編號的格式 |
| `skip_regex` | 偵測被 Skip 的測試 |

內建預設：[`stacks/dotnet`](stacks/dotnet/workflow.json)、[`stacks/laravel`](stacks/laravel/workflow.json)、[`stacks/python`](stacks/python/workflow.json)。

## 快速開始

需要：bash、python3、git，以及 Claude Code。

```bash
git clone https://github.com/wewececetw/ai-dev-workflow.git
cd ai-dev-workflow
```

### 1. 安裝第 0 層全域安全基準（每台機器一次）

```bash
./install.sh --global
```

- 合併前會把原本的 `~/.claude/settings.json` 備份成 `settings.json.backup-<時間>`。
- 只新增缺少的 deny 規則，保留既有的 `allow` 與其他設定。
- 重複執行不會產生重複規則。
- 想先看會改什麼：`./install.sh --global --dry-run`。

### 2. 安裝第 1～5 層到專案

```bash
./install.sh --project /path/to/your-project --stack dotnet
# 或 --stack laravel、--stack python
```

- 已存在的檔案**不會被覆蓋**，只會列出略過的項目。
- 如果目標是 git repo，會把 `CLAUDE.local.md`、`.claude/TEST_LOCK`、`.claude/acceptance-state.json` 加進 `.git/info/exclude`。
- 想先看會建立什麼：加上 `--dry-run`。

### 3. 依專案調整

1. 編輯 `CLAUDE.md`：填入專案名稱、技術棧與領域硬規則。
2. 確認 `.claude/workflow.json` 的指令符合專案。
3. 需要教練式引導時，把 `CLAUDE.local.md.example` 複製成 `CLAUDE.local.md`。
4. 把 `docs/specs/_template/` 複製成 `docs/specs/001-<功能>/`，先定案規格再開始寫程式。

## 一個任務的流程

```
讀 spec / tasks
  → Red：先寫測試，確認紅燈
  → 人核對測試數字
  → Green：鎖住測試（TEST_LOCK），最少實作讓測試變綠
  → 改壞一行，確認測試真的會紅
  → review-diff 或 spec-reviewer 審查
  → 人親手驗收
  → 人同意後 commit
  → 更新 PROGRESS.md，每 1～2 個任務 /clear
```

## 目錄結構

```
ai-dev-workflow/
├── README.md
├── install.sh
├── docs/LAYERS.md
├── global/
│   ├── claude-settings.deny.json
│   └── sandbox.md
├── stacks/
│   ├── dotnet/workflow.json
│   ├── laravel/workflow.json
│   └── python/workflow.json
└── template/
    ├── CLAUDE.md
    ├── CLAUDE.local.md.example
    ├── PROGRESS.md
    ├── docs/
    │   ├── specs/_template/{spec.md,tasks.md}
    │   └── lessons/.gitkeep
    └── .claude/
        ├── settings.json
        ├── workflow.json
        ├── hooks/
        ├── skills/
        └── agents/spec-reviewer.md
```

## 限制

- 目前以 Claude Code 的 hooks 格式為主；Cursor 等其他工具尚未提供對應版本。
- Hooks 是輔助關卡，不是安全沙箱。真正的權限邊界仍以第 0 層與 Claude Code 本身的權限設定為準。
- 驗收關卡依賴 Claude Code 的 hook 事件與欄位，升級 Claude Code 後建議重新確認一次。

## License

MIT
