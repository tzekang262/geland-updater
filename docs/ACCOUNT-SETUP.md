# 一次性外部帳號設定

Workers／D1 已部署；正式作者登入與自動上傳仍需帳號持有人建立下列授權。這些不是日常發布步驟。請勿把 Secret、Token 或私鑰貼到聊天或提交 Git。

## Discord 登入

在 Discord Developer Portal 建立應用，於 OAuth2 設定 redirect：

`https://geland-updater-api.tzekang262.workers.dev/auth/callback/discord`

使用 identify scope，不需要建立機器人或邀機器人進伺服器。取得 Client ID 與 Client Secret。

## Google 登入

在 Google Cloud Console 的 OAuth 同意畫面與 Web application 設定應用，redirect：

`https://geland-updater-api.tzekang262.workers.dev/auth/callback/google`

使用 openid profile；若同意畫面仍在測試模式，加入要測試的帳號。取得 Client ID 與 Client Secret。真實 Google 帳號驗證與正式對外發布仍需實測，不以模擬測試代替。

## GitHub 自動上傳與發布

建議建立只安裝於 **tzekang262/geland-updater** 的 GitHub App，僅授予 Contents: Read and write、Actions: Read and write，以及必要的 Metadata: Read。不要安裝到市場或其他儲存庫，不啟用不需要的 webhook。取得 App ID、Installation ID 與下載的 RSA 私鑰檔。

替代方式是只選取 geland-updater 的 fine-grained personal access token，同樣只開上述必要權限。工具會拒絕把既有 CLI OAuth Token 或 classic PAT 當成 Worker 憑證。權限會到期的 token 需要日後更新；GitHub App 比較適合長期維護。

## 在本機交付設定

建立本機 `runtime/production/operator-input.json`，僅填本次要設定的完整一組服務。例如：

```json
{
  "DISCORD_CLIENT_ID": "REPLACE_CLIENT_ID",
  "DISCORD_CLIENT_SECRET": "REPLACE_CLIENT_SECRET",
  "GOOGLE_CLIENT_ID": "REPLACE_CLIENT_ID",
  "GOOGLE_CLIENT_SECRET": "REPLACE_CLIENT_SECRET",
  "GITHUB_APP_ID": "REPLACE_APP_ID",
  "GITHUB_INSTALLATION_ID": "REPLACE_INSTALLATION_ID",
  "GITHUB_APP_PRIVATE_KEY_FILE": "D:/private/github-app.pem"
}
```

可以先只填 Discord 的兩個欄位，其餘服務稍後再設定；使用 fine-grained token 時，以 `GITHUB_TOKEN` 取代三個 GitHub App 欄位。這個資料夾已被 Git 忽略。

執行 `scripts/configure_worker_secrets.py --input <本機檔案> --wrangler-js <Wrangler 的 bin/wrangler.js>`；程式只顯示設定名稱，不顯示值，並安全傳到 Cloudflare secret。可由開發代理執行，管理者不需自己操作部署命令。

## 指定最高管理者

先完成 Discord 或 Google 的真實登入，取得管理器設定頁的帳號代碼。再由持有 Cloudflare 部署權限的操作人員執行設定工具的 `--admin-uid <帳號代碼>`。工具從 D1 讀取已完成驗證的 provider:subject，存到 Worker secret 的 ADMIN_SUBJECTS，不使用 email 猜測或合併帳號。

此步驟只能在受信任的本機部署環境執行，公開 API 不提供自行升級管理者的入口。設定完最高管理者後，一般作者只需使用一次性授權碼，不需要接觸任何部署憑證。


## Google 官方 JSON 匯入（建議）
1. 在 Google Cloud 專案的 Google Auth Platform 完成品牌設定，名稱 GEland 漢化管理器，對象選外部；只使用 openid/profile。測試模式需在 Audience 加入測試帳號。
2. Clients → Create client → Web application，授權重新導向 URI 填入本文件 Google 回呼網址；此後端流程不需要 JavaScript origin。
3. 下載官方用戶端 JSON，存到本機 runtime/production；不要貼出內容或提交 Git。
4. 開發代理執行 scripts/import_google_credentials.py <下載檔> --wrangler-js <Wrangler JS>。工具只接受含正式回呼網址的 Web 憑證，安全匯入並部署；不顯示密鑰。
5. 部署後驗證 /health、/auth/start 的 Google 端點、scope、redirect、PKCE。最高管理者先 Discord 登入，再綁定 Google，避免另建不共用權限的帳號；兩者分別完成驗證。

2026-12-02：Google 本機兩欄尚空白；瀏覽器操作工具初始化重試失敗（Windows sandbox helper setup refresh error），需帳號持有人完成 Google Console 一次性設定。已完成匯入器與兩項測試；Google 真實登入、正式發布授權仍未完成。
