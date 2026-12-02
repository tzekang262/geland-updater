/** Retain 50 release records per immutable publisher; retain shared component assets. */
export function retainReleases(cat, limit=50) {
  cat.recommended=null; // Kept null only for older client schema compatibility.
  const authors=new Map();
  for(const release of cat.releases) {
    const key=release.author_id||release.author;
    if(!authors.has(key))authors.set(key,[]);
    authors.get(key).push(release);
  }
  const removed=new Set();
  for(const releases of authors.values()) {
    releases.sort((a,b)=>(b.published_at||0)-(a.published_at||0)||b.id.localeCompare(a.id));
    for(const release of releases.slice(limit))removed.add(release.id);
  }
  if(!removed.size)return;
  const candidateVersions=new Set(cat.releases.filter(r=>removed.has(r.id)).flatMap(r=>Object.values(r.components)));
  cat.releases=cat.releases.filter(r=>!removed.has(r.id));
  const needed=new Set(cat.releases.flatMap(r=>Object.values(r.components)));
  cat.versions=cat.versions.filter(v=>!candidateVersions.has(v.id)||needed.has(v.id));
}
