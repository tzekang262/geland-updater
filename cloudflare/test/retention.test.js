import test from 'node:test';
import assert from 'node:assert/strict';
import {retainReleases} from '../src/retention.js';
import {fixture,grant} from './helpers.js';
import {Publishing} from '../src/publishing.js';

test('50 releases per immutable author keep latest versions and inherited components without recommendation preference',()=>{
 const cat={recommended:'a0',releases:[],versions:[]};
 for(let i=0;i<52;i++){cat.releases.push({id:'a'+i,author_id:'a',author:i%2?'new':'old',published_at:i,components:{text:'v'+i}});cat.versions.push({id:'v'+i});}
 cat.releases[51].components.map='v1';
 cat.releases.push({id:'b0',author_id:'b',published_at:0,components:{text:'vb'}});cat.versions.push({id:'vb'});
 retainReleases(cat);
 assert.equal(cat.releases.filter(r=>r.author_id==='a').length,50);
 assert.ok(!cat.releases.some(r=>r.id==='a0'));assert.ok(!cat.releases.some(r=>r.id==='a1'));
 assert.ok(cat.versions.some(v=>v.id==='v1'));assert.ok(cat.versions.some(v=>v.id==='v2'));
 assert.ok(cat.releases.some(r=>r.id==='b0'));
});

test('nickname changes only own public name and never authorization or UID',async t=>{
 const f=await fixture(t);await grant(f);
 const updated=await f.store.profile(f.author,'  漢化作者 A  ');
 assert.equal(updated.nickname,'漢化作者 A');assert.equal(updated.uid,'author');
 assert.equal(updated.grant.name,'作者');assert.equal(updated.admin,false);
 assert.equal((await f.store.userById('admin')).nickname,'GEland');
 await assert.rejects(f.store.profile(f.other,'test'));
 await assert.rejects(f.store.profile(f.author,'bad\nname'));
});

test('retired releases delete only unreferenced translation assets and keep manager',async t=>{
 const f=await fixture(t);
 for(const [id,kind,url] of [['old','translation','https://example.com/shared'],['unused','translation','https://example.com/free'],['app','manager','https://example.com/app']]){
  const release=await new Publishing(f.store).gh.api('/releases','POST',{tag_name:'translation-'+id,draft:false});
  f.github.releases.get(release.id).assets=[{browser_download_url:url}];
  await f.store.q("INSERT INTO publications(id,release_id,uid,request,status,created,nonce,head_sha,github_release_id) VALUES(?,?,?,?,?,?,?,?,?)",id,id,'admin',JSON.stringify({kind}),'published',1,'n','h',release.id).run();
 }
 const original=f.store.catalog.bind(f.store);
 f.store.catalog=async()=>({...await original(),versions:[{url:'https://example.com/shared'}]});
 await new Publishing(f.store).cleanupRetired();
 assert.equal(f.github.releases.size,2);
 assert.equal((await f.store.row('SELECT status FROM publications WHERE id=?','unused')).status,'retired');
});
