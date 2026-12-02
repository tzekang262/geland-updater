import {ApiError,requireThat,b64url,utf8,now} from './security.js';
const installationTokens=new Map();

export class GitHub {
  constructor(env) {this.env=env;this.fetch=(...args)=>(this.env.FETCH||globalThis.fetch)(...args);this.repo=env.GITHUB_REPO;requireThat(/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(this.repo),'GitHub 儲存庫設定無效',503);}
  configured() {return Boolean(this.env.GITHUB_TOKEN || this.env.GITHUB_APP_ID && this.env.GITHUB_INSTALLATION_ID && this.env.GITHUB_APP_PRIVATE_KEY);}
  async token() {
    requireThat(this.configured(),'尚未設定限定此儲存庫的 GitHub 發布授權',503);
    if(this.env.GITHUB_TOKEN) return this.env.GITHUB_TOKEN;
    const cacheId=this.repo+':'+this.env.GITHUB_APP_ID+':'+this.env.GITHUB_INSTALLATION_ID;
    const cached=installationTokens.get(cacheId);if(cached && cached.expires>now())return cached.token;
    const header=b64url(utf8.encode(JSON.stringify({alg:'RS256',typ:'JWT'}))), payload=b64url(utf8.encode(JSON.stringify({iat:now()-60,exp:now()+540,iss:this.env.GITHUB_APP_ID})));
    this.stage='key_decode';const raw=this.env.GITHUB_APP_PRIVATE_KEY.replace(/-----[^-]+-----/g,'').replace(/\s/g,'');
    this.stage='key_import';const key=await crypto.subtle.importKey('pkcs8',Uint8Array.from(atob(raw),c=>c.charCodeAt(0)),{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['sign']);
    this.stage='jwt_sign';const jwt=header+'.'+payload+'.'+b64url(await crypto.subtle.sign('RSASSA-PKCS1-v1_5',key,utf8.encode(header+'.'+payload)));
    this.stage='installation_token';const r=await this.fetch(`https://api.github.com/app/installations/${this.env.GITHUB_INSTALLATION_ID}/access_tokens`,{method:'POST',headers:this.headers(jwt),body:JSON.stringify({repositories:[this.repo.split('/')[1]],permissions:{contents:'write',actions:'write'}}),redirect:'error'});
    requireThat(r.ok,'GitHub App 發布授權失敗',502);const result=await r.json();installationTokens.set(cacheId,{token:result.token,expires:now()+3300});return result.token;
  }
  headers(token) {return {'Authorization':'Bearer '+token,'User-Agent':'GEland-Updater','Accept':'application/vnd.github+json','Content-Type':'application/json','X-GitHub-Api-Version':'2022-11-28'};}
  async api(path,method='GET',body) {
    try {
      this.stage='token';const token=await this.token();this.stage='repository_request';
      const r=await this.fetch('https://api.github.com/repos/'+this.repo+path,{method,headers:this.headers(token),...(body!==undefined?{body:JSON.stringify(body)}:{}),redirect:'error'});
      if(!r.ok){const error=new ApiError('GitHub 發布服務回應失敗（'+r.status+'）',502);error.upstreamStatus=r.status;throw error;}return r.status===204?null:r.json();
    } catch(error) {
      const type=['TypeError','DataError','OperationError','NotSupportedError','InvalidCharacterError','Error'].includes(error.name)?error.name:'other';
      try {await this.env.DB.prepare('INSERT INTO audit(time,uid,action,detail) VALUES(?,?,?,?)').bind(now(),'system','github.connection_failure',JSON.stringify({stage:this.stage,type,upstream_status:error.upstreamStatus||null})).run();}catch{}
      if(error instanceof ApiError)throw error;
      throw new ApiError('GitHub 連線驗證失敗，請稍後重試',502);
    }
  }
  async removeStaging(releaseId,jobId) {
    let release;
    try {release=await this.api('/releases/'+releaseId);}
    catch(error){if(error.upstreamStatus===404)return true;throw error;}
    if(release.draft!==true || release.tag_name!=='staging-'+jobId)return false;
    await this.api('/releases/'+releaseId,'DELETE');return true;
  }
  async head() {return (await this.api('/commits/'+encodeURIComponent(this.env.GITHUB_BRANCH||'main'))).sha;}
  async draft(job) {return this.api('/releases','POST',{tag_name:'staging-'+job.id,name:'待驗證檔案 '+job.id,draft:true,prerelease:true});}
  async upload(releaseId,job,request) {
    const length=job.size;requireThat(Number(request.headers.get('content-length'))===length,'上傳大小不符');
    let body=request.body, piping;
    if(typeof FixedLengthStream!=='undefined') {const stream=new FixedLengthStream(length);piping=body.pipeTo(stream.writable);body=stream.readable;}
    const url=`https://uploads.github.com/repos/${this.repo}/releases/${releaseId}/assets?name=${job.sha256}.${job.kind}`;
    const r=await this.fetch(url,{method:'POST',headers:{...this.headers(await this.token()),'Content-Type':'application/octet-stream','Content-Length':String(length)},body,duplex:'half',redirect:'error'});
    if(piping) await piping;
    requireThat(r.ok,'GitHub 暫存檔案上傳失敗',502);const asset=await r.json();requireThat(asset.size===length,'GitHub 收到的大小不符');return asset;
  }
  dispatch(workflow,id) {return this.api('/actions/workflows/'+workflow+'/dispatches','POST',{ref:this.env.GITHUB_BRANCH||'main',inputs:{job_id:id}});}
  async hide(releaseId) {if(releaseId)await this.api('/releases/'+releaseId,'PATCH',{draft:true});}
}
