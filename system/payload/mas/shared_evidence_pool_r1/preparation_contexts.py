"""Portable source declarations carried by the original package reviews.

Original evidence bytes are opaque transport, not executable code or locators.
No package declaration selects a project scenario or supplies a model quantity.
"""
import base64
import binascii
from copy import deepcopy
from .standalone_material_codec_r7 import canonical, closed, document, need, pointer, sha

SCHEMA = 'mas-source-preparation-contexts/1.0'
PORTABLE_CONTEXTS = 'mas-source-preparation-contexts/1.1'
# This exact normalized predecessor scope is subject to release review. Ordinary
# material declarations and new package identities do not require this approval.
QUALIFIED_PREPARATIONS = 'dcf71f946c23da1a3d894127df43f1617cc474dc6331d48c6d68d36a47b12be6'
KINDS = {'signed_mass', 'signed_net', 'signed_recipe', 'roof_recipe', 'terminal_scenario',
         'source_limited_terminal', 'signed_terminal_relation', 'areal_dose_estimate', 'glazing_quote_area_research',
         'recipe_representation'}
FIELDS = {
    'recipe_representation': {'representation'},
    'signed_mass': {'context_metadata', 'application_metadata'},
    'signed_net': {'context_metadata', 'application_metadata'},
    'signed_recipe': {'context_metadata', 'application_metadata'},
    'roof_recipe': {'mapping_row', 'file_refs'},
    'terminal_scenario': {'mapping_row', 'file_refs'},
    'source_limited_terminal': {'terminal_scope'},
    'signed_terminal_relation': {'terminal_scope'},
    'areal_dose_estimate': {'declaration'},
    'glazing_quote_area_research': {'declaration'},
}


