"""Fail-closed package validation, catalog trust, component resolution and transactions."""
from __future__ import annotations
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.request
from .https import open_https
import zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MAX_FILE = 512 * 1024 * 1024
MAX_EXPANDED = 1024 * 1024 * 1024
VERSION = re.compile(r"[0-9]{8}GEland[0-9]+")
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")


class SafetyError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise SafetyError(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def atomic_json(path, value):
    path = no_links(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = no_links(path.with_name(path.name + ".tmp"))
    with open(tmp, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def read_json(path, default=None):
    path = Path(path)
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def safe_member(name):
    require(isinstance(name, str) and name and "\\" not in name and ":" not in name and "\x00" not in name, "封包路徑不安全")
    p = PurePosixPath(name)
    require(not p.is_absolute() and all(x not in ("", ".", "..") for x in name.split("/")), "封包路徑穿越")
    require(all(not x.endswith((" ", ".")) for x in p.parts), "封包路徑含不安全字尾")
    return p


def inspect_zip(data, allowed=None):
    require(len(data) <= MAX_FILE, "封包過大")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(0 < len(z.infolist()) <= 10000, "封包檔案數量不合法")
            total, names, result = 0, set(), {}
            for info in z.infolist():
                name = info.filename
                require(info.orig_filename == name and "\\" not in info.orig_filename, "封包檔名被作業系統正規化，拒絕不安全路徑")
                safe_member(name.rstrip("/") if info.is_dir() else name)
                require(not info.is_dir(), "封包不得含目錄項目")
                require(name.casefold() not in names, "封包檔名重複")
                names.add(name.casefold())
                require(stat.S_IFMT(info.external_attr >> 16) != stat.S_IFLNK, "封包不得含符號連結")
                require(not info.flag_bits & 1, "目前不支援加密 IPF；停止安裝")
                require(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "不支援的壓縮格式")
                require(0 <= info.file_size <= MAX_FILE, "解壓檔案過大")
                total += info.file_size
                require(total <= MAX_EXPANDED, "封包解壓總量過大")
                require(info.file_size <= max(info.compress_size, 1) * 1000, "封包壓縮比異常")
                if allowed is not None:
                    require(name in allowed, "封包含未授權檔案：" + name)
                result[name] = z.read(info)  # Includes ZIP CRC validation.
            return result
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as exc:
        raise SafetyError("IPF／ZIP 結構或 CRC 驗證失敗；未支援的原生 IPF 不會安裝") from exc


def validate_ipf(data, component):
    if component.get("ipf_profile"):
        from .ipf import validate_ge_ipf
        return validate_ge_ipf(data, component["ipf_profile"])
    files = inspect_zip(data)
    roots = component.get("resource_prefixes", [])
    require(roots and all(isinstance(x, str) and x for x in roots), "缺少允許的 IPF 資源範圍")
    for name in files:
        normalized = name.casefold()
        require(any(normalized.startswith(prefix.casefold()) for prefix in roots), "IPF 內含未授權資源：" + name)
        require(not normalized.endswith((".exe", ".dll", ".ies", ".bat", ".cmd", ".ps1")), "IPF 包含禁止資源")
    required = component.get("required_resources", [])
    require(required and all(x in files and files[x] for x in required), "IPF 缺少必要資源或為空")
    return files


def import_bundle(path, allowed_targets=None):
    """Inspect only; never extract an outer package to the game directory."""
    path = Path(path)
    require(path.stat().st_size <= MAX_FILE, "封包過大")
    if path.suffix.lower() == ".ipf":
        allowed = set(allowed_targets or ("dictionary.ipf", "ui00041.ipf"))
        dated = re.fullmatch(r"([A-Za-z0-9_-]+)_([0-9]{8}GEland[0-9]+)\.ipf", path.name)
        require(path.name in allowed or dated and dated[1] + ".ipf" in allowed, "直接匯入僅接受已登錄元件檔名")
        return {"version": dated[2] if dated else None, "files": {(dated[1] + ".ipf") if dated else path.name: path.read_bytes()}, "details": None}
    files = inspect_zip(path.read_bytes())
    dated = [n for n in files if re.fullmatch(r"dictionary_([0-9]{8}GEland[0-9]+)\.ipf", n)]
    require(len(dated) == 1, "找不到唯一日期版本 IPF")
    version = dated[0][11:-4]
    detail = version + "_本次修改明細.xlsx"
    require(set(files) == {"dictionary.ipf", dated[0], detail}, "正式整合 ZIP 必須恰含三個指定檔案")
    require(files["dictionary.ipf"] == files[dated[0]], "安裝 IPF 與日期備存內容不一致")
    workbook = inspect_zip(files[detail])
    require("[Content_Types].xml" in workbook and "xl/workbook.xml" in workbook, "修改明細不是有效 XLSX")
    return {"version": version, "files": {"dictionary.ipf": files["dictionary.ipf"]}, "details": files[detail]}


def validate_catalog(catalog):
    require(catalog.get("schema") == 1, "不支援的版本清單格式")
    components = catalog.get("components", {})
    require(isinstance(components, dict) and components, "元件清單為空")
    targets = set()
    for cid, c in components.items():
        require(SAFE_ID.fullmatch(cid), "元件 ID 無效")
        p = safe_member(c["target"])
        require(len(p.parts) == 2 and p.parts[0] == "ge" and p.suffix.lower() == ".ipf", "僅允許 ge 目錄下的 IPF")
        require(not re.fullmatch(r"(?:(?:ies|font|shared|xml)\d*|dictionary(?:\d+|_\d{8}geland\d+))\.ipf",p.name.casefold()), "禁止變更語系、原廠字典或日期備存元件")
        require(p.name.casefold() in {"dictionary.ipf", "ui00041.ipf"} or c.get("admin_approved") is True, "新增元件需要管理者核准")
        require(c["target"].casefold() not in targets, "元件目標路徑重複")
        targets.add(c["target"].casefold())
    versions = catalog.get("versions", [])
    ids = set()
    for v in versions:
        require(SAFE_ID.fullmatch(v["id"]) and v["id"] not in ids, "元件版本 ID 無效或重複")
        ids.add(v["id"])
        require(v["component"] in components and isinstance(v.get("game_builds"), list) and
                (v["game_builds"] or v.get("compatibility") == "unverified-build" or v["component"] == "text" and v.get("compatibility") == "unverified-text") and v.get("compatibility"), "元件相容資訊不足")
        require(re.fullmatch(r"[0-9a-f]{64}", v["sha256"]) and 0 < v["size"] <= MAX_FILE, "元件雜湊或大小無效")
        if v.get("validation_policy_id"):
            policy = catalog.get("policies", {}).get(v["validation_policy_id"])
            require(policy and sha256(canonical(policy)) == v["validation_policy_id"] and policy.get("target") == components[v["component"]]["target"], "元件資源驗證規則不存在或目標不符")
    releases = set()
    for r in catalog.get("releases", []):
        require(SAFE_ID.fullmatch(r["id"]) and r["id"] not in releases, "整體發布 ID 重複或無效")
        releases.add(r["id"])
        for cid, vid in r["components"].items():
            require(any(v["id"] == vid and v["component"] == cid for v in versions), "發布參照不存在的元件版本")
    require(catalog.get("recommended") is None or any(r["id"] == catalog["recommended"] and not r.get("withdrawn") for r in catalog.get("releases", [])), "推薦版本不存在或已下架")
    return catalog


def verify_catalog(envelope, public_key, minimum_sequence=0, now=None):
    try:
        payload = envelope["payload"]
        Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key, validate=True)).verify(
            base64.b64decode(envelope["signature"], validate=True), canonical(payload))
    except Exception as exc:
        raise SafetyError("版本清單簽章驗證失敗") from exc
    now = int(time.time()) if now is None else now
    require(payload["issued_at"] <= now + 300 and now < payload["expires_at"], "版本清單已過期或時間無效")
    require(payload["sequence"] >= minimum_sequence, "拒絕過舊的版本清單")
    return validate_catalog(payload)


def resolve(catalog, release_id, selected, game_build, installed=None, overrides=None, *, allowed_build_mismatches=()):
    validate_catalog(catalog)
    selected=list(selected)
    require(len(selected)==len(set(selected)), "同一元件不可重複選擇或下載")
    installed, overrides = installed or {}, overrides or {}
    release = next((r for r in catalog["releases"] if r["id"] == release_id), None)
    require(release is not None and not release.get("withdrawn"), "版本不存在或已下架")
    versions = {v["id"]: v for v in catalog["versions"]}
    result = {}
    for cid in selected:
        require(cid in catalog["components"], "未授權元件")
        require(catalog["components"][cid].get("publish_enabled", True), catalog["components"][cid].get("unavailable_reason", "此元件尚未開放安裝"))
        vid = overrides.get(cid, release["components"].get(cid))
        require(vid in versions, "找不到元件版本")
        v = versions[vid]
        require(v["component"] == cid and not v.get("withdrawn"), "元件已下架或類型不符")
        require(game_build in v["game_builds"] or v["id"] in allowed_build_mismatches, "遊戲版本不相容：" + cid)
        result[cid] = v
    # Unchecked installed components remain in the compatibility calculation.
    combined = dict(installed)
    combined.update({cid: v["id"] for cid, v in result.items()})
    compatibility = set()
    for cid, vid in combined.items():
        require(vid in versions, "已安裝元件來源未知，請先還原")
        v = versions[vid]
        require(not v.get("withdrawn") and (not v["game_builds"] or game_build in v["game_builds"] or
                cid in result and vid in allowed_build_mismatches), "保留元件已下架或不相容")
        if v["game_builds"]:
            compatibility.add(v["compatibility"])
    require(len(compatibility) <= 1, "元件相容群組不同，無法混用；請選擇相容版本")
    return result


def https_url(url, allowed_hosts):
    from urllib.parse import urlsplit
    p = urlsplit(url)
    require(p.scheme == "https" and p.hostname in allowed_hosts and p.port in (None, 443) and not p.username and not p.password, "下載來源未授權")
    return url


def download(url, allowed_hosts, expected_hash=None, expected_size=None):
    class Redirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            https_url(newurl, allowed_hosts)
            return super().redirect_request(req, fp, code, msg, headers, newurl)
    https_url(url, allowed_hosts)
    with open_https(url, Redirect, timeout=45) as response:
        data = response.read((expected_size if expected_size is not None else MAX_FILE) + 1)
    require(len(data) <= MAX_FILE, "下載過大")
    if expected_size is not None:
        require(len(data) == expected_size, "下載大小不符")
    if expected_hash is not None:
        require(sha256(data) == expected_hash, "下載 SHA-256 不符")
    return data


def no_links(path):
    path = Path(os.path.abspath(path))
    for p in [path, *path.parents]:
        if p.exists() or p.is_symlink():
            st = p.lstat()
            require(not p.is_symlink() and not getattr(st, "st_file_attributes", 0) & 0x400, "路徑含連結或 Windows reparse point")
    return path


def game_running(root, *, allowed_unknown_pids=(), unknown_pids=None):
    require(os.name == "nt", "僅支援 Windows 遊戲安裝")
    query = (
        "$ErrorActionPreference = 'Stop'; "
        "[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new(); "
        "$processes = @(Get-CimInstance Win32_Process -Filter \"Name='ge.exe' OR Name='ge64.exe' "
        "OR Name='ge_x64.exe' OR Name='geclient.exe' OR Name='geclient64.exe'\"); "
        "ConvertTo-Json -Compress -InputObject @($processes | Where-Object { "
        "$p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; $p -and $p.HasExited -ne $true "
        "} | Select-Object ProcessId,ExecutablePath)"
    )
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", query],
        capture_output=True, creationflags=0x08000000, timeout=15,
    )
    require(result.returncode == 0, "無法確認遊戲是否執行中")
    root = Path(root).resolve()
    unreadable = []
    for process in json.loads(result.stdout.decode("utf-8-sig")):
        executable = process["ExecutablePath"]
        if not executable:
            unreadable.append(process["ProcessId"])
            continue
        if Path(executable).resolve().is_relative_to(root):
            return True
    unconfirmed = sorted(set(unreadable) - set(allowed_unknown_pids))
    if unknown_pids is not None:
        unknown_pids.extend(unconfirmed)
    elif unconfirmed:
        pids = ", ".join(map(str, unconfirmed))
        raise SafetyError(f"出現尚未確認的同名遊戲程序（PID {pids}），請重新確認安裝")
    return False


