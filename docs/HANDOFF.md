# 2026-12-03 目前正式版0.5.5：縮放卡頓已修正並交付

來源fa33c7cfe09b352e4b457020546cfd65e72813e7，Windows CI47070755125（131 Python／48 Workers），Installer CI47071210994均成功。本機 D:/GPT/漢化/GEland 漢化管理器.exe已原位置更新並重新啟動、nonce+SHA frozen ack通過，桌面指向該入口，記住的最高管理者登入有效，LocalAppData更新目錄只剩1份0.5.4回復備份。EXE SHA a1efcdd59c0b85d77792ef919e9fbafce5a67767341f502ed13fb2ccdaa7ada0。簽章catalog manager_update=0.5.5。

效能瓶頸為Tk9切片圓角背景中心只有5px，Windows需大量GDI平鋪；rounded_theme.py改背景中心256x64、面板256x256，明訂元素width/height=0避免放大按鈕，PhotoImage按列寫入，勾選框/箭頭維持原尺寸。新增layout.LayoutTask合併32ms事件；頁面、卡片與狀態欄跳過相同wraplength，收合note不排版，scrollbar固定12pxgutter避免寬度反覆變化，hero只更新coords。保留現有外觀。tests/test_resize.py含最新尺寸合併、destroy取消、50卡60次原生縮放與回呼錯誤檢查；tests/test_ui.py28項本機通過。相同1卡60次縮放，git舊碼45秒逾時、新碼4.0337秒（無callback errors）。並非手動拖曳幀率或所有電腦保證。未做CUA截圖／人工拖曳觀感檢視。

首次本機驗收腳本曾在old smoke PID已退出後，廣泛關閉固定路徑程序而誤停新版；管理器正確安全還原0.5.4。已修正operator腳本只停止helper啟動前記錄的PID，第二次更新成功。這是驗收腳本錯誤，不是正式manager_update產品流程（產品會先等helper-ready，再自行關閉舊窗）。失敗工作由正常自動維護清除，原備份完整。

安裝檔manager-0.5.5/GElandManager-Setup-0.5.5.exe，SHA34a7d0db570c693cf3e0734a8e33e9a85391e77c87aeb6676ced66290e3ccc57，19463696 bytes。installer/release.json已同步。cloudflare/src/installer-release.js釘選0.5.5，Worker部署db64f55d-438f-4d45-8b3c-3d3bfc0f1935；固定下載入口 /download/installer已完整下載驗證HTTP200與SHA。不要再分享舊0.5.4具版本網址作為最新下載。

證據docs/acceptance-0.5.5.json、fixed-entry-update-0.5.5.json、public-self-update-0.5.5-verification.json。最新 dist/cloud-v0.5.5 與 dist/installer-0.5.5保留；前版dist與本次開發暫存清除。授權/工具及遊戲檔案不動。以下為歷史紀錄。

# 2026-12-03 安裝檔及直接下載已完成

使用者反映「下載連結打不開」，已釐清不是 EXE 啟動失敗。新增繁體中文、per-user、Windows10+ x64 Inno Setup 安裝檔，主程式仍為原已簽章發布0.5.4 SHA f5b660785509f4b7bc5bc2af01ea17495d7934075251450d45ffae1af111dc7e，不重編或擅改已發布內容。安裝檔 SHA 234f97b0e037f4a3e6f9dc85d97a89d27e9bf3ffd4bc886673db76ccc951db07，19459508 bytes，GitHub manager-0.5.4 assets有Setup EXE與獨立SHA256SUMS-Setup.txt；本機 dist/installer-0.5.4保留。

.github/workflows/installer.yml 從installer/release.json釘選官方版本/SHA下載，再用Inno編譯installer/GElandManager.iss。Windows CI 47066038472，來源322cb311547c746288ed5899c7f2f5d1bb176fd9：真實安裝/開始選單及桌面捷徑/--smoke-test/正常首次開啟不重複捷徑/重裝/解除安裝/玩家資料sentinel保留均通過。中文捷徑讀取必須使用scripts/read_shortcut.py原生IShellLinkW，WSH在英文Windows會把目標中文字回傳成問號。Installer以ASCII escaped JSON註冊desktop-shortcut.json並標示已通知，避免0.5.4第一次開啟再建立捷徑。安裝完成畫面通知玩家已建立桌面捷徑。未替使用者本機重新安裝，現用D:/GPT/漢化/GEland 漢化管理器.exe與桌面入口保持原位置。