class PreparationContexts:
    """One read scope over checked documents; never opens a path or a URL."""
    def __init__(self, value, records=None):
        self.portable = value.get('schema_version') == PORTABLE_CONTEXTS
        if self.portable:
            closed(value, {'schema_version', 'entries'}, 'PREPARATION_CONTEXTS_FIELDS_REQUIRED')
            self.entries = self._portable_entries(value['entries'], records)
            return
        closed(value, {'schema_version','documents','entries'}, 'PREPARATION_CONTEXTS_FIELDS_REQUIRED')
        need(value['schema_version'] == SCHEMA and type(value['documents']) is list
             and type(value['entries']) is list, 'PREPARATION_CONTEXTS_SCHEMA_REQUIRED')
        self.raw, self.parsed, self.entries = {}, {}, {}
        for item in value['documents']:
            closed(item, {'sha256','bytes','content_base64'}, 'PREPARATION_DOCUMENT_FIELDS_REQUIRED')
            try:
                raw = base64.b64decode(item['content_base64'], validate=True)
            except (ValueError,TypeError,binascii.Error) as error:
                raise ValueError('PREPARATION_DOCUMENT_BASE64_INVALID') from error
            need(type(item['bytes']) is int and len(raw) == item['bytes'] and sha(raw) == item['sha256'],
                 'PREPARATION_DOCUMENT_CONTENT_CHANGED')
            need(item['sha256'] not in self.raw, 'PREPARATION_DOCUMENT_DUPLICATED')
            self.raw[item['sha256']] = raw
        # Import checks the entire roster. Pool readers check their selected
        # record and own Use again, without reopening every material in a library.
        by_id = {r['record_id']: r for r in records} if records is not None else None
        for entry in value['entries']:
            closed(entry, {'entry_id','kind','record_id','record_sha256','source_profile_id','use_id','bindings'},
                   'PREPARATION_ENTRY_FIELDS_REQUIRED')
            need(all(type(entry[k]) is str and entry[k] for k in
                 ('entry_id','kind','record_id','record_sha256','source_profile_id','use_id')),
                 'PREPARATION_ENTRY_TEXT_REQUIRED')
            need(entry['kind'] in KINDS and entry['entry_id'] not in self.entries,
                 'PREPARATION_ENTRY_KIND_OR_DUPLICATE')
            if by_id is not None:
                row = by_id.get(entry['record_id'])
                need(row is not None and sha(canonical(row)) == entry['record_sha256'],
                     'PREPARATION_EXACT_SOURCE_RECORD_REQUIRED')
                uses = row['data']['Uses']
                need(any(u['use_id'] == entry['use_id'] and u['source_profile_id'] == entry['source_profile_id']
                     for u in uses), 'PREPARATION_EXACT_OWN_USE_REQUIRED')
            closed(entry['bindings'], FIELDS[entry['kind']], 'PREPARATION_KIND_BINDINGS_REQUIRED')
            if by_id is not None:
                for ref in entry['bindings'].values():
                    self.read(ref)
            self.entries[entry['entry_id']] = deepcopy(entry)

    @staticmethod
    def _portable_entries(entries, records):
        need(type(entries) is list and sha(canonical(entries)) == QUALIFIED_PREPARATIONS,
             'PREPARATION_PORTABLE_APPROVED_SCOPE_REQUIRED')
        by_id = {row['record_id']: row for row in records} if records is not None else None
        result = {}
        for entry in entries:
            closed(entry, {'entry_id', 'kind', 'record_id', 'record_sha256', 'source_profile_id', 'use_id',
                           'declaration', 'candidate_declaration'}, 'PREPARATION_ENTRY_FIELDS_REQUIRED')
            need(entry['kind'] in KINDS and entry['entry_id'] not in result
                 and type(entry['declaration']) is dict
                 and (type(entry['candidate_declaration']) is dict if entry['kind'] == 'signed_mass'
                      else entry['candidate_declaration'] is None), 'PREPARATION_ENTRY_KIND_OR_DUPLICATE')
            if by_id is not None:
                row = by_id.get(entry['record_id'])
                need(row is not None and sha(canonical(row)) == entry['record_sha256'],
                     'PREPARATION_EXACT_SOURCE_RECORD_REQUIRED')
                need(any(u['use_id'] == entry['use_id'] and u['source_profile_id'] == entry['source_profile_id']
                         for u in row['data']['Uses']), 'PREPARATION_EXACT_OWN_USE_REQUIRED')
            result[entry['entry_id']] = deepcopy(entry)
        return result

    def read(self, ref):
        closed(ref, {'document_sha256','json_pointer','canonical_value_sha256'},
               'PREPARATION_PORTABLE_VALUE_REF_REQUIRED')
        key = ref['document_sha256']
        need(key in self.raw, 'PREPARATION_DOCUMENT_NOT_IN_PACKAGE')
        if key not in self.parsed:
            self.parsed[key] = document(self.raw[key])
        path = ref['json_pointer']
        need(type(path) is str and (not path or path.startswith('/')), 'PREPARATION_JSON_POINTER_REQUIRED')
        value = pointer(self.parsed[key],path) if path else self.parsed[key]
        need(sha(canonical(value)) == ref['canonical_value_sha256'], 'PREPARATION_VALUE_CHANGED')
        return deepcopy(value)

    def read_original(self, ref):
        # Historical path text is retained in the signed bytes, never opened.
        original = ref['FileRef']
        raw = self.raw.get(original['sha256'])
        need(raw is not None and len(raw) == original['bytes'], 'PREPARATION_ORIGINAL_DOCUMENT_NOT_CARRIED')
        return self.read({'document_sha256':original['sha256'],'json_pointer':ref['json_pointer'],
                          'canonical_value_sha256':ref['canonical_value_sha256']})

    def selected(self, entry_id, record_sha256, use_id, source_profile_id):
        entry = self.entries.get(entry_id)
        need(entry is not None and entry['record_sha256'] == record_sha256
             and entry['use_id'] == use_id and entry['source_profile_id'] == source_profile_id,
             'PREPARATION_EXACT_SELECTED_ENTRY_REQUIRED')
        return deepcopy(entry)
