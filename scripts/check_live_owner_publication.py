"""Exercise the real authenticated upload/publish API using the owner's DPAPI session."""
import argparse,json,time,urllib.request,urllib.error
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from geland.client import Client
from geland.core import read_json,require,file_hash,atomic_json
ROOT=Path(__file__).resolve().parents[1]


def main():
 p=argparse.ArgumentParser();p.add_argument('--status',action='store_true');p.add_argument('--dictionary',type=Path);a=p.parse_args()
 c=Client(read_json(ROOT/'client-config.json'))
 health=c.request('/health')
 if not c.restore_session():
  print(json.dumps({'publisher_configured':health['publishing_configured'],'owner_session_available':False}));return
 user=c.request('/me');require(user['admin'] and user['uid']=='iUlOmfuXld4YRxCLmgCm7TmL','This test requires the actual verified owner session')
 if a.status:
  print(json.dumps({'publisher_configured':health['publishing_configured'],'verified_owner_session':True}));return
 require(health['publishing_configured'],'Publisher App not configured')
 require(a.dictionary and a.dictionary.is_file(),'Dictionary path required')
 cat=c.catalog();base=next(r for r in cat['releases'] if r['id']==cat['recommended']);version=next(v for v in cat['versions'] if v['id']==base['components']['text'])
 require(file_hash(a.dictionary)==version['sha256'],'Use the exact accepted official IPF for a harmless QA release')
 rid='qa-publish-'+str(int(time.time()));report={'date':'2026-12-03','id':rid,'real_owner_oauth_session':True,'session_storage':'Windows per-user DPAPI','recommended_before':cat['recommended'],'single_ipf_only':True}
 submitted=False
 try:
  upload=c.request('/upload/text/ipf',raw=a.dictionary.read_bytes());report['upload_id']=upload['upload_id'];print('Real App upload accepted; Actions validation queued.',flush=True)
  result=c.request('/publish',{'id':rid,'base':base['id'],'notes':'內部發布流程驗證，內容與正式推薦漢化完全相同；驗證完成立即撤回。','game_builds':version['game_builds'],'compatibility':version['compatibility'],'updates':{'text':upload['sha256']}})
  submitted=True;report['publication_id']=result['publication_id'];deadline=time.monotonic()+900;last=None
  while time.monotonic()<deadline:
   state=next(x for x in c.request('/publications') if x['id']==rid)
   if state['status']!=last:print('Publication status:',state['status'],flush=True);last=state['status']
   require(state['status'] not in ('failed','withdrawn'),'Publication failed: '+str(state.get('error')))
   if state['status']=='published':break
   time.sleep(8)
  else:raise ValueError('Publication timed out')
  report['actual_actions_publish_passed']=True
  c.request('/release',{'id':rid,'action':'withdraw'})
  end=time.monotonic()+30
  while time.monotonic()<end:
   after=c.catalog();record=next(r for r in after['releases'] if r['id']==rid)
   if record['withdrawn']:break
   time.sleep(1)
  require(record['withdrawn'] and after['recommended']==report['recommended_before'],'QA withdrawal or recommendation preservation failed')
  report.update({'qa_withdrawal_passed':True,'recommendation_preserved':True,'success':True})
 finally:
  if submitted and not report.get('qa_withdrawal_passed'):
   try:c.request('/release',{'id':rid,'action':'withdraw'});report['qa_cleanup_requested']=True
   except Exception:report['qa_cleanup_requested']=False
  atomic_json(ROOT/'docs/live-owner-publication-verification.json',report)
 print(json.dumps(report))

if __name__=='__main__':main()
