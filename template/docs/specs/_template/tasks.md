# <編號> <功能名稱> — 任務清單

> spec 定案後才開始。一次只做一個任務，做完停下來讓人審查。

## 每個任務的固定流程
- [ ] **Red**：先寫測試，對照 spec 的 AC 寫死輸入與預期數字，跑測試確認紅燈
- [ ] **Human Check**：人核對測試裡的預期數字是否等於 spec AC
- [ ] **Green**：建立 `.claude/TEST_LOCK` 鎖住測試，只寫最少的實作讓測試變綠
- [ ] **Break-1-Line Verify**：故意改壞實作一行，確認測試真的變紅，再改回來確認變綠
- [ ] **Diff Review**：用 `review-diff` skill 或 `spec-reviewer` subagent 看 `git diff`
- [ ] **手動驗收**：親手操作一次真實功能，必要時看資料庫內容
- [ ] **Commit**：人確認後才 commit；移除 `.claude/TEST_LOCK`
- [ ] 更新 `PROGRESS.md`；每 1～2 個任務 `/clear`

## 任務
| # | 任務 | 對應 AC | 狀態 |
|---|------|---------|------|
| 0 | 定案 spec | — | 未開始 |
| 1 | <任務> | AC-1 | 未開始 |
| N | 功能驗收關卡：測試 → `spec-reviewer` 實測 → demo → 使用者過關 | 全部 AC | 未開始 |
| N+1 | 階段收尾：整理 `docs/lessons/` | — | 未開始 |
