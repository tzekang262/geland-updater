import {authPage} from './auth-page.js';
import {downloadInstaller} from './downloads.js';
import {Store} from './store.js';
import {OAuth} from './oauth.js';
import {Publishing} from './publishing.js';
import {configureCatalog,releaseAction,checkCatalog} from './catalog.js';
import {ApiError,requireThat,response,jsonBody,canonical,verifyInternal,signedCatalog,hash,now,HASH,httpsUrl} from './security.js';

function bearer(request) {const value=request.headers.get('authorization')||'';requireThat(value.startsWith('Bearer '),'請先登入',401);return value.slice(7);}
export async function handle(request,env,ctx={waitUntil:()=>{}}) {
  try {
    const path=new URL(request.url).pathname, method=request.method;
    if(path==='/download/installer')return await downloadInstaller(request,ctx);
    if(path==='/health' && method==='GET')return response({ok:true,backend:'cloudflare-d1',providers:['discord','google'].filter(p=>env[p.toUpperCase()+'_CLIENT_ID'] && env[p.toUpperCase()+'_CLIENT_SECRET']),publishing_configured:Boolean(env.VALIDATION_SECRET && (env.GITHUB_TOKEN || env.GITHUB_APP_ID && env.GITHUB_INSTALLATION_ID && env.GITHUB_APP_PRIVATE_KEY)),signing_configured:Boolean(env.SIGNING_KEY)});
    const store=new Store(env);
    if(method==='GET' && path==='/catalog') {
      const catalog=await store.catalog();
      if(request.headers.get('X-GEland-Catalog')!=='optional-all-builds') {
        const versions=catalog.versions.filter(v=>v.game_builds.length || request.headers.get('X-GEland-Catalog')==='optional-builds' && v.component==='text' && v.compatibility==='unverified-text');
        const visible=new Set(versions.map(v=>v.id));
        const releases=catalog.releases.filter(r=>Object.values(r.components).every(id=>visible.has(id)));
        const recommended=releases.some(r=>r.id===catalog.recommended)?catalog.recommended:null;
        return response(await signedCatalog({...catalog,versions,releases,recommended},env.SIGNING_KEY));
      }
      return response(await signedCatalog(catalog,env.SIGNING_KEY));
    }
    if(path.startsWith('/internal/')) {
      requireThat(['GET','POST'].includes(method),'方法不允許',405);
      const payload=method==='POST'?await jsonBody(request):null;
      const nonce=await verifyInternal(request,env.VALIDATION_SECRET,payload?canonical(payload):'');
      const match=/^\/internal\/(uploads|publications)\/([a-f0-9-]{36})(\/complete)?$/.exec(path);
      requireThat(match,'驗證端點不存在',404);const publishing=new Publishing(store),isUpload=match[1]==='uploads';
      if(!match[3] && method==='GET')return response(await (isUpload?publishing.uploadSpec(match[2]):publishing.publicationSpec(match[2])));
      requireThat(match[3] && method==='POST','方法不允許',405);
      return response(await (isUpload?publishing.uploadResult(match[2],payload,nonce):publishing.publicationResult(match[2],payload,nonce)));
    }
    if(method==='GET' && path.startsWith('/auth/callback/')) {
      const q=new URL(request.url).searchParams;
      if(q.has('error'))return authPage(false,'你尚未同意登入授權，可以回管理器重新登入。',400);
      await new OAuth(store).callback(path.split('/').at(-1),q.get('state'),q.get('code'));
      return authPage(true);
    }
    if(method==='POST' && ['/auth/start','/auth/poll'].includes(path)) {
      const ip=request.headers.get('cf-connecting-ip')||'local';await store.rate(path+':'+ip,path==='/auth/start'?12:60);
      const body=await jsonBody(request,16384),oauth=new OAuth(store);
      if(path==='/auth/start') {requireThat(body.link===undefined || typeof body.link==='boolean','帳號連結參數無效');const user=body.link?await store.user(bearer(request)):null;return response(await oauth.start(body.provider,body.challenge,user));}
      return response(await oauth.poll(body.flow,body.verifier));
    }
    if(method==='GET' && /^\/files\/[a-f0-9]{64}$/.test(path)) {
      const cat=await store.catalog(),digest=path.split('/').at(-1),version=cat.versions.find(v=>v.sha256===digest && !v.withdrawn);
      requireThat(version,'檔案未發布或已撤回',404);const url=httpsUrl(version.url);requireThat(url.hostname==='github.com','發布來源未授權');return Response.redirect(url.href,302);
    }
    requireThat(['GET','POST'].includes(method),'方法不允許',405);
    const user=await store.user(bearer(request));
    if(method==='GET') {
      if(path==='/me')return response(user);
      if(path==='/admin')return response(await store.admin(user));
      if(path==='/publications')return response(await new Publishing(store).list(user));
      if(path.startsWith('/uploads/')) {const id=path.split('/').at(-1),row=await store.row('SELECT id,uid,component,kind,sha256,size,status,error FROM uploads WHERE id=?',id);requireThat(row && (row.uid===user.uid || user.admin),'上傳工作不存在',404);return response(row);}
      throw new ApiError('端點不存在',404);
    }
    await store.rate('user:'+user.uid,90);
    const upload=/^\/upload\/([A-Za-z0-9_-]+)\/(ipf|xlsx|exe)$/.exec(path);
    if(upload)return response(await new Publishing(store).upload(user,upload[1],upload[2],request));
    const body=await jsonBody(request);
    if(path==='/logout') {await store.q('DELETE FROM sessions WHERE hash=?',await hash(bearer(request))).run();return response({ok:true});}
    if(path==='/profile')return response(await store.profile(user,body.nickname));
    if(path==='/invite')return response(await store.invite(user,body));
    if(path==='/redeem')return response(await store.redeem(user,body.code));
    if(path==='/grant')return response(await store.grant(user,body.uid,body.grant));
    if(path==='/publish')return response(await new Publishing(store).publish(user,body),202);
    if(path==='/configure') {
      store.authorize(user,null,true);
      if(body.kind==='manager_update')return response(await new Publishing(store).publishManager(user,body.payload),202);
      await store.mutate(user.uid,'settings.'+body.kind,body.payload,cat=>configureCatalog(cat,body.kind,body.payload));return response({ok:true});
    }
    if(path==='/release') {
      const cat=await store.catalog(),r=cat.releases.find(r=>r.id===body.id);
      if(!r)return response(await new Publishing(store).pendingAction(user,body.id,body.action));
      await store.mutate(user.uid,'release.'+body.action,{id:body.id,notes:body.notes},catalog=>releaseAction(catalog,body.id,body.action,user,body.notes));
      if(body.action==='delete')ctx.waitUntil(new Publishing(store).cleanupRetired().catch(()=>{}));
      if(body.action==='withdraw') {
        const row=await store.row('SELECT github_release_id FROM publications WHERE release_id=?',body.id);
        if(row?.github_release_id)ctx.waitUntil(new Publishing(store).gh.hide(row.github_release_id).catch(()=>{}));
      }
      return response({ok:true});
    }
    throw new ApiError('端點不存在',404);
  } catch(e) {if(request.method==='GET' && new URL(request.url).pathname.startsWith('/auth/callback/'))return authPage(false,e instanceof ApiError?e.message:'登入服務暫時無法連線，請稍後再試。',e instanceof ApiError?e.status:500);return response({error:e instanceof ApiError?e.message:'服務處理失敗，請稍後再試'},e instanceof ApiError?e.status:500);}
}
export async function cleanup(env) {
  const store=new Store(env);
  await store.db.batch([store.q('DELETE FROM sessions WHERE expires<?',now()),store.q('DELETE FROM flows WHERE expires<?',now()),store.q('DELETE FROM request_limits WHERE expires<?',now())]);
  await new Publishing(store).cleanupExpired();
  await new Publishing(store).cleanupRetired();
}
export default {fetch:handle,scheduled:(_event,env,ctx)=>ctx.waitUntil(cleanup(env))};
