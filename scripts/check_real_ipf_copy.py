"""Exercise real game IPF bytes only inside an isolated copied directory."""
import argparse,copy,json,os,shutil,struct,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.core import Installer,SafetyError,file_hash,sha256,validate_ipf,atomic_json


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--game',type=Path,required=True);parser.add_argument('--dictionary',type=Path,required=True);args=parser.parse_args()
 project=Path(__file__).resolve().parents[1];output=project/'runtime/real-ipf-acceptance';output.mkdir(exist_ok=True)
 build=json.loads((project/'docs/samples/game-build-candidate.json').read_text('utf-8'))
 original_hashes={p:file_hash(args.game/p) for p in [build['exe_path'],*build['fingerprints']]}
 assert original_hashes[build['exe_path']]==build['exe_sha256']
 assert all(original_hashes[p]==h for p,h in build['fingerprints'].items())
 component=json.loads((project/'component-registry.json').read_text('utf-8'))['text']
 first=args.dictionary.read_bytes();assert len(validate_ipf(first,component))==7
 # Distinct archive digest, identical reviewed resources; fixture never published.
 end=first.rfind(b'PK\x05\x06');assert end>=0
 marker=b'ISOLATED ACCEPTANCE FIXTURE ONLY'
 second=first[:end+20]+struct.pack('<H',len(marker))+marker
 validate_ipf(second,component)
 results={}
 with tempfile.TemporaryDirectory(dir=output) as temp:
  root=Path(temp)/'game-copy';root.mkdir()
  for p in original_hashes:
   target=root/p;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(args.game/p,target)
  build=copy.deepcopy(build);build['id']='isolated-real-ipf-test';build['original_sources']['text']['restore_approved']=True
  cat={'schema':1,'sequence':1,'components':{'text':component},'game_builds':[build],'versions':[],'releases':[],'recommended':'r1'}
  data={}
  for id,payload,author,group in [('v1',first,'A','compatible'),('v2',second,'A','compatible'),('other',second,'B','incompatible')]:
   data[id]=payload;cat['versions'].append({'id':id,'component':'text','version':id,'author':author,'author_id':author,'sha256':sha256(payload),'size':len(payload),'url':'https://test.invalid/'+id,'game_builds':[build['id']],'compatibility':group,'withdrawn':False})
   cat['releases'].append({'id':'r'+id[1:] if id.startswith('v') else 'other','components':{'text':id},'author':author,'author_id':author,'withdrawn':False})
  installer=Installer(root,cat,running=lambda:False)
  fetch=lambda v:data[v['id']]
  assert installer.install('r1',['text'],fetch)==['text'];assert file_hash(root/'ge/dictionary.ipf')==sha256(first);results['first_install']=True
  saved=file_hash(installer.original('text'))
  installer.install('r2',['text'],fetch);assert file_hash(root/'ge/dictionary.ipf')==sha256(second);results['update']=True
  installer.install('r1',['text'],fetch,{'text':'v1'});assert file_hash(root/'ge/dictionary.ipf')==sha256(first);results['component_rollback']=True
  installer.install('r2',[],fetch);assert file_hash(root/'ge/dictionary.ipf')==sha256(first);results['unchecked_component_preserved']=True
  try:installer.install('r2',['text'],lambda v:b'broken download')
  except SafetyError:pass
  else:raise AssertionError('Bad download accepted')
  assert file_hash(root/'ge/dictionary.ipf')==sha256(first);results['download_failure_preserves_install']=True
  real_replace=os.replace;failed=False
  def failing_replace(source,target):
   nonlocal failed
   if Path(target)==root/'ge/dictionary.ipf' and not failed:
    failed=True;raise PermissionError('isolated simulated write failure')
   return real_replace(source,target)
  try:
   with patch('geland.core.os.replace',side_effect=failing_replace):installer.install('r2',['text'],fetch)
  except PermissionError:pass
  assert failed and file_hash(root/'ge/dictionary.ipf')==sha256(first);results['write_failure_rollback']=True
  installer.restore(['text']);assert not (root/'ge/dictionary.ipf').exists();assert file_hash(root/'ge/dictionary00000.ipf')==build['originals']['text'];results['original_overlay_restore']=True
  assert file_hash(installer.original('text'))==saved;results['original_backup_immutable']=True
  installer.install('r1',['text'],fetch);assert file_hash(root/'ge/dictionary.ipf')==sha256(first);results['reinstall_after_restore']=True
 assert all(file_hash(args.game/p)==h for p,h in original_hashes.items())
 report={'date':'2026-12-02','real_game_directory_written':False,'game_display_chat_id_tested':False,'restore_approval_only_for_disposable_copy':True,'dictionary_sha256':sha256(first),'checks':results,'source_fingerprints_unchanged':True}
 atomic_json(project/'docs/real-ipf-copy-acceptance.json',report);print(json.dumps(report,ensure_ascii=True))

if __name__=='__main__':main()
