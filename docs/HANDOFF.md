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
5. 管理器更新現已支援獨立助手、原子替換、啟動確認與失敗還原（見 self-update-verification.json）；進階 JSON 管理表單、DPI／視覺／拖放人工驗收、XLSX 修改明細語意驗證與過期 draft 清理仍未完成。

## 最新整合結果

真正的 IPF 驗證已成功：run 46869721555，7 個資源全部通過，回報已寫入 D1；operator QA draft 已清除，沒有玩家發布。真實 D1 競爭兌換通過，臨時 sessions/grants 已清除。證據見 worker-actions-integration.json 與 d1-redemption-integration.json。最新 CI run 46869566241 成功（62 Python + 26 Workers），EXE 已編譯。

管理者回覆不清楚是否有 OAuth 設定，已先引導至 Discord Developer Portal 建立 GEland 漢化管理器應用；勿假定已建立或已拿到 Secret。帳號持有人仍須完成必要 OAuth 與限定 repo 的 GitHub 發布授權。不要重做 Railway。

## 0.2.0 預覽交付

v0.2.0-preview.1 已發布，run 46871279500 通過 62 Python + 26 Workers 測試；實際下載的 EXE 已驗 SHA-256 及 frozen 啟動，確認 production_api_configured=true。本機 EXE 位於 dist/v0.2.0-preview.1/GElandManager.exe。證據見 release-0.2-verification.json。

已在 runtime/production 準備 discord-input.json 與 google-input.json 空白本機設定檔，未填任何 Secret。管理者正在被引導先建立 Discord 應用，未宣稱 OAuth 已設定。


## 2026-12-02 desktop layout revision (local review)
User approved scroll icon; requested replacement of native boxed tabs. Flat text navigation now selects the existing authorized notebook pages; readonly combo colors explicitly mapped; path and author/release grouped; notes have bounded height. Minimum window is 790x790 to keep all controls visible. 62 Python tests: 61 passed, one skipped. Local build: dist/ui-refresh-2/GElandManager.exe. Actual appearance still awaiting visual review; not published as a formal release. Assets are bundled by CI and local spec.


## Discord callback production fix (2026-12-02)
Real callbacks failed before identity insertion. Controlled invalid-code callbacks reproduced HTTP 500; safe audit located TypeError at token_request. Worker compatibility_date 2026-12-02 requires explicit fetch_redirect_error flag for redirect:error (Cloudflare official fetch documentation). Enabled flag and deployed version 6e932072-c56b-45dd-9e3f-cd5a6a335da2. Same live controlled callback now gives expected HTTP 400 provider rejection, not 500; 11 security tests pass. No real authorization code reused; no secrets logged. Actual successful Discord sign-in still requires owner retry from desktop.


## Login page and owner setup (2026-12-02)
Owner supplied their independently verified OAuth account code after successful Discord login. Operator helper looked up D1 identity and stored ADMIN_SUBJECTS as Worker secret; empty config var removed. Owner needs desktop logout/login to refresh UI role. OAuth callback now serves self-contained branded Traditional Chinese HTML (success, cancellation, failure), approved embedded scroll icon, responsive layout, no external requests, no-store/no-referrer/CSP, escaped error messages. Added 2 integration tests checking session polling unchanged and no OAuth secrets reflected; all 28 Worker tests pass. Live cancellation HTML status400 verified. Real success HTML uses same tested renderer; visual review pending. GitHub publisher credential and game validation remain pending.


## Auth controls revision (2026-12-02)
Desktop has explicit signed-out/pending/signed-in role status. Provider availability comes from live /health on refresh; disabled providers labelled unavailable. Logout/link/redeem require signed-in idle state; login requires signed-out state; cancel enabled only for pending login/link. Cancellation checked before opening browser, after poll and before accepting result; a late received session is revoked and existing linked account is preserved. Three new state tests added. Python: 65 tests, 64 passed, one skipped; Tk ThemeChanged teardown warnings observed in repeated test roots. Built local dist/ui-refresh-5/GElandManager.exe; real-user browser cancellation still awaits manual exercise.