備用直接下載：https://geland-updater-api.tzekang262.workers.dev/download/installer。cloudflare/src/downloads.js 只允許固定官方repo/檔名，顯式驗證GitHub redirect白名單、size及非HTML，串流回傳attachment並cache，未傳送任何憑證。installer-release.js釘選已驗收安裝檔version/size/SHA。Node48通過。Worker e63fe372-0e18-40a8-856a-6f57e375a0e6部署；一般瀏覽器UA實測下載HTTP200、最終網址仍Cloudflare、SHA一致。Python urllib預設UA遇Cloudflare1010，不能據此判定一般瀏覽器下載失敗；未更改帳號防護設定。既有Client簽章catalog及manager_update0.5.4仍正常。

未做安裝精靈截圖審查（computer-use不可用），已做實際Windows生命週期與公開下載驗收。docs/installer-0.5.4-verification.json為結果。後續新主程式版本需同步installer/release.json、重新執行installer.yml，公開資產完成後更新installer-release.js並測試/部署Worker；不要只改下載version而不換SHA/size。

# 2026-12-03 專案資料夾已整理

依使用者要求直接刪除不需要的開發產物，回收 2,420,414,522 bytes。只保留 dist/cloud-v0.5.4，目前固定中文入口原位置未搬動、SHA未變。runtime 僅留 production（授權設定）、github-cli、tools/gh.exe、original-inspection、最新版 smoke JSON；舊一次性腳本與測試副本已刪，請不要再依舊交接內 runtime 暫存路徑找檔案。正式原始碼、tests/scripts、packages 原始漢化包及遊戲實際目錄不變。舊版二進位可從 GitHub Releases 取得；目前程式回復備份仍在 LocalAppData。docs/PROJECT_LAYOUT.md 是目錄用途，docs/project-cleanup-20261203.json 是清理清單。

# 0.5.4 已完成交接（2026-12-03）

目前正式來源提交 c23e8e94245f4cdbfee4ac16de2b7d331d97278d，Windows CI 47062848653，129 Python／43 Workers 通過。公開更新已簽章指向 manager-0.5.4/GEland.exe，SHA f5b660785509f4b7bc5bc2af01ea17495d7934075251450d45ffae1af111dc7e。本機入口 D:/GPT/漢化/GEland 漢化管理器.exe 已替換並自動重啟；原英文入口已改名，桌面原捷徑原生讀回正確指向中文入口，DPAPI 管理者登入仍有效。

使用者補充：捷徑只首次建立，更新不得指向舊版。ensure_shortcut(initial_only=True) 遇已初始化不重建；設定按鈕明確手動修復。更新保留相同 sys.executable 目標。舊版不覆寫較新註冊入口。首次通知由原生 UI 測試驗證，本機既有安裝本次未重複通知。GitHub 移除中文字資產名稱，玩家首次下載 GElandManager-0.5.4.zip，內只有中文 EXE；自動更新使用 ASCII GEland.exe，同一 SHA。scripts/package_manager_release.py 可從 CI 中文 EXE 重建 ZIP/SHA256SUMS；不要直接將中文檔名當 GitHub 資產網址。configure_manager_release.py 仍驗證固定官方 URL／CI／GitHub digest／frozen smoke。

0.5.3 雲端英文 Windows 暴露 WScript 中文 .lnk 名稱無法讀寫：用 ASCII 暫存名 COM 存取，再 Unicode 檔案操作移到中文名稱；路徑比較使用 samefile，處理短路徑。0.5.3 真實 D 槽入口更新啟動比對失敗又發現 C 槽備份 rollback os.replace 跨磁碟失敗，當場復原 0.5.2 並從公開 catalog 撤回 0.5.3。0.5.4 acknowledge 改為 samefile 加 nonce/SHA，rollback 先 copy 到 target 同磁碟並驗 SHA/fsync，再 replace，原備份保留。新增跨磁碟模擬失敗測試。0.5.4 實際中文入口更新及 frozen ack 已通過。

