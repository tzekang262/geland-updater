"""One-time operator setup; reads secrets locally, never prints their values."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

ALLOWED={'DISCORD_CLIENT_ID','DISCORD_CLIENT_SECRET','GOOGLE_CLIENT_ID','GOOGLE_CLIENT_SECRET','GITHUB_TOKEN','GITHUB_APP_ID','GITHUB_INSTALLATION_ID','GITHUB_APP_PRIVATE_KEY','GITHUB_APP_PRIVATE_KEY_FILE','ADMIN_SUBJECTS'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path);parser.add_argument('--admin-uid');parser.add_argument('--wrangler-js',type=Path,required=True);args=parser.parse_args()
    root=Path(__file__).resolve().parent.parent;home=root/'runtime/production';home.mkdir(parents=True,exist_ok=True)
    config=root/'cloudflare/wrangler.jsonc';env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false'}
    values=json.loads(args.input.read_text('utf-8')) if args.input else {}
    if set(values)-ALLOWED:raise SystemExit('Unknown setting names; no secrets were applied')
    if args.admin_uid:
        if not re.fullmatch(r'[A-Za-z0-9_-]{10,100}',args.admin_uid):raise SystemExit('Invalid account code')
        query="SELECT provider,subject FROM identities WHERE uid='"+args.admin_uid+"'"
        result=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(config),'--command',query,'--json'],check=True,capture_output=True,text=True,encoding='utf-8',env=env)
        rows=json.loads(result.stdout)[0]['results']
        if not rows or any(r['provider'] not in ('discord','google') for r in rows):raise SystemExit('No independently verified Discord/Google identity matches that account code')
        values['ADMIN_SUBJECTS']=','.join(r['provider']+':'+r['subject'] for r in rows)
    for key,value in values.items():
        if not isinstance(value,str) or not value.strip() or value.startswith('REPLACE_'):raise SystemExit('Missing value for '+key)
    for prefix in ('DISCORD','GOOGLE'):
        if (prefix+'_CLIENT_ID' in values)!=(prefix+'_CLIENT_SECRET' in values):raise SystemExit('Provide both ID and Secret for '+prefix)
    if 'GITHUB_TOKEN' in values and not values['GITHUB_TOKEN'].startswith('github_pat_'):raise SystemExit('Use a repository-restricted fine-grained token, not a classic or CLI OAuth token')
    if 'GITHUB_APP_PRIVATE_KEY_FILE' in values:values['GITHUB_APP_PRIVATE_KEY']=Path(values.pop('GITHUB_APP_PRIVATE_KEY_FILE')).read_text('utf-8')
    if 'GITHUB_APP_PRIVATE_KEY' in values:
        if not values.get('GITHUB_APP_ID','').isdigit() or not values.get('GITHUB_INSTALLATION_ID','').isdigit():raise SystemExit('GitHub App and installation IDs are required')
        key=serialization.load_pem_private_key(values['GITHUB_APP_PRIVATE_KEY'].encode(),password=None)
        if not isinstance(key,rsa.RSAPrivateKey):raise SystemExit('GitHub App key must be RSA')
        values['GITHUB_APP_PRIVATE_KEY']=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()).decode()
    if not values:raise SystemExit('No settings supplied')
    parsed=json.loads(config.read_text('utf-8'));changed=False
    for name in values:
        if name in parsed.get('vars',{}):parsed['vars'].pop(name);changed=True
    if changed:
        config.write_text(json.dumps(parsed,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        subprocess.run(['node',str(args.wrangler_js),'deploy','--config',str(config)],env=env,check=True,capture_output=True,text=True,encoding='utf-8')
    fd,path=tempfile.mkstemp(prefix='operator-',suffix='.json',dir=home)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:json.dump(values,stream)
        result=subprocess.run(['node',str(args.wrangler_js),'secret','bulk',path,'--config',str(config)],env=env,capture_output=True,text=True,encoding='utf-8')
        if result.returncode:raise SystemExit('Worker rejected secret setup; values were not printed')
        print('Worker secret names updated:',', '.join(sorted(values)))
    finally:
        Path(path).unlink(missing_ok=True)


if __name__=='__main__':main()
