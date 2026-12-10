import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture,grant,internalRequest} from './helpers.js';
import {Publishing} from '../src/publishing.js';
import {handle} from '../src/worker.js';
import {hash,now} from '../src/security.js';
import {releaseAction} from '../src/catalog.js';

async function uploaded(f,user=f.admin,cid='text',kind='ipf',content='test bytes') {
  const bytes=new TextEncoder().encode(content),digest=await hash(bytes);
  const request=new Request(f.env.PUBLIC_URL+'/upload/'+cid+'/'+kind,{method:'POST',headers:{'content-length':String(bytes.length),'x-content-sha256':digest},body:bytes});
  const p=new Publishing(f.store),result=await p.upload(user,cid,kind,request);return f.store.row('SELECT * FROM uploads WHERE id=?',result.upload_id);
}
async function validate(f,job,patch={}) {
  const payload={id:job.id,ok:true,sha256:job.sha256,size:job.size,asset_id:job.asset_id,policy_sha256:job.policy_sha256,head_sha:job.head_sha,run_id:123,...patch};
  const req=await internalRequest(f.env,'/internal/uploads/'+job.id+'/complete',payload,job.nonce),response=await handle(req,f.env);
  return {response,payload};
}
const requestFor=(id,job)=>({id,updates:{text:job.sha256},game_builds:['build1'],compatibility:'group1',notes:'本次更新'});
async function fakeRelease(f,publication) {
  const p=new Publishing(f.store),spec=await p.publicationSpec(publication.publication_id),assets=[];
  for(const job of Object.values(spec.uploads)) {
    const name=spec.request.kind==='manager'?'GElandManager.exe':job.policy.target.split('/').at(-1);
    assets.push({id:++f.github.next,name,size:job.size,digest:'sha256:'+job.sha256,browser_download_url:`https://github.com/${f.env.GITHUB_REPO}/releases/download/${spec.tag}/${name}`});
  }
  const id=++f.github.next;f.github.releases.set(id,{id,tag_name:spec.tag,draft:false,assets});
  const payload={id:spec.id,ok:true,release_id:id,head_sha:spec.head_sha,run_id:456};
  return {spec,payload};
}

test('staged upload stays out of player catalog until verified publication',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));
  assert.equal(pub.status,'validating');assert.equal((await f.store.catalog()).releases.length,0);assert.equal(f.github.releases.get(job.release_id).draft,true);
  assert.equal((await validate(f,job)).response.status,200);assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',pub.publication_id)).status,'publishing');
  const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
  const cat=await f.store.catalog();assert.equal(cat.releases[0].id,'r1');assert.equal(cat.versions[0].sha256,job.sha256);
});

test('text-only publication needs no map upload even when map publishing is enabled',async t=>{
 const f=await fixture(t);
 await f.store.mutate(f.admin.uid,'test.enable-map',{},cat=>{cat.components.map.publish_enabled=true;});
 const p=new Publishing(f.store),job=await uploaded(f);
 await validate(f,job);const pub=await p.publish(f.admin,requestFor('text-only',job));
 const {spec,payload}=await fakeRelease(f,pub);
 assert.deepEqual(Object.keys(spec.uploads),['text']);
 await p.publicationResult(spec.id,payload,spec.nonce);
 const cat=await f.store.catalog();assert.deepEqual(Object.keys(cat.releases[0].components),['text']);
 assert.equal(cat.versions.length,1);assert.equal(cat.versions[0].component,'text');
 assert.equal(f.github.releases.get(payload.release_id).assets[0].name,'dictionary.ipf');
});