實測 updates 274942902→17824258 bytes，僅1份原0.5.2備份，candidate/helper=0。正常維護自動移除310406310 bytes（含本次下載），其中0.5.3已手動復原工作因目標變成0.5.4而被安全保護；已獨立驗舊簽章／三份二進位SHA／新版healthy後逐檔清除本次工作，未放寬自動清理規則。docs/recovered-update-cleanup-0.5.4.json 記錄。遊戲原廠及原始備份 SHA unchanged，開發 dist/build/runtime未刪。docs/acceptance-0.5.4.json、public-self-update-0.5.4-verification.json、fixed-entry-update-0.5.4.json 為結果。

目前無此任務待辦。GUI 截圖檢視未執行（computer-use 初始化不可用）；原生 UI、通知映射、捷徑 COM 讀回及實際重啟有證據。下方0.5.3為當時未完成的歷史設計記錄，不代表現在未交付。

# 0.5.3 本次交接（2026-12-03）

使用者授權將玩家更新快取改為成功啟動後自動清理，只留最近一份可回復管理器備份；遊戲原廠備份不動。玩家首次正常啟動免安裝 EXE 自動建立桌面捷徑並通知。設定提供建立／修復桌面捷徑。

update_cleanup.py 僅處理 LocalAppData/GElandManager/updates 下32位hex工作目錄；驗證歷史Ed25519簽章（只識別快取，不拿舊清單安裝）、SHA及nonce健康標記，白名單只含candidate/helper/previous.exe及工作JSON。保留最近一份已驗證previous.exe，約十筆完成工作 metadata；不遞迴刪除，逐檔no_links，未知檔案／連結／未完成回復／仍運作原行程保護。先刪helper，Windows鎖定時保護整個工作。新helper寫completed/failed；stage先存plan，失敗能清除部分下載。拒絕從更新暫存或備份EXE再自我更新。來源Root階段失敗安全與不碰IPF原檔均有測試。

shortcut.py 使用Windows正式Desktop位置（含重導向），以per-user WScript.Shell建立原生lnk，不需admin。非相關同名捷徑保留並改用序號名稱，版本較舊的副本不將捷徑指回舊版，已存在同位置不重建；搬移較新版本則原子更新同一捷徑。描述與路徑以環境參數傳給固定PowerShell腳本，背景不開console，從exe父目錄啟動。新玩家建立／現有玩家備妥捷徑會以常駐內嵌提示告知，知道了後存notified，下次不重複。同路徑本體更新不重複建捷徑。

App normal frozen啟動1.8秒後用獨立背景工作執行維護，自己的queue不干擾安裝busy狀態；smoke不執行維護，暫存內EXE不執行；原生公開更新驗收加GELAND_DISABLE_DESKTOP_SHORTCUT=1，防止測試副本改真桌面。真實維護紀錄maintenance-last.json及提示mapped記錄desktop-notice-shown.json可驗收。

本機126全測試（略過1）通過，再新增搬移捷徑測試，4項原生捷徑及8項清理測試通過；最終CI應127。只做過真實更新目錄dry-run：15檔257131970 bytes可清，protected/pending=0，尚未真實刪檔。交付時以真正更新重啟後自動維護驗收，記錄前後實際用量。開發dist/build/runtime不屬玩家快取，不可整包刪除（含工具憑證及開發測試資料）。以下為歷史。

0.5.2 正式交付：CI 47053862925、source48f558bc48023bc885f0037b23892a4ba9488e16，SHA6441f6a46818389e0b33032f1947caa7f08b37fe0438760140aa993845f83f44。manager-0.5.2已發布pin；雲端114Python及43Workers測試通過。隔離更新驗收後，真實固定桌面入口已透過驗簽candidate helper從0.5.0原位置更新到0.5.2；新GUI ack、舊備份與root SHA均通過，/me加密登入仍為admin。證據acceptance-0.5.2.json、fixed-entry-update-0.5.2.json、public-self-update-0.5.2-verification.json。

