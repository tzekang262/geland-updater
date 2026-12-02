"""Initial, explicitly authorized deployment of the accepted owner-provided IPF."""
import argparse,copy,json,os,secrets,subprocess,time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.core import canonical,file_hash,require,sha256,validate_ipf
ROOT=Path(__file__).resolve().parents[1]
OWNER_UID='iUlOmfuXld4YRxCLmgCm7TmL';VERSION='20261202GEland1'


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--wrangler-js',type=Path,required=True);args=parser.parse_args()
 env={**os.environ,'GH_CONFIG_DIR':str(ROOT/'runtime/github-cli'),'CI':'true','WRANGLER_SEND_METRICS':'false'}
 def gh(path):return json.loads(subprocess.run([str(ROOT/'runtime/tools/gh.exe'),'api',path],check=True,capture_output=True,text=True,encoding='utf-8',env=env).stdout)
 def sql(*extra):
  r=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(ROOT/'cloudflare/wrangler.jsonc'),*extra,'--json'],check=True,capture_output=True,text=True,encoding='utf-8',env=env)
  return [] if '--file' in extra else json.loads(r.stdout)
 proof=json.loads((ROOT/'docs/game-directory-file-acceptance.json').read_text('utf-8'))
 require(proof['game_visual_chat_id_verified'] and proof['english_restore_visual_user_confirmed'] and proof['today_translation_restored_after_english_test'],'Real owner game acceptance is missing')
 rows=sql('--command',"SELECT provider FROM identities WHERE uid='"+OWNER_UID+"'")[0]['results']
 require({r['provider'] for r in rows}=={'discord','google'},'Verified owner attribution is missing')
 source=Path(r'C:\Users\KANG\Desktop\漢化\dictionary.ipf');digest=file_hash(source)
 prior=json.loads((ROOT/'docs/worker-actions-integration.json').read_text('utf-8'))
 require(digest==prior['validated_sha256'] and prior['real_actions_file_validation_passed'],'Source differs from Actions-validated bytes')
 release=gh('repos/tzekang262/geland-updater/releases/tags/translation-'+VERSION)
 require(not release['draft'] and release['author']['login']=='tzekang262' and release['tag_name']=='translation-'+VERSION,'Official publication source mismatch')
 require(len(release['assets'])==1 and release['assets'][0]['name']=='dictionary.ipf','Only the requested single IPF may be published')
 asset=release['assets'][0];require(asset['digest']=='sha256:'+digest and asset['size']==source.stat().st_size,'Published file differs from reviewed source')
 url='https://github.com/tzekang262/geland-updater/releases/download/translation-'+VERSION+'/dictionary.ipf'
 require(asset['browser_download_url']==url,'Download URL is not fixed to the official repository')
 home=ROOT/'runtime/production';timestamp=int(time.time());vid=VERSION+'-text'
 for attempt in range(3):
  row=sql('--command',"SELECT value,revision FROM settings WHERE key='catalog'")[0]['results'][0];cat=json.loads(row['value'])
  existing=next((r for r in cat['releases'] if r['id']==VERSION),None)
  if existing:
   require(existing['author_id']==OWNER_UID and existing['components'].get('text')==vid,'Existing publication differs')
   print('Accepted translation already pinned:',VERSION);return
  build=json.loads((ROOT/'docs/samples/game-build-approved.json').read_text('utf-8'))
  require(build in cat['game_builds'],'Accepted build not configured')
  component=copy.deepcopy(cat['components']['text']);validate_ipf(source.read_bytes(),component)
  policy=sha256(canonical(component));cat.setdefault('policies',{})[policy]=component
  notes='更新文字漢化：角色技能、角色戒指、姿勢書與新增活動用語。本版未製作中文地圖。'
  version={'id':vid,'component':'text','version':VERSION,'author':'GEland','author_id':OWNER_UID,'sha256':digest,'size':asset['size'],'url':url,'game_builds':[build['id']],'compatibility':'GEland-'+build['id'],'withdrawn':False,'published_at':timestamp,'notes':notes,'validation_policy_id':policy}
  cat['versions'].append(version);cat['releases'].append({'id':VERSION,'author':'GEland','author_id':OWNER_UID,'components':{'text':vid},'notes':notes,'published_at':timestamp,'withdrawn':False,'pending':False,'details':None});cat['recommended']=VERSION;cat['sequence']+=1
  candidate=home/'translation-catalog-candidate.json';candidate.write_text(json.dumps(cat,ensure_ascii=False),'utf-8')
  subprocess.run(['node','--input-type=module','-e',"import fs from 'node:fs';import {checkCatalog} from './cloudflare/src/catalog.js';checkCatalog(JSON.parse(fs.readFileSync(process.argv[1],'utf8')));",str(candidate)],cwd=ROOT,check=True,capture_output=True)
  q=lambda value:"'"+str(value).replace("'","''")+"'";mutation=secrets.token_hex(16)
  query="UPDATE settings SET value="+q(json.dumps(cat,ensure_ascii=False))+",revision=revision+1,mutation="+q(mutation)+" WHERE key='catalog' AND revision="+str(row['revision'])+";\n"
  detail={'version':VERSION,'author_uid':OWNER_UID,'sha256':digest,'release_id':release['id'],'validation_run':prior['workflow_run'],'method':'trusted initial deployment; daily author API still requires App authorization'}
  query+="INSERT INTO audit(time,uid,action,detail) SELECT "+str(timestamp)+",'operator-deployment','translation.bootstrap',"+q(json.dumps(detail))+" WHERE EXISTS(SELECT 1 FROM settings WHERE key='catalog' AND mutation="+q(mutation)+");"
  path=home/'pin-translation.sql';path.write_text(query,'utf-8');sql('--file',str(path))
  if sql('--command',"SELECT mutation FROM settings WHERE key='catalog'")[0]['results'][0]['mutation']==mutation:
   print('Single-IPF recommended translation pinned:',VERSION);return
 raise SystemExit('Concurrent catalog update; retry required')

if __name__=='__main__':main()
