import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from geland.core import SafetyError, file_hash
from geland.updater import apply_transaction, newer, check_exe

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.target = self.root/'GElandManager.exe'; self.target.write_bytes(b'original')
        self.candidate = self.root/'candidate.exe'; self.candidate.write_bytes(b'new version')
        self.backup = self.root/'previous.exe'
        self.old_hash = file_hash(self.target); self.new_hash = file_hash(self.candidate)
        self.started=[]; self.stopped=[]
    def apply(self, healthy=True, start=None):
        def launch(path):
            self.started.append(path.read_bytes()); return object()
        return apply_transaction(self.target,self.candidate,self.old_hash,self.new_hash,self.backup,start or launch,lambda child: healthy,lambda child:self.stopped.append(child))
    def test_success_retains_original_and_launches_replacement(self):
        self.assertTrue(self.apply());self.assertEqual(self.target.read_bytes(),b'new version');self.assertEqual(self.backup.read_bytes(),b'original');self.assertEqual(self.started,[b'new version'])
    def test_failed_startup_stops_new_process_and_restores_original(self):
        with self.assertRaises(SafetyError): self.apply(False)
        self.assertEqual(self.target.read_bytes(),b'original');self.assertEqual(len(self.stopped),1)
    def test_launch_failure_restores_original(self):
        def fail(path):raise OSError('launch failed')
        with self.assertRaises(OSError):self.apply(start=fail)
        self.assertEqual(self.target.read_bytes(),b'original')
    def test_write_failure_after_backup_restores_original(self):
        import geland.updater as updater
        real=updater.replace_retry
        def replace(source,target,*args):
            if '.update-' in source.name:raise PermissionError('locked')
            return real(source,target,*args)
        with patch('geland.updater.replace_retry',side_effect=replace):
            with self.assertRaises(PermissionError):self.apply()
        self.assertEqual(self.target.read_bytes(),b'original');self.assertFalse(self.started)
    def test_disk_copy_failure_leaves_original(self):
        with patch('geland.updater.shutil.copyfile',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.apply()
        self.assertEqual(self.target.read_bytes(),b'original')
    def test_tampering_never_launches_or_replaces(self):
        for path in (self.candidate,self.target):
            old=path.read_bytes();path.write_bytes(b'tampered')
            with self.assertRaises(SafetyError):self.apply()
            self.assertFalse(self.started);self.assertFalse(self.backup.exists());path.write_bytes(old)
    def test_versions_compare_numeric_prereleases_and_reject_downgrade(self):
        self.assertTrue(newer('0.3.0','0.2.0'));self.assertFalse(newer('0.1.0','0.2.0'))
        self.assertTrue(newer('0.3.0-preview.10','0.3.0-preview.2'))
        self.assertTrue(newer('0.3.0','0.3.0-preview.10'));self.assertFalse(newer('invalid','0.2.0'))
    def test_fake_mz_is_not_an_executable(self):
        self.candidate.write_bytes(b'MZ'+b'\0'*100)
        with self.assertRaises(SafetyError):check_exe(self.candidate)

    def test_signed_plan_rejects_tampering_expiration_and_trust_rollback(self):
        import base64, json, time, hashlib
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        from geland.core import canonical, atomic_json
        from geland.updater import load_plan
        key=Ed25519PrivateKey.generate()
        config={"api":"https://test.invalid","public_key":base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()}
        folder=self.root/"updates"/("a"*32);folder.mkdir(parents=True)
        pe=bytearray(100);pe[:2]=b"MZ";pe[60:64]=(64).to_bytes(4,"little");pe[64:70]=b"PE\x00\x00\x64\x86"
        candidate=folder/"candidate.exe";candidate.write_bytes(pe)
        cat={"schema":1,"sequence":2,"issued_at":int(time.time()),"expires_at":int(time.time())+3600,"components":{"text":{"target":"ge/dictionary.ipf"}},"versions":[],"releases":[],"recommended":None,"manager_update":{"version":"99.0.0","size":len(pe),"sha256":file_hash(candidate)}}
        def save():
            atomic_json(folder/"plan.json",{"schema":1,"nonce":"b"*32,"target":str(self.target),"parent_pid":123,"old_sha256":self.old_hash,"envelope":{"payload":cat,"signature":base64.b64encode(key.sign(canonical(cat))).decode()}})
        save();load_plan(folder/"plan.json",config,self.root)
        candidate.write_bytes(pe+b"tampered")
        with self.assertRaises(SafetyError):load_plan(folder/"plan.json",config,self.root)
        candidate.write_bytes(pe)
        doc=json.loads((folder/"plan.json").read_text("utf-8"));doc["envelope"]["payload"]["sequence"]=9;atomic_json(folder/"plan.json",doc)
        with self.assertRaises(SafetyError):load_plan(folder/"plan.json",config,self.root)
        cat["expires_at"]=1;save()
        with self.assertRaises(SafetyError):load_plan(folder/"plan.json",config,self.root)
        cat["expires_at"]=int(time.time())+3600;save()
        identity=hashlib.sha256((config["api"]+config["public_key"]).encode()).hexdigest()
        atomic_json(self.root/(identity+".trust.json"),{"sequence":3})
        with self.assertRaises(SafetyError):load_plan(folder/"plan.json",config,self.root)

    @unittest.skipUnless(__import__('os').name=='nt','Windows process handle behavior')
    def test_already_exited_parent_with_retained_handle_does_not_require_image_query(self):
        import subprocess,sys
        from geland.updater import wait_parent
        child=subprocess.Popen([sys.executable,'-c','pass'])
        child.wait(timeout=10)
        # Popen still owns its native process handle here.
        wait_parent(child.pid,Path(sys.executable),timeout=1)

    @unittest.skipUnless(__import__('os').name=='nt','Windows process identity')
    def test_wrong_live_parent_never_signals_ready(self):
        import os
        from geland.updater import wait_parent
        ready=[]
        with self.assertRaises(SafetyError):wait_parent(os.getpid(),Path('C:/not-the-manager.exe'),timeout=1,on_ready=lambda:ready.append(True))
        self.assertEqual(ready,[])

    def test_rollback_copies_backup_to_target_volume_and_preserves_backup(self):
        import geland.updater as updater
        real=updater.replace_retry
        def replace(source,target,*args):
            if source==self.backup:raise OSError('cross-volume rename forbidden')
            self.assertEqual(source.parent,target.parent)
            return real(source,target,*args)
        with patch('geland.updater.replace_retry',side_effect=replace):
            with self.assertRaises(SafetyError):self.apply(False)
        self.assertEqual(self.target.read_bytes(),b'original')
        self.assertEqual(self.backup.read_bytes(),b'original')
