# 專案資料夾

- `GEland 漢化管理器.exe`：日常使用的唯一固定入口；桌面捷徑指向這裡，更新保留同一位置。
- `geland/`、`main.py`：管理器原始碼。
- `cloudflare/`：Workers、D1 後端、部署設定及後端測試。
- `assets/`：圖示及介面素材。
- `scripts/`：可重複執行的建置、部署與驗收工具。
- `tests/`：管理器測試。
- `docs/`：交接、部署、操作說明及正式驗收紀錄。
- `dist/cloud-v0.5.4/`：目前正式發布的 EXE、免安裝 ZIP 與 SHA256SUMS；歷史發布包可從 GitHub Releases 取得。
- `packages/`：既有正式漢化整合原始包，保留作為來源資料。
- `runtime/production/`：本機發布授權與服務設定，含敏感資料，不上傳 GitHub。
- `runtime/github-cli/`、`runtime/tools/`：已授權的 GitHub CLI 設定與執行工具。
- `runtime/original-inspection/`：原廠樣本及檔案分析來源。
- `runtime/smoke-cloud-v0.5.4.json`：目前 EXE 啟動驗證結果。
- `.venv/`：開發環境；`.github/`：自動測試與編譯；`.codex-attachments/`：對話附件，由應用程式管理。

2026-12-03 清除 2,420,414,522 bytes（約 2.25 GiB）：舊 build/dist、測試遊戲目錄、自我更新測試副本、舊 Railway CLI、一次性修改腳本、過期 log、Python 快取及已使用的部署暫存 SQL。沒有另建封存資料夾。

玩家的更新備份及登入位於 Windows LocalAppData/GElandManager，與此專案分開；遊戲原廠備份也不在本次整理範圍。完整清理清單見 project-cleanup-20261203.json。

- `installer/`：安裝程式腳本、釘選版本及官方繁體中文語系。
- `dist/installer-0.5.4/`：已驗收安裝檔與雜湊及測試結果。
