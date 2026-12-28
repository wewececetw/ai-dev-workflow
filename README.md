# ai-dev-workflow

一套給 **Claude Code** 用的 AI 協作開發護欄範本：每一步由人決定要做什麼、測試要檢查什麼，做完只看核心邏輯並確認自己講得出為什麼這樣寫。安全護欄（擋危險指令與機密外洩、測試鎖、驗收關卡）負責把 AI 的產出變成可以被驗證的結果，而不是靠感覺判斷「應該可以」。

A guardrail template for AI-assisted development with Claude Code: six layers (Layer 0–5). The default flow keeps the human deciding each step, confirming in plain language what the tests check, and reviewing only the core logic, while specs, tests, hooks, and an independent read-only reviewer keep the output verifiable.

## 預設流程：三步

一次只做一個小功能、一個小步驟。

1. **動手前先確認目標**：Claude 用白話說明這一步要做到什麼、為什麼需要，使用者確認後才開始。
2. **寫完測試先用白話列出檢查內容**：Claude 先寫測試並確認紅燈（記錄現有行為的測試與單純升套件版本除外，見下面「工作情境」），再用白話列出每個測試在檢查什麼（情境、輸入、預期結果，附具體數字），使用者確認後才開始實作。
3. **做完只看核心那幾行**：Claude 指出決定行為的核心幾行，一次講一個檔案，用白話和具體數字說明為什麼這樣寫，再問一題，請使用者用自己的話講出原因。不要求逐行讀完 diff。

規格與任務清單保持簡短。專案變大、出現反覆發生的問題時，再針對那個問題加規則。

有畫面的專案，盡早做出一條從頭到尾能跑的最小版本，先讓使用者看得到結果，再逐步補功能。

功能驗收的 demo，除了貼出結果，Claude 要把真正的程式開著交給使用者，讓使用者自己操作一次（有畫面就給網址；純後端就給一個使用者能直接執行的指令），再問是否過關。使用者說「跳過」時可以略過親手操作。

寫程式要接近細心的人寫的程式：簡單、好懂、好維護，用能滿足規格的最直接寫法。`spec-reviewer` 把問題分成「一定要修」和「可以先不管」；「可以先不管」記到 `PROGRESS.md`，不自動變成新的 AC。

### 教學方式
- 白話繁體中文，技術名詞保留英文。
- 先解釋為什麼（解決什麼問題），再動手做。
- 一次只講一個檔案，用具體數字舉例。
- 一次只問一題，讓使用者用自己的話講原因。
- 使用者說「直接給答案」「跳過」「繼續」時立刻照做，不再追問。Hooks 不會因為教學問題沒回答而擋住流程。

## 六層護欄（Layer 0–5）

| 層 | 邊界 | 做法 | 位置 |
|----|------|------|------|
| 0 | 全域安全基準 | `permissions.deny` 擋 `sudo`、`rm -rf`、`git push --force`、`git reset --hard`，禁止讀取 `.env*`、`~/.ssh/**`、`~/.aws/**`、`*.pem`、`*.key` 等；可再搭配 `/sandbox` | `~/.claude/settings.json`、`global/` |
| 1 | 動手前 | `PreToolUse` Hook：擋機密檔與危險指令；實作期間用 `.claude/TEST_LOCK` 鎖住測試；維護案模式開啟時限制原始碼的修改範圍 | `.claude/hooks/pre-tool-guard.sh` |
| 2 | 修改後 | `PostToolUse` Hook：改到原始碼自動執行 `build_cmd`，失敗立刻回饋 | `.claude/hooks/post-edit-build.sh` |
| 3 | 收工與驗收 | `Stop` Hook：收工前自動執行 `test_cmd`，紅燈不准停（Red 階段等使用者確認測試時除外）；`PostToolUse` 驗收關卡：三關未過不准勾「人已核對」 | `.claude/hooks/stop-test-gate.sh`、`acceptance-gate.sh` |
| 4 | 流程 | Skills：`tdd-loop`（確認目標 → 紅燈 → 白話列出測試 → 人確認 → 綠燈 → 看核心邏輯）、`review-diff`、`handoff-clear`、`git-commit-hygiene`、`work-scenarios`（工作上常見情境） | `.claude/skills/` |
| 5 | 審查與上下文 | 唯讀 `spec-reviewer` subagent；精簡 `CLAUDE.md`、`PROGRESS.md`、簡短的 `docs/specs/`、`docs/lessons/`；每 1～2 個任務 `/clear` | `.claude/agents/`、`docs/` |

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
| `maintenance_mode` | 維護案模式，`true` 才開啟；沒設定或 `false` 時行為和不加這個欄位一樣 |
| `maintenance_protected_paths` | 維護案模式的核心路徑清單，使用者同意這次任務前不准改 |
| `style_cmd` | 維護案模式改完原始碼後執行的格式檢查或 lint（只檢查、不改檔）；沒設定就不檢查 |

