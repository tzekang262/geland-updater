import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from geland.shortcut import NAME,ensure_shortcut,acknowledge_notice
from geland.core import file_hash

@unittest.skipUnless(os.name=='nt','Windows native .lnk creation')
class ShortcutTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.home=self.root/'data';self.home.mkdir();self.desktop=self.root/'desktop';self.desktop.mkdir()
  self.exe=self.root/'GElandManager.exe';self.exe.write_bytes(b'MZ')
 def details(self,path):
  env={**os.environ,'GE_TEST_LINK':str(path)}
  result=subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-NonInteractive','-Command',"[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding;$s=New-Object -ComObject WScript.Shell;$l=$s.CreateShortcut($env:GE_TEST_LINK);@{target=$l.TargetPath;working=$l.WorkingDirectory;args_length=$l.Arguments.Length}|ConvertTo-Json -Compress"],env=env,capture_output=True,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
  return result.stdout or result.stderr
 def test_real_shortcut_is_created_once_and_notice_is_acknowledged(self):
  first=ensure_shortcut(self.exe,self.home,'1.0.0',self.desktop)
  self.assertEqual(first['status'],'created');self.assertTrue(first['notice']);self.assertTrue(Path(first['path']).is_file())
  digest=file_hash(first['path']);second=ensure_shortcut(self.exe,self.home,'1.0.0',self.desktop)
  self.assertEqual(second['status'],'exists',self.details(first['path']));self.assertEqual(digest,file_hash(second['path']))
  acknowledge_notice(self.home,self.exe)
  self.assertFalse(ensure_shortcut(self.exe,self.home,'1.0.1',self.desktop)['notice'])
  self.assertEqual(len(list(self.desktop.glob('*.lnk'))),1)
 def test_older_copy_does_not_retarget_newer_registered_shortcut(self):
  first=ensure_shortcut(self.exe,self.home,'9.0.0',self.desktop);digest=file_hash(first['path'])
  old=self.root/'old.exe';old.write_bytes(b'MZ')
  result=ensure_shortcut(old,self.home,'1.0.0',self.desktop)
  self.assertEqual(result['status'],'newer_registered');self.assertEqual(file_hash(first['path']),digest)
 def test_unrelated_same_name_shortcut_is_preserved(self):
  link=self.desktop/(NAME+'.lnk')
  unrelated=self.root/'unrelated.exe';unrelated.write_bytes(b'MZ')
  env={**os.environ,'GE_TEST_LINK':str(self.desktop/'fixture.lnk'),'GE_TEST_TARGET':str(unrelated)}
  result=subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),'-NoProfile','-NonInteractive','-Command',"$s=New-Object -ComObject WScript.Shell;$l=$s.CreateShortcut($env:GE_TEST_LINK);$l.TargetPath=$env:GE_TEST_TARGET;$l.Save()"],env=env,capture_output=True,text=True,encoding='utf-8',creationflags=subprocess.CREATE_NO_WINDOW)
  self.assertEqual(result.returncode,0,result.stderr)
  (self.desktop/'fixture.lnk').rename(link)
  digest=file_hash(link);result=ensure_shortcut(self.exe,self.home,'1.0.0',self.desktop)
  self.assertNotEqual(Path(result['path']),link);self.assertEqual(file_hash(link),digest)

 def test_relocated_newer_entry_updates_one_shortcut(self):
  first=ensure_shortcut(self.exe,self.home,'1.0.0',self.desktop)
  relocated=self.root/'new/GElandManager.exe';relocated.parent.mkdir();relocated.write_bytes(b'MZ')
  result=ensure_shortcut(relocated,self.home,'2.0.0',self.desktop)
  self.assertEqual(result['path'],first['path'],self.details(first['path']));self.assertTrue(os.path.samefile(result['target'],relocated))
  self.assertEqual(ensure_shortcut(relocated,self.home,'2.0.0',self.desktop)['status'],'exists')
  self.assertEqual(len(list(self.desktop.glob('*.lnk'))),1)

 def test_automatic_creation_only_on_first_use_and_manual_repair(self):
  first=ensure_shortcut(self.exe,self.home,'1.0.0',self.desktop,initial_only=True)
  Path(first['path']).unlink()
  result=ensure_shortcut(self.exe,self.home,'2.0.0',self.desktop,initial_only=True)
  self.assertEqual(result['status'],'already_initialized');self.assertFalse(result['notice'])
  self.assertFalse(Path(first['path']).exists())
  self.assertEqual(ensure_shortcut(self.exe,self.home,'2.0.0',self.desktop)['status'],'created')
