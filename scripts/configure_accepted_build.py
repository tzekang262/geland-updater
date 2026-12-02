"""Trusted operator deployment of an independently accepted game fingerprint."""
import argparse,json,os,secrets,subprocess,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
 parser=argparse.ArgumentParser();parser.add_argument('--build',type=Path,required=True);parser.add_argument('--wrangler-js',type=Path,required=True);args=parser.parse_args()
 build=json.loads(args.build.read_text('utf-8-sig'))
 evidence=json.loads((ROOT/'docs/game-directory-file-acceptance.json').read_text('utf-8'))
 if not evidence.get('game_visual_chat_id_verified') or not evidence.get('english_restore_visual_user_confirmed'):
  raise SystemExit('Game display, chat, ID and English restore acceptance are required')
 home=ROOT/'runtime/production';home.mkdir(exist_ok=True)
 env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false'}
 def wrangler(*extra):
  r=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(ROOT/'cloudflare/wrangler.jsonc'),*extra,'--json'],capture_output=True,text=True,encoding='utf-8',env=env,check=True)
  return [] if "--file" in extra else json.loads(r.stdout)
 for attempt in range(3):
  row=wrangler('--command',"SELECT value,revision FROM settings WHERE key='catalog'")[0]['results'][0]
  cat=json.loads(row['value']);existing=next((b for b in cat['game_builds'] if b['id']==build['id']),None)
  if existing:
   if existing!=build:raise SystemExit('Existing build ID differs; refused to overwrite')
   print('Accepted game build already configured:',build['id']);return
  cat['game_builds'].append(build);cat['sequence']+=1
  candidate=home/'accepted-catalog-candidate.json';candidate.write_text(json.dumps(cat,ensure_ascii=False),'utf-8')
  subprocess.run(['node','--input-type=module','-e',"import fs from 'node:fs';import {checkCatalog} from './cloudflare/src/catalog.js';checkCatalog(JSON.parse(fs.readFileSync(process.argv[1],'utf8')));",str(candidate)],cwd=ROOT,check=True,capture_output=True,text=True,encoding='utf-8')
  quote=lambda value:"'"+str(value).replace("'","''")+"'"
  mutation=secrets.token_hex(16)
  audit=json.dumps({'build':build['id'],'basis':'Owner confirmed Chinese/English display, chat and ID; original hashes verified'},ensure_ascii=False)
  sql="UPDATE settings SET value="+quote(json.dumps(cat,ensure_ascii=False))+",revision=revision+1,mutation="+quote(mutation)+" WHERE key='catalog' AND revision="+str(row['revision'])+";\n"
  sql+="INSERT INTO audit(time,uid,action,detail) SELECT "+str(int(time.time()))+",'operator-deployment','game-build.accept',"+quote(audit)+" WHERE EXISTS(SELECT 1 FROM settings WHERE key='catalog' AND mutation="+quote(mutation)+");\n"
  file=home/'accept-game-build.sql';file.write_text(sql,'utf-8');wrangler('--file',str(file))
  check=wrangler('--command',"SELECT mutation FROM settings WHERE key='catalog'")[0]['results'][0]
  if check['mutation']==mutation:
   print('Accepted game fingerprint configured with audit:',build['id']);return
 raise SystemExit('Catalog changed concurrently; no overwrite performed, retry required')

if __name__=='__main__':main()
