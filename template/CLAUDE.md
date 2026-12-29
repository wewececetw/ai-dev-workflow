# <專案名稱>

<一句話說明這個專案做什麼。>

## 技術棧
- <語言／框架>
- 測試：<測試框架>，指令見 `.claude/workflow.json` 的 `test_cmd`

## 主流程：五階段
一次只做一個小功能（`docs/specs/<編號>-<功能>/`）、一個小任務（`tasks.md`）。詳細步驟見 `.claude/skills/tdd-loop/SKILL.md`；新功能以外的情境見 `.claude/skills/work-scenarios/SKILL.md`。

1. **理解需求**
   - 動手前先讀現有程式與 `docs/business-rules.md`。
   - 只問會影響做法的問題；還沒確定的規則在 `spec.md` 標成「待釐清」，釐清前不猜測實作。
   - 用白話確認這一步的目標與修改範圍，使用者確認後才動手。
   - 每個任務的原始碼改動盡量不超過 100 行（`review_gate.max_lines`）。
   - 有畫面的專案，盡早做出一條從頭到尾能跑的最小版本，先讓使用者看得到結果，再逐步補功能。
   - **維護案模式**（`workflow.json` 的 `maintenance_mode: true`）：改原始碼前先把模組關係、原本的商業邏輯層、命名寫法與這次要改的檔案（每行「允許：路徑」）寫進 `.claude/maintenance-scope.md`；使用者確認後才寫「狀態：已確認」（新任務重寫並先改回「狀態：未確認」）。`maintenance_protected_paths` 的核心路徑須經使用者明確同意，並加一行「同意保護路徑：路徑」才能動。

2. **確認測試**
   - 新功能與修 bug：先寫會失敗的測試（紅燈）。
   - 重構、沒有測試的舊程式補記錄現有行為的測試、單純升套件版本：先確認既有測試通過（一開始就是綠燈，例外細節見 `work-scenarios`）。
   - 測試輸入與預期值以 spec AC（或既有實際行為）為準，AI 不自行決定「測什麼算夠」；每個測試標上對應 AC（格式見 `workflow.json` 的 `ac_marker_regex`）。
   - 用白話列出每個測試在檢查什麼（情境、輸入、預期結果與具體數字），使用者確認後才開始實作。
   - 不准為了讓測試變綠而修改、刪除、Skip 或放寬測試；測試有問題先停下來問人。

3. **實作**
   - 寫法接近細心的人寫的程式：簡單、好懂、好維護。用能滿足規格的最直接寫法，不加用不到的抽象層，不寫炫技或難懂的語法。
   - 只改確認過的範圍內的檔案；維護案模式照原本的模組分工與寫法。
   - 有改到畫面時，測試通過後用瀏覽器預覽打開，檢查畫面、console 錯誤與 API 請求，再進審查。

4. **審查**
   - 不要求逐行讀完 diff：用 `review-diff` 指出決定行為的核心幾行，一次講一個檔案，用白話和具體數字說明它在防什麼問題。
   - 審查關卡：呈現審查卡後，等使用者自己打「看過：<改了什麼>，因為<為什麼>」。高風險改動先出一題、不要先講答案。這一步不能跳過，也不能代寫。
   - 需要獨立審查或功能驗收時交給 `spec-reviewer`，檢查正確性、可讀性與資安（維護案模式另檢模組分工與既有主邏輯）。
   - 問題分成「一定要修」和「可以先不管」；「可以先不管」記到 `PROGRESS.md`，不自動加成新的 AC，也不擴大這次範圍。

5. **驗收交付**
   - 勾選 spec「人已核對」前過三關：測試全綠且每條 AC 都有測試 → `spec-reviewer` 實測通過 → demo 並把真正的程式開著交給使用者親手操作一次（有畫面在瀏覽器預覽打開或給網址；純後端給可直接執行的指令）且使用者選「過關」。過關後內容有改就重來。流程見 `.claude/skills/tdd-loop/acceptance.md`。
   - 功能驗收過關後，更新 `docs/business-rules.md`。
   - 一個任務一個 commit。人同意後才 commit，訊息附上使用者的「看過：…」原文；團隊／公司開發時在功能分支作業並起草 PR 說明，個人專案可維持在目前分支 commit。
   - 每完成 1～2 個任務，更新 `PROGRESS.md` 後建議 `/clear`。

## 通用規則
- 規格與任務清單保持簡短。新增規則前，先決定它屬於哪個階段；放不進這五步的就不加。
- 遇到可選的確認、教學提問或親手操作，使用者說「跳過」「繼續」「直接給答案」時立刻照做，不再追問。第 4 階段的審查關卡不在此限。
- 需要個人教學與教練式引導時，用本機 `CLAUDE.local.md`（範本見 `CLAUDE.local.md.example`），不放進共用工作流。
- <專案特有的領域規則，例如金額型別、狀態碼約定>

## 機密與隱私
- 不把 `.env`、token、密碼、私鑰、credentials 寫進程式、文件或 commit。
- README、docs、註解、測試、commit 訊息中不出現真實姓名、公司名或個人聯絡方式。

## 自動關卡（.claude/settings.json）
- 第 1 層 PreToolUse：擋機密檔與危險指令；有 `.claude/TEST_LOCK` 時鎖住測試目錄；維護案模式開啟時擋未確認或超出範圍／保護路徑的原始碼修改。
- 第 2 層 PostToolUse：改到原始碼自動執行 `build_cmd`；維護案模式有設 `style_cmd` 時接著檢查格式。
- 第 3 層 PostToolUse 與 SubagentStop：`spec-reviewer` 結束時記錄它的驗收結論；驗收三關未過就勾「人已核對」，會自動取消勾選並列出缺什麼。
- 第 3 層 UserPromptSubmit 與 PreToolUse：記錄使用者的「看過：…」說明；有原始碼改動卻沒有對應紀錄，或 commit 訊息沒附上原文，就擋下 commit。
- 第 3 層 Stop：收工前自動執行 `test_cmd`，紅燈不准停（Red 階段 `.claude/RED_PHASE` 存在且無測試鎖時除外）。

## 入口
- 規格：`docs/specs/`
- 商業規則：`docs/business-rules.md`
- 進度交接：`PROGRESS.md`
- 工程決策紀錄：`docs/lessons/`
- 工作流 skills：`tdd-loop`、`review-diff`、`handoff-clear`、`git-commit-hygiene`、`work-scenarios`
