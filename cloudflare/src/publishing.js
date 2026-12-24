import {ApiError,ID,HASH,UUID,requireThat,now,randomToken,canonical,hash,validText} from './security.js';
import {validatePublication,checkCatalog} from './catalog.js';
import {GitHub} from './github.js';

export class Publishing {
  constructor(store){this.s=store;this.env=store.env;this.gh=new GitHub(this.env);}
  async upload(user,cid,kind,request) {
    const cat=await this.s.catalog();
    if(cid==='manager') {this.s.authorize(user,null,true);requireThat(kind==='exe','管理器只接受 EXE');}
    else {this.s.authorize(user,cid);requireThat(cat.components[cid]?.publish_enabled!==false && cat.components[cid],'此元件尚未提供');requireThat(['ipf','xlsx'].includes(kind),'上傳類型無效');}
    requireThat(this.gh.configured() && this.env.VALIDATION_SECRET,'GitHub 驗證發布尚未完成設定',503);
    const digest=request.headers.get('x-content-sha256'),size=Number(request.headers.get('content-length'));
    requireThat(HASH.test(digest||'') && Number.isSafeInteger(size) && size>0 && size<=90*1024*1024,'上傳需提供有效的 SHA-256 與大小，單檔最多 90 MiB');
    const count=await this.s.row("SELECT count(*) AS n FROM uploads WHERE uid=? AND status IN ('uploading','uploaded','validating') AND expires>?",user.uid,now());
    requireThat(count.n<10,'待驗證檔案過多，請等待既有作業完成',429);
    const id=crypto.randomUUID(), policy=cid==='manager'?{name:'管理器',target:'GElandManager.exe'}:cat.components[cid];
    const job={id,uid:user.uid,component:cid,kind,sha256:digest,size,policy,policy_sha256:await hash(canonical(policy)),nonce:randomToken(),head_sha:await this.gh.head()};
    await this.s.q('INSERT INTO uploads(id,uid,component,kind,sha256,size,policy,policy_sha256,status,created,expires,nonce,head_sha) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',id,user.uid,cid,kind,digest,size,JSON.stringify(policy),job.policy_sha256,'uploading',now(),now()+86400,job.nonce,job.head_sha).run();
    try {
      const release=await this.gh.draft(job);
      await this.s.q('UPDATE uploads SET release_id=? WHERE id=?',release.id,id).run();
      const asset=await this.gh.upload(release.id,job,request);
      await this.s.db.batch([this.s.q("UPDATE uploads SET asset_id=?,status='uploaded' WHERE id=?",asset.id,id),this.s.audit(user.uid,'artifact.upload',{id,component:cid,kind,sha256:digest,size})]);
      await this.gh.dispatch('validate-upload.yml',id);
      return {upload_id:id,sha256:digest,size,status:'validating'};
    } catch(e) {await this.s.q("UPDATE uploads SET status='failed',error=? WHERE id=?",e instanceof ApiError?e.message:'上傳服務發生錯誤',id).run();throw e;}
  }
  async uploadSpec(id) {
    requireThat(UUID.test(id),'工作 ID 無效');const row=await this.s.row('SELECT * FROM uploads WHERE id=?',id);
    requireThat(row && ['uploaded','validating'].includes(row.status) && row.expires>now(),'驗證工作不存在或已失效',404);
    return {...row,policy:JSON.parse(row.policy),repository:this.env.GITHUB_REPO};
  }
  async uploadResult(id,payload,nonce) {
    const row=await this.s.row('SELECT * FROM uploads WHERE id=?',id);
    requireThat(row && row.expires>now() && row.nonce===nonce,'驗證工作無效或已失效',409);
    requireThat(payload.id===id && payload.policy_sha256===row.policy_sha256 && payload.head_sha===row.head_sha && Number.isSafeInteger(payload.run_id),'驗證回報與指定工作不符',409);
    if(['validated','failed'].includes(row.status)) {
      requireThat(row.result && canonical(JSON.parse(row.result))===canonical(payload),'驗證結果已處理，不接受不同回報',409);
      return {ok:true,idempotent:true};
    }
    requireThat(['uploaded','validating'].includes(row.status),'驗證工作狀態不符',409);
    requireThat(typeof payload.ok==='boolean','驗證結果無效');
    if(payload.ok)requireThat(payload.sha256===row.sha256 && payload.size===row.size && payload.asset_id===row.asset_id,'驗證雜湊或檔案來源不符',409);
    const result=await this.s.q("UPDATE uploads SET status=?,result=?,error=? WHERE id=? AND status IN ('uploaded','validating') RETURNING id",payload.ok?'validated':'failed',JSON.stringify(payload),payload.ok?null:String(payload.error||'檔案驗證失敗').slice(0,1000),id).first();
    if(!result)return {ok:true,idempotent:true};
    await this.s.audit(row.uid,payload.ok?'artifact.validated':'artifact.rejected',{id,sha256:row.sha256,run_id:payload.run_id}).run();
    const pending=await this.s.rows("SELECT id FROM publications WHERE uid=? AND status='validating'",row.uid);
    for(const p of pending)await this.advance(p.id);
    return {ok:true};
  }
  async findUpload(user,cid,digest,kind) {
    requireThat(HASH.test(digest||''),'元件雜湊無效');
    const row=await this.s.row("SELECT * FROM uploads WHERE uid=? AND component=? AND sha256=? AND kind=? AND status IN ('uploaded','validating','validated') AND expires>? ORDER BY created DESC LIMIT 1",user.uid,cid,digest,kind,now());
    requireThat(row,'檔案尚未上傳、已失效或不屬於此作者與元件');return row;
  }
  async publish(user,input) {
    const cat=await this.s.catalog();validatePublication(cat,input,user);
    const uploads={};for(const [cid,h] of Object.entries(input.updates))uploads[cid]=(await this.findUpload(user,cid,h,'ipf')).id;
    let details=null;if(input.details){const first=Object.keys(input.updates)[0];details=(await this.findUpload(user,first,input.details,'xlsx')).id;}
    const request={id:input.id,base:input.base||'',notes:input.notes||'',game_builds:input.game_builds??[],compatibility:(!input.game_builds || Array.isArray(input.game_builds) && !input.game_builds.length) ? 'unverified-build' : input.compatibility,updates:input.updates,details:input.details||null,uploads,details_upload:details,kind:'translation'};
    return this.create(user,request);
  }
  async publishManager(user,input) {
    this.s.authorize(user,null,true);requireThat(ID.test(input.version) && input.version.length<50,'管理器版本無效');
    const upload=await this.findUpload(user,'manager',input.sha256,'exe');
    return this.create(user,{id:'manager-'+input.version,kind:'manager',version:input.version,uploads:{manager:upload.id},notes:validText(input.notes||'')?input.notes||'':''});
  }
  async create(user,request) {
    requireThat(this.gh.configured(),'GitHub 發布服務尚未設定',503);
    const old=await this.s.row('SELECT * FROM publications WHERE release_id=?',request.id);
    const cat=await this.s.catalog();
    const deleted=old && old.uid===user.uid && request.kind==='translation' &&
      ['published','retired'].includes(old.status) && !cat.releases.some(r=>r.id===request.id);
    requireThat(!old || old.uid===user.uid && (old.status==='failed' || deleted),'發布版本已存在或正在處理',409);
    const id=crypto.randomUUID(),nonce=randomToken();
    // Reused display versions get immutable new asset URLs; retained inherited files stay valid.
    if(deleted)request.artifact_tag='translation-'+request.id+'-'+id;
    if(old) {
      const claimed=await this.s.q("UPDATE publications SET id=?,request=?,status='validating',created=?,nonce=?,head_sha=NULL,github_release_id=NULL,result=NULL,error=NULL WHERE id=? AND uid=? AND status=? RETURNING id",id,JSON.stringify(request),now(),nonce,old.id,user.uid,old.status).first();
      requireThat(claimed,'發布版本正在處理，請重新整理後再試',409);
    } else await this.s.q('INSERT INTO publications(id,release_id,uid,request,status,created,nonce) VALUES(?,?,?,?,?,?,?)',id,request.id,user.uid,JSON.stringify(request),'validating',now(),nonce).run();
    await this.s.audit(user.uid,deleted?'publication.reuse':'publication.submit',{id,release_id:request.id,...old?{previous_job_id:old.id,previous_status:old.status,previous_github_release_id:old.github_release_id}: {}}).run();
    await this.advance(id);
    return this.publicStatus(await this.s.row('SELECT * FROM publications WHERE id=?',id));
  }
  publicStatus(row) {return {id:row.release_id,publication_id:row.id,author_id:row.uid,status:row.status,pending:row.status==='awaiting_review',pending_validation:['validating','publishing'].includes(row.status),notes:JSON.parse(row.request).notes||'',created:row.created,error:row.error};}
  async cleanupRetired() {
    if(!this.gh.configured())return;
    const cat=await this.s.catalog();
    const rows=await this.s.rows("SELECT * FROM publications WHERE status='published' AND github_release_id IS NOT NULL ORDER BY created LIMIT 1000");
    for(const row of rows) {
      const request=JSON.parse(row.request);
      if(request.kind==='manager' || cat.releases.some(r=>r.id===row.release_id))continue;
      // A retained release may still inherit a file hosted by this older release.
      const release=await this.gh.api('/releases/'+row.github_release_id).catch(error=>{if(error.upstreamStatus===404)return null;throw error;});
      if(release && release.tag_name!==(request.artifact_tag||'translation-'+row.release_id))continue;
      const current=await this.s.catalog();
      if(current.releases.some(r=>r.id===row.release_id))continue;
      const urls=new Set([...current.versions.map(v=>v.url),...current.releases.map(r=>r.details),current.manager_update?.url]);
      if(release && release.assets.some(a=>urls.has(a.browser_download_url)))continue;
      if(release)await this.gh.api('/releases/'+row.github_release_id,'DELETE');
      await this.s.db.batch([this.s.q("UPDATE publications SET status='retired' WHERE id=? AND status='published'",row.id),this.s.audit(row.uid,'release.retention_cleanup',{id:row.release_id})]);
    }
  }
  async cleanupExpired() {
    if(!this.gh.configured())return {cleaned:0};
    const jobs=await this.s.rows("SELECT * FROM uploads WHERE expires<? AND release_id IS NOT NULL AND status NOT IN ('expired','cleanup_blocked') ORDER BY expires LIMIT 10",now());
    const pending=await this.s.rows("SELECT id,status,request FROM publications WHERE status IN ('validating','awaiting_review','publishing')");
    let cleaned=0;
    for(const job of jobs) {
      const uses=pending.filter(p=>{const r=JSON.parse(p.request);return Object.values(r.uploads).includes(job.id)||r.details_upload===job.id;});
      if(uses.some(p=>p.status==='publishing'))continue;
      try {
        for(const p of uses)await this.fail(p.id,'上傳檔案已過期，請重新上傳');
        const removed=await this.gh.removeStaging(job.release_id,job.id);
        await this.s.db.batch([this.s.q('UPDATE uploads SET status=? WHERE id=?',removed?'expired':'cleanup_blocked',job.id),this.s.audit('system',removed?'artifact.expire':'artifact.cleanup_protected',{id:job.id,release_id:job.release_id,sha256:job.sha256})]);
        if(removed)cleaned++;
      } catch(error) {
        // Keep metadata for retry; never expose GitHub credentials in audit.
      }
    }
    return {cleaned};
  }
  async list(user) {
    const query="SELECT p.*,COALESCE(json_extract(profile.value,'$.nickname'),json_extract(g.payload,'$.name')) AS author_name FROM publications p LEFT JOIN settings profile ON profile.key='profile:'||p.uid LEFT JOIN grants g ON g.uid=p.uid";
    const rows=await this.s.rows(query+(user.admin?' ORDER BY p.created DESC LIMIT 200':' WHERE p.uid=? ORDER BY p.created DESC LIMIT 100'),...user.admin?[]:[user.uid]);
    return rows.map(r=>({...this.publicStatus(r),author:r.author_name||(r.uid===user.uid?user.nickname:'')||'授權作者'}));
  }
  async advance(id) {
    const row=await this.s.row('SELECT * FROM publications WHERE id=?',id);
    if(!row || row.status!=='validating')return;
    const request=JSON.parse(row.request), refs=[...Object.values(request.uploads),...(request.details_upload?[request.details_upload]:[])];
    const jobs=[];for(const ref of refs)jobs.push(await this.s.row('SELECT * FROM uploads WHERE id=?',ref));
    if(jobs.some(j=>!j || j.status==='failed' || j.expires<=now())) {await this.fail(id,'有檔案未通過驗證或已失效');return;}
    if(!jobs.every(j=>j.status==='validated'))return;
    const user=await this.s.userById(row.uid);
    try {
      const cat=await this.s.catalog();
      if(request.kind==='manager')this.s.authorize(user,null,true);else validatePublication(cat,request,user);
      if(!user.admin && !user.grant.direct_publish && !request.approved_by) {await this.s.q("UPDATE publications SET status='awaiting_review' WHERE id=? AND status='validating'",id).run();return;}
      if(request.approved_by)requireThat((await this.s.userById(request.approved_by)).admin,'審核者權限已失效',403);
      const head=await this.gh.head();
      const claimed=await this.s.q("UPDATE publications SET status='publishing',head_sha=? WHERE id=? AND status='validating' RETURNING id",head,id).first();
      if(claimed)await this.gh.dispatch('publish-translation.yml',id);
    } catch(e) {await this.fail(id,e instanceof ApiError?e.message:'發布作業失敗');}
  }
  async fail(id,error) {await this.s.q("UPDATE publications SET status='failed',error=? WHERE id=?",String(error).slice(0,1000),id).run();}
  async publicationSpec(id) {
    requireThat(UUID.test(id),'發布工作 ID 無效');const row=await this.s.row("SELECT * FROM publications WHERE id=? AND status='publishing'",id);requireThat(row,'發布工作不存在或已取消',404);
    const request=JSON.parse(row.request),uploads={};
    for(const [cid,ref] of Object.entries(request.uploads)) {const j=await this.s.row("SELECT * FROM uploads WHERE id=? AND status='validated'",ref);requireThat(j,'來源檔案未驗證');uploads[cid]={...j,policy:JSON.parse(j.policy)};}
    let details=null;if(request.details_upload)details=await this.s.row("SELECT * FROM uploads WHERE id=? AND status='validated'",request.details_upload);
    return {...row,request,uploads,details,repository:this.env.GITHUB_REPO,tag:request.kind==='manager'?request.id:(request.artifact_tag||'translation-'+request.id)};
  }
  async publicationResult(id,payload,nonce) {
    const row=await this.s.row('SELECT * FROM publications WHERE id=?',id);requireThat(row && row.nonce===nonce,'發布回報工作不符',409);
    if(row.status==='published') {requireThat(row.result && canonical(JSON.parse(row.result))===canonical(payload),'發布結果已處理',409);return {ok:true,idempotent:true};}
    requireThat(row.status==='publishing' && payload.id===id && payload.head_sha===row.head_sha && Number.isSafeInteger(payload.run_id),'發布回報狀態不符',409);
    requireThat(typeof payload.ok==='boolean','發布結果無效');
    if(!payload.ok){await this.fail(id,payload.error||'GitHub 發布失敗');return {ok:true};}
    const request=JSON.parse(row.request),user=await this.s.userById(row.uid);
    let retractable=false;
    try {
      const release=await this.gh.api('/releases/'+payload.release_id), tag=request.kind==='manager'?request.id:(request.artifact_tag||'translation-'+request.id);
      requireThat(release.tag_name===tag && release.draft===false,'GitHub 發布來源不符');retractable=true;
      const current=await this.s.catalog();
      const alreadyPublished=request.kind==='translation' && current.releases.some(r=>r.id===request.id);
      if(request.kind==='manager')this.s.authorize(user,null,true);else if(!alreadyPublished)validatePublication(current,request,user);
      const verified={};
      for(const [cid,ref] of Object.entries(request.uploads)) {
        const job=await this.s.row("SELECT * FROM uploads WHERE id=? AND status='validated'",ref);requireThat(job,'來源檔案未驗證');
        const policy=JSON.parse(job.policy),name=request.kind==='manager'?'GElandManager.exe':policy.target.split('/').at(-1);
        const asset=release.assets.find(a=>a.name===name), expected=`https://github.com/${this.env.GITHUB_REPO}/releases/download/${tag}/${name}`;
        requireThat(asset && asset.size===job.size && new URL(asset.browser_download_url).href===new URL(expected).href && asset.digest==='sha256:'+job.sha256,'正式檔案雜湊、大小或來源不符');
        verified[cid]={job,url:asset.browser_download_url};
      }
      let detailsUrl=null;
      if(request.details_upload) {
        const job=await this.s.row("SELECT * FROM uploads WHERE id=? AND status='validated'",request.details_upload),asset=release.assets.find(a=>a.name===request.id+'_本次修改明細.xlsx');
        requireThat(job && asset && asset.size===job.size && asset.digest==='sha256:'+job.sha256,'正式修改明細不符');detailsUrl=asset.browser_download_url;
      }
      await this.s.mutate(row.uid,'release.publish',{id:request.id,run_id:payload.run_id,github_release_id:release.id},async cat=>{
        if(request.kind==='manager') {const v=verified.manager;if(cat.manager_update?.version===request.version && cat.manager_update?.sha256===v.job.sha256)return {noChange:true};cat.manager_update={version:request.version,sha256:v.job.sha256,size:v.job.size,url:v.url};return;}
        const prior=cat.releases.find(r=>r.id===request.id);
        if(prior) {
          requireThat(prior.author_id===row.uid && Object.entries(verified).every(([cid,{job,url}])=>cat.versions.some(v=>v.id===prior.components[cid] && v.sha256===job.sha256 && v.url===url)),'既有發布與回報不符',409);
          return {noChange:true};
        }
        // Recheck inherited compatibility against the latest catalog inside the CAS retry.
        const currentUser=await this.s.userById(row.uid);
        const components=validatePublication(cat,request,currentUser),author=currentUser.nickname||(currentUser.admin?'GEland':currentUser.grant.name);
        for(const [cid,{job,url}] of Object.entries(verified)) {
          const vid=request.id+'.'+cid+(request.artifact_tag?'.'+row.id:'');
          cat.policies||={};cat.policies[job.policy_sha256]=JSON.parse(job.policy);
          cat.versions.push({id:vid,component:cid,version:request.id,author_id:user.uid,author,sha256:job.sha256,size:job.size,url,validation_policy_id:job.policy_sha256,game_builds:request.game_builds,compatibility:request.compatibility,published_at:now(),notes:request.notes,withdrawn:false});components[cid]=vid;
        }
        cat.releases.push({id:request.id,author_id:user.uid,author,components,notes:request.notes,published_at:now(),withdrawn:false,pending:false,details:detailsUrl});
      });
      await this.s.q("UPDATE publications SET status='published',github_release_id=?,result=?,error=NULL WHERE id=?",release.id,JSON.stringify(payload),id).run();
    } catch(e) {if(retractable)await this.gh.hide(payload.release_id);await this.fail(id,e instanceof ApiError?e.message:'發布驗證失敗');throw e;}
    return {ok:true};
  }
  async pendingAction(user,rid,action) {
    const row=await this.s.row('SELECT * FROM publications WHERE release_id=?',rid);requireThat(row && row.status!=='published','待處理版本不存在',404);
    if(action==='approve') {
      this.s.authorize(user,null,true);requireThat(row.status==='awaiting_review','此版本未在等待審核',409);
      const request=JSON.parse(row.request);request.approved_by=user.uid;
      await this.s.q("UPDATE publications SET request=?,status='validating' WHERE id=? AND status='awaiting_review'",JSON.stringify(request),row.id).run();
      await this.s.audit(user.uid,'release.approve',{id:rid}).run();await this.advance(row.id);
    } else if(action==='withdraw') {
      requireThat(user.admin || row.uid===user.uid && user.grant.withdraw,'無權撤回版本',403);
      await this.s.q("UPDATE publications SET status='withdrawn' WHERE id=? AND status!='published'",row.id).run();await this.s.audit(user.uid,'publication.withdraw',{id:rid}).run();
    } else throw new ApiError('驗證中或尚未發布的版本不支援此操作',409);
    return {ok:true};
  }
}
