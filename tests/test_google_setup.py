import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('google_import',Path(__file__).resolve().parents[1]/'scripts/import_google_credentials.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

class GoogleSetupTests(unittest.TestCase):
    def valid(self):
        return {'web':{'client_id':'test.apps.googleusercontent.com','client_secret':'test-only-secret','redirect_uris':[module.CALLBACK]}}
    def test_official_web_download_imports_only_required_fields(self):
        result=module.parse_google_credentials(self.valid())
        self.assertEqual(set(result),{'GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET'})
    def test_desktop_credentials_and_wrong_redirect_are_rejected(self):
        for doc in ({'installed':self.valid()['web']},{'web':{**self.valid()['web'],'redirect_uris':['http://localhost']}},{'web':{**self.valid()['web'],'client_secret':''}}):
            with self.assertRaises(ValueError):module.parse_google_credentials(doc)
