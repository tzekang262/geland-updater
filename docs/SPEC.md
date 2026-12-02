# 開發規格與安全邊界

## 架構

桌面為 Python／Tk／ttk，PyInstaller 輸出 Windows x64 單檔 EXE。正式 API 已移植為 Cloudflare Workers，資料存專用 D1，檔案存 GitHub Releases，完整解壓驗證交給 Actions。舊 Python HTTP／SQLite 服務保留測試參考。一般玩家只讀取公開簽章清單與已發布檔案；作者管理走 Bearer API，不需要 GitHub 操作。

檔案：`geland/core.py` 安裝與信任驗證、`ipf.py` GE 原生編碼資源驗證、`service.py` 權限與資料、`server.py` HTTP／OAuth 路由、`client.py` HTTPS 用戶端、`desktop.py` 桌面介面。

## 模型

`components` 以 ID 指定名稱、唯一目標 IPF 與資源驗證規則。既有元件規則不可任意變更；新增元件需管理者核准。禁止 IES、font、shared、xml 等原廠語系元件及 EXE 目標。

`versions` 每筆為一個作者發布的一個元件，含版本 ID、作者 UID／名稱、SHA-256、大小、適用 build、明確相容群組、備註與下架狀態。

`releases.components` 是不可變的明確元件版本對照。發布時從指定 base 沿用未更新元件，檢查群組與所有適用 build；不自動猜測其他作者最新版本。沿用檔案不重新上傳或下載。玩家可以覆寫各元件版本，但所有保留／更新元件一起檢查相容性。

`game_builds` 以原廠 EXE 加上只讀補丁檔及 revision 指紋識別。不能僅依 EXE 推定所有補丁相容。原廠備份依 build 隔離，不因後續更新覆寫。

## 原廠還原模式

一般元件：從對應 build 的可信原廠備份還原。

文字覆蓋層：build 的 `original_sources.text` 設定 `path=ge/dictionary00000.ipf`、`mode=remove-overlay`。只有 `restore_approved=true` 才啟用。先驗證原廠來源雜湊，將已知來源的 dictionary.ipf 原子移到 `.geland-manager/removed-overlays/<build>/`；原廠 dictionary00000.ipf 保持不動。安裝前原本沒有覆蓋檔也會記錄這個狀態，失敗後恢復缺省狀態。

已存在的漢化僅在 SHA-256 唯一對應可信版本時自動辨識，無法確定來源則阻擋，不把漢化誤存成原廠備份。交易復原只使用登錄元件 ID，不能從日誌提供任意目標路徑。

## IPF 與正式封包

正式文字 ZIP 恰含 `dictionary.ipf`、`dictionary_<版本>.ipf`、`<版本>_本次修改明細.xlsx`。兩份 IPF 完全一致，管理器只提取安裝用 IPF；XLSX 留作發布附件。

外層 ZIP 驗證路徑穿越、大小、檔名重複、符號連結、CRC。GE IPF 資源名稱有特殊編碼，依已檢閱 raw name hex 對照；內層名稱永遠不解出至檔案系統。文字檔逐資源驗證 CRC、不可變的語系／聊天設定、LanguageSet、XML 結構與 ID 集合。

管理器能檢查 XLSX 的封裝結構，**無法自行證明工作表只含當次真正修改內容或分類正確**，需發布來源工作流程驗證；目前未實作自動產生當次差異 XLSX。

加密地圖目前阻擋；解密工具只用於本機原廠樣本研究，不會把內部解密狀態或研究 ZIP 當成可安裝版本。

## 信任與權限

Ed25519 公鑰內建至 EXE，伺服器私鑰僅在持久卷；簽章清單有效一小時，玩家記錄最高序號，阻擋過期／回滾清單。版本撤回時，沿用其問題元件的整體發布一起下架，清除失效推薦。

OAuth 透過固定 provider token/userinfo 端點取得 subject。state 與 PKCE 單次使用，桌面登入使用獨立 verifier 保護輪詢；連結另一 provider 需已登入原帳號及第二次獨立登入。Bearer token 僅記憶體保存，伺服器只存雜湊，有效八小時。管理者由環境變數 provider:subject 指定。

每次上傳／發布／改備註／撤回／管理設定都即時從伺服器驗證權限，過期或撤銷授權立即生效。授權碼為伺服器安全亂數，單次兌換使用 SQLite 寫鎖避免競爭。

## 尚需補足

正式上線前仍需：反向代理的速率與連線限制、持久卷備份及私鑰復原演練、真實 OAuth 與遊戲驗收、加密地圖內容驗證、進階管理表單、原地自動更新與更完整的視覺／DPI／拖放測試。此次未執行外部安全審計或壓力測試。

## Workers 增補

元件版本以 validation_policy_id 參照簽章清單 policies 中不可變的資源規則；規則按 SHA-256 去重，避免每一版重複存整份規則。管理者可更新未來規則，但不能改變既有安裝目標。歷史回退仍依當時規則驗證。

上傳宣告的 SHA-256 只作為未驗證工作索引，必須等 Actions 重算並驗證通過；伺服器不信任作者自稱已驗證。內部回報 HMAC 涵蓋方法、路徑、時間、nonce 與 canonical JSON 雜湊，另檢查 job、commit、asset 與 policy，重送僅冪等處理。


## 2026-12-02 最新確認（覆蓋早期相反規格）
- 日常發布僅含本次更新的 dictionary.ipf 或已授權元件；XLSX、日期備存、整合 ZIP 不再必填或自動發布，既有整合 ZIP 只保留匯入相容性。
- 自動填入發布版本、沿用與相容資訊；一般發布畫面保持精簡，進階與其他管理預設收起。
- 使用者明確選擇記住登入 30 天：Windows 使用者 DPAPI 加密、伺服器只存 token hash、啟動重查權限、過期/登出清除、權限撤銷立即由伺服器攔截。玩家仍免登入。
