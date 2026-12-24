import registry from '../../component-registry.json' with {type:'json'};
import {ID,HASH,requireThat,canonical,validText,safePath,httpsUrl} from './security.js';

export const initialCatalog = () => ({schema:1,sequence:1,components:structuredClone(registry),policies:{},game_builds:[],versions:[],releases:[],recommended:null,tools:[{id:'market',name:'GEland 市場物品查詢',icon:'⚜',description:'查詢物品中文、英文與歷史譯名',type:'web',url:'https://tzekang262.github.io/geland-market/',version:'',notes:'',order:0,active:true}]});
export function checkCatalog(cat) {
  requireThat(cat.schema===1 && Number.isSafeInteger(cat.sequence),'版本清單格式無效');
  requireThat(cat.components && Object.keys(cat.components).length>0,'元件清單為空');
  const targets=new Set();
  for(const [cid,c] of Object.entries(cat.components)) {
    requireThat(ID.test(cid) && validText(c.name,100),'元件名稱或 ID 無效');safePath(c.target);
    const parts=c.target.split('/');
    requireThat(parts.length===2 && parts[0]==='ge' && /^[A-Za-z0-9_-]+\.ipf$/.test(parts[1]),'元件目標路徑未授權');
    requireThat(!/^(?:(?:ies|font|shared|xml)\d*|dictionary(?:\d+|_\d{8}GEland\d+))\.ipf$/i.test(parts[1]),'禁止覆寫原廠語系、原文字典或日期備存元件');
    requireThat(['dictionary.ipf','ui00041.ipf'].includes(parts[1]) || c.admin_approved===true,'新增元件需要管理者核准');
    requireThat(!targets.has(c.target.toLowerCase()),'元件目標路徑重複');targets.add(c.target.toLowerCase());
    requireThat(typeof(c.publish_enabled??true)==='boolean','元件發布狀態無效');
  }
  const versionIds=new Set(), releaseIds=new Set(), builds=new Set();
  for(const b of cat.game_builds) {
    requireThat(ID.test(b.id) && !builds.has(b.id) && ['ge.exe','release/ge.exe'].includes(b.exe_path) && HASH.test(b.exe_sha256),'遊戲指紋無效');builds.add(b.id);
    requireThat(b.originals && Object.entries(b.originals).every(([cid,h])=>cat.components[cid] && HASH.test(h)),'原廠雜湊無效');
    for(const [path,h] of Object.entries(b.fingerprints||{})) {safePath(path);requireThat(HASH.test(h) && !targets.has(path.toLowerCase()),'遊戲補丁指紋無效');}
    for(const [cid,s] of Object.entries(b.original_sources||{})) {
      requireThat(cat.components[cid] && typeof s.restore_approved==='boolean' && ['copy', 'remove-overlay'].includes(s.mode||'copy'),'原廠來源設定無效');safePath(s.path);
      const stem=cat.components[cid].target.split('/')[1].slice(0,-4);
      requireThat(new RegExp('^ge/'+stem+'[0-9]+\\.ipf$').test(s.path),'原廠來源路徑未授權');
    }
  }
  for(const v of cat.versions) {
    requireThat(ID.test(v.id) && !versionIds.has(v.id) && cat.components[v.component] && HASH.test(v.sha256) && Number.isSafeInteger(v.size) && v.size>0 && v.size<=512*1024*1024,'元件版本無效');versionIds.add(v.id);
    requireThat(Array.isArray(v.game_builds) && (v.game_builds.length || v.compatibility==='unverified-build' || v.component==='text' && v.compatibility==='unverified-text') && v.game_builds.every(b=>builds.has(b)) && ID.test(v.compatibility),'元件相容資訊無效');
    if(v.validation_policy_id)requireThat(HASH.test(v.validation_policy_id) && cat.policies?.[v.validation_policy_id]?.target===cat.components[v.component].target,'元件資源驗證規則不存在或目標不符');
  }
  for(const r of cat.releases) {
    requireThat(ID.test(r.id) && !releaseIds.has(r.id) && validText(r.notes),'整體發布版本無效');releaseIds.add(r.id);
    requireThat(Object.entries(r.components).every(([cid,vid])=>cat.versions.some(v=>v.id===vid && v.component===cid)),'發布參照不存在的元件');
  }
  requireThat(cat.recommended===null || cat.releases.some(r=>r.id===cat.recommended && !r.withdrawn),'推薦版本不存在或已撤回');
  return cat;
}
export function checkGrant(grant, cat, invite=false) {
  requireThat(validText(grant.name,80) && grant.name.length && Number.isSafeInteger(grant.expires),'作者授權資料無效');
  requireThat(Array.isArray(grant.components) && grant.components.length>0 && grant.components.every(cid=>cat.components[cid]),'授權元件不存在');
  for(const flag of ['edit_notes','withdraw','direct_publish','revoked']) requireThat(grant[flag]===undefined || typeof grant[flag]==='boolean','授權旗標無效');
  if(invite) requireThat(Number.isSafeInteger(grant.redeem_by),'兌換期限無效');
  return grant;
}
export function configureCatalog(cat, kind, payload) {
  if(kind==='tools') {
    requireThat(Array.isArray(payload) && payload.length<=100,'工具清單無效');const ids=new Set();
    cat.tools=payload.map(t=>{httpsUrl(t.url);requireThat(ID.test(t.id) && !ids.has(t.id) && validText(t.name,100) && t.name.length && ['web','download'].includes(t.type) && Number.isSafeInteger(t.order) && typeof t.active==='boolean','工具資料無效');ids.add(t.id);return {id:t.id,name:t.name,icon:validText(t.icon||'',16)?t.icon||'':'',description:validText(t.description||'',1000)?t.description||'':'',type:t.type,url:t.url,version:t.version||'',notes:t.notes||'',order:t.order,active:t.active};});
  } else if(kind==='game_builds') {
    requireThat(Array.isArray(payload),'遊戲版本清單無效');
    for(const old of cat.game_builds) requireThat(payload.some(b=>canonical(b)===canonical(old)),'既有遊戲指紋不可變更或移除');
    cat.game_builds=payload;
  } else if(kind==='components') {
    requireThat(payload && typeof payload==='object' && !Array.isArray(payload),'元件設定無效');
    for(const [cid,old] of Object.entries(cat.components)) {
      const updated=payload[cid];requireThat(updated,'既有元件不可移除');
      requireThat(updated.target===old.target && updated.admin_approved===old.admin_approved,'既有元件安裝目標不可變更');
    }
    cat.components=payload;
  } else throw new Error('設定類型無效');
  return checkCatalog(cat);
}
export function validatePublication(cat, request, user) {
  requireThat(ID.test(request.id) && request.id.length<=60 && !cat.releases.some(r=>r.id===request.id),'發布版本無效或已存在');
  requireThat(validText(request.notes||''),'發布備註過長或無效');
  requireThat(ID.test(request.compatibility),'相容群組無效');
  requireThat(Array.isArray(request.game_builds) && request.game_builds.every(id=>cat.game_builds.some(b=>b.id===id)),'遊戲版本尚未登錄');
  requireThat(request.updates && typeof request.updates==='object' && !Array.isArray(request.updates) && Object.keys(request.updates).length,'沒有更新元件');
  for(const [cid,h] of Object.entries(request.updates)) {
    requireThat(cat.components[cid]?.publish_enabled!==false,'此元件尚未提供');
    requireThat(cat.components[cid] && HASH.test(h) && (user.admin || user.grant.components?.includes(cid)),'元件未獲授權',403);
  }
  const base=request.base?cat.releases.find(r=>r.id===request.base):null;
  requireThat(!request.base || base && !base.withdrawn,'沿用版本不存在或已撤回');
  const inherited={...(base?.components||{})};
  if(!request.game_builds.length) {
    requireThat(request.compatibility==='unverified-build' ||
      request.compatibility==='unverified-text' && Object.keys(request.updates).length===1 &&
      request.updates.text && Object.keys(inherited).every(cid=>cid==='text'),
      '未指定遊戲版本的元件設定無效');
  }
  for(const [cid,vid] of Object.entries(inherited)) {
    if(request.updates[cid]) continue;
    const v=cat.versions.find(v=>v.id===vid);
    requireThat(v && !v.withdrawn && (!request.game_builds.length || v.compatibility===request.compatibility && request.game_builds.every(b=>v.game_builds.includes(b))),'沿用元件不相容');
  }
  return inherited;
}
export function releaseAction(cat, rid, action, user, notes) {
  const r=cat.releases.find(r=>r.id===rid);requireThat(r,'版本不存在',404);
  const own=r.author_id===user.uid;
  if(action==='notes') {
    requireThat(user.admin || own && user.grant.edit_notes===true,'無權修改版本備註',403);requireThat(validText(notes),'備註無效');r.notes=notes;
    for(const v of cat.versions) if(v.version===rid && v.author_id===r.author_id) v.notes=notes;
  } else if(action==='withdraw') {
    requireThat(user.admin || own && user.grant.withdraw===true,'無權撤回版本',403);r.withdrawn=true;
    const affected=new Set();for(const v of cat.versions) if(v.version===rid && v.author_id===r.author_id){v.withdrawn=true;affected.add(v.id);}
    for(const other of cat.releases) if(Object.values(other.components).some(v=>affected.has(v)))other.withdrawn=true;
    if(cat.releases.some(x=>x.id===cat.recommended && x.withdrawn))cat.recommended=null;
  } else if(action==='delete') {
    requireThat(own && (user.admin || user.grant.withdraw===true),'只能刪除自己已下架的版本',403);
    requireThat(r.withdrawn && !r.pending,'請先將版本下架後再刪除',409);
    cat.releases=cat.releases.filter(item=>item.id!==rid);
    const referenced=new Set(cat.releases.flatMap(item=>Object.values(item.components)));
    cat.versions=cat.versions.filter(v=>v.version!==rid || v.author_id!==user.uid || referenced.has(v.id));
    if(cat.recommended===rid)cat.recommended=null;
  } else if(action==='recommend') {requireThat(false,'版本推薦功能已移除',400);}
  else throw new Error('版本操作無效');
  return checkCatalog(cat);
}
