import {retainReleases} from './retention.js';
import {ApiError,requireThat,hash,randomToken,now,canonical} from './security.js';
import {initialCatalog,checkCatalog,checkGrant} from './catalog.js';

export class Store {
  constructor(env) {this.env=env;this.db=env.DB;requireThat(this.db,'資料庫尚未綁定',503);}
  q(sql,...args) {return this.db.prepare(sql).bind(...args);}
  async row(sql,...args) {return this.q(sql,...args).first();}
  async rows(sql,...args) {return (await this.q(sql,...args).all()).results;}
  audit(uid,action,detail) {return this.q('INSERT INTO audit(time,uid,action,detail) VALUES(?,?,?,?)',now(),uid,action,JSON.stringify(detail));}
  async catalogRow() {
    let row=await this.row("SELECT * FROM settings WHERE key='catalog'");
    if(!row){await this.q("INSERT OR IGNORE INTO settings(key,value) VALUES('catalog',?)",JSON.stringify(initialCatalog())).run();row=await this.row("SELECT * FROM settings WHERE key='catalog'");}
    return row;
  }
  async catalog() {return JSON.parse((await this.catalogRow()).value);}
  async mutate(uid,action,detail,fn) {
    for(let attempt=0;attempt<4;attempt++) {
      const row=await this.catalogRow(), cat=JSON.parse(row.value), result=await fn(cat);
      if(result?.noChange)return result;
      cat.recommended=null;retainReleases(cat);cat.sequence++;checkCatalog(cat);const mutation=randomToken();
      const out=await this.db.batch([
        this.q("UPDATE settings SET value=?,revision=revision+1,mutation=? WHERE key='catalog' AND revision=?",JSON.stringify(cat),mutation,row.revision),
        this.q("INSERT INTO audit(time,uid,action,detail) SELECT ?,?,?,? WHERE EXISTS(SELECT 1 FROM settings WHERE key='catalog' AND mutation=?)",now(),uid,action,JSON.stringify(detail),mutation)
      ]);
      if(out[0].meta.changes===1)return result;
    }
    throw new ApiError('版本清單正由另一個發布作業更新，請重試',409);
  }
  async userById(uid) {
    const identities=await this.rows('SELECT provider,subject FROM identities WHERE uid=?',uid);
    const admins=new Set((this.env.ADMIN_SUBJECTS||'').split(',').map(s=>s.trim()).filter(Boolean));
    const admin=identities.some(i=>admins.has(i.provider+':'+i.subject));
    const row=await this.row('SELECT payload FROM grants WHERE uid=?',uid);let grant=row?JSON.parse(row.payload):{};
    if(grant.expires<=now() || !grant.expires || grant.revoked)grant={};
    const profile=await this.row("SELECT value FROM settings WHERE key=?", "profile:"+uid);
    return {uid,admin,grant,nickname:profile?JSON.parse(profile.value).nickname:(admin?"GEland":grant.name||""),providers:identities.map(i=>i.provider)};
  }
  async profile(user,nickname) {
    requireThat(user.admin || user.grant.components?.length,'未獲作者授權',403);
    requireThat(typeof nickname==='string','暱稱無效');nickname=nickname.trim();
    requireThat(nickname.length>=1 && nickname.length<=40 && !/[\u0000-\u001f\u007f]/.test(nickname),'暱稱須為 1 至 40 字且不可包含控制字元');
    await this.db.batch([this.q("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",'profile:'+user.uid,JSON.stringify({nickname})),this.audit(user.uid,'profile.nickname',{nickname})]);
    await this.mutate(user.uid,'profile.public_name',{},cat=>{
      for(const item of [...cat.releases,...cat.versions])if(item.author_id===user.uid)item.author=nickname;
    });
    return this.userById(user.uid);
  }
  async user(token) {
    requireThat(typeof token==='string' && token.length>=32 && token.length<=200,'請先登入',401);
    const row=await this.row('SELECT uid FROM sessions WHERE hash=? AND expires>?',await hash(token),now());
    requireThat(row,'登入已失效',401);return this.userById(row.uid);
  }
  authorize(user,component,admin=false) {requireThat(user.admin || !admin && user.grant.components?.includes(component),'未獲授權或作者權限已到期',403);return user;}
  async session(uid) {const token=randomToken();await this.q('INSERT INTO sessions(hash,uid,expires) VALUES(?,?,?)',await hash(token),uid,now()+30*86400).run();return token;}
  async rate(key,maximum,seconds=60) {
    const slot=Math.floor(now()/seconds), bucket=await hash(key)+':'+slot;
    const row=await this.q('INSERT INTO request_limits(bucket,count,expires) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=count+1 WHERE count<? RETURNING count',bucket,(slot+2)*seconds,maximum).first();
    requireThat(row,'請求過於頻繁，請稍後再試',429);
  }
  async invite(user,payload) {
    this.authorize(user,null,true);checkGrant(payload,await this.catalog(),true);
    requireThat(payload.redeem_by>now() && payload.redeem_by<=now()+365*86400 && payload.expires>now(),'授權期限無效');
    const code=randomToken(24);
    await this.db.batch([this.q('INSERT INTO invites(hash,payload,expires) VALUES(?,?,?)',await hash(code),JSON.stringify(payload),payload.redeem_by),this.audit(user.uid,'invite.create',payload)]);
    return {code};
  }
  async redeem(user,code) {
    requireThat(typeof code==='string' && code.length<=100,'授權碼無效');const digest=await hash(code), redemption=randomToken();
    const out=await this.db.batch([
      this.q("UPDATE invites SET redeemed_uid=?,redemption=?,redeemed_at=? WHERE hash=? AND redeemed_uid IS NULL AND expires>? AND json_extract(payload,'$.expires')>? RETURNING payload",user.uid,redemption,now(),digest,now(),now()),
      this.q('INSERT INTO grants(uid,payload) SELECT ?,payload FROM invites WHERE hash=? AND redemption=? ON CONFLICT(uid) DO UPDATE SET payload=excluded.payload',user.uid,digest,redemption),
      this.q("INSERT INTO audit(time,uid,action,detail) SELECT ?,?,'invite.redeem','{}' WHERE EXISTS(SELECT 1 FROM invites WHERE hash=? AND redemption=?)",now(),user.uid,digest,redemption)
    ]);
    requireThat(out[0].results.length===1,'授權碼無效、已使用或已過期');return {ok:true};
  }
  async grant(user,uid,payload) {
    this.authorize(user,null,true);checkGrant(payload,await this.catalog());requireThat(await this.row('SELECT uid FROM grants WHERE uid=?',uid),'作者不存在',404);
    await this.db.batch([this.q('UPDATE grants SET payload=? WHERE uid=?',JSON.stringify(payload),uid),this.audit(user.uid,'grant.update',{uid,grant:payload})]);return {ok:true};
  }
  async admin(user) {
    this.authorize(user,null,true);
    return {authors:(await this.rows('SELECT uid,payload FROM grants')).map(r=>({uid:r.uid,...JSON.parse(r.payload)})),audit:await this.rows('SELECT * FROM audit ORDER BY id DESC LIMIT 200')};
  }
}
