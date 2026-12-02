"""SQLite-backed publishing service. All mutations authorize on the server."""
from __future__ import annotations
import base64
import contextlib
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import threading
import time
from urllib.parse import urlencode
import urllib.request
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption
from .core import (SafetyError, canonical, file_hash, inspect_zip, require, sha256,
                   validate_catalog, validate_ipf, SAFE_ID)

DEFAULT_COMPONENTS = {
    "text": {"name": "文字漢化", "target": "ge/dictionary.ipf", "resource_prefixes": ["dictionary/"], "required_resources": ["dictionary/dictionary_local.xml"]},
    "map": {"name": "世界地圖", "target": "ge/ui00041.ipf", "resource_prefixes": ["ui/"], "required_resources": ["ui/worldmap.xml"]},
}
MARKET = {"id": "market", "name": "GEland 市場物品查詢", "icon": "⚜", "description": "查詢物品中文、英文與歷史譯名", "type": "web", "url": "https://tzekang262.github.io/geland-market/", "version": "", "notes": "", "order": 0, "active": True}
PROVIDERS = {
    "discord": {"authorize": "https://discord.com/oauth2/authorize", "token": "https://discord.com/api/oauth2/token", "user": "https://discord.com/api/users/@me", "scope": "identify"},
    "google": {"authorize": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token", "user": "https://openidconnect.googleapis.com/v1/userinfo", "scope": "openid profile"},
}


def digest(value):
    return sha256(value.encode())


def new_key(path):
    path = Path(path)
    require(not path.exists(), "簽章金鑰已存在，不可覆蓋")
    key = Ed25519PrivateKey.generate()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption()))
    return base64.b64encode(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()


class Service:
    def __init__(self, home, key, admin_subjects=(), public_url="https://localhost", oauth=None, components=None):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "files").mkdir(exist_ok=True)
        self.db_path = self.home / "service.db"
        self.key = key
        self.admin_subjects = set(admin_subjects)
        self.public_url = public_url.rstrip("/")
        self.oauth = oauth or {}
        self.mutex = threading.RLock()
        with self.db() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS identities(provider TEXT, subject TEXT, uid TEXT, PRIMARY KEY(provider,subject));
                CREATE TABLE IF NOT EXISTS sessions(hash TEXT PRIMARY KEY, uid TEXT, expires INTEGER);
                CREATE TABLE IF NOT EXISTS grants(uid TEXT PRIMARY KEY, payload TEXT);
                CREATE TABLE IF NOT EXISTS invites(hash TEXT PRIMARY KEY, payload TEXT, expires INTEGER, used INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS artifacts(hash TEXT, uid TEXT, component TEXT, size INTEGER, kind TEXT, PRIMARY KEY(hash,uid,component,kind));
                CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, time INTEGER, uid TEXT, action TEXT, detail TEXT);
                CREATE TABLE IF NOT EXISTS flows(state TEXT PRIMARY KEY, provider TEXT, challenge TEXT, verifier TEXT, expires INTEGER, link_uid TEXT, uid TEXT, complete INTEGER DEFAULT 0);
            ''')
            if db.execute("SELECT value FROM settings WHERE key='catalog'").fetchone() is None:
                catalog = {"schema": 1, "sequence": 1, "components": components or DEFAULT_COMPONENTS, "game_builds": [], "versions": [], "releases": [], "recommended": None, "tools": [MARKET]}
                validate_catalog(catalog)
                db.execute("INSERT INTO settings VALUES('catalog',?)", (json.dumps(catalog),))

    @contextlib.contextmanager
    def db(self):
        db = sqlite3.connect(self.db_path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def log(self, db, uid, action, detail):
        db.execute("INSERT INTO audit(time,uid,action,detail) VALUES(?,?,?,?)", (int(time.time()), uid, action, json.dumps(detail, ensure_ascii=False)))

    def catalog(self, db=None):
        if db is None:
            with self.db() as connection:
                return self.catalog(connection)
        return json.loads(db.execute("SELECT value FROM settings WHERE key='catalog'").fetchone()[0])

    def save_catalog(self, db, cat):
        validate_catalog(cat)
        cat["sequence"] += 1
        db.execute("UPDATE settings SET value=? WHERE key='catalog'", (json.dumps(cat, ensure_ascii=False),))

    def signed_catalog(self):
        cat = self.catalog()
        cat.update(issued_at=int(time.time()), expires_at=int(time.time()) + 3600)
        return {"payload": cat, "signature": base64.b64encode(self.key.sign(canonical(cat))).decode()}

    def session(self, uid):
        token = secrets.token_urlsafe(32)
        with self.db() as db:
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), uid, int(time.time()) + 8 * 3600))
        return token

    def user(self, token, db=None):
        if db is None:
            with self.db() as connection:
                return self.user(token, connection)
        row = db.execute("SELECT uid FROM sessions WHERE hash=? AND expires>?", (digest(token), int(time.time()))).fetchone()
        require(row is not None, "登入已失效")
        uid = row[0]
        admin = any(f'{r[0]}:{r[1]}' in self.admin_subjects for r in db.execute("SELECT provider,subject FROM identities WHERE uid=?", (uid,)))
        row = db.execute("SELECT payload FROM grants WHERE uid=?", (uid,)).fetchone()
        grant = json.loads(row[0]) if row else {}
        if grant.get("expires", 0) <= time.time() or grant.get("revoked"):
            grant = {}
        return {"uid": uid, "admin": admin, "grant": grant}

    def authorize(self, token, component=None, admin=False, db=None):
        u = self.user(token, db)
        require(u["admin"] or (not admin and component in u["grant"].get("components", [])), "未獲授權或作者權限已到期")
        return u

    def invite(self, token, payload):
        with self.db() as db:
            u = self.authorize(token, admin=True, db=db)
            require(isinstance(payload.get("name"), str) and 0 < len(payload["name"]) <= 80, "作者名稱無效")
            require(time.time() < payload["redeem_by"] <= time.time() + 365 * 86400 and payload["expires"] > time.time(), "授權期限無效")
            cat = self.catalog(db)
            require(payload.get("components") and all(c in cat["components"] for c in payload["components"]), "授權元件無效")
            code = secrets.token_urlsafe(24)
            db.execute("INSERT INTO invites(hash,payload,expires) VALUES(?,?,?)", (digest(code), json.dumps(payload), payload["redeem_by"]))
            self.log(db, u["uid"], "invite.create", {k: v for k, v in payload.items() if k != "code"})
            return {"code": code}  # Only returned once; database stores SHA-256.

    def redeem(self, token, code):
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            u = self.user(token, db)
            row = db.execute("SELECT payload FROM invites WHERE hash=? AND used=0 AND expires>?", (digest(code), int(time.time()))).fetchone()
            require(row is not None, "授權碼無效、已使用或已過期")
            p = json.loads(row[0])
            require(p["expires"] > time.time(), "作者權限已到期")
            db.execute("UPDATE invites SET used=1 WHERE hash=?", (digest(code),))
            db.execute("INSERT OR REPLACE INTO grants VALUES(?,?)", (u["uid"], json.dumps(p)))
            self.log(db, u["uid"], "invite.redeem", {})
            return {"ok": True}

    def update_grant(self, token, uid, payload):
        with self.db() as db:
            u = self.authorize(token, admin=True, db=db)
            require(db.execute("SELECT 1 FROM grants WHERE uid=?", (uid,)).fetchone() is not None, "作者不存在")
            require(all(c in self.catalog(db)["components"] for c in payload.get("components", [])), "授權元件不存在")
            require(isinstance(payload.get("expires"), (int, float)) and isinstance(payload.get("name"), str), "授權資料無效")
            db.execute("UPDATE grants SET payload=? WHERE uid=?", (json.dumps(payload), uid))
            self.log(db, u["uid"], "grant.update", {"uid": uid, "grant": payload})
            return {"ok": True}

    def upload(self, token, cid, data, kind="ipf"):
        with self.db() as db:
            u = self.authorize(token, cid, db=db)
            cat = self.catalog(db)
            if cid != "manager":
                require(cid in cat["components"], "元件不存在")
                require(cat["components"][cid].get("publish_enabled", True), cat["components"][cid].get("unavailable_reason", "此元件尚未開放發布"))
            if cid == "manager":
                require(u["admin"] and kind == "exe" and len(data) > 64 and data[:2] == b"MZ", "管理器 EXE 只允許管理者上傳")
                offset = int.from_bytes(data[60:64], "little")
                require(data[offset:offset + 4] == b"PE\0\0", "EXE 的 PE 結構無效")
            elif kind == "ipf":
                require(cid in cat["components"], "元件不存在")
                validate_ipf(data, cat["components"][cid])
            else:
                require(kind == "xlsx", "上傳類型無效")
                files = inspect_zip(data)
                require("xl/workbook.xml" in files and "[Content_Types].xml" in files, "不是有效 XLSX")
            h = sha256(data)
            path = self.home / "files" / h
            # Concurrent equal-content uploads never truncate the active blob.
            try:
                with open(path, "xb") as f:
                    f.write(data); f.flush(); os.fsync(f.fileno())
            except FileExistsError:
                require(file_hash(path) == h, "伺服器檔案損壞")
            db.execute("INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?,?)", (h, u["uid"], cid, len(data), kind))
            self.log(db, u["uid"], "artifact.upload", {"sha256": h, "component": cid, "size": len(data), "kind": kind})
            return {"sha256": h, "size": len(data)}

    def publish(self, token, request):
        with self.mutex, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            u = self.user(token, db)
            cat = self.catalog(db)
            rid = request["id"]
            require(SAFE_ID.fullmatch(rid) and not any(r["id"] == rid for r in cat["releases"]), "發布版本無效或已存在")
            require(isinstance(request.get("notes", ""), str) and len(request.get("notes", "")) <= 20000, "備註過長")
            base = next((r for r in cat["releases"] if r["id"] == request.get("base")), None)
            require(not request.get("base") or base is not None and not base.get("withdrawn"), "沿用來源不存在或已下架")
            inherited = dict(base["components"]) if base else {}
            updates = request.get("updates", {})
            require(updates, "沒有更新元件")
            pending = not (u["admin"] or u["grant"].get("direct_publish") is True)
            builds = request.get("game_builds", [])
            require(builds and all(any(b["id"] == x for b in cat["game_builds"]) for x in builds), "適用遊戲版本尚未驗證")
            compatibility = request.get("compatibility", "")
            require(SAFE_ID.fullmatch(compatibility), "相容群組無效")
            for cid, h in updates.items():
                self.authorize(token, cid, db=db)
                require(cid in cat["components"] and cat["components"][cid].get("publish_enabled", True), "此元件尚未製作或已停止發布")
                artifact = db.execute("SELECT * FROM artifacts WHERE hash=? AND uid=? AND component=? AND kind='ipf'", (h, u["uid"], cid)).fetchone()
                require(artifact is not None, "檔案尚未上傳或不屬於此作者及元件")
                require(file_hash(self.home / "files" / h) == h, "發布檔案雜湊不符")
                vid = rid + "." + cid
                require(SAFE_ID.fullmatch(vid), "元件版本名稱過長")
                cat["versions"].append({"id": vid, "component": cid, "version": rid, "author_id": u["uid"], "author": "GEland" if u["admin"] else u["grant"]["name"], "sha256": h, "size": artifact["size"], "url": self.public_url + "/files/" + h, "game_builds": builds, "compatibility": compatibility, "published_at": int(time.time()), "notes": request.get("notes", ""), "withdrawn": pending})
                inherited[cid] = vid
            for cid, vid in inherited.items():
                v = next(v for v in cat["versions"] if v["id"] == vid)
                require(v["compatibility"] == compatibility and all(b in v["game_builds"] for b in builds), "沿用元件相容性不符")
                require(not v.get("withdrawn") or cid in updates, "沿用元件已下架")
            details = request.get("details")
            if details:
                require(db.execute("SELECT 1 FROM artifacts WHERE hash=? AND uid=? AND kind='xlsx'", (details, u["uid"])).fetchone() is not None, "修改明細未上傳")
            release = {"id": rid, "author_id": u["uid"], "author": "GEland" if u["admin"] else u["grant"]["name"], "components": inherited, "notes": request.get("notes", ""), "published_at": int(time.time()), "withdrawn": pending, "pending": pending, "details": self.public_url + "/files/" + details if details else None}
            cat["releases"].append(release)
            self.save_catalog(db, cat)
            self.log(db, u["uid"], "release.submit" if pending else "release.publish", release)
            return release

    def release_action(self, token, rid, action, notes=None):
        with self.mutex, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            u = self.user(token, db)
            cat = self.catalog(db)
            r = next((r for r in cat["releases"] if r["id"] == rid), None)
            require(r is not None, "版本不存在")
            own = r["author_id"] == u["uid"]
            if action == "notes":
                require(u["admin"] or own and u["grant"].get("edit_notes") is True, "無權修改此版本備註")
                require(isinstance(notes, str) and len(notes) <= 20000, "備註無效")
                r["notes"] = notes
                for v in cat["versions"]:
                    if v["id"] in r["components"].values() and v["author_id"] == r["author_id"] and v["version"] == rid:
                        v["notes"] = notes
            elif action in ("withdraw", "approve"):
                require(u["admin"] or action == "withdraw" and own and u["grant"].get("withdraw") is True, "無權執行此版本操作")
                r["withdrawn"] = action == "withdraw"
                r["pending"] = False
                affected = set()
                for v in cat["versions"]:
                    if v["version"] == rid and v["author_id"] == r["author_id"]:
                        v["withdrawn"] = r["withdrawn"]
                        affected.add(v["id"])
                if action == "withdraw":
                    for other in cat["releases"]:
                        if affected.intersection(other["components"].values()):
                            other["withdrawn"] = True
                    if any(x["id"] == cat["recommended"] and x["withdrawn"] for x in cat["releases"]):
                        cat["recommended"] = None
                else:
                    require(all(not next(v for v in cat["versions"] if v["id"] == vid)["withdrawn"] for vid in r["components"].values()), "沿用元件已下架，無法核准")
            elif action == "recommend":
                require(u["admin"] and not r["withdrawn"], "僅管理者可推薦已發布版本")
                cat["recommended"] = rid
            else:
                raise SafetyError("操作無效")
            self.save_catalog(db, cat)
            self.log(db, u["uid"], "release." + action, {"id": rid, "notes": notes})
            return {"ok": True}

    def configure(self, token, kind, payload):
        with self.mutex, self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            u = self.authorize(token, admin=True, db=db)
            cat = self.catalog(db)
            if kind == "tools":
                require(isinstance(payload, list) and len(payload) <= 100, "工具清單無效")
                seen = set()
                for t in payload:
                    from urllib.parse import urlsplit
                    p = urlsplit(t["url"])
                    require(p.scheme == "https" and p.hostname and not p.username and not p.password, "工具網址僅允許 HTTPS")
                    require(t["type"] in ("web", "download") and SAFE_ID.fullmatch(t["id"]) and t["id"] not in seen, "工具類型或 ID 無效")
                    require(isinstance(t["order"], int) and isinstance(t["active"], bool) and 0 < len(t["name"]) <= 100, "工具資料無效")
                    seen.add(t["id"])
                cat["tools"] = payload
            elif kind == "game_builds":
                require(isinstance(payload, list), "遊戲版本清單無效")
                for b in payload:
                    require(SAFE_ID.fullmatch(b["id"]) and b["exe_path"] in ("ge.exe", "release/ge.exe"), "遊戲指紋設定無效")
                    require(len(b["exe_sha256"]) == 64 and all(c in "0123456789abcdef" for c in b["exe_sha256"]), "遊戲 EXE SHA-256 無效")
                    require(all(c in cat["components"] and len(h) == 64 and all(x in "0123456789abcdef" for x in h) for c, h in b["originals"].items()), "原廠元件雜湊無效")
                require(len({b["id"] for b in payload}) == len(payload), "遊戲版本 ID 重複")
                # Fingerprints used by published artifacts are immutable.
                for old in cat["game_builds"]:
                    require(old in payload, "不得移除或變更既有遊戲版本指紋")
                cat[kind] = payload
            elif kind == "components":
                require(isinstance(payload, dict), "元件設定無效")
                for cid, old in cat["components"].items():
                    updated = payload.get(cid)
                    require(isinstance(updated, dict), "已登錄元件不可移除")
                    mutable = {"publish_enabled", "unavailable_reason"}
                    require({k: v for k, v in updated.items() if k not in mutable} == {k: v for k, v in old.items() if k not in mutable}, "已登錄元件規則不可變更，請使用新元件 ID")
                    require(isinstance(updated.get("publish_enabled", True), bool) and isinstance(updated.get("unavailable_reason", ""), str), "元件發布狀態無效")
                cat[kind] = payload
            elif kind == "manager_update":
                require(SAFE_ID.fullmatch(payload["version"]), "管理器版本無效")
                h = payload["sha256"]
                artifact = db.execute("SELECT size FROM artifacts WHERE hash=? AND uid=? AND component='manager' AND kind='exe'", (h, u["uid"])).fetchone()
                require(artifact is not None, "管理器 EXE 尚未上傳")
                require(file_hash(self.home / "files" / h) == h, "管理器 EXE 雜湊不符")
                cat[kind] = {"version": payload["version"], "sha256": h, "size": artifact[0], "url": self.public_url + "/files/" + h}
            else:
                raise SafetyError("設定類型無效")
            self.save_catalog(db, cat)
            self.log(db, u["uid"], "settings." + kind, payload)
            return {"ok": True}

    def admin_data(self, token):
        with self.db() as db:
            self.authorize(token, admin=True, db=db)
            return {"authors": [{"uid": r[0], **json.loads(r[1])} for r in db.execute("SELECT * FROM grants")], "audit": [dict(r) for r in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT 200")]}

    def oauth_start(self, provider, challenge, link_token=None):
        require(provider in PROVIDERS and provider in self.oauth, "此登入服務尚未設定")
        require(isinstance(challenge, str) and len(challenge) == 43 and all(c.isalnum() or c in "-_" for c in challenge), "登入驗證碼無效")
        link_uid = self.user(link_token)["uid"] if link_token else None
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        pkce = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        with self.db() as db:
            db.execute("DELETE FROM flows WHERE expires<?", (int(time.time()),))
            db.execute("INSERT INTO flows(state,provider,challenge,verifier,expires,link_uid) VALUES(?,?,?,?,?,?)", (state, provider, challenge, verifier, int(time.time()) + 300, link_uid))
        cfg = self.oauth[provider]
        return {"flow": state, "url": PROVIDERS[provider]["authorize"] + "?" + urlencode({"client_id": cfg["client_id"], "redirect_uri": self.public_url + "/auth/callback/" + provider, "response_type": "code", "scope": PROVIDERS[provider]["scope"], "state": state, "code_challenge": pkce, "code_challenge_method": "S256", "prompt": "consent"})}

    def oauth_callback(self, provider, state, code):
        require(provider in PROVIDERS and provider in self.oauth, "登入來源無效")
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM flows WHERE state=? AND provider=? AND complete=0 AND expires>?", (state, provider, int(time.time()))).fetchone()
            require(row is not None, "登入狀態無效或已使用")
            db.execute("UPDATE flows SET complete=-1 WHERE state=?", (state,))
        cfg, spec = self.oauth[provider], PROVIDERS[provider]
        body = urlencode({"client_id": cfg["client_id"], "client_secret": cfg["client_secret"], "grant_type": "authorization_code", "code": code, "redirect_uri": self.public_url + "/auth/callback/" + provider, "code_verifier": row["verifier"]}).encode()
        with urllib.request.urlopen(urllib.request.Request(spec["token"], data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}), timeout=20) as response:
            tokens = json.load(response)
        with urllib.request.urlopen(urllib.request.Request(spec["user"], headers={"Authorization": "Bearer " + tokens["access_token"]}), timeout=20) as response:
            identity = json.load(response)
        subject = str(identity["id" if provider == "discord" else "sub"])
        return self.complete_identity(provider, subject, row)

    def complete_identity(self, provider, subject, flow):
        """Only called after provider token exchange; never merges accounts by email."""
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT uid FROM identities WHERE provider=? AND subject=?", (provider, subject)).fetchone()
            uid = flow["link_uid"] or (existing[0] if existing else secrets.token_urlsafe(18))
            require(existing is None or existing[0] == uid, "此登入身分已綁定其他帳號，無法合併")
            db.execute("INSERT OR IGNORE INTO identities VALUES(?,?,?)", (provider, subject, uid))
            db.execute("UPDATE flows SET uid=?,complete=1,verifier='' WHERE state=? AND complete=-1", (uid, flow["state"]))
            self.log(db, uid, "identity.link" if flow["link_uid"] else "identity.login", {"provider": provider, "subject": subject})
        return uid

    def poll(self, state, verifier):
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM flows WHERE state=? AND expires>?", (state, int(time.time()))).fetchone()
            require(row is not None and secrets.compare_digest(row["challenge"], challenge), "登入驗證無效或已過期")
            if row["complete"] != 1:
                return {"pending": True}
            db.execute("DELETE FROM flows WHERE state=?", (state,))
            uid = row["uid"]
        return {"token": self.session(uid)}
