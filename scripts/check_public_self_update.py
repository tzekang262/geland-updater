"""Exercise a genuine legacy frozen helper against the current signed public release."""
import argparse,json,os,shutil,subprocess,time,uuid
from datetime import datetime,timezone,timedelta
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.client import Client
from geland.core import read_json,file_hash,download,atomic_json,no_links,require
from geland.updater import launch_helper
ROOT=Path(__file__).resolve().parents[1]


def main():
 p=argparse.ArgumentParser();p.add_argument('--old-exe',type=Path,required=True);p.add_argument('--old-version',required=True);p.add_argument('--new-version',required=True);p.add_argument('--candidate-helper',action='store_true');a=p.parse_args()
 old=no_links(a.old_exe);require(old.is_relative_to(ROOT/'dist'),'Use only an already reviewed dist binary')
 root=no_links(ROOT/'runtime/public-update-acceptance'/uuid.uuid4().hex);root.mkdir(parents=True);home=root/'client';home.mkdir();target=root/'GElandManager.exe';shutil.copyfile(old,target);old_hash=file_hash(target)
 env={**os.environ,'GELAND_CLIENT_HOME':str(home),'PYINSTALLER_RESET_ENVIRONMENT':'1','GELAND_DISABLE_DESKTOP_SHORTCUT':'1'}
 startup=subprocess.STARTUPINFO();startup.dwFlags|=subprocess.STARTF_USESHOWWINDOW;startup.wShowWindow=0
 smoke=root/'old-smoke.json';parent=subprocess.Popen([str(target),'--smoke-test',str(smoke)],env=env,startupinfo=startup);parent.wait(timeout=25)
 require(read_json(smoke)['version']==a.old_version,'Old binary version differs')
 c=Client(read_json(ROOT/'client-config.json'),home=home);envelope,cat=c.catalog_document();meta=cat['manager_update'];require(meta['version']==a.new_version,'Public version differs')
 folder=no_links(home/'updates'/uuid.uuid4().hex);folder.mkdir(parents=True);(folder/'candidate.exe').write_bytes(download(meta['url'],c.hosts,meta['sha256'],meta['size']));shutil.copyfile(folder/'candidate.exe' if a.candidate_helper else target,folder/'update-helper.exe')
 plan=folder/'plan.json';payload={'schema':1,'target':str(target),'parent_pid':parent.pid,'old_sha256':old_hash,'envelope':envelope,'nonce':uuid.uuid4().hex}
 if a.candidate_helper:payload.update(helper_mode='candidate',current_version=a.old_version)
 atomic_json(plan,payload)
 previous=os.environ.get('GELAND_CLIENT_HOME');previous_shortcut=os.environ.get('GELAND_DISABLE_DESKTOP_SHORTCUT');os.environ['GELAND_CLIENT_HOME']=str(home);os.environ['GELAND_DISABLE_DESKTOP_SHORTCUT']='1'
 try:helper=launch_helper(plan)
 finally:
  if previous is None:os.environ.pop('GELAND_CLIENT_HOME',None)
  else:os.environ['GELAND_CLIENT_HOME']=previous
  if previous_shortcut is None:os.environ.pop('GELAND_DISABLE_DESKTOP_SHORTCUT',None)
  else:os.environ['GELAND_DISABLE_DESKTOP_SHORTCUT']=previous_shortcut
 result_path=home/'updates/result.json';deadline=time.monotonic()+90
 while time.monotonic()<deadline and not result_path.exists():time.sleep(.2)
 require(result_path.exists(),'Updater result missing');result=read_json(result_path);require(result['ok'],result.get('message','Update failed'))
 require(file_hash(target)==meta['sha256'] and file_hash(Path(result['backup']))==old_hash,'Update or backup digest differs')
 if a.candidate_helper:require(Path(result['backup']).parent==folder,'Backup was left beside the application')
 require(read_json(folder/'started.json')['sha256']==meta['sha256'],'Frozen UI acknowledgement missing');helper.wait(timeout=15)
 require(target.is_relative_to(ROOT/'runtime/public-update-acceptance'),'Test cleanup scope mismatch')
 subprocess.run(['powershell','-NoProfile','-Command',"Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -eq $env:GELAND_E2E_EXPECTED_EXE } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],env={**os.environ,'GELAND_E2E_EXPECTED_EXE':str(target)},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
 report={'date':datetime.now(timezone(timedelta(hours=8))).date().isoformat(),'old_version':a.old_version,'new_version':a.new_version,'source_signature_verified':True,'official_download_sha256':meta['sha256'],'actual_legacy_helper_used':not a.candidate_helper,'candidate_helper_used':a.candidate_helper,'backup_in_update_data_directory':Path(result['backup']).parent==folder,'retained_exited_parent_handle_tested':True,'new_frozen_ui_start_acknowledged':True,'old_backup_verified':True,'disposable_copy_only':True,'success':True}
 atomic_json(ROOT/('docs/public-self-update-'+a.new_version+'-verification.json'),report);print(json.dumps(report))

if __name__=='__main__':main()
