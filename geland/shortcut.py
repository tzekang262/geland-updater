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

def ensure_shortcut(executable,home,version,desktop=None,initial_only=False):
    executable=Path(executable).absolute().resolve();home=no_links(Path(home).absolute())
    require(executable.is_file() and executable.suffix.lower()=='.exe','程式位置無效')
    require(not executable.is_relative_to(home/'updates'),'不可從更新暫存建立捷徑')
    state_path=no_links(home/'desktop-shortcut.json');previous=read_json(state_path,{})
    if initial_only and previous.get('schema')==1:
        return {'status':'already_initialized','notice':False,'target':previous.get('target')}
    if previous.get('target') and Path(previous['target']).is_file() and newer(previous.get('version'),version):
        return {'status':'newer_registered','notice':False,'target':previous['target']}
    # Windows may redirect Desktop through OneDrive or an intentional junction.
    # Only immediate .lnk entries under this resolved, explicit Desktop are replaced.
    desktop=(Path(desktop).absolute() if desktop else desktop_directory()).resolve();desktop.mkdir(parents=True,exist_ok=True)
    temp=desktop/('.GElandManager-link-'+uuid.uuid4().hex+'.lnk')
    require(not temp.exists(),'捷徑暫存名稱衝突')
    powershell=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32/WindowsPowerShell/v1.0/powershell.exe'
    env={**os.environ,'GELAND_SC_TARGET':str(executable),'GELAND_SC_DESKTOP':str(desktop),'GELAND_SC_TEMP':str(temp),'GELAND_SC_NAME':NAME,'GELAND_SC_DESCRIPTION':'GEland 漢化管理器：桌面快速啟動'}
    def run(script):
        result=subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',script],env=env,capture_output=True,text=True,encoding='utf-8-sig',timeout=20,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        require(result.returncode==0,'無法建立桌面捷徑，請於設定重試')
        return json.loads(result.stdout)
    def same(first,second):
        if not first or not second:return False
        first=os.path.expandvars(os.fspath(first).strip(chr(34)));second=os.path.expandvars(os.fspath(second).strip(chr(34)))
        try:return os.path.samefile(first,second)
        except OSError:return os.path.normcase(os.path.abspath(first))==os.path.normcase(os.path.abspath(second))
    read_script=r"""
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding
$ErrorActionPreference='Stop'
$shell=New-Object -ComObject WScript.Shell
$entries=@();$free=$null
for($i=0;$i -lt 100;$i++){
 $name=$env:GELAND_SC_NAME;if($i -gt 0){$name+=' ('+$i+')'}
 $path=[IO.Path]::Combine($env:GELAND_SC_DESKTOP,$name+'.lnk')
 if(!(Test-Path -LiteralPath $path)){$free=$path;break}
 try{[IO.File]::Copy($path,$env:GELAND_SC_TEMP,$false);$old=$shell.CreateShortcut($env:GELAND_SC_TEMP);$entries+=@{path=$path;target=$old.TargetPath;working=$old.WorkingDirectory;has_args=[bool]$old.Arguments}}
 catch{$entries+=@{path=$path;target='';working='';has_args=$true}}
 finally{if([IO.File]::Exists($env:GELAND_SC_TEMP)){[IO.File]::Delete($env:GELAND_SC_TEMP)}}
}
@{entries=$entries;free=$free}|ConvertTo-Json -Depth 4 -Compress
"""
    try:
        listing=run(read_script);chosen=None;unchanged=False
        for entry in listing['entries']:
            if same(entry['target'],executable):
                chosen=entry['path'];unchanged=not entry['has_args'] and same(entry['working'],executable.parent);break
            related=same(entry['target'],previous.get('target'))
            if entry['target']:
                try:name=Path(entry['target']).resolve().name
                except OSError:name=Path(entry['target']).name
                import re
                related=related or bool(re.fullmatch(r'(?:GElandManager|GEland 漢化管理器)(?: \(\d+\))?\.exe',name,re.IGNORECASE))
            if related:chosen=entry['path'];break
        chosen=chosen or listing['free'];require(chosen,'桌面沒有可用的捷徑名稱')
        link=Path(chosen).absolute();require(link.parent.resolve()==desktop and link.suffix.lower()=='.lnk','捷徑位置無效')
        if not unchanged:
            env['GELAND_SC_LINK']=str(link)
            run(r"""
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding
$ErrorActionPreference='Stop'
$shell=New-Object -ComObject WScript.Shell
$link=$shell.CreateShortcut($env:GELAND_SC_TEMP)
$link.TargetPath=$env:GELAND_SC_TARGET
$link.WorkingDirectory=[IO.Path]::GetDirectoryName($env:GELAND_SC_TARGET)
$link.IconLocation=$env:GELAND_SC_TARGET+',0'
$link.Description=$env:GELAND_SC_DESCRIPTION
$link.Save()
$base=[IO.Path]::GetFullPath($env:GELAND_SC_DESKTOP)
if([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($env:GELAND_SC_LINK)) -ne $base -or [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($env:GELAND_SC_TEMP)) -ne $base){throw 'Shortcut escaped Desktop'}
if([IO.File]::Exists($env:GELAND_SC_LINK)){[IO.File]::Replace($env:GELAND_SC_TEMP,$env:GELAND_SC_LINK,[NullString]::Value)}
else{[IO.File]::Move($env:GELAND_SC_TEMP,$env:GELAND_SC_LINK)}
@{ok=$true}|ConvertTo-Json -Compress
""")
        require(link.is_file(),'捷徑尚未寫入完成')
        same_registration=same(previous.get('target'),executable) and same(previous.get('path'),link)
        notified=bool(same_registration and previous.get('notified'))
        state={'schema':1,'version':version,'target':str(executable),'path':str(link),'notified':notified}
        atomic_json(state_path,state)
        return {'status':'exists' if unchanged else 'created','notice':not notified,**state}
    finally:
        if temp.exists():temp.unlink()

def acknowledge_notice(home,target):
    path=no_links(Path(home)/'desktop-shortcut.json');state=read_json(path,{})
    try:matches=os.path.samefile(state.get('target',''),target)
    except OSError:matches=False
    if matches:state['notified']=True;atomic_json(path,state)
