"""Trusted Actions validator/publisher. No uploaded code is executed.

Worker requests are HMAC-authenticated and bound to a single job, policy digest,
repository, commit and asset. GitHub credentials never cross into the desktop.
"""
from __future__ import annotations
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import struct
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from geland.core import canonical, sha256, require, validate_ipf, inspect_zip, MAX_FILE


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        host = urllib.parse.urlsplit(newurl)
        require(host.scheme == 'https' and host.hostname in ('api.github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'), 'Unexpected GitHub redirect')
        result = super().redirect_request(request, fp, code, message, headers, newurl)
        if host.hostname != urllib.parse.urlsplit(request.full_url).hostname:
            result.remove_header('Authorization')
        return result


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError('Internal API redirects are forbidden')


def validate_xlsx(data):
    files = inspect_zip(data)
    require('[Content_Types].xml' in files and 'xl/workbook.xml' in files, 'XLSX workbook is missing')
    require(not any(n.lower().endswith(('vbaproject.bin', '.exe', '.dll', '.ps1')) for n in files), 'Executable workbook content is forbidden')
    workbook = files['xl/workbook.xml']
    require(re.search(rb'<!\s*(DOCTYPE|ENTITY)\b', workbook, re.I) is None, 'Workbook external entities are forbidden')
    root = ET.fromstring(workbook)
    require(root.tag.rsplit('}', 1)[-1] == 'workbook', 'Invalid workbook XML')
    sheets = [e for e in root.iter() if e.tag.rsplit('}', 1)[-1] == 'sheet']
    require(sheets and all(e.get('name') for e in sheets), 'Workbook has no named sheets')
    return {'sheets': len(sheets)}


def validate_exe(data):
    require(len(data) > 64 and data[:2] == b'MZ', 'Not a Windows executable')
    offset = struct.unpack_from('<I', data, 60)[0]
    require(64 <= offset <= len(data) - 6 and data[offset:offset + 4] == b'PE\0\0', 'Invalid PE header')
    require(struct.unpack_from('<H', data, offset + 4)[0] == 0x8664, 'Manager must be Windows x64')
    return {'pe_machine': 'x64'}


def verify_download(data, job):
    require(len(data) == job['size'] and sha256(data) == job['sha256'], 'Asset hash or size mismatch')
    return data


def make_bundle(output, version, dictionary, details):
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,59}', version), 'Invalid bundle version')
    validate_xlsx(details)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('dictionary.ipf', dictionary)
        z.writestr('dictionary_' + version + '.ipf', dictionary)
        z.writestr(version + '_本次修改明細.xlsx', details)


