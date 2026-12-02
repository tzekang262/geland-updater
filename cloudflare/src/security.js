export class ApiError extends Error {
  constructor(message, status = 400) { super(message); this.status = status; }
}
export function requireThat(value, message, status = 400) { if (!value) throw new ApiError(message, status); }
export const ID = {test:value=>typeof value==='string' && /^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$/.test(value)};
export const HASH = {test:value=>typeof value==='string' && /^[a-f0-9]{64}$/.test(value)};
export const UUID = {test:value=>typeof value==='string' && /^[a-f0-9-]{36}$/.test(value)};
export const utf8 = new TextEncoder();
export const now = () => Math.floor(Date.now() / 1000);
export function canonical(value) {
  if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
  if (value && typeof value === 'object') return '{' + Object.keys(value).sort((a,b) => {
    const x = Array.from(a, c => c.codePointAt(0)), y = Array.from(b, c => c.codePointAt(0));
    for (let i=0; i<Math.min(x.length,y.length); i++) if(x[i]!==y[i]) return x[i]-y[i];
    return x.length-y.length;
  }).map(k => JSON.stringify(k)+':'+canonical(value[k])).join(',') + '}';
  return JSON.stringify(value);
}
export function b64(bytes) { return btoa(String.fromCharCode(...new Uint8Array(bytes))); }
export function unb64(value) { return Uint8Array.from(atob(value), c=>c.charCodeAt(0)); }
export function b64url(bytes) { return b64(bytes).replace(/=/g,'').replace(/\+/g,'-').replace(/\//g,'_'); }
export function randomToken(bytes=32) { return b64url(crypto.getRandomValues(new Uint8Array(bytes))); }
export async function hash(data) { return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', typeof data==='string'?utf8.encode(data):data)), b=>b.toString(16).padStart(2,'0')).join(''); }
export function validText(s, max=20000) { return typeof s==='string' && s.length<=max && new TextDecoder().decode(utf8.encode(s))===s; }
export function safePath(name) {
  requireThat(typeof name==='string' && name && !name.includes('\\') && !name.includes(':') && !name.includes('\0') && !name.startsWith('/') && name.split('/').every(p=>p && p!=='.' && p!=='..' && !/[. ]$/.test(p)), '路徑未授權');
  return name;
}
export function httpsUrl(value) { let u; try {u=new URL(value);} catch {throw new ApiError('網址無效');} requireThat(u.protocol==='https:' && !u.username && !u.password, '網址僅允許 HTTPS'); return u; }
export function response(value,status=200) { return new Response(JSON.stringify(value), {status,headers:{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"}}); }
export async function jsonBody(request, limit=256*1024) {
  const length=Number(request.headers.get('content-length'));
  requireThat(!length || length<=limit,'請求過大',413);
  const reader=request.body?.getReader(); let size=0, chunks=[];
  if(reader) { while(true) {const {done,value}=await reader.read(); if(done) break; size+=value.byteLength; if(size>limit) {await reader.cancel();throw new ApiError('請求過大',413);} chunks.push(value);} }
  const bytes=new Uint8Array(size);let offset=0; for(const c of chunks){bytes.set(c,offset);offset+=c.length;}
  try {const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));requireThat(value && typeof value==='object' && !Array.isArray(value),'請求必須為 JSON 物件');return value;} catch(e) {if(e instanceof ApiError)throw e;throw new ApiError('JSON 格式無效');}
}
export async function hmac(secret, message) { const key=await crypto.subtle.importKey('raw',utf8.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']); return Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',key,utf8.encode(message))),b=>b.toString(16).padStart(2,'0')).join(''); }
export async function verifyInternal(request, secret, body) {
  requireThat(secret && secret.length>=32,'驗證回報尚未設定',503);
  const timestamp=request.headers.get('x-geland-time')||'', nonce=request.headers.get('x-geland-nonce')||'', signature=request.headers.get('x-geland-signature')||'';
  requireThat(/^\d{10}$/.test(timestamp) && Math.abs(now()-Number(timestamp))<=300 && /^[A-Za-z0-9_-]{20,100}$/.test(nonce) && HASH.test(signature),'驗證回報憑證無效',401);
  const path=new URL(request.url).pathname;
  const message=[request.method,path,timestamp,nonce,await hash(body)].join('\n');
  const key=await crypto.subtle.importKey('raw',utf8.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['verify']);
  const signatureBytes=Uint8Array.from(signature.match(/../g),x=>parseInt(x,16));
  requireThat(await crypto.subtle.verify('HMAC',key,signatureBytes,utf8.encode(message)),'驗證回報簽章不符',401);
  return nonce;
}
export async function signedCatalog(catalog, secret) {
  requireThat(secret,'版本簽章尚未設定',503);
  const payload={...catalog,issued_at:now(),expires_at:now()+3600};
  const key=await crypto.subtle.importKey('pkcs8',unb64(secret),{name:'Ed25519'},false,['sign']);
  return {payload,signature:b64(await crypto.subtle.sign('Ed25519',key,utf8.encode(canonical(payload))))};
}
