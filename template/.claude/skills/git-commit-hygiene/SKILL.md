---
name: git-commit-hygiene
description: 第 5 階段 commit 前檢查：依功能拆分、掃描機密與個資、撰寫說明原因的 commit 訊息、不擅自 push、不 force push、不隨意 amend。準備 git add 或 git commit 時使用。
---

# Commit 檢查

## 原則
- 一個 commit 只做一件事，依功能拆分；不把無關的修改混在一起。
- commit 前用 `review-diff` 呈現審查卡，不必逐行讀完 diff；審查說明記錄後就 commit，不用再問。沒有紀錄時審查關卡會擋下。免審的改動仍要人同意後才 commit。
- 測試鎖 `.claude/TEST_LOCK` 還在時不能 commit；審查說明記錄後，用單獨一個指令移除。

## 分支與 PR
- 團隊／公司開發時在功能分支上工作，照團隊既有慣例；個人專案可維持在目前分支 commit。細節見 `work-scenarios`。
- 沒有使用者明確同意，不 push，也不送出 PR 或回覆 review 留言。

## 機密與隱私
下列檔案或內容不要加入 stage；使用者點名要加時，先警告並停下等確認：
- `.env`、含密碼／token／API key 的設定
- 私鑰、`*.pem`、`*.key`、credentials、secrets
- 真實姓名、公司名、個人聯絡方式
- 其他一看就像機密或個資的內容

## Commit 訊息
- 寫「為什麼」，不是流水帳列檔名；通常 1～2 句。
- 使用專案慣用語言；本範本預設繁體中文，技術詞保留英文。
- 有原始碼改動時，在訊息最後空一行，附上使用者的「看過：…」原文，不要改寫。原文可用 `python3 .claude/hooks/review_gate.py --report` 查。
- 不加 `Co-Authored-By`。
- 用 HEREDOC 傳訊息，避免引號問題。

## Push／amend／force
- **預設不 push**；使用者明確說才 push。
- **禁止** force push 與對共用分支 hard reset，除非使用者明確要求並先講清楚後果。
- **預設不 amend**。只有使用者明確要求、HEAD 是本對話剛建立、而且尚未 push 時才可以。
- hook 失敗或拒絕時，修完開**新** commit，不要 amend。

## Commit 前清單
1. `git status`、`git diff`、近期 `git log`
2. 本輪只 stage 這個任務相關的檔案
3. 掃過檔名與 diff：沒有機密、沒有垃圾檔；「看過：…」原文若含機密或個資，先停下來問使用者
4. commit 後用 `git log -1 --format=%B` 確認訊息，再用 `git status` 確認工作區狀態
