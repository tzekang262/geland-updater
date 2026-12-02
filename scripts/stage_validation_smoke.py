"""Operator-run integration probe: private draft -> real Actions -> D1 result.

This creates no administrator identity and publishes no player version.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from geland.core import canonical, file_hash, sha256, atomic_json, require


def main():
    p=argparse.ArgumentParser();p.add_argument('--ipf',type=Path,required=True);p.add_argument('--wrangler-js',type=Path,required=True);args=p.parse_args()
    root=Path(__file__).resolve().parent.parent;home=root/'runtime/production';home.mkdir(parents=True,exist_ok=True)
    repo='tzekang262/geland-updater';gh=str(root/'runtime/tools/gh.exe');env={**os.environ,'GH_CONFIG_DIR':str(root/'runtime/github-cli'),'WRANGLER_SEND_METRICS':'false','CI':'true'}
    def github(arguments,data=None):
        r=subprocess.run([gh,*arguments],input=data,text=True,encoding='utf-8',capture_output=True,env=env,check=True)
        return json.loads(r.stdout) if arguments[0]=='api' and r.stdout.strip() else r.stdout.strip() or None
    head=github(['api','repos/'+repo+'/commits/main'])['sha'];job=str(uuid.uuid4());digest=file_hash(args.ipf);size=args.ipf.stat().st_size
    require(0<size<90*1024*1024,'Integration sample too large')
    release=github(['api','repos/'+repo+'/releases','--method','POST','--input','-'],json.dumps({'tag_name':'qa-validation-'+job,'target_commitish':head,'name':'Private validation integration '+job,'draft':True,'prerelease':True}))
    url='https://uploads.github.com/repos/'+repo+'/releases/'+str(release['id'])+'/assets?name='+digest+'.ipf'
    asset=github(['api',url,'--method','POST','-H','Content-Type: application/octet-stream','--input',str(args.ipf)])
    require(asset['size']==size and asset['digest']=='sha256:'+digest,'Staged sample hash mismatch')
    policy=json.loads((root/'component-registry.json').read_text('utf-8'))['text'];nonce=secrets.token_urlsafe(32);created=int(time.time())
    values=[job,'qa-validation','text','ipf',digest,size,json.dumps(policy,ensure_ascii=False),sha256(canonical(policy)),release['id'],asset['id'],'uploaded',created,created+3600,nonce,head]
    quoted=[str(v) if isinstance(v,int) else "'"+v.replace("'","''")+"'" for v in values]
    sql='INSERT INTO uploads(id,uid,component,kind,sha256,size,policy,policy_sha256,release_id,asset_id,status,created,expires,nonce,head_sha) VALUES('+','.join(quoted)+');\n'
    sqlpath=home/'qa-validation-stage.sql';sqlpath.write_text(sql,encoding='utf-8')
    subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(root/'cloudflare/wrangler.jsonc'),'--file',str(sqlpath),'--json'],check=True,env=env,capture_output=True,text=True,encoding='utf-8')
    record={'id':job,'uid':'qa-validation','head_sha':head,'sha256':digest,'size':size,'github_release_id':release['id'],'github_asset_id':asset['id'],'draft_tag':release['tag_name'],'created':created,'player_publication_created':False}
    atomic_json(home/'qa-validation-job.json',record)
    github(['workflow','run','validate-upload.yml','--repo',repo,'--ref','main','--field','job_id='+job])
    print(json.dumps(record,ensure_ascii=True))


if __name__=='__main__':main()
