"""Remove obsolete recommendation metadata with revision checking and an audit entry."""
import argparse,json,os,secrets,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--wrangler-js',type=Path,required=True);args=parser.parse_args()
    env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false'}
    def sql(*options):
        result=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(ROOT/'cloudflare/wrangler.jsonc'),*options,'--json'],env=env,capture_output=True,text=True,encoding='utf-8',check=True)
        return [] if "--file" in options else json.loads(result.stdout)
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    for attempt in range(3):
        row=sql('--command',"SELECT value,revision FROM settings WHERE key='catalog'")[0]['results'][0]
        cat=json.loads(row['value'])
        if cat.get('recommended') is None:
            print('Recommendation metadata is already disabled');return
        previous=cat['recommended'];cat['recommended']=None;cat['sequence']+=1
        mutation=secrets.token_hex(16)
        statement="UPDATE settings SET value="+quote(json.dumps(cat,ensure_ascii=False))+",revision=revision+1,mutation="+quote(mutation)+" WHERE key='catalog' AND revision="+str(row['revision'])+";\n"
        statement+="INSERT INTO audit(time,uid,action,detail) SELECT "+str(int(time.time()))+",'operator-deployment','release.recommendations_removed',"+quote(json.dumps({'previous':previous}))+" WHERE EXISTS(SELECT 1 FROM settings WHERE key='catalog' AND mutation="+quote(mutation)+");"
        path=ROOT/'runtime/production/disable-recommendations.sql';path.parent.mkdir(parents=True,exist_ok=True);path.write_text(statement,encoding='utf-8')
        sql('--file',str(path))
        result=sql('--command',"SELECT mutation FROM settings WHERE key='catalog'")[0]['results'][0]
        if result['mutation']==mutation:
            print('Removed recommendation metadata with revision check and audit');return
    raise SystemExit('Concurrent catalog change: retry')
if __name__=='__main__':main()