test('text-only update carries a compatible map without another map upload',async t=>{
 const f=await fixture(t);await f.store.mutate(f.admin.uid,'test.enable-map',{},cat=>{cat.components.map.publish_enabled=true;});
 const p=new Publishing(f.store),text=await uploaded(f),map=await uploaded(f,f.admin,'map','ipf','map-fixture');
 await validate(f,text);await validate(f,map);
 const first=await p.publish(f.admin,{...requestFor('both',text),updates:{text:text.sha256,map:map.sha256}});
 let result=await fakeRelease(f,first);await p.publicationResult(result.spec.id,result.payload,result.spec.nonce);
 const previous=(await f.store.catalog()).releases[0].components.map;
 const next=await uploaded(f,f.admin,'text','ipf','new-text-fixture');await validate(f,next);
 const second=await p.publish(f.admin,{...requestFor('text-update',next),base:'both'});
 result=await fakeRelease(f,second);assert.deepEqual(Object.keys(result.spec.uploads),['text']);
 await p.publicationResult(result.spec.id,result.payload,result.spec.nonce);
 const cat=await f.store.catalog();assert.equal(cat.releases.find(r=>r.id==='text-update').components.map,previous);
 assert.equal(cat.versions.filter(v=>v.component==='map').length,1);
 assert.deepEqual(f.github.releases.get(result.payload.release_id).assets.map(a=>a.name),['dictionary.ipf']);
});
test('wrong callback hash or a forged nonce never validates a job',async t=>{
  const f=await fixture(t),job=await uploaded(f);
  assert.equal((await validate(f,job,{sha256:'f'.repeat(64)})).response.status,409);
  const req=await internalRequest(f.env,'/internal/uploads/'+job.id+'/complete',{id:job.id,ok:true,head_sha:job.head_sha,policy_sha256:job.policy_sha256,run_id:1},'incorrect-nonce-but-valid-hmac-123456');
  assert.equal((await handle(req,f.env)).status,409);assert.equal((await f.store.row('SELECT status FROM uploads WHERE id=?',job.id)).status,'uploaded');
});
test('callback replay is idempotent and produces one audit entry',async t=>{
  const f=await fixture(t),job=await uploaded(f);assert.equal((await validate(f,job)).response.status,200);assert.equal((await validate(f,job)).response.status,200);
  assert.equal((await f.store.rows("SELECT * FROM audit WHERE action='artifact.validated'")).length,1);
});
test('failed IPF validation keeps publication out of catalog',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));
  await validate(f,job,{ok:false,error:'CRC invalid'});
  assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',pub.publication_id)).status,'failed');assert.equal((await f.store.catalog()).versions.length,0);
});
test('author review is mandatory and another author cannot approve or steal uploads',async t=>{
  const f=await fixture(t);await grant(f,{direct_publish:false});const job=await uploaded(f,f.author),p=new Publishing(f.store);
  await assert.rejects(p.publish(f.other,requestFor('stolen',job)));
  const pub=await p.publish(f.author,{...requestFor('author1',job),approved_by:'admin'});await validate(f,job);
  assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',pub.publication_id)).status,'awaiting_review');
  await assert.rejects(p.pendingAction(f.author,'author1','approve'));await p.pendingAction(f.admin,'author1','approve');
  assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',pub.publication_id)).status,'publishing');
});
test('grant revocation while Actions validates blocks publishing',async t=>{
  const f=await fixture(t);const {payload}=await grant(f),job=await uploaded(f,f.author),p=new Publishing(f.store),pub=await p.publish(f.author,requestFor('author1',job));
  await f.store.grant(f.admin,'author',{...payload,revoked:true});await validate(f,job);
  assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',pub.publication_id)).status,'failed');assert.equal((await f.store.catalog()).versions.length,0);
});
test('unmade map is blocked even for administrator before any draft is created',async t=>{
  const f=await fixture(t);await assert.rejects(uploaded(f,f.admin,'map'));assert.equal(f.github.releases.size,0);
});
test('large upload, missing hash and wrong content length are rejected',async t=>{
  const f=await fixture(t),p=new Publishing(f.store);
  for(const headers of [{},{'x-content-sha256':'a'.repeat(64),'content-length':String(100*1024*1024)}])await assert.rejects(p.upload(f.admin,'text','ipf',new Request(f.env.PUBLIC_URL+'/upload/text/ipf',{method:'POST',headers,body:'x'})));
  assert.equal(f.github.releases.size,0);
});
test('GitHub file digest mismatch retracts public release and never updates catalog',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));await validate(f,job);
  const {spec,payload}=await fakeRelease(f,pub);f.github.releases.get(payload.release_id).assets[0].digest='sha256:'+'f'.repeat(64);
  await assert.rejects(p.publicationResult(spec.id,payload,spec.nonce));assert.equal(f.github.releases.get(payload.release_id).draft,true);assert.equal((await f.store.catalog()).releases.length,0);
});
test('publication callback replay does not duplicate versions',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));await validate(f,job);
  const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);await p.publicationResult(spec.id,payload,spec.nonce);
  assert.equal((await f.store.catalog()).versions.length,1);assert.equal((await f.store.rows("SELECT * FROM audit WHERE action='release.publish'")).length,1);
});
test('catalog commit can recover a lost final publication state without duplicating audit',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));await validate(f,job);
  const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
  await f.store.q("UPDATE publications SET status='publishing',result=NULL WHERE id=?",spec.id).run();
  await p.publicationResult(spec.id,payload,spec.nonce);
  assert.equal((await f.store.catalog()).versions.length,1);assert.equal((await f.store.rows("SELECT * FROM audit WHERE action='release.publish'")).length,1);
});
test('a mismatched release ID cannot retract another existing release',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));await validate(f,job);
  const {spec,payload}=await fakeRelease(f,pub);f.github.releases.get(payload.release_id).tag_name='unrelated-existing-release';
  await assert.rejects(p.publicationResult(spec.id,payload,spec.nonce));assert.equal(f.github.releases.get(payload.release_id).draft,false);
});
test('grant revocation during publication retracts only that owned release',async t=>{
  const f=await fixture(t),{payload:grantPayload}=await grant(f),job=await uploaded(f,f.author),p=new Publishing(f.store),pub=await p.publish(f.author,requestFor('author1',job));await validate(f,job);
  const {spec,payload}=await fakeRelease(f,pub);await f.store.grant(f.admin,'author',{...grantPayload,revoked:true});
  await assert.rejects(p.publicationResult(spec.id,payload,spec.nonce));assert.equal(f.github.releases.get(payload.release_id).draft,true);assert.equal((await f.store.catalog()).versions.length,0);
});
test('manager EXE uses the same verified workflow and produces a signed update entry',async t=>{
  const f=await fixture(t),job=await uploaded(f,f.admin,'manager','exe'),p=new Publishing(f.store),pub=await p.publishManager(f.admin,{version:'0.2.0',sha256:job.sha256});
  await validate(f,job);const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
  assert.equal((await f.store.catalog()).manager_update.version,'0.2.0');assert.equal((await f.store.catalog()).manager_update.sha256,job.sha256);
});
test('withdrawal cascades through inherited components and clears recommendation',async t=>{
  const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store),pub=await p.publish(f.admin,requestFor('r1',job));await validate(f,job);const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
  const cat=await f.store.catalog();cat.releases.push({...cat.releases[0],id:'r2'});cat.recommended='r2';releaseAction(cat,'r1','withdraw',f.admin);
  assert.equal(cat.recommended,null);assert(cat.releases.every(r=>r.withdrawn));assert(cat.versions.every(v=>v.withdrawn));
});

