"""Build mas/thermal_r1/catalogue.json from the active portable materials package (V2.2) and the
SIRADOS position titles of the source register (v2r14 materials_v2.json, same 631 permanent IDs).
Values come only from the rules in thermal_r1/rules.py.
Usage: python -I build_catalogue.py <records.json of the package> <materials_v2.json> <thermal_r1 dir>"""
import hashlib, json, re, sys
from pathlib import Path

records_path, register_path, out_dir = map(Path, sys.argv[1:4])
sys.path.insert(0, str(out_dir.parent))
from thermal_r1 import rules  # noqa: E402

package_raw = records_path.read_bytes()
package = json.loads(package_raw)['records']
register = {r['permanent_id']: r for r in json.loads(register_path.read_bytes())['records']}


def title_of(r):
    t = [x for x in r['provenance'].get('thickness_source', {}).get('sirados_statements', []) if x.startswith('title:')]
    return t[0][7:].strip() if t else ''


entries = {}
for record in sorted(package, key=lambda r: r['permanent_id']):
    view = rules.view_from_portable_record(record)
    source = register.get(record['permanent_id'])
    if source is not None:
        view['title'] = title_of(source)
        legacy = source['provenance'].get('legacy_v1') or {}
        for use in legacy.get('Uses', []) or []:
            literal = (use.get('source_use_conditions') or {}).get('Source_WLG_literal')
            if literal:
                view['wlg_literals'].append(literal)
        if not view['facts']:
            view['facts'] = ((legacy.get('profile') or {}).get('source_SOC') or {}).get('facts') or []
    entry = rules.resolve(view)
    entry['sirados_title'] = view['title']
    entry['nominal_thickness_mm'] = ((record['data']['profile']['physical'].get('qualified_facts', {})
                                      .get('values', {}).get('nominal_thickness') or {}).get('value'))
    entries[record['permanent_id']] = entry

catalogue = {
    'schema_version': 'mas-thermal-catalogue/1.0',
    'rules_version': rules.RULES_VERSION,
    'value_policy': 'original_first_else_supplemented_conservative_end',
    'source_package': {'package_id': 'MAS_Materials_V2_2', 'package_version': '2.2',
                       'records_sha256': hashlib.sha256(package_raw).hexdigest(), 'record_count': len(package)},
    'title_register': 'SIRADOS position titles of the v2r14 source register (same permanent IDs, values unchanged in V2.2)',
    'entries': entries,
}
raw = (json.dumps(catalogue, ensure_ascii=True, indent=1, sort_keys=True) + '\n').encode('utf-8')
(out_dir / 'catalogue.json').write_bytes(raw)
counts = {}
for e in entries.values():
    counts[e['status']] = counts.get(e['status'], 0) + 1
print('catalogue', len(entries), counts, hashlib.sha256(raw).hexdigest(), len(raw))
