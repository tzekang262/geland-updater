import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture,grant,internalRequest} from './helpers.js';
import {handle} from '../src/worker.js';
import {canonical,hash,now,randomToken,b64url,utf8,verifyInternal} from '../src/security.js';
import {OAuth} from '../src/oauth.js';
import {configureCatalog} from '../src/catalog.js';

test('public catalog has a verifiable Ed25519 signature and no credentials',async t=>{
  const f=await fixture(t),r=await handle(new Request(f.env.PUBLIC_URL+'/catalog'),f.env),signed=await r.json();assert.equal(r.status,200);
  const sig=Uint8Array.from(atob(signed.signature),c=>c.charCodeAt(0));assert(await crypto.subtle.verify('Ed25519',f.keys.publicKey,sig,utf8.encode(canonical(signed.payload))));
  const text=JSON.stringify(signed);assert(!text.includes(f.env.GITHUB_TOKEN));assert(!text.includes(f.env.VALIDATION_SECRET));assert.equal(signed.payload.components.map.publish_enabled,false);
});
test('unauthorized HTTP upload is rejected before reading the body',async t=>{
  const f=await fixture(t),request=new Request(f.env.PUBLIC_URL+'/upload/text/ipf',{method:'POST',body:'untrusted'});
  const result=await handle(request,f.env);assert.equal(result.status,401);assert.equal(request.bodyUsed,false);assert.equal(f.github.releases.size,0);
});
test('session tokens and invitation codes are hashed at rest',async t=>{
  const f=await fixture(t),token=await f.store.session('author'),{code}=await grant(f);
  assert.equal(await f.store.row('SELECT * FROM sessions WHERE hash=?',token),null);assert(await f.store.row('SELECT * FROM sessions WHERE hash=?',await hash(token)));
  assert.equal(await f.store.row('SELECT * FROM invites WHERE hash=?',code),null);assert(await f.store.row('SELECT * FROM invites WHERE hash=?',await hash(code)));
});
test('D1 redemption grants exactly one competing account',async t=>{
  const f=await fixture(t),payload={name:'一次性作者',components:['text'],expires:now()+3600,redeem_by:now()+60};
  const {code}=await f.store.invite(f.admin,payload);
  const results=await Promise.allSettled([f.store.redeem(f.author,code),f.store.redeem(f.other,code)]);
  assert.equal(results.filter(r=>r.status==='fulfilled').length,1);assert.equal((await f.store.rows('SELECT * FROM grants')).length,1);
});
test('expired invitation and expired or revoked grant are rejected',async t=>{
  const f=await fixture(t),{code,payload}=await grant(f);
  await f.store.q('UPDATE invites SET redeemed_uid=NULL,expires=0 WHERE hash=?',await hash(code)).run();await assert.rejects(f.store.redeem(f.other,code));
  for(const patch of [{expires:1},{revoked:true}]){await f.store.grant(f.admin,'author',{...payload,...patch});assert.throws(()=>f.store.authorize({...f.author,grant:{}},'text'));assert.deepEqual((await f.store.userById('author')).grant,{});}
});
test('catalog CAS preserves two concurrent administrative changes',async t=>{
  const f=await fixture(t),before=(await f.store.catalog()).sequence;
  await Promise.all([f.store.mutate('admin','test.a',{},cat=>{cat.test_a=1;}),f.store.mutate('admin','test.b',{},cat=>{cat.test_b=2;})]);
  const cat=await f.store.catalog();assert.equal(cat.test_a,1);assert.equal(cat.test_b,2);assert.equal(cat.sequence,before+2);
});
test('fixed component target cannot be changed through an availability update',async t=>{
  const f=await fixture(t),cat=await f.store.catalog(),components=structuredClone(cat.components);components.map.publish_enabled=true;
  configureCatalog(cat,'components',components);components.map.target='ge/ies.ipf';assert.throws(()=>configureCatalog(cat,'components',components));
});
test('internal HMAC rejects tampering, expired time and wrong secret',async t=>{
  const f=await fixture(t),path='/internal/uploads/'+crypto.randomUUID(),request=await internalRequest(f.env,path,{ok:true});
  await verifyInternal(request,f.env.VALIDATION_SECRET,canonical({ok:true}));await assert.rejects(verifyInternal(request,f.env.VALIDATION_SECRET,canonical({ok:false})));
  const expired=await internalRequest(f.env,path,undefined,randomToken(),now()-301);await assert.rejects(verifyInternal(expired,f.env.VALIDATION_SECRET,''));
  await assert.rejects(verifyInternal(request,'different-secret-that-is-at-least-32-long',canonical({ok:true})));
});
test('OAuth Discord and Google exchange are provider-specific and state is single use',async t=>{
  const f=await fixture(t);
  for(const provider of ['discord','google']) {
    const verifier=randomToken(48),challenge=b64url(await crypto.subtle.digest('SHA-256',utf8.encode(verifier))),oauth=new OAuth(f.store),flow=await oauth.start(provider,challenge);
    const calls=[];f.env.FETCH=async(url,options)=>{calls.push([url,options]);if(url.includes('token'))return Response.json({access_token:'verified-provider-token'});return Response.json(provider==='discord'?{id:'discord-new'}:{sub:'google-new'});};
    const active=new OAuth(f.store);await active.callback(provider,flow.flow,'provider-code');assert.equal(calls.length,2);assert(String(calls[0][1].body).includes('code_verifier='));
    await assert.rejects(active.callback(provider,flow.flow,'replay'));await assert.rejects(active.poll(flow.flow,'incorrect-verifier-value-that-is-long-enough'));
    const result=await active.poll(flow.flow,verifier);assert.equal(typeof result.token,'string');await assert.rejects(active.poll(flow.flow,verifier));
  }
});
test('linking independently authenticated Google preserves UID and cannot merge another account',async t=>{
  const f=await fixture(t),verifier=randomToken(48),challenge=b64url(await crypto.subtle.digest('SHA-256',utf8.encode(verifier))),oauth=new OAuth(f.store);
  const flow=await oauth.start('google',challenge,f.author);
  f.env.FETCH=async url=>url.includes('token')?Response.json({access_token:'provider'}):Response.json({sub:'new-google',email:'same@example.com'});
  const active=new OAuth(f.store);await active.callback('google',flow.flow,'code');const result=await active.poll(flow.flow,verifier);assert.equal((await f.store.user(result.token)).uid,'author');
  const conflict=await active.start('google',challenge,f.author);f.env.FETCH=async url=>url.includes('token')?Response.json({access_token:'provider'}):Response.json({sub:'other',email:'same@example.com'});
  await assert.rejects(new OAuth(f.store).callback('google',conflict.flow,'code'));assert.equal((await f.store.row("SELECT uid FROM identities WHERE provider='google' AND subject='other'")).uid,'other');
});
test('rate counter caps a bucket without overwriting catalog data',async t=>{const f=await fixture(t);await f.store.rate('test',2);await f.store.rate('test',2);await assert.rejects(f.store.rate('test',2));assert.equal((await f.store.catalog()).schema,1);});

