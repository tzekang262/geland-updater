"""Defaults for the ordinary single-component release workflow."""
from datetime import datetime
import re
from .core import detect_build


def publication_defaults(cat,user,path='',imported_version=None):
    releases=[r for r in cat.get('releases',[]) if not r.get('withdrawn')]
    base=next((r for r in releases if r['id']==cat.get('recommended')),releases[-1] if releases else None)
    versions=[v for v in cat.get('versions',[]) if base and v['id'] in base['components'].values()]
    builds=set.intersection(*(set(v['game_builds']) for v in versions)) if versions else {b['id'] for b in cat.get('game_builds',[])}
    if path:
        try: builds &= {detect_build(path,cat)}
        except Exception: builds=set()
    group={v['compatibility'] for v in versions}
    compatibility=next(iter(group)) if len(group)==1 else 'GEland-'+next(iter(builds)) if len(builds)==1 else ''
    today=datetime.now().strftime('%Y%m%d')
    prefix=today+'GEland' if user.get('admin') else today+'author'
    numbers=[int(r['id'][len(prefix):]) for r in cat.get('releases',[]) if re.fullmatch(re.escape(prefix)+r'\d+',r['id'])]
    return {'id':imported_version or prefix+str(max(numbers,default=0)+1),'base':base['id'] if base else '', 'game_builds':','.join(sorted(builds)), 'compatibility':compatibility}
