"""Signed portable EXE updates, applied by an independent copy of the manager."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid
from .core import SafetyError, require, verify_catalog, download, file_hash, atomic_json, no_links, read_json
from . import __version__


def version_key(value):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?', str(value))
    if not m:
        return None
    pre = tuple((0, int(x)) if x.isdigit() else (1, x) for x in (m[4] or '').split('.'))
    return tuple(int(m[i]) for i in (1, 2, 3)) + (0 if m[4] else 1, pre)


def newer(value, current=__version__):
    a, b = version_key(value), version_key(current)
    return a is not None and b is not None and a > b


def check_exe(path):
    with open(path, 'rb') as f:
        head = f.read(64)
        require(len(head) == 64 and head[:2] == b'MZ', '更新檔不是有效的 Windows EXE')
        offset = int.from_bytes(head[60:64], 'little')
        require(64 <= offset <= path.stat().st_size - 6, '更新檔 PE 結構無效')
        f.seek(offset)
        require(f.read(6) == b'PE\x00\x00\x64\x86', '更新檔不是 Windows x64 程式')


def stage(client, target, parent_pid):
    envelope, cat = client.catalog_document()
    update = cat.get('manager_update')
    if not update or not newer(update['version']):
        return None
    target = no_links(Path(target).absolute())
    require(target.suffix.lower() == '.exe', '僅免安裝 EXE 可使用一鍵更新')
    require(not target.is_relative_to(no_links(client.home/'updates')),'請從原程式位置啟動，不可更新暫存或備份執行檔')
    check_exe(target)
    folder = no_links(client.home / 'updates' / uuid.uuid4().hex)
    folder.mkdir(parents=True)
    plan = {'schema': 1, 'helper_mode':'candidate', 'current_version':__version__, 'target': str(target), 'parent_pid': parent_pid,
            'old_sha256': file_hash(target), 'envelope': envelope, 'nonce': uuid.uuid4().hex}
    atomic_json(folder / 'plan.json', plan)
    try:
        candidate = folder / 'candidate.exe'
        candidate.write_bytes(download(update['url'], client.hosts, update['sha256'], update['size']))
        check_exe(candidate)
        shutil.copyfile(candidate, folder / 'update-helper.exe')
    except Exception:
        atomic_json(folder/'stage-failed.json',{'time':time.time()})
        try:
            from .update_cleanup import cleanup_updates
            cleanup_updates(client.home,client.config,target)
        except Exception:pass
        raise
    return folder / 'plan.json'


def independent_env():
    env = os.environ.copy()
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    return env


def launch_helper(plan):
    helper = plan.parent / 'update-helper.exe'
    return subprocess.Popen([str(helper), '--apply-self-update', str(plan)],
                            cwd=str(plan.parent), env=independent_env(),
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def wait_parent(pid, target, timeout=90, on_ready=None):
    """Keep a handle to the exact originating process, including its image path."""
    require(os.name == 'nt', '自動替換僅支援 Windows')
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x100000 | 0x1000, False, pid)
    # Parent may have exited before the helper finished unpacking. File hash
    # and the signed candidate are still required before any replacement.
    if not handle:
        require(ctypes.get_last_error() == 87, '無法確認原程式狀態，已停止更新')
        if on_ready: on_ready()
        return
    try:
        # An exited process can retain a valid handle while its image is gone.
        # Do not query the unmapped image of an already signalled process.
        if kernel.WaitForSingleObject(handle, 0) == 0:
            if on_ready: on_ready()
            return
        name = ctypes.create_unicode_buffer(32768); size = wintypes.DWORD(len(name))
        if not kernel.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size)):
            if kernel.WaitForSingleObject(handle, 0) == 0:
                if on_ready: on_ready()
                return
            raise SafetyError('無法辨識原程式路徑')
        require(os.path.normcase(os.path.abspath(name.value)) == os.path.normcase(str(target)), '原程式路徑不符')
        if on_ready: on_ready()
        require(kernel.WaitForSingleObject(handle, timeout * 1000) == 0, '等待原程式結束逾時，未替換檔案')
    finally:
        kernel.CloseHandle(handle)


def replace_retry(source, target, timeout=15):
    end = time.monotonic() + timeout
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise SafetyError('程式檔案仍被占用或沒有寫入權限')
            time.sleep(.2)


def apply_transaction(target, candidate, old_hash, new_hash, backup, start, healthy, stop):
    """Testable transaction; never remove the original until it has been preserved."""
    require(file_hash(target) == old_hash, '原程式已變更，更新已停止')
    require(file_hash(candidate) == new_hash, '更新檔雜湊不符')
    require(not backup.exists(), '更新備份位置已存在')
    local = no_links(target.with_name(target.name + '.update-' + uuid.uuid4().hex))
    child = None; saved = False
    try:
        shutil.copyfile(candidate, local)
        require(file_hash(local) == new_hash, '暫存更新檔雜湊不符')
        shutil.copyfile(target, backup)
        require(file_hash(backup) == old_hash, '原程式備份驗證失敗')
        with open(backup, 'r+b') as original: os.fsync(original.fileno())
        saved = True
        replace_retry(local, target)
        child = start(target)
        require(healthy(child), '新版未正常啟動，已還原舊版')
        return True
    except Exception:
        if child is not None:
            stop(child)
        if saved:
            # Restore via atomic replacement; the preserved old file remains
            # intact if another process prevents rollback.
            restore=no_links(target.with_name(target.name+'.restore-'+uuid.uuid4().hex))
            try:
                shutil.copyfile(backup,restore)
                require(file_hash(restore)==old_hash,'原程式還原暫存驗證失敗')
                with open(restore,'r+b') as restored:os.fsync(restored.fileno())
                replace_retry(restore,target)
            finally:restore.unlink(missing_ok=True)
        raise
    finally:
        local.unlink(missing_ok=True)


def load_plan(path, config, home):
    path = no_links(Path(path).absolute())
    root = no_links(Path(home).absolute() / 'updates')
    require(path.name == 'plan.json' and path.parent.parent == root and re.fullmatch('[a-f0-9]{32}', path.parent.name), '更新工作路徑無效')
    plan = json.loads(path.read_text('utf-8'))
    require(plan.get('schema') == 1 and re.fullmatch('[a-f0-9]{32}', plan.get('nonce', '')), '更新工作資料無效')
    identity = hashlib.sha256((config.get('api', '').rstrip('/') + config['public_key']).encode()).hexdigest()
    minimum = read_json(Path(home) / (identity + '.trust.json'), {'sequence':0})['sequence']
    cat = verify_catalog(plan['envelope'], config['public_key'], minimum)
    update = cat.get('manager_update')
    require(update, '更新版本資料不存在')
    if plan.get('helper_mode')=='candidate':
        require(newer(update['version'],plan.get('current_version')) and version_key(update['version'])==version_key(__version__), '更新助手與發布版本不符')
    else:
        require(not plan.get('helper_mode') and newer(update['version']), '更新版本無效或未比目前版本新')
    target = no_links(Path(plan['target']).absolute())
    require(target.suffix.lower() == '.exe' and not target.is_relative_to(root), '更新目標無效')
    require(type(plan['parent_pid']) is int and plan['parent_pid'] > 0, '原程式識別碼無效')
    candidate = no_links(path.parent / 'candidate.exe')
    require(candidate.stat().st_size == update['size'] and file_hash(candidate) == update['sha256'], '更新檔驗證失敗')
    check_exe(candidate)
    return plan, target, candidate, update


def run_helper(path, config, home):
    result_path = Path(home) / 'updates' / 'result.json'
    target = None; parent_exited = False
    try:
        plan, target, candidate, update = load_plan(path, config, home)
        expected_helper=update['sha256'] if plan.get('helper_mode')=='candidate' else plan['old_sha256']
        require(file_hash(sys.executable)==expected_helper, '更新助手與已驗證檔案不符')
        require(file_hash(target)==plan['old_sha256'], '原程式已由其他程序變更')
        wait_parent(plan['parent_pid'],target,on_ready=lambda:atomic_json(Path(path).parent/'helper-ready.json',{'nonce':plan['nonce']}))
        parent_exited = True
        backup = no_links(Path(path).parent / 'previous.exe')
        ack = Path(path).parent / 'started.json'
        def start(exe):
            return subprocess.Popen([str(exe), '--finish-self-update', str(path), plan['nonce']], cwd=str(exe.parent), env=independent_env())
        def healthy(child):
            end = time.monotonic() + 60
            while time.monotonic() < end:
                if ack.exists():
                    try:
                        data = json.loads(ack.read_text('utf-8'))
                        if data == {'nonce':plan['nonce'], 'sha256':update['sha256']}:
                            return True
                    except (OSError, ValueError):
                        pass
                if child.poll() is not None:
                    return False
                time.sleep(.2)
            return False
        def stop(child):
            if child.poll() is None:
                subprocess.run(['taskkill', '/PID', str(child.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                try: child.wait(timeout=10)
                except subprocess.TimeoutExpired: raise SafetyError('新版仍在執行，原版備份已保留，請關閉新版後還原')
        apply_transaction(target, candidate, plan['old_sha256'], update['sha256'], backup, start, healthy, stop)
        try:atomic_json(Path(path).parent/'completed.json',{'ok':True,'nonce':plan['nonce'],'sha256':update['sha256'],'completed_at':time.time()})
        except OSError:pass
        atomic_json(result_path, {'ok':True, 'version':update['version'], 'backup':str(backup), 'target':str(target), 'restarted':True})
        return 0
    except Exception as exc:
        try:atomic_json(Path(path).parent/'failed.json',{'time':time.time()})
        except Exception:pass
        atomic_json(result_path, {'ok':False, 'message':str(exc), 'target':str(target) if target else ''})
        if parent_exited and target and target.exists():
            try:
                # Restart only a verified old executable, never an unvalidated file.
                if file_hash(target) == plan['old_sha256']:
                    subprocess.Popen([str(target)], cwd=str(target.parent), env=independent_env())
            except OSError:
                pass
        return 1


def acknowledge(path, nonce, home):
    path = no_links(Path(path).absolute())
    root = no_links(Path(home).absolute() / 'updates')
    require(path.name == 'plan.json' and path.parent.parent == root, '更新確認路徑無效')
    plan = json.loads(path.read_text('utf-8'))
    require(plan['nonce'] == nonce and os.path.samefile(plan['target'],sys.executable), '更新確認不符')
    metadata = plan['envelope']['payload']['manager_update']
    require(version_key(metadata['version']) == version_key(__version__), '新版內建版本與發布版本不符')
    expected = metadata['sha256']
    require(file_hash(sys.executable) == expected, '新版啟動驗證失敗')
    atomic_json(path.parent / 'started.json', {'nonce':nonce, 'sha256':expected})