## 一鍵本體更新完成（2026-12-02）
- 可信清單自動顯示頂部新版提醒；點擊後下載、驗證、保存設定、關閉原視窗、替換與重啟。
- 新增 geland/updater.py。獨立複製的助手再次驗證清單簽章、期限、最低序號、版本、PE x64、檔案大小及 SHA-256；確認原程序路徑並等待退出。
- 同目錄先保存並驗證舊版備份，再原子替換，避免更新時原檔暫時不存在。使用 PyInstaller 獨立程序環境，避免新程序依賴原版暫存目錄。
- 新版 Tk 啟動後驗證內建版本與 EXE 雜湊，回報啟動成功；60 秒未成功則停止該更新程序樹、還原並重啟經驗證的舊版。寫入權限不足不會自動要求系統管理員權限。
- 保留 .previous-<transaction>.exe 備份。更新結果在資料目錄 updates/result.json，舊版恢復後可顯示失敗原因；原始碼執行模式不提供 EXE 原位更新。
- 實測：隔離 Windows EXE 成功更新並啟動新版 Tk；新版內建版本與清單不符時還原舊檔並自動重啟舊版。76 Python 測試：75 通過、1 跳過。重複 Tk 測試根視窗仍有 ThemeChanged 清理警告。
- 可重現：python scripts/check_self_update_windows.py（需要 Windows 與 requirements-build.txt；拋棄式測試信任與檔案僅在 runtime/selfupdate-e2e，不使用正式金鑰、不接觸遊戲）。
- 本機交付 dist/ui-refresh-8/GElandManager.exe。正式 catalog 尚無 manager_update，且正式 GitHub 發布授權仍待設定，因此未測試正式公開版本的本體更新全流程，也未宣告正式更新已發布。


## Google linked; short-window clipping fixed (2026-12-02)
Official Google Web JSON imported via safe importer and Worker secrets configured. Live /health includes discord and google; Google authorize URL, official callback, scope openid profile, PKCE S256 verified. After owner completed binding, read-only D1 query confirmed both provider identities belong to the same existing owner UID (no email matching or extra admin identity grant). Desktop now caps initial size to screen, permits 540px minimum height where available, reserves bottom status before expandable content, wraps status text, and uses scrollable primary pages with responsive paragraph wrapping. Ten native UI tests passed including 540/600/760px footer visibility and reaching last settings paragraph. Local delivery dist/ui-refresh-9/GElandManager.exe. GitHub publishing credentials and actual game install tests remain pending.


## 最新指示與 0.3.0 交付（2026-12-02；以下優先於歷史記錄）
使用者明確改為「發布只要 dictionary.ipf 或本次取代的元件，不用整合包與明細；其他管理較少用」，並明確選擇「記住登入 30 天」。已取消正式 GEland 發布必填 XLSX；日常 EXE 不會上傳備存、ZIP 或明細。舊 ZIP 匯入相容性保留，只辨識安裝 IPF。
發布頁自動帶入日期流水版本、相容的沿用版本與遊戲版本；未知本機指紋不會自動指定不相容版本。主頁只留選檔、版本、備註與發布；技術欄位藏在進階設定，歷史與授權等藏在其他管理。修正全域 Notebook 樣式造成內部管理分頁不見的問題。新增管理中心表單：工具新增/編輯/排序/上下架、作者有效期與權限/撤銷、已審查元件規則與本體 EXE 發布；JSON 僅保留進階用途。
登入以 Windows 使用者綁定 DPAPI 儲存於 LocalAppData 下的 session-<deployment hash>.dpapi，沒有明文 token；改 server session 30 天。每次啟動/重新整理會透過 /me 重查身分與授權，401 清除儲存，權限撤銷隱藏管理頁，登出要求遠端撤銷並清除本機；無法連線時明確說明遠端尚未撤銷。使用者第一次換到此版須登入一次，新登入才能取得 30 天期限；舊 8 小時 session 不會被偷改期限。此改動先被自動審核攔下，取得使用者明確 30 天回覆後才實作與部署，Worker version 92575e35-d4b1-43c4-b558-b6775d0f73bb。
今日 dictionary.ipf 與 dictionary_20261202GEland1.ipf 一致，SHA-256 669374097ded62798614ddce003654ac213aaf0d078cf54af205df43975dadcc，22,949,375 bytes，7 資源通過。既有 ZIP 三檔全部與當日來源一致，但依新指示不作日常發布產物。XLSX 唯讀檢查：4 分頁共 984 筆，修正後文字全部與字典相符，無重複/未修改列；未取得緊接上版基準，不能宣稱全量 diff 完整驗證。原檔與試算表均未改。
真實 IPF 獨立複本 9 項安裝/更新/回退/故障復原通過（real-ipf-copy-acceptance.json）。使用者正常關閉遊戲後，實際遊戲目錄也完成 6 項檔案驗收，字典與管理目錄已恢復驗收前原狀，原廠指紋不變（game-directory-file-acceptance.json）。本機驗收的 restore_approved 僅用於受控檔案測試，沒有上傳到正式 catalog；遊戲內英文、中文聊天、玩家 ID 人工顯示驗收仍待使用者回覆，不能逕將 restore_approved 設 true。
0.3.0 本機 EXE dist/v0.3.0/GElandManager.exe 已 frozen 啟動。Python 91：90 通過、1 symlink 跳過；Workers 31 全過。重複測試根視窗仍會有 Tk ThemeChanged 清理警告，測試不失敗。證據 release-0.3-verification.json。
待必要帳號操作：scripts/setup_publisher_app.py 已啟動一次性 loopback 服務，URL 與 expiry 在 runtime/production/github-app-setup/setup.json（不是公開憑證）；使用者需在官方 GitHub 建立 App 並 Only select repositories 僅選 geland-updater。服務僅申請 Contents/Actions write + Metadata read，拒絕其他儲存庫與額外權限；不使用 CLI OAuth Token 作 Worker 密鑰。成功後產生 runtime/production/github-app-input.json，再用 configure_worker_secrets.py 安全部署。尚未收到回呼，不能宣稱已授權或已上架。
電腦控制工具仍因 Windows sandbox helper setup refresh 失敗；不要反覆要求重啟或繞過原生工具安全限制。尚待：GitHub App 真實上傳/發布、正式本體更新清單、正式遊戲畫面/聊天/ID 驗收；必要時需新版本登入後用 DPAPI 合法會話執行管理 API，勿偽造管理者身份。