def detect_build(root, catalog, *, allow_revision_change=False):
    root = no_links(root)
    require((root / "ge").is_dir(), "找不到遊戲 ge 資源目錄")
    matches, revision_matches, hashes = [], [], {}
    for b in catalog.get("game_builds", []):
        executable = b.get("exe_path")
        require(executable in ("release/ge.exe", "ge.exe"), "遊戲執行檔路徑未授權")
        expected = {executable: b["exe_sha256"], **b.get("fingerprints", {})}
        valid = True
        revision_changed = False
        for relative, digest in expected.items():
            safe_member(relative)
            require(relative not in {c["target"] for c in catalog["components"].values()}, "遊戲指紋不得依賴可變更的漢化元件")
            p = no_links(root / relative)
            if not p.is_file():
                valid = False; break
            if relative not in hashes:
                hashes[relative] = file_hash(p)
            if hashes[relative] != digest:
                if (allow_revision_change and relative == "updater.revision.txt"
                        and any(name.startswith("ge/") for name in b.get("fingerprints", {}))):
                    revision_changed = True
                else:
                    valid = False
                    break
        if valid:
            (revision_matches if revision_changed else matches).append(b["id"])
    if not matches:
        matches = revision_matches
    require(len(matches) == 1, "尚未支援此原廠遊戲版本，或指紋設定重複；請等待管理者驗證")
    return matches[0]


