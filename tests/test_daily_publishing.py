import unittest
from geland.admin_forms import merge_tool
from geland.core import SafetyError
from geland.publishing_defaults import publication_defaults

class DailyPublishingTests(unittest.TestCase):
 def catalog(self):return {'recommended':'r1','components':{},'releases':[{'id':'r1','components':{'text':'v1'},'withdrawn':False}],'versions':[{'id':'v1','game_builds':['build1'],'compatibility':'same'}],'game_builds':[{'id':'build1'}]}
 def test_release_defaults_inherit_compatible_build_without_manual_fields(self):
  result=publication_defaults(self.catalog(),{'admin':True})
  self.assertEqual(result['base'],'r1');self.assertEqual(result['game_builds'],'build1');self.assertEqual(result['compatibility'],'same')
 def test_unknown_game_does_not_silently_reuse_build(self):
  result=publication_defaults(self.catalog(),{'admin':True},path='Z:/unknown-game')
  self.assertEqual(result['game_builds'],'')
 def test_tool_edit_preserves_other_tools_and_new_duplicate_is_rejected(self):
  tools=[{'id':'market','name':'Market','order':0},{'id':'other','name':'Other','order':1}]
  value={'id':'market','name':'New name','order':2}
  updated=merge_tool(tools,value,'market')
  self.assertEqual(updated[0]['id'],'other');self.assertEqual(tools[0]['name'],'Market')
  with self.assertRaises(SafetyError):merge_tool(tools,value)

 def test_deleted_release_number_is_not_reused(self):
  first=publication_defaults(self.catalog(),{'admin':True})['id']
  second=publication_defaults(self.catalog(),{'admin':True},reserved_ids=[first])['id']
  self.assertNotEqual(first,second);self.assertTrue(second.endswith('2'))
