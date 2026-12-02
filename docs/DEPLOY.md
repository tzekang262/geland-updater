# 部署教學

目前尚無已部署 API。正式發布需有可持續執行 Docker、提供持久卷及 HTTPS 的服務；不可用只有靜態 GitHub Pages 的空間承載登入、授權與上傳 API。此專案可部署於自有主機或支援持久磁碟的容器服務，未綁定供應商，也未承諾免費額度。

## 一次性外部設定

1. 已建立獨立 [tzekang262/geland-updater](https://github.com/tzekang262/geland-updater) repo 並推送；管理者完成 GitHub CLI 裝置授權後，由程式建立，首次 Actions 已通過。不要對 geland-market 推送。
2. 提供已授權的容器主機與正式 HTTPS 網域。伺服器持久卷包含 SQLite、已發布檔案與 signing.key，必須限制檔案存取、加密備份並確保重新部署不會清空。
3. Discord Developer Portal 建立 OAuth 應用，redirect URI 為 `https://正式API/auth/callback/discord`，scope 為 identify。
4. Google Cloud OAuth 建立 Web application，redirect URI 為 `https://正式API/auth/callback/google`，scope 為 openid profile，完成適當的同意畫面與測試者／發布設定。
5. 由管理者在主機的 secret／環境變數介面填入 client secret，勿貼在聊天、公開原始碼或 EXE。最高管理者填 `discord:數字使用者ID` 或 `google:sub`，不填 email。

## Docker 啟動

複製 `.env.example` 為主機上的 `.env`，填妥上列設定。`.env` 被 Git 忽略。

```sh
docker compose build
docker compose run --rm api python -m geland.server --init-key
docker compose up -d
```

初始化會在持久卷產生 Ed25519 私鑰，輸出可公開的 base64 公鑰；不可每次部署重新初始化。首次初始化尚未由本次實際部署驗證。

反向代理只向外公開 HTTPS，轉送至 `127.0.0.1:8080`。上傳最大 512 MiB，代理應設定合理的 body、讀寫逾時、每 IP 請求速率及同時上傳數上限。不得記錄 OAuth callback 查詢、Authorization 或回應 token。不要信任客戶端自行填寫的 X-Forwarded-For 作為限速身分。

`GET /health` 只能確認服務存活；再測試 `GET /catalog` 的簽章、重啟後資料保留、檔案下載與真實 OAuth 流程，才視為部署通過。

## 玩家端固定信任來源

在 GitHub repo variables 設定可公開的 `GELAND_API`、`GELAND_PUBLIC_KEY`。或在本機建置前：

```powershell
python scripts/configure_client.py --api https://正式API --public-key 可公開的base64公鑰
```

重新建置 EXE，第一次發給玩家前需確認公鑰。日常漢化更新不需要重新編譯 EXE；首次接上新部署、公鑰輪換或管理器程式碼更新才需重建。

## 登錄真實遊戲版本

參考 `docs/samples/game-build-candidate.json`。目前是候選設定，`restore_approved=false`。先完成「保留 dictionary00000、移出 dictionary.ipf」的真實遊戲載入／英文／聊天／ID 測試，再經管理者審閱，將核准的 build 登錄至管理介面 `game_builds`。

每個元件的 `originals` 必須是已確認的原廠來源 SHA-256，不可用目前已漢化的目標檔冒充原廠。既有 build 指紋不可修改；更新官方補丁後建立新的 build 並確認所有指紋仍能唯一識別。

## 正式發布前

遵循 TESTS.md 尚未完成的驗收項目。Windows EXE 尚未 Authenticode 簽章；目前只建立 SHA-256 與發布清單簽章。若取得程式碼簽章憑證，應以 CI secret／外部簽章服務處理，勿把憑證私鑰入庫。
