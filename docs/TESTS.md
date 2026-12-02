# 測試紀錄與驗收差距

日期：2026-12-02，Windows 10 x64、Python 3.10.6、cryptography 51.0.0、PyInstaller 6.22.3。

最新結果：51 項測試，50 項通過、1 項因 Windows 連結權限跳過，無失敗。詳見 `test-results.txt`，此文件不把模擬測試視為遊戲內驗收。

本機單檔 EXE 已實際啟動並自動結束，確認 frozen runtime、Tk 三個主選單與 Windows 拖放 hook 可啟用；結果見 `build-verification.json`。此啟動測試不等於人工拖放或視覺驗收。

## 已執行

- 開發預覽版：v0.1.0-preview.1 已公開為 prerelease，Actions run 46852672543 的 51 項測試全數通過，無跳過；已驗證下載的實際發布 EXE 雜湊及自動啟動，見 `release-verification.json`。

- GitHub：已建立獨立儲存庫並推送，Actions run 46852119318 的測試、Windows EXE 編譯及產物上傳全部通過。

- 隔離模擬遊戲：初次安裝、文字更新沿用地圖且不下載、指定元件、整體與單一元件回退、原廠備份還原。
- 覆蓋層模式：原本 dictionary.ipf 不存在時安裝；還原時移至永久備份，保留 dictionary00000；安裝失敗恢復缺省狀態；原廠來源變更後阻擋操作。
- 故障：下載失敗／hash 不符不改檔案，第二次寫入失敗全體復原，交易日誌重啟復原，遊戲中途啟動後保留可復原日誌。
- 安全：遊戲版本不符、同 EXE 不同官方 revision、多作者不相容混用、撤回元件、未知原檔、損壞備份、禁止路徑、ZIP 穿越／檔名重複、CRC、LanguageSet 與聊天設定變更。
- 伺服器：一次性授權碼競爭兌換／到期／撤銷、未授權上傳、作者只能管理自身檔案與版本、送審／核准／推薦／撤回連鎖、工具上下架、稽核紀錄。
- OAuth：state／PKCE／一次輪詢、帳號連結衝突、Discord／Google token exchange **mock 測試**，不代表真實 OAuth 帳號驗收。
- HTTP：本機真實 listener 的 health、signed catalog、未授權 upload、正式檔案下載。
- Tk：原生 UI 建立、玩家三個主選單、登入後管理頁顯示、元件預設勾選、790×600／1060×730／1280×900 元件欄位邊界與內容高度。這是程式化排版檢查，尚未做視覺截圖驗收。
- 真實資料：目前文字 IPF 7 資源驗證；原廠 dictionary00000 6 資源解密 CRC／大小全通過；270,013 ID 一致；原廠英文範例與 LanguageSet 確認。

符號連結測試在目前 Windows 未提供建立連結權限，因此跳過；程式仍實作 symlink 與 reparse point 拒絕。未將跳過列為通過。

## 尚未完成，不能宣稱驗收通過

1. 真實遊戲初次安裝、回退、移除 dictionary 覆蓋層後還原英文、聊天與玩家 ID 顯示。
2. 世界地圖屬日後範圍：管理者確認本版未製作中文地圖；日後取得真正的圖片漢化包，才做資源驗證與真實安裝／回退。
3. 真實 Google／Discord OAuth、正式 HTTPS API、持久卷部署與備份復原。
4. 正式部署後，設定固定服務公鑰的玩家正式版本發布與端到端驗收。
5. Windows EXE 人工點擊、拖放、多螢幕／不同 DPI／視覺外觀檢查；本次瀏覽器工具因無法可靠判定網址而停止，未繞過。
6. 管理器更新完整端到端發布與下載、原地自動替換。
7. XLSX 只包含本次修改的內容與分類分頁的語意驗證／生成。
8. 進階管理 JSON 表單改為完整的作者／工具 CRUD 介面、多元件匯入表單端到端人工驗收、安全審計、併發／限速／壓力測試。

## 遊戲還原最小實測步驟（需管理者實際操作）

關閉遊戲，先確保 dictionary.ipf 有安全副本，再暫時移出 ge 目錄，保留 dictionary00000.ipf 原位。啟動遊戲確認英文、中文聊天與玩家 ID 正常，然後關閉遊戲並把漢化覆蓋檔復原。此步驟尚未由本次程式在正式遊戲目錄執行；不要在遊戲執行中移動檔案。

## 0.2.0 Workers／D1 本機與部署驗證

Python 62 項：61 通過、1 因 Windows symlink 權限跳過；Workers 26 項全通過。包含 SQL 真實競爭兌換、catalog CAS、OAuth 模擬交換、GitHub 私有暫存與公開清單隔離、回報防偽／冪等、授權撤銷、避免錯誤撤回其他 release、發布提交後狀態復原，以及歷史資源規則。

正式 D1 migration 已套用；HTTPS health、Python 驗證 Worker Ed25519 清單簽章、未登入發布 401、偽造驗證回報 401 已通過，見 worker-deployment-verification.json。GitHub／OAuth mock 不代表真實作者登入與發布已驗收；後續真實 Actions 驗證結果另存。

## 遠端整合證據

真實正式文字 IPF（22,949,375 bytes）的 7 資源已經 GitHub Actions 驗證成功，HMAC 回報寫入遠端 D1，見 worker-actions-integration.json。此測試由部署操作人員建立私有 QA 暫存，不代表作者上傳 API／OAuth 已驗收；未產生玩家版本，暫存 draft 已刪除。

已以兩個兩分鐘內失效、無管理權限的拋棄式工作階段，透過真實 HTTPS 同時兌換一個碼，結果一個 200、一個 400，只建立一份 grant；測試 sessions/grants/invite 已清除，未建立 OAuth 身分或管理者，見 d1-redemption-integration.json。

雲端 Windows CI run 46869566241 已通過，含 62 項 Python 與 26 項 Workers 測試，並完成 EXE 編譯。發布者真實登入、GitHub App 自動上傳／整體發布與正式遊戲實測仍待外部帳號設定後驗收。


## 0.3.2最新結果（2026-12-03，優先於早期未完成清單）
詳見STATUS.md：Windows CI96 Python＋37 Workers全部通過；玩家正式清單下載安裝/原文還原、真實兩平台owner綁定、DPAPI30天、App上傳/發布/撤回、獲允許的短期非admin權限與工具上下架fixture、公開來源0.3.1→0.3.2更新/重啟與備份均通過。QA已撤回、fixture資料已清除。真人中英文/聊天/ID已確認；第二真人OAuth及所有DPI人工/大規模壓力未做，不能把fixture混成真人。
