"""One-time loopback GitHub App setup; no CLI token is sent to the Worker."""
import argparse,base64,html,json,re,secrets,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import urllib.request
from cryptography.hazmat.primitives import serialization,hashes
from cryptography.hazmat.primitives.asymmetric import padding

OWNER='tzekang262'; REPO='geland-updater'
ROOT=Path(__file__).resolve().parents[1]
HOME=ROOT/'runtime/production/github-app-setup'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('Unexpected GitHub API redirect')

def api(path,token=None,body=None):
    headers={'Accept':'application/vnd.github+json','User-Agent':'GEland-App-Setup','X-GitHub-Api-Version':'2022-11-28'}
    if token:headers['Authorization']='Bearer '+token
    data=json.dumps(body).encode() if body is not None else None
    if data is not None:headers['Content-Type']='application/json'
    with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request('https://api.github.com'+path,data=data,headers=headers),timeout=30) as r:
        return json.load(r)

def jwt(app):
    enc=lambda data:base64.urlsafe_b64encode(data).decode().rstrip('=')
    head=enc(json.dumps({'alg':'RS256','typ':'JWT'}).encode())
    payload=enc(json.dumps({'iat':int(time.time())-60,'exp':int(time.time())+500,'iss':app['GITHUB_APP_ID']}).encode())
    key=serialization.load_pem_private_key(app['GITHUB_APP_PRIVATE_KEY'].encode(),password=None)
    return head+'.'+payload+'.'+enc(key.sign((head+'.'+payload).encode(),padding.PKCS1v15(),hashes.SHA256()))

def check_installation(app,installation_id):
    token=jwt(app)
    installation=api('/app/installations/'+str(installation_id),token)
    if installation.get('account',{}).get('login')!=OWNER or installation.get('repository_selection')!='selected':
        raise ValueError('請選 Only select repositories，僅安裝 geland-updater。')
    permissions=installation.get('permissions',{})
    if permissions.get('contents')!='write' or permissions.get('actions')!='write' or set(permissions)-{'contents','actions','metadata'}:
        raise ValueError('App 權限必須只包含 Contents/Actions 寫入與 Metadata 讀取。')
    access=api('/app/installations/'+str(installation_id)+'/access_tokens',token,{'permissions':{'contents':'write','actions':'write'}})
    repos=api('/installation/repositories',access['token'])
    if repos.get('total_count')!=1 or {r['full_name'] for r in repos['repositories']}!={OWNER+'/'+REPO}:
        raise ValueError('請只授權 geland-updater，不要選市場或其他專案。')
    return {**app,'GITHUB_INSTALLATION_ID':str(installation_id)}

def page(body):
    return ('<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>GEland 發布授權</title><style>body{background:#11151b;color:#e9e3d7;font:16px/1.8 system-ui;margin:50px auto;padding:24px;max-width:720px}h1{color:#d1b579;font:30px Georgia}section{background:#1a2029;border:1px solid #78613e;padding:24px;border-radius:8px}a,button{color:#d1b579}button{background:#272821;border:1px solid #78613e;border-radius:5px;padding:12px 18px;font-size:16px}p{overflow-wrap:anywhere}</style><h1>GEland · 發布授權</h1><section>'+body+'</section></html>').encode()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass  # callback codes and state never logged
    def respond(self,body,status=200):
        data=page(body);self.send_response(status)
        for k,v in {'Content-Type':'text/html; charset=utf-8','Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action https://github.com; frame-ancestors 'none'; base-uri 'none'"}.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=self.server.expected_host:
            self.respond('本機設定請求來源不符。',403);return
        u=urlsplit(self.path);q=parse_qs(u.query);prefix='/'+self.server.state
        if u.path==prefix:
            manifest={'name':'GEland Publisher '+OWNER,'url':'https://github.com/'+OWNER+'/'+REPO,'description':'GEland 漢化管理器專用發布服務','public':False,'redirect_url':self.server.base+prefix+'/created','setup_url':self.server.base+prefix+'/installed','setup_on_update':True,'hook_attributes':{'url':'https://geland-updater-api.tzekang262.workers.dev/github-unused','active':False},'default_permissions':{'contents':'write','actions':'write','metadata':'read'},'default_events':[]}
            self.respond('<h2>建立專用 GitHub App</h2><p>帳號：tzekang262。只使用 Contents 與 Actions 寫入權限，供管理器自動發布檔案，不需要將登入 Token 交給後端。</p><form method="post" action="https://github.com/settings/apps/new?state='+self.server.state+'"><input type="hidden" name="manifest" value="'+html.escape(json.dumps(manifest),quote=True)+'"><button>前往 GitHub 建立專用 App</button></form><p>建立後，請按下一頁的安裝連結，選擇 <b>Only select repositories → geland-updater</b>。</p>');return
        if u.path==prefix+'/created':
            if q.get('state')!=[self.server.state] or not re.fullmatch('[A-Za-z0-9_-]{10,200}',q.get('code',[''])[0]) or self.server.app:
                self.respond('設定回呼無效或已使用，請回到起始頁。',400);return
            try:
                result=api('/app-manifests/'+q['code'][0]+'/conversions',body={})
                app={'GITHUB_APP_ID':str(result['id']),'GITHUB_APP_PRIVATE_KEY':result['pem']}
                slug=result['slug']
                if not re.fullmatch('[a-z0-9-]+',slug):raise ValueError('Invalid app slug')
                self.server.app=app;self.server.slug=slug
                (HOME/'pending-app.json').write_text(json.dumps(app),'utf-8')
                self.respond('<h2>App 已建立</h2><p>接著安裝至你自己的帳號，僅選 geland-updater。</p><a href="https://github.com/apps/'+slug+'/installations/new">安裝 GEland 發布 App</a>')
            except Exception:
                self.respond('建立結果未能安全接收，請通知開發代理；不要截圖或貼出私鑰。',502)
            return
        if u.path==prefix+'/installed' and self.server.app:
            installation=q.get('installation_id',[''])[0]
            if not installation.isdigit():self.respond('缺少 installation ID，請通知開發代理。',400);return
            try:
                values=check_installation(self.server.app,installation)
                (HOME.parent/'github-app-input.json').write_text(json.dumps(values),'utf-8')
                (HOME/'result.json').write_text(json.dumps({'ok':True,'repository':OWNER+'/'+REPO}),'utf-8')
                self.respond('<h2>授權設定完成</h2><p>已確認僅授權 geland-updater。回到 Codex 告知完成即可，憑證會由開發代理安全部署，不必複製任何私鑰。</p>')
            except Exception:
                self.respond('安裝尚未通過限制檢查。請確認 Only select repositories 只選 geland-updater，完成後通知開發代理。',400)
            return
        self.respond('找不到設定頁。',404)

def main():
    HOME.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.state=secrets.token_urlsafe(32);server.expected_host='127.0.0.1:'+str(server.server_port)
    server.base='http://'+server.expected_host;server.app=None;server.slug=None
    info={'url':server.base+'/'+server.state,'expires_at':int(time.time())+3600}
    (HOME/'setup.json').write_text(json.dumps(info),'utf-8')
    print('Setup URL:',info['url'],flush=True)
    server.timeout=1
    while time.time()<info['expires_at']:
        server.handle_request()
    server.server_close()

if __name__=='__main__':main()
