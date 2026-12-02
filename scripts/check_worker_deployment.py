"""Read-only production smoke check; output contains no authentication tokens."""
import json
from pathlib import Path
import sys
import urllib.request
import urllib.error
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from geland.core import verify_catalog, atomic_json, require


def main():
    config=json.loads(Path('client-config.json').read_text('utf-8'));base=config['api']
    headers={'User-Agent':'GElandManager/0.2.0'}
    with urllib.request.urlopen(urllib.request.Request(base+'/health',headers=headers),timeout=30) as r:health=json.load(r)
    with urllib.request.urlopen(urllib.request.Request(base+'/catalog',headers=headers),timeout=30) as r:envelope=json.load(r)
    catalog=verify_catalog(envelope,config['public_key'])
    request=urllib.request.Request(base+'/publish',data=b'{}',headers={**headers,'Content-Type':'application/json'})
    try:
        urllib.request.urlopen(request,timeout=30)
        raise AssertionError('Unauthenticated publish was unexpectedly accepted')
    except urllib.error.HTTPError as e:
        require(e.code==401,'Unexpected unauthenticated status');unauthorized=e.code
    request=urllib.request.Request(base+'/internal/uploads/00000000-0000-0000-0000-000000000000/complete',data=b'{}',headers={**headers,'Content-Type':'application/json'})
    try:
        urllib.request.urlopen(request,timeout=30)
        raise AssertionError('Forged callback was unexpectedly accepted')
    except urllib.error.HTTPError as e:
        require(e.code==401,'Unexpected forged callback status');forged=e.code
    report={'checked_date':'2026-12-02','api':base,'health':health,'catalog_signature_verified':True,'sequence':catalog['sequence'],'unmade_map_disabled':catalog['components']['map']['publish_enabled'] is False,'unauthenticated_publish_status':unauthorized,'forged_validation_callback_status':forged,'published_translation_count':len(catalog['releases']),'real_oauth_tested':False,'real_game_install_tested':False}
    atomic_json('docs/worker-deployment-verification.json',report)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
