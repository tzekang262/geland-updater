# GEland 漢化管理器

Windows 免安裝桌面程式、獨立元件版本管理與作者授權發布後端。介面為繁體中文，配色參考既有 [GEland 市場網站](https://tzekang262.github.io/geland-market/)。本專案未修改市場網站。

**目前原始碼為 0.1.1 開發版本，尚未達到正式玩家發布條件。** 已有可執行程式、API、安裝交易與自動測試；不是只有介面示意。正式服務網址、公鑰、OAuth 帳號設定及遊戲內驗收尚未完成，未配置的 EXE 會停止線上安裝。

[下載 0.1.0 開發預覽版](https://github.com/tzekang262/geland-updater/releases/tag/v0.1.0-preview.1)。GitHub Actions 的 51 項測試全部通過；正式發布的 EXE 已下載回本機通過 SHA-256 與啟動驗證。此版本尚未配置正式服務，因此不能線上安裝漢化。

## 執行與建置

需要 Python 3.10 以上，Windows 使用內建 Tk 介面。部署映像與 CI 使用 Python 3.12。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name GElandManager --add-data "client-config.json;." main.py
.\.venv\Scripts\python.exe scripts/hash_build.py
```

EXE 產物：`dist/GElandManager.exe`，校驗碼：`dist/SHA256SUMS.txt`。單檔 EXE 啟動時會由 PyInstaller 解到系統暫存目錄，不需要安裝 Python。

## 功能與實際限制

- 玩家免登入；主選單為漢化管理、其他工具、設定。授權後另顯示發布管理。
- 分別管理整體發布與元件版本；更新文字時沿用地圖；未勾選元件保留。
- 遊戲指紋由 EXE、原廠補丁檔和版本檔比對，未知版本拒絕安裝。
- 驗證 SHA-256、Ed25519 版本清單、到期時間及清單遞增序號；API 禁止重新導向。
- 驗證資源範圍、ZIP CRC、XML、文字 ID 集合、LanguageSet 及不可變的語系資源。
- 備份、暫存替換、交易日誌、寫入失敗復原、重啟後復原；遊戲執行時停止寫入。
- Discord／Google OAuth2、PKCE、一次性桌面兌換流程；帳號連結必須個別登入，不以 email 合併。
- 一次性授權碼僅存 SHA-256；作者到期／撤銷、元件範圍、送審／直接發布、備註與撤回權限由伺服器檢查。
- 發布者、雜湊、時間、授權及操作有稽核紀錄；工具清單可線上管理。
- 管理器更新使用可信簽章清單與 SHA-256 下載，現階段需關閉舊版後啟動下載的新 EXE，未實作原地自動替換。
- Windows 原生拖放已接入，但尚未經人工拖曳實測；可用檔案選擇按鈕匯入。
- 作者與工具進階管理目前使用 JSON 編輯器，日常發布有獨立表單；新增元件目前需管理者設定已檢閱的資源規則。

## 真實遊戲樣本驗證

2026-12-02 讀取管理者提供的樣本，未覆寫遊戲檔案：

- `dictionary.ipf` 與 `dictionary_20261202GEland1.ipf` 完全一致，7 個資源通過內容驗證。
- 遊戲內 `dictionary00000.ipf` 的 6 個資源解密後 CRC／大小全部正確；含 270,013 個英文文字 ID，與漢化版 ID 集合一致。
- 原廠與漢化的來源 XML 及 LanguageSet 完全一致。
- 工作區「原文」資料夾的 `dictionary.ipf` 本身含中文，不能視為原廠英文備份。
- 還原設計採保留 `dictionary00000.ipf`，將已確認的漢化 `dictionary.ipf` 移至永久備份；此遊戲載入行為仍待管理者實測，候選設定的 `restore_approved` 為 `false`。
- 管理者確認本版**未製作中文世界地圖**；地圖漢化需修改圖片資源，不是字典文字。本版僅發布文字漢化，地圖保留為日後獨立元件，目前標示尚未提供並在上傳、發布、安裝入口阻擋。不得拿原廠 ui00041.ipf 充當中文地圖。

檔案來源、雜湊與檢查結果見 [樣本報告](docs/samples/official-dictionary-verification.json)。原始遊戲檔及解密後 XML 不放入原始碼儲存庫。

## 專案文件

正式後端方向已改為沿用 Cloudflare Workers／D1 與 GitHub，見 [架構決策](docs/ARCHITECTURE-CLOUDFLARE.md)。現有 Python／SQLite 後端保留為移植參考，目前尚未完成 Workers 版。Railway 不再推進部署。

- [完整規格與模型](docs/SPEC.md)
- [部署與帳號設定](docs/DEPLOY.md)
- [管理者操作](docs/ADMIN.md)
- [測試紀錄與驗收差距](docs/TESTS.md)
- [下次開發交接](docs/HANDOFF.md)

## GitHub 自動化

`.github/workflows/ci.yml` 於 main 推送與 PR 執行測試及 Windows EXE 編譯，保留產物；`v*` 標籤建立 **prerelease**。已推送至 [geland-updater](https://github.com/tzekang262/geland-updater)，[首次 Actions](https://github.com/tzekang262/geland-updater/actions/runs/46852119318) 測試與 Windows EXE 編譯已全部通過。正式部署與遊戲驗收仍未完成，僅可發布開發預覽版本。

公開 repo variables `GELAND_API`、`GELAND_PUBLIC_KEY` 用來配置玩家信任來源；這兩個值可公開。OAuth Secret、簽章私鑰、GitHub Token 不可放進 repo、EXE 或 repo variables。
