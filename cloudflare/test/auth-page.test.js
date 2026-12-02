import test from 'node:test';
import assert from 'node:assert/strict';
import {fixture} from './helpers.js';
import {handle} from '../src/worker.js';
import {authPage} from '../src/auth-page.js';
import {OAuth} from '../src/oauth.js';
import {randomToken,b64url,utf8} from '../src/security.js';
test('browser callback shows branded success without leaking authorization data and remains pollable',async t=>{
 const f=await fixture(t),verifier=randomToken(48),challenge=b64url(await crypto.subtle.digest('SHA-256',utf8.encode(verifier)));
 const flow=await new OAuth(f.store).start('discord',challenge);
 f.env.FETCH=async url=>url.includes('token')?Response.json({access_token:'secret-provider-token'}):Response.json({id:'verified-page-owner'});
 const result=await handle(new Request(f.env.PUBLIC_URL+'/auth/callback/discord?state='+flow.flow+'&code=secret-auth-code'),f.env);
 const html=await result.text();assert.equal(result.status,200);assert.match(result.headers.get('content-type'),/text\/html/);assert.match(html,/登入完成/);assert.match(html,/請回到 GEland 漢化管理器/);
 for(const secret of [flow.flow,verifier,'secret-auth-code','secret-provider-token'])assert(!html.includes(secret));
 assert.equal(result.headers.get('cache-control'),'no-store');assert.match(result.headers.get('content-security-policy'),/default-src 'none'/);
 const session=await new OAuth(f.store).poll(flow.flow,verifier);assert.equal(typeof session.token,'string');
});
test('callback errors and cancelled authorization use HTML without reflecting query values',async t=>{
 const f=await fixture(t);
 for(const query of ['error=access_denied&error_description=untrusted-message','state=invalid&code=secret-code']){
  const r=await handle(new Request(f.env.PUBLIC_URL+'/auth/callback/discord?'+query),f.env),html=await r.text();assert.equal(r.status,400);assert.match(html,/登入未完成/);assert(!html.includes('secret-code'));assert(!html.includes('untrusted-message'));
 }
 const html=await authPage(false,'<script>test</script>').text();assert(!html.includes('<script>'));assert(html.includes('&lt;script&gt;'));
});
