import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {Store} from '../src/store.js';
import {b64,hash,canonical,hmac,now,randomToken} from '../src/security.js';

class Statement {
  constructor(db,sql,args=[]){this.db=db;this.sql=sql;this.args=args;}
  bind(...args){return new Statement(this.db,this.sql,args);}
  execute(){const before=this.db.prepare('SELECT total_changes() AS n').get().n;const stmt=this.db.prepare(this.sql);const results=stmt.all(...this.args);const after=this.db.prepare('SELECT total_changes() AS n').get().n;return {results,success:true,meta:{changes:after-before}};}
  async first(){return this.execute().results[0]??null;}
  async all(){return this.execute();}
  async run(){return this.execute();}
}
export class D1 {
  constructor(){this.sqlite=new DatabaseSync(':memory:');this.sqlite.exec(readFileSync(new URL('../migrations/0001_initial.sql',import.meta.url),'utf8'));}
  prepare(sql){return new Statement(this.sqlite,sql);}
  async batch(statements){this.sqlite.exec('BEGIN IMMEDIATE');try{const result=statements.map(s=>s.execute());this.sqlite.exec('COMMIT');return result;}catch(e){this.sqlite.exec('ROLLBACK');throw e;}}
  close(){this.sqlite.close();}
}
export class FakeGitHub {
  constructor(){this.next=10;this.releases=new Map();this.dispatches=[];this.head='a'.repeat(40);}
  json(value,status=200){return new Response(JSON.stringify(value),{status,headers:{'content-type':'application/json'}});}
  async fetch(url,options={}) {
    const u=new URL(url),method=options.method||'GET';
    if(u.hostname==='uploads.github.com') {
      const rid=Number(u.pathname.split('/').at(-2)),name=u.searchParams.get('name');
      const data=await new Response(options.body).arrayBuffer();
      const asset={id:++this.next,name,size:data.byteLength,digest:'sha256:'+await hash(data),browser_download_url:`https://github.com/tzekang262/geland-updater/releases/download/${this.releases.get(rid).tag_name}/${name}`};
      this.releases.get(rid).assets.push(asset);return this.json(asset);
    }
    if(u.pathname.endsWith('/commits/main'))return this.json({sha:this.head});
    if(u.pathname.endsWith('/releases') && method==='POST') {
      const body=JSON.parse(options.body),release={id:++this.next,...body,assets:[]};this.releases.set(release.id,release);return this.json(release);
    }
    const r=/\/releases\/(\d+)$/.exec(u.pathname);
    if(r){const release=this.releases.get(Number(r[1]));if(!release)return this.json({},404);if(method==='DELETE'){this.releases.delete(Number(r[1]));return new Response(null,{status:204});}if(method==='PATCH')Object.assign(release,JSON.parse(options.body));return this.json(release);}
    if(u.pathname.includes('/actions/workflows/') && method==='POST'){this.dispatches.push({workflow:u.pathname.split('/').at(-2),...JSON.parse(options.body)});return new Response(null,{status:204});}
    throw new Error('Unexpected fake GitHub request '+method+' '+url);
  }
}
export async function fixture(t) {
  const db=new D1();t.after(()=>db.close());const github=new FakeGitHub();
  const keys=await crypto.subtle.generateKey({name:'Ed25519'},true,['sign','verify']);
  const env={DB:db,ADMIN_SUBJECTS:'discord:admin',PUBLIC_URL:'https://updater.example.com',GITHUB_REPO:'tzekang262/geland-updater',GITHUB_BRANCH:'main',GITHUB_TOKEN:'test-repository-scoped-token',VALIDATION_SECRET:'test-only-validation-secret-32-characters',SIGNING_KEY:b64(await crypto.subtle.exportKey('pkcs8',keys.privateKey)),FETCH:github.fetch.bind(github),DISCORD_CLIENT_ID:'test-client',DISCORD_CLIENT_SECRET:'test-secret',GOOGLE_CLIENT_ID:'test-google',GOOGLE_CLIENT_SECRET:'test-secret'};
  const store=new Store(env);await store.catalog();
  await store.q("INSERT INTO identities VALUES('discord','admin','admin')").run();
  await store.q("INSERT INTO identities VALUES('discord','author','author')").run();
  await store.q("INSERT INTO identities VALUES('google','other','other')").run();
  const admin=await store.userById('admin'),author=await store.userById('author'),other=await store.userById('other');
  await store.mutate(admin.uid,'test.setup',{},cat=>{cat.game_builds=[{id:'build1',exe_path:'ge.exe',exe_sha256:'b'.repeat(64),originals:{text:'c'.repeat(64)}}];});
  return {db,env,store,github,keys,admin,author,other};
}
export async function grant(f,patch={}) {
  const payload={name:'作者',redeem_by:now()+3600,expires:now()+86400,components:['text'],edit_notes:true,withdraw:true,direct_publish:true,...patch};
  const code=(await f.store.invite(f.admin,payload)).code;await f.store.redeem(f.author,code);f.author=await f.store.userById('author');return {code,payload};
}
export async function internalRequest(env,path,payload,nonce=randomToken(),timestamp=now()) {
  const body=payload===undefined?'':canonical(payload),method=payload===undefined?'GET':'POST';
  const signature=await hmac(env.VALIDATION_SECRET,[method,path,String(timestamp),nonce,await hash(body)].join('\n'));
  return new Request(env.PUBLIC_URL+path,{method,headers:{'x-geland-time':String(timestamp),'x-geland-nonce':nonce,'x-geland-signature':signature,...body?{'content-type':'application/json'}:{}},...body?{body}:{}});
}
