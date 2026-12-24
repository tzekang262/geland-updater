"""HTTPS API client and per-deployment catalog rollback protection."""
import base64
import hashlib
import json
import os
from pathlib import Path
import urllib.error
import urllib.request
from .https import open_https
from urllib.parse import urlsplit
from .core import SafetyError, atomic_json, canonical, download, https_url, read_json, verify_catalog


class APIError(SafetyError):
    def __init__(self,message,status):
        super().__init__(message); self.status=status


class Client:
    def __init__(self, config, home=None):
        self.config = config
        self.base = config.get("api", "").rstrip("/")
        self.hosts = config.get("download_hosts", [])
        self.home = Path(home or os.environ.get("GELAND_CLIENT_HOME") or Path(os.environ.get("LOCALAPPDATA", Path.home())) / "GElandManager")
        self.home.mkdir(parents=True, exist_ok=True)
        self.token = ""  # Optional Windows per-user DPAPI persistence.

    def request(self, path, payload=None, raw=None):
        if not self.base:
            raise SafetyError("尚未配置正式發布服務；請先完成部署設定")
        https_url(self.base + path, [urlsplit(self.base).hostname])
        data = raw if raw is not None else canonical(payload) if payload is not None else None
        headers = {"User-Agent": "GElandManager/0.1", "Content-Type": "application/octet-stream" if raw is not None else "application/json"}
        if path == "/catalog":
            headers["X-GEland-Catalog"] = "optional-all-builds"
        if raw is not None:
            headers["X-Content-SHA256"] = hashlib.sha256(raw).hexdigest()
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        # Never forward authenticated requests through redirects.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                raise SafetyError("API 不允許重新導向")
        try:
            with open_https(urllib.request.Request(self.base + path, data=data, headers=headers), NoRedirect, timeout=60) as response:
                result = response.read(8 * 1024 * 1024 + 1)
                if len(result) > 8 * 1024 * 1024:
                    raise SafetyError("API 回應過大")
                return json.loads(result)
        except urllib.error.HTTPError as exc:
            try:
                error = json.loads(exc.read(4096)).get("error", "伺服器拒絕請求")
            except (ValueError, AttributeError):
                error = "伺服器拒絕請求"
            raise APIError(error,exc.code) from exc

    def session_identity(self):
        return self.base + self.config.get("public_key", "")

    def restore_session(self):
        from .session_store import load
        self.token = load(self.home,self.session_identity()) if self.base else ""
        return bool(self.token)

    def remember_session(self):
        from .session_store import save
        if self.token and self.base: save(self.home,self.session_identity(),self.token)

    def forget_session(self):
        from .session_store import forget
        forget(self.home,self.session_identity())

    def catalog_document(self):
        key = self.config.get("public_key", "")
        identity = hashlib.sha256((self.base + key).encode()).hexdigest()
        state_path = self.home / (identity + ".trust.json")
        state = read_json(state_path, {"sequence": 0})
        envelope = self.request("/catalog")
        cat = verify_catalog(envelope, key, state["sequence"])
        atomic_json(state_path, {"sequence": cat["sequence"]})
        return envelope, cat

    def catalog(self):
        return self.catalog_document()[1]

    def fetch(self, version):
        return download(version["url"], self.hosts, version["sha256"], version["size"])

    def start_login(self, provider, link=False):
        import secrets
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        return self.request("/auth/start", {"provider": provider, "challenge": challenge, "link": link}), verifier
