"""Live permissions with actual owner OAuth and explicitly authorized short-lived non-admin fixtures."""
import argparse,hashlib,json,os,secrets,subprocess,time
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.client import Client,APIError
from geland.core import read_json,require,atomic_json,file_hash
ROOT=Path(__file__).resolve().parents[1]


def main():
 p=argparse.ArgumentParser();p.add_argument('--wrangler-js',type=Path,required=True);p.add_argument('--dictionary',type=Path,required=True);args=p.parse_args()
 config=read_json(ROOT/'client-config.json');owner=Client(config);require(owner.restore_session(),'Owner DPAPI session required');user=owner.request('/me');require(user['admin'] and user['uid']=='iUlOmfuXld4YRxCLmgCm7TmL','Actual owner role required')
 cat=owner.catalog();base=next(r for r in cat['releases'] if r['id']==cat['recommended']);v=next(v for v in cat['versions'] if v['id']==base['components']['text']);original_recommended=cat['recommended'];require(file_hash(args.dictionary)==v['sha256'],'QA must use exactly the official IPF')
 prefix='qa-author-'+secrets.token_hex(6);uids=[prefix+'-a',prefix+'-b'];tokens=[secrets.token_urlsafe(32) for _ in uids];codes=[];submitted=False;withdrawn=False;rid=prefix
 report={'date':'2026-12-03','owner_explicitly_authorized_production_fixtures':True,'real_owner_oauth_verified':True,'non_admin_sessions':'10-minute deployment-created test fixtures; no OAuth identity or administrator created','id':rid,'checks':{}}
 env={**os.environ,'CI':'true','WRANGLER_SEND_METRICS':'false'};digest=lambda value:hashlib.sha256(value.encode()).hexdigest()
 def sql(command):
  r=subprocess.run(['node',str(args.wrangler_js),'d1','execute','geland-updater','--remote','--config',str(ROOT/'cloudflare/wrangler.jsonc'),'--command',command,'--json'],capture_output=True,text=True,encoding='utf-8',env=env,check=True);return json.loads(r.stdout)[0]['results']
 def denied(client,path,body=None,raw=None,status=403):
  try:client.request(path,body,raw=raw)
  except APIError as error:require(error.status==status,'Unexpected permission error status');return
  raise ValueError('Unauthorized action unexpectedly accepted')
 clients=[Client(config,home=ROOT/'runtime'/prefix/str(i)) for i in range(2)]
 for c,token in zip(clients,tokens):c.token=token
 a,b=clients
 grant={'name':prefix,'expires':int(time.time())+600,'redeem_by':int(time.time())+120,'components':['text'],'edit_notes':True,'withdraw':True,'direct_publish':False}
 try:
  sql(';'.join("INSERT INTO sessions(hash,uid,expires) VALUES('%s','%s',%d)"%(digest(t),uid,int(time.time())+600) for t,uid in zip(tokens,uids)))
  require(not a.request('/me')['admin'] and not b.request('/me')['admin'],'Fixture unexpectedly has admin role')
  denied(b,'/upload/text/ipf',raw=b'blocked fixture');report['checks']['ungranted_upload_blocked']=True
  code=owner.request('/invite',grant)['code'];codes.append(code);a.request('/redeem',{'code':code});require(a.request('/me')['grant']['components']==['text'],'Grant not applied')
  denied(b,'/redeem',{'code':code},status=400);report['checks']['one_time_invite_real_http']=True
  denied(a,'/release',{'id':base['id'],'action':'notes','notes':'must not change'});denied(a,'/release',{'id':base['id'],'action':'withdraw'});report['checks']['another_author_release_cannot_be_modified']=True
  denied(a,'/configure',{'kind':'tools','payload':cat['tools']});report['checks']['author_cannot_manage_admin_settings']=True
  request={'id':rid,'base':base['id'],'notes':'內部非管理者權限驗收，與正式推薦內容相同，完成後立即撤回。','game_builds':v['game_builds'],'compatibility':v['compatibility'],'updates':{'text':v['sha256']}}
  denied(a,'/publish',request,status=400);report['checks']['other_author_upload_cannot_be_reused']=True
  uploaded=a.request('/upload/text/ipf',raw=args.dictionary.read_bytes());request['updates']['text']=uploaded['sha256'];result=a.request('/publish',request);submitted=True
  report['upload_id']=uploaded['upload_id'];report['publication_id']=result['publication_id'];print('Non-admin upload accepted; waiting for actual review gate.',flush=True)
  deadline=time.monotonic()+420;last=None
  while time.monotonic()<deadline:
   state=next(r for r in a.request('/publications') if r['id']==rid)
   if state['status']!=last:print('Author publication:',state['status'],flush=True);last=state['status']
   require(state['status'] not in ('failed','withdrawn'),'Author publication failed')
   if state['status']=='awaiting_review':break
   require(state['status']!='published','Unreviewed author publication went public');time.sleep(6)
  else:raise ValueError('Review gate timeout')
  require(not any(r['id']==rid for r in owner.catalog()['releases']),'Pending author release exposed in player catalog')
  denied(a,'/release',{'id':rid,'action':'approve'});report['checks']['author_cannot_approve_own_release']=True
  owner.request('/release',{'id':rid,'action':'approve'});report['checks']['owner_approval_passed']=True
  deadline=time.monotonic()+420
  while time.monotonic()<deadline:
   state=next(r for r in a.request('/publications') if r['id']==rid);require(state['status'] not in ('failed','withdrawn'),'Approved publication failed')
   if state['status']=='published':break
   time.sleep(6)
  else:raise ValueError('Approved publication timeout')
  a.request('/release',{'id':rid,'action':'notes','notes':'內部驗收已完成，即將撤回。'});a.request('/release',{'id':rid,'action':'withdraw'});withdrawn=True;report['checks']['reviewed_author_publish_edit_withdraw_passed']=True
  expired={**grant,'expires':int(time.time())-1};expired.pop('redeem_by');owner.request('/grant',{'uid':uids[0],'grant':expired});require(a.request('/me')['grant']=={},'Expired grant remains effective');denied(a,'/upload/text/ipf',raw=b'blocked expired');report['checks']['expired_author_upload_blocked']=True
  revoked={**expired,'expires':int(time.time())+600,'revoked':True};owner.request('/grant',{'uid':uids[0],'grant':revoked});require(a.request('/me')['grant']=={},'Revoked grant remains effective');denied(a,'/upload/text/ipf',raw=b'blocked revoked');report['checks']['revoked_author_upload_blocked']=True
  expiry_payload={**grant,'name':prefix+'-expired','redeem_by':int(time.time())+5,'expires':int(time.time())+60};expired_code=owner.request('/invite',expiry_payload)['code'];codes.append(expired_code);time.sleep(6);denied(b,'/redeem',{'code':expired_code},status=400);report['checks']['expired_invitation_rejected']=True
  after=owner.catalog();require(after['recommended']==original_recommended,'Official recommendation changed');require(next(r for r in after['releases'] if r['id']==rid)['withdrawn'],'QA not withdrawn');report['recommendation_preserved']=True;report['success']=True
 finally:
  if submitted and not withdrawn:
   try:owner.request('/release',{'id':rid,'action':'withdraw'})
   except Exception:report['withdraw_cleanup_failed']=True
  sql("DELETE FROM sessions WHERE uid IN ('%s','%s');DELETE FROM grants WHERE uid IN ('%s','%s')"%(*uids,*uids))
  if codes:sql('DELETE FROM invites WHERE hash IN ('+','.join("'"+digest(code)+"'" for code in codes)+')')
  remaining=sql("SELECT (SELECT count(*) FROM sessions WHERE uid IN ('%s','%s'))+(SELECT count(*) FROM grants WHERE uid IN ('%s','%s')) AS n"%(*uids,*uids))[0]['n'];require(remaining==0,'Fixture cleanup incomplete')
  report['temporary_sessions_and_grants_removed']=True;report['oauth_identities_created']=0;report['administrator_accounts_created']=0;atomic_json(ROOT/'docs/live-author-permission-verification.json',report)
 print(json.dumps(report))

if __name__=='__main__':main()
