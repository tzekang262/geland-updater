import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture} from './helpers.js';
import {Publishing} from '../src/publishing.js';
import {hash,now,randomToken} from '../src/security.js';

async function expired(t){
 const f=await fixture(t),publishing=new Publishing(f.store),body=new TextEncoder().encode('temporary candidate');
 const result=await publishing.upload(f.admin,'text','ipf',new Request(f.env.PUBLIC_URL+'/upload/text/ipf',{method:'POST',headers:{'content-length':String(body.length),'x-content-sha256':await hash(body)},body}));
 await f.store.q('UPDATE uploads SET expires=? WHERE id=?',now()-1,result.upload_id).run();
 const job=await f.store.row('SELECT * FROM uploads WHERE id=?',result.upload_id);
 return {...f,publishing,job};
}
test('expired private staging is removed with audit, while metadata and hashes survive',async t=>{
 const f=await expired(t);assert.equal((await f.publishing.cleanupExpired()).cleaned,1);
 assert(!f.github.releases.has(f.job.release_id));const row=await f.store.row('SELECT * FROM uploads WHERE id=?',f.job.id);
 assert.equal(row.status,'expired');assert.equal(row.sha256,f.job.sha256);assert(await f.store.row("SELECT * FROM audit WHERE action='artifact.expire'"));
});
test('cleanup never deletes public or differently tagged releases',async t=>{
 for(const alter of [{draft:false},{tag_name:'a-different-release'}]){
  const f=await expired(t);Object.assign(f.github.releases.get(f.job.release_id),alter);
  assert.equal((await f.publishing.cleanupExpired()).cleaned,0);assert(f.github.releases.has(f.job.release_id));
  assert.equal((await f.store.row('SELECT status FROM uploads WHERE id=?',f.job.id)).status,'cleanup_blocked');
 }
});
test('active publication protects its source draft even after upload expiry',async t=>{
 const f=await expired(t);
 await f.store.q('INSERT INTO publications(id,release_id,uid,request,status,created,nonce) VALUES(?,?,?,?,?,?,?)',crypto.randomUUID(),'pending',f.admin.uid,JSON.stringify({uploads:{text:f.job.id}}),'publishing',now(),randomToken()).run();
 assert.equal((await f.publishing.cleanupExpired()).cleaned,0);assert(f.github.releases.has(f.job.release_id));
});
test('expired review is failed before its staging input is removed',async t=>{
 const f=await expired(t),id=crypto.randomUUID();
 await f.store.q('INSERT INTO publications(id,release_id,uid,request,status,created,nonce) VALUES(?,?,?,?,?,?,?)',id,'review',f.admin.uid,JSON.stringify({uploads:{text:f.job.id}}),'awaiting_review',now(),randomToken()).run();
 assert.equal((await f.publishing.cleanupExpired()).cleaned,1);assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?',id)).status,'failed');
});
