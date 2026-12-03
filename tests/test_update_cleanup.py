import base64
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from geland.core import atomic_json,canonical,file_hash
from geland.update_cleanup import cleanup_updates

class CleanupTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.home=Path(self.tmp.name);self.root=self.home/'updates';self.root.mkdir()
  self.key=Ed25519PrivateKey.generate();self.config={'public_key':base64.b64encode(self.key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()}
  self.target=self.home/'GElandManager.exe';self.target.write_bytes(b'new')
 def job(self,n,healthy=True):
  folder=self.root/f'{n:032x}';folder.mkdir();old=b'old'+str(n).encode();old_file=folder/'previous.exe';old_file.write_bytes(old)
  candidate=folder/'candidate.exe';candidate.write_bytes(b'new');(folder/'update-helper.exe').write_bytes(b'new')
  payload={'issued_at':1,'expires_at':2,'manager_update':{'version':f'1.0.{n}','sha256':file_hash(candidate),'size':3}}
  plan={'schema':1,'nonce':f'{n:032x}','parent_pid':99999999,'target':str(self.target),'old_sha256':file_hash(old_file),'envelope':{'payload':payload,'signature':base64.b64encode(self.key.sign(canonical(payload))).decode()}}
  atomic_json(folder/'plan.json',plan)
  if healthy:
   atomic_json(folder/'started.json',{'nonce':plan['nonce'],'sha256':payload['manager_update']['sha256']})
   atomic_json(folder/'completed.json',{'ok':True,'nonce':plan['nonce'],'sha256':payload['manager_update']['sha256']})
  return folder
 def test_keeps_one_valid_backup_and_cleans_downloads_despite_expired_game_schema(self):
  folders=[self.job(n) for n in (1,2,3)]
  game=self.home/'game-original.ipf';game.write_bytes(b'original')
  report=cleanup_updates(self.home,self.config,self.target)
  self.assertEqual(report['removed_files'],8)
  self.assertEqual([p for p in self.root.glob('*/previous.exe')],[folders[-1]/'previous.exe'])
  self.assertFalse(list(self.root.glob('*/candidate.exe')));self.assertFalse(list(self.root.glob('*/update-helper.exe')))
  self.assertEqual(game.read_bytes(),b'original')
  self.assertEqual(cleanup_updates(self.home,self.config,self.target)['removed_files'],0)
 def test_dry_run_does_not_delete_and_unverified_or_unknown_folders_are_preserved(self):
  first=self.job(1);second=self.job(2);(second/'original.ipf').write_bytes(b'never remove')
  report=cleanup_updates(self.home,self.config,self.target,dry_run=True)
  self.assertGreater(report['removed_files'],0);self.assertTrue((first/'candidate.exe').exists())
  self.assertEqual(report['protected_jobs'],1)
  cleanup_updates(self.home,self.config,self.target)
  self.assertTrue((second/'original.ipf').exists());self.assertTrue((second/'candidate.exe').exists())
 def test_incomplete_recovery_and_live_original_are_preserved(self):
  folder=self.job(1,False);self.target.unlink()
  self.assertEqual(cleanup_updates(self.home,self.config)['removed_files'],0)
  self.target.write_bytes(b'new');old=time.time()-1000;os.utime(folder/'plan.json',(old,old))
  with patch('geland.update_cleanup.original_process_running',return_value=True):
   self.assertEqual(cleanup_updates(self.home,self.config)['removed_files'],0)
 def test_locked_helper_preserves_entire_transaction(self):
  folder=self.job(1);real=Path.unlink
  def remove(path,*a,**kw):
   if path.name=='update-helper.exe':raise PermissionError('running')
   return real(path,*a,**kw)
  with patch.object(Path,'unlink',remove):report=cleanup_updates(self.home,self.config)
  self.assertEqual(report['pending_jobs'],1);self.assertTrue((folder/'candidate.exe').exists());self.assertTrue((folder/'previous.exe').exists())
 def test_tampered_backup_or_manifest_is_never_removed(self):
  folder=self.job(1);(folder/'previous.exe').write_bytes(b'changed')
  self.assertEqual(cleanup_updates(self.home,self.config)['removed_files'],0)
 def test_old_completed_metadata_is_bounded(self):
  for n in range(1,14):self.job(n)
  cleanup_updates(self.home,self.config)
  self.assertLessEqual(len(list(self.root.glob('*/plan.json'))),10)
 def test_staging_executable_does_not_clean_itself(self):
  folder=self.job(1)
  self.assertEqual(cleanup_updates(self.home,self.config,folder/'candidate.exe')['removed_files'],0)

 def test_failed_staging_removes_partial_candidate_without_touching_original(self):
  from geland.updater import stage
  from geland.core import SafetyError,sha256
  pe=bytearray(100);pe[:2]=b'MZ';pe[60:64]=(64).to_bytes(4,'little');pe[64:70]=b'PE\x00\x00\x64\x86';self.target.write_bytes(pe)
  payload={'issued_at':1,'expires_at':2,'manager_update':{'version':'99.0.0','sha256':sha256(b'bad'),'size':3,'url':'https://test.invalid/manager.exe'}}
  envelope={'payload':payload,'signature':base64.b64encode(self.key.sign(canonical(payload))).decode()}
  class Client:
   home=self.home;config=self.config;hosts=[]
   def catalog_document(inner):return envelope,payload
  with patch('geland.updater.download',return_value=b'bad'):
   with self.assertRaises(SafetyError):stage(Client(),self.target,os.getpid())
  self.assertEqual(self.target.read_bytes(),pe);self.assertFalse(list(self.root.glob('*/candidate.exe')))
