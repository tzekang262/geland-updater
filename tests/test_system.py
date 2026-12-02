import base64
import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import urllib.request
import urllib.error
import zipfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from geland.core import (Installer, SafetyError, canonical, detect_build, file_hash,
    import_bundle, inspect_zip, resolve, sha256, validate_catalog, validate_ipf, verify_catalog)
from geland.service import Service, DEFAULT_COMPONENTS, digest
from geland.server import handler
from http.server import ThreadingHTTPServer


def archive(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def ipf(cid, value):
    return archive({"dictionary/dictionary_local.xml" if cid == "text" else "ui/worldmap.xml": value})


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "game"; (self.root / "ge").mkdir(parents=True)
        (self.root / "ge.exe").write_bytes(b"fake game executable - test fixture only")
        self.original = {cid: ipf(cid, "original " + cid) for cid in ("text", "map")}
        self.payloads = {}
        self.cat = {"schema": 1, "sequence": 1, "components": copy.deepcopy(DEFAULT_COMPONENTS), "game_builds": [{"id": "test-build", "exe_path": "ge.exe", "exe_sha256": file_hash(self.root / "ge.exe"), "originals": {cid: sha256(data) for cid, data in self.original.items()}}], "versions": [], "releases": [], "recommended": "r2", "tools": []}
        for cid, data in self.original.items():
            (self.root / self.cat["components"][cid]["target"]).write_bytes(data)
        for vid, cid, author in (("t1", "text", "A"), ("m1", "map", "A"), ("t2", "text", "A"), ("tb", "text", "B")):
            data = ipf(cid, vid); self.payloads[vid] = data
            self.cat["versions"].append({"id": vid, "component": cid, "version": vid, "author": author, "author_id": author, "sha256": sha256(data), "size": len(data), "url": "https://example.com/" + vid, "game_builds": ["test-build"], "compatibility": "group1", "withdrawn": False, "published_at": 1, "notes": vid})
        for rid, components in (("r1", {"text": "t1", "map": "m1"}), ("r2", {"text": "t2", "map": "m1"}), ("rb", {"text": "tb", "map": "m1"})):
            self.cat["releases"].append({"id": rid, "components": components, "author": "A", "author_id": "A", "withdrawn": False, "published_at": 1, "notes": rid})
        self.installer = Installer(self.root, self.cat, running=lambda: False)
        self.installer.home.mkdir()
        self.fetches = []

    def fetch(self, v):
        self.fetches.append(v["id"])
        return self.payloads[v["id"]]

    def install(self, rid="r1", selected=("text", "map"), overrides=None):
        return self.installer.install(rid, selected, self.fetch, overrides)

    def assert_file(self, cid, data):
        self.assertEqual((self.root / self.cat["components"][cid]["target"]).read_bytes(), data)


class InstallTests(Fixture):
    def test_initial_install_backups_and_state(self):
        self.assertEqual(self.install(), ["text", "map"])
        self.assert_file("text", self.payloads["t1"])
        self.assertEqual(self.installer.original("text").read_bytes(), self.original["text"])
        self.assertEqual(self.installer.state()["components"], {"text": "t1", "map": "m1"})

    def test_text_update_reuses_map_no_download(self):
        self.install(); self.fetches.clear()
        self.assertEqual(self.install("r2"), ["text"])
        self.assertEqual(self.fetches, ["t2"])
        self.assert_file("map", self.payloads["m1"])
        self.assertEqual(self.installer.original("text").read_bytes(), self.original["text"])

    def test_selected_only_and_unchecked_retained(self):
        self.install(selected=["map"])
        self.assert_file("text", self.original["text"])
        self.install("r2", ["text"])
        self.assert_file("map", self.payloads["m1"])

    def test_whole_and_single_component_rollback(self):
        self.install("r2"); self.install("r1")
        self.assert_file("text", self.payloads["t1"])
        self.install("r2"); self.install("r2", ["text"], {"text": "t1"})
        self.assert_file("text", self.payloads["t1"])
        self.assert_file("map", self.payloads["m1"])

    def test_historical_version_keeps_its_verified_resource_policy(self):
        from geland.core import canonical
        policy = copy.deepcopy(self.cat['components']['text'])
        policy_id = sha256(canonical(policy)); self.cat['policies'] = {policy_id: policy}
        for version in self.cat['versions']:
            if version['component'] == 'text': version['validation_policy_id'] = policy_id
        self.cat['components']['text']['required_resources'] = ['dictionary/future-layout.xml']
        self.install('r2', ['text']); self.install('r1', ['text'])
        self.assert_file('text', self.payloads['t1'])

    def test_restore_originals_and_preserve_unselected(self):
        self.install("r2"); self.installer.restore(["text"])
        self.assert_file("text", self.original["text"])
        self.assert_file("map", self.payloads["m1"])
        self.installer.restore(["map"])
        self.assert_file("map", self.original["map"])

    def test_download_failure_changes_nothing(self):
        def fetch(v):
            if v["component"] == "map":
                raise OSError("network failure")
            return self.fetch(v)
        with self.assertRaises(OSError):
            self.installer.install("r1", ["text", "map"], fetch)
        for cid, data in self.original.items():
            self.assert_file(cid, data)

    def test_write_failure_rolls_back_all(self):
        replace = self.installer.replace
        calls = 0
        def fail_once(target, data):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated disk full")
            replace(target, data)
        with patch.object(self.installer, "replace", fail_once), self.assertRaises(OSError):
            self.install()
        for cid, data in self.original.items():
            self.assert_file(cid, data)
        self.assertEqual(self.installer.state()["components"], {})
        self.assertFalse((self.installer.home / "journal.json").exists())

    def test_crash_recovery(self):
        from geland.core import atomic_json
        tx = self.installer.home / "transaction"; tx.mkdir()
        (tx / "text.ipf").write_bytes(self.original["text"])
        atomic_json(self.installer.home / "journal.json", {"build": "test-build", "before": {"text": sha256(self.original["text"])}, "state": self.installer.state()})
        self.installer.target("text").write_bytes(self.payloads["t1"])
        with self.installer.lock():
            self.installer.recover()
        self.assert_file("text", self.original["text"])

    def test_running_game_blocks_all_writes(self):
        self.installer.running = lambda: True
        with self.assertRaises(SafetyError):
            self.install()
        self.assert_file("text", self.original["text"])

    def test_adopt_known_translation_and_seed_approved_original_source(self):
        # A current translation is never mislabeled as an English backup.
        (self.root / 'ge/dictionary00000.ipf').write_bytes(self.original['text'])
        self.cat['game_builds'][0]['original_sources'] = {'text': {'path': 'ge/dictionary00000.ipf', 'restore_approved': True}}
        self.installer.target('text').write_bytes(self.payloads['t1'])
        self.assertEqual(self.installer.state()['components'], {'text': 't1'})
        self.install('r2', ['text'])
        self.assertEqual(self.installer.original('text').read_bytes(), self.original['text'])
        self.installer.restore(['text'])
        self.assert_file('text', self.original['text'])

    def test_unapproved_original_source_is_blocked(self):
        (self.root / 'ge/dictionary00000.ipf').write_bytes(self.original['text'])
        self.cat['game_builds'][0]['original_sources'] = {'text': {'path': 'ge/dictionary00000.ipf', 'restore_approved': False}}
        self.installer.target('text').write_bytes(self.payloads['t1'])
        with self.assertRaises(SafetyError): self.install('r2', ['text'])
        self.assertFalse(self.installer.original('text').exists())

    def setup_overlay_mode(self):
        source = self.root / 'ge/dictionary00000.ipf'
        source.write_bytes(self.original['text'])
        self.cat['game_builds'][0]['original_sources'] = {'text': {'path': 'ge/dictionary00000.ipf', 'mode': 'remove-overlay', 'restore_approved': True}}
        self.installer.target('text').unlink()
        return source

    def test_overlay_install_and_restore_keeps_official_00000_untouched(self):
        source = self.setup_overlay_mode()
        self.install('r1', ['text'])
        self.assert_file('text', self.payloads['t1'])
        self.installer.restore(['text'])
        self.assertFalse(self.installer.target('text').exists())
        self.assertEqual(source.read_bytes(), self.original['text'])
        backups = list((self.installer.home / 'removed-overlays').rglob('*.ipf'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), self.payloads['t1'])
        self.install('r2', ['text'])
        self.assert_file('text', self.payloads['t2'])

    def test_overlay_install_failure_recovers_absent_target(self):
        source = self.setup_overlay_mode()
        replace = self.installer.replace
        calls = 0
        def fail_once(target, data):
            nonlocal calls
            calls += 1
            if calls == 2: raise OSError('simulated write failure')
            replace(target, data)
        with patch.object(self.installer, 'replace', fail_once), self.assertRaises(OSError):
            self.install()
        self.assertFalse(self.installer.target('text').exists())
        self.assertEqual(source.read_bytes(), self.original['text'])
        self.assert_file('map', self.original['map'])

    def test_changed_official_source_blocks_overlay_removal(self):
        source = self.setup_overlay_mode()
        self.install('r1', ['text'])
        source.write_bytes(b'changed official patch')
        with self.assertRaises(SafetyError): self.installer.restore(['text'])
        self.assert_file('text', self.payloads['t1'])

    def test_game_start_mid_transaction_leaves_recoverable_journal(self):
        original_replace = self.installer.replace
        def start_game(target, data):
            original_replace(target, data)
            self.installer.running = lambda: True
        with patch.object(self.installer, "replace", start_game), self.assertRaises(SafetyError):
            self.install()
        self.assertTrue((self.installer.home / "journal.json").exists())
        self.installer.running = lambda: False
        with self.installer.lock():
            self.installer.recover()
        self.assert_file("text", self.original["text"])

    def test_hash_failure_blocks_install(self):
        with self.assertRaises(SafetyError):
            self.installer.install("r1", ["text"], lambda v: b"corrupt")
        self.assert_file("text", self.original["text"])

    def test_unknown_original_never_becomes_original_backup(self):
        self.installer.target("text").write_bytes(ipf("text", "unknown translation"))
        with self.assertRaises(SafetyError):
            self.install()
        self.assertFalse(self.installer.original("text").exists())

    def test_corrupt_original_backup_blocks_restore(self):
        self.install(); self.installer.original("text").write_bytes(b"bad")
        with self.assertRaises(SafetyError):
            self.installer.restore(["text"])
        self.assert_file("text", self.payloads["t1"])

    def test_unknown_game_and_incompatible_component_blocked(self):
        self.cat["versions"][0]["game_builds"] = ["different"]
        with self.assertRaises(SafetyError):
            self.install()
        (self.root / "ge.exe").write_bytes(b"game updated")
        with self.assertRaises(SafetyError):
            detect_build(self.root, self.cat)

    def test_official_patch_change_detected_even_when_exe_unchanged(self):
        revision = self.root / 'updater.revision.txt'; revision.write_bytes(b'284270')
        self.cat['game_builds'][0]['fingerprints'] = {'updater.revision.txt': file_hash(revision)}
        self.assertEqual(detect_build(self.root, self.cat), 'test-build')
        revision.write_bytes(b'284271')
        with self.assertRaises(SafetyError): detect_build(self.root, self.cat)

    def test_authors_may_mix_only_if_compatible(self):
        self.install(); self.install("rb")
        self.assert_file("text", self.payloads["tb"])
        self.cat["versions"][-1]["compatibility"] = "other"
        with self.assertRaises(SafetyError):
            self.install("rb", ["text"])

    def test_unmade_map_cannot_install_but_text_update_preserves_existing_map(self):
        self.install()
        self.cat["components"]["map"].update(publish_enabled=False, unavailable_reason="本版尚未製作中文地圖")
        with self.assertRaisesRegex(SafetyError, "尚未製作"):
            self.install("r2", ["map"])
        self.install("r2", ["text"])
        self.assert_file("map", self.payloads["m1"])
        self.assert_file("text", self.payloads["t2"])

    def test_withdrawn_or_unknown_retained_component_blocks_mix(self):
        self.install()
        self.cat["versions"][1]["withdrawn"] = True
        with self.assertRaises(SafetyError):
            self.install("r2", ["text"])

    def test_no_ies_exe_or_config_changes(self):
        p = self.root / "ge/ies.ipf"; p.write_bytes(b"untouched ies")
        settings = self.root / "user.xml"; settings.write_bytes(b"chat and id settings")
        original_exe = (self.root / "ge.exe").read_bytes()
        self.install(); self.installer.restore(["text", "map"])
        self.assertEqual(p.read_bytes(), b"untouched ies")
        self.assertEqual(settings.read_bytes(), b"chat and id settings")
        self.assertEqual((self.root / "ge.exe").read_bytes(), original_exe)

    def test_linked_game_directory_rejected(self):
        linked = Path(self.tmp.name) / "linked"
        try:
            linked.symlink_to(self.root, target_is_directory=True)
        except OSError:
            self.skipTest("Windows symlink privilege not available")
        with self.assertRaises(SafetyError):
            Installer(linked, self.cat, lambda: False)


class PackageAndTrustTests(Fixture):
    def test_dated_direct_ipf_import_maps_only_to_canonical_target(self):
        p = Path(self.tmp.name) / 'dictionary_20261202GEland1.ipf'
        p.write_bytes(self.payloads['t1'])
        result = import_bundle(p)
        self.assertEqual(result['version'], '20261202GEland1')
        self.assertEqual(list(result['files']), ['dictionary.ipf'])

    def test_formal_three_file_bundle(self):
        version = "20261202GEland1"
        xlsx = archive({"[Content_Types].xml": "types", "xl/workbook.xml": "workbook"})
        p = Path(self.tmp.name) / "formal.zip"
        files = {"dictionary.ipf": self.payloads["t1"], "dictionary_" + version + ".ipf": self.payloads["t1"], version + "_本次修改明細.xlsx": xlsx}
        p.write_bytes(archive(files)); result = import_bundle(p)
        self.assertEqual(result["version"], version)
        self.assertEqual(list(result["files"]), ["dictionary.ipf"])
        files["dictionary_" + version + ".ipf"] = b"different"
        p.write_bytes(archive(files))
        with self.assertRaises(SafetyError):
            import_bundle(p)

    def test_path_traversal_and_backslash_and_duplicates(self):
        for name in ("../ge.exe", "/absolute", "C:/ge.exe", "ge/../file", "ge./file", "file."):
            with self.subTest(name=name), self.assertRaises(SafetyError):
                inspect_zip(archive({name: "x"}))
        # ZipInfo normalizes backslashes on Windows during fixture creation.
        with self.assertRaises(SafetyError):
            inspect_zip(archive({"ge/file.ipf": "x"}).replace(b"ge/file.ipf", b"ge\\file.ipf"))
        with self.assertRaises(SafetyError):
            inspect_zip(archive({"A.xml": "1", "a.xml": "2"}))

    def test_native_ipf_and_unauthorized_resources_rejected(self):
        for data in (b"unknown native ipf", archive({"ies/evil.ies": "x"}), archive({"dictionary/evil.exe": "x"}), archive({"dictionary/other.xml": "x"})):
            with self.subTest(data=data[:20]), self.assertRaises(SafetyError):
                validate_ipf(data, DEFAULT_COMPONENTS["text"])

    def test_only_authorized_ipf_targets(self):
        for target in ("../ge.exe", "ge/ies.ipf", "release/ge.exe", "ge/font.ipf", "ge/new.ipf"):
            cat = copy.deepcopy(self.cat); cat["components"]["text"]["target"] = target
            with self.subTest(target=target), self.assertRaises(SafetyError):
                validate_catalog(cat)

    def test_ed25519_tamper_expiry_and_rollback(self):
        key = Ed25519PrivateKey.generate()
        public = base64.b64encode(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()
        self.cat.update(issued_at=100, expires_at=200, sequence=4)
        signed = {"payload": self.cat, "signature": base64.b64encode(key.sign(canonical(self.cat))).decode()}
        self.assertEqual(verify_catalog(signed, public, 4, 150)["sequence"], 4)
        for minimum, now in ((5, 150), (4, 201), (4, -300)):
            with self.assertRaises(SafetyError):
                verify_catalog(signed, public, minimum, now)
        signed["payload"]["recommended"] = "r1"
        with self.assertRaises(SafetyError):
            verify_catalog(signed, public, 0, 150)


class ServiceTests(Fixture):
    def setUp(self):
        super().setUp()
        self.service = Service(Path(self.tmp.name) / "service", Ed25519PrivateKey.generate(), ["discord:admin"], "https://example.com", {"discord": {"client_id": "id", "client_secret": "secret"}, "google": {"client_id": "id", "client_secret": "secret"}})
        with self.service.db() as db:
            db.execute("INSERT INTO identities VALUES('discord','admin','admin-uid')")
            db.execute("INSERT INTO identities VALUES('discord','author','author-uid')")
            db.execute("INSERT INTO identities VALUES('google','other','other-uid')")
        self.admin = self.service.session("admin-uid"); self.author = self.service.session("author-uid"); self.other = self.service.session("other-uid")
        self.service.configure(self.admin, "game_builds", self.cat["game_builds"])

    def grant(self, direct=True, **kw):
        b = {"name": "Author", "redeem_by": int(time.time()) + 3600, "expires": int(time.time()) + 86400, "components": ["text"], "edit_notes": True, "withdraw": True, "direct_publish": direct, **kw}
        code = self.service.invite(self.admin, b)["code"]
        self.service.redeem(self.author, code)
        return code, b

    def publish_text(self, token=None, rid="20261202GEland1", base=""):
        token = token or self.author
        artifact = self.service.upload(token, "text", self.payloads["t1"])
        return self.service.publish(token, {"id": rid, "base": base, "updates": {"text": artifact["sha256"]}, "game_builds": ["test-build"], "compatibility": "group1", "notes": "test"})

    def test_one_time_code_hashed_at_rest(self):
        code, _ = self.grant()
        with self.assertRaises(SafetyError):
            self.service.redeem(self.other, code)
        with self.service.db() as db:
            self.assertIsNone(db.execute("SELECT 1 FROM invites WHERE hash=?", (code,)).fetchone())
            self.assertIsNotNone(db.execute("SELECT 1 FROM invites WHERE hash=?", (digest(code),)).fetchone())

    def test_concurrent_code_redemption_only_one_wins(self):
        p = {"name": "A", "redeem_by": int(time.time()) + 3600, "expires": int(time.time()) + 86400, "components": ["text"]}
        code = self.service.invite(self.admin, p)["code"]
        results = []
        def redeem(token):
            try:
                self.service.redeem(token, code); results.append(True)
            except SafetyError:
                results.append(False)
        threads = [threading.Thread(target=redeem, args=(t,)) for t in (self.author, self.other)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(sorted(results), [False, True])

    def test_expired_invite_and_expired_revoked_permissions(self):
        code, b = self.grant()
        with self.service.db() as db:
            db.execute("UPDATE invites SET used=0,expires=0 WHERE hash=?", (digest(code),))
        with self.assertRaises(SafetyError): self.service.redeem(self.other, code)
        for fields in ({"expires": 1}, {"revoked": True}):
            self.service.update_grant(self.admin, "author-uid", {**b, **fields})
            with self.assertRaises(SafetyError): self.service.upload(self.author, "text", self.payloads["t1"])

    def test_unauthorized_upload_and_wrong_component(self):
        with self.assertRaises(SafetyError): self.service.upload(self.author, "text", self.payloads["t1"])
        self.grant()
        with self.assertRaises(SafetyError): self.service.upload(self.author, "map", self.payloads["m1"])

    def test_author_publish_only_own_artifacts_and_versions(self):
        self.grant(); release = self.publish_text()
        self.assertFalse(release["withdrawn"])
        self.assertEqual(release["author"], "Author")
        for action in ("notes", "withdraw", "recommend", "approve"):
            with self.assertRaises(SafetyError): self.service.release_action(self.other, release["id"], action, "hacked")
        self.service.release_action(self.author, release["id"], "notes", "new note")
        self.assertEqual(self.service.catalog()["releases"][0]["notes"], "new note")
        with self.assertRaises(SafetyError):
            self.service.publish(self.other, {"id": "stolen", "updates": {"text": sha256(self.payloads["t1"])}, "game_builds": ["test-build"], "compatibility": "group1"})

    def test_pending_approval_without_recommendation_and_withdraw(self):
        self.grant(False); r = self.publish_text()
        self.assertTrue(r["pending"]); self.assertTrue(r["withdrawn"])
        with self.assertRaises(SafetyError): self.service.release_action(self.admin, r["id"], "recommend")
        self.service.release_action(self.admin, r["id"], "approve")
        with self.assertRaises(SafetyError): self.service.release_action(self.admin, r["id"], "recommend")
        self.assertIsNone(self.service.catalog()["recommended"])
        self.service.release_action(self.author, r["id"], "withdraw")
        self.assertIsNone(self.service.catalog()["recommended"])

    def test_inheritance_and_withdrawal_cascade(self):
        self.grant(); first = self.publish_text()
        map_file = self.service.upload(self.admin, "map", self.payloads["m1"])
        second = self.service.publish(self.admin, {"id": "r2", "base": first["id"], "updates": {"map": map_file["sha256"]}, "game_builds": ["test-build"], "compatibility": "group1"})
        self.assertEqual(first["components"]["text"], second["components"]["text"])
        with self.assertRaises(SafetyError): self.service.release_action(self.admin, "r2", "recommend")
        self.service.release_action(self.author, first["id"], "withdraw")
        self.assertTrue(next(r for r in self.service.catalog()["releases"] if r["id"] == "r2")["withdrawn"])
        self.assertIsNone(self.service.catalog()["recommended"])

    def test_unmade_component_blocks_upload_and_previously_uploaded_publish(self):
        artifact = self.service.upload(self.admin, "map", self.payloads["m1"])
        components = self.service.catalog()["components"]
        components["map"].update(publish_enabled=False, unavailable_reason="本版尚未製作中文地圖")
        self.service.configure(self.admin, "components", components)
        with self.assertRaisesRegex(SafetyError, "尚未製作"):
            self.service.upload(self.admin, "map", self.payloads["m1"])
        with self.assertRaisesRegex(SafetyError, "尚未製作"):
            self.service.publish(self.admin, {"id": "not-a-map-release", "updates": {"map": artifact["sha256"]}, "game_builds": ["test-build"], "compatibility": "group1"})
        self.grant()
        self.assertFalse(self.publish_text()["withdrawn"])
        self.assertEqual(len(self.service.catalog()["releases"]), 1)

    def test_only_admin_can_enable_component_without_changing_target(self):
        components = self.service.catalog()["components"]
        components["map"]["publish_enabled"] = False
        with self.assertRaises(SafetyError):
            self.service.configure(self.author, "components", components)
        self.service.configure(self.admin, "components", components)
        components["map"]["publish_enabled"] = True
        self.service.configure(self.admin, "components", components)
        self.assertTrue(self.service.catalog()["components"]["map"]["publish_enabled"])
        components["map"]["target"] = "ge/other.ipf"
        with self.assertRaises(SafetyError):
            self.service.configure(self.admin, "components", components)

    def test_tool_add_sort_unlist_and_permissions(self):
        tools = [{"id": "tool", "name": "tool", "type": "web", "url": "https://example.com/", "order": 5, "active": True}]
        with self.assertRaises(SafetyError): self.service.configure(self.author, "tools", tools)
        self.service.configure(self.admin, "tools", tools)
        self.assertTrue(self.service.catalog()["tools"][0]["active"])
        tools[0]["active"] = False; self.service.configure(self.admin, "tools", tools)
        self.assertFalse(self.service.catalog()["tools"][0]["active"])
        tools[0]["url"] = "file:///bad"
        with self.assertRaises(SafetyError): self.service.configure(self.admin, "tools", tools)

    def test_oauth_pkce_state_single_use_and_account_link(self):
        verifier = "desktop-test-verifier"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        for provider in ("discord", "google"):
            flow = self.service.oauth_start(provider, challenge, self.author)
            self.assertIn("code_challenge_method=S256", flow["url"])
            with self.service.db() as db:
                db.execute("UPDATE flows SET complete=-1 WHERE state=?", (flow["flow"],))
                row = db.execute("SELECT * FROM flows WHERE state=?", (flow["flow"],)).fetchone()
            uid = self.service.complete_identity(provider, "linked-" + provider, row)
            self.assertEqual(uid, "author-uid")
            with self.assertRaises(SafetyError): self.service.poll(flow["flow"], "wrong")
            token = self.service.poll(flow["flow"], verifier)["token"]
            self.assertEqual(self.service.user(token)["uid"], "author-uid")
            with self.assertRaises(SafetyError): self.service.poll(flow["flow"], verifier)

    def test_conflicting_identity_cannot_merge_by_account_link(self):
        flow = {"link_uid": "author-uid", "state": "unneeded"}
        with self.assertRaises(SafetyError):
            self.service.complete_identity("google", "other", flow)

    def test_oauth_provider_exchange_mocked(self):
        challenge = "a" * 43
        for provider, identity in (("discord", {"id": "new-discord"}), ("google", {"sub": "new-google"})):
            flow = self.service.oauth_start(provider, challenge)
            def response(value):
                return io.BytesIO(json.dumps(value).encode())
            with patch("geland.service.urllib.request.urlopen", side_effect=[response({"access_token": "provider-token"}), response(identity)]) as opened:
                self.service.oauth_callback(provider, flow["flow"], "provider-code")
                self.assertEqual(opened.call_count, 2)
            with self.assertRaises(SafetyError):
                self.service.oauth_callback(provider, flow["flow"], "replay")

    def test_audit_contains_hashes_and_publisher(self):
        self.grant(); self.publish_text()
        data = self.service.admin_data(self.admin)
        upload = next(r for r in data["audit"] if r["action"] == "artifact.upload")
        self.assertEqual(upload["uid"], "author-uid")
        self.assertIn("sha256", json.loads(upload["detail"]))
        with self.assertRaises(SafetyError): self.service.admin_data(self.author)

    def test_http_health_catalog_authorization_and_files(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler(self.service))
        thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
        self.addCleanup(server.server_close); self.addCleanup(server.shutdown)
        base = "http://127.0.0.1:" + str(server.server_port)
        with urllib.request.urlopen(base + "/health") as r:
            self.assertTrue(json.load(r)["ok"])
        with urllib.request.urlopen(base + "/catalog") as r:
            self.assertIn("signature", json.load(r))
        req = urllib.request.Request(base + "/upload/text/ipf", data=b"bad", headers={"Authorization": "Bearer " + self.author})
        with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(req)
        self.grant(); self.publish_text()
        with urllib.request.urlopen(base + "/files/" + sha256(self.payloads["t1"])) as r:
            self.assertEqual(r.read(), self.payloads["t1"])


if __name__ == "__main__":
    unittest.main()
