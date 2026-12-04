import copy
from test_system import Fixture

class ManualDetectionTests(Fixture):
 def test_install_recognizes_manual_published_version_without_inspect_click(self):
  self.install('r1',['text'])
  self.installer.target('text').write_bytes(self.payloads['t2'])
  self.assertEqual(self.install('rb',['text']),['text'])
  self.assert_file('text',self.payloads['tb'])
  self.assertEqual(self.installer.state()['components']['text'],'tb')
  self.assertEqual(self.installer.original('text').read_bytes(),self.original['text'])

 def test_install_after_manual_english_restore_without_inspect_click(self):
  self.install('r1',['text'])
  self.installer.target('text').write_bytes(self.original['text'])
  self.install('r2',['text'])
  self.assert_file('text',self.payloads['t2'])

 def test_unknown_manual_file_blocks_before_download_and_preserves_state(self):
  from geland.core import SafetyError
  self.install('r1',['text']);old=self.installer.state_path.read_bytes();self.fetches.clear()
  self.installer.target('text').write_bytes(b'unknown manual file')
  with self.assertRaisesRegex(SafetyError,'安裝前自動檢查'):self.install('r2',['text'])
  self.assertEqual(self.fetches,[])
  self.assertEqual(self.installer.state_path.read_bytes(),old)
  self.assertEqual(self.installer.original('text').read_bytes(),self.original['text'])

 def test_manual_selected_target_repairs_state_even_when_no_download_needed(self):
  self.install('r1',['text']);self.installer.target('text').write_bytes(self.payloads['t2']);self.fetches.clear()
  self.assertEqual(self.install('r2',['text']),[])
  self.assertEqual(self.fetches,[])
  self.assertEqual(self.installer.state()['components']['text'],'t2')

 def test_withdrawn_duplicate_hash_does_not_hide_the_active_installed_version(self):
  (self.root/'ge/dictionary.ipf').write_bytes(self.payloads['t2'])
  duplicate=copy.deepcopy(next(v for v in self.cat['versions'] if v['id']=='t2'))
  duplicate.update(id='withdrawn-qa',withdrawn=True);self.cat['versions'].append(duplicate)
  self.assertEqual(self.installer.state()['components']['text'],'t2')

 def test_even_admin_approved_components_cannot_target_numbered_system_or_original_files(self):
  from geland.core import validate_catalog,SafetyError
  for name in ('ies00000.ipf','font00001.ipf','shared001.ipf','xml000.ipf','dictionary00000.ipf','dictionary_20261202GEland1.ipf'):
   cat=copy.deepcopy(self.cat);cat['components']['text'].update(target='ge/'+name,admin_approved=True)
   with self.assertRaises(SafetyError):validate_catalog(cat)