# 0.5.2 標示補充（2026-12-03）

使用者指出上方篩選列用途不清。已改為「依作者篩選下方版本」、「快速展開版本」與「重新整理漢化版本」，並註明篩選／快速展開不會加入待安裝，勾選才加入且不立即下載。快速版本下拉現在實際展開檔案及備註並定位卡片，不只是換隱藏說明。

0.5.1 已發布且隔離更新驗收通過，但使用者提出補充時尚未套用到固定入口；固定入口目前仍是 0.5.0（SHA c828739fb20934712fc4397b994f071cd8b01d9ace46c88f0861df1fe8d0c097），本次直接交付 0.5.2，不宣稱已安裝0.5.1。0.5.2 新27項UI測試通過，包含快速展開而不加入清單；正式CI待完成後補。

# 0.5.1 本次交接（2026-12-03）

使用者要「待安裝元件」採加入後才有東西的簡單清單，明確不要使用「購物車」字樣。現在空白起始，不預選整包，也不列出未選元件／本機版本比較／下拉欄；加入後只顯示檔名、版本作者、狀態與移除按鈕。空白不能安裝，清空也停用；已選可清空或個別移除，遊戲內檔案不變。restore_component_vars 與安裝選擇分開，本機讀取及原廠還原移至獨立工具列／預設收合區，原廠還原只列已識別安裝元件。

玩家卡片只保留一個「檔案與備註」開關，同時展開可選檔案與更新備註，區分標題、間距。多檔全選、相同檔名唯一版本及本機安裝／已選角落標示維持。個人歷史仍可獨立編輯備註。

本機完整 113 Python（1 項略過）、新版26項UI與兩項最後小視窗／合併展開檢查通過。新待安裝列自己計算換行寬度並保留移除按鈕位置，不讓外層換行覆寫。尚未做實際截圖檢視（Windows電腦操作helper初始化仍失敗）。固定入口沿用 D:/GPT/漢化/GElandManager.exe；交付前須CI、正式EXE自檢、驗簽原位置更新驗收。以下為舊版紀錄。

0.5.0 正式驗收完成：CI 47050384052，source 2416897fe908df71abe6a141bc54a6174124c196，Worker 72f1cd22-f378-4bd3-898b-073be928014a。manager-0.5.0 已發布並 pin；正式 SHA c828739fb20934712fc4397b994f071cd8b01d9ace46c88f0861df1fe8d0c097。0.4.2→0.5.0 candidate helper 隔離副本驗收後，再對真正固定桌面入口執行同一驗簽助手流程；助手 ready 後才停止舊 GEland 程序，真正新 frozen GUI ack、備份及原位置 SHA 皆通過，桌面捷徑未改。現有加密登入仍有效，/me 確認管理者。未實際刪除正式 QA 版本，供使用者自行確認刪除。最終補上 reserved_ids，避免已刪除版本號被自動預設重用；最終 CI 112 Python 與43 Workers。證據 acceptance-0.5.0.json、fixed-entry-update-0.5.0.json、public-self-update-0.5.0-verification.json。

# 0.5.0 本次交接（2026-12-03）

使用者新增：待安裝元件有獨立底色，位置在設定區下方、版本列表上方；版本增加不得把元件區向下推。玩家版本卡片不再以圓點選整包，改展開檔案逐一勾選／多檔全選，再按安裝。購物清單按 CID 保留單一 VID，改選同檔名會取代並提示；切換瀏覽版本或作者不清空清單。卡片分別標示目前本機完整／部分安裝、已選 N 項，收合仍可見。

本機標示用 local_installation 讀實際 SHA，未辨識／外部改動不誤報。已安裝版本被移除或版本來源已知卻無法驗證時保留未知，不因同雜湊指認其他作者。Installer.resolve 下載前拒絕重複 CID，catalog 已拒絕重複目標；選檔 helper 另拒絕重複檔名。相容群組與遊戲版本仍於真正安裝時重新線上驗證，勾選本身不下載。

