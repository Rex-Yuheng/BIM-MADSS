"""One shared, offline mechanical package validator; no scientific admission."""
from dataclasses import dataclass
import argparse
from collections.abc import Mapping
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata

TOP_FIELDS = set('schema_version package_id package_version mode_id purpose fixture_only scientific_admission '
                 'producer compatibility declared_scope subpackages members source_locator indexes coverage '
                 'required_project_inputs review_refs release_refs revit license_and_distribution provenance'.split())
DATA_TYPES = {'.json': 'application/json', '.txt': 'text/plain', '.md': 'text/markdown',
              '.csv': 'text/csv', '.pdf': 'application/pdf', '.png': 'image/png',
              '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
              '.rvt': 'application/vnd.autodesk.revit', '.rte': 'application/vnd.autodesk.revit',
              '.rfa': 'application/vnd.autodesk.revit', '.adsklib': 'application/vnd.autodesk.revit'}


@dataclass(frozen=True)
class ValidatedPackage:
    manifest: dict
    members: Mapping
    locator_entries: tuple
    origin_index: dict
    report: dict

class PackageError(ValueError):
    pass


def _checked(raw, expected, label):
    if (not isinstance(expected, dict) or type(expected.get('bytes')) is not int or expected['bytes'] < 0 or
            not isinstance(expected.get('sha256'), str) or not re.fullmatch('[0-9a-f]{64}', expected['sha256'])):
        raise PackageError('INVALID_PIN:' + label)
    if len(raw) != expected['bytes'] or hashlib.sha256(raw).hexdigest() != expected['sha256']:
        raise PackageError('PIN_MISMATCH:' + label)
    return raw


def _native(path):
    text = str(path.absolute())
    if os.name == 'nt' and not text.startswith('\\\\?\\'):
        text = ('\\\\?\\UNC\\' + text[2:]) if text.startswith('\\\\') else '\\\\?\\' + text
    return Path(text)


def _safe_name(name):
    if not isinstance(name, str) or not name or name != unicodedata.normalize('NFC', name):
        raise PackageError('UNSAFE_PATH:normalization')
    parts = name.split('/')
    reserved = {'CON', 'PRN', 'AUX', 'NUL'} | {f'{a}{i}' for a in ['COM', 'LPT'] for i in range(1, 10)}
    if any(not x or x in {'.', '..'} or x.endswith(('.', ' ')) or
           x.split('.')[0].upper() in reserved or any(ord(c) < 32 or c in '\\:*?"<>|' for c in x)
           for x in parts):
        raise PackageError('UNSAFE_PATH:' + name)
    return parts


def _file(root, name):
    parts = _safe_name(name)
    current = root
    for part in [None] + parts:
        if part is not None:
            current = current / part
        try:
            info = _native(current).lstat()
        except OSError as error:
            raise PackageError('MISSING_MEMBER:' + name) from error
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise PackageError('UNSAFE_PATH:reparse_point:' + name)
    if not stat.S_ISREG(info.st_mode):
        raise PackageError('UNSAFE_PATH:not_a_regular_file:' + name)
    return _native(current), info


def _read(root, name, max_bytes=None):
    current, info = _file(root, name)
    if max_bytes is not None and info.st_size > max_bytes:
        raise PackageError('RESOURCE_LIMIT:member_bytes:' + name)
    with _native(current).open('rb') as stream:
        raw = stream.read() if max_bytes is None else stream.read(min(info.st_size, max_bytes) + 1)
    if max_bytes is not None and len(raw) > max_bytes:
        raise PackageError('RESOURCE_LIMIT:member_bytes:' + name)
    return raw