## 2026-12-03 原文驗收與 0.3.1 更新修正
帳號持有人已確認今日漢化的中文介面/中文聊天/玩家 ID 正常；正常退出後暫移 dictionary.ipf，持有人再次確認英文介面、中文聊天及玩家 ID 正常且退出。已驗證全部原廠指紋不變，恢復今天的 dictionary.ipf；state 在 runtime/english-restore-acceptance/state.json 為 restored。核准遊戲版本 SEA-284270-20261202（docs/samples/game-build-approved.json），透過受信任部署 CAS 與 operator-deployment 稽核加入專用 D1，catalog sequence=2；無偽造作者或管理者 session。
0.3.0 雲端 run46905931945 全通過，實際下載 frozen EXE 驗證版本0.3.0、公鑰服務及 SHA-256 8e4c312e89f39c29d4630367d8d9746082986bdc2c238300b33b752347e2a7b0。以既有授權 CLI 初次發布 manager-0.3.0 預覽 release，並在 CI commit/asset digest/發布者核對後 pin 到可信清單 sequence=3（scripts/configure_manager_release.py；仍不把 CLI Token 交給 Worker）。實際公開來源下載驗證成功。但由 0.2.0 helper 啟動的測試抓到 parent已退出且 Popen仍持有handle時 QueryFullProcessImageNameW 失敗；未替換舊檔。已修正 wait_parent 先檢查程序已結束，並處理查詢前後退出競爭，新增 Windows 真實 retained-handle 回歸測試。版本升0.3.1，需完成新雲端編譯/發布/pin與公開來源完整更新重測，不可把失敗的首次0.3.0嘗試宣稱成功。
Workers 已補過期私有 staging 清理，僅刪除與job UUID標籤完全一致且draft=true的release；保護公開、不同標籤與仍在publishing的來源，保留hash和稽核，過期待審失敗後才清理。新增4項測試，Workers35項全通過，部署version f3029a1e-6af4-45e2-8ceb-d93cf7c70064。尚無發布App授權，清理正式GitHub檔案尚未實測。
GitHub App 一次性設定服務先前逾期，已重新啟動；最新URL與expiry以 runtime/production/github-app-setup/setup.json 為準（不要沿用聊天舊URL）。尚未收到回呼，仍是唯一發布權限阻礙。使用者須完成官方建立/安裝，僅geland-updater，之後代理安全部署App key，再進行真實作者上傳/正式發布驗收。今日IPF仍未上架到玩家清單。


