import copy
from test_system import Fixture
from geland.selection import choose_file,release_installation,local_installation
from geland.core import resolve,SafetyError

class SelectionTests(Fixture):
    def test_one_filename_has_one_version_and_components_can_mix(self):
        choices={}
        choose_file(self.cat,choices,'text','t1')
        self.assertEqual(choose_file(self.cat,choices,'text','tb'),'t1')
        choose_file(self.cat,choices,'map','m1')
        self.assertEqual(choices,{'text':'tb','map':'m1'})
        plan=resolve(self.cat,'r2',choices,'test-build',overrides=choices)
        self.assertEqual({cid:v['id'] for cid,v in plan.items()},choices)
    def test_duplicate_filename_does_not_modify_choices(self):
        choices={'text':'t1'}
        self.cat['components']['map']['target']='ge/DICTIONARY.IPF'
        with self.assertRaises(SafetyError):choose_file(self.cat,choices,'map','m1')
        self.assertEqual(choices,{'text':'t1'})
    def test_repeated_component_and_incompatible_mix_never_download(self):
        with self.assertRaises(SafetyError):self.installer.install('r2',['text','text'],self.fetch)
        next(v for v in self.cat['versions'] if v['id']=='tb')['compatibility']='other'
        with self.assertRaises(SafetyError):self.installer.install('r2',['text','map'],self.fetch,{'text':'tb','map':'m1'})
        self.assertEqual(self.fetches,[])
    def test_local_badges_check_real_bytes_instead_of_stale_state(self):
        self.install('r2')
        local=local_installation(self.installer)
        releases={r['id']:r for r in self.cat['releases']}
        self.assertEqual(release_installation(releases['r2'],local['components']),'● 目前已安裝')
        self.assertEqual(release_installation(releases['r1'],local['components']),'◐ 部分已安裝')
        (self.root/'ge/dictionary.ipf').write_bytes(b'externally changed')
        local=local_installation(self.installer)
        self.assertNotIn('text',local['components']);self.assertIn('text',local['unknown_components'])
        self.assertEqual(release_installation(releases['r2'],local['components']),'◐ 部分已安裝')
