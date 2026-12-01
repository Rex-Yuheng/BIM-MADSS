"""Additive merge of the thermal feature into files shared with write-back. Run once on a clean tree
(it refuses when a marker already exists). Keeps each file's own line endings.
Usage: python -I merge_thermal_shared.py <V2.1 root>"""
import json, sys
from pathlib import Path
ROOT = Path(sys.argv[1])

def load(rel):
    raw = (ROOT / rel).read_bytes().decode('utf-8')
    nl = '\r\n' if raw.count('\r\n') * 2 > raw.count('\n') else '\n'
    return raw, nl

def save(rel, raw):
    (ROOT / rel).write_bytes(raw.encode('utf-8'))

def once(raw, old, new):
    assert raw.count(old) == 1, (old[:80], raw.count(old))
    return raw.replace(old, new)

MARK = 'BIM-MAS thermal U value'

# 1. Python API (port 44919)
rel = 'Setup_opt/payload/mas/material_pipeline_integration_r1/api.py'
raw, nl = load(rel)
assert MARK not in raw
old = '    install_writeback_routes(app)  # BIM-MAS optimization write-back' + nl
raw = once(raw, old, old + '    install_thermal_routes(app)  # BIM-MAS thermal U value (V2.1 experimental)' + nl)
if not raw.endswith(nl):
    raw += nl
raw += nl.join(['', '# >>> BIM-MAS thermal U value (V2.1 experimental)',
                '# Read-only routes of the experimental thermal feature; the code lives in mas/thermal_r1.',
                'def install_thermal_routes(app):',
                '    from thermal_r1.routes import install_thermal_routes as install',
                '    install(app)',
                '# <<< BIM-MAS thermal U value', ''])
save(rel, raw)

# 2. Display server routes (overview stays last)
rel = 'Setup_opt/payload/mas/new_model_display_r5/assessment-assets.json'
raw, nl = load(rel)
assert '/api/thermal/' not in raw
routes = '''    {
      "path": "/api/thermal/catalogue",
      "methods": [
        "GET",
        "HEAD"
      ],
      "upstream": {
        "hostname": "127.0.0.1",
        "port": 44919
      },
      "upstream_path": "/api/thermal/catalogue",
      "response_limit_bytes": 4194304
    },
    {
      "path": "/api/thermal/evaluate",
      "methods": [
        "POST"
      ],
      "upstream": {
        "hostname": "127.0.0.1",
        "port": 44919
      },
      "upstream_path": "/api/thermal/evaluate",
      "command_schema": "mas-thermal-command/1.0",
      "max_body_bytes": 1048576,
      "response_limit_bytes": 8388608
    },
'''.replace('\n', nl)
anchor = '    {' + nl + '      "path": "/api/assessment/report/overview",'
raw = once(raw, anchor, routes + anchor)
doc = json.loads(raw)
assert doc['api_routes'][-1]['path'] == '/api/assessment/report/overview'
save(rel, raw)

# 3. Display server closed command checks (served copy and front-end source copy)
LIMIT_JS = ("if(component&&start&&Object.prototype.hasOwnProperty.call(value??{},'thermal_limit')){const t=value.thermal_limit;"
    "if(!t||typeof t!=='object'||Array.isArray(t)||Object.keys(t).sort().join(',')!=='boundary,preset,schema_version,u_max_W_m2K'"
    "||t.schema_version!=='mas-thermal-limit/1.0'||!['geg_anlage_7','geg_anlage_1_reference','custom'].includes(t.preset)"
    "||!['exterior_air','ground','unheated_space','heated_space'].includes(t.boundary)||typeof t.u_max_W_m2K!=='string'"
    "||!/^[0-9]{1,3}(\\.[0-9]{1,12})?$/.test(t.u_max_W_m2K)||!(Number(t.u_max_W_m2K)>0))throw Error('OPTIMIZATION_THERMAL_LIMIT_INVALID');"
    "fields.push('thermal_limit');} // BIM-MAS thermal U value (V2.1)")
BODY_JS = '''// >>> BIM-MAS thermal U value (V2.1 experimental)
// Closed read-only body: components named by the browser, each with its sub-component rows.
export function thermalCommandBody(raw){
 const value=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 if(!value||typeof value!=='object'||Array.isArray(value)||value.schema_version!=='mas-thermal-command/1.0'||Object.keys(value).sort().join(',')!=='components,preset,schema_version,u_max_W_m2K')throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 if(!['geg_anlage_7','geg_anlage_1_reference','custom'].includes(value.preset)||!(value.u_max_W_m2K===null||typeof value.u_max_W_m2K==='string'&&/^[0-9]{1,3}(\\.[0-9]{1,12})?$/.test(value.u_max_W_m2K)))throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 if(!Array.isArray(value.components)||!value.components.length||value.components.length>400)throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 for(const row of value.components){
  if(!row||typeof row!=='object'||Array.isArray(row)||Object.keys(row).sort().join(',')!=='boundary,category,id,layers'||typeof row.id!=='string'||!row.id||row.id.length>200||!/^[a-z_]{1,32}$/.test(row.category??'')||!(row.boundary===null||['exterior_air','ground','unheated_space','heated_space'].includes(row.boundary))||!Array.isArray(row.layers)||!row.layers.length||row.layers.length>32)throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
  for(const layer of row.layers)if(!layer||typeof layer!=='object'||Array.isArray(layer)||Object.keys(layer).some(k=>!['canonical_slot_id','material_identity','registered_thickness_mm'].includes(k))||typeof layer.canonical_slot_id!=='string'||!layer.material_identity||typeof layer.material_identity!=='object'||Array.isArray(layer.material_identity)||!(layer.registered_thickness_mm==null||typeof layer.registered_thickness_mm==='string'))throw Error('THERMAL_CLOSED_COMMAND_REQUIRED');
 }
 return value;
}
// <<< BIM-MAS thermal U value
'''
for rel in ('Setup_opt/payload/mas/new_model_display_r5/display_server.mjs', 'frontend_v30/display_server.mjs'):
    raw, _ = load(rel)
    assert MARK not in raw
    anchor = " if(fixed)fields.push('fixed_slot_ids');"
    i = raw.index(anchor); j = raw.index('\n', i) + 1
    eol = '\r\n' if raw[j - 2] == '\r' else '\n'
    raw = raw[:j] + ' ' + LIMIT_JS + eol + raw[j:]
    marker = '// >>> BIM-MAS optimization write-back (merge_writeback.py)'
    k = raw.index(marker)
    eol = '\r\n' if raw[k + len(marker)] == '\r' else '\n'
    raw = raw[:k] + BODY_JS.replace('\n', eol) + raw[k:]
    old = "else if(route.command_schema==='mas-live-revit-writeback/1.0')command=liveWritebackCommandBody(raw,route);"
    raw = once(raw, old, old + "else if(route.command_schema==='mas-thermal-command/1.0')command=thermalCommandBody(raw);")
    old = " if(route.command_schema==='mas-live-revit-writeback/1.0')return"
    k = raw.index(old)
    eol = '\r\n' if raw[k - 2:k] == '\r\n' else '\n'
    raw = once(raw, old, " if(route.command_schema==='mas-thermal-command/1.0')return true;" + eol + old)
    save(rel, raw)
print('thermal shared-file merge done')
