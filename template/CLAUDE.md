# <專案名稱>

<一句話說明這個專案做什麼。>

## 技術棧
- <語言／框架>
- 測試：<測試框架>，指令見 `.claude/workflow.json` 的 `test_cmd`

## 硬規則
- 先規格後程式：動手前先讀 `docs/specs/<功能>/spec.md` 與 `tasks.md`。
- 測試契約由人決定：測試的輸入與預期值以 spec 的 AC 為準，AI 不自行決定「測什麼算夠」。
- 不准為了讓測試變綠而修改、刪除、Skip 或放寬測試；測試有問題先停下來問人。
- 一次只做一個 slice：一次只做 `tasks.md` 裡的一個任務，做完停下來讓人審查。
- 讀不懂的 diff 不准 commit：說不出每段改動在做什麼（包含資料庫讀寫）就不提交。
- 一個功能一個資料夾：`docs/specs/<編號>-<功能>/`。
- 測試要標對應的 AC（標記格式見 `.claude/workflow.json` 的 `ac_marker_regex`）。
- 每完成 1～2 個任務，更新 `PROGRESS.md` 後建議 `/clear`。
- 勾選 spec 的「人已核對」前，三關都要過：測試全綠且每條 AC 都有測試 → `spec-reviewer` 實測通過 → 展示 demo 且使用者選「過關」。過關後內容有改就重來。流程見 `.claude/skills/tdd-loop/acceptance.md`。
- <專案特有的領域規則，例如金額型別、狀態碼約定>

## 機密與隱私
- 不把 `.env`、token、密碼、私鑰、credentials 寫進程式、文件或 commit。
- README、docs、註解、測試、commit 訊息中不出現真實姓名、公司名或個人聯絡方式。

## 自動關卡（.claude/settings.json）
- 第 1 層 PreToolUse：擋機密檔與危險指令（sudo、rm -rf、git push --force、git reset --hard、git clean -f）；有 `.claude/TEST_LOCK` 時不准改測試目錄。
- 第 2 層 PostToolUse：改到原始碼自動執行 `build_cmd`。
- 第 3 層 PostToolUse：驗收關卡未過就勾「人已核對」，會自動取消勾選並列出缺什麼。
- 第 3 層 Stop：收工前自動執行 `test_cmd`，紅燈不准停。

## 入口
- 規格：`docs/specs/`
- 進度交接：`PROGRESS.md`
- 工程決策紀錄：`docs/lessons/`
- 工作流 skill：`tdd-loop`、`review-diff`、`handoff-clear`、`git-commit-hygiene`
