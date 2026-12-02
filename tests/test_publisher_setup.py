import unittest
from unittest.mock import patch
from scripts.setup_publisher_app import check_installation

class PublisherSetupTests(unittest.TestCase):
 def installation(self):return {'account':{'login':'tzekang262'},'repository_selection':'selected','permissions':{'contents':'write','actions':'write','metadata':'read'}}
 def test_app_installation_must_select_exactly_the_updater_repository(self):
  replies=[self.installation(),{'token':'ephemeral-test-token'},{'total_count':1,'repositories':[{'full_name':'tzekang262/geland-updater'}]}]
  with patch('scripts.setup_publisher_app.jwt',return_value='test-jwt'),patch('scripts.setup_publisher_app.api',side_effect=replies):
   self.assertEqual(check_installation({'GITHUB_APP_ID':'1'},2)['GITHUB_INSTALLATION_ID'],'2')
 def test_all_repositories_wrong_owner_and_extra_permissions_are_rejected(self):
  for altered in [{'repository_selection':'all'},{'account':{'login':'someone-else'}},{'permissions':{'contents':'write','actions':'write','metadata':'read','administration':'write'}}]:
   with patch('scripts.setup_publisher_app.jwt',return_value='test-jwt'),patch('scripts.setup_publisher_app.api',return_value={**self.installation(),**altered}):
    with self.assertRaises(ValueError):check_installation({'GITHUB_APP_ID':'1'},2)
 def test_selected_market_repository_is_not_accepted(self):
  replies=[self.installation(),{'token':'ephemeral-test-token'},{'total_count':1,'repositories':[{'full_name':'tzekang262/geland-market'}]}]
  with patch('scripts.setup_publisher_app.jwt',return_value='test-jwt'),patch('scripts.setup_publisher_app.api',side_effect=replies):
   with self.assertRaises(ValueError):check_installation({'GITHUB_APP_ID':'1'},2)
