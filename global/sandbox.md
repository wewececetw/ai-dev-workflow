# 第 0 層補充：Claude Code sandbox

`global/claude-settings.deny.json` 用權限規則擋掉特定指令與敏感檔案。Claude Code 另外提供 sandbox（macOS 使用系統內建的 Seatbelt），可以把指令的檔案寫入範圍限制在目前專案。

## 建議做法
1. 在 Claude Code 裡輸入 `/sandbox`，依畫面選擇啟用。
2. 確認 sandbox 允許寫入的範圍只有目前專案與必要的暫存目錄。
3. 需要網路時，只開放專案需要的網域。

## 注意
- sandbox 的設定項目會隨 Claude Code 版本改變，請以 `/sandbox` 畫面與官方文件為準。
- sandbox 是第 0 層的加強，不取代 deny 規則，也不取代專案內第 1～3 層的 hooks。
- 啟用後如果某個正常指令被擋，先確認原因，再決定是否調整範圍；不要為了方便整個關掉。