def discover_games():
    candidates = set()
    steam_roots = set()
    if os.name == "nt":
        import winreg
        for hive, key, value in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(hive, key) as reg:
                    steam_roots.add(Path(winreg.QueryValueEx(reg, value)[0]) / "steamapps")
            except OSError:
                pass
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        base = Path(os.environ.get(key, "C:/Program Files"))
        steam_roots.add(base / "Steam/steamapps")
    for steam in steam_roots:
        libraries = [steam]
        vdf = steam / "libraryfolders.vdf"
        if vdf.exists():
            for path in re.findall(r'"path"\s+"([^"]+)"', vdf.read_text("utf-8", errors="replace")):
                libraries.append(Path(path.replace("\\\\", "\\")) / "steamapps")
        for library in libraries:
            common = library / "common"
            if common.is_dir():
                for p in common.iterdir():
                    if (p / "ge").is_dir() and ((p / "ge.exe").is_file() or (p / "release/ge.exe").is_file()):
                        candidates.add(str(p))
    return sorted(candidates)


class Installer:
    def __init__(self, root, catalog, running=None, *, allow_unregistered=False, allowed_unknown_pids=()):
        self.root = no_links(root)
        self.catalog = validate_catalog(catalog)
        self.running = running if running is not None else lambda: game_running(self.root, allowed_unknown_pids=allowed_unknown_pids)
        self.unregistered = False
        try:
            self.build = detect_build(self.root, catalog, allow_revision_change=True)
        except SafetyError:
            if not allow_unregistered:
                raise
            self.build = self.unregistered_identity()
            self.unregistered = True
        revision = no_links(self.root / "updater.revision.txt")
        self.revision_hash = file_hash(revision) if revision.is_file() else None
        self.home = no_links(self.root / ".geland-manager")
        self.state_path = self.home / "state.json"

    def unregistered_identity(self):
        original = no_links(self.root / "ge/dictionary00000.ipf")
        exe = no_links(self.root / "release/ge.exe")
        if not exe.is_file():
            exe = no_links(self.root / "ge.exe")
        require(original.is_file() and exe.is_file(), "找不到國際服原廠字典或遊戲主程式")
        return "unregistered-" + sha256((file_hash(exe) + file_hash(original)).encode("ascii"))

    def permits_missing_target(self, cid):
        if self.unregistered:
            return self.catalog["components"][cid]["target"] == "ge/dictionary.ipf"
        return self.removes_overlay(cid)

    @contextlib.contextmanager
    def lock(self):
        self.check()
        self.home.mkdir(exist_ok=True)
        path = self.home / "install.lock"
        no_links(path)
        # OS byte-range lock is released on crash, unlike persistent lock files.
        f = open(path, "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                if not f.read(1):
                    f.write(b"0"); f.flush()
                f.seek(0)
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError as exc:
                    raise SafetyError("另一個安裝程序正在執行") from exc
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
        finally:
            f.close()

    def state(self):
        no_links(self.state_path)
        state = read_json(self.state_path)
        if state is not None:
            return state
        state = {"build": self.build, "components": {}, "hashes": {}}
        for cid in self.catalog["components"]:
            target = self.target(cid)
            if not target.is_file():
                continue
            digest = file_hash(target)
            known = [v for v in self.catalog["versions"] if not v.get("withdrawn") and v["component"] == cid and self.build in v["game_builds"] and v["sha256"] == digest]
            if len(known) == 1:
                state["components"][cid] = known[0]["id"]
                state["hashes"][cid] = digest
        return state

    def target(self, cid):
        require(cid in self.catalog["components"], "未授權元件")
        return no_links(self.root / self.catalog["components"][cid]["target"])

    def check(self):
        require(not self.running(), "遊戲執行中，請完全關閉後再操作")
        revision = no_links(self.root / "updater.revision.txt")
        current_revision = file_hash(revision) if revision.is_file() else None
        require(current_revision == self.revision_hash
                and (self.unregistered_identity() if self.unregistered else
                     detect_build(self.root, self.catalog, allow_revision_change=True)) == self.build,
                "操作期間遊戲版本已變更")

    def original_hash(self, cid):
        build = next(b for b in self.catalog["game_builds"] if b["id"] == self.build)
        h = build.get("originals", {}).get(cid)
        require(h and re.fullmatch(r"[0-9a-f]{64}", h), "此版本缺少經確認的原廠元件雜湊")
        return h

    def original(self, cid):
        return no_links(self.home / "originals" / self.build / (cid + ".ipf"))

    def original_source(self, cid):
        build = next(b for b in self.catalog["game_builds"] if b["id"] == self.build)
        return build.get("original_sources", {}).get(cid)

    def removes_overlay(self, cid):
        source = self.original_source(cid)
        return source is not None and source.get("mode") == "remove-overlay"

    def checked_source(self, cid):
        source = self.original_source(cid)
        require(source and source.get("restore_approved") is True, "缺少已通過遊戲實測的原廠還原來源")
        p = safe_member(source["path"])
        target_name = Path(self.catalog["components"][cid]["target"]).stem
        require(len(p.parts) == 2 and p.parts[0] == "ge" and re.fullmatch(re.escape(target_name) + r"[0-9]+\.ipf", p.name), "原廠還原來源路徑未授權")
        source_path = no_links(self.root / p)
        require(source_path.is_file() and file_hash(source_path) == self.original_hash(cid), "原廠還原來源雜湊不符")
        return source_path

    def ensure_original(self, cid, current_digest):
        original = self.original(cid)
        expected = self.original_hash(cid)
        if self.removes_overlay(cid):
            self.checked_source(cid)  # Original remains in place, including during restore.
        if not original.exists():
            if current_digest == expected:
                data = self.target(cid).read_bytes()
            else:
                data = self.checked_source(cid).read_bytes()
            original.parent.mkdir(parents=True, exist_ok=True)
            with open(original, "xb") as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
        require(file_hash(original) == expected, "原廠備份損壞")
        return original

    def recover(self):
        journal_path = no_links(self.home / "journal.json")
        journal = read_json(journal_path)
        if journal is None:
            return
        require(journal.get("build") == self.build, "復原交易的遊戲版本不同，請勿繼續安裝")
        # Never trust persisted target paths; resolve component IDs through the signed catalog.
        for cid, digest in journal["before"].items():
            self.target(cid)
            if digest is None:
                require(self.permits_missing_target(cid), "此元件不允許缺省覆蓋檔")
                continue
            backup = no_links(self.home / "transaction" / (cid + ".ipf"))
            require(backup.is_file() and file_hash(backup) == digest, "復原備份驗證失敗")
        self.check()
        for cid in journal["before"]:
            self.replace(self.target(cid), None if journal["before"][cid] is None else (self.home / "transaction" / (cid + ".ipf")).read_bytes())
        atomic_json(self.state_path, journal["state"])
        journal_path.unlink()

    def replace(self, target, data):
        no_links(target)
        if data is None:
            if not target.exists():
                return
            self.check()
            digest = file_hash(target)
            archive = no_links(self.home / "removed-overlays" / self.build / (target.stem + "-" + digest + ".ipf"))
            archive.parent.mkdir(parents=True, exist_ok=True)
            if archive.exists():
                require(file_hash(archive) == digest, "覆蓋層備份損壞")
                target.unlink()
            else:
                os.replace(target, archive)
            return
        tmp = no_links(target.with_name(target.name + ".geland-tmp"))
        try:
            with open(tmp, "wb") as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            self.check()
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink()

    def install(self, release_id, selected, fetch, overrides=None, *, allowed_build_mismatches=()):
        with self.lock():
            self.check()
            self.recover()
            state = self.state()
            # Refresh from actual bytes on every Install click. A persisted state is
            # a record, not proof that a manually replaced file is still that version.
            if self.unregistered:
                require(allowed_build_mismatches, "請先確認要覆蓋尚未登錄的遊戲版本")
                previous_state = state
                state = json.loads(json.dumps(state))
                for cid in selected:
                    target = self.target(cid)
                    state["components"].pop(cid, None)
                    state["hashes"].pop(cid, None)
                    if target.is_file():
                        require(0 < target.stat().st_size <= MAX_FILE, "本機元件檔案大小異常")
                        state["hashes"][cid] = file_hash(target)
            else:
                state = self.preflight(state, selected)
            plan = resolve(self.catalog, release_id, selected, self.build,
                           {} if self.unregistered else state["components"], overrides,
                           allowed_build_mismatches=allowed_build_mismatches)
            staged = {}
            for cid, v in plan.items():
                if state["components"].get(cid) == v["id"]:
                    require(file_hash(self.target(cid)) == v["sha256"], "已安裝元件遭外部修改")
                    continue
                data = fetch(v)
                require(len(data) == v["size"] and sha256(data) == v["sha256"], "元件下載完整性驗證失敗")
                policy = self.catalog.get("policies", {}).get(v.get("validation_policy_id"), self.catalog["components"][cid])
                validate_ipf(data, policy)
                staged[cid] = data
            new = json.loads(json.dumps(state))
            new["build"] = self.build
            for cid in staged:
                new["components"][cid] = plan[cid]["id"]
                new["hashes"][cid] = plan[cid]["sha256"]
                new.get("external_components", {}).pop(cid, None)
            self.transact(staged, state, new, rollback_state=previous_state if self.unregistered else None)
            if not staged:
                atomic_json(self.state_path, new)
            return list(staged)

    def preflight(self, state, selected):
        state = json.loads(json.dumps(state))
        changed_build = state["build"] != self.build
        map_only = set(selected) == {"map"}
        inspected = set(selected) | set(state["components"])
        if map_only and "text" in self.catalog["components"]:
            inspected.add("text")
        for cid in inspected:
            target = self.target(cid)
            digest = file_hash(target) if target.is_file() else None
            if map_only and cid == "text" and not any(
                    v["component"] == cid and v["sha256"] == digest
                    for v in self.catalog["versions"]):
                # An unrelated map-only transaction must not overwrite or adopt
                # another author's unregistered dictionary as our installed text.
                # Discard stale ownership claims, keeping bytes and backups intact.
                state["components"].pop(cid, None)
                state["hashes"].pop(cid, None)
                external = state.setdefault("external_components", {})
                if digest is not None and digest != self.original_hash(cid):
                    external[cid] = {"sha256": digest, "verified": False}
                else:
                    external.pop(cid, None)
                continue
            recorded = state["hashes"].get(cid) if cid in state["components"] else None if self.removes_overlay(cid) else self.original_hash(cid)
            compatible_record = any(v["id"] == state["components"].get(cid)
                                    and not v.get("withdrawn") and self.build in v["game_builds"]
                                    for v in self.catalog["versions"])
            if digest == recorded and (not changed_build or cid not in state["components"] or compatible_record):
                continue
            if digest == self.original_hash(cid) or digest is None and self.removes_overlay(cid):
                # Manual English restoration: no previous translation is required.
                state["components"].pop(cid, None)
                state["hashes"].pop(cid, None)
                continue
            known = [v for v in self.catalog["versions"] if v["component"] == cid
                     and not v.get("withdrawn") and self.build in v["game_builds"]
                     and v["sha256"] == digest]
            if len(known) != 1:
                # Replacing a user-owned overlay needs no claim about its author or
                # compatibility. The signed, immutable numbered original must still
                # be present; the actual overlay bytes are journalled for rollback.
                require(cid in selected and digest is not None and self.removes_overlay(cid),
                        "安裝前自動檢查：無法識別本機元件。僅能在原廠底檔完整時替換已選取的覆蓋檔；"
                        "請將需要替換的元件加入待安裝，或確認原廠遊戲檔案完整。")
                require(0 < target.stat().st_size <= MAX_FILE, "本機覆蓋檔大小異常，停止安裝")
                self.checked_source(cid)
                original = self.original(cid)
                if original.exists():
                    require(file_hash(original) == self.original_hash(cid), "原廠備份損壞")
                state["components"][cid] = "local-unverified-" + digest
                state["hashes"][cid] = digest
                continue
            version = known[0]
            policy = self.catalog.get("policies", {}).get(version.get("validation_policy_id"), self.catalog["components"][cid])
            validate_ipf(target.read_bytes(), policy)
            # A translated file must never become the original backup.
            original = self.original(cid)
            if original.exists():
                require(file_hash(original) == self.original_hash(cid), "原廠備份損壞")
            else:
                self.checked_source(cid)
            state["components"][cid] = version["id"]
            state["hashes"][cid] = digest
            state.get("external_components", {}).pop(cid, None)
        return state

    def restore(self, selected):
        require(not self.unregistered, "尚未登錄此版本的原廠還原來源")
        with self.lock():
            self.check(); self.recover()
            state = self.state()
            require(state["build"] == self.build, "不可還原其他遊戲版本的原廠備份")
            new = json.loads(json.dumps(state))
            staged = {}
            for cid in selected:
                self.target(cid)
                if cid not in state["components"]:
                    continue
                require(file_hash(self.target(cid)) == state["hashes"].get(cid), "已安裝檔案遭外部修改")
                p = self.ensure_original(cid, state["hashes"][cid])
                require(p.is_file() and file_hash(p) == self.original_hash(cid), "沒有相容且完整的原廠備份")
                staged[cid] = None if self.removes_overlay(cid) else p.read_bytes()
                new["components"].pop(cid, None); new["hashes"].pop(cid, None)
            self.transact(staged, state, new)
            return list(staged)

    def transact(self, staged, state, new, *, rollback_state=None):
        if not staged:
            return
        transaction = no_links(self.home / "transaction")
        transaction.mkdir(exist_ok=True)
        before = {}
        for cid in staged:
            target = self.target(cid)
            require(target.is_file() or not target.exists() and self.permits_missing_target(cid), "目標原廠元件不存在；停止安裝")
            digest = file_hash(target) if target.exists() else None
            if self.unregistered:
                expected = state["hashes"].get(cid)
            else:
                expected = state["hashes"].get(cid) if cid in state["components"] else None if self.removes_overlay(cid) and digest is None else self.original_hash(cid)
            require(digest == expected, "原檔來源未知或遭修改，無法建立安全備份")
            if not self.unregistered:
                self.ensure_original(cid, digest)
            if digest is not None:
                backup = no_links(transaction / (cid + ".ipf"))
                with open(backup, "wb") as f:
                    f.write(target.read_bytes()); f.flush(); os.fsync(f.fileno())
            before[cid] = digest
        atomic_json(self.home / "journal.json", {"build": self.build, "before": before, "state": state if rollback_state is None else rollback_state})
        try:
            for cid, data in staged.items():
                self.replace(self.target(cid), data)
            atomic_json(self.state_path, new)
            (self.home / "journal.json").unlink()
        except BaseException:
            self.recover()
            raise
        # The numbered map replaces an original archive. Keep its verified
        # original backup, but discard the completed transaction's extra copy.
        # Cleanup failure must not turn a committed installation into a failure.
        if "map" in staged and not self.unregistered:
            try:
                no_links(transaction / "map.ipf").unlink(missing_ok=True)
            except OSError:
                pass
