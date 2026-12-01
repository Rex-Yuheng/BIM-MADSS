"""Read an exact imported identity projection for unchanged context evidence."""
from copy import deepcopy
import re

from .standalone_material_codec_r7 import canonical, closed, document, need, sha

MEDIA_TYPE = 'application/vnd.mas.identity-projection+json'
SCHEMA = 'mas-material-identity-projection/1.0'
PACKAGE_KEYS = {'producer_domain', 'package_id', 'package_version'}
REF_KEYS = {'producer_domain', 'source_schema_version', 'permanent_id', 'record_version', 'sha256'}
CURRENT_FIELDS = ('imported_record_ref', 'qualified_Use_ref', 'library_identity')
POINTERS = {'/record_version', '/data/material_identity/database_version'}


def member(manifest):
    members = [item for item in manifest['members'] if item.get('media_type') == MEDIA_TYPE]
    need(len(members) <= 1, 'MATERIAL_IDENTITY_PROJECTION_UNIQUE_ATTACHMENT_REQUIRED')
    if not members:
        return None
    result = members[0]
    need(type(result['sha256']) is str and re.fullmatch('[a-f0-9]{64}', result['sha256'])
         and result['path'] == 'attachments/' + result['sha256'] and type(result['bytes']) is int
         and 0 < result['bytes'] <= 8 * 1024 * 1024, 'MATERIAL_IDENTITY_PROJECTION_BOUNDED_ATTACHMENT_REQUIRED')
    return result


