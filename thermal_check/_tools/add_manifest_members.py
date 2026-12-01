"""Register (or refresh) the files of payload/mas/thermal_r1 as release manifest members, so the
installer copies them. Rows of other files are not touched. Run BEFORE repin.py; repin then re-pins
the manifest itself everywhere it is pinned (SETUP.json and others).
Usage: python -I add_manifest_members.py <Setup_opt folder>"""
import hashlib, json, sys
from pathlib import Path

SETUP = Path(sys.argv[1])
PAYLOAD = SETUP / 'payload'
MANIFEST = PAYLOAD / 'standalone_r1' / 'release_artifact_manifest.json'
PREFIX = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/'
PACKAGE = 'mas/thermal_r1'

doc = json.loads(MANIFEST.read_bytes())
rows = doc['members']
files = sorted(p for p in (PAYLOAD / PACKAGE).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.py', '.json'))
wanted = {}
for path in files:
    rel = path.relative_to(PAYLOAD).as_posix()
    raw = path.read_bytes()
    wanted[rel] = {'bytes': len(raw), 'logical_relative_path': PREFIX + rel, 'relative_path': rel, 'sha256': hashlib.sha256(raw).hexdigest()}
kept = [r for r in rows if not r['relative_path'].startswith(PACKAGE + '/') or r['relative_path'] in wanted]
for r in kept:
    if r['relative_path'] in wanted:
        r.update(wanted.pop(r['relative_path']))
anchor = max(i for i, r in enumerate(kept) if r['relative_path'].startswith('mas/'))
doc['members'] = kept[:anchor + 1] + [wanted[k] for k in sorted(wanted)] + kept[anchor + 1:]
MANIFEST.write_bytes((json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + '\n').encode('utf-8'))
print('thermal members:', len([r for r in doc['members'] if r['relative_path'].startswith(PACKAGE + '/')]), 'of', len(doc['members']))
