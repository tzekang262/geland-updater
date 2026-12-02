"""Generated native-name fixtures: no copyrighted game resources in repository."""
import copy
import hashlib
import io
import struct
import unittest
import zipfile
from geland.core import SafetyError, sha256, validate_ipf
from geland.ipf import language_set


def native_zip(items):
    """Keep arbitrary raw name bytes, including bytes normalized by ZipInfo on Windows."""
    out = bytearray(); central = bytearray()
    for name, payload in items:
        crc = __import__('zlib').crc32(payload)
        offset = len(out)
        out += struct.pack('<IHHHHHIIIHH', 0x04034b50, 20, 0, 0, 0, 0, crc, len(payload), len(payload), len(name), 0) + name + payload
        central += struct.pack('<IHHHHHHIIIHHHHHII', 0x02014b50, 20, 20, 0, 0, 0, 0, crc, len(payload), len(payload), len(name), 0, 0, 0, 0, 0, offset) + name
    offset = len(out); out += central
    out += struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(items), len(items), len(central), offset, 0)
    return bytes(out)


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.items = [(b'\x90i#\x17^\xb3n\xdf \x8c*\xbd\x0a\x13', b'<?xml version="1.0"?><Dictionary><LanguageSet><Language Name="English"/></LanguageSet><TextSet><TextSource ClassID="1"/></TextSet></Dictionary>'), (b'\x90text\\\x01', b'<?xml version="1.0"?><Dictionary><Text ClassID="1" Text="translation"/></Dictionary>'), (b'\x98config', b'<languageset currentset="Global"/>')]
        entries = {}
        for i, (name, data) in enumerate(self.items):
            rule = {"kind": ['dictionary-source', 'dictionary-text', 'immutable'][i], "max_size": 65536}
            if i == 0: rule['language_set_sha256'] = language_set(data)
            if i == 2: rule['immutable_sha256'] = sha256(data)
            entries[name.hex()] = rule
        self.component = {"ipf_profile": {"format": "ge-obfuscated-zip-v1", "entries": entries}}

    def test_native_names_including_backslash_are_never_extracted(self):
        self.assertEqual(len(validate_ipf(native_zip(self.items), self.component)), 3)

    def test_language_and_chat_configuration_cannot_change(self):
        for at, data in ((0, self.items[0][1].replace(b'English', b'Korean')), (2, b'<languageset currentset="Korean"/>')):
            items = list(self.items); items[at] = (items[at][0], data)
            with self.assertRaises(SafetyError): validate_ipf(native_zip(items), self.component)

    def test_missing_unknown_and_duplicate_resources(self):
        for items in (self.items[:-1], self.items + [(b'unknown', b'x')], self.items[:-1] + [self.items[0]]):
            with self.assertRaises(SafetyError): validate_ipf(native_zip(items), self.component)

    def test_dictionary_id_coverage_and_well_formed_xml(self):
        for data in (b'<?xml version="1.0"?><Dictionary><Text ClassID="2"/></Dictionary>', b'<?xml version="1.0"?><Dictionary><Text ClassID="1"/><Text ClassID="1"/></Dictionary>', b'<?xml version="1.0"?><Dictionary><Text ClassID="1"></Dictionary>'):
            items = list(self.items); items[1] = (items[1][0], data)
            with self.assertRaises(SafetyError): validate_ipf(native_zip(items), self.component)

    def test_bad_crc(self):
        data = native_zip(self.items).replace(b'translation', b'corruptxxxx')
        with self.assertRaises(SafetyError): validate_ipf(data, self.component)
