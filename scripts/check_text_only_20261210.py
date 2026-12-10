"""Real IPF acceptance in disposable copies. No production writes or game writes."""
from pathlib import Path
import copy,json,sys,tempfile,shutil,threading,urllib.request,base64
from http.server import ThreadingHTTPServer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R))
from geland.client import Client
from geland.core import Installer,file_hash,import_bundle,validate_ipf,verify_catalog,sha256,canonical
from geland.service import Service
from geland.server import handler

def main():
 G=Path(r'D:\Steam D\steamapps\common\Granado Espada For SEA')
 T=Path(r'D:\GPT\GEland翻譯_20261203');meta=json.loads((T/'工作/最新候選.json').read_text('utf-8'));candidate=Path(meta['path'])
 out=R/'runtime/text-only-20261210';out.mkdir(exist_ok=True)
 client=Client(json.loads((R/'client-config.json').read_text('utf-8')),home=out/'client-cache')
 envelope,cat=client.catalog_document()
 from geland.core import detect_build
 build_id=detect_build(G,cat);build=next(b for b in cat['game_builds'] if b['id']==build_id)
 payload=candidate.read_bytes();assert sha256(payload)==meta['sha256']
 bundle=import_bundle(candidate,[Path(c['target']).name for c in cat['components'].values()])
 assert set(bundle['files'])=={'dictionary.ipf'}
 resources=validate_ipf(payload,cat['components']['text']);assert len(resources)==7
 fingerprints={build['exe_path'],*build.get('fingerprints',{})}
 watched=fingerprints|{'ge/dictionary.ipf','ge/ui00041.ipf'}
 before={p:file_hash(G/p) for p in watched if (G/p).is_file()}
 public_text=next(v for v in cat['versions'] if not v.get('withdrawn') and v['component']=='text' and build_id in v['game_builds'])
 public_text_payload=client.fetch(public_text);assert sha256(public_text_payload)==public_text['sha256']
 map_version=next(v for v in cat['versions'] if not v.get('withdrawn') and v['component']=='map' and build_id in v['game_builds'])
 map_payload=client.fetch(map_version);assert sha256(map_payload)==map_version['sha256']
 manifest=json.loads((T/'工作/20261209_原廠更新/資源完整性.json').read_text('utf-8'))
 original_map=Path(manifest['新版/ui00041.ipf']['source']);assert file_hash(original_map)==build['originals']['map']
 checks={};fetches=[]
 with tempfile.TemporaryDirectory(prefix='text-only-',dir=out) as folder:
  temp=Path(folder).resolve();assert temp.is_relative_to(out.resolve())
  key=Ed25519PrivateKey.generate();service=Service(temp/'server',key,['discord:qa-text-only'],components=cat['components'],public_url='https://isolated.invalid')
  with service.db() as db:db.execute("INSERT INTO identities VALUES('discord','qa-text-only','local-qa')")
  token=service.session('local-qa');service.configure(token,'game_builds',[build])
  http=ThreadingHTTPServer(('127.0.0.1',0),handler(service));thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
  origin='http://127.0.0.1:'+str(http.server_port)
  def request(path,value=None,raw=None):
   data=raw if raw is not None else canonical(value) if value is not None else None
   headers={'Authorization':'Bearer '+token,'Content-Type':'application/octet-stream' if raw is not None else 'application/json'}
   with urllib.request.urlopen(urllib.request.Request(origin+path,data=data,headers=headers),timeout=40) as response:return json.load(response)
  def fetch(v):
   fetches.append(v['component']);assert v['component']=='text','Map must not download during text-only installation'
   with urllib.request.urlopen(origin+'/files/'+v['sha256'],timeout=40) as response:return response.read()
  def game_copy(name,map_bytes):
   root=temp/name
   for relative in fingerprints:
    dest=root/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(G/relative,dest)
   (root/'ge/ui00041.ipf').write_bytes(map_bytes)
   return root
  try:
   uploaded=request('/upload/text/ipf',raw=payload);assert uploaded['sha256']==meta['sha256'];checks['actual_dictionary_only_http_upload']=True
   release=request('/publish',{'id':'qa-text-only','updates':{'text':uploaded['sha256']},'game_builds':[build_id],'compatibility':map_version['compatibility'],'notes':'Disposable local test; not a public release'})
   assert release['components']=={'text':'qa-text-only.text'} and release['details'] is None;checks['no_map_or_xlsx_required']=True
   public_key=base64.b64encode(key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
   with urllib.request.urlopen(origin+'/catalog') as response:local_cat=verify_catalog(json.load(response),public_key)
   root=game_copy('fresh-game',original_map.read_bytes());map_hash=file_hash(root/'ge/ui00041.ipf')
   installer=Installer(root,local_cat,running=lambda:False);assert installer.install('qa-text-only',['text'],fetch)==['text']
   assert file_hash(root/'ge/dictionary.ipf')==meta['sha256'];assert file_hash(root/'ge/ui00041.ipf')==map_hash
   assert fetches==['text'];checks['fresh_text_only_install_no_map_version']=True;checks['original_map_untouched']=True
   assert not installer.original('map').exists();checks['no_map_backup_created']=True
   installer.restore(['text']);assert not (root/'ge/dictionary.ipf').exists();assert file_hash(root/'ge/ui00041.ipf')==map_hash;checks['text_restore_preserves_map']=True
   # A compatible previously installed map remains recognized without downloading it again.
   compatible=copy.deepcopy(local_cat);compatible['versions'].append(map_version);compatible['policies']=cat.get('policies',{})
   root2=game_copy('existing-map-game',map_payload);map_hash=file_hash(root2/'ge/ui00041.ipf');fetches.clear()
   installer2=Installer(root2,compatible,running=lambda:False);assert installer2.install('qa-text-only',['text'],fetch)==['text']
   assert installer2.state()['components']['map']==map_version['id'];assert file_hash(root2/'ge/ui00041.ipf')==map_hash and fetches==['text'];checks['existing_compatible_map_preserved_without_download']=True
   # A text-only replacement still validates exactly the same resource policy.
   installer2.restore(['text']);assert file_hash(root2/'ge/ui00041.ipf')==map_hash
  finally:http.shutdown();http.server_close();thread.join(timeout=5)
 assert all(file_hash(G/p)==h for p,h in before.items())
 report={'date_UTC8':'2026-12-10','manager_version':'0.5.10','candidate_sha256':meta['sha256'],'signed_production_catalog_sequence':cat['sequence'],'game_build':build_id,'dictionary_resources_verified':len(resources),'checks':checks,'production_public_text_https_download_verified':True,'production_public_map_https_download_verified':True,'production_upload_or_publish_performed':False,'isolated_local_http_pipeline_tested':True,'real_game_files_unchanged':True,'game_visual_tested':False}
 (R/'docs/text-only-acceptance-20261210.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps(report,ensure_ascii=True))
if __name__=='__main__':main()
