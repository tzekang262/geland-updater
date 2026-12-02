# 正式後端架構決策：Cloudflare 與 GitHub

決策日期：2026-12-02。依管理者指出的既有 D1 與 GitHub 資源，停止推進 Railway 部署，正式後端以 Cloudflare Workers + D1 + GitHub 為目標。Railway 目前只完成登入與用量查詢，沒有建立專案、服務、持久卷或購買方案。

## 已確認

既有 Wrangler 4.170.0 登入可用，具有 Workers 與 D1 權限，且已成功只讀列出現有 D1 資料庫。未變更其他專案或資料表。漢化管理器應使用獨立 Worker 及專用 D1 資料庫，沿用既有帳號但隔離資料。

## 分工

- Workers：Discord/Google OAuth、帳號連結、授權碼與作者權限 API、發布排程、推薦與下架、工具入口、簽章版本清單。
- D1：帳號身分、登入工作階段雜湊、授權碼雜湊、作者授權、元件版本、整體發布、操作稽核及工具資料。不得存放大型 IPF 或 XLSX。
- GitHub Releases：漢化 IPF、正式三檔 ZIP、修改明細 XLSX、管理器 EXE。
- GitHub Actions：可信來源的 IPF 解壓／CRC／XML／ID／語系設定驗證、封包檢查、驗證成功後發布及 Windows 編譯。
- Windows EXE：下載 SHA-256 與清單簽章驗證、遊戲指紋識別、元件相容性、備份、交易安裝／回退／還原。

## 必須調整的實作

現有 Python/SQLite 發布後端不能直接部署為 Workers/D1，需要移植 API 與資料層；桌面端與 Python IPF 驗證器可繼續使用。現有後端暫保留為參考與測試基準，不能宣稱 Workers 後端已完成。

Workers 免費執行限制含 128 MB 記憶體與每次請求 10 ms CPU，真實文字 IPF 解壓後單一 XML 約 159 MB，因此完整內容驗證不能放在 Worker 裡。上傳先進入未發布／待驗證狀態，只有 Actions 驗證成功的可信回報，才可進入正式玩家清單。

Actions 的結果回報必須防偽、防重放，綁定發布工作、檔案 SHA-256、作者與授權。作者不能直接把自稱已驗證的 hash 寫入正式清單。GitHub 的存取權限必須限制在 geland-updater，所有憑證只放伺服器或 Actions secrets，不交給 EXE 或一般作者。

保留作者日常流程：匯入檔案、填備註、預覽與發布；後端代為操作 GitHub，不要求作者進入 GitHub 網站。

## 仍需驗證

D1 交易／競爭兌換的實際測試、原有 API 相容性、GitHub 待驗證檔案的安全暫存／上傳流程、Actions 驗證回報、Workers 實測資源用量、真實 OAuth 設定與遊戲驗收。

本版只有文字漢化，中文地圖尚未製作；保留未提供元件狀態。

## 官方參考

- https://developers.cloudflare.com/d1/platform/pricing/
- https://developers.cloudflare.com/workers/platform/limits/
- https://docs.github.com/en/rest/releases/assets

## 實作更新

Workers／D1 API 已移植並部署，桌面端已接上正式網址與公開公鑰，Actions 驗證／發布工作已入庫。正式 HTTPS 簽章與權限防護、實際 Actions IPF 驗證、遠端 D1 競爭兌換均已有證據。仍缺真實 OAuth 憑證、最高管理者指定與限定 repo 的 GitHub 發布授權；不能把已上線 API 說成完整作者發布驗收完成。
