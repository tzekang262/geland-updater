"""A release need not provide a map, even when the map component is enabled."""
from test_system import Fixture
from geland.core import Installer

class TextOnlyTests(Fixture):
 def text_release(self):
  self.cat['releases'].append({'id':'text-only','author':'A','author_id':'A','components':{'text':'t2'},'withdrawn':False})
 def test_no_map_version_is_required(self):
  self.cat['versions']=[v for v in self.cat['versions'] if v['component']=='text']
  self.cat['releases']=[];self.cat['recommended']=None;self.text_release()
  self.installer=Installer(self.root,self.cat,running=lambda:False)
  self.assertEqual(self.install('text-only',['text']),['text'])
  self.assertEqual(self.fetches,['t2']);self.assert_file('map',self.original['map'])
  self.assertFalse(self.installer.original('map').exists())
 def test_existing_compatible_map_is_not_downloaded_or_changed(self):
  self.install();before=self.installer.target('map').read_bytes();self.fetches.clear();self.text_release()
  self.assertEqual(self.install('text-only',['text']),['text'])
  self.assertEqual(self.fetches,['t2']);self.assertEqual(self.installer.target('map').read_bytes(),before)
  self.assertEqual(self.installer.state()['components']['map'],'m1')
 def test_restoring_text_does_not_restore_or_delete_map(self):
  self.install();self.text_release();self.install('text-only',['text']);self.installer.restore(['text'])
  self.assert_file('text',self.original['text']);self.assert_file('map',self.payloads['m1'])
