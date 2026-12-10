"""Verify real map archives with unregistered text in disposable game copies."""
from pathlib import Path
import copy,json,sys,tempfile,shutil,os,struct
from unittest.mock import patch
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from geland.client import Client
from geland.core import Installer,detect_build,file_hash,sha256,atomic_json,SafetyError
from geland import __version__

def main():
 G=Path(r'D:\Steam D\steamapps\common\Granado Espada For SEA');T=Path(r'D:\GPT\GEland翻譯_20261203')
 out=R/'runtime/map-only-external-text';out.mkdir(exist_ok=True)
 client=Client(json.loads((R/'client-config.json').read_text('utf-8')),home=out/'client')
 cat=client.catalog();build_id=detect_build(G,cat);build=next(b for b in cat['game_builds'] if b['id']==build_id)
 vm=next(v for v in cat['versions'] if v['component']=='map' and build_id in v['game_builds'] and not v.get('withdrawn'))
 vt=next(v for v in cat['versions'] if v['component']=='text' and build_id in v['game_builds'] and not v.get('withdrawn'))
 release=next(r for r in cat['releases'] if r['components'].get('map')==vm['id'] and not r.get('withdrawn'))
 payload=client.fetch(vm);assert sha256(payload)==vm['sha256']
 pointer=json.loads((T/'工作/最新候選.json').read_text('utf-8'));external=Path(pointer['path']).read_bytes();digest=sha256(external)
 if any(v['component']=='text' and v['sha256']==digest for v in cat['versions']):
  # An archive comment changes only the fixture hash, retaining all genuine IPF resources.
  end=external.rfind(b'PK\x05\x06');assert end>=0
  marker=b'UNREGISTERED EXTERNAL TEXT - DISPOSABLE TEST ONLY'
  external=external[:end+20]+struct.pack('<H',len(marker))+marker;digest=sha256(external)
 assert not any(v['component']=='text' and v['sha256']==digest for v in cat['versions'])
 manifest=json.loads((T/'工作/20261209_原廠更新/資源完整性.json').read_text('utf-8'));map_original=Path(manifest['新版/ui00041.ipf']['source'])
 assert file_hash(map_original)==build['originals']['map']
 fingerprint_paths={build['exe_path'],*build.get('fingerprints',{})}
 watched=fingerprint_paths|{'ge/dictionary.ipf','ge/ui00041.ipf'};source_hashes={p:file_hash(G/p) for p in watched if (G/p).is_file()}
 results={}
 with tempfile.TemporaryDirectory(prefix='map-only-',dir=out) as folder:
  temp=Path(folder).resolve();assert temp.is_relative_to(out.resolve())
  def setup(name,history):
   root=temp/name
   for relative in fingerprint_paths:
    p=root/relative;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(G/relative,p)
   shutil.copyfile(map_original,root/'ge/ui00041.ipf');(root/'ge/dictionary.ipf').write_bytes(external)
   inst=Installer(root,cat,running=lambda:False);inst.home.mkdir(exist_ok=True)
   if history:
    original=inst.original('text');original.parent.mkdir(parents=True);original.write_bytes((root/build['original_sources']['text']['path']).read_bytes())
    atomic_json(inst.state_path,{'build':build_id,'components':{'text':vt['id']},'hashes':{'text':vt['sha256']}})
   return inst
  for history in [False,True]:
   inst=setup('existing-record' if history else 'fresh',history);fetches=[]
   def fetch(v):fetches.append(v['component']);assert v['id']==vm['id'];return payload
   assert inst.install(release['id'],['map'],fetch)==['map'];assert fetches==['map']
   assert file_hash(inst.target('text'))==digest and file_hash(inst.target('map'))==vm['sha256']
   state=inst.state();assert 'text' not in state['components'] and state['external_components']['text']=={'sha256':digest,'verified':False}
   if history:assert file_hash(inst.original('text'))==build['originals']['text']
   else:assert not inst.original('text').exists()
   fetches.clear();assert inst.install(release['id'],['map'],fetch)==[] and not fetches
   inst.restore(['map']);assert file_hash(inst.target('map'))==build['originals']['map'] and file_hash(inst.target('text'))==digest
   results['with_previous_record' if history else 'without_previous_record']=True
  for failure in ['download','post-write']:
   inst=setup('failure-'+failure,True);replace=inst.replace;failed=False
   def fail_once(target,data):
    nonlocal failed
    replace(target,data)
    if target==inst.target('map') and not failed:failed=True;raise OSError('simulated failure after map write')
   def fetch(v):
    if failure=='download':raise OSError('simulated map download failure')
    return payload
   try:
    with patch.object(inst,'replace',side_effect=fail_once) if failure=='post-write' else patch.object(inst,'running',return_value=False):
     inst.install(release['id'],['map'],fetch)
   except OSError:pass
   else:raise AssertionError('Expected failure did not occur')
   assert file_hash(inst.target('text'))==digest and file_hash(inst.target('map'))==build['originals']['map']
   assert file_hash(inst.original('text'))==build['originals']['text'];results[failure+'_rollback']=True
 assert all(file_hash(G/p)==h for p,h in source_hashes.items())
 report={'date_UTC8':'2026-12-10','version':__version__,'game_build':build_id,'map_sha256':vm['sha256'],'unregistered_text_sha256':digest,'checks':results,'map_only_downloads':True,'external_text_not_modified_or_adopted':True,'original_text_backup_unchanged':True,'actual_game_files_unchanged':True,'game_visual_tested':False}
 (R/('docs/map-only-external-text-'+__version__+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report))
if __name__=='__main__':main()
