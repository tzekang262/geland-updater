import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from geland import session_store

@unittest.skipUnless(os.name=='nt','Windows per-user DPAPI')
class SessionStoreTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.home=Path(self.temp.name);self.token='test-session-'+('x'*40);self.identity='https://test.invalid/test-public-key'
 def test_windows_encrypts_and_restores_and_logout_removes(self):
  session_store.save(self.home,self.identity,self.token)
  path=session_store.location(self.home,self.identity)
  self.assertNotIn(self.token.encode(),path.read_bytes())
  self.assertEqual(session_store.load(self.home,self.identity),self.token)
  session_store.forget(self.home,self.identity);self.assertEqual(session_store.load(self.home,self.identity),'')
 def test_changed_bytes_wrong_server_and_expired_state_are_rejected(self):
  session_store.save(self.home,self.identity,self.token)
  self.assertEqual(session_store.load(self.home,'https://other.invalid'),'')
  path=session_store.location(self.home,self.identity);data=path.read_bytes();path.write_bytes(data[:-1]+bytes([data[-1]^1]))
  self.assertEqual(session_store.load(self.home,self.identity),'')
  session_store.save(self.home,self.identity,self.token)
  with patch('geland.session_store.time.time',return_value=99999999999):self.assertEqual(session_store.load(self.home,self.identity),'')
