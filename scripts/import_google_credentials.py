"""Import downloaded Google Web OAuth credentials without displaying their values."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

CALLBACK = 'https://geland-updater-api.tzekang262.workers.dev/auth/callback/google'


def parse_google_credentials(document):
    web = document.get('web')
    if not isinstance(web, dict):
        raise ValueError('請建立「網頁應用程式」OAuth 用戶端，不能使用桌面應用程式憑證。')
    client = web.get('client_id', '')
    secret = web.get('client_secret', '')
    if not isinstance(client, str) or not client.endswith('.apps.googleusercontent.com'):
        raise ValueError('Google Client ID 格式無效。')
    if not isinstance(secret, str) or not secret.strip():
        raise ValueError('Google Client Secret 為空白。')
    if CALLBACK not in web.get('redirect_uris', []):
        raise ValueError('Google 用戶端缺少正式回呼網址：' + CALLBACK)
    return {'GOOGLE_CLIENT_ID': client, 'GOOGLE_CLIENT_SECRET': secret}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--wrangler-js', type=Path)
    args = parser.parse_args()
    try:
        values = parse_google_credentials(json.loads(args.file.read_text('utf-8-sig')))
    except (ValueError, OSError):
        # Never print raw JSON decoder errors or input fragments containing secrets.
        raise SystemExit('Google 憑證格式或回呼網址不符；請確認下載的是已設定正式回呼的網頁應用程式 JSON。')
    root = Path(__file__).resolve().parent.parent
    target = root / 'runtime/production/google-input.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(values, indent=2) + '\n', encoding='utf-8')
    print('Google credentials imported locally; values were not printed.')
    if args.wrangler_js:
        subprocess.run([sys.executable, str(root/'scripts/configure_worker_secrets.py'), '--input', str(target), '--wrangler-js', str(args.wrangler_js)], check=True)


if __name__ == '__main__':
    main()
