---
name: tdd-loop
description: 小步 TDD 流程：紅燈 → 人核對 AC 數字 → 綠燈 → 改壞一行驗真紅燈 → 審查 → commit。實作階段用 .claude/TEST_LOCK 鎖住測試。每做一個 tasks.md 任務時使用。
---

# TDD 小步循環

一次只做目前功能 `docs/specs/<功能>/tasks.md` 裡的一個任務。每一步都要讓人看得到證據，不要只說「測試通過」。
測試與建置指令以 `.claude/workflow.json` 為準（`test_cmd`、`test_dir`）。

## 流程

### 1. Red（先寫測試）
- 讀該功能的 `spec.md`，找出這個任務對應的 AC。
- 測試裡的輸入與預期值**直接寫死 spec AC 的具體數字**，不要用程式公式算出預期值。
- 每個測試標上對應的 AC（例如 .NET 用 `[Trait("AC", "AC-7")]`），驗收關卡會檢查有沒有漏。
- 用 Given／When／Then 註解分段，測試命名寫成「情境 → 預期」。
- 跑測試，確認新測試是**紅燈**，而且失敗原因是「功能未實作」，不是語法、匯入或環境錯誤。把失敗輸出貼出來。
- 測試契約由人決定；人還沒核對前，不開始寫實作。

### 2. Human Check（人核對數字）
- 列出這個測試的「輸入 → 預期結果」，對照 spec 的 AC 編號。
- 停下來請人核對數字。人確認前不要寫實作。

### 3. Green（最少實作）
- 建立測試鎖：`touch .claude/TEST_LOCK`（此檔不進 git）。鎖住後 Hook 會擋下任何對測試目錄的修改。
- 只寫讓測試通過的最少實作，不順手加 spec 沒寫的功能。
- 跑測試，貼出通過的輸出（Passed／Failed 數字）。

### 4. Break-1-Line Verify（改壞一行驗真紅燈）
- 挑這個任務最關鍵的一行實作故意改壞，例如把 `+` 改成 `-`、拿掉驗證、改掉回傳的狀態碼、拿掉唯一索引。
- 跑測試，**確認測試真的變紅**，貼出失敗的測試名稱。
- 改回原樣，再跑一次確認變綠。
- 如果改壞了測試卻沒變紅，代表測試沒鎖住這個行為：停下來回報，不要假裝通過。

### 5. Diff Review
- 用 `review-diff` skill 檢查 `git diff`，或請 `spec-reviewer` subagent 對照規格審查。

### 6. 手動驗收
- 提醒人親手操作一次真實功能（例如用 `.http` 檔或 curl 打 API：正常一筆、錯誤一筆），必要時看資料庫內容。

### 7. Commit 與收尾
- 人確認後才 commit，commit 前可參考 `git-commit-hygiene`。
- 移除測試鎖：用單獨一個指令 `rm -f .claude/TEST_LOCK`。
- 用 `handoff-clear` skill 更新 `PROGRESS.md`。

## Anti-cheat（禁止的做法）
- 修改測試遷就實作、刪除測試、Skip 或註解掉測試。
- 寫空斷言、沒有斷言的測試，或 hardcode 假資料讓測試通過。
- 把預期值改成程式算出來的結果。
- 發現測試本身寫錯時，停下來回報，由人決定是否解除測試鎖，不自行修正。

## 功能驗收關卡
`tasks.md` 的功能任務都做完後，或要勾選 spec 的「人已核對」前，先讀 [acceptance.md](acceptance.md) 並照順序執行：測試 → `spec-reviewer` 實測 → demo → 使用者過關。
