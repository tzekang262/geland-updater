import hashlib
import hmac
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.request
from geland.core import SafetyError, inspect_zip
from scripts.ci_publishing import Pipeline, Redirect, make_bundle, validate_exe, validate_xlsx, verify_download
from test_system import archive


def workbook():
    return archive({'[Content_Types].xml':'<Types/>','xl/workbook.xml':'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheets><sheet name="物品" sheetId="1"/></sheets></workbook>'})


class PipelineTests(unittest.TestCase):
    def test_workbook_requires_valid_named_sheets_and_rejects_executable_content(self):
        self.assertEqual(validate_xlsx(workbook()), {'sheets':1})
        for files in ({'[Content_Types].xml':'x','xl/workbook.xml':'not xml'}, {'[Content_Types].xml':'x','xl/workbook.xml':'<workbook/>'}, {'[Content_Types].xml':'x','xl/workbook.xml':'<workbook><sheet name="test"/></workbook>','xl/vbaProject.bin':'code'}):
            with self.assertRaises(Exception):validate_xlsx(archive(files))

    def test_manager_requires_x64_pe_header(self):
        data=bytearray(128);data[:2]=b'MZ';data[60:64]=(80).to_bytes(4,'little');data[80:86]=b'PE\0\0\x64\x86'
        self.assertEqual(validate_exe(data), {'pe_machine':'x64'})
        data[84:86]=b'\x4c\x01'
        with self.assertRaises(SafetyError):validate_exe(data)

    def test_formal_bundle_contains_identical_archival_ipf_and_original_details(self):
        with tempfile.TemporaryDirectory() as home:
            output=Path(home)/'bundle.zip';dictionary=b'validated source ipf';details=workbook();make_bundle(output,'20261202GEland1',dictionary,details)
            files=inspect_zip(output.read_bytes());self.assertEqual(set(files), {'dictionary.ipf','dictionary_20261202GEland1.ipf','20261202GEland1_本次修改明細.xlsx'})
            self.assertEqual(files['dictionary.ipf'],files['dictionary_20261202GEland1.ipf']);self.assertEqual(files['20261202GEland1_本次修改明細.xlsx'],details)

    def test_download_checks_actual_bytes_instead_of_trusting_claimed_hash(self):
        data=b'input';job={'sha256':hashlib.sha256(data).hexdigest(),'size':len(data)}
        self.assertEqual(verify_download(data,job),data)
        with self.assertRaises(SafetyError):verify_download(b'wrong',job)

    def test_redirect_strips_token_and_rejects_untrusted_destination(self):
        request=urllib.request.Request('https://api.github.com/repos/test/test/releases/assets/1',headers={'Authorization':'Bearer private-test-token'})
        redirected=Redirect().redirect_request(request,None,302,'Found',{},'https://release-assets.githubusercontent.com/asset')
        self.assertIsNone(redirected.get_header('Authorization'))
        with self.assertRaises(SafetyError):Redirect().redirect_request(request,None,302,'Found',{},'https://attacker.example/asset')

    def test_internal_signature_binds_exact_method_path_timestamp_nonce_and_body(self):
        secret='test-secret-with-at-least-32-characters';pipeline=Pipeline('https://api.example',secret,'owner/repo','test-token',123,'a'*40)
        captured=[]
        class Opener:
            def open(self,request,timeout):captured.append(request);return io.BytesIO(b'{"ok":true}')
        with patch('scripts.ci_publishing.urllib.request.build_opener',return_value=Opener()):pipeline.internal('/internal/test',{'中文':'hello'},'n'*32)
        request=captured[0];headers={k.lower():v for k,v in request.header_items()}
        message='\n'.join(['POST','/internal/test',headers['x-geland-time'],headers['x-geland-nonce'],hashlib.sha256(request.data).hexdigest()])
        self.assertEqual(headers['x-geland-signature'],hmac.new(secret.encode(),message.encode(),hashlib.sha256).hexdigest())
        self.assertNotIn(secret,repr(request.header_items()))