test('account returns only its verified provider names without exposing subjects',async t=>{
 const f=await fixture(t);await f.store.q('INSERT INTO identities(provider,subject,uid) VALUES(?,?,?)','google','private-google-subject','author').run();
 const user=await f.store.userById('author');assert(user.providers.includes('google'));assert(!JSON.stringify(user).includes('private-google-subject'));
});

test('remembered sessions expire after the approved 30 days and remain revocable',async t=>{
 const f=await fixture(t),token=await f.store.session('author');
 const row=await f.store.row('SELECT expires FROM sessions WHERE hash=?',await hash(token));
 assert(Math.abs(row.expires-now()-30*86400)<=1);
 await f.store.q('DELETE FROM sessions WHERE hash=?',await hash(token)).run();
 await assert.rejects(f.store.user(token));
});
test('formal single IPF release no longer requires an XLSX attachment',async t=>{
 const f=await fixture(t),cat=await f.store.catalog();
 const {validatePublication}=await import('../src/catalog.js');
 assert.doesNotThrow(()=>validatePublication(cat,{id:'20261202GEland1',updates:{text:'a'.repeat(64)},game_builds:[cat.game_builds[0].id],compatibility:'group1',notes:'單檔發布'},f.admin));
});

test('GitHub fetch adapter does not bind a native fetch receiver to the client object',async()=>{
 const {GitHub}=await import('../src/github.js');
 let called=false;
 const gh=new GitHub({GITHUB_REPO:'tzekang262/geland-updater',GITHUB_TOKEN:'test-only',FETCH:async function(url,options){assert.equal(this,undefined);called=true;return Response.json({sha:'a'.repeat(40)});}});
 assert.equal(await gh.head(),'a'.repeat(40));assert(called);
});

test('admin approval cannot authorize numbered language files or the original dictionary as installation targets',async t=>{
 const f=await fixture(t);const {checkCatalog}=await import('../src/catalog.js');
 for(const name of ['ies00000.ipf','font00001.ipf','shared001.ipf','xml000.ipf','dictionary00000.ipf','dictionary_20261202GEland1.ipf']){
  const cat=await f.store.catalog();cat.components.text={...cat.components.text,target:'ge/'+name,admin_approved:true};
  assert.throws(()=>checkCatalog(cat),/禁止覆寫原廠語系/);
 }
});
