## 2026-12-05 正式版 0.5.8：直接覆蓋其他作者的舊漢化

[下載最新安裝檔](https://geland-updater-api.tzekang262.workers.dev/download/installer) · [GitHub 備用下載](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.8/GElandManager-Setup-0.5.8.exe)

已選取的漢化覆蓋檔可直接替換，不要求本機舊檔存在於發布清單，也不用先裝指定上一版。原廠底檔仍須符合已驗簽的遊戲指紋；舊漢化只作交易回復備份，不會覆蓋原廠備份。未選取替換的未知元件仍不允許混用。

Windows 146項Python測試、48項Workers測試通過。真實IPF隔離副本驗證未知舊漢化替換、寫入失敗還原及英文還原；0.5.7→0.5.8簽章更新與自動重啟通過。安裝、重裝、解除安裝、中文捷徑與匿名公開下載SHA皆已驗證。本機固定入口已更新，回報玩家的電腦尚未實測。詳見 docs/acceptance-0.5.8.json。

以下保留歷史版本紀錄。

## 2026-12-04 正式版 0.5.7：更新提醒與操作點擊區

[下載最新安裝檔](https://geland-updater-api.tzekang262.workers.dev/download/installer) · [GitHub 備用下載](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.7/GElandManager-Setup-0.5.7.exe)

偵測到管理器新版時，右上角顯示圓形驚嘆號與新版按鈕，點擊後沿用驗簽更新及自動重啟流程；已是最新版時隱藏提醒，登入或其他作業進行時暫停更新按鈕。版本卡片的「檔案與備註」、備註、全選與檔案選取列擴大點擊區，維持原有字級；本機檔案與備註按鈕約156×35像素。

保留0.5.6的安裝前自動核對修正。低於0.5.6的舊EXE不會因新版發布自行修復，請先從設定檢查管理器更新。

138項Python測試（1項既有條件略過）、48項Workers測試及Windows CI通過；0.5.6升級0.5.7、原位置替換、自動重新啟動、安裝/重裝/解除安裝、桌面捷徑與公開下載SHA驗收通過。證據見 docs/acceptance-0.5.7.json。預覽圖的0.5.8僅為更新通知測試資料，並非已發布版本。

以下保留歷史版本紀錄。

## 2026-12-03 正式版 0.5.5：視窗縮放效能修正

[下載最新安裝檔](https://geland-updater-api.tzekang262.workers.dev/download/installer)。已安裝的管理器可一鍵更新，桌面入口維持相同位置。

修正拖動調整視窗大小時卡頓：圓角背景改用較大的平鋪圖塊、成批建立素材，並保留原本圓角與元件尺寸；縮放事件合併，僅在寬度真的改變時重新換行，捲軸預留固定寬度，標題沿用既有圖形更新位置。收合的備註不反覆重排。

本機相同單版本頁面連續60次程式化縮放，舊版45秒逾時未完成，修正後約4.03秒完成且無Tk回呼錯誤；此為本機壓測數據，不代表所有電腦的拖曳幀率。新增50張版本卡片連續60次縮放與事件暴增回歸。Windows CI 47070755125：131 Python、48 Workers通過；安裝檔CI 47071210994通過安裝、啟動、捷徑、防重複、重裝及解除安裝。正式簽章更新、原位置替換與frozen GUI啟動確認通過，登入及捷徑保留。

新版安裝檔19,463,696 bytes，公開Cloudflare下載HTTP200及SHA驗證通過。證據 docs/acceptance-0.5.5.json。以下為舊版歷史紀錄。

## Windows 安裝檔（2026-12-03）

[直接下載安裝檔](https://geland-updater-api.tzekang262.workers.dev/download/installer)。下載後執行 GElandManager-Setup-0.5.4.exe，依畫面安裝即可；不需要先解壓縮。預設安裝到個人 LocalAppData/Programs/GElandManager，建立桌面及開始選單捷徑，完成畫面可直接啟動管理器。一般玩家免登入。

下載入口由 Cloudflare 直接傳送固定官方安裝檔，玩家不會被重新導向 GitHub。[GitHub 備用下載](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.4/GElandManager-Setup-0.5.4.exe)。安裝檔內的程式與原正式 0.5.4 SHA 完全相同；管理器一鍵更新繼續替換同一安裝入口。解除安裝保留登入資料、遊戲檔案及備份。

Windows 安裝流程 CI 47066038472 已驗證：首次安裝、中文捷徑目標、開始選單、正式 EXE 啟動、正常首次啟動不重複捷徑、重裝與解除安裝、既有資料保留。公開 Cloudflare 下載 HTTP 200、完整檔案大小及 SHA 已核對。詳細紀錄 docs/installer-0.5.4-verification.json。

## 2026-12-03 正式版 0.5.4

[首次下載免安裝 ZIP](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.4/GElandManager-0.5.4.zip)，解壓後執行「GEland 漢化管理器.exe」。第一次正常啟動自動建立桌面捷徑並顯示通知；之後更新沿用相同入口，不重建捷徑或重複提示。設定保留手動「建立／修復桌面捷徑」。請先將解壓後的 EXE 放到要長期使用的位置。若自行搬動或刪除捷徑，可再使用手動修復。

管理器更新成功並啟動後，自動清除下載暫存與更新助手，只保留最近一份已驗證的程式回復備份。遊戲原廠備份、登入與偏好設定不清除；狀態不明、未知檔案、遭改動或仍在使用的工作先保護。

本機中文入口已原位置更新為 0.5.4 並自動重啟；桌面捷徑原生讀回確認指向該入口，較舊副本不將其指回舊版。更新目錄實測由 274,942,902 降至 17,824,258 bytes（約 262.2→17.0 MiB，淨減 245.2 MiB），只留一份 0.5.2 回復備份。原廠 dictionary00000.ipf 及不可變備份 SHA 未變，記住登入仍為最高管理者。

Windows CI 47062848653：129 Python 與 43 Workers 測試通過，正式下載簽章、SHA、備份、中文入口更新重啟與 ZIP 內容驗證通過。證據 docs/acceptance-0.5.4.json。0.5.3 於實機跨磁碟還原失敗後已撤回；0.5.4 改為在目標磁碟產生還原暫存，再原子替換，並以檔案身分確認啟動路徑。開發用 dist／build／runtime 不屬玩家更新快取，未清除。以下為歷史紀錄。

## 2026-12-03 正式版 0.5.2

[下載 0.5.2](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.2/GElandManager.exe)。本機固定桌面入口已原位置更新並重新啟動，登入仍有效。

- 「依作者篩選下方版本」只篩選清單；「快速展開版本」會展開並定位內容；「重新整理漢化版本」重新讀取漢化清單。旁邊明確說明瀏覽不會加入待安裝，勾選不會立即下載。
- 單一「檔案與備註」開關同時展開兩區。
- 「待安裝元件」空白起始，加入才出現檔名、版本作者與移除。空白時停用安裝；本機讀取及原廠還原獨立操作。

Windows CI 47053862925：114 Python、43 Workers 通過；正式 EXE 啟動、驗簽更新、備份與真實固定入口重新啟動通過。證據 docs/acceptance-0.5.2.json。以下為舊版歷史，以本段為準。

## 2026-12-03 更新：0.5.1

玩家版本卡片以單一「檔案與備註」開關，同時展開可選檔案與更新說明。展開內容以標題及間距區分，保留多檔全選與本機／已選狀態。

「待安裝元件」改成空白起始的簡單清單，不再預選整包或呈現所有元件與版本下拉欄。加入後只顯示檔名、版本作者及移除，全部選好再安裝；空白時不能安裝。清空／移除只影響待安裝項目。本機讀取及原廠還原獨立操作，還原不需要先加入任何檔案。

本機完整 113 Python 測試（略過 1）、新版 26 項介面與最後的小視窗／合併展開檢查通過。實際截圖檢視仍受電腦操作工具初始化錯誤阻擋。以下為舊版歷史，以本段為準。

## 2026-12-03 正式版 0.5.0

[下載 0.5.0](https://github.com/tzekang262/geland-updater/releases/download/manager-0.5.0/GElandManager.exe)。本機固定桌面入口已原位置更新並重啟。

- 待安裝元件以獨立底色放在設定區下方，版本列表移至最底部。
- 玩家卡片不再使用圓點選整包；展開檔案逐一勾選，多檔版本提供全選，最後按「安裝選定檔案」。選檔不下載，切換版本不清空已選。
- 同檔名只保留一個版本，改選會替換並提示；安裝前再驗證相容性及重複目標。卡片分別顯示本機已安裝／部分安裝及已選 N 項。
- 上下架狀態以綠／紅文字區分，依實際上架時間降冪，顯示完整 UTC+8 時間。
- 自己已下架的正式版本可在同頁確認後刪除；活躍版本不能刪，其他人不能刪，共用檔案及稽核保留。刪除的版本號不可重用，自動版本號會避開已知保留編號。

最終 Windows CI 47050384052 通過；原位置更新、自動重啟、原版備份及登入沿用已驗收。證據見 docs/acceptance-0.5.0.json。以下是舊版本歷史，以本段為準。

## 2026-12-03 更新：0.4.2

正式版已發布：[下載 0.4.2](https://github.com/tzekang262/geland-updater/releases/download/manager-0.4.2/GElandManager.exe)。本機固定入口已建立，使用桌面「GEland 漢化管理器」即可。

版本卡片改為響應式雙欄，版本、作者及日期／元件使用不同字級與字色；備註及詳細說明預設收合。修正滑入白底、欄位相黏、下拉箭頭方框與圓角底色。管理分頁選取後維持原尺寸，以底色及邊框標示。

修復自訂 ttk 圖元造成非發布分頁卡住；新增獨立行程測試，反覆切換五個管理分頁與 hover，逾時即判失敗。更新助手將回復備份存入更新資料目錄，成功後回報原位置替換與重新啟動。

Windows CI 46938985220、正式 EXE 自檢、0.4.1→0.4.2 新助手原位置更新／自動重啟／資料目錄備份皆通過。本機完整 102 Python 測試（1 項系統條件略過）與 41 Workers 測試通過。實際截圖檢視仍受電腦操作工具初始化失敗阻擋。

以下為舊版紀錄；與本段衝突時以本段為準。

## 2026-12-03 更新：0.4.1

[下載 Windows 免安裝版](https://github.com/tzekang262/geland-updater/releases/download/manager-0.4.1/GElandManager.exe)，或於設定檢查管理器更新。

- 版本管理僅顯示自己的發布，最高管理者也相同；審核其他作者提交另在「管理中心 → 發布審核」。
- 選版後在同頁讀取、編輯及儲存該版本備註，發布草稿不會被當成歷史備註。
- 移除推薦標記、推薦操作與推薦優先權；版本及每作者 50 版保留依發布時間排序。
- 作者自行設定暱稱，全部既有、新發布及提交中的版本均顯示該暱稱，UID 權限維持不變。
- 縮短進階欄位、增加控制項間距，內層管理分頁改平面圓角；勾選使用空框／金底深色勾號。
- 本機 100 Python 測試（1 項系統條件略過）、41 Workers 測試通過。原生介面尺寸、50 個歷史版本與同頁備註儲存已驗證；Windows 擷取工具受沙箱初始化錯誤阻擋，尚無實際截圖檢視。

以下是之前版本的歷史紀錄；與上段衝突時以上段為準。

## 2026-12-03 更新：0.4.0

[下載 Windows 免安裝版](https://github.com/tzekang262/geland-updater/releases/download/manager-0.4.0/GElandManager.exe)。亦可於設定檢查管理器更新。

- 圓角按鈕、面板與輸入欄，較亮輸入底色，無箭頭細捲軸。外層視窗圓角依 Windows DWM 支援。
- 漢化版本列表依發布時間由新到舊，顯示作者、日期、元件並展開發布備註；保留每元件選擇版本與相容性檢查。
- 授權作者於設定修改自己的發布暱稱，帳號 UID 與權限不變。
- 每位作者保留最多 50 個發布紀錄，推薦版本優先保留。仍被保留版本沿用的檔案保留，無引用後由每小時排程刪除舊翻譯 Release 的檔案；管理器與稽核不在此範圍。
- 本機 Python 96 項（1 項條件略過）、Workers 40 項通過；GitHub Windows CI 46933304716 成功，正式雲端 EXE 實際啟動自檢通過。後端部署版本 5ed3ff48-32e7-4948-9b02-24fe4b1793d4。

以下保留之前 0.3.2 的驗收紀錄。

# 最新狀態（2026-12-03）

本文件是目前狀態依據，優先於歷史交接與早期測試紀錄。

## 已交付

- 管理器0.3.2：[下載](https://github.com/tzekang262/geland-updater/releases/download/manager-0.3.2/GElandManager.exe)。SHA-256：`9ea232ba6b3630423bf35d748112e5ca59670561bf5a971922a25a2e1b07bcbe`。
- 推薦漢化20261202GEland1：僅dictionary.ipf，SHA-256 `669374097ded62798614ddce003654ac213aaf0d078cf54af205df43975dadcc`，22,949,375 bytes。
- API https://geland-updater-api.tzekang262.workers.dev；專用Workers／D1及限定單一repo的GitHub App。Discord、Google均已真實登入並綁定同一最高管理者。
- 相容遊戲SEA-284270-20261202：EXE、更新revision、dictionary00000指紋固定；中英文介面、中文聊天、玩家ID均經使用者確認。原廠還原保留dictionary00000，恢復今天漢化。
- 日常發布只選本次更新的IPF、填備註、發布；進階管理收起；工具、作者、元件及本體有表單。
- Windows使用者DPAPI記住登入，30天由使用者明確選擇，啟動重查權限，登出撤銷。
- 本體更新已驗公開來源0.3.1→0.3.2；保留已退出parent handle情況也通過。0.3.2以新簽章版本作助手，ready後才關閉；失敗留舊視窗或還原。

## 驗證證據

| 範圍 | 證據 |
|---|---|
| Windows雲端96 Python＋37 Workers全過、EXE編譯 | [CI 46928481045](https://github.com/tzekang262/geland-updater/actions/runs/46928481045) |
| 真實遊戲目錄檔案驗收＋中英文/聊天/ID確認 | game-directory-file-acceptance.json |
| 真正正式清單下載、原文還原、重新安裝 | public-game-installation-verification.json |
| Windows原生更新成功/故障還原 | self-update-verification.json、scripts/check_self_update_windows.py |
| 真正公開0.3.2下載、替換、啟動、備份 | public-self-update-0.3.2-verification.json |
| 使用者實際舊版更新失敗與原位置修復 | user-update-repair-verification.json |
| 真實owner DPAPI跨程序恢復與30天期限 | remembered-login-verification.json |
| 真實owner App上傳/Actions發布/撤回 | live-owner-publication-verification.json |
| 已明確允許的正式站短期非admin權限fixture | live-author-permission-verification.json |
| 已明確允許的正式工具新增/排序/上下架/清理 | live-tool-management-verification.json |

非管理者正式站測試使用10分鐘、無管理權限的測試session，由真實owner建立授權碼/核准；不是第二位真人OAuth。重複/過期碼、過期/撤銷上傳、跨作者管理、私自審核均被攔截；審核後發布及作者修改/撤回成功。測試sessions/grants/codes已清除，QA版本已撤回，推薦不變，沒有新增OAuth身分或管理者。

## 仍須如實區分

- 中文地圖尚未製作，屬使用者確認的後續素材範圍；本版維持停用。
- 尚未對所有螢幕/DPI作人工驗收；原生排版尺寸已自動測試。電腦操作工具曾因sandbox helper故障不可用，沒有繞過。
- 沒有第二位獨立真人作者的OAuth人工測試；角色/權限/審核已透過隔離與獲允許的正式站fixture驗證。
- 沒有大規模壓力測試，也不把成功的小量流程宣稱為所有條件皆驗證。
- 商用遊戲更新後若指紋變更，會阻止安裝；新相容版本需重新實測登錄。

私鑰、登入token與本機operator輸入均不在Git或EXE。runtime/production含敏感設定，不要輸出或提交。