歷史管理仍只能看本人：已上架綠色、已下架紅色，以上架時間降冪，UTC+8 顯示到秒。新增本人已下架正式版本刪除，採同頁二次確認。Worker /release action delete 檢查本人及 withdraw 權限，仍在上架不能刪；從清單移除且僅清除無引用元件，仍有依賴的檔案保留，必要稽核與原版本 ID 保留不可重用。Github 資料由 cleanupRetired 安全清理，刪除失敗可由 cron 重試。不會自動刪除使用者現有 QA 紀錄，須本人按刪除。

本次查出歷史卡片的 Configure 綁定覆蓋 CardGrid 響應式綁定、外層換行覆寫內層卡片換行，50 版時形成幾何循環。修復 add='+'、排除 CardGrid/ReleaseCard 的外層換行及單欄 uniform 設定；50 版原生測試已過。測試 Python 的 StableDiffusion 路徑是本專案 .venv/pyvenv.cfg 的 home，停止診斷行程前曾被自動審核攔下，已用父子行程與完整 unittest 命令核實後只停止本次測試。

本機 111 Python（略過 1）、43 Workers 測試通過，正式建置部署證據待完成後補。固定桌面入口沿用 D:/GPT/漢化/GElandManager.exe。以下為舊版歷史。

0.4.2 發布補充：正式 CI 46938985220，commit 23a431d8ba1068b9a13ea80e869087bb018a455a；正式 EXE SHA cf3c0b52660c9f37d8ab5f0467a484314144597282b60691530e5cf8d9c909fc。已發布 manager-0.4.2 並 pin 可信清單；0.4.1→0.4.2 candidate helper 原位置替換、自動重啟與 previous.exe 在資料工作目錄的驗收通過。固定入口 D:/GPT/漢化/GElandManager.exe 及桌面捷徑已建立並啟動；setup 時舊 cloud-v0.4.1 程序已不存在（未宣稱由本次停止）。DPAPI 仍可讀，真實 /me 管理者與兩個已綁定平台已確認。完整資料見 acceptance-0.4.2.json 與 public-self-update-0.4.2-verification.json。原有 dist 開發產物仍保留。

# 0.4.2 開發交接（2026-12-03）

本次修正：玩家與個人歷史採響應式雙欄版本卡片，版本／作者／日期元件分開字級字色，卡片備註、歷史備註編輯與玩家詳細說明預設收合。相鄰元件選擇欄加入垂直間距；移除原生方框下拉箭頭，圓角圖元背景不再填滿角落；修正 radiobutton 滑入白底。管理分頁 selected / normal 使用相同 padding、expand 與狀態圖尺寸，不再縮小目前分頁。

卡死：已以真實公開清單重現切到非發布分頁後 Tk.update 無法返回，完整原生主題則正常。修正 image element 的九宮格邊界與內距（明確 padding=0）、一致的分頁狀態圖片尺寸及 thumb 元件命名後，五個分頁可往返。tests/test_ui_process.py 在獨立行程測試五頁反覆切換與 hover，40 秒 timeout 防止 CI 卡死。尚未完成實際截圖美術檢視。

使用者上次更新：LocalAppData/GElandManager/updates/c6f88fdd39c740c0940cbb35a8a604ab 的 target 是 dist/cloud-v0.4.0/GElandManager.exe，已核對檔案實際為 0.4.1 的正式 SHA，helper-ready 與 started 均存在；更新成功但版本資料夾名稱及旁邊舊 exe 備份令人混淆。目前實際跑的是 dist/cloud-v0.4.1 的另一份。0.4.2 的備份改放該更新工作目錄 previous.exe，保留回復能力而不在啟動程式旁放舊 exe。交付時建立固定 D:/GPT/漢化/GElandManager.exe 及桌面捷徑，沿用既有 DPAPI 與偏好設定；既有 dist 是開發歷史產物，不可宣稱全部被刪除。

前版規則維持：無推薦、歷史只看自己的版本（admin 亦同）、其他作者待審核在獨立管理中心、作者暱稱套用全部既有和新發布。

以下為舊版紀錄。

# 0.4.1 本次交接（2026-12-03）

