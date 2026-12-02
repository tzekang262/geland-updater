# GEland 漢化管理器開發交接

## 使用者目標

正式 Windows 免安裝 EXE，免登入玩家安裝／回退／原廠還原；獨立元件版本、多作者 OAuth 授權、管理者發布與工具管理、安全後端、GitHub Actions。保持市場網站不變。完整需求請保留原對話，本 repo 的 SPEC／ADMIN／TESTS 記錄目前實作與差距。

## 工作目錄與外部資料

原始碼：`D:\GPT\漢化`。
遊戲：`D:\Steam D\steamapps\common\Granado Espada For SEA`。
漢化來源：`C:\Users\KANG\Desktop\漢化`（只讀，本次未更動）。

目前正式漢化名稱 `20261202GEland1`，兩份 IPF 相同。遊戲 ge/dictionary00000.ipf 已經 6/6 資源 CRC 驗證，來源 XML／LanguageSet 與譯本相同，270,013 個文字 ID 全對應。原廠文字無 CJK，譯本 255,689 筆含 CJK。

使用者指出通常 dictionary.ipf 與 dictionary00000.ipf 同時存在，移除前者、保留後者可還原。已實作 remove-overlay 還原模型與故障復原測試，但正式候選 build 的 restore_approved 仍為 false，需實機驗收。不要把解密研究 ZIP 裝入遊戲，也不要改動 dictionary00000.ipf。

## 已建立

核心、桌面、SQLite 後端、OAuth/PKCE、作者授權、送審與發布、工具管理、原生文字 IPF 規則、交易日誌、自動測試、Docker 與 GitHub 工作流程。EXE 本機產物位於 dist，是否最新以 test-results 與 SHA256SUMS 為準。

`client-config.json` 尚未配置正式 API／公鑰，故 EXE 不能線上安裝。此為刻意阻擋，不是網路錯誤。初始 server registry 使用已檢閱的文字 profile；管理者確認本版沒有製作中文地圖（它需要改圖片），map.publish_enabled=false。勿把模擬用 DEFAULT_COMPONENTS 驗證規則當成真實遊戲規則。

## GitHub 與外部設定

已透過官方 GitHub CLI 2.106.0 裝置授權完成 tzekang262 身分確認，建立 https://github.com/tzekang262/geland-updater 並推送 main。首次 Actions run 46852119318 全部通過。已發布 v0.1.0-preview.1 開發預覽版，發布 run 46852672543 的 51 項測試全部通過；實際 Release EXE 已下載驗 hash 及啟動。市場專案未修改。

GitHub CLI 可攜版位於 runtime/tools/gh.exe，GH_CONFIG_DIR 指向 runtime/github-cli；這些內容不入 Git，也不能上傳憑證。不要輸出 gh token 或 hosts.yml 內容。

瀏覽器工具仍有 kernel setup refresh 啟動錯誤，但 GitHub 已可透過 CLI 處理。尚缺容器主機、HTTPS 網域、Discord/Google OAuth 設定與正式遊戲實測。

## 下一步

1. 確認開發預覽 Releases 產物與最新文件；GitHub 首次測試／EXE 編譯已通過。
2. 完成官方字典覆蓋層還原遊戲實測，才核准候選 build。遊戲若仍執行中，只能讀取。
3. 本版只發布文字，**不要再把地圖當成目前缺少的製作工作**。日後管理者提供實際中文地圖圖片版，再實作對應資源驗證及獨立發布。
4. 建立正式持久卷／TLS／反向代理限速部署；在外部帳號完成 OAuth 應用設定與 provider:subject 管理者綁定。
5. 用真實後端發布 20261202GEland1，設定推薦，重新建置一次含固定正式公鑰的 EXE，再完成端到端驗收。
6. 補齊 TESTS.md 的未完成項目；特別是 EXE 人工拖放／DPI、進階管理表單、XLSX 差異生成與原地自動更新。

## 注意

runtime 內有研究解密副本與報告，不入 Git。只公開 docs/samples 內的雜湊／規則／統計。不要提交私鑰、.env、SQLite、原廠或漢化 IPF／解密 XML；正式檔案應走已授權發布來源。

## 地圖後續研究線索

原廠與目前遊戲 ui00041.ipf 都有 196 個相同 raw-name 資源，僅一筆 XML CRC 不同（原廠 72e45c1c、目前 a42b3fe4，現有大小 707 bytes）。以使用者提供的已審閱解密工具，在記憶體驗證這兩筆資源，大小與 CRC 均通過。尚未驗證所有 196 筆，也未建立正式資源規則，故程式仍阻擋加密地圖；不要把此研究線索說成地圖功能已完成。

## 2026-12-02 管理者最新澄清

中文地圖是修改圖片中的英文，本版沒有製作。兩份 UI 樣本唯一 XML 差異已確認只是 VersionInfo 的版本號（42.16.04 與 42.40.97），不是地圖中文化。現已用伺服器 publish_enabled 狀態與玩家端未提供狀態阻擋誤發布，保留日後元件擴充。

## 最新架構方向：停用 Railway 路線

管理者要求優先沿用既有 D1 與 GitHub。已確認既有 Cloudflare 登入及 D1 清單可讀。正式後端改以 Workers + 專用 D1 + GitHub Releases/Actions；不部署 Railway。完整分工與移植注意事項見 ARCHITECTURE-CLOUDFLARE.md。目前仍是架構決策，Workers API 尚未移植完成。
