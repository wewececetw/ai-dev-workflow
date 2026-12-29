# ai-dev-workflow

一套給 **Claude Code** 用的 AI 協作開發護欄範本：所有工作都掛在一條五階段主流程上，由人決定目標與測試要檢查什麼，做完只看核心邏輯、由人自己寫出改了什麼與為什麼，並親手驗收。安全護欄（擋危險指令與機密外洩、測試鎖、維護案範圍鎖、審查關卡、驗收關卡）把 AI 的產出變成可驗證的結果。

A guardrail template for AI-assisted development with Claude Code: one five-stage main flow backed by six guardrail layers (Layer 0–5), keeping human confirmation at each key boundary while hooks, specs, tests, and an independent read-only reviewer keep output verifiable.

## 主流程：五階段

一次只做一個小功能、一個小任務。新增規則前，先決定它屬於哪個階段；放不進這五步的就不加。

1. **理解需求**：先讀現有程式與 `docs/business-rules.md`；只問會影響做法的問題，未確定的規則在 `spec.md` 標成「待釐清」；確認目標與修改範圍。維護案模式（`maintenance_mode: true`）的範圍筆記 `.claude/maintenance-scope.md` 在這一步寫好並確認。有畫面的專案盡早做出一條從頭到尾能跑的最小版本。
2. **確認測試**：新功能與修 bug 先寫會失敗的測試（紅燈）；重構、舊程式補測試與單純升套件版本先確認既有測試通過。用白話列出每個測試在檢查什麼（情境、輸入、預期數字），人確認後才實作。
3. **實作**：建立測試鎖 `.claude/TEST_LOCK`，只改範圍內的檔案，用簡單、直接、好維護的寫法完成規格；維護案模式照原本的模組分工與寫法。有改到畫面時，測試通過後用瀏覽器預覽檢查畫面、console 錯誤與 API 請求。
4. **審查**：用 `review-diff` 只看決定行為的核心幾行，不要求逐行讀完 diff；使用者自己打「看過：<改了什麼>，因為<為什麼>」，審查卡最上面先交代這輪在做什麼，高風險改動多答一題只看卡片就答得出來的問題；需要獨立審查時派 `spec-reviewer` 檢查正確性、可讀性與資安。問題分「一定要修」和「可以先不管」，後者記到 `PROGRESS.md`，不自動變成新的 AC。
5. **驗收交付**：需要完整驗收時過三關（測試全綠 → `spec-reviewer` 實測 → 把真正的程式開著交給使用者親手操作 demo 並選「過關」）；過關後更新 `docs/business-rules.md`；一個任務一個 commit，人同意後 commit 並附上「看過：…」原文（團隊／公司開發在功能分支作業並起草 PR 說明，個人專案可維持在目前分支）；每 1～2 個任務更新 `PROGRESS.md` 後 `/clear`。

可選的確認、提問或親手操作，使用者說「跳過」「繼續」時立刻往下走。第 4 階段的審查關卡不能跳過。個人練習用的教學方式與教練設定放在本機 `CLAUDE.local.md.example`，不放進共用工作流，這樣公司與個人專案都能直接用。

## 六層護欄（Layer 0–5）

| 層 | 邊界 | 做法 | 位置 |
|----|------|------|------|
| 0 | 全域安全基準 | `permissions.deny` 擋 `sudo`、`rm -rf`、`git push --force`、`git reset --hard`，禁讀 `.env*`、`~/.ssh/**`、`~/.aws/**`、`*.pem`、`*.key` 等；可搭 `/sandbox` | `~/.claude/settings.json`、`global/` |
| 1 | 動手前 | `PreToolUse` Hook：擋機密檔與危險指令；`.claude/TEST_LOCK` 鎖測試；維護案模式限制原始碼修改範圍與保護路徑 | `.claude/hooks/pre-tool-guard.sh` |
| 2 | 修改後 | `PostToolUse` Hook：改到原始碼自動執行 `build_cmd`；維護案模式有設 `style_cmd` 時接著檢查格式 | `.claude/hooks/post-edit-build.sh` |
| 3 | 收工與驗收 | `Stop` Hook：收工前跑 `test_cmd`，紅燈不准停（`.claude/RED_PHASE` 等人確認測試時除外）；`PostToolUse` 與 `SubagentStop` 驗收關卡：三關未過不准勾「人已核對」；`spec-reviewer` 結束時記錄它的驗收結論；`UserPromptSubmit` 與 `PreToolUse` 審查關卡：使用者沒寫「看過：…」不准 commit 原始碼 | `.claude/hooks/stop-test-gate.sh`、`acceptance-gate.sh`、`review-gate.sh` |
| 4 | 流程 | Skills：`tdd-loop`（五階段主流程）、`review-diff`、`handoff-clear`、`git-commit-hygiene`、`work-scenarios`（各情境在對應階段要多做或改做的事） | `.claude/skills/` |
| 5 | 審查與上下文 | 唯讀 `spec-reviewer`（正確性、可讀性、資安、維護案邊界）、簡短 `docs/specs/`、`docs/business-rules.md`、`PROGRESS.md`、`docs/lessons/` | `.claude/agents/`、`docs/` |

詳細設計見 [docs/LAYERS.md](docs/LAYERS.md)。

## 語言無關設定（workflow.json）

Hooks 不寫死語言，所有指令與路徑都讀專案的 `.claude/workflow.json`：

