"""Defaults for the ordinary single-component release workflow."""
from datetime import datetime
import re
from .core import detect_build


def publication_defaults(cat,user,path='',imported_version=None,reserved_ids=()):
    releases=[r for r in cat.get('releases',[]) if not r.get('withdrawn')]
    detected = None
    if path:
        try: detected = detect_build(path,cat)
        except Exception: releases=[]
    if detected:
        versions_by_id={v['id']:v for v in cat.get('versions',[]) if not v.get('withdrawn')}
        releases=[r for r in releases if r['components'] and all(
            vid in versions_by_id and detected in versions_by_id[vid]['game_builds']
            for vid in r['components'].values()) and len({versions_by_id[vid]['compatibility']
            for vid in r['components'].values()})==1]
    base=max(releases,key=lambda r:(r.get('published_at',0),r['id'])) if releases else None
    versions=[v for v in cat.get('versions',[]) if base and v['id'] in base['components'].values()]
    builds=set.intersection(*(set(v['game_builds']) for v in versions)) if versions else {b['id'] for b in cat.get('game_builds',[])}
    if path:
        try: builds &= {detected} if detected else set()
        except Exception: builds=set()
    group={v['compatibility'] for v in versions}
    compatibility=next(iter(group)) if len(group)==1 else 'GEland-'+next(iter(builds)) if len(builds)==1 else ''
    today=datetime.now().strftime('%Y%m%d')
    prefix=today+'GEland' if user.get('admin') else today+'author'
    ids={r['id'] for r in cat.get('releases',[])}|set(reserved_ids)
    numbers=[int(rid[len(prefix):]) for rid in ids if re.fullmatch(re.escape(prefix)+r'\d+',rid)]
    return {'id':imported_version or prefix+str(max(numbers,default=0)+1),'base':base['id'] if base else '', 'game_builds':','.join(sorted(builds)), 'compatibility':compatibility}
