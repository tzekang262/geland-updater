"""A game patch invalidates records, not the ability to install verified updates."""
import copy
from unittest.mock import patch
from test_system import Fixture, ipf
from geland.core import Installer, SafetyError, file_hash, sha256


class GameBuildTransitionTests(Fixture):
    def updated_game(self):
        old=self.cat['game_builds'][0]
        old['original_sources']={'text':{'path':'ge/dictionary00000.ipf','mode':'remove-overlay','restore_approved':True}}
        (self.root/'ge/dictionary00000.ipf').write_bytes(self.original['text'])
        self.install()
        self.old_backup=self.installer.original('text').read_bytes()
        (self.root/'ge.exe').write_bytes(b'new verified game executable')
        self.new_original={cid:ipf(cid,'new original '+cid) for cid in ['text','map']}
        (self.root/'ge/dictionary00000.ipf').write_bytes(self.new_original['text'])
        (self.root/'ge/ui00041.ipf').write_bytes(self.new_original['map'])
        new=copy.deepcopy(old);new.update(id='new-build',exe_sha256=file_hash(self.root/'ge.exe'),originals={cid:sha256(b) for cid,b in self.new_original.items()})
        self.cat['game_builds'].append(new)
        for cid in ['text','map']:
            v=copy.deepcopy(next(v for v in self.cat['versions'] if v['component']==cid))
            v.update(id='new-'+cid,game_builds=['new-build'],compatibility='new-group')
            self.payloads[v['id']]=ipf(cid,'new translation '+cid)
            v.update(size=len(self.payloads[v['id']]),sha256=sha256(self.payloads[v['id']]))
            self.cat['versions'].append(v)
        self.cat['releases'].append(dict(id='new-release',components={'text':'new-text','map':'new-map'},withdrawn=False))
        self.installer=Installer(self.root,self.cat,running=lambda:False)

    def test_patch_then_install_and_restore_use_new_originals(self):
        self.updated_game()
        self.assertEqual(set(self.install('new-release')),{'text','map'})
        self.assertEqual(self.installer.state()['build'],'new-build')
        self.assertEqual(self.installer.original('text').read_bytes(),self.new_original['text'])
        self.assertEqual((self.installer.home/'originals/test-build/text.ipf').read_bytes(),self.old_backup)
        self.installer.restore(['text','map'])
        self.assertFalse(self.installer.target('text').exists())
        self.assert_file('map',self.new_original['map'])

    def test_unselected_incompatible_overlay_is_still_blocked(self):
        self.updated_game()
        with self.assertRaises(SafetyError):self.install('new-release',['map'])
        self.assert_file('text',self.payloads['t1'])

    def test_bad_download_preserves_old_state_and_files(self):
        self.updated_game();before=self.installer.state()
        with self.assertRaises(SafetyError):self.installer.install('new-release',['text','map'],lambda v:b'corrupt')
        self.assertEqual(self.installer.state(),before)
        self.assert_file('text',self.payloads['t1']);self.assert_file('map',self.new_original['map'])

    def test_write_failure_rolls_back_to_patch_state(self):
        self.updated_game();before=self.installer.state();real=self.installer.replace;failed=[]
        expected=self.installer.preflight(before,['text','map'])
        def fail_once(target,data):
            if target==self.installer.target('map') and not failed:
                failed.append(True);raise PermissionError('write failed')
            return real(target,data)
        with patch.object(self.installer,'replace',side_effect=fail_once):
            with self.assertRaises(PermissionError):self.install('new-release')
        self.assertEqual(self.installer.state(),expected)
        self.assert_file('text',self.payloads['t1']);self.assert_file('map',self.new_original['map'])
        self.install('new-release')

    def test_old_release_cannot_install_on_new_game(self):
        self.updated_game()
        with self.assertRaises(SafetyError):self.install('r1')

    def test_confirmed_old_release_can_install_and_restore_current_originals(self):
        self.updated_game()
        changed = self.installer.install('r1', ['text', 'map'],
                                         lambda v: self.payloads[v['id']],
                                         allowed_build_mismatches={'t1', 'm1'})
        self.assertEqual(set(changed), {'text', 'map'})
        self.installer.restore(['text', 'map'])
        self.assertFalse(self.installer.target('text').exists())
        self.assert_file('map', self.new_original['map'])

    def test_maintenance_revision_can_reuse_verified_game_resources(self):
        self.updated_game()
        revision = self.root / 'updater.revision.txt'
        revision.write_bytes(b'registered revision')
        build = self.cat['game_builds'][-1]
        build['fingerprints'] = {
            'updater.revision.txt': file_hash(revision),
            'ge/dictionary00000.ipf': file_hash(self.root / 'ge/dictionary00000.ipf'),
        }
        revision.write_bytes(b'maintenance revision')
        self.installer = Installer(self.root, self.cat, running=lambda:False)
        self.assertEqual(self.installer.build, 'new-build')
        self.assertEqual(self.install('new-release'), ['text', 'map'])
        revision.write_bytes(b'another maintenance revision')
        with self.assertRaises(SafetyError):
            self.installer.check()
        (self.root / 'ge/dictionary00000.ipf').write_bytes(b'unknown resource')
        with self.assertRaises(SafetyError):
            Installer(self.root, self.cat, running=lambda:False)

    def test_unregistered_overwrite_requires_confirmation_and_keeps_backups(self):
        self.updated_game()
        (self.root / 'ge.exe').write_bytes(b'unregistered game executable')
        installer = Installer(self.root, self.cat, running=lambda:False, allow_unregistered=True)
        self.assertTrue(installer.unregistered)
        fetch = lambda v: self.payloads[v['id']]
        with self.assertRaises(SafetyError):
            installer.install('r1', ['text', 'map'], fetch)
        current_map = installer.target('map').read_bytes()
        installer.install('r1', ['text', 'map'], fetch, allowed_build_mismatches={'t1', 'm1'})
        self.assertEqual(installer.target('map').read_bytes(), self.payloads['m1'])
        self.assertEqual((installer.home/'transaction/map.ipf').read_bytes(), current_map)
        self.assertFalse((installer.home/'originals'/installer.build).exists())
        with self.assertRaises(SafetyError):
            installer.restore(['map'])

    def test_failed_unregistered_overwrite_rolls_back_and_removes_new_overlay(self):
        self.updated_game()
        (self.root / 'ge.exe').write_bytes(b'unregistered game executable')
        installer = Installer(self.root, self.cat, running=lambda:False, allow_unregistered=True)
        installer.target('text').unlink()
        prior_state = installer.state()
        current_map = installer.target('map').read_bytes()
        replace = installer.replace
        failed = False
        def fail_once(path, data):
            nonlocal failed
            if path == installer.target('map') and not failed:
                failed = True
                raise PermissionError('write failed')
            replace(path, data)
        with patch.object(installer, 'replace', side_effect=fail_once):
            with self.assertRaises(PermissionError):
                installer.install('r1', ['text', 'map'], lambda v: self.payloads[v['id']],
                                  allowed_build_mismatches={'t1', 'm1'})
        self.assertFalse(installer.target('text').exists())
        self.assertEqual(installer.target('map').read_bytes(), current_map)
        self.assertEqual(installer.state(), prior_state)

    def test_unreadable_process_only_allows_confirmed_pids(self):
        import json
        from subprocess import CompletedProcess
        from geland.core import game_running
        rows = [{"ProcessId": 24928, "ExecutablePath": None}]
        with patch("geland.core.subprocess.run") as run:
            run.side_effect = lambda *args, **kwargs: CompletedProcess(
                args, 0, stdout=json.dumps(rows).encode("utf8"),
            )
            unknown = []
            self.assertFalse(game_running(self.root, unknown_pids=unknown))
            self.assertEqual(unknown, [24928])
            self.assertFalse(game_running(self.root, allowed_unknown_pids=unknown))
            rows.append({"ProcessId": 25000, "ExecutablePath": None})
            with self.assertRaises(SafetyError):
                game_running(self.root, allowed_unknown_pids=unknown)
            rows.append({"ProcessId": 25001, "ExecutablePath": str(self.root / "ge.exe")})
            self.assertTrue(game_running(self.root, allowed_unknown_pids=[24928, 25000]))
