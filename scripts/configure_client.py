import argparse
import base64
import json
import os
from pathlib import Path
from urllib.parse import urlsplit


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--api'); p.add_argument('--public-key'); p.add_argument('--from-env', action='store_true')
    args = p.parse_args()
    api = os.environ.get('GELAND_API', '') if args.from_env else args.api
    key = os.environ.get('GELAND_PUBLIC_KEY', '') if args.from_env else args.public_key
    if args.from_env and not api and not key:
        print('No deployment variables: building an unconfigured development EXE.'); return
    if not api or not key:
        raise SystemExit('Both API URL and public key are required')
    u = urlsplit(api)
    if u.scheme != 'https' or not u.hostname or u.username or u.password or u.path not in ('', '/') or len(base64.b64decode(key, validate=True)) != 32:
        raise SystemExit('Invalid HTTPS API URL or Ed25519 public key')
    Path('client-config.json').write_text(json.dumps({'api': api.rstrip('/'), 'public_key': key, 'download_hosts': [u.hostname, 'github.com', 'release-assets.githubusercontent.com']}, indent=2) + '\n', encoding='utf-8')
    print('Pinned public deployment configuration written; no secrets stored.')


if __name__ == '__main__': main()