class MaterialIdentityProjection:
    def __init__(self, raw, *, attachment, manifest, contexts):
        need(type(raw) is bytes and len(raw) == attachment['bytes'] and sha(raw) == attachment['sha256'],
             'MATERIAL_IDENTITY_PROJECTION_ATTACHMENT_CHANGED')
        value = document(raw)
        closed(value, {'schema_version', 'predecessor_package', 'identity_projection'},
               'MATERIAL_IDENTITY_PROJECTION_ROOT_FIELDS_REQUIRED')
        old_package, rows = value['predecessor_package'], value['identity_projection']
        closed(old_package, PACKAGE_KEYS | {'archive_sha256', 'manifest_sha256'},
               'MATERIAL_IDENTITY_PROJECTION_PREDECESSOR_PACKAGE_REQUIRED')
        need(value['schema_version'] == SCHEMA and all(type(x) is str and x for x in old_package.values())
             and all(re.fullmatch('[a-f0-9]{64}', old_package[key]) for key in ('archive_sha256', 'manifest_sha256'))
             and old_package['producer_domain'] == manifest['producer_domain']
             and old_package['package_id'] == manifest['package_id']
             and old_package['package_version'] != manifest['package_version'], 'MATERIAL_IDENTITY_PROJECTION_PREDECESSOR_PACKAGE_REQUIRED')
        need(type(rows) is list and 0 < len(rows) <= len(contexts.entries), 'MATERIAL_IDENTITY_PROJECTION_BOUNDED_RECORDS_REQUIRED')
        by_id = {row['record_id']: row for row in manifest['records']}
        self.entries, self.attachment, self.predecessor_package = {}, deepcopy(attachment), deepcopy(old_package)
        seen = set()
        for row in rows:
            closed(row, {'record_id', 'predecessor_record_ref', 'current_record_ref', 'predecessor_data_sha256',
                'current_data_sha256', 'use_id', 'source_profile_id', 'own_use_sha256', 'changes', 'contexts'},
                'MATERIAL_IDENTITY_PROJECTION_ROW_FIELDS_REQUIRED')
            old, current = row['predecessor_record_ref'], row['current_record_ref']
            closed(old, REF_KEYS, 'MATERIAL_IDENTITY_PROJECTION_EXACT_PREDECESSOR_RECORD_REQUIRED')
            closed(current, REF_KEYS, 'MATERIAL_IDENTITY_PROJECTION_EXACT_CURRENT_RECORD_REQUIRED')
            expected = by_id.get(row['record_id'])
            need(expected is not None and expected['record_ref'] == current
                 and all(old[key] == current[key] for key in REF_KEYS - {'record_version', 'sha256'})
                 and old['record_version'] != current['record_version']
                 and all(type(item) is str and item for item in old.values())
                 and all(type(item) is str and re.fullmatch('[a-f0-9]{64}', item) for item in (old['sha256'], row['current_data_sha256'],
                     row['predecessor_data_sha256'], row['own_use_sha256'])), 'MATERIAL_IDENTITY_PROJECTION_RECORD_IDENTITY_CHANGED')
            changes = row['changes']
            need(type(changes) is list and len(changes) == len(POINTERS)
                 and all(type(change) is dict and set(change) == {'pointer', 'previous', 'current'}
                     and change['previous'] == old['record_version'] and change['current'] == current['record_version'] for change in changes)
                 and {change['pointer'] for change in changes} == POINTERS, 'MATERIAL_IDENTITY_PROJECTION_EXACT_VERSION_FIELDS_REQUIRED')
            key = (row['record_id'], row['use_id'], row['source_profile_id'])
            need(key not in seen, 'MATERIAL_IDENTITY_PROJECTION_DUPLICATE_RECORD_USE');seen.add(key)
            uses = row['contexts']
            need(type(uses) is list and uses, 'MATERIAL_IDENTITY_PROJECTION_CONTEXT_SCOPE_REQUIRED')
            for carried in uses:
                closed(carried, {'entry_id', 'kind', 'bindings'}, 'MATERIAL_IDENTITY_PROJECTION_CONTEXT_FIELDS_REQUIRED')
                entry_id = carried['entry_id']
                entry = contexts.selected(entry_id, current['sha256'], row['use_id'], row['source_profile_id'])
                need(entry.get('record_id') == row['record_id'] and entry_id not in self.entries
                     and all(entry[key] == carried[key] for key in ('kind', 'bindings')), 'MATERIAL_IDENTITY_PROJECTION_CONTEXT_CHANGED')
                self.entries[entry_id] = deepcopy(row)

    def predecessor(self, entry_id, current_record):
        row = self.entries[entry_id]
        current, prior = row['current_record_ref'], row['predecessor_record_ref']
        current_data = current_record['data']
        need(current_record['record_id'] == row['record_id'] and sha(canonical(current_record)) == current['sha256']
             and sha(canonical(current_data)) == row['current_data_sha256']
             and current_record['record_version'] == current_data['material_identity']['database_version'] == current['record_version'],
             'MATERIAL_IDENTITY_PROJECTION_CURRENT_CONTENT_CHANGED')
        uses = [use for use in current_data['Uses'] if use['use_id'] == row['use_id']]
        need(len(uses) == 1 and uses[0]['source_profile_id'] == row['source_profile_id']
             and sha(canonical(uses[0])) == row['own_use_sha256'], 'MATERIAL_IDENTITY_PROJECTION_OWN_USE_CHANGED')
        previous = deepcopy(current_record)
        previous['record_version'] = prior['record_version']
        previous['data']['material_identity']['database_version'] = prior['record_version']
        need(sha(canonical(previous)) == prior['sha256']
             and sha(canonical(previous['data'])) == row['predecessor_data_sha256'], 'MATERIAL_IDENTITY_PROJECTION_PREDECESSOR_CONTENT_CHANGED')
        return deepcopy(prior), previous['data']

    def rebind(self, value, current, prior):
        need(all(value[key] == prior[key] for key in CURRENT_FIELDS), 'MATERIAL_IDENTITY_PROJECTION_NORMALIZER_IDENTITY_CHANGED')
        result = {**deepcopy(value), **{key: deepcopy(current[key]) for key in CURRENT_FIELDS}}
        fixed = (result.get('normalized_environment') or {}).get('source_declaration', {}).get('fixed_recipe')
        if fixed is not None:
            need(fixed['recipe_version'] == prior['imported_record_ref']['record_version'], 'MATERIAL_IDENTITY_PROJECTION_RECIPE_VERSION_CHANGED')
            fixed['recipe_version'] = current['imported_record_ref']['record_version']
        result['identity_projection'] = {'attachment_sha256': self.attachment['sha256'],
            'predecessor_package': deepcopy(self.predecessor_package), 'predecessor_record_ref': deepcopy(prior['imported_record_ref'])}
        return result
