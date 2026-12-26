# Layer 0–5：六層護欄架構

每一層擋一種失敗方式。上層失守時，下一層仍然會攔下來。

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
- **測試目錄**：由 `workflow.json` 的 `test_dir` 決定。

## Layer 2：修改後（PostToolUse build）

- **擋什麼**：改完程式卻沒發現編譯或語法錯誤，錯誤一路累積。
- **做法**：改到 `source_exts` 列出的檔案後，自動執行 `build_cmd`。失敗時 exit 2，錯誤內容回饋給 Claude 立即修正。
- **略過**：`build_cmd` 為空字串時不執行。

## Layer 3：收工與驗收

### Stop 測試關卡
- 收工前自動執行 `test_cmd`。
- 測試失敗時回傳 block，Claude 不能宣稱完成。
- `stop_hook_active` 為 true 時放行，避免無限循環。

### 驗收關卡（PostToolUse）
勾選 spec 的「人已核對」前，三關都要通過：
1. 測試全部通過，且 spec 每條 AC 都有對應測試，沒有被 Skip 的測試。
2. `spec-reviewer` 對目前內容實測並回報「驗收結果：通過」。
3. 使用者看過 demo 並選「過關」。

條件不足時自動取消勾選並 exit 2。驗收紀錄綁定程式、測試與 spec 的內容指紋，之後任何改動都要重新驗收。

## Layer 4：流程（Skills）

| Skill | 用途 |
|-------|------|
| `tdd-loop` | 紅燈 → 人核對 AC 數字 → 綠燈（鎖測試）→ 改壞一行驗真紅燈 → 審查 → 手動驗收 → commit；附 anti-cheat 規則 |
| `review-diff` | 固定清單審查 diff：範圍、規格、邊界、領域規則、下游假設掃描、耦合、測試竄改、機密 |
| `handoff-clear` | 更新 `PROGRESS.md`，整理 lessons，提醒 `/clear` |
| `git-commit-hygiene` | commit 前檢查：拆分、機密掃描、訊息、不擅自 push、不 force push |

Skills 只在需要時載入，不佔用每輪的固定上下文。

## Layer 5：審查與上下文

- **獨立審查**：`spec-reviewer` subagent 只能讀與執行唯讀指令，不能改檔。它沒有看過開發過程，用乾淨的上下文對照 spec 與 diff。
- **精簡上下文**：`CLAUDE.md` 只放硬規則與入口；細節放在 spec、skills 與 lessons。
- **規格先行**：一個功能一個資料夾 `docs/specs/<編號>-<功能>/`，內含 `spec.md` 與 `tasks.md`。
- **交接**：`PROGRESS.md` 記錄目前狀態、下一步、未解決問題與踩坑；每完成 1～2 個任務更新後 `/clear`。
- **沉澱**：階段收尾時把設計決定與踩坑寫進 `docs/lessons/`。

## 核心原則

- 測試契約由人決定，AI 不自行決定「測什麼算夠」。
- 讀不懂的 diff 不准 commit。
- 一次只做一個 slice。
- 不為了讓測試變綠而修改測試。
- 機密與個資不進程式、文件與 commit。
