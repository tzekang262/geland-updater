"""Per-user Windows desktop shortcut provisioning; no administrator rights needed."""
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import uuid
from .core import atomic_json,no_links,read_json,require
from .updater import newer

NAME='GEland 漢化管理器'

def desktop_directory():
    require(os.name=='nt','Desktop shortcuts require Windows')
    shell=ctypes.WinDLL('shell32');buffer=ctypes.create_unicode_buffer(32768)
    shell.SHGetFolderPathW.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR]
    require(shell.SHGetFolderPathW(None,0x8010,None,0,buffer)==0,'無法取得 Windows 桌面位置')
    return Path(buffer.value).resolve()

def ensure_shortcut(executable,home,version,desktop=None):
    executable=Path(executable).absolute().resolve();home=no_links(Path(home).absolute())
    require(executable.is_file() and executable.suffix.lower()=='.exe','程式位置無效')
    require(not executable.is_relative_to(home/'updates'),'不可從更新暫存建立捷徑')
    state_path=no_links(home/'desktop-shortcut.json');previous=read_json(state_path,{})
    if previous.get('target') and Path(previous['target']).is_file() and newer(previous.get('version'),version):
        return {'status':'newer_registered','notice':False,'target':previous['target']}
    # Windows may redirect Desktop through OneDrive or an intentional junction.
    # Only immediate .lnk entries under this resolved, explicit Desktop are replaced.
    desktop=(Path(desktop).absolute() if desktop else desktop_directory()).resolve();desktop.mkdir(parents=True,exist_ok=True)
    temp=desktop/('.GElandManager-link-'+uuid.uuid4().hex+'.lnk')
    require(not temp.exists(),'捷徑暫存名稱衝突')
    script=r'''
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding
$ErrorActionPreference='Stop'
$shell=New-Object -ComObject WScript.Shell
$target=$env:GELAND_SC_TARGET
$desktop=$env:GELAND_SC_DESKTOP
$chosen=$null;$unchanged=$false
for($i=0;$i -lt 100;$i++){
 $name=$env:GELAND_SC_NAME
 if($i -gt 0){$name+=' ('+$i+')'}
 $candidate=[IO.Path]::Combine($desktop,$name+'.lnk')
 if(!(Test-Path -LiteralPath $candidate)){$chosen=$candidate;break}
 $old=$shell.CreateShortcut($candidate)
 if($old.TargetPath -eq $target){$chosen=$candidate;$unchanged=(!$old.Arguments -and $old.WorkingDirectory -eq [IO.Path]::GetDirectoryName($target));break}
 if(($env:GELAND_SC_PREVIOUS -and $old.TargetPath -eq $env:GELAND_SC_PREVIOUS) -or [IO.Path]::GetFileName($old.TargetPath) -match '^GElandManager(?: \(\d+\))?\.exe$'){$chosen=$candidate;break}
}
if(!$chosen){throw 'No available shortcut name'}
if(!$unchanged){
 $link=$shell.CreateShortcut($env:GELAND_SC_TEMP)
 $link.TargetPath=$target
 $link.WorkingDirectory=[IO.Path]::GetDirectoryName($target)
 $link.IconLocation=$target+',0'
 $link.Description=$env:GELAND_SC_DESCRIPTION
 $link.Save()
 $base=[IO.Path]::GetFullPath($desktop)
 if([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($chosen)) -ne $base -or [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($env:GELAND_SC_TEMP)) -ne $base){throw 'Shortcut escaped Desktop'}
 if([IO.File]::Exists($chosen)){[IO.File]::Replace($env:GELAND_SC_TEMP,$chosen,[NullString]::Value)}
 else{[IO.File]::Move($env:GELAND_SC_TEMP,$chosen)}
}
@{path=$chosen;unchanged=$unchanged}|ConvertTo-Json -Compress
'''
    powershell=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    env={**os.environ,'GELAND_SC_TARGET':str(executable),'GELAND_SC_DESKTOP':str(desktop),'GELAND_SC_TEMP':str(temp),'GELAND_SC_NAME':NAME,'GELAND_SC_PREVIOUS':previous.get('target',''),'GELAND_SC_DESCRIPTION':'GEland 漢化管理器：桌面快速啟動'}
    try:
        result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',script],env=env,capture_output=True,text=True,encoding='utf-8-sig',timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        require(result.returncode==0,'無法建立桌面捷徑，請於設定重試')
        details=json.loads(result.stdout);link=Path(details['path']).absolute()
        require(link.parent.resolve()==desktop and link.suffix.lower()=='.lnk','捷徑位置無效')
        require(link.is_file(),'捷徑尚未寫入完成')
        same=previous.get('target')==str(executable) and previous.get('path')==str(link)
        notified=bool(same and previous.get('notified'))
        state={'schema':1,'version':version,'target':str(executable),'path':str(link),'notified':notified}
        atomic_json(state_path,state)
        return {'status':'exists' if details['unchanged'] else 'created','notice':not notified,**state}
    finally:
        if temp.exists():temp.unlink()

def acknowledge_notice(home,target):
    path=no_links(Path(home)/'desktop-shortcut.json');state=read_json(path,{})
    if state.get('target')==str(target):state['notified']=True;atomic_json(path,state)
