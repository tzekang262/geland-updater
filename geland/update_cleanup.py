"""Bound manager-update cache only; never traverses or removes game backups."""
import base64
import contextlib
import os
from pathlib import Path
import re
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from .core import atomic_json,canonical,file_hash,no_links,read_json,require
from .updater import version_key

BINS={'candidate.exe','update-helper.exe','previous.exe'}
META={'plan.json','started.json','helper-ready.json','completed.json','stage-failed.json','failed.json','startup-failed.json'}

@contextlib.contextmanager
def cleanup_lock(root):
    with open(no_links(root/'cleanup.lock'),'a+b') as stream:
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        if os.name=='nt':
            import msvcrt
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        try:yield
        finally:
            stream.seek(0)
            if os.name=='nt':msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)

def original_process_running(pid,target):
    if not isinstance(pid,int) or pid<=0:return False
    if os.name!='nt':
        try:os.kill(pid,0);return True
        except OSError:return False
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000|0x100000,False,pid)
    if not handle:return ctypes.get_last_error()!=87
    try:
        if kernel.WaitForSingleObject(handle,0)==0:return False
        name=ctypes.create_unicode_buffer(32768);size=wintypes.DWORD(len(name))
        if not kernel.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)):return True
        return os.path.normcase(os.path.abspath(name.value))==os.path.normcase(str(target))
    finally:kernel.CloseHandle(handle)

def job_record(folder,config,now):
    no_links(folder)
    require(all(p.name in BINS|META for p in folder.iterdir()),'Unknown files: preserve folder')
    for p in folder.iterdir():require(no_links(p).is_file(),'Unexpected directory')
    path=folder/'plan.json';require(path.stat().st_size<2*1024*1024,'Oversized plan')
    plan=read_json(path);payload=plan['envelope']['payload']
    # Historical signatures may be expired or have an obsolete game schema.
    # They authorize identifying old cache files, never installing an old build.
    Ed25519PublicKey.from_public_bytes(base64.b64decode(config['public_key'],validate=True)).verify(base64.b64decode(plan['envelope']['signature'],validate=True),canonical(payload))
    update=payload['manager_update'];require(version_key(update['version']),'Invalid version')
    require(re.fullmatch('[a-f0-9]{64}',update['sha256']) and re.fullmatch('[a-f0-9]{64}',plan['old_sha256']),'Invalid digest')
    require(re.fullmatch('[a-f0-9]{32}',plan['nonce']),'Invalid nonce')
    target=Path(plan['target']);require(target.is_absolute() and target.suffix.lower()=='.exe','Invalid target')
    target=no_links(target)
    started=read_json(folder/'started.json',{})
    healthy=started=={'nonce':plan['nonce'],'sha256':update['sha256']}
    completed=read_json(folder/'completed.json',{})
    complete=completed.get('nonce')==plan['nonce'] and completed.get('sha256')==update['sha256'] and completed.get('ok') is True
    age=now-path.stat().st_mtime
    stage_failed=(folder/'stage-failed.json').exists() or (folder/'failed.json').exists()
    require(healthy or stage_failed or not original_process_running(plan.get('parent_pid'),target),'Original update process is still active')
    eligible=healthy and (complete or age>=5)
    if not eligible and (stage_failed or age>=300) and target.is_file():
        eligible=file_hash(target) in (plan['old_sha256'],update['sha256'])
    require(eligible,'Update is active or recovery is unresolved')
    for name in BINS:
        p=folder/name
        if not p.exists():continue
        expected={plan['old_sha256']} if name=='previous.exe' else {update['sha256'],plan['old_sha256']}
        require((stage_failed and name!='previous.exe') or file_hash(p) in expected,'Changed cache file: preserve folder')
    return {'folder':folder,'plan':plan,'version':version_key(update['version']),'time':path.stat().st_mtime,'healthy':healthy,'backup':folder/'previous.exe'}

def cleanup_updates(home,config,current_exe=None,dry_run=False):
    root=no_links(Path(home).absolute()/'updates')
    report={'removed_files':0,'removed_bytes':0,'protected_jobs':0,'pending_jobs':0,'kept_backup':None,'dry_run':dry_run}
    if not root.exists():return report
    if current_exe and Path(current_exe).absolute().is_relative_to(root):
        report['pending_jobs']=1;return report
    try:
        with contextlib.nullcontext() if dry_run else cleanup_lock(root):
            jobs=[]
            for folder in root.iterdir():
                if not re.fullmatch('[a-f0-9]{32}',folder.name):continue
                try:jobs.append(job_record(folder,config,time.time()))
                except Exception:report['protected_jobs']+=1
            jobs.sort(key=lambda job:(job['version'],job['time']),reverse=True)
            backups=[j for j in jobs if j['healthy'] and j['backup'].is_file()]
            keep=backups[0]['backup'] if backups else None
            if keep:report['kept_backup']=str(keep)
            def remove(path):
                path=no_links(path);require(path.parent.parent==root,'Cleanup left update workspace')
                if not path.exists():return
                size=path.stat().st_size
                if not dry_run:path.unlink()
                report['removed_files']+=1;report['removed_bytes']+=size
            for index,job in enumerate(jobs):
                folder=job['folder']
                try:
                    # Windows refuses to unlink a running helper. Stop this job
                    # before touching any of its other transaction files.
                    remove(folder/'update-helper.exe')
                    remove(folder/'candidate.exe')
                    if job['backup']!=keep:remove(job['backup'])
                    if index>=10 and job['backup']!=keep:
                        for name in META:remove(folder/name)
                        if not dry_run:folder.rmdir()
                except (OSError,ValueError):report['pending_jobs']+=1
    except OSError:report['pending_jobs']+=1
    return report
