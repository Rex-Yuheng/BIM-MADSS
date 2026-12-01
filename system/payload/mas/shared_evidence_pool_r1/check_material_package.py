"""Offline source-input check using the original three-file package readers.

Run with the installed Python: -m shared_evidence_pool_r1.check_material_package
--zip Materials.zip --catalogue selected_catalogue.json --output report.json.
This command never writes the shared pool or computes project results.
"""
import argparse
import json
from pathlib import Path
import zipfile
from .batch_contract import document, need, _archive
from .normal3_codec_r1 import decode_files, decode_user_files
from unified_assessment_r1.typed_source_inputs import material_capabilities


def capabilities(records, reviews, catalogue, *, rows=None):
    need(len(records) == len(reviews), 'EXACT_RECORD_REVIEW_CARDINALITY_REQUIRED')
    if rows is None:
        rows = [material_capabilities(row['data'], catalogue, material_identity=review['material_identity'])
                for row, review in zip(records, reviews)]
    coverage = []
    for slot in catalogue['material_slots']:
        members = {tuple(row['material_identity'][key] for key in ('authority_namespace_id', 'permanent_object_id', 'database_version'))
            for row in rows if any(use['canonical_slot_id'] == slot['slot_id'] for use in row['uses'])}
        coverage.append({'slot_id': slot['slot_id'], 'component_id': slot['main_component_id'],
                         'materials': len(members), 'state': 'present' if members else 'empty'})
    return {'schema_version': 'mas-package-source-capabilities/1.0', 'materials': rows,
        'material_count': len(rows), 'slot_coverage': coverage,
        'findings': [issue for row in rows for issue in row['findings']],
        'project_computed': False, 'pool_written': False, 'independent_review_created': False}


def check_package(raw, catalogue):
    from .user_material_package_r1 import validate_user_package
    # Use the original ZIP transport guards, not an alternate archive policy.
    files = _archive(raw)
    manifest = document(files['manifest.json'])
    if manifest.get('producer_domain') == 'user_provided':
        prepared = validate_user_package(raw, catalogue=catalogue)
        decoded = decode_user_files(files)
    else:
        # Formal issuance remains the original Owner's responsibility. This
        # offline command checks the same codec, fields and Uses, not signatures.
        decoded = decode_files(files)
        from .normal3_material_package_r1 import Normal3PreparePackage
        prepared = Normal3PreparePackage(catalogue)(raw, manifest=decoded['manifest'],
            records=decoded['records'], reviews=decoded['reviews'], read_attachment=None, files=files)
    rows = [document(row.validation_raw)['limits'][0]['source_input_capabilities'] for row in prepared.records]
    result = capabilities(decoded['records']['records'], decoded['reviews']['reviews'], catalogue, rows=rows)
    result.update(package_id=manifest['package_id'], package_version=manifest['package_version'],
                  format_status='valid', formal_authority_checked=False)
    return result


def main():
    parser = argparse.ArgumentParser(description='Check material source inputs without importing or calculating.')
    parser.add_argument('--zip', required=True, type=Path)
    parser.add_argument('--catalogue', required=True, type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = check_package(args.zip.read_bytes(), json.loads(args.catalogue.read_bytes()))
    except (ValueError, KeyError, TypeError, zipfile.BadZipFile) as error:
        result = {'format_status': 'invalid', 'reason': str(error), 'pool_written': False, 'project_computed': False}
    text = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            output.write(text)
    else:
        print(text, end='')
    return 0 if result['format_status'] == 'valid' else 1


if __name__ == '__main__':
    raise SystemExit(main())
