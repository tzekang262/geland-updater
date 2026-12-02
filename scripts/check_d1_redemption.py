"""Live D1 race probe using two short-lived, unprivileged disposable sessions.

No OAuth identity or administrator is created. All temporary grants and sessions
are removed in finally; the audit keeps the fact that the probe ran.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import urllib.request
import urllib.error
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from geland.core import atomic_json


def main():
    p=argparse.ArgumentParser();p.add_argument('--wrangler-js',type=Path,required=True);args=p.parse_args();root=Path(__file__).resolve().parent.parent
    env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false'};base=json.loads((root/'client-config.json').read_text('utf-8'))['api'];clock=int(time.time());prefix='qa-redeem-'+secrets.token_hex(6)
    tokens=[secrets.token_urlsafe(32) for _ in range(2)];uids=[prefix+'-'+str(i) for i in range(2)];code=secrets.token_urlsafe(24);digest=lambda value:hashlib.sha256(value.encode()).hexdigest()
    def sql(command):
        result=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(root/'cloudflare/wrangler.jsonc'),'--command',command,'--json'],check=True,capture_output=True,text=True,encoding='utf-8',env=env)
        return json.loads(result.stdout)[0]['results']
    grant=json.dumps({'name':'Disposable redemption probe','expires':clock+120,'components':['text'],'direct_publish':False})
    setup=';'.join("INSERT INTO sessions(hash,uid,expires) VALUES('%s','%s',%d)"%(digest(token),uid,clock+120) for token,uid in zip(tokens,uids))
    setup+=";INSERT INTO invites(hash,payload,expires) VALUES('%s','%s',%d)"%(digest(code),grant,clock+120)
    statuses=[]
    try:
        sql(setup)
        def redeem(token):
            request=urllib.request.Request(base+'/redeem',data=json.dumps({'code':code}).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'GElandManager/0.2.0'})
            try:
                with urllib.request.urlopen(request,timeout=30) as r:r.read();return r.status
            except urllib.error.HTTPError as e:e.read();return e.code
        with ThreadPoolExecutor(max_workers=2) as pool:statuses=list(pool.map(redeem,tokens))
        assert sorted(statuses)==[200,400],statuses
        count=sql("SELECT count(*) AS n FROM grants WHERE uid IN ('%s','%s')"%tuple(uids))[0]['n'];assert count==1,count
    finally:
        sql("DELETE FROM sessions WHERE uid IN ('%s','%s');DELETE FROM grants WHERE uid IN ('%s','%s');DELETE FROM invites WHERE hash='%s'"%(*uids,*uids,digest(code)))
    remaining=sql("SELECT (SELECT count(*) FROM sessions WHERE uid IN ('%s','%s'))+(SELECT count(*) FROM grants WHERE uid IN ('%s','%s')) AS n"%(*uids,*uids))[0]['n'];assert remaining==0
    report={'checked_date':'2026-12-02','real_https_and_remote_d1':True,'competing_redemption_statuses':sorted(statuses),'grants_created':count,'temporary_sessions_and_grants_removed':True,'oauth_identities_created':0,'administrator_accounts_created':0,'real_oauth_tested':False}
    atomic_json(root/'docs/d1-redemption-integration.json',report);print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