內建預設：[`stacks/dotnet`](stacks/dotnet/workflow.json)、[`stacks/laravel`](stacks/laravel/workflow.json)、[`stacks/python`](stacks/python/workflow.json)。

Laravel 專案若同時有前端（例如 Vue），把 `resources` 加進 `source_dirs`，把 `.vue`、`.js`、`.ts`、`.css` 加進 `source_exts`，並視需要把前端建置（例如 `npm run build`）併入 `build_cmd`。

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

- 已存在的檔案**不會被覆蓋**，只會列出略過的項目。專案原本就有 `CLAUDE.md` 或 `AGENTS.md` 時，要自己把內容和範本合併，並拿掉與範本衝突的指示。
- 如果目標是 git repo，會把 `CLAUDE.local.md`、`.claude/TEST_LOCK`、`.claude/RED_PHASE`、`.claude/acceptance-state.json`、`.claude/maintenance-scope.md` 加進 `.git/info/exclude`。
- 想先看會建立什麼：加上 `--dry-run`。

### 3. 依專案調整

1. 編輯 `CLAUDE.md`：填入專案名稱、技術棧與領域硬規則。
2. 確認 `.claude/workflow.json` 的指令與路徑符合專案（含前端時見上方說明）。
3. 需要教練式引導時，把 `CLAUDE.local.md.example` 複製成 `CLAUDE.local.md`。
4. 要開始一個小功能時，把 `docs/specs/_template/` 複製成 `docs/specs/001-<功能>/`，寫一份簡短規格，並在動手前請使用者確認這一步要做到什麼。

## 維護案模式（預設關閉）

改既有專案時使用。在專案的 `.claude/workflow.json` 加上 `"maintenance_mode": true` 就會開啟；需要保護的核心路徑寫在 `maintenance_protected_paths`，格式檢查指令寫在 `style_cmd`。

1. 改原始碼前，Claude 先讀相關模組，把範圍筆記寫到 `.claude/maintenance-scope.md`：這個功能會經過哪些檔案、原本的商業邏輯寫在哪一層、原本的命名與寫法，以及這次要改的檔案（每個檔案一行「允許：路徑」）。
2. 使用者確認範圍後，筆記寫上「狀態：已確認」。沒有已確認的筆記時，Hook 會擋下原始碼的修改；測試和 `docs/` 仍可寫。
3. 筆記範圍以外的原始碼會被擋下。保護路徑要使用者明確同意這次任務，並在筆記加上「同意保護路徑：路徑」，才能修改。
4. 每個新任務重新寫筆記，先改回「狀態：未確認」。這份筆記只在本機，不進 git。

## 工作情境

新功能以外的常見工作，見 `.claude/skills/work-scenarios/SKILL.md`：

- **商業規則與 PM 開會準備**：用 `docs/business-rules.md` 以白話記錄各功能的流程、規則、限制與例外；開會前可請 Claude 摘要規則並扮演 PM 提問。
- **修 bug**：先重現，寫會失敗的測試，找根因，最小修改，確認相關功能沒受影響。
- **舊程式補測試、重構、搬移**：先補記錄現有行為的測試（一開始就是綠燈，是「先紅燈」的例外），再小步修改並保持測試通過。
- **第三方 API／Webhook**：先讀官方文件，處理簽章驗證、重複通知、逾時與失敗回應；測試用假的外部服務。
- **套件更新與漏洞**：查已知漏洞、讀 changelog、一次更新一個、跑完整測試。
- **資料庫變更與上線前**：migration 可退回、說明對既有資料的影響、未經使用者同意不動正式環境。
- **分支、PR 與 code review**：在功能分支工作，起草 PR 說明，一則一則回應 review；未經使用者同意不 push、不送出。

重構與套件更新的 spec 仍寫至少一條「行為不變」或「測試全部通過」的 AC，驗收關卡照常核對。

## 一個任務的流程

```
簡短 spec / tasks
  → 第 1 步：用白話說明這一步要做到什麼、為什麼 → 使用者確認
  → Red：先寫測試，確認紅燈（建立 .claude/RED_PHASE；記錄現有行為的測試一開始就是綠燈）
  → 第 2 步：用白話列出每個測試在檢查什麼 → 使用者確認
  → Green：鎖住測試（TEST_LOCK），最少實作讓測試變綠
  → （可選）改壞一行，確認測試真的會紅
  → review-diff：只指出核心邏輯那幾行
  → 第 3 步：一次講一個檔案的核心幾行，問一題，使用者用自己的話講原因
  → 人同意後 commit
  → 更新 PROGRESS.md，每 1～2 個任務 /clear
```

使用者說「跳過」「繼續」時，直接進入下一步，不再追問。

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
- `.claude/RED_PHASE` 只讓 Stop 關卡在等使用者確認測試時放行；它不會解除測試鎖，也不影響驗收關卡。

## License

MIT