class FrozenMembers(Mapping):
    """Caller-owned disk freeze, zero resident raw cache, no original path reads."""
    def __init__(self, input_root, frozen_root, raw_budget):
        if frozen_root is None:
            self.root = Path(tempfile.mkdtemp(prefix='col_material_portable_freeze_'))
        else:
            self.root = Path(frozen_root).absolute()
            selected, original = self.root.resolve(), input_root.resolve()
            if selected.is_relative_to(original) or original.is_relative_to(selected):
                raise PackageError('FROZEN_ROOT_MUST_BE_SEPARATE_FROM_INPUT')
            self.root.mkdir(parents=True, exist_ok=False)
        self.objects = self.root / 'objects'
        self.objects.mkdir()
        self.records = {}
        self.raw_budget = raw_budget
        self.payload_bytes = 0
        self.maximum_member_bytes = 0
        self.copy_chunk_bytes = min(64 * 1024, max(1, raw_budget // 4))
        self.raw_read_ceiling = raw_budget - 2 * self.copy_chunk_bytes

    def freeze(self, input_root, member, maximum_bytes):
        source, info = _file(input_root, member['path'])
        if info.st_size > maximum_bytes:
            raise PackageError('RESOURCE_LIMIT:member_bytes:' + member['path'])
        if info.st_size != member['bytes']:
            raise PackageError('PIN_MISMATCH:' + member['path'])
        relative = 'objects/' + member['sha256'] + '.raw'
        target = self.root / relative
        already = target.exists()
        # A partial object is never registered or consumed. Failures retain it
        # for owner diagnosis; cleanup is explicit and recoverable, never delete.
        partial = self.root / ('objects/' + member['sha256'] + '.partial')
        output = None if already else _native(partial).open('xb')
        digest, count = hashlib.sha256(), 0
        try:
            with source.open('rb') as stream:
                while True:
                    chunk = stream.read(self.copy_chunk_bytes)
                    if not chunk:
                        break
                    count += len(chunk)
                    if count > maximum_bytes:
                        raise PackageError('RESOURCE_LIMIT:member_bytes:' + member['path'])
                    if count > member['bytes']:
                        raise PackageError('PIN_MISMATCH:' + member['path'])
                    digest.update(chunk)
                    if output is not None:
                        output.write(chunk)
        finally:
            if output is not None:
                output.close()
        _checked_pin = {'bytes': count, 'sha256': digest.hexdigest()}
        if any(_checked_pin[k] != member[k] for k in _checked_pin):
            raise PackageError('PIN_MISMATCH:' + member['path'])
        if not already:
            # Same owned directory and fixed content-addressed name; no recursive move.
            _native(partial).rename(_native(target))
            self.payload_bytes += count
        self.maximum_member_bytes = max(self.maximum_member_bytes, count)
        self.records[member['member_id']] = {'path': relative, **_checked_pin}

    def assert_pin(self, member_id, expected):
        record = self.records[member_id]
        if any(record[k] != expected[k] for k in ['bytes', 'sha256']):
            raise PackageError('PIN_MISMATCH:frozen_origin')

    def __getitem__(self, member_id):
        record = self.records[member_id]
        if record['bytes'] > self.raw_read_ceiling:
            raise PackageError('RAW_MEMBER_REQUIRES_STREAMING:' + member_id)
        return _checked(_read(self.root, record['path'], self.raw_read_ceiling), record, member_id)

    def __contains__(self, key):
        return key in self.records

    def __iter__(self):
        return iter(self.records)

    def __len__(self):
        return len(self.records)

    def chunks(self, member_id, chunk_bytes=64 * 1024):
        if type(chunk_bytes) is not int or not 0 < chunk_bytes <= self.raw_budget:
            raise PackageError('RESOURCE_LIMIT:stream_chunk_bytes')
        record = self.records[member_id]
        path, _ = _file(self.root, record['path'])
        digest, count = hashlib.sha256(), 0
        with path.open('rb') as stream:
            while True:
                chunk = stream.read(chunk_bytes)
                if not chunk:
                    break
                count += len(chunk)
                if count > record['bytes']:
                    raise PackageError('PIN_MISMATCH:frozen_stream')
                digest.update(chunk)
                yield chunk
        if count != record['bytes'] or digest.hexdigest() != record['sha256']:
            raise PackageError('PIN_MISMATCH:frozen_stream')


def _json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise PackageError('DUPLICATE_JSON_KEY:' + key)
            result[key] = value
        return result
    def constant(value):
        raise PackageError('NONFINITE_JSON:' + value)
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise PackageError('INVALID_JSON') from error


def _header(value):
    if not isinstance(value, dict) or set(value) != TOP_FIELDS:
        raise PackageError('OUTER_PROTOCOL:CLOSED_FIELDS_REQUIRED')
    required_values = {'schema_version': 'col-material-portable-package/1.0', 'mode_id': 'material_mode',
                       'purpose': 'portable_static_evidence_package', 'scientific_admission': False}
    for key, wanted in required_values.items():
        if type(value[key]) is not type(wanted) or value[key] != wanted:
            raise PackageError('OUTER_PROTOCOL:' + key)
    for key in ['package_id', 'package_version']:
        if not isinstance(value[key], str) or not value[key].strip():
            raise PackageError('OUTER_PROTOCOL:' + key)
    if type(value['fixture_only']) is not bool:
        raise PackageError('OUTER_PROTOCOL:fixture_only')
    for key in ['producer', 'compatibility', 'declared_scope', 'source_locator', 'coverage',
                'revit', 'license_and_distribution', 'provenance']:
        if not isinstance(value[key], dict):
            raise PackageError('OUTER_PROTOCOL:' + key)
    for key in ['subpackages', 'members', 'indexes', 'required_project_inputs', 'review_refs', 'release_refs']:
        if not isinstance(value[key], list):
            raise PackageError('OUTER_PROTOCOL:' + key)


def _origin_key(origin):
    return hashlib.sha256((json.dumps(origin, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()).hexdigest()


def _pointer(raw, pointer):
    value = _json(raw)
    if pointer == '':
        return value
    if not isinstance(pointer, str) or not pointer.startswith('/'):
        raise PackageError('REFERENCE_JSON_POINTER:syntax')
    try:
        for token in pointer[1:].split('/'):
            if re.search('~(?![01])', token):
                raise ValueError('invalid escape')
            key = token.replace('~1', '/').replace('~0', '~')
            if isinstance(value, list):
                if not re.fullmatch('0|[1-9][0-9]*', key):
                    raise ValueError('invalid array index')
                value = value[int(key)]
            elif isinstance(value, dict):
                value = value[key]
            else:
                raise ValueError('scalar traversal')
        return value
    except (KeyError, IndexError, ValueError) as error:
        raise PackageError('REFERENCE_JSON_POINTER:' + pointer) from error


def _locator(value, members):
    if (not isinstance(value, dict) or set(value) != {'schema_version', 'entries'} or
            value['schema_version'] != 'col-material-package-source-locator/1.0' or
            not isinstance(value['entries'], list)):
        raise PackageError('LOCATOR_SCHEMA')
    seen = set()
    for entry in value['entries']:
        if not isinstance(entry, dict) or set(entry) != set('origin_id namespace record_identity original_ref target_member_id covered_json_pointers'.split()):
            raise PackageError('LOCATOR_CLOSED_FIELDS')
        origin = {k: entry[k] for k in ['namespace', 'record_identity', 'original_ref']}
        key = _origin_key(origin)
        if entry['origin_id'] != key or key in seen:
            raise PackageError('DUPLICATE_ORIGIN_OR_ID_MISMATCH')
        seen.add(key)
        if not isinstance(entry['namespace'], str) or not entry['namespace'] or not isinstance(entry['record_identity'], dict):
            raise PackageError('LOCATOR_IDENTITY')
        ref = entry['original_ref']
        if not isinstance(ref, dict) or set(ref) != {'path', 'bytes', 'sha256'} or not isinstance(ref['path'], str) or not ref['path']:
            raise PackageError('LOCATOR_ORIGINAL_REF')
        if entry['target_member_id'] not in members:
            raise PackageError('LOCATOR_TARGET_MISSING')
        members.assert_pin(entry['target_member_id'], ref)
        if (not isinstance(entry['covered_json_pointers'], list) or
                any(not isinstance(x, str) or (x and not x.startswith('/')) for x in entry['covered_json_pointers'])):
            raise PackageError('LOCATOR_POINTERS')
        for pointer in entry['covered_json_pointers']:
            _pointer(members[entry['target_member_id']], pointer)
    return tuple(value['entries'])


def _coverage(manifest, members, slots):
    if len(slots) != 20 or len(set(slots)) != 20 or any(not isinstance(x, str) or not x for x in slots):
        raise PackageError('COVERAGE:EXACT_CANONICAL20_REQUIRED')
    value = _json(members[manifest['coverage']['member_id']])
    if value.get('schema_version') != 'col-material-package-coverage/1.0':
        raise PackageError('COVERAGE:SCHEMA')
    subjects = manifest['declared_scope']['material_subjects']
    ids, identities = set(), set()
    for subject in subjects:
        name, identity = subject['subject_id'], subject['identity']
        if (not isinstance(name, str) or not name or name in ids or not isinstance(identity, dict) or
                set(identity) != {'authority_namespace_id', 'permanent_object_id', 'option_version'}):
            raise PackageError('COVERAGE:DUPLICATE_OR_INVALID_MATERIAL_IDENTITY')
        triple = tuple(identity[k] for k in ['authority_namespace_id', 'permanent_object_id', 'option_version'])
        if any(not isinstance(x, str) or not x for x in triple) or triple in identities:
            raise PackageError('COVERAGE:DUPLICATE_OR_INVALID_MATERIAL_IDENTITY')
        ids.add(name)
        identities.add(triple)
    if type(value['material_count']) is not int or value['material_count'] != len(subjects):
        raise PackageError('COVERAGE:MATERIAL_COUNT')
    kind = manifest['declared_scope']['coverage_kind']
    if kind not in {'partial', 'complete20'}:
        raise PackageError('COVERAGE:KIND')
    rows = value['slots']
    if not isinstance(rows, list) or [x['slot_id'] for x in rows] != slots:
        raise PackageError('COVERAGE:ORDERED_CANONICAL20')
    allowed_states = {'provided', 'explicit_no_candidate_in_declared_set', 'not_provided', 'unavailable', 'intentionally_unused'}
    all_uses = set()
    for subject in subjects:
        if 'use_ids' in subject:
            uses = subject['use_ids']
            if not isinstance(uses, list) or any(not isinstance(x, str) or not x for x in uses) or len(set(uses)) != len(uses) or set(uses) & all_uses:
                raise PackageError('COVERAGE:DUPLICATE_OR_INVALID_USE_IDS')
            all_uses.update(uses)
        if 'profile_ids' in subject:
            profiles = subject['profile_ids']
            if not isinstance(profiles, list) or any(not isinstance(x, str) or not x for x in profiles) or len(profiles) != len(set(profiles)):
                raise PackageError('COVERAGE:DUPLICATE_OR_INVALID_PROFILE_IDS')
    used_in_slots = set()
    for row in rows:
        if set(row) != {'slot_id', 'state', 'candidate_material_ids', 'use_ids', 'reason', 'domains'}:
            raise PackageError('COVERAGE:SLOT_FIELDS')
        candidates = row['candidate_material_ids']
        if (row['state'] not in allowed_states or not isinstance(candidates, list) or
                len(set(candidates)) != len(candidates) or not set(candidates) <= ids or
                not isinstance(row['reason'], str) or not row['reason'] or not isinstance(row['domains'], dict)):
            raise PackageError('COVERAGE:SLOT_IDENTITY_OR_STATE')
        if any(x not in all_uses for x in row['use_ids']):
            raise PackageError('COVERAGE:UNBOUND_USE')
        if len(set(row['use_ids'])) != len(row['use_ids']) or set(row['use_ids']) & used_in_slots:
            raise PackageError('COVERAGE:USE_IN_MULTIPLE_SLOTS')
        used_in_slots.update(row['use_ids'])
        if row['state'] in {'explicit_no_candidate_in_declared_set', 'intentionally_unused'} and (candidates or row['use_ids']):
            raise PackageError('COVERAGE:EMPTY_STATE_HAS_CANDIDATE_OR_USE')
        if row['state'] == 'provided' and not candidates:
            raise PackageError('COVERAGE:PROVIDED_WITHOUT_CANDIDATE')
        if kind == 'complete20':
            if row['state'] == 'intentionally_unused':
                if candidates or row['use_ids']:
                    raise PackageError('COVERAGE:UNUSED_HAS_MATERIAL')
            elif (row['state'] != 'provided' or not candidates or not row['use_ids'] or
                  any(row['domains'].get(d) not in {'declared_source_coverage', 'not_applicable'}
                      for d in ['ENV', 'initial_install', 'lifecycle_services', 'revit'])):
                raise PackageError('COVERAGE:FALSE_COMPLETE20')
    if used_in_slots != all_uses:
        raise PackageError('COVERAGE:DECLARED_USE_NOT_IN_CANONICAL_SLOT_MATRIX')
    for key, field in [('profile_count', 'profile_ids'), ('use_count', 'use_ids')]:
        known = all(field in subject and isinstance(subject[field], list) for subject in subjects)
        count = sum(len(subject[field]) for subject in subjects) if known else None
        if value[key] != count or (count is not None and type(value[key]) is not int):
            raise PackageError('COVERAGE:' + key.upper())
    service_count = sum(x['kind'] == 'static_service' for x in manifest['subpackages'])
    if type(value['service_count']) is not int or value['service_count'] != service_count:
        raise PackageError('COVERAGE:SERVICE_COUNT')
    return value


def _references(manifest, members):
    packages = {}
    for item in manifest['subpackages']:
        if not isinstance(item, dict) or set(item) != {'subpackage_id', 'kind', 'version', 'manifest_member_id', 'dependencies'}:
            raise PackageError('REFERENCE:SUBPACKAGE_FIELDS')
        name = item['subpackage_id']
        if (not isinstance(name, str) or not name or name in packages or
                item['kind'] not in {'material_release', 'static_service', 'revit_identity', 'evidence', 'legacy_transport'} or
                not isinstance(item['version'], str) or not item['version'] or item['manifest_member_id'] not in members or
                not isinstance(item['dependencies'], list) or len(set(item['dependencies'])) != len(item['dependencies'])):
            raise PackageError('REFERENCE:SUBPACKAGE_ID_OR_MANIFEST')
        packages[name] = item
    visiting, visited = set(), set()
    def visit(name):
        if name not in packages or name in visiting:
            raise PackageError('REFERENCE:SUBPACKAGE_DEPENDENCY_MISSING_OR_CYCLIC')
        if name in visited:
            return
        visiting.add(name)
        for dependency in packages[name]['dependencies']:
            visit(dependency)
        visiting.remove(name)
        visited.add(name)
    for name in packages:
        visit(name)
    for member in manifest['members']:
        if (not isinstance(member['subpackages'], list) or
                any(x not in packages for x in member['subpackages'])):
            raise PackageError('REFERENCE:MEMBER_SUBPACKAGE')
    project_refs = [x['original_content_ref'] for x in manifest['required_project_inputs'] if isinstance(x, dict) and 'original_content_ref' in x]
    for ref in [manifest['source_locator'], manifest['coverage']] + manifest['indexes'] + manifest['review_refs'] + manifest['release_refs'] + project_refs:
        if not isinstance(ref, dict) or set(ref) - {'member_id', 'json_pointer'} or ref.get('member_id') not in members:
            raise PackageError('REFERENCE:MEMBER_ID')
        if 'json_pointer' in ref and (not isinstance(ref['json_pointer'], str) or (ref['json_pointer'] and not ref['json_pointer'].startswith('/'))):
            raise PackageError('REFERENCE:JSON_POINTER')
        if 'json_pointer' in ref:
            _pointer(members[ref['member_id']], ref['json_pointer'])
    revit = manifest['revit']
    if revit.get('state') == 'provided' and revit.get('member_id') not in members:
        raise PackageError('REFERENCE:REVIT_IDENTITY')
    if revit.get('state') not in {'provided', 'not_provided', 'unavailable', 'not_applicable'}:
        raise PackageError('REFERENCE:REVIT_STATE')


def _validate_package(root, expected_manifest_pin, expected_catalogue_pin, limits, frozen_root):
    root = Path(root).absolute()
    raw = _checked(_read(root, 'package.json', min(limits['manifest_bytes'], limits['raw_cache_bytes'])), expected_manifest_pin, 'package.json')
    manifest = _json(raw)
    raw = None
    _header(manifest)
    members = FrozenMembers(root, frozen_root, limits['raw_cache_bytes'])
    names = set()
    if len(manifest['members']) > limits['member_count']:
        raise PackageError('RESOURCE_LIMIT:member_count')
    total = 0
    deferred_json = []
    for member in manifest['members']:
        if not isinstance(member, dict) or set(member) != set('member_id path bytes sha256 media_type purpose subpackages'.split()):
            raise PackageError('MEMBER_CLOSED_FIELDS_REQUIRED')
        if not isinstance(member['purpose'], str) or not member['purpose'].strip():
            raise PackageError('MEMBER_PURPOSE_REQUIRED')
        name = member['member_id']
        if not isinstance(name, str) or not name or name in members:
            raise PackageError('DUPLICATE_MEMBER_ID')
        _safe_name(member['path'])
        suffix = Path(member['path']).suffix.lower()
        if suffix not in DATA_TYPES or member['media_type'] != DATA_TYPES[suffix]:
            raise PackageError('DATA_MEMBER_TYPE:' + member['path'])
        normalized = unicodedata.normalize('NFC', member['path']).casefold()
        if normalized == 'package.json' or normalized in names:
            raise PackageError('DUPLICATE_MEMBER_PATH')
        names.add(normalized)
        if type(member['bytes']) is not int or member['bytes'] < 0:
            raise PackageError('INVALID_PIN:member_bytes')
        total += member['bytes']
        if total > limits['total_bytes']:
            raise PackageError('RESOURCE_LIMIT:total_bytes')
        if not isinstance(member['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', member['sha256']):
            raise PackageError('INVALID_PIN:member_sha256')
        members.freeze(root, member, limits['member_bytes'])
        if suffix == '.json':
            if member['bytes'] <= members.raw_read_ceiling:
                _json(members[member['member_id']])
            else:
                deferred_json.append(member['member_id'])
    _references(manifest, members)
    catalogue_raw = _checked(members[manifest['compatibility']['catalogue_member_id']],
                             expected_catalogue_pin, 'independently_selected_catalogue')
    catalogue = _json(catalogue_raw)
    catalogue_raw = None
    slots = [x['slot_id'] for x in catalogue['ordered_material_slots']]
    locator = _json(members[manifest['source_locator']['member_id']])
    entries = _locator(locator, members)
    coverage = _coverage(manifest, members, slots)
    report = {'status': 'MECHANICALLY_VALID_ONLY', 'scientific_admission': False,
              'material_count': len(manifest['declared_scope']['material_subjects']),
              'member_count': len(members), 'canonical_slot_count': len(slots),
              'profile_count': coverage['profile_count'], 'use_count': coverage['use_count'],
              'coverage_kind': manifest['declared_scope']['coverage_kind'],
              'fixture_only': manifest['fixture_only'], 'service_count': coverage['service_count'],
              'revit_mapping_count': coverage['revit_mapping_count'], 'source_origin_count': len(entries),
              'total_member_bytes': total, 'retained_raw_cache_bytes': 0,
              'raw_cache_budget_bytes': limits['raw_cache_bytes'], 'frozen_payload_bytes': members.payload_bytes,
              'frozen_root': str(members.root), 'maximum_frozen_member_bytes': members.maximum_member_bytes,
              'stream_copy_chunk_bytes': members.copy_chunk_bytes,
              'raw_transient_read_ceiling_bytes': members.raw_read_ceiling,
              'oversize_json_content_validation_pending_consumer': deferred_json,
              'open_retained_input_or_spool_handles': 0}
    return ValidatedPackage(manifest, members, entries, {x['origin_id']: x for x in entries}, report)


def validate_package(root, expected_manifest_pin, expected_catalogue_pin, *, limits=None, frozen_root=None):
    """Verify raw bytes and package relationships only, using externally selected pins.

    The returned object owns a verified disk freeze and zero resident raw cache.
    Resolving an origin never reopens the input or follows documentary paths. Trust/Store/Owner
    qualification and project scientific eligibility are outside this API.
    """
    selected = {'manifest_bytes': 16 * 1024**2, 'member_bytes': 1024**3,
                'total_bytes': 1024**3, 'member_count': 100000, 'raw_cache_bytes': 64 * 1024**2}
    if limits is not None:
        if not isinstance(limits, dict) or set(limits) - set(selected):
            raise PackageError('RESOURCE_LIMIT:unknown_setting')
        selected.update(limits)
    if any(type(x) is not int or x < 1 for x in selected.values()):
        raise PackageError('RESOURCE_LIMIT:invalid_setting')
    try:
        return _validate_package(root, expected_manifest_pin, expected_catalogue_pin, selected, frozen_root)
    except (KeyError, TypeError, IndexError) as error:
        raise PackageError('INVALID_PACKAGE_STRUCTURE:' + str(error)) from error


def resolve_origin(package, exact_origin):
    if not isinstance(exact_origin, dict) or set(exact_origin) != {'namespace', 'record_identity', 'original_ref'}:
        raise PackageError('EXACT_ORIGIN_NOT_FOUND')
    entry = package.origin_index.get(_origin_key(exact_origin))
    if entry is None or {k: entry[k] for k in exact_origin} != exact_origin:
        raise PackageError('EXACT_ORIGIN_NOT_FOUND')
    return _checked(package.members[entry['target_member_id']], entry['original_ref'], 'exact_origin')


def stream_origin(package, exact_origin, chunk_bytes=64 * 1024):
    """Stream verified frozen evidence; caller must exhaust before committing use."""
    if not isinstance(exact_origin, dict) or set(exact_origin) != {'namespace', 'record_identity', 'original_ref'}:
        raise PackageError('EXACT_ORIGIN_NOT_FOUND')
    entry = package.origin_index.get(_origin_key(exact_origin))
    if entry is None or {k: entry[k] for k in exact_origin} != exact_origin:
        raise PackageError('EXACT_ORIGIN_NOT_FOUND')
    package.members.assert_pin(entry['target_member_id'], entry['original_ref'])
    return package.members.chunks(entry['target_member_id'], chunk_bytes)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['check'])
    parser.add_argument('root', type=Path)
    parser.add_argument('--frozen-root', type=Path)
    parser.add_argument('--raw-cache-bytes', type=int, default=64 * 1024**2)
    for prefix in ['manifest', 'catalogue']:
        parser.add_argument('--' + prefix + '-bytes', type=int, required=True)
        parser.add_argument('--' + prefix + '-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        result = validate_package(args.root, {'bytes': args.manifest_bytes, 'sha256': args.manifest_sha256},
                                  {'bytes': args.catalogue_bytes, 'sha256': args.catalogue_sha256},
                                  frozen_root=args.frozen_root, limits={'raw_cache_bytes': args.raw_cache_bytes})
    except (PackageError, OSError) as error:
        print(json.dumps({'status': 'REJECTED', 'error': str(error), 'scientific_admission': False}))
        return 1
    print(json.dumps(result.report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
