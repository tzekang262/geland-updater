# GEland 漢化管理器

Windows 免安裝繁體中文管理器、Cloudflare Workers／D1 作者授權後端，以及 GitHub Actions 自動驗證與發布。市場網站未修改。

**目前為 0.2.0 開發版，尚未通過正式遊戲驗收。** Workers／D1 已實際部署，清單簽章與未授權攔截已實測；Discord／Google OAuth 應用憑證、管理者指定及限定儲存庫的 GitHub 發布授權仍待帳號持有人設定。未完成設定的入口會拒絕操作。

- API：[服務狀態](https://geland-updater-api.tzekang262.workers.dev/health)
- 原始碼：[geland-updater](https://github.com/tzekang262/geland-updater)
- 下載：[開發預覽版](https://github.com/tzekang262/geland-updater/releases)（以版本說明為準）

## 正式架構

- Windows EXE：遊戲指紋、下載／簽章／SHA-256、相容性、備份、交易安裝與回退。
- Workers：登入、權限、授權碼、發布狀態、推薦／撤回、工具清單與簽章。
- 專用 D1：帳號、權限、工作狀態、元件／發布資料與稽核。
- GitHub draft Releases：未驗證的私有暫存檔。
- GitHub Actions：完整 IPF／CRC／XML／ID／語系驗證，成功且授權仍有效才發布。
- GitHub Releases：正式 IPF、三檔整合 ZIP、XLSX 與 EXE。

不需要 Railway；先前只做過登入與查詢，未在 Railway 建立服務或購買方案。舊 Python／SQLite 後端保留作參考測試，不是正式部署路線。

## 本版範圍

本版僅有文字漢化 `20261202GEland1`。中文地圖是圖片資源的後續製作項目，尚未提供；上傳、發布、安裝皆有阻擋。未勾選元件會保留。

已驗證真實漢化 IPF 的 7 個資源、原廠 dictionary00000 的 6 個資源，以及 270,013 個文字 ID 對應。移除 dictionary 覆蓋層、保留 dictionary00000 的還原模型已有故障復原測試，但遊戲內英文／聊天／玩家 ID 仍需實機驗收。研究解密 ZIP 不可安裝。

各元件版本固定引用當次已驗證的資源規則，日後新增資源規則不會破壞舊版回退。Workers 不解壓大型 IPF；完整驗證由 Actions 執行。

## 開發與測試

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test cloudflare/test/*.test.js
.\.venv\Scripts\python.exe main.py
```

Node 測試需 Node 24，使用真實 SQLite 語義的 D1 adapter 與隔離的 GitHub／OAuth mock。實際遠端測試另列於 docs，不把 mock 視為真實登入。

EXE 建置：

```powershell
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name GElandManager --add-data "client-config.json;." main.py
.\.venv\Scripts\python.exe scripts/hash_build.py
```

`client-config.json` 已固定正式 API 與公開 Ed25519 公鑰，無任何 Secret。一般玩家免登入。

## 文件

- [部署與服務狀態](docs/DEPLOY.md)
- [必要的一次性帳號設定](docs/ACCOUNT-SETUP.md)
- [管理者操作](docs/ADMIN.md)
- [架構與信任分工](docs/ARCHITECTURE-CLOUDFLARE.md)
- [規格](docs/SPEC.md)
- [測試與未完成驗收](docs/TESTS.md)
- [開發交接](docs/HANDOFF.md)

## 自動化

CI 測試 Python、Workers／D1，並自動編譯 Windows EXE。v* 標籤產生開發 prerelease；驗證工作與正式漢化發布則使用 validate-upload.yml、publish-translation.yml。回報使用獨立 HMAC secret，綁定工作 ID、nonce、commit、檔案與資源規則；重送只做冪等處理，不能重複發布。

目前管理器更新仍需關閉舊版後啟動下載的新 EXE，未完成原地自動替換；進階管理使用 JSON 編輯器；XLSX 僅驗證結構，未自動證明每一列只屬於本次修改。


本體更新支援：可信版本清單提示新版後，點擊即可下載驗證、關閉原程式、替換並重新啟動。更新助手保留舊版 EXE，新版啟動失敗會還原並重啟舊版。需 EXE 所在資料夾有寫入權限；原始碼模式不會自動替換。正式公開更新須先完成發布授權並發布 manager_update。驗證紀錄見 docs/self-update-verification.json。


### 0.3.0 發布操作調整
選擇 dictionary.ipf 或本次更新元件，填備註後發布；版本與相容資訊自動帶入，進階管理預設收起。不再要求 ZIP、備存檔或 XLSX。可勾記住登入：以 Windows 使用者 DPAPI 加密，最長 30 天，啟動重新驗證權限；第一次使用新版仍需登入一次。0.3.0 驗證與未完成項目見 docs/release-0.3-verification.json 和 docs/HANDOFF.md 最新節。
