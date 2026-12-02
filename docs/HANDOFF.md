# 最新開發交接：0.2.0 Workers／D1 版

## 現在的方向

使用者已確認採 Cloudflare Workers + 獨立 D1 + GitHub Releases/Actions，不用 Railway。Railway 僅完成登入／查詢，未建立服務或購買方案。市場與廣播專案不得修改。

本版只提供文字漢化 20261202GEland1；中文地圖需要改圖片，本版未製作。不要把原廠 ui00041 的版本號差異當成地圖翻譯。map.publish_enabled=false。

## 位置與服務

開發：D:\GPT\漢化
遊戲：D:\Steam D\steamapps\common\Granado Espada For SEA
樣本：C:\Users\KANG\Desktop\漢化
Repo：https://github.com/tzekang262/geland-updater
API：https://geland-updater-api.tzekang262.workers.dev
Worker：geland-updater-api
D1：geland-updater，ID 記在 cloudflare/wrangler.jsonc，已套用 0001_initial.sql。

已實測正式 HTTPS health、Ed25519 清單簽章、未登入發布 401、偽造內部回報 401。Worker 未設定 OAuth／GitHub 發布憑證，因此相關入口維持封鎖，正式版本清單目前為空。

## 已實作

桌面安全安裝核心與元件回退、原廠覆蓋層還原交易、Workers／D1 OAuth/PKCE/獨立帳號連結／授權碼／作者權限／管理者設定、私有 draft 檔案串流上傳、Actions 驗證及發布工作、HMAC 工作回報、待審核與非同步狀態、固定歷史版本資源規則、推薦／撤回與工具入口。

Workers 程式位於 cloudflare/src，SQLite migrations 位於 cloudflare/migrations。scripts/ci_publishing.py 是 Actions 的可信驗證與整合封包程式。舊 geland/service.py、server.py 保留參考，不是正式線上 API。

目前本機 Python 62 項測試中 61 通過、1 因 Windows symlink 權限跳過；Workers 26 項全通過。真實 OAuth 和玩家遊戲測試仍未完成。不得把 mock 當成真實驗收。

## 操作授權與工具

GitHub CLI 位於 runtime/tools/gh.exe，GH_CONFIG_DIR 指向 runtime/github-cli。已經使用者授權 tzekang262；不得顯示 auth token 或 hosts.yml。

既有 Wrangler 可透過 D:\GPT\廣播\GElandBroadcast_v0.3\cloudflare\node_modules\wrangler\bin\wrangler.js 呼叫（只是使用已安裝工具，不修改該專案）。本專案也有固定版本與 lockfile，可 npm ci 安裝。Cloudflare 既有登入有 Workers 與 D1 權限；不需要為了免費部署刷新 billing 權限。

沙箱一般執行曾發生 helper setup refresh 錯誤，必要執行使用 require_escalated 由自動審查核准。瀏覽器控制也曾因 helper 啟動錯誤不可用，不要繞過。

## Secrets

runtime/production/worker-secrets.json 含 Ed25519 私鑰與驗證 secret，Git 忽略，不可公開。public-key.txt 是可公開公鑰。Worker 已存 SIGNING_KEY、VALIDATION_SECRET；GitHub Actions 已存 GELAND_VALIDATION_SECRET，repo variables 已有 API 與公開公鑰。

Discord／Google Client Secret、最高管理者指定及限定 repo 的 GitHub 發布憑證仍需帳號持有人完成。使用 ACCOUNT-SETUP.md 與 scripts/configure_worker_secrets.py 讀取本機設定，不要求使用者把 Secret 貼進聊天。不要把既有廣泛 CLI OAuth Token 複製到 Worker。

## 真實資料與安裝保護

正式文字 IPF 7 資源通過驗證；原廠 dictionary00000 的 6 資源解密 CRC 全通過，270,013 文字 ID 與譯本一致。原廠與譯本的來源 XML、LanguageSet 相同。工作區「原文/dictionary.ipf」本身含中文，不是英文備份。

使用者確認通常移出 dictionary.ipf、保留 dictionary00000 可還原。該模式已完成隔離測試，但 restore_approved 仍 false；需玩家關閉遊戲後實際確認英文、聊天與玩家 ID，再核准 build。未動正式遊戲檔。研究解密 ZIP 不可裝入遊戲。

## 待完成

1. 追蹤最新 CI／真實 Actions 驗證測試與發布紀錄，結果保存於 docs。
2. 完成必要外部帳號憑證設定，從真實登入指定最高管理者。
3. 以作者／管理者實際走上傳、送審、發布、撤回，確認整個非同步流程。
4. 遊戲實機驗收後才登錄正式相容 build、發布 20261202GEland1 並設定推薦。
5. 管理器更新目前只驗證下載後手動啟動；進階 JSON 管理表單、DPI／視覺／拖放人工驗收、XLSX 修改明細語意驗證與過期 draft 清理仍未完成。

## 最新整合結果

真正的 IPF 驗證已成功：run 46869721555，7 個資源全部通過，回報已寫入 D1；operator QA draft 已清除，沒有玩家發布。真實 D1 競爭兌換通過，臨時 sessions/grants 已清除。證據見 worker-actions-integration.json 與 d1-redemption-integration.json。最新 CI run 46869566241 成功（62 Python + 26 Workers），EXE 已編譯。

管理者回覆不清楚是否有 OAuth 設定，已先引導至 Discord Developer Portal 建立 GEland 漢化管理器應用；勿假定已建立或已拿到 Secret。帳號持有人仍須完成必要 OAuth 與限定 repo 的 GitHub 發布授權。不要重做 Railway。

## 0.2.0 預覽交付

v0.2.0-preview.1 已發布，run 46871279500 通過 62 Python + 26 Workers 測試；實際下載的 EXE 已驗 SHA-256 及 frozen 啟動，確認 production_api_configured=true。本機 EXE 位於 dist/v0.2.0-preview.1/GElandManager.exe。證據見 release-0.2-verification.json。

已在 runtime/production 準備 discord-input.json 與 google-input.json 空白本機設定檔，未填任何 Secret。管理者正在被引導先建立 Discord 應用，未宣稱 OAuth 已設定。