test('nickname applies to all own existing versions and future publications',async t=>{
 const f=await fixture(t);await grant(f);
 const p=new Publishing(f.store),job=await uploaded(f,f.author);
 await validate(f,job);
 const pub=await p.publish(f.author,requestFor('own-old',job));
 const first=await fakeRelease(f,pub);await p.publicationResult(first.spec.id,first.payload,first.spec.nonce);
 // Change while another publication is already in flight.
 const pub2=await p.publish(f.author,requestFor('own-new',job));
 const second=await fakeRelease(f,pub2);
 await f.store.profile(f.author,'新暱稱');
 await p.publicationResult(second.spec.id,second.payload,second.spec.nonce);
 const cat=await f.store.catalog();
 assert(cat.releases.every(r=>r.author==='新暱稱' && r.author_id===f.author.uid));
 assert(cat.versions.every(v=>v.author==='新暱稱' && v.author_id===f.author.uid));
 await assert.rejects(Promise.resolve().then(()=>releaseAction(cat,'own-old','recommend',f.admin)),/移除/);
 assert.equal(cat.recommended,null);
});

test('only owner can delete a withdrawn version, safely cleaning unreferenced release assets',async t=>{
 const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store);
 await validate(f,job);const pub=await p.publish(f.admin,requestFor('delete-own',job));
 const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
 let cat=await f.store.catalog();assert.throws(()=>releaseAction(cat,'delete-own','delete',f.admin),/先將版本下架/);
 releaseAction(cat,'delete-own','withdraw',f.admin);
 assert.throws(()=>releaseAction(cat,'delete-own','delete',{...f.admin,uid:'not-owner'}),/自己/);
 const token=await f.store.session(f.admin.uid),tasks=[];
 const call=action=>handle(new Request(f.env.PUBLIC_URL+'/release',{method:'POST',headers:{authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify({id:'delete-own',action})}),f.env,{waitUntil:p=>tasks.push(p)});
 assert.equal((await call('delete')).status,409);
 assert.equal((await call('withdraw')).status,200);await Promise.all(tasks.splice(0));
 assert.equal((await call('delete')).status,200);await Promise.all(tasks);
 cat=await f.store.catalog();assert.equal(cat.releases.length,0);assert.equal(cat.versions.length,0);
 assert.equal(f.github.releases.has(payload.release_id),false);
 assert.equal((await f.store.row("SELECT count(*) AS n FROM audit WHERE action='release.delete'")).n,1);
 assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',spec.id)).status,'retired');
});

