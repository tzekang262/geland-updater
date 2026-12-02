# Cloudflare Workers／D1 部署

## 已部署

Worker：geland-updater-api
API：https://geland-updater-api.tzekang262.workers.dev
D1：geland-updater，位於 APAC，為本專案獨立資料庫。

已實際套用初始 migration 並驗證 HTTPS health、Ed25519 版本清單、未登入發布 401 與偽造 Actions 回報 401。沒有修改既有市場或廣播服務。沒有升級 Cloudflare 付費方案。

## 重建環境

需 Node 24、Python 3.10+ 及已授權的 Wrangler，Worker 的所有憑證放 secret，不放 wrangler.jsonc。

```sh
npm ci --prefix cloudflare
npx --prefix cloudflare wrangler d1 migrations apply geland-updater --remote --config cloudflare/wrangler.jsonc
npx --prefix cloudflare wrangler deploy --config cloudflare/wrangler.jsonc
```

勿重建現有 D1、勿重新初始化簽章私鑰。public-key.txt 與簽章私鑰目前安全保存在本機 runtime/production，已被 Git 忽略；私鑰更換需要同步更新玩家信任公鑰與發布 EXE。

## Secrets 與 repo variables

Worker 已設定 SIGNING_KEY（Ed25519 PKCS8 base64）與 VALIDATION_SECRET。GitHub Actions 已設定 GELAND_VALIDATION_SECRET；它與 Worker 的驗證 secret 相同，並非 GitHub Token。

GitHub 公開 variables：GELAND_API、GELAND_PUBLIC_KEY，供建置時固定玩家信任來源。

仍需帳號持有人提供：Discord／Google 的 Client ID/Secret、經驗證的最高管理者 provider:subject，以及只限定 geland-updater 的 GitHub App 或 fine-grained 發布授權。參見 ACCOUNT-SETUP.md。未設定的功能維持封鎖；不要用廣泛的 CLI OAuth Token 充當 Worker 憑證。

## 安全發布流程

1. 作者登入，伺服器每次操作檢查有效授權與元件範圍。
2. 已授權檔案以串流送到 GitHub draft Release，SHA-256 在此階段只是待驗證宣告。
3. Actions 根據可信工作規格驗證實際檔案，回報綁定 repo、commit、asset、hash、大小及規則。
4. 需要審核的作者等待管理者核准；其他作業仍要等全部檔案驗證。
5. 發布工作重新驗證原始檔、組裝正式三檔 ZIP，建立正式 Release。
6. Worker 再核對 GitHub 的 asset digest 與授權，才更新已簽章的玩家清單。

目前每個上傳檔最多 90 MiB，以符合免費 Workers 的單次請求上限；大型檔案未實作分塊。文字 IPF 約 23 MB，可進入目前流程。

## 維護

每小時清除已失效的登入流程、工作階段與限速計數。發布與授權稽核保留。過期 draft 檔案的集中清理仍待管理介面補齊。

正式遊戲版本登錄請使用 docs/samples/game-build-candidate.json 為起點，但 restore_approved 必須在實機確認後才改為 true。不要以待驗收設定宣稱已支援正式安裝。

舊 Docker/Python API 仍可作為本機參考，不是正式 Cloudflare 部署方式。
