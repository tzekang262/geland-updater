import {test} from 'node:test';
import assert from 'node:assert/strict';
import {downloadInstaller} from '../src/downloads.js';
const release={version:'0.5.4',size:3,sha256:'a'.repeat(64)};
const req=()=>new Request('https://manager.example/download/installer?url=https://evil.example');
test('download streams the fixed official installer without redirecting player to GitHub',async()=>{
 const calls=[];const response=await downloadInstaller(req(),{},async(url,options)=>{
  calls.push(url);assert.equal(options.redirect,'manual');assert.equal(options.headers.Authorization,undefined);
  if(calls.length===1)return new Response(null,{status:302,headers:{location:'https://release-assets.githubusercontent.com/official/setup.exe'}});
  return new Response('exe',{headers:{'content-length':'3'}});
 },release);
 assert.equal(calls.length,2);assert.match(calls[0],/^https:\/\/github.com\/tzekang262\/geland-updater\/releases\/download\/manager-0.5.4\/GElandManager-Setup-0.5.4.exe$/);
 assert.equal(await response.text(),'exe');assert.equal(response.headers.get('location'),null);assert.match(response.headers.get('content-disposition'),/attachment/);
});
test('download blocks redirects outside approved GitHub asset hosts',async()=>{
 await assert.rejects(downloadInstaller(req(),{},async()=>new Response(null,{status:302,headers:{location:'https://evil.example/file.exe'}}),release),/下載來源不允許/);
});
test('download blocks HTML and incomplete content',async()=>{
 for(const headers of [{'content-length':'2'},{'content-length':'3','content-type':'text/html'}])
  await assert.rejects(downloadInstaller(req(),{},async()=>new Response('bad',{headers}),release),/下載檔案不完整/);
});
test('HEAD supplies pinned size and checksum without downloading the asset',async()=>{
 const response=await downloadInstaller(new Request(req().url,{method:'HEAD'}),{},()=>{throw Error('unexpected origin fetch')},release);
 assert.equal(response.headers.get('x-content-sha256'),release.sha256);assert.equal(response.headers.get('content-length'),'3');
});
test('unavailable upstream yields a controlled error and no installer is served before verification',async()=>{
 await assert.rejects(downloadInstaller(req(),{},async()=>new Response(null,{status:404}),release),/暫時無法連線/);
 await assert.rejects(downloadInstaller(req(),{},()=>{throw Error('unexpected fetch')},{version:'0.5.4',size:0,sha256:''}),/尚未發布/);
});