## 2026-12-03 首版已上架、正式本體更新與實際舊客戶端修復
已用受信任部署身分初次發布 translation-20261202GEland1，只含 dictionary.ipf，核對真實已驗證作者UID、既有Actions相同SHA驗證、兩種語言遊戲實測、GitHub asset digest後，透過CAS+operator稽核加入推薦清單（scripts/configure_initial_translation.py）。不是繞過或假裝日常作者上傳API已通過；原始用戶指示為完成全部並發布今日單檔。正式簽章清單 sequence4真實下載、實際遊戲目錄restore/install通過，source不變、immutable原廠備份正確；見public-game-installation-verification.json。
0.3.1 run46922552595 成功；公開EXE SHA256 36d78d3e278bfbe6743ce823c2617ab33b99eef620610ebf3e5bc3cb54da83b3，實際下載/PE/frozen版本驗證後發布manager-0.3.1並更新簽章清單sequence5。舊0.2.0 ui-refresh-9副本到公開0.3.1的真實更新/啟動確認與備份通過（public-self-update-verification.json）；先前保留handle邊界已以原生單元測試修正。
但使用者真實ui-refresh-9再次失敗；讀取其LocalAppData更新紀錄證實仍使用未修正舊助手，報無法辨識原程序路徑。已在相同真實路徑核對舊hash和正式簽章0.3.1，以受信任操作修復原EXE並啟動，收到新版frozen Tk ack，舊檔備份保留（user-update-repair-verification.json）。不能宣稱所有舊helper會自動修復自己。
因此0.3.2改為：stage下載驗證後複製新candidate作為助手（不是沿用舊程式助手）；plan含helper_mode=candidate和current_version。新助手重新驗簽、最小序號、內建版本、candidate hash與自身hash，再確認原程序身分，才寫helper-ready。舊視窗等到ready才關閉；助手退出/逾時則舊視窗保留並顯示原因。仍接受由真正舊客戶端產生的legacy plan。已新增錯誤parent不得ready、助手啟動失敗不得關閉舊視窗的測試。94 Python測試：93過、1skip；重跑可重現Windows fixture的成功更新及啟動失敗還原均過。需完成0.3.2雲端編譯與發布/pin。
GitHub App已完成真實建立與安裝；第一次其實選All repositories，已拒絕部署，使用者改為selected後，App API/installation token實際repository清單驗證只有geland-updater，permissions只contents/actions write+metadata read。App三個secret已安全部署，/health publishing_configured=true。不使用CLI OAuth Token作Worker secret。runtime/production/github-app-input.json與pending-app.json含private key，絕不可提交/輸出。
目前尚未找到真正owner的DPAPI登入（check_live_owner_publication.py --status回false）；需要使用者在已啟動0.3.1登入一次並勾記住，再可由代理合法解密其會話、/me核對實際owneradmin、測試真實上傳/Actions發布/撤回。腳本scripts/check_live_owner_publication.py已備妥：使用正式相同IPF產生明確QA版，完成後立即撤回，維持推薦20261202GEland1不變。未取得真實登入前禁止捏造管理session或宣稱每日發布API已驗收。此腳本與初始部署腳本目前仍待加入Git。


## 2026-12-03 真實日常發布與記住登入驗收完成
使用者已在實際修復後的0.3.1登入並顯示最高管理者；CLI從相同Windows使用者的DPAPI檔合法恢復真實token，/me確認既有owneradmin。已跨程序驗證磁碟不是明文、伺服器實際session剩餘超29天（remembered-login-verification.json），沒有讀取或捏造其他身分。
真實App上傳最初在建立job前500；已修正GitHub fetch adapter不把原生fetch綁定到client物件，拆開token取得與repository_request，加入只含固定stage/type/status的診斷（不含原始exception message、JWT或私鑰）。部署92f7111c-986e-4730-862c-798e91ebde5d後真實上傳成功。驗收qa-publish-1796229235：upload757ec04a-2180-4293-a8af-f3b8a653fa57、publication1adf500d-c37e-4df0-9c08-0b19d6d057f0，Actions驗證run46926691590成功，狀態validating→publishing→published；完成後真實/release withdraw，cat該版withdrawn=true、推薦20261202GEland1不變、GitHub release以ID查驗draft=true且只有dictionary.ipf。見live-owner-publication-verification.json。publications.status仍published代表workflow交付完成；實際撤回生命週期由cat.release.withdrawn控制，並非撤回失敗。QA release by-tag API404，直接按ID可查私有draft。
已修正手動漢化辨識排除withdrawn且同hash的QA版本，避免影響辨識正式版；新增core測試。加強原廠保護：不允許IES/font/shared/xml帶數字IPF、dictionary00000或日期備存作為任何新元件安裝目標（admin_approved也不例外），前後端均有測試。
目前Python96項：95過、1skip；Workers37項（前版36全過，新增保護測試也已過）；0.3.2正式待最新源碼雲端編譯後發布/pin，不可使用舊83c5677 artifact冒充這次core安全修正。Native新助手/ready握手與失敗保留舊視窗已經獨立Windows EXE成功與故障還原測試通過，code除新core辨識/目標拒絕外未再變更。GitHub/Google/Discord/玩家真實安裝/還原/owner日常發布都已接通；第二名獨立真人作者、人工多DPI/拖放與高併發壓力仍沒有完整人工驗收，不能宣稱全數遊戲/所有實機條件都測過。


0.3.2最後候選：新增withdrawn同hash版本辨識修正及原廠編號檔保護後，Python96（95過/1skip）、Workers37全通過。真實QA已確認GitHub release為draft，cat.withdrawn=true，workflow delivery status=published仍屬正常。後續發布0.3.2必須使用這次最新commit的CI artifact；不要沿用83c5677的舊3.2 artifact。