最新使用者要求：移除推薦，不給任何作者優先標記；玩家依發布時間排序。歷史管理只能看自己發布的版本，包含最高管理者，不提供查看他人切換；管理者在獨立「管理中心 → 發布審核」處理提交。歷史管理使用有界高度的卡片清單，選版後同頁載入備註並儲存，不讀取發布草稿。作者暱稱套用全部既有及之後版本，發布提交期間改名也以最新暱稱完成；UID 權限不變。

外觀：進階欄位縮短且不隨視窗拉長、控制項增加間距、內層 notebook 改平面圓角分頁、勾選狀態改明確空框／金底深色勾號。50 版保留按發布時間，不再保護舊推薦版本，仍保護被沿用檔案。

本機：100 Python 測試（1 項略過）、41 Workers 測試通過。Windows 畫面擷取工具啟動被沙箱初始化錯誤阻擋，未完成截圖美術檢視；原生 Tk 尺寸、同頁備註保存、50 版清單高度、權限與角色切換已測。正式部署時執行 scripts/disable_recommendations.py 清除舊推薦，具修訂檢查與稽核。以下是前版紀錄；若與本段衝突，以本段為準。

# 0.4.0 開發變更（2026-12-03）

新版加入發布時間排序的版本卡片、展開備註，原有元件獨立版本與相容性檢查仍保留。settings /profile 讓授權作者修改自己的發布暱稱，UID、權限與稽核不變。每位作者最多保留 50 個發布紀錄，推薦版本優先保留；仍被其他保留版本引用的元件不刪。每小時清理無引用的舊 GitHub translation release，管理器 release 不在此清理範圍。稽核與雜湊紀錄保留。

外觀使用 ttk image elements 保留原生操作，加入圓角按鈕、輸入欄及面板、較亮輸入底色、無箭頭窄捲軸；外層視窗透過 Windows DWM 支援圓角，系統不支援時維持原生外框。

本次本機驗證：96 Python 測試（1 項系統條件略過）、40 Workers 測試通過。雲端 Windows CI 46933304716 已成功、正式 EXE 啟動自檢已通過、Worker 已部署，manager-0.4.0 已發布並 pin 至可信更新清單。未做實際截圖美術檢視。以下 0.3.2 是前次已驗收紀錄。

# 開發交接（2026-12-03，0.3.2）

先讀 STATUS.md；本文件優先於 HANDOFF-HISTORY-20261203.md。歷史已封存，避免誤把早期未設定狀態當成現況。

## 使用者最新要求

繁體中文、古典深色金邊，卷軸圖示已認可。只留玩家三選單，登入授權後顯示發布管理。日常只選dictionary.ipf／更新元件、備註、發布；不要求ZIP/XLSX/日期備存。進階欄位與其他管理預設收起。30天記住登入是明確選擇（曾被自動審核攔下，取得明確授權後才實作）。正式非admin及工具清單短期測試亦有分別明確授權，均已清理。

## 實際部署

- Repo tzekang262/geland-updater；現有市場未變更。
- API geland-updater-api.tzekang262.workers.dev，專用D1 geland-updater，App僅selected geland-updater，contents/actions write+metadata read。
- Discord/Google都完成真實登入及同UID綁定；最高管理者用部署secret ADMIN_SUBJECTS指定。不要建立假的admin session。
- Worker signing、validation HMAC、OAuth、GitHub App secrets均已配置；不要用CLI廣泛OAuth Token當Worker密鑰。
- 0.3.2 release manager-0.3.2，CI run46928481045、commit e71ddf8（完整SHA由git查）；SHA見STATUS。正式更新清單已pin0.3.2。
- 推薦文字20261202GEland1，release translation-20261202GEland1，只有dictionary.ipf；已正式下載/安裝/還原驗收。build SEA-284270-20261202已登錄並核准。
- 初次IPF與manager由受信任operator部署、CAS與稽核，後續真實owner日常App/API也已驗收，兩者不可混稱。

## 使用者當前程式

