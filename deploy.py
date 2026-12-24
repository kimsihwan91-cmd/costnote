#!/usr/bin/env python3
"""Deploy work/costnote-web static PWA to Vercel project `costnote` (Production).
Env: VERCEL_TOKEN (from vault, temporary). No build step, ₩0.
"""
import hashlib, json, os, sys, time, urllib.error, urllib.request
from pathlib import Path

ROOT = Path('/workspace/work/costnote-web')
PROJECT = os.environ.get('COSTNOTE_PROJECT', 'costnote')
TOKEN = os.environ.get('VERCEL_TOKEN', '')
EXCLUDE_PREFIXES = ('.git/', '__pycache__/', '.vercel/', 'node_modules/', '_tmp/')
EXCLUDE_FILES = {'.DS_Store', '.gitignore', 'README.md', '_icon_preview.png', '_icon_font_cmp.png'}


def api(method, path, body=None, raw=False, extra_headers=None):
    headers = {"Authorization": f"Bearer {TOKEN}"}
    if extra_headers:
        headers.update(extra_headers)
    data = None
    if body is not None:
        if raw:
            data = body
        else:
            data = json.dumps(body).encode('utf-8')
            headers.setdefault('Content-Type', 'application/json')
    req = urllib.request.Request(f"https://api.vercel.com{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            txt = resp.read().decode('utf-8')
            try:
                return resp.status, (json.loads(txt) if txt else {})
            except Exception:
                return resp.status, txt
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('utf-8', errors='replace')


def main():
    if not TOKEN:
        sys.exit('VERCEL_TOKEN is not set')

    # 1. ensure project
    st, res = api('GET', f'/v9/projects/{PROJECT}')
    if st == 404:
        st, res = api('POST', '/v10/projects', {'name': PROJECT, 'framework': None})
        print('created project:', st, (res.get('name') if isinstance(res, dict) else res))
        if st not in (200, 201):
            sys.exit(f'create project failed: {st} {res}')
    elif st == 200:
        print('project exists:', res.get('name'), res.get('id'))
    else:
        sys.exit(f'project lookup failed: {st} {res}')
    proj_id = res.get('id')
    print('project id:', proj_id)

    # 2. collect files
    files = []
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if any(rel.startswith(x) or f'/{x}' in rel for x in EXCLUDE_PREFIXES):
            continue
        if p.name in EXCLUDE_FILES:
            continue
        raw = p.read_bytes()
        files.append((rel, raw, hashlib.sha1(raw).hexdigest(), len(raw)))
    print(f'uploading {len(files)} files:', [f[0] for f in files])

    for rel, raw, sha, size in files:
        st, r = api('POST', '/v2/files', raw, raw=True,
                    extra_headers={'x-vercel-digest': sha, 'Content-Type': 'application/octet-stream'})
        if st not in (200, 201) and st != 409:
            sys.exit(f'upload failed {rel}: {st} {r}')

    # 3. create production deployment
    payload = {
        'name': PROJECT,
        'target': 'production',
        'files': [{'file': rel, 'sha': sha, 'size': size} for rel, _, sha, size in files],
        'projectSettings': {'framework': None},
    }
    st, dpl = api('POST', '/v13/deployments', payload)
    if st not in (200, 201):
        sys.exit(f'deployment failed: {st} {dpl}')
    dpl_id = dpl['id']
    print(f"deployment {dpl_id} url=https://{dpl.get('url')} state={dpl.get('readyState')}")

    cur = None
    for _ in range(80):
        time.sleep(3)
        st, cur = api('GET', f'/v13/deployments/{dpl_id}')
        state = cur.get('readyState') if isinstance(cur, dict) else None
        if state in ('READY', 'ERROR', 'CANCELED'):
            print(f"final: {state} | url=https://{cur.get('url')} | alias={cur.get('alias')}")
            if state != 'READY':
                print(json.dumps(cur)[:2000])
                sys.exit(1)
            break
    else:
        sys.exit('timed out waiting for deployment')

    # 4. alias / domain info
    st, proj = api('GET', f'/v9/projects/{PROJECT}')
    if st == 200 and isinstance(proj, dict):
        print('project alias:')
        for a in (proj.get('alias') or []):
            print('  alias:', a)
        print('targets:', json.dumps(proj.get('targets', {}))[:400])
    st, doms = api('GET', f'/v9/projects/{PROJECT}/domains')
    if st == 200 and isinstance(doms, dict):
        for d in doms.get('domains', []):
            print('domain:', d.get('name'), '| verified:', d.get('verified'))
    print('DEPLOYMENT_ID=' + dpl_id)


if __name__ == '__main__':
    main()