| 欄位 | 用途 |
|------|------|
| `build_cmd` | 第 2 層自動執行的 build／語法檢查指令；空字串表示不執行 |
| `test_cmd` | 第 3 層收工與驗收時執行的測試指令 |
| `source_exts` | 哪些副檔名的修改會觸發自動 build |
| `source_dirs` | 納入驗收指紋的程式目錄；其中執行時產生的 SQLite 資料庫與 Python 快取不算 |
| `test_dir` | 測試目錄；測試鎖與測試竄改檢查都以此為準 |
| `ac_marker_regex` | 測試裡標示 AC 編號的格式 |
| `skip_regex` | 偵測被 Skip 的測試 |
| `maintenance_mode` | 維護案模式，`true` 才開啟；未設定或 `false` 時關閉 |
| `maintenance_protected_paths` | 維護案模式的核心保護路徑，使用者同意這次任務前不准改 |
| `style_cmd` | 維護案模式改完原始碼後執行的格式檢查或 lint（只檢查不改檔） |
| `review_gate` | 審查關卡，預設開啟。`max_lines` 是每次原始碼改動上限（預設 100 行）；`high_risk_paths` 與 `high_risk_keywords` 定義高風險；`exclude` 是不計入的檔案。`enabled` 設 `false` 可關閉 |

內建預設：[`stacks/dotnet`](stacks/dotnet/workflow.json)、[`stacks/laravel`](stacks/laravel/workflow.json)、[`stacks/python`](stacks/python/workflow.json)。
Laravel 專案若含前端（例如 Vue），把 `resources` 加進 `source_dirs`、把 `.vue`/`.js`/`.ts`/`.css` 加進 `source_exts`，視需要把前端建置併入 `build_cmd`，並在 `.claude/launch.json` 設定同時啟動 Laravel 與前端的開發伺服器，port 填 Laravel 的頁面 port。

## 工作情境

新功能以外的常見工作都掛在五階段上，完整步驟見 `.claude/skills/work-scenarios/SKILL.md`：
- **商業規則與 PM 開會準備**（階段 1 讀、階段 5 更新 `docs/business-rules.md`；開會前可請 Claude 扮 PM 提問）
- **修 bug**（階段 1 重現 → 階段 2 寫紅燈測試 → 階段 3 找根因最小修改 → 階段 5 跑完整測試）
- **舊程式補測試、重構、搬移**（階段 2 先補綠燈行為測試 → 階段 3 鎖測試小步改）
- **第三方 API／Webhook**（階段 1 讀官方文件 → 階段 2 用假外部服務測 → 階段 3 處理簽章／重複通知／逾時）
- **套件更新與漏洞**（階段 1 查漏洞與 changelog → 階段 2 確認既有測試 → 階段 3 一次升一個）
- **資料庫變更與上線前**（階段 1 說明資料影響 → 階段 3 migration 可退回 → 階段 5 上線前清單與同意）
- **分支、PR 與 code review**（團隊／公司開發在階段 1 開功能分支、階段 5 起草 PR 與回應 review；個人專案可維持在目前分支）

## 快速開始

需要：bash、python3、git，以及 Claude Code。

```bash
git clone https://github.com/wewececetw/ai-dev-workflow.git
cd ai-dev-workflow

# 1. 第 0 層全域安全基準（每台機器一次，合併前會先備份；可加 --dry-run 預覽）
./install.sh --global

# 2. 第 1～5 層安裝到專案（已存在的檔案不覆蓋；會自動把本機暫存檔加入 .git/info/exclude）
./install.sh --project /path/to/your-project --stack dotnet
# 或 --stack laravel、--stack python
```

安裝後：
1. 編輯 `CLAUDE.md`，填入專案名稱、技術棧與領域規則（若專案原本就有 `CLAUDE.md` 或 `AGENTS.md`，請自行合併並移除衝突指示）。
2. 確認 `.claude/workflow.json` 的指令與路徑符合專案。
3. 需要個人教練與教學引導時，把 `CLAUDE.local.md.example` 複製成 `CLAUDE.local.md`。
4. 開始小功能時，複製 `docs/specs/_template/` 成 `docs/specs/001-<功能>/`。

## 一個任務的流程

```
1. 理解需求：讀現有程式與 business-rules.md → 問會影響做法的問題（未決標「待釐清」）→ 確認目標與範圍
2. 確認測試：寫測試（新功能／修 bug 先紅燈並建 RED_PHASE；重構／升套件確認綠燈）→ 白話列出檢查內容 → 人確認
3. 實作：建 TEST_LOCK、刪 RED_PHASE → 只改範圍內檔案，用簡單直接的寫法讓測試全綠 → 有改到畫面時瀏覽器預覽
4. 審查：review-diff 只看核心幾行 → 使用者自己打「看過：…」（必要時派 spec-reviewer，分「一定要修」／「可以先不管」）
5. 驗收交付：需要時跑三關驗收與親手操作 demo → 更新 business-rules.md → 刪 TEST_LOCK → 人同意後 commit（附上「看過：…」原文）→ 更新 PROGRESS.md（每 1～2 任務 /clear）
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
├── tests/test_review_gate.py
├── stacks/
│   ├── dotnet/workflow.json
│   ├── laravel/workflow.json
│   └── python/workflow.json
└── template/
    ├── CLAUDE.md
    ├── CLAUDE.local.md.example
    ├── PROGRESS.md
    ├── docs/
    │   ├── business-rules.md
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
- 審查關卡只檢查說明的格式，無法證明使用者真的理解。高風險清單請依專案調整，條件太寬會讓每輪都變高風險。
- `.claude/RED_PHASE` 只讓 Stop 關卡在等使用者確認測試時放行；它不會解除測試鎖，也不影響驗收關卡。

## 參考來源

本範本的部分做法參考以下公開專案的概念並以自己的方式改寫：
- [GitHub Spec Kit](https://github.com/github/spec-kit)（規格釐清與待釐清標記的概念）
- [Superpowers](https://github.com/obra/superpowers)（動手前先讀現有程式、只問會影響做法的問題）

## License

MIT
