"""New generic-N wire types; neither finite63 nor legacy8 permission is inherited."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import re


INDEX_VERSION = 'mas-material-compact-index/2.0'
PROOF_VERSION = 'mas-generic-material-custody/2.0'
PROFILE = 'mas-generic-material-static-pipeline/2.0'
SCOPE = 'MAS_GENERIC_MATERIAL_STATIC_PIPELINE_R1'
DOMAINS = ('ENV', 'ECO', 'Constraint_SOC', 'Lifetime')
STATES = ('accepted', 'conditional', 'pending', 'failed', 'excluded', 'unknown', 'not_declared', 'not_applicable')


class PipelineRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(value, code):
    if not value:
        raise PipelineRefusal(code)


def logical_path(value):
    need(type(value) is str and value and not value.startswith('/') and ':' not in value and '\\' not in value
         and all(part and part not in ('.', '..') and not part.endswith((' ', '.'))
                 and part.casefold() not in ('latest', 'component_mode')
                 and not re.fullmatch('(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\\..*)?', part, re.I)
                 for part in value.split('/')), 'EXACT_SAFE_LOGICAL_PATH_REQUIRED')
    return value


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')


def document(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, 'DUPLICATE_JSON_KEY_FORBIDDEN')
            result[key] = value
        return result
    def nonfinite(_):
        raise PipelineRefusal('NONFINITE_JSON_FORBIDDEN')
    need(type(raw) is bytes and raw and not raw.startswith(b'\xef\xbb\xbf'), 'ORIGINAL_UTF8_JSON_BYTES_REQUIRED')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique, parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError):
        raise PipelineRefusal('INVALID_JSON_BYTES') from None
    need(type(value) is dict, 'JSON_OBJECT_REQUIRED')
    return value


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


@dataclass(frozen=True)
class FileRef:
    path: str
    bytes: int
    sha256: str

    def __post_init__(self):
        logical_path(self.path)
        need(type(self.bytes) is int and self.bytes > 0 and type(self.sha256) is str
             and re.fullmatch('[a-f0-9]{64}', self.sha256), 'EXACT_ORIGINAL_BYTE_PIN_REQUIRED')

    def record(self):
        return asdict(self)

    @classmethod
    def from_bytes(cls, path, raw):
        return cls(path, len(raw), hashlib.sha256(raw).hexdigest())

    def verify(self, raw):
        need((len(raw), hashlib.sha256(raw).hexdigest()) == (self.bytes, self.sha256), 'EXACT_ORIGINAL_BYTES_CHANGED')


@dataclass(frozen=True)
class TypedGap:
    field: str
    state: str
    reason: str

    def __post_init__(self):
        need(self.state in STATES and bool(self.field) and bool(self.reason), 'EXPLICIT_TYPED_GAP_REQUIRED')


@dataclass(frozen=True)
class ReviewCoverage:
    review_ref: FileRef
    review_pointer: str
    source_conversion_ref: FileRef | None
    official_environment_ref: FileRef | None
    final_decision_ref: FileRef | None
    signature_event_ref: FileRef | None
    outcome: str
    covered_fields: tuple[str, ...]
    covered_claims: tuple[str, ...]
    scope_id: str
    reason: str

    def __post_init__(self):
        need(self.outcome in STATES and bool(self.scope_id) and bool(self.reason)
             and type(self.covered_fields) is tuple and type(self.covered_claims) is tuple,
             'ACTUAL_REVIEW_OUTCOME_AND_COVERAGE_REQUIRED')
        need(self.review_pointer == '' or self.review_pointer.startswith('/'), 'EXACT_REVIEW_POINTER_REQUIRED')
        need(self.outcome not in ('accepted', 'conditional') or
             (self.final_decision_ref is not None and self.signature_event_ref is not None),
             'ACCEPTED_REVIEW_REQUIRES_EXACT_FINAL_DECISION_AND_SIGNATURE_REFS')


@dataclass(frozen=True)
class DomainViewRef:
    domain: str
    content_ref: FileRef
    pointer: str
    source_ref: FileRef
    source_field: str
    release_id: str
    profile_id: str
    use_id: str
    native_unit: str | None
    gaps: tuple[TypedGap, ...]

    def __post_init__(self):
        need(self.domain in DOMAINS and self.source_field and self.release_id and self.profile_id and self.use_id,
             'EXACT_DOMAIN_SOURCE_PROFILE_USE_REQUIRED')
        need(self.pointer == '' or self.pointer.startswith('/'), 'EXACT_DOMAIN_FIELD_POINTER_REQUIRED')
        need(self.native_unit is None or (type(self.native_unit) is str and self.native_unit), 'EXPLICIT_NATIVE_UNIT_STATE_REQUIRED')


@dataclass(frozen=True)
class IndexEntry:
    entry_id: str
    mode_id: str
    identity: tuple[str, str, str]
    database_version: str
    component_type: str
    canonical_slot_id: str
    physical_spec_ref: FileRef
    profile_id: str
    profile_ref: FileRef
    use_id: str
    use_ref: FileRef
    path_id: str | None
    release_id: str
    review: ReviewCoverage
    payload_refs: tuple[FileRef, ...]
    domain_views: tuple[DomainViewRef, ...]
    parameter_applicability: tuple[str, ...]
    gaps: tuple[TypedGap, ...]

    def __post_init__(self):
        need(self.mode_id == 'material_mode' and self.entry_id and len(self.identity) == 3
             and all(type(x) is str and x for x in self.identity) and self.database_version
             and self.component_type and self.canonical_slot_id and self.profile_id and self.use_id and self.release_id,
             'EXACT_MATERIAL_PROFILE_USE_VERSION_IDENTITY_REQUIRED')
        logical_path(self.entry_id)
        need('/' not in self.entry_id, 'EXACT_SINGLE_ENTRY_ID_SEGMENT_REQUIRED')
        need(self.path_id is None or type(self.path_id) is str, 'ORIGINAL_PATH_NULL_OR_LITERAL_REQUIRED')
        need(self.payload_refs and len({ref.path.casefold() for ref in self.payload_refs}) == len(self.payload_refs),
             'EXPLICIT_UNIQUE_PAYLOAD_REFS_REQUIRED')
        paths = {ref.path: ref for ref in self.payload_refs}
        need(all(view.content_ref.path in paths and paths[view.content_ref.path] == view.content_ref
                 and view.release_id == self.release_id and view.profile_id == self.profile_id and view.use_id == self.use_id
                 for view in self.domain_views), 'DOMAIN_VIEW_OUTSIDE_EXACT_RELEASE_PROFILE_USE')

    def record(self):
        return asdict(self)


@dataclass(frozen=True)
class CompactIndex:
    schema_version: str
    collection_id: str
    mode_id: str
    catalogue_ref: FileRef
    source_catalogue_exception_refs: tuple[FileRef, ...]
    adopted_selection_ref: FileRef
    collection_manifest_ref: FileRef
    common_base_owner_return_ref: FileRef
    material_count: int
    profile_count: int
    use_count: int
    entries: tuple[IndexEntry, ...]
    fixture_only: bool

    def __post_init__(self):
        need(self.schema_version == INDEX_VERSION and self.mode_id == 'material_mode' and self.collection_id
             and type(self.fixture_only) is bool and self.entries, 'EXPLICIT_GENERIC_N_NEW_VERSION_REQUIRED')
        logical_path(self.collection_id)
        need('/' not in self.collection_id, 'EXACT_SINGLE_COLLECTION_ID_SEGMENT_REQUIRED')
        need(len({entry.entry_id.casefold() for entry in self.entries}) == len(self.entries), 'DUPLICATE_COMPACT_INDEX_ENTRY_ID')
        materials = {(e.identity, e.database_version, e.physical_spec_ref) for e in self.entries}
        profiles = {(e.identity, e.database_version, e.physical_spec_ref, e.profile_id, e.profile_ref) for e in self.entries}
        uses = {(e.identity, e.database_version, e.profile_id, e.profile_ref, e.use_id, e.use_ref, e.path_id) for e in self.entries}
        need(all(type(value) is int for value in (self.material_count, self.profile_count, self.use_count))
             and (self.material_count, self.profile_count, self.use_count) == (len(materials), len(profiles), len(uses)),
             'MATERIAL_PROFILE_USE_COUNTS_MUST_BE_SEPARATE_EXACT_COUNTS')
        need(all(entry.mode_id == self.mode_id for entry in self.entries), 'CROSS_MODE_INDEX_FORBIDDEN')

    def record(self):
        return asdict(self)

    @classmethod
    def from_bytes(cls, raw):
        try:
            return cls._decode_bytes(raw)
        except PipelineRefusal:
            raise
        except (KeyError, TypeError, ValueError, AttributeError):
            raise PipelineRefusal('COMPACT_INDEX_SCHEMA_INVALID') from None

    @classmethod
    def _decode_bytes(cls, raw):
        row = document(raw)
        ref = lambda value: FileRef(**value)
        gap = lambda value: TypedGap(**value)
        entries = []
        for entry in row['entries']:
            entry = dict(entry)
            review = dict(entry['review'])
            for name in ('source_conversion_ref', 'official_environment_ref', 'final_decision_ref', 'signature_event_ref'):
                review[name] = None if review[name] is None else ref(review[name])
            review.update(review_ref=ref(review['review_ref']), covered_fields=tuple(review['covered_fields']),
                          covered_claims=tuple(review['covered_claims']))
            need(type(entry['identity']) is list and type(entry['payload_refs']) is list
                 and type(entry['domain_views']) is list and type(entry['parameter_applicability']) is list,
                 'EXPLICIT_JSON_ARRAY_FIELDS_REQUIRED')
            entry.update(identity=tuple(entry['identity']), physical_spec_ref=ref(entry['physical_spec_ref']),
                profile_ref=ref(entry['profile_ref']), use_ref=ref(entry['use_ref']), review=ReviewCoverage(**review),
                payload_refs=tuple(ref(x) for x in entry['payload_refs']),
                domain_views=tuple(DomainViewRef(**{**x, 'content_ref': ref(x['content_ref']),
                    'source_ref': ref(x['source_ref']), 'gaps': tuple(gap(g) for g in x['gaps'])}) for x in entry['domain_views']),
                parameter_applicability=tuple(entry['parameter_applicability']), gaps=tuple(gap(x) for x in entry['gaps']))
            entries.append(IndexEntry(**entry))
        row.update(entries=tuple(entries), source_catalogue_exception_refs=tuple(ref(x) for x in row['source_catalogue_exception_refs']))
        for name in ('catalogue_ref', 'adopted_selection_ref', 'collection_manifest_ref', 'common_base_owner_return_ref'):
            row[name] = ref(row[name])
        return cls(**row)


def pointer(value, path):
    need(type(path) is str and (path == '' or path.startswith('/')) and re.search(r'~(?![01])', path) is None,
         'EXACT_JSON_POINTER_REQUIRED')
    for token in path[1:].split('/') if path else ():
        token = token.replace('~1', '/').replace('~0', '~')
        try:
            if type(value) is list:
                need(re.fullmatch(r'0|[1-9][0-9]*', token) is not None, 'EXACT_OWNER_FIELD_UNAVAILABLE')
                value = value[int(token)]
            else:
                value = value[token]
        except (KeyError, IndexError, ValueError, TypeError):
            raise PipelineRefusal('EXACT_OWNER_FIELD_UNAVAILABLE') from None
    return value
