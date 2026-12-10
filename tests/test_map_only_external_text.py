import copy
from unittest.mock import patch
from test_system import Fixture,ipf
from geland.core import SafetyError,atomic_json,sha256

class MapOnlyExternalTextTests(Fixture):
 def external(self,recorded=True):
  self.cat['game_builds'][0]['original_sources']={'text':{'path':'ge/dictionary00000.ipf','mode':'remove-overlay','restore_approved':True}}
  (self.root/'ge/dictionary00000.ipf').write_bytes(self.original['text'])
  if recorded:self.install('r1',['text'])
  data=ipf('text','other author not registered');self.installer.target('text').write_bytes(data);self.fetches.clear();return data
 def test_without_history_is_explicitly_marked_external_not_compatible(self):
  data=self.external(False);self.install('r2',['map'])
  self.assert_file('text',data);self.assertNotIn('text',self.installer.state()['components'])
  self.assertEqual(self.installer.state()['external_components']['text'],{'sha256':sha256(data),'verified':False})
  self.assertFalse(self.installer.original('text').exists());self.assertEqual(self.fetches,['m1'])
 def test_stale_record_does_not_overwrite_original_or_transaction_backup(self):
  data=self.external();original=self.installer.original('text').read_bytes()
  transaction=self.installer.home/'transaction/text.ipf';saved=transaction.read_bytes()
  self.install('r2',['map']);self.assert_file('text',data)
  self.assertEqual(self.installer.original('text').read_bytes(),original);self.assertEqual(transaction.read_bytes(),saved)
 def test_failed_download_preserves_files_and_original_state(self):
  data=self.external();state=self.installer.state_path.read_bytes()
  with self.assertRaises(SafetyError):self.installer.install('r2',['map'],lambda _:b'corrupt map')
  self.assert_file('text',data);self.assert_file('map',self.original['map']);self.assertEqual(self.installer.state_path.read_bytes(),state)
 def test_post_write_failure_rolls_back_map_without_touching_external_text(self):
  data=self.external();replace=self.installer.replace;failed=False
  def fail_once(target,payload):
   nonlocal failed
   replace(target,payload)
   if target==self.installer.target('map') and not failed:failed=True;raise OSError('post-write map failure')
  with patch.object(self.installer,'replace',side_effect=fail_once),self.assertRaises(OSError):self.install('r2',['map'])
  self.assertTrue(failed);self.assert_file('map',self.original['map']);self.assert_file('text',data)
 def test_known_incompatible_text_remains_blocked(self):
  self.install('r1',['text']);next(v for v in self.cat['versions'] if v['id']=='t1')['compatibility']='incompatible'
  self.fetches.clear()
  with self.assertRaisesRegex(SafetyError,'相容群組'):self.install('r2',['map'])
  self.assertEqual(self.fetches,[]);self.assert_file('map',self.original['map'])
 def test_selecting_text_again_clears_external_marker(self):
  self.external();self.install('r2',['map']);self.install('r2',['text'])
  self.assert_file('text',self.payloads['t2']);self.assertNotIn('text',self.installer.state().get('external_components',{}))
 def test_repeated_map_install_and_restore_preserve_external_text(self):
  data=self.external();self.install('r2',['map']);self.fetches.clear()
  self.assertEqual(self.install('r2',['map']),[]);self.assertEqual(self.fetches,[])
  self.installer.restore(['map']);self.assert_file('map',self.original['map']);self.assert_file('text',data)
 def test_unlisted_stale_version_with_unchanged_digest_is_not_trusted(self):
  data=self.external();state=self.installer.state();state['components']['text']='old-unlisted-version';state['hashes']['text']=sha256(data);atomic_json(self.installer.state_path,state)
  self.install('r2',['map']);self.assert_file('text',data);self.assertNotIn('text',self.installer.state()['components'])
