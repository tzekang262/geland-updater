import {requireThat,randomToken,hash,b64url,utf8,now,ApiError} from './security.js';
export const providers={
  discord:{authorize:'https://discord.com/oauth2/authorize',token:'https://discord.com/api/oauth2/token',user:'https://discord.com/api/users/@me',scope:'identify'},
  google:{authorize:'https://accounts.google.com/o/oauth2/v2/auth',token:'https://oauth2.googleapis.com/token',user:'https://openidconnect.googleapis.com/v1/userinfo',scope:'openid profile'}
};
export class OAuth {
  constructor(store) {this.store=store;this.env=store.env;this.fetch=(...args)=>(this.env.FETCH||globalThis.fetch)(...args);}
  config(provider) {const p=providers[provider], prefix=provider?.toUpperCase();requireThat(p && this.env[prefix+'_CLIENT_ID'] && this.env[prefix+'_CLIENT_SECRET'],'此登入服務尚未設定',503);return {...p,client:this.env[prefix+'_CLIENT_ID'],secret:this.env[prefix+'_CLIENT_SECRET']};}
  async start(provider,challenge,user) {
    const cfg=this.config(provider);requireThat(/^[A-Za-z0-9_-]{43}$/.test(challenge),'登入驗證碼無效');
    const state=randomToken(),verifier=randomToken(48),pkce=b64url(await crypto.subtle.digest('SHA-256',utf8.encode(verifier)));
    await this.store.db.batch([this.store.q('DELETE FROM flows WHERE expires<?',now()),this.store.q('INSERT INTO flows(state,provider,challenge,verifier,expires,link_uid) VALUES(?,?,?,?,?,?)',state,provider,challenge,verifier,now()+300,user?.uid||null)]);
    const params=new URLSearchParams({client_id:cfg.client,redirect_uri:this.env.PUBLIC_URL+'/auth/callback/'+provider,response_type:'code',scope:cfg.scope,state,code_challenge:pkce,code_challenge_method:'S256',prompt:'consent'});
    return {flow:state,url:cfg.authorize+'?'+params};
  }
  async callback(provider,state,code) {
    const cfg=this.config(provider);requireThat(/^[A-Za-z0-9_-]{40,100}$/.test(state) && typeof code==='string' && code.length>0 && code.length<4096,'登入狀態無效');
    const flow=await this.store.q('UPDATE flows SET complete=-1 WHERE state=? AND provider=? AND complete=0 AND expires>? RETURNING *',state,provider,now()).first();
    requireThat(flow,'登入狀態無效、已使用或已過期');
    let stage='token_request';
    try {
      const r=await this.fetch(cfg.token,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({client_id:cfg.client,client_secret:cfg.secret,grant_type:'authorization_code',code,redirect_uri:this.env.PUBLIC_URL+'/auth/callback/'+provider,code_verifier:flow.verifier}),redirect:'error'});
      stage='token_response';requireThat(r.ok,'登入服務拒絕驗證，請重新登入');const token=await r.json();requireThat(typeof token.access_token==='string','登入服務回應無效');
      stage='identity_request';const ur=await this.fetch(cfg.user,{headers:{Authorization:'Bearer '+token.access_token},redirect:'error'});requireThat(ur.ok,'無法驗證登入身分');const identity=await ur.json();
      const subject=identity[provider==='discord'?'id':'sub'];requireThat(typeof subject==='string' && subject.length>0 && subject.length<=256,'登入身分無效');
      const existing=await this.store.row('SELECT uid FROM identities WHERE provider=? AND subject=?',provider,subject);
      let uid=flow.link_uid || existing?.uid || randomToken(18);
      requireThat(!existing || existing.uid===uid,'此身分已綁定其他帳號，不可合併');
      const sameProvider=await this.store.row('SELECT subject FROM identities WHERE provider=? AND uid=?',provider,uid);
      requireThat(!sameProvider || sameProvider.subject===subject,'此帳號已連結另一個相同服務的身分');
      await this.store.q('INSERT OR IGNORE INTO identities(provider,subject,uid) VALUES(?,?,?)',provider,subject,uid).run();
      const actual=await this.store.row('SELECT uid FROM identities WHERE provider=? AND subject=?',provider,subject);
      requireThat(!flow.link_uid || actual.uid===flow.link_uid,'帳號連結發生衝突');uid=actual.uid;
      await this.store.db.batch([this.store.q("UPDATE flows SET complete=1,uid=?,verifier='' WHERE state=? AND complete=-1",uid,state),this.store.audit(uid,flow.link_uid?'identity.link':'identity.login',{provider,subject})]);
    } catch(e) {await this.store.audit('system','oauth.failure',{provider,stage,type:e instanceof ApiError?'provider_rejected':e instanceof TypeError?'type_error':'runtime_error',reason:/illegal invocation/i.test(String(e.message))?'invalid_receiver':/fetch|network/i.test(String(e.message))?'network':'other'}).run();await this.store.q("UPDATE flows SET complete=-2,verifier='' WHERE state=?",state).run();throw e;}
    return {ok:true,message:'登入成功，請回到 GEland 漢化管理器。'};
  }
  async poll(state,verifier) {
    requireThat(typeof verifier==='string' && verifier.length>=32 && verifier.length<=150,'登入驗證無效');
    const challenge=b64url(await crypto.subtle.digest('SHA-256',utf8.encode(verifier)));
    const row=await this.store.row('SELECT * FROM flows WHERE state=? AND challenge=? AND expires>?',state,challenge,now());
    requireThat(row,'登入驗證無效或已過期');requireThat(row.complete!==-2,'登入未完成，請重新登入');
    if(row.complete!==1)return {pending:true};
    const claimed=await this.store.q('DELETE FROM flows WHERE state=? AND challenge=? AND complete=1 RETURNING uid',state,challenge).first();
    requireThat(claimed,'登入結果已被接收，請重新登入');return {token:await this.store.session(claimed.uid)};
  }
}