曾用dist/ui-refresh-9/GElandManager.exe舊0.2助手，實際更新失敗且未重啟；已核對其更新紀錄，在同一位置安全修復並重開成0.3.1，保留舊版備份。使用者已在此版登入，DPAPI跨程序與30天期限真實驗證。現在可用設定→檢查管理器更新到0.3.2；不要再交付舊0.2或0.3.0。

0.3.2新helper設計：stage複製已驗證candidate，不再沿用舊助手；helper_mode=candidate/current_version；新helper驗簽/序號/內建版本/自hash/原target hash/parent身分後才helper-ready。UI等ready再關閉；未ready/timeout舊視窗保留。舊legacy plan仍可由真正舊helper升級新EXE。wait_parent先查signalled，避免已退出但留handle時QueryFullProcessImageName失敗。啟動ack只含nonce與SHA，維持舊助手相容。PyInstaller獨立環境重置必須保留。

## 路徑及操作

- 工作區 D:/GPT/漢化，PowerShell。
- 遊戲 D:/Steam D/steamapps/common/Granado Espada For SEA；字典來源 C:/Users/KANG/Desktop/漢化/dictionary.ipf。
- 所有遊戲寫入前重新檢查ge.exe已退出；測試已恢復今天漢化，現在有合法正式版本state及不可覆寫原廠備份。
- 安全設定 runtime/production，GH CLI runtime/tools/gh.exe，GH_CONFIG_DIR=runtime/github-cli；不輸出token/key或JSON內容。
- Wrangler執行位於 D:/GPT/廣播/GElandBroadcast_v0.3/cloudflare/node_modules/wrangler/bin/wrangler.js，只借用執行，不修改廣播專案。
- Git每次加 -c safe.directory=D:/GPT/漢化；push credential helper使用runtime/tools/gh.exe auth git-credential，不讀出token。
- Tool sandbox helper曾故障，正常exec需require_escalated；CUA/node_repl仍不可用時不要自製繞過。

## 程式與測試

desktop.py日常UI、admin_forms.py結構化管理表單、publishing_defaults.py預填；client.py驗證/HTTP/角色重查；session_store.py Windows DPAPI；updater.py更新交易；core.py/IPF負責遊戲安全。Workers store/oauth/github/publishing/catalog處理所有伺服器權限與發布。

Workers原生fetch不能綁到GitHub物件，adapter維持unbound wrapper；token取得和repo fetch已拆開。正式500已透過真實上傳修復；診斷只記固定stage/type/status，不存原始例外/密鑰。fetch_redirect_error flag必要。

原文/IES保護包含數字變體、dictionary00000及日期備存。手動安裝辨識排除withdrawn同hash版本。撤回狀態以cat.release.withdrawn為準；publications.status=published是工作流交付完成，並不代表未撤回。QA GitHub by-tag可能404，直接按DB release ID可核對draft。

96 Python/37 Workers雲端全過；本機95過1skip。真實權限、工具、發布、更新、遊戲證據見STATUS。不要把無真人OAuth的短期測試會話說成另一真人作者。高DPI人工與大壓力未驗，地圖素材未做。

新對話先查health、signed catalog與git status，不要重做Railway/Google/Discord/App設定；不要回到要求管理者手填日常技術欄位。若使用者報更新問題，先看其Client.home/updates/result.json與最新plan，禁止顯示DPAPI token。既有測試腳本可重現，正式fixture寫入要有明確授權並finally清理。

0.4.0 正式更新補充：已用 0.3.2 隔離副本完成真實已編譯助手更新，來源簽章、下載雜湊、新介面啟動回報、自動重啟及舊檔備份皆通過。詳見 public-self-update-0.4.0-verification.json。

0.4.1 已完成正式發布：CI 46934641575、程式碼 fb0239600c51c6d5dd8e6aed36049f454f933ed9，Worker b4617204-3234-4edc-9833-c791df5ea825。正式 recommended=null、manager_update=0.4.1。雲端 EXE 自檢與 0.4.0→0.4.1 隔離副本更新／重啟／備份驗收通過。證據見 acceptance-0.4.1.json、public-self-update-0.4.1-verification.json。遷移工具已修正 wrangler --file 不回 JSON 的解析相容性。
