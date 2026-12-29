# Layer 0–5：六層護欄架構

每一層擋一種失敗方式。上層失守時，下一層仍然會攔下來。
主流程是五階段：**理解需求 → 確認測試 → 實作 → 審查 → 驗收交付**。護欄負責安全、範圍、驗證，以及 commit 前由人確認自己知道改了什麼。其他個人練習用的教學引導放在本機 `CLAUDE.local.md`。

## Layer 0：全域安全基準

- **擋什麼**：整台機器上最危險的指令與敏感檔案。
- **做法**：`./install.sh --global` 把 deny 規則合併進 `~/.claude/settings.json`：
  - 指令：`sudo`、`rm -rf`、`git push --force`、`git reset --hard`、`git clean -f`
  - 讀取：`~/.ssh/**`、`~/.aws/**`、`~/.gnupg/**`、`.env`、`.env.*`、`*.pem`、`*.key`、`*.p12`、`*.pfx`、私鑰檔
- **加強**：Claude Code 的 `/sandbox`，見 [global/sandbox.md](../global/sandbox.md)。
- **範圍**：所有專案都生效，不需要每個專案重設。

## Layer 1：動手前（PreToolUse）

- **擋什麼**：AI 在動手時碰到機密檔、危險指令，在實作階段偷改測試，或在維護案改到範圍外。
- **做法**：`pre-tool-guard` 檢查 Edit／Write／MultiEdit／Bash：
  - 修改 `.env`、credentials、secrets、私鑰 → 拒絕
  - `sudo`、指向根目錄或家目錄的 `rm -rf`、`git push --force`、`git reset --hard`、`git clean -f` → 拒絕
  - `.claude/TEST_LOCK` 存在時，修改、還原、暫存測試目錄 → 拒絕
  - 維護案模式開啟時（`maintenance_mode` 為 `true`）：沒有已確認的範圍筆記 `.claude/maintenance-scope.md`、原始碼不在筆記列出的範圍內、或 `maintenance_protected_paths` 的保護路徑未經使用者同意 → 拒絕。測試和 `docs/` 不受這個限制
- **測試目錄**：由 `workflow.json` 的 `test_dir` 決定。

## Layer 2：修改後（PostToolUse build）

- **擋什麼**：改完程式卻沒發現編譯、語法或格式錯誤，錯誤一路累積。
- **做法**：改到 `source_exts` 列出的檔案後，自動執行 `build_cmd`。失敗時 exit 2，錯誤內容回饋給 Claude 立即修正。
- **略過**：`build_cmd` 為空字串時不執行。
- **格式檢查**：維護案模式開啟且設定了 `style_cmd` 時，build 通過後再用專案自己的工具檢查格式，沒通過就回饋給 Claude。

## Layer 3：收工與驗收

### Stop 測試關卡
- 收工前自動執行 `test_cmd`。
- 測試失敗時回傳 block，Claude 不能宣稱完成。
- 例外：第 2 階段寫完紅燈測試、正在等使用者確認測試清單時（`.claude/RED_PHASE` 存在且沒有 `.claude/TEST_LOCK`），紅燈是預期的，不擋收工。
- `stop_hook_active` 為 true 時放行，避免無限循環。

### 驗收關卡（PostToolUse、SubagentStop）
第 5 階段勾選 spec 的「人已核對」前，三關都要通過：
1. 測試全部通過，且 spec 每條 AC 都有對應測試，沒有被 Skip 的測試。
2. `spec-reviewer` 對目前內容實測並回報「驗收結果：通過」。關卡在 `spec-reviewer` 結束時（`SubagentStop`）記錄結論，背景執行也一樣；前景結束或用 `SubagentHandback` 交報告時，也從 `PostToolUse` 記錄。只認 `spec-reviewer` 的結論。
3. 使用者親手操作過 demo 並選「過關」（使用者說「跳過」時可略過親手操作）。

