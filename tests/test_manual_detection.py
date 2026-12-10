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

 def test_unpublished_overlay_replaced_without_inspect_and_original_stays_immutable(self):
  from test_system import ipf
  source=self.setup_overlay()
  old=ipf('text','older manually installed translation')
  self.installer.target('text').write_bytes(old)
  self.install('r2',['text'])
  self.assert_file('text',self.payloads['t2'])
  self.assertEqual(source.read_bytes(),self.original['text'])
  self.assertEqual(self.installer.original('text').read_bytes(),self.original['text'])
  self.assertEqual((self.installer.home/'transaction/text.ipf').read_bytes(),old)

 def setup_overlay(self):
  self.cat['game_builds'][0]['original_sources']={'text':{'path':'ge/dictionary00000.ipf','mode':'remove-overlay','restore_approved':True}}
  source=self.root/'ge/dictionary00000.ipf';source.write_bytes(self.original['text']);return source

 def test_unpublished_overlay_failure_restores_exact_manual_bytes(self):
  from unittest.mock import patch
  from test_system import ipf
  self.setup_overlay();old=ipf('text','manual translation');self.installer.target('text').write_bytes(old)
  replace=self.installer.replace;calls=[]
  def fail_once(target,data):
   replace(target,data);calls.append(1)
   if len(calls)==1:raise OSError('simulated post-write failure')
  with patch.object(self.installer,'replace',side_effect=fail_once):
   with self.assertRaises(OSError):self.install('r2',['text'])
  self.assert_file('text',old)
  self.assertEqual(self.installer.original('text').read_bytes(),self.original['text'])

 def test_unknown_overlay_is_preserved_when_only_installing_map(self):
  self.setup_overlay();self.install('r1',['text']);self.installer.target('text').write_bytes(b'unknown overlay')
  self.fetches.clear();self.assertEqual(self.install('r2',['map']),['map'])
  self.assert_file('text',b'unknown overlay')
  self.assert_file('map',self.payloads['m1']);self.assertEqual(self.fetches,['m1'])
  self.assertNotIn('text',self.installer.state()['components'])
  self.assertFalse(self.installer.state()['external_components']['text']['verified'])

 def test_unknown_overlay_with_changed_official_source_blocks_before_download(self):
  from geland.core import SafetyError
  source=self.setup_overlay();source.write_bytes(b'changed original')
  self.installer.target('text').write_bytes(b'unknown overlay')
  with self.assertRaisesRegex(SafetyError,'原廠還原來源雜湊不符'):self.install('r2',['text'])
  self.assertEqual(self.fetches,[]);self.assertFalse(self.installer.original('text').exists())

 def test_identical_published_payloads_do_not_block_selected_overlay_replacement(self):
  self.setup_overlay();self.installer.target('text').write_bytes(self.payloads['t1'])
  duplicate=copy.deepcopy(next(v for v in self.cat['versions'] if v['id']=='t1'))
  duplicate.update(id='same-bytes-different-release');self.cat['versions'].append(duplicate)
  self.install('r2',['text']);self.assert_file('text',self.payloads['t2'])

 def test_official_bytes_in_overlay_target_are_safe_to_replace(self):
  self.setup_overlay();self.install('r2',['text'])
  self.assert_file('text',self.payloads['t2'])
  self.assertEqual(self.installer.original('text').read_bytes(),self.original['text'])

 def test_unknown_overlay_download_failure_does_not_change_player_file(self):
  self.setup_overlay();old=b'other author translation';self.installer.target('text').write_bytes(old)
  def failed_fetch(version):raise OSError('simulated network failure')
  with self.assertRaises(OSError):self.installer.install('r2',['text'],failed_fetch)
  self.assert_file('text',old);self.assertFalse(self.installer.state_path.exists())

 def test_unknown_overlay_never_overwrites_damaged_original_backup(self):
  from geland.core import SafetyError
  self.setup_overlay();self.installer.target('text').write_bytes(b'other author translation')
  original=self.installer.original('text');original.parent.mkdir(parents=True);original.write_bytes(b'damaged original backup')
  with self.assertRaisesRegex(SafetyError,'原廠備份損壞'):self.install('r2',['text'])
  self.assertEqual(self.fetches,[]);self.assertEqual(original.read_bytes(),b'damaged original backup')
