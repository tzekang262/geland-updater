import copy
from test_system import Fixture

class ManualDetectionTests(Fixture):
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
