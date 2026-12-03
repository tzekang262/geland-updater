import {ApiError,requireThat} from './security.js';
import {installer} from './installer-release.js';

const hosts=new Set(['github.com','release-assets.githubusercontent.com','objects.githubusercontent.com','github-releases.githubusercontent.com']);
export async function downloadInstaller(request,ctx={},fetcher=fetch,release=installer,cache=globalThis.caches?.default) {
  requireThat(['GET','HEAD'].includes(request.method),'方法不允許',405);
  requireThat(release.size>0 && /^[a-f0-9]{64}$/.test(release.sha256),'安裝檔尚未發布',503);
  const name=`GElandManager-Setup-${release.version}.exe`;
  const headers={'Content-Type':'application/octet-stream','Content-Disposition':`attachment; filename="${name}"`,'Content-Length':String(release.size),'X-Content-SHA256':release.sha256,'X-Content-Type-Options':'nosniff','Cache-Control':'public, max-age=3600','ETag':`"${release.sha256}"`,'Accept-Ranges':'none'};
  if(request.method==='HEAD')return new Response(null,{headers});
  const key=new Request(new URL('/_installer-cache/'+release.sha256,request.url));
  const cached=await cache?.match(key);
  if(cached)return cached;
  let url=`https://github.com/tzekang262/geland-updater/releases/download/manager-${release.version}/${name}`;
  let upstream;
  for(let hop=0;hop<5;hop++) {
    const parsed=new URL(url);
    requireThat(parsed.protocol==='https:' && hosts.has(parsed.hostname) && !parsed.username && !parsed.password,'下載來源不允許',502);
    upstream=await fetcher(url,{redirect:'manual',headers:{'User-Agent':'GEland-Manager-Download','Accept':'application/octet-stream'}});
    if([301,302,303,307,308].includes(upstream.status)) {
      const location=upstream.headers.get('location');requireThat(location,'下載來源暫時無法使用',502);
      await upstream.body?.cancel();url=new URL(location,url).href;continue;
    }
    break;
  }
  if(!upstream || upstream.status!==200)throw new ApiError('下載服務暫時無法連線，請稍後再試',503);
  requireThat(Number(upstream.headers.get('content-length'))===release.size && !/text\/html/i.test(upstream.headers.get('content-type')||''),'下載檔案不完整，請稍後再試',502);
  const result=new Response(upstream.body,{headers});
  if(cache)ctx.waitUntil?.(cache.put(key,result.clone()).catch(()=>{}));
  return result;
}