條件不足時自動取消勾選並 exit 2。驗收紀錄綁定程式、測試與 spec 的內容指紋，之後任何改動都要重新驗收。執行時產生的 SQLite 資料庫與 Python 快取不算在指紋內，開網頁或跑測試不會讓驗收失效。

### 審查關卡（UserPromptSubmit、PreToolUse）
第 4 階段結束、commit 原始碼改動前，使用者要自己打「看過 <改了什麼> 因為<為什麼>」。「看過」後面可以接空白或冒號。hook 只檢查格式，Claude 不判對錯。
- 高風險改動（`high_risk_paths`、`high_risk_keywords`）多一題，答案寫在同一則訊息。答錯時 Claude 講一次答案，使用者回「懂了 …」就過，這句會接在說明後面。
- 原始碼超過 `max_lines`（預設 100 行）要先拆，拆不開要註明「不拆」。測試、文件、lock 檔不算。
- 只有文件或測試的改動免審。
- 紀錄存在 `.claude/review-state.json`，綁定改動內容；之後再改原始碼就要重寫。
- 說明記錄後就 commit，commit 訊息要附上這段原文。
- 照抄 Claude 的回覆、貼上的內容、做成按鈕的說明都不算。
- 預設開啟；`review_gate.enabled` 設 `false` 可關閉。

## Layer 4：流程（Skills）

| Skill | 對應階段與用途 |
|-------|----------------|
| `tdd-loop` | 五階段主流程（理解需求 → 確認測試 → 實作 → 審查 → 驗收交付）；附 anti-cheat 與功能驗收關卡 `acceptance.md` |
| `review-diff` | 第 4 階段 diff 審查（範圍、規格、邊界、領域規則、下游假設、耦合、資安、測試竄改、機密），最後呈現附上這輪目的的審查卡，等使用者寫「看過：…」 |
| `handoff-clear` | 第 5 階段收尾交接：更新 `PROGRESS.md`、整理 lessons、提醒 `/clear` |
| `git-commit-hygiene` | 第 5 階段 commit 前檢查：拆分、機密掃描、訊息、分支與 PR、不擅自 push |
| `work-scenarios` | 新功能以外的常見情境，各只列出在哪個階段要多做或改做什麼 |

Skills 只在需要時載入，不佔用每輪的固定上下文。

## Layer 5：審查與上下文

- **獨立審查**：`spec-reviewer` subagent 只能讀與執行唯讀指令，不能改檔。它用乾淨的上下文對照 spec 與 diff，檢查正確性、資安、可讀性（維護案模式另檢模組分工與既有主邏輯）。問題分「一定要修」和「可以先不管」；只有「可以先不管」時仍可通過，記到 `PROGRESS.md`，不自動變成新的 AC。
- **精簡上下文**：`CLAUDE.md` 只放五階段主流程、通用硬規則與入口；細節放在 spec、skills 與 lessons；個人教練設定放本機 `CLAUDE.local.md`。
- **商業規則**：`docs/business-rules.md` 用 PM 看得懂的白話記錄各功能的流程、規則、限制與例外，功能驗收過關後更新。
- **簡短規格**：一個小功能一個資料夾 `docs/specs/<編號>-<功能>/`，內含 `spec.md`（含「待釐清」區段）與 `tasks.md`，一次只做一個小功能。
- **交接與沉澱**：`PROGRESS.md` 每完成 1～2 個任務更新後 `/clear`；階段收尾時把設計決定與踩坑寫進 `docs/lessons/`。新增規則前，先決定它屬於哪個階段；放不進這五步的就不加。

## 核心原則

- 每一步做什麼、測試要檢查什麼，由人確認；AI 不自行決定「測什麼算夠」。
- 不要求逐行讀完 diff；commit 前由人自己寫出改了什麼、為什麼。
- 一次只做一個小功能、一個小步驟；寫法簡單、直接、好維護。
- 不為了讓測試變綠而修改測試。
- 使用者說「直接給答案」「跳過」「繼續」時立刻照做；審查關卡除外。
- 機密與個資不進程式、文件與 commit。
