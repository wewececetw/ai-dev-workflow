# Layer 0–5：六層護欄架構

每一層擋一種失敗方式。上層失守時，下一層仍然會攔下來。
預設流程是三步：動手前使用者確認這一步要做到什麼 → 寫完測試後用白話列出每個測試在檢查什麼、使用者確認後才實作 → 做完只看核心那幾行，使用者用自己的話講出為什麼這樣寫。護欄負責安全與驗證，不負責逼使用者回答教學問題。

## Layer 0：全域安全基準

- **擋什麼**：整台機器上最危險的指令與敏感檔案。
- **做法**：`./install.sh --global` 把 deny 規則合併進 `~/.claude/settings.json`：
  - 指令：`sudo`、`rm -rf`、`git push --force`、`git reset --hard`、`git clean -f`
  - 讀取：`~/.ssh/**`、`~/.aws/**`、`~/.gnupg/**`、`.env`、`.env.*`、`*.pem`、`*.key`、`*.p12`、`*.pfx`、私鑰檔
- **加強**：Claude Code 的 `/sandbox`，見 [global/sandbox.md](../global/sandbox.md)。
- **範圍**：所有專案都生效，不需要每個專案重設。

## Layer 1：動手前（PreToolUse）

- **擋什麼**：AI 在動手時碰到機密檔、危險指令，或在實作階段偷改測試。
- **做法**：`pre-tool-guard` 檢查 Edit／Write／MultiEdit／Bash：
  - 修改 `.env`、credentials、secrets、私鑰 → 拒絕
  - `sudo`、指向根目錄或家目錄的 `rm -rf`、`git push --force`、`git reset --hard`、`git clean -f` → 拒絕
  - `.claude/TEST_LOCK` 存在時，修改、還原、暫存測試目錄 → 拒絕
  - 維護案模式開啟時（`maintenance_mode` 為 `true`）：沒有已確認的範圍筆記 `.claude/maintenance-scope.md`、原始碼不在筆記列出的範圍內、或 `maintenance_protected_paths` 的保護路徑未經使用者同意 → 拒絕。測試和 `docs/` 不受這個限制
- **測試目錄**：由 `workflow.json` 的 `test_dir` 決定。

## Layer 2：修改後（PostToolUse build）

- **擋什麼**：改完程式卻沒發現編譯或語法錯誤，錯誤一路累積。
- **做法**：改到 `source_exts` 列出的檔案後，自動執行 `build_cmd`。失敗時 exit 2，錯誤內容回饋給 Claude 立即修正。
- **略過**：`build_cmd` 為空字串時不執行。
- **格式檢查**：維護案模式開啟且設定了 `style_cmd` 時，build 通過後再用專案自己的工具檢查格式，沒通過就回饋給 Claude。

## Layer 3：收工與驗收

### Stop 測試關卡
- 收工前自動執行 `test_cmd`。
- 測試失敗時回傳 block，Claude 不能宣稱完成。
- 例外：Red 階段寫完測試、正在等使用者確認測試清單時（`.claude/RED_PHASE` 存在且沒有 `.claude/TEST_LOCK`），紅燈是預期的，不擋收工，這樣才能停下來等使用者，也不會因為使用者說「跳過」而卡住。
- `stop_hook_active` 為 true 時放行，避免無限循環。

### 驗收關卡（PostToolUse）
勾選 spec 的「人已核對」前，三關都要通過：
1. 測試全部通過，且 spec 每條 AC 都有對應測試，沒有被 Skip 的測試。
2. `spec-reviewer` 對目前內容實測並回報「驗收結果：通過」。
3. 使用者親手操作過 demo 並選「過關」（使用者說「跳過」時可略過親手操作）。

條件不足時自動取消勾選並 exit 2。驗收紀錄綁定程式、測試與 spec 的內容指紋，之後任何改動都要重新驗收。
這個關卡只在勾選「人已核對」時作用，不會因為教學問題沒回答而擋住對話。

## Layer 4：流程（Skills）

| Skill | 用途 |
|-------|------|
| `tdd-loop` | 確認這一步的目標 → 紅燈 → 白話列出每個測試在檢查什麼 → 人確認 → 綠燈（鎖測試）→ 只看核心那幾行並請使用者用自己的話講原因 → commit；附 anti-cheat 規則。改壞一行驗真紅燈為可選 |
| `review-diff` | 審查 diff 的範圍、規格、邊界、領域規則、下游假設、耦合、測試竄改、機密，最後指出核心邏輯那幾行，不要求逐行讀完 |
| `handoff-clear` | 更新 `PROGRESS.md`，整理 lessons，提醒 `/clear` |
| `git-commit-hygiene` | commit 前檢查：拆分、機密掃描、訊息、不擅自 push、不 force push |
| `work-scenarios` | 工作上常見情境：商業規則與 PM 開會準備、修 bug、舊程式補測試與重構、第三方 API／Webhook、套件更新與漏洞、資料庫變更與上線前檢查、分支與 PR |

Skills 只在需要時載入，不佔用每輪的固定上下文。

## Layer 5：審查與上下文

- **獨立審查**：`spec-reviewer` subagent 只能讀與執行唯讀指令，不能改檔。它沒有看過開發過程，用乾淨的上下文對照 spec 與 diff。問題分成「一定要修」和「可以先不管」；只有「可以先不管」時仍可通過，這些項目記到 `PROGRESS.md`，不自動變成新的 AC。它也會檢查登入驗證、權限與資料範圍、輸入驗證、SQL injection 與機密外洩，真正的資安問題算「一定要修」。它也會指出結構太繞、不好讀的地方，但不挑排版等純格式問題。維護案模式開啟時，另外檢查新程式是否照原本的模組分工與寫法，以及任務以外的既有主邏輯有沒有被改到。
- **精簡上下文**：`CLAUDE.md` 只放硬規則與入口；細節放在 spec、skills 與 lessons。
- **商業規則**：`docs/business-rules.md` 用 PM 看得懂的白話記錄各功能的流程、規則、限制與例外，功能驗收過關後更新。
- **簡短規格**：一個小功能一個資料夾 `docs/specs/<編號>-<功能>/`，內含簡短的 `spec.md` 與 `tasks.md`，一次只做一個小功能。
- **交接**：`PROGRESS.md` 記錄目前狀態、下一步、未解決問題與踩坑；每完成 1～2 個任務更新後 `/clear`。
- **沉澱**：階段收尾時把設計決定與踩坑寫進 `docs/lessons/`。專案變大、出現反覆發生的問題時，再把對應規則加進 `CLAUDE.md`。

## 核心原則

- 每一步做什麼、測試要檢查什麼，由人確認；AI 不自行決定「測什麼算夠」。
- 不要求逐行讀完 diff；commit 前要能指出核心邏輯，並說出它在防什麼問題。
- 一次只做一個小功能、一個小步驟。
- 不為了讓測試變綠而修改測試。
- 使用者說「直接給答案」「跳過」「繼續」時立刻照做。
- 機密與個資不進程式、文件與 commit。