test('deleting a withdrawn record preserves component versions inherited by another record',async t=>{
 const f=await fixture(t),job=await uploaded(f),p=new Publishing(f.store);await validate(f,job);
 const pub=await p.publish(f.admin,requestFor('shared-old',job));const {spec,payload}=await fakeRelease(f,pub);await p.publicationResult(spec.id,payload,spec.nonce);
 const cat=await f.store.catalog();cat.releases.push({...structuredClone(cat.releases[0]),id:'shared-child'});
 releaseAction(cat,'shared-old','withdraw',f.admin);releaseAction(cat,'shared-old','delete',f.admin);
 assert.equal(cat.releases.length,1);assert.equal(cat.versions.length,1);
 assert.equal(cat.releases[0].components.text,cat.versions[0].id);
});


test('deleted version can be reused only by its owner with fresh job and immutable asset URLs',async t=>{
 const f=await fixture(t),p=new Publishing(f.store),job=await uploaded(f);await validate(f,job);
 const first=await p.publish(f.admin,requestFor('reuse',job));let result=await fakeRelease(f,first);
 await p.publicationResult(result.spec.id,result.payload,result.spec.nonce);
 await assert.rejects(()=>p.publish(f.admin,requestFor('reuse',job)),/已存在/);
 await f.store.mutate(f.admin.uid,'test.withdraw',{},cat=>releaseAction(cat,'reuse','withdraw',f.admin));
 await assert.rejects(()=>p.publish(f.admin,requestFor('reuse',job)),/已存在/);
 await f.store.mutate(f.admin.uid,'test.delete',{},cat=>releaseAction(cat,'reuse','delete',f.admin));
 await assert.rejects(()=>p.create({uid:'other'},{id:'reuse',kind:'translation'}),/已存在/);
 const next=await uploaded(f,f.admin,'text','ipf','replacement content');await validate(f,next);
 const second=await p.publish(f.admin,requestFor('reuse',next));assert.notEqual(second.publication_id,first.publication_id);
 await assert.rejects(()=>p.publicationResult(result.spec.id,result.payload,result.spec.nonce),/不符/);
 const fresh=await fakeRelease(f,second);assert.notEqual(fresh.spec.tag,result.spec.tag);
 await p.publicationResult(fresh.spec.id,fresh.payload,fresh.spec.nonce);
 const cat=await f.store.catalog();assert.equal(cat.releases.length,1);assert.equal(cat.versions[0].sha256,next.sha256);
 assert.match(cat.versions[0].url,new RegExp(second.publication_id));
});
