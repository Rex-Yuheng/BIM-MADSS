"""Build the input for create_rvt_sample.ps1 from a material package in the user format (mas-evidence-batch/1.2).

Writes two JSON files:
  materials.json  every record of the package as one Revit material, with the MAS library binding
                  (canonical slot, permanent id, record version) that the add-in stores on the material
  model.json      the same materials plus one external wall type (exterior finish, insulation, core structure,
                  interior finish; the first record of each slot that has a registered thickness) and a
                  rectangle of four walls, so the model can be read and assessed straight away

Usage: python rvt_spec_from_package.py <materials.zip> <out materials.json> <out model.json> [name suffix]
"""
import json
import sys
import zipfile

src, out_mat, out_model = sys.argv[1:4]
suffix = sys.argv[4] if len(sys.argv) > 4 else 'SYNTHETIC'
records = json.loads(zipfile.ZipFile(src).read('records.json'))['records']
LABEL = {'external_wall_exterior_finish': 'External Wall Exterior Finish', 'external_wall_insulation': 'External Wall Insulation',
         'external_wall_core_structure': 'External Wall Core Structure', 'external_wall_interior_finish': 'External Wall Interior Finish'}


def thickness(data):
    physical = data.get('profile', {}).get('physical', {})
    for key, value in physical.items():
        if 'thickness' in key.lower() and isinstance(value, (int, float)):
            return float(value)
    for fact in physical.get('Source_technical', {}).get('facts', []) or []:
        if fact.get('field') == 'thickness_mm' and isinstance(fact.get('normalized_value'), (int, float)):
            return float(fact['normalized_value'])
    return None


materials, by_slot = [], {}
for r in records:
    slot = r['data']['Uses'][0]['canonical_slot_id']
    pid, version = r['permanent_id'], r['record_version']
    # The add-in writes this payload into the material's extensible storage (schema 0ce0724a-...). MAS reads only
    # this binding, never the material name.
    payload = {'canonical_slot_id': slot, 'kind': 'material',
               'material_record_ref': {'permanent_id': pid, 'record_version': version},
               'schema_guid': '0ce0724a-f9c0-49c8-9593-349948735362', 'schema_version': 'mas-revit-library-binding/1.0'}
    name = '%s - %s - %s v%s' % (pid, LABEL.get(slot, slot), suffix, version)
    materials.append({'name': name, 'payload': json.dumps(payload, sort_keys=True), 'slot': slot, 'thickness_mm': thickness(r['data'])})
    by_slot.setdefault(slot, []).append(materials[-1])
json.dump({'materials': materials}, open(out_mat, 'w', encoding='utf-8'), indent=1)

order = [('external_wall_exterior_finish', 'Finish1'), ('external_wall_insulation', 'Insulation'),
         ('external_wall_core_structure', 'Structure'), ('external_wall_interior_finish', 'Finish2')]
layers = []
for slot, function in order:
    pick = next((m for m in by_slot.get(slot, []) if m['thickness_mm']), None)
    if pick is None:
        sys.exit('no record with a registered thickness for slot ' + slot + '; model.json not written')
    layers.append({'function': function, 'width_mm': pick['thickness_mm'], 'material': pick['name']})
model = {'materials': materials, 'wall_type': {'name': suffix + ' External Wall', 'layers': layers},
         'rectangle': {'length_m': 12.0, 'width_m': 8.0, 'height_m': 3.0}}
json.dump(model, open(out_model, 'w', encoding='utf-8'), indent=1)
print(len(materials), 'materials;', [(l['material'].split(' - ')[0], l['width_mm']) for l in layers])
