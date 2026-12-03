"""Explicit component selection and read-only local installation display."""
from pathlib import PurePosixPath
from .core import require, file_hash

def choose_file(catalog, choices, cid, vid):
    require(cid in catalog['components'],'未授權元件')
    require(catalog['components'][cid].get('publish_enabled',True),'此元件尚未提供')
    version=next((v for v in catalog['versions'] if v['id']==vid),None)
    require(version and version['component']==cid and not version.get('withdrawn'),'檔案版本已下架或元件不符')
    name=PurePosixPath(catalog['components'][cid]['target']).name.casefold()
    for other in choices:
        require(other==cid or PurePosixPath(catalog['components'][other]['target']).name.casefold()!=name,'相同檔名只能選擇一個版本')
    previous=choices.get(cid);choices[cid]=vid
    return previous

def release_installation(release, installed):
    entries=release.get('components',{})
    matches=sum(installed.get(cid)==vid for cid,vid in entries.items())
    return '● 目前已安裝' if entries and matches==len(entries) else '◐ 部分已安裝' if matches else ''

def local_installation(installer):
    state=installer.state();result={'build':installer.build,'components':{},'hashes':{},'unknown_components':[]}
    build=next(b for b in installer.catalog['game_builds'] if b['id']==installer.build)
    for cid in installer.catalog['components']:
        path=installer.target(cid)
        if not path.is_file():continue
        digest=file_hash(path)
        candidates=[v for v in installer.catalog['versions'] if v['component']==cid and not v.get('withdrawn') and installer.build in v['game_builds'] and v['sha256']==digest]
        preferred=next((v for v in candidates if v['id']==state.get('components',{}).get(cid)),None)
        version=preferred or (candidates[0] if len(candidates)==1 and not state.get('components',{}).get(cid) else None)
        if version:result['components'][cid]=version['id'];result['hashes'][cid]=digest
        elif digest!=build.get('originals',{}).get(cid):result['unknown_components'].append(cid)
    return result
