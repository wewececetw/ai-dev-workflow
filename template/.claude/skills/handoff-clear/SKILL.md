---
name: handoff-clear
description: 任務收尾交接：更新 PROGRESS.md、記下可寫進 docs/lessons/ 的設計決定與踩坑，並提醒每完成 1～2 個任務就 /clear。
---

# 交接與 /clear

## 步驟
1. 更新 `PROGRESS.md`：
   - 目前狀態：做到哪個任務、測試數量與結果
   - 已完成：勾選完成的任務
   - 下一步：下一個任務編號與要做的事
   - 未解決問題：還沒決定的事、待人確認的事；審查列出的「可以先不管」也記在這裡
   - 踩坑與決定：這次遇到的問題、原因、最後怎麼決定
2. 如果這次有值得留下的設計決定或踩坑，在 `PROGRESS.md` 的「踩坑與決定」記一筆，標註之後可整理進 `docs/lessons/`。
3. 功能驗收過關後，更新 `docs/business-rules.md` 裡對應功能的流程、規則、限制與例外。
4. 階段全部完成時，把這些紀錄整理成工程決策紀錄寫進 `docs/lessons/`，並更新 `README.md` 的索引。
5. 提醒使用者：**每完成 1～2 個任務就執行 `/clear`**。新 session 只讀 `CLAUDE.md`、`CLAUDE.local.md`（若存在）、目前功能的 spec 與 tasks、`PROGRESS.md`，並照五階段流程繼續。

## 隱私
寫進 `PROGRESS.md`、`docs/lessons/`、`README.md` 的內容不得包含真實姓名、公司名、個人聯絡方式或機密值。
