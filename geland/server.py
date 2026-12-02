"""Production entry: TLS reverse proxy + persistent /data volume required."""
import argparse
import json
import os
from pathlib import Path
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from .core import SafetyError, MAX_FILE, require
from .service import Service, new_key


def handler(service):
    class Handler(BaseHTTPRequestHandler):
        server_version = "GEland"
        def log_message(self, fmt, *args):
            pass  # Do not log OAuth code/state or bearer tokens in access logs.

        def send(self, value, status=200):
            data = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers(); self.wfile.write(data)

        def token(self):
            h = self.headers.get("Authorization", "")
            require(h.startswith("Bearer "), "請先登入")
            return h[7:]

        def body(self, maximum=1024 * 1024):
            require(not self.headers.get("Transfer-Encoding"), "不接受分塊請求")
            length = int(self.headers.get("Content-Length", "0"))
            require(0 < length <= maximum, "請求大小無效")
            self.connection.settimeout(60)
            body = self.rfile.read(length)
            require(len(body) == length, "上傳中斷")
            return body

        def do_GET(self):
            try:
                path = urlsplit(self.path).path
                if path == "/health":
                    return self.send({"ok": True})
                if path == "/catalog":
                    return self.send(service.signed_catalog())
                if path == "/me":
                    return self.send(service.user(self.token()))
                if path == "/admin":
                    return self.send(service.admin_data(self.token()))
                if re.fullmatch(r"/files/[0-9a-f]{64}", path):
                    h = path.rsplit("/", 1)[1]
                    with service.db() as db:
                        # Only public, approved release artifacts may be downloaded.
                        cat = service.catalog(db)
                        public = any(v["sha256"] == h and not v["withdrawn"] for v in cat["versions"]) or any(not r["withdrawn"] and r.get("details") == service.public_url + path for r in cat["releases"]) or cat.get("manager_update", {}).get("sha256") == h
                    require(public, "檔案未發布或已下架")
                    p = service.home / "files" / h
                    require(p.is_file(), "檔案不存在")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(p.stat().st_size))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    with p.open("rb") as f:
                        while data := f.read(1024 * 1024):
                            self.wfile.write(data)
                    return
                if path.startswith("/auth/callback/"):
                    q = parse_qs(urlsplit(self.path).query)
                    service.oauth_callback(path.rsplit("/", 1)[1], q.get("state", [""])[0], q.get("code", [""])[0])
                    return self.send({"ok": True, "message": "登入成功，請回到 GEland 漢化管理器。"})
                self.send({"error": "找不到端點"}, 404)
            except (SafetyError, KeyError, ValueError) as exc:
                self.send({"error": str(exc)}, 400)
            except Exception:
                self.send({"error": "伺服器處理失敗，請聯絡管理者"}, 500)

        def do_POST(self):
            try:
                path = urlsplit(self.path).path
                if path.startswith("/upload/"):
                    parts = path.split("/")
                    require(len(parts) == 4, "上傳路徑無效")
                    token = self.token()
                    service.authorize(token, parts[2])  # Reject unauthorized bodies before reading.
                    return self.send(service.upload(token, parts[2], self.body(MAX_FILE), parts[3]))
                b = json.loads(self.body())
                if path == "/auth/start":
                    return self.send(service.oauth_start(b["provider"], b["challenge"], self.token() if b.get("link") else None))
                if path == "/auth/poll":
                    return self.send(service.poll(b["flow"], b["verifier"]))
                token = self.token()
                if path == "/logout":
                    from .service import digest
                    with service.db() as db:
                        db.execute("DELETE FROM sessions WHERE hash=?", (digest(token),))
                    return self.send({"ok": True})
                if path == "/invite":
                    return self.send(service.invite(token, b))
                if path == "/redeem":
                    return self.send(service.redeem(token, b["code"]))
                if path == "/grant":
                    return self.send(service.update_grant(token, b["uid"], b["grant"]))
                if path == "/publish":
                    return self.send(service.publish(token, b))
                if path == "/release":
                    return self.send(service.release_action(token, b["id"], b["action"], b.get("notes")))
                if path == "/configure":
                    return self.send(service.configure(token, b["kind"], b["payload"]))
                self.send({"error": "找不到端點"}, 404)
            except (SafetyError, KeyError, ValueError) as exc:
                self.close_connection = True
                self.send({"error": str(exc)}, 400)
            except Exception:
                self.close_connection = True
                self.send({"error": "伺服器處理失敗，請聯絡管理者"}, 500)
    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--init-key", action="store_true")
    p.add_argument("--home", default=os.environ.get("GELAND_DATA", "runtime"))
    p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    p.add_argument("--registry", type=Path, default=Path("component-registry.json"))
    args = p.parse_args()
    keypath = Path(args.home) / "signing.key"
    if args.init_key:
        print("公鑰（可公開）：", new_key(keypath)); return
    key = Ed25519PrivateKey.from_private_bytes(keypath.read_bytes())
    url = os.environ.get("GELAND_PUBLIC_URL", "")
    require(url.startswith("https://") and urlsplit(url).path in ("", "/"), "必須設定 HTTPS GELAND_PUBLIC_URL")
    admins = [x.strip() for x in os.environ.get("GELAND_ADMINS", "").split(",") if x.strip()]
    require(admins, "必須指定最高管理者的 provider:subject，不可使用 email")
    oauth = {}
    for provider in ("discord", "google"):
        client, secret = os.environ.get(provider.upper() + "_CLIENT_ID"), os.environ.get(provider.upper() + "_CLIENT_SECRET")
        if client and secret:
            oauth[provider] = {"client_id": client, "client_secret": secret}
    require(args.registry.is_file(), "缺少已檢閱的元件登錄設定")
    service = Service(args.home, key, admins, url, oauth, json.loads(args.registry.read_text("utf-8")))
    server = ThreadingHTTPServer(("0.0.0.0", args.port), handler(service))
    server.daemon_threads = True
    print("GEland API listening on", args.port)
    server.serve_forever()


if __name__ == "__main__":
    main()
