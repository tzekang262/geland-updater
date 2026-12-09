"""Pin a CI-verified public manager release during trusted operator bootstrap."""
import argparse,json,os,secrets,subprocess,time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.core import require,file_hash
from geland.updater import newer
ROOT=Path(__file__).resolve().parents[1]


def main():
 p=argparse.ArgumentParser();p.add_argument('--wrangler-js',type=Path,required=True);p.add_argument('--version',required=True);p.add_argument('--ci-run',required=True,type=int);p.add_argument('--commit',required=True);p.add_argument('--binary',required=True,type=Path);p.add_argument('--smoke',required=True,type=Path);a=p.parse_args()
 version=a.version
 from geland.updater import version_key
 require(version_key(version),'Invalid manager version')
 env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false','GH_CONFIG_DIR':str(ROOT/'runtime/github-cli')}
 def gh(path):
  r=subprocess.run([str(ROOT/'runtime/tools/gh.exe'),'api',path],capture_output=True,text=True,encoding='utf-8',env=env,check=True);return json.loads(r.stdout)
 release=gh('repos/tzekang262/geland-updater/releases/tags/manager-'+version)
 run=gh('repos/tzekang262/geland-updater/actions/runs/'+str(a.ci_run))
 require(run['conclusion']=='success' and run['head_sha']==a.commit,'CI provenance failed')
 require(release['draft'] is False and release['tag_name']=='manager-'+version,'Release is not public')
 require(release['author']['login'] in ('tzekang262','github-actions[bot]'),'Release publisher is not approved')
 asset=next(x for x in release['assets'] if x['name']=='GEland.exe')
 binary=a.binary;digest=file_hash(binary)
 require(asset['digest']=='sha256:'+digest and asset['size']==binary.stat().st_size,'GitHub asset digest differs from verified CI artifact')
 smoke=json.loads(a.smoke.read_text('utf-8'))
 require(smoke['version']==version and smoke['frozen'] and smoke['production_api_configured'],'Frozen startup verification failed')
 from urllib.parse import quote
 expected='https://github.com/tzekang262/geland-updater/releases/download/manager-'+version+'/'+quote('GEland.exe')
 require(asset['browser_download_url']==expected,'Asset URL is not the fixed official source')
 update={'version':version,'sha256':digest,'size':asset['size'],'url':expected}
 def sql(*args):
  r=subprocess.run(['node',str(a.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(ROOT/'cloudflare/wrangler.jsonc'),*args,'--json'],capture_output=True,text=True,encoding='utf-8',env=env,check=True)
  return [] if '--file' in args else json.loads(r.stdout)
 home=ROOT/'runtime/production'
 for attempt in range(3):
  row=sql('--command',"SELECT value,revision FROM settings WHERE key='catalog'")[0]['results'][0]
  cat=json.loads(row['value']);current=cat.get('manager_update')
  if current==update:print('Verified manager update already pinned');return
  require(not current or newer(update['version'],current['version']),'Refused to replace equal or newer manager metadata')
  cat['manager_update']=update;cat['sequence']+=1
  path=home/'manager-catalog-candidate.json';path.write_text(json.dumps(cat,ensure_ascii=False),'utf-8')
  subprocess.run(['node','--input-type=module','-e',"import fs from 'node:fs';import {checkCatalog} from './cloudflare/src/catalog.js';checkCatalog(JSON.parse(fs.readFileSync(process.argv[1],'utf8')));",str(path)],cwd=ROOT,check=True,capture_output=True)
  q=lambda value:"'"+str(value).replace("'","''")+"'";mutation=secrets.token_hex(16)
  # Patch only update metadata; a full catalog literal can exceed D1's SQL limit
  # once several historical resource-validation policies have accumulated.
  query="UPDATE settings SET value=json_set(value,'$.manager_update',json("+q(json.dumps(update,ensure_ascii=False))+"),'$.sequence',json_extract(value,'$.sequence')+1),revision=revision+1,mutation="+q(mutation)+" WHERE key='catalog' AND revision="+str(row['revision'])+";\n"
  query+="INSERT INTO audit(time,uid,action,detail) SELECT "+str(int(time.time()))+",'operator-deployment','manager-update.bootstrap',"+q(json.dumps({'version':version,'sha256':digest,'ci_run':run['id'],'release_id':release['id']}))+" WHERE EXISTS(SELECT 1 FROM settings WHERE key='catalog' AND mutation="+q(mutation)+");"
  path=home/'pin-manager-update.sql';path.write_text(query,'utf-8');sql('--file',str(path))
  if sql('--command',"SELECT mutation FROM settings WHERE key='catalog'")[0]['results'][0]['mutation']==mutation:
   print('CI verified public manager update pinned:',version);return
 raise SystemExit('Concurrent catalog change; retry required')

if __name__=='__main__':main()