class Pipeline:
    def __init__(self, base, secret, repository, token, run_id, head):
        parsed = urllib.parse.urlsplit(base)
        require(parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password and parsed.path in ('', '/'), 'Invalid internal API origin')
        require(len(secret) >= 32 and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository), 'Missing pipeline authorization')
        self.base, self.secret, self.repository, self.token, self.run_id, self.head = base.rstrip('/'), secret, repository, token, int(run_id), head

    def internal(self, path, payload=None, nonce=None):
        method = 'GET' if payload is None else 'POST'
        body = b'' if payload is None else canonical(payload)
        nonce, timestamp = nonce or secrets.token_urlsafe(32), str(int(time.time()))
        message = '\n'.join((method, path, timestamp, nonce, sha256(body)))
        signature = hmac.new(self.secret.encode(), message.encode(), hashlib.sha256).hexdigest()
        request = urllib.request.Request(self.base + path, method=method, data=body if payload is not None else None, headers={'User-Agent': 'GEland-Actions/0.2.0', 'Content-Type': 'application/json', 'X-Geland-Time': timestamp, 'X-Geland-Nonce': nonce, 'X-Geland-Signature': signature})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as r:
            return json.loads(r.read(1024 * 1024))

    def github(self, path, method='GET', payload=None):
        request = urllib.request.Request('https://api.github.com/repos/' + self.repository + path, method=method, data=canonical(payload) if payload is not None else None, headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json', 'User-Agent': 'GEland-Actions'})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as r:
            return json.load(r) if r.status != 204 else None

    def download(self, job):
        require(isinstance(job['asset_id'], int) and 0 < job['size'] <= MAX_FILE, 'Invalid staged asset')
        request = urllib.request.Request('https://api.github.com/repos/' + self.repository + '/releases/assets/' + str(job['asset_id']), headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/octet-stream', 'User-Agent': 'GEland-Actions'})
        try:
            with urllib.request.build_opener(Redirect()).open(request, timeout=90) as r:
                return verify_download(r.read(job['size'] + 1), job)
        except urllib.error.HTTPError as exc:
            message='GitHub asset download failed ('+str(exc.code)+')'
            if 'application/json' in exc.headers.get('Content-Type',''):
                try:message+=': '+str(json.loads(exc.read(4096)).get('message',''))[:200]
                except (ValueError,UnicodeError):pass
            raise ValueError(message) from None

    def complete(self, kind, spec, result):
        payload = {'id': spec['id'], 'run_id': self.run_id, 'head_sha': self.head, **result}
        if kind == 'uploads':
            payload['policy_sha256'] = spec['policy_sha256']
        for attempt in range(4):
            try:
                return self.internal('/internal/' + kind + '/' + spec['id'] + '/complete', payload, spec['nonce'])
            except (urllib.error.URLError, TimeoutError) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code < 500 and exc.code != 429:
                    raise
                if attempt == 3:
                    raise
                time.sleep(2 ** attempt)

    def validate(self, job_id):
        spec = self.internal('/internal/uploads/' + job_id)
        require(spec['repository'] == self.repository and spec['head_sha'] == self.head, 'Validation repository or commit mismatch')
        try:
            require(sha256(canonical(spec['policy'])) == spec['policy_sha256'], 'Resource policy digest mismatch')
            data = self.download(spec)
            if spec['kind'] == 'ipf':
                report = {'resources': len(validate_ipf(data, spec['policy']))}
            elif spec['kind'] == 'xlsx':
                report = validate_xlsx(data)
            elif spec['kind'] == 'exe':
                require(spec['component'] == 'manager', 'Executable is not a manager update')
                report = validate_exe(data)
            else:
                raise ValueError('Unknown artifact type')
        except Exception as exc:
            self.complete('uploads', spec, {'ok': False, 'error': type(exc).__name__ + ': asset validation failed'})
            raise
        self.complete('uploads', spec, {'ok': True, 'sha256': spec['sha256'], 'size': len(data), 'asset_id': spec['asset_id'], 'report': report})
        print('Validated asset:', spec['component'], spec['kind'], spec['sha256'])

    def release_for(self, spec):
        # Drafts are private staging; published tags are immutable and only reused
        # if every file digest matches the current verified publication.
        for page in range(1, 11):
            releases = self.github('/releases?per_page=100&page=' + str(page))
            for r in releases:
                if r['tag_name'] == spec['tag']:
                    return r
            if len(releases) < 100:
                break
        request = spec['request']
        return self.github('/releases', 'POST', {'tag_name': spec['tag'], 'target_commitish': self.head, 'name': 'GEland ' + request['id'], 'body': request.get('notes', ''), 'draft': True, 'prerelease': request['kind'] == 'manager' and 'preview' in request.get('version', '')})

    def upload_asset(self, release, name, data):
        existing = next((a for a in release.get('assets', []) if a['name'] == name), None)
        if existing:
            require(existing['size'] == len(data) and existing.get('digest') == 'sha256:' + sha256(data), 'Existing release asset differs; refusing to overwrite')
            return existing
        require(release['draft'], 'Published release cannot be altered')
        url = 'https://uploads.github.com/repos/' + self.repository + '/releases/' + str(release['id']) + '/assets?name=' + urllib.parse.quote(name, safe='')
        request = urllib.request.Request(url, method='POST', data=data, headers={'Authorization': 'Bearer ' + self.token, 'Content-Type': 'application/octet-stream', 'User-Agent': 'GEland-Actions'})
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=120) as r:
            asset = json.load(r)
        require(asset['size'] == len(data) and asset.get('digest') == 'sha256:' + sha256(data), 'GitHub published asset digest mismatch')
        return asset

    def publish(self, job_id):
        spec = self.internal('/internal/publications/' + job_id)
        require(spec['repository'] == self.repository and spec['head_sha'] == self.head, 'Publication repository or commit mismatch')
        try:
            files, dictionary, details = {}, None, None
            for cid, job in spec['uploads'].items():
                require(job['uid'] == spec['uid'], 'Artifact publisher mismatch')
                data = self.download(job)
                if spec['request']['kind'] == 'manager':
                    validate_exe(data); name = 'GElandManager.exe'
                else:
                    require(sha256(canonical(job['policy'])) == job['policy_sha256'], 'Published resource policy mismatch')
                    validate_ipf(data, job['policy']); name = job['policy']['target'].split('/')[-1]
                require(re.fullmatch(r'[A-Za-z0-9_-]+\.(ipf|exe)', name), 'Output filename is not authorized')
                files[name] = data
                if cid == 'text':
                    dictionary = data
            if spec.get('details'):
                details = self.download(spec['details']); validate_xlsx(details)
                files[spec['request']['id'] + '_本次修改明細.xlsx'] = details
            if dictionary is not None and details is not None:
                version = spec['request']['id']
                files['dictionary_' + version + '.ipf'] = dictionary
                with tempfile.TemporaryDirectory() as home:
                    path = Path(home) / 'bundle.zip'; make_bundle(path, version, dictionary, details)
                    files[version + '.zip'] = path.read_bytes()
            release = self.release_for(spec)
            for name, data in files.items():
                self.upload_asset(release, name, data)
            if release['draft']:
                release = self.github('/releases/' + str(release['id']), 'PATCH', {'draft': False})
        except Exception as exc:
            self.complete('publications', spec, {'ok': False, 'error': type(exc).__name__ + ': publication failed'})
            raise
        self.complete('publications', spec, {'ok': True, 'release_id': release['id']})
        print('Published verified release:', spec['request']['id'])


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('mode', choices=['validate', 'publish']); args = parser.parse_args()
    job = os.environ['JOB_ID']; require(re.fullmatch(r'[a-f0-9-]{36}', job), 'Invalid job ID')
    pipeline = Pipeline(os.environ['GELAND_API'], os.environ['VALIDATION_SECRET'], os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_TOKEN'], os.environ['GITHUB_RUN_ID'], os.environ['GITHUB_SHA'])
    getattr(pipeline, args.mode)(job)


if __name__ == '__main__': main()
