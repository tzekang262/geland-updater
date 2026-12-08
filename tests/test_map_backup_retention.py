"""Numbered map archives retain a verified original, not every installation."""
from unittest.mock import patch
from pathlib import Path
from test_system import Fixture


class MapBackupTests(Fixture):
    def test_install_restore_and_reinstall_keep_one_original(self):
        for _ in range(3):
            self.install(selected=['map'])
            self.assertEqual(self.installer.original('map').read_bytes(), self.original['map'])
            self.assertFalse((self.installer.home / 'transaction/map.ipf').exists())
            self.installer.restore(['map'])
            self.assert_file('map', self.original['map'])
            self.assertFalse((self.installer.home / 'transaction/map.ipf').exists())
        self.assertEqual(len(list((self.installer.home / 'originals').rglob('map.ipf'))), 1)

    def test_cleanup_failure_does_not_fail_committed_install(self):
        real = Path.unlink
        def locked(path, *args, **kwargs):
            if path == self.installer.home / 'transaction/map.ipf':
                raise PermissionError('temporary backup locked')
            return real(path, *args, **kwargs)
        with patch.object(Path, 'unlink', locked):
            self.install(selected=['map'])
        self.assert_file('map', self.payloads['m1'])
        self.assertEqual(self.installer.state()['components']['map'], 'm1')
        self.assertFalse((self.installer.home / 'journal.json').exists())
        self.installer.restore(['map'])
        self.assert_file('map', self.original['map'])
        self.assertFalse((self.installer.home / 'transaction/map.ipf').exists())

    def test_text_transaction_backup_is_preserved(self):
        self.install()
        self.assertTrue((self.installer.home / 'transaction/text.ipf').exists())
        self.assertFalse((self.installer.home / 'transaction/map.ipf').exists())

    def test_map_replacement_failure_still_recovers(self):
        real = self.installer.replace
        failed = []
        def fail_once(target, data):
            if target == self.installer.target('map') and not failed:
                failed.append(True)
                raise PermissionError('simulated map replacement failure')
            return real(target, data)
        with patch.object(self.installer, 'replace', side_effect=fail_once):
            with self.assertRaises(PermissionError):
                self.install(selected=['map'])
        self.assert_file('map', self.original['map'])
        self.assertEqual(self.installer.original('map').read_bytes(), self.original['map'])
        self.install(selected=['map'])
        self.assertFalse((self.installer.home / 'transaction/map.ipf').exists())
