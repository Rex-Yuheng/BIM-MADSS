"""User source-package transport on the already-open Owner and Original Store.

The ZIP envelope describes transport, never Construction scientific facts. No
file is extracted. The original ZIP and exact source members remain immutable
in the original records table; the existing operations table owns idempotency.
HTTP GET reads detached publications and never calls this module's Store port.
"""
from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import stat
import threading
import unicodedata
import zipfile
from contextlib import ExitStack

from .admission import need
from .journal import OriginalStoreOptimizationJournal, canonical, digest, _document

PACKAGE_SCHEMA = "mas-user-data-package/1.0"
UPLOAD_SCHEMA = "mas-user-data-package-upload/1.0"
RECOVER_SCHEMA = "mas-user-data-package-recovery/1.0"
LIBRARY_UPLOAD = "mas-user-data-package-upload/1.2"
LIBRARY_RECOVER = "mas-user-data-package-recovery/1.2"
LIBRARY_VIEW = "mas-user-data-package-status/1.2"
CAPABILITY_SCHEMA = "mas-user-data-package-owner-capability/1.0"
VIEW_SCHEMA = "mas-user-data-package-status/1.0"
MAX_PACKAGE_BYTES = 64 * 1024 * 1024
MAX_EXPANDED_BYTES = 256 * 1024 * 1024
MAX_MEMBERS = 4096
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_UPLOAD_BODY_BYTES = 4 * ((MAX_PACKAGE_BYTES + 2) // 3) + 4096
MODES = ("material_mode", "component_mode")
KINDS = ("construction_evidence", "project_lifecycle", "social_evidence", "combined_source_data")
KIND = "material_pipeline_r1_user_data_package"
SOURCE_RECORD_KIND = "material_pipeline_r1_user_data_package_source_record"
OP = "material_pipeline_r1_user_data_package_import"
SHARED_KIND = "material_pipeline_shared_evidence_project_binding"
SHARED_OP = "material_pipeline_shared_evidence_project_binding_operation"
ACTIONS = ("register_user_data_package", "read_user_data_package", "recover_user_data_package")


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "USER_DATA_PACKAGE_DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def invalid(_):
        raise ValueError("USER_DATA_PACKAGE_FINITE_JSON_REQUIRED")

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
        # Also rejects overflow such as 1e999; JSON scientific numbers are not
        # converted, rounded, interpreted or otherwise used as assessed inputs.
        canonical(value)
    except (UnicodeError, ValueError, TypeError, RecursionError):
        raise ValueError("USER_DATA_PACKAGE_VALID_UNIQUE_FINITE_JSON_REQUIRED") from None
    need(type(value) is dict, "USER_DATA_PACKAGE_OBJECT_REQUIRED")
    return value


def _text(value, field, limit=256):
    need(type(value) is str and 0 < len(value) <= limit and value == value.strip()
         and all(ord(c) >= 32 for c in value), "USER_DATA_PACKAGE_INVALID_" + field.upper())
    return value


def request_id(value):
    need(type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", value) and value not in ("capabilities", "recover"),
         "USER_DATA_PACKAGE_REQUEST_ID_REQUIRED")
    return value


def mode_id(value):
    need(value in MODES, "USER_DATA_PACKAGE_EXPLICIT_SUPPORTED_MODE_REQUIRED")
    return value


def public_reason(error):
    value = str(error)
    return value if re.fullmatch(r"[A-Z0-9_:-]{1,180}", value) else "USER_DATA_PACKAGE_OWNER_SCOPE_UNAVAILABLE"


def member_path(value):
    _text(value, "member_path", 512)
    need(not value.startswith("/") and "\\" not in value and ":" not in value
         and unicodedata.normalize("NFC", value) == value
         and all(part not in ("", ".", "..") and not part.endswith((" ", "."))
                 and not re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part, re.I)
                 for part in value.split("/")), "USER_DATA_PACKAGE_UNSAFE_MEMBER_PATH")
    return value


def storage_mode(command):
    return 'material_mode' if command.get('schema_version') in (UPLOAD_SCHEMA.replace('/1.0','/1.1'),RECOVER_SCHEMA.replace('/1.0','/1.1'),VIEW_SCHEMA.replace('/1.0','/1.1'),
        LIBRARY_UPLOAD, LIBRARY_RECOVER, LIBRARY_VIEW, 'mas-shared-library-command/1.0', 'mas-shared-library-operation/1.0') else command['mode_id']


def _entry_storage_key(entry):
    # Only the original pool/journal storage key; never add Mode to current scope.
    return 'material_mode' if entry.project.get('schema_version')=='mas-local-project-scope/1.1' else entry.project['scope']['mode_id']


def parse_command(raw, *, recover=False):
    command = document(raw)
    library = command.get('schema_version') == (LIBRARY_RECOVER if recover else LIBRARY_UPLOAD)
    fields = ({"schema_version", "request_id", "mode_id"} if recover else
              {"schema_version", "request_id", "mode_id", "filename", "package_base64"})
    current=command.get('schema_version')==(RECOVER_SCHEMA if recover else UPLOAD_SCHEMA).replace('/1.0','/1.1')
    if current:fields=(fields-{'mode_id'})|{'project_id','assessment_session_id'}
    schema = RECOVER_SCHEMA if recover else UPLOAD_SCHEMA
    if library:
        fields.remove('mode_id')
        if not recover:
            fields.add('package_kind')
        schema = LIBRARY_RECOVER if recover else LIBRARY_UPLOAD
    elif current:
        schema = schema.replace('/1.0', '/1.1')
    need(set(command) == fields and command['schema_version'] == schema, "USER_DATA_PACKAGE_CLOSED_COMMAND_REQUIRED")
    request_id(command["request_id"])
    if current:
        for key in ("project_id","assessment_session_id"):_text(command[key],key)
    if not current and not library:mode_id(storage_mode(command))
    if not recover:
        if library:
            from .project_library_lifecycle_r1 import PACKAGE_KINDS
            need(command['package_kind'] in PACKAGE_KINDS, 'USER_DATA_PACKAGE_EXPLICIT_LIBRARY_KIND_REQUIRED')
        name = _text(command["filename"], "filename", 255)
        need("/" not in name and "\\" not in name and ":" not in name and name.lower().endswith(".zip"),
             "USER_DATA_PACKAGE_ZIP_FILENAME_REQUIRED")
        encoded = command["package_base64"]
        need(type(encoded) is str and 0 < len(encoded) <= 4 * ((MAX_PACKAGE_BYTES + 2) // 3),
             "USER_DATA_PACKAGE_BOUNDED_BASE64_REQUIRED")
    return command


@dataclass(frozen=True)
class ParsedPackage:
    raw: bytes
    manifest_raw: bytes
    manifest: dict
    inventory: tuple

    @property
    def identity(self):
        value = self.manifest
        return {"mode_id": storage_mode(value), "package_id": value["package_id"],
                "package_version": value["package_version"]}

    @property
    def transport_binding(self):
        return {**self.identity, "archive_bytes": len(self.raw),
                "archive_sha256": hashlib.sha256(self.raw).hexdigest(),
                "manifest_bytes": len(self.manifest_raw),
                "manifest_sha256": hashlib.sha256(self.manifest_raw).hexdigest(),
                "source_package": self.manifest["source_package"], "members": list(self.inventory)}

    @property
    def summary(self):
        value = self.manifest
        return {**self.identity, "package_kind": value["package_kind"],
                "source_package": value["source_package"], "member_count": len(self.inventory),
                "record_count": len(value["records"])}


def parse_package(command):
    try:
        raw = base64.b64decode(command["package_base64"], validate=True)
    except (binascii.Error, ValueError, UnicodeError):
        raise ValueError("USER_DATA_PACKAGE_VALID_BASE64_REQUIRED") from None
    return _parse_package_raw(command, raw)


def _parse_package_raw(command, raw):
    need(0 < len(raw) <= MAX_PACKAGE_BYTES, "USER_DATA_PACKAGE_ARCHIVE_SIZE_LIMIT")
    try:
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            entries = archive.infolist()
            need(0 < len(entries) <= MAX_MEMBERS + 1, "USER_DATA_PACKAGE_MEMBER_COUNT_LIMIT")
            names, total = {}, 0
            for entry in entries:
                name = member_path(entry.filename)
                need(not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16)
                     and entry.flag_bits & 1 == 0
                     and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                     "USER_DATA_PACKAGE_REGULAR_UNENCRYPTED_MEMBERS_REQUIRED")
                folded = name.casefold()
                need(folded not in names, "USER_DATA_PACKAGE_DUPLICATE_MEMBER")
                names[folded] = entry
                total += entry.file_size
                need(entry.file_size >= 0 and total <= MAX_EXPANDED_BYTES,
                     "USER_DATA_PACKAGE_EXPANDED_SIZE_LIMIT")
            need("manifest.json" in names and names["manifest.json"].filename == "manifest.json",
                 "USER_DATA_PACKAGE_MANIFEST_REQUIRED")
            manifest_entry = names["manifest.json"]
            need(manifest_entry.file_size <= MAX_MANIFEST_BYTES, "USER_DATA_PACKAGE_MANIFEST_SIZE_LIMIT")
            manifest_raw = archive.read(manifest_entry)
            manifest = document(manifest_raw)
            need(set(manifest) == {"schema_version", "package_id", "package_version", "mode_id",
                 "package_kind", "source_package", "purpose", "declared_scope", "members", "records"}
                 and manifest["schema_version"] == PACKAGE_SCHEMA
                 and manifest["purpose"] == "source_data_transport_only",
                 "USER_DATA_PACKAGE_TRANSPORT_MANIFEST_REQUIRED")
            need(mode_id(manifest["mode_id"]) == storage_mode(command), "USER_DATA_PACKAGE_MODE_CONFLICT")
            _text(manifest["package_id"], "package_id")
            _text(manifest["package_version"], "package_version", 96)
            need(manifest["package_kind"] in KINDS and type(manifest["declared_scope"]) is dict,
                 "USER_DATA_PACKAGE_DECLARED_TRANSPORT_SCOPE_REQUIRED")
            source = manifest["source_package"]
            need(type(source) is dict and set(source) == {"producer_domain", "schema_version", "id", "version"},
                 "USER_DATA_PACKAGE_EXACT_SOURCE_PACKAGE_IDENTITY_REQUIRED")
            for key, value in source.items():
                _text(value, "source_" + key)
            members, records = manifest["members"], manifest["records"]
            need(type(members) is list and 0 < len(members) <= MAX_MEMBERS
                 and type(records) is list and 0 < len(records) <= MAX_MEMBERS,
                 "USER_DATA_PACKAGE_EXACT_MEMBERS_AND_RECORDS_REQUIRED")
            inventory, declared = [], set()
            for item in members:
                need(type(item) is dict and set(item) == {"path", "bytes", "sha256", "media_type"},
                     "USER_DATA_PACKAGE_CLOSED_MEMBER_DESCRIPTOR_REQUIRED")
                name = member_path(item["path"])
                folded = name.casefold()
                need(folded != "manifest.json" and folded not in declared and folded in names
                     and names[folded].filename == name, "USER_DATA_PACKAGE_EXACT_MEMBER_SET_REQUIRED")
                declared.add(folded)
                need(type(item["bytes"]) is int and item["bytes"] >= 0
                     and item["bytes"] == names[folded].file_size
                     and type(item["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", item["sha256"]),
                     "USER_DATA_PACKAGE_MEMBER_IDENTITY_REQUIRED")
                _text(item["media_type"], "media_type", 128)
                # Read incrementally: a dishonest archive cannot make a single
                # unbounded allocation, and CRC/decompression errors fail here.
                count, sha = 0, hashlib.sha256()
                with archive.open(names[folded]) as stream:
                    while chunk := stream.read(1024 * 1024):
                        count += len(chunk)
                        need(count <= item["bytes"], "USER_DATA_PACKAGE_MEMBER_EXPANSION_CONFLICT")
                        sha.update(chunk)
                need(count == item["bytes"] and sha.hexdigest() == item["sha256"],
                     "USER_DATA_PACKAGE_MEMBER_BYTES_CONFLICT")
                inventory.append(dict(item))
            need(declared | {"manifest.json"} == set(names), "USER_DATA_PACKAGE_UNDECLARED_MEMBER")
            record_ids, identities = set(), set()
            for record in records:
                need(type(record) is dict and set(record) == {"record_id", "permanent_id", "record_version",
                     "mode_id", "source_schema_version", "member_paths", "purpose", "declared_scope"},
                     "USER_DATA_PACKAGE_CLOSED_RECORD_DESCRIPTOR_REQUIRED")
                need(record["mode_id"] == storage_mode(command), "USER_DATA_PACKAGE_RECORD_MODE_CONFLICT")
                for key in ("record_id", "permanent_id", "record_version", "source_schema_version", "purpose"):
                    _text(record[key], key)
                identity = record["permanent_id"], record["record_version"]
                need(record["record_id"] not in record_ids and identity not in identities,
                     "USER_DATA_PACKAGE_DUPLICATE_RECORD_IDENTITY")
                record_ids.add(record["record_id"])
                identities.add(identity)
                paths = record["member_paths"]
                need(type(paths) is list and paths and len(set(paths)) == len(paths)
                     and all(type(path) is str and path.casefold() in declared
                             and names[path.casefold()].filename == path for path in paths)
                     and type(record["declared_scope"]) is dict,
                     "USER_DATA_PACKAGE_RECORD_MEMBER_BINDING_REQUIRED")
    except (zipfile.BadZipFile, RuntimeError, OSError, NotImplementedError, EOFError, OverflowError):
        raise ValueError("USER_DATA_PACKAGE_VALID_BOUNDED_ZIP_REQUIRED") from None
    return ParsedPackage(raw, manifest_raw, manifest, tuple(inventory))


def public_view(value):
    if not isinstance(value,dict):return value
    result=dict(value)
    if result.get('schema_version') in (VIEW_SCHEMA.replace('/1.0','/1.1'), LIBRARY_VIEW):
        for key in ('package','shared_import'):
            if type(result.get(key)) is dict:
                def strip(v):
                    if type(v) is dict:return {k:strip(x) for k,x in v.items() if k!='mode_id'}
                    if type(v) is list:return [strip(x) for x in v]
                    return v
                original=result[key];result[key]=strip(original)
                if key=='shared_import':result['original_shared_import_sha256']=digest(original)
    return result


def disposition(request=None, *, status, reason=None, format_status="not_checked", package=None,
                recovery_available=False, no_operation=True):
    value = {"schema_version": VIEW_SCHEMA, "status": status,
             "request_id": None if request is None else request.get("request_id"),
             "mode_id": None if request is None else request.get("mode_id"),
             "format_status": format_status,
             "registration_status": "registered" if status == "registered" else
                 "unknown" if status in ("pending", "unknown") else
                 "unavailable" if status == "unavailable" else "not_started",
             "scientific_status": "not_assessed", "scientific_ready": False,
             "runtime_admission_created": False, "formal_search_runtime_enabled": False,
             "LLM_execution_enabled": False, "retry_authorized": False,
             "recovery_available": recovery_available, "no_operation": no_operation,
             "missing_requirements": [], "conclusion_ceiling": "source_package_transport_registration_only"}
    if reason is not None:
        value.update(reason=reason, field="package" if format_status == "invalid" else "registration",
                     purpose="source_data_transport_only",
                     next_action="query_original_request" if status in ("pending", "unknown") else
                         "select_a_corrected_package" if status == "rejected" else "resolve_owner_capability")
        if status == "unavailable":
            value["missing_requirements"] = [reason]
    if package is not None:
        value["package"] = package.summary if isinstance(package, ParsedPackage) else package
    if request is not None and request.get('schema_version','').endswith('/1.1'):
        value['schema_version']=VIEW_SCHEMA.replace('/1.0','/1.1');value.pop('mode_id',None);value['collection']='canonical_material'
        for key in ('project_id','assessment_session_id','filename'):value[key]=request.get(key)
    if request is not None and request.get('schema_version') in (LIBRARY_UPLOAD, LIBRARY_RECOVER):
        value['schema_version'] = LIBRARY_VIEW
        value.pop('mode_id', None)
        value.update(package_kind=request.get('package_kind'), filename=request.get('filename'))
    return value


def _prepare_shared_package(command, pool, resources):
    raw = base64.b64decode(command["package_base64"], validate=True)
    need(0 < len(raw) <= MAX_PACKAGE_BYTES, "USER_DATA_PACKAGE_ARCHIVE_SIZE_LIMIT")
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        expanded = sum(info.file_size for info in archive.infolist())
        need(expanded <= MAX_EXPANDED_BYTES, "USER_DATA_PACKAGE_EXPANDED_SIZE_LIMIT")
        resources.enter_context(pool.broker.raw_bytes(len(raw) + expanded))
        info = archive.getinfo("manifest.json")
        need(info.file_size <= MAX_MANIFEST_BYTES, "USER_DATA_PACKAGE_MANIFEST_SIZE_LIMIT")
        manifest = document(archive.read(info))
    if command.get('schema_version') in (UPLOAD_SCHEMA.replace('/1.0','/1.1'), LIBRARY_UPLOAD):
        from shared_evidence_pool_r1.internal_removal_package_r1 import compatible
        from shared_evidence_pool_r1.portable_library_package import SCHEMA as PORTABLE, RULES_SCHEMA, package_kind
        schema = manifest.get('schema_version')
        if schema in ('mas-evidence-batch/1.1', 'mas-evidence-batch/1.2'):
            kind = 'materials'
        elif schema == RULES_SCHEMA and manifest.get('package_kind') == 'removal_disposal':
            kind = 'removal_disposal'
        elif schema == 'mas-service-package/1.0':
            kind = manifest.get('package_kind')
        elif schema == PORTABLE:
            kind = package_kind(manifest)
        elif compatible(manifest):
            kind = 'removal_disposal'
        else:
            kind = None
        need(kind is not None, 'USER_DATA_PACKAGE_DECLARED_LIBRARY_MANIFEST_REQUIRED')
        need(command.get('package_kind', kind) == kind, 'USER_DATA_PACKAGE_UPLOAD_KIND_MISMATCH')
        return pool.parse_batch(raw)
    from shared_evidence_pool_r1.batch_contract import parse_batch, from_legacy
    if manifest.get("schema_version") == PACKAGE_SCHEMA:
        return from_legacy(_parse_package_raw(command, raw), validate_static=pool.validate_static)
    reader = pool.reader(storage_mode(command))
    return parse_batch(raw, mode_id=storage_mode(command), validate_static=pool.validate_static,
                       read_existing_attachment=lambda ref: reader.get_attachment(ref["sha256"]))


def dispatch_library_upload(pool, command, *, recover=False):
    """Import or observe one installation-wide request on the original pool writer."""
    request = command['request_id']
    broker = pool.broker
    pool.replay('recover_shared_evidence_import')
    try:
        retained = broker.writer_call(pool.writer.recover_library_import_metadata, request)
    except ValueError as error:
        if str(error) != 'POOL_ORIGINAL_LIBRARY_IMPORT_SCOPE_CHANGED':
            raise
        return 409, disposition(command, status='rejected', reason='USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT', no_operation=True)
    if retained is not None:
        receipt = retained['receipt']
        if not recover and receipt.get('original_request_sha256') != digest(command):
            return 409, disposition(command, status='rejected', reason='USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT', no_operation=True)
        command = retained['command']
    elif recover:
        return 404, disposition(command, status='unknown', reason='USER_DATA_PACKAGE_ORIGINAL_OPERATION_NOT_FOUND', recovery_available=True)
    else:
        from material_pipeline_r1.resources import ResourceUnavailable
        with ExitStack() as resources:
            try:
                package = _prepare_shared_package(command, pool, resources)
            except (ValueError, KeyError, TypeError, zipfile.BadZipFile, ResourceUnavailable) as error:
                unavailable = isinstance(error, ResourceUnavailable)
                result = disposition(command, status='unavailable' if unavailable else 'rejected',
                    reason=public_reason(error), format_status='not_checked' if unavailable else 'invalid', no_operation=True)
                findings = getattr(error, 'validation_findings', getattr(error, 'issues', None))
                if findings is not None:
                    result['validation_findings'] = findings
                return (503 if unavailable else 422), result
            try:
                receipt = broker.writer_call(pool.writer.import_package, request, package,
                    original_request_sha256=digest(command), original_request_metadata={
                        'command': {key: value for key, value in command.items() if key != 'package_base64'},
                        'owner_scope': None})
            except Exception as error:
                refused = isinstance(error, ValueError) and getattr(error, 'shared_pool_no_new_commit', False)
                return (409 if refused else 503), disposition(command, status='rejected' if refused else 'unknown',
                    reason=public_reason(error), format_status='valid', no_operation=refused, recovery_available=not refused)
    result = disposition(command, status='registered', format_status='valid', package=receipt['package_identity'],
                         recovery_available=True, no_operation=False)
    result.update(shared_import=receipt, shared_import_status='committed', project_binding_status='not_bound',
                  owning_store='original_shared_pool', original_command_sha256=receipt['original_request_sha256'])
    return 200, result


class _VerifiedOriginalOwnerSessionJournal:
    """Package-only scope view on one qualified original journal's resources.

    An original application event supplies an already-created genuine Entry.
    No HTTP field can choose it. The base qualification stays byte-identical;
    a separate package-only session binding records the Owner-exported scope.
    """
    def __init__(self, *, original_journal, existing_original_entry):
        need(type(original_journal) is OriginalStoreOptimizationJournal,
             "USER_DATA_PACKAGE_GENUINE_BASE_JOURNAL_REQUIRED")
        original_journal._guard()
        self._source_journal, self.entry = original_journal, existing_original_entry
        self.owner, self.db, self.mutex = original_journal.owner, original_journal.db, original_journal.mutex
        self.authority, self.fixture_only = original_journal.authority, original_journal.fixture_only
        self._transaction = original_journal._transaction
        self._scope = canonical(self.entry.project["scope"]).decode("utf-8")
        self._project_scope_raw = self.entry.project_scope_raw
        self._guard()
        self._owner_binding = {"schema_version": "mas-user-package-original-owner-session-binding/1.0",
            "source_owner_binding": original_journal._owner_binding,
            "owner_exported_session_scope": self.entry.project["scope"],
            "scope_origin": "genuine_original_Entry_on_same_qualified_Store",
            "scientific_qualification_created": False, "fixture_only": self.fixture_only}

    def _guard(self):
        original = self._source_journal
        original._guard()
        entry = self.entry
        need(type(entry) is original._entry_class and type(entry)._same_original_store is original._entry_guard
             and entry.owner is self.owner is original.owner and entry.db is self.db is original.db
             and entry.mutex is self.mutex is original.mutex
             and entry.project_scope_raw == self._project_scope_raw
             and canonical(entry.project["scope"]).decode("utf-8") == self._scope
             and entry.project["scope"].get("mode_id") == original.entry.project["scope"].get("mode_id"),
             "USER_DATA_PACKAGE_GENUINE_SAME_OWNER_SESSION_REQUIRED")
        original._entry_guard(entry)
        cap = original.authority.policy.get("user_data_package_import", {})
        need((hasattr(original.authority,'_installed_runtime') and cap.get('enabled') is True
              and entry.project==original.authority._installed_runtime.lifecycle.original_project_scope)
             or cap.get("scope_binding") == "same_qualified_original_owner_session",
             "USER_DATA_PACKAGE_DYNAMIC_SESSION_CAPABILITY_UNBOUND")

    def _authorize(self, operation):
        self._guard()
        need(operation in ("read_material_intake_operation", "commit_material_intake_operation"),
             "USER_DATA_PACKAGE_SESSION_SCOPE_PACKAGE_OPERATIONS_ONLY")
        self._source_journal._authorize(operation)
        return self._owner_binding

    def _operation(self, operation, key):
        return OriginalStoreOptimizationJournal._operation(self, operation, key)

    def _insert(self, kind, record_id, payload, state):
        return OriginalStoreOptimizationJournal._insert(self, kind, record_id, payload, state)


class OriginalStoreUserDataPackageOperations:
    """Borrow the existing journal, original transaction and shared writer.

    Dynamic request IDs are covered by a current Root capability at the exact
    Owner/session/Mode scope. They are deliberately not static grain selections.
    """

    def __init__(self, *, journal, shared_broker):
        need(type(journal) in (OriginalStoreOptimizationJournal, _VerifiedOriginalOwnerSessionJournal),
             "USER_DATA_PACKAGE_ORIGINAL_JOURNAL_REQUIRED")
        self.journal, self.shared_broker = journal, shared_broker
        self.fixture_only = journal.fixture_only
        self._guard()

    def _guard(self):
        journal = self.journal
        journal._guard()
        capability = journal.authority.policy.get("user_data_package_import")
        installed=hasattr(journal.authority,'_installed_runtime')
        if installed:
            need(type(capability) is dict and capability.get('enabled') is True
                 and journal.entry.project==journal.authority._installed_runtime.lifecycle.original_project_scope,
                 'USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND')
            journal._authorize('read_material_intake_operation')
            capability=dict(schema_version='mas-user-data-package-owner-capability/1.1',enabled=True,
                collection='canonical_material',supported_service_codec='mas-internal-removal-service-package/1.0',owner_scope=journal.entry.project['scope'],
                allowed_actions=list(ACTIONS),package_schema_version='mas-evidence-batch/1.2',
                scientific_execution=False,runtime_admission_created=False,fixture_only=False)
        else:need(type(capability) is dict and capability.get("schema_version") == CAPABILITY_SCHEMA
             and capability.get("enabled") is True
             and capability.get("purpose") == "source_data_transport_only"
             and capability.get("scientific_execution") is False
             and capability.get("runtime_admission_created") is False
             and capability.get("fixture_only") is self.fixture_only
             and capability.get("allowed_actions") == list(ACTIONS)
             and capability.get("package_schema_version") in (PACKAGE_SCHEMA,"mas-evidence-batch/1.1")
             and (capability.get("scope_binding", "exact_owner_scopes") == "same_qualified_original_owner_session"
                  or journal.entry.project["scope"] in capability.get("owner_scopes", []))
             and journal.entry.project["scope"].get("mode_id") in capability.get("mode_ids", [])
             and type(capability.get("allowed_source_packages")) is list,
             "USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND")
        if not self.fixture_only:
            journal.authority.replay()
            executing, root = Path(__file__).resolve(), journal.authority.root.resolve()
            need(executing.is_relative_to(root), "USER_DATA_PACKAGE_SOURCE_ORIGIN_UNBOUND")
            relative = executing.relative_to(root).as_posix()
            refs = [item for item in journal.authority.policy.get("source_files", [])
                    if item.get("relative_path") == relative]
            need(len(refs) == 1, "USER_DATA_PACKAGE_SOURCE_NOT_CURRENTLY_BOUND")
            raw = journal.authority.sources.raw.get(relative)
            need(type(raw) is bytes and len(raw) == refs[0]["bytes"]
                 and hashlib.sha256(raw).hexdigest() == refs[0]["sha256"],
                 "USER_DATA_PACKAGE_BOUND_SOURCE_CHANGED")
        return capability

    def _historical_owner_binding(self, saved, record_sha256):
        """Read one exact original package under current authority, never old authority.

        This is the same current-authorization/exact-grant/retained-policy
        pattern used by the existing lifecycle diagnostic reader. It neither
        changes an old binding nor makes that binding an active capability.
        """
        journal = self.journal
        current = journal._authorize("read_material_intake_operation")
        capability = self._guard()
        authority = journal.authority
        scope = journal.entry.project["scope"]
        need(type(saved) is dict and set(saved) == {"schema_version", "record_id", "transport_binding",
             "summary", "manifest", "archive_base64", "owner_scope", "owner_binding", "scientific_ready",
             "runtime_admission_created", "fixture_only"}
             and saved["fixture_only"] is self.fixture_only
             and saved["owner_scope"] == scope and saved["scientific_ready"] is False
             and saved["runtime_admission_created"] is False
             and digest(saved) == record_sha256,
             "USER_DATA_PACKAGE_HISTORICAL_RECORD_BYTES_CHANGED")
        grants = authority.policy.get("historical_user_data_package_bindings", [])
        need(type(grants) is list and all(type(item) is dict for item in grants),
             "USER_DATA_PACKAGE_HISTORICAL_BINDING_LIST_REQUIRED")
        matches = [item for item in grants if item.get("record_id") == saved["record_id"]]
        need(len(matches) == 1, "USER_DATA_PACKAGE_HISTORICAL_RECORD_NOT_EXACTLY_GRANTED")
        grant = matches[0]
        need(set(grant) == {"schema_version", "record_id", "record_sha256", "owner_scope", "package_identity",
             "transport_binding_sha256", "saved_owner_binding", "allowed_operations"}
             and grant["schema_version"] == "mas-user-data-package-historical-binding/1.0"
             and grant["allowed_operations"] == ["read_user_data_package", "recover_user_data_package"],
             "USER_DATA_PACKAGE_EXACT_HISTORICAL_READ_GRANT_REQUIRED")
        identity = {key: saved["transport_binding"].get(key)
                    for key in ("mode_id", "package_id", "package_version")}
        need(grant["owner_scope"] == scope and grant["package_identity"] == identity
             and identity["mode_id"] == scope.get("mode_id")
             and saved["record_id"] == "mas-user-data-package:sha256:" + digest(identity)
             and all(saved["manifest"].get(key) == saved["summary"].get(key) == value
                     for key, value in identity.items())
             and grant["record_sha256"] == record_sha256
             and grant["transport_binding_sha256"] == digest(saved["transport_binding"])
             and canonical(grant["saved_owner_binding"]) == canonical(saved["owner_binding"]),
             "USER_DATA_PACKAGE_HISTORICAL_IDENTITY_OR_OWNER_CHANGED")

        def source_owner(binding):
            need(type(binding) is dict, "USER_DATA_PACKAGE_HISTORICAL_OWNER_BINDING_REQUIRED")
            if binding.get("schema_version") == "mas-user-package-original-owner-session-binding/1.0":
                need(set(binding) == {"schema_version", "source_owner_binding", "owner_exported_session_scope",
                     "scope_origin", "scientific_qualification_created", "fixture_only"}
                     and binding["owner_exported_session_scope"] == scope
                     and binding["scope_origin"] == "genuine_original_Entry_on_same_qualified_Store"
                     and binding["scientific_qualification_created"] is False
                     and binding["fixture_only"] is self.fixture_only,
                     "USER_DATA_PACKAGE_HISTORICAL_GENUINE_SESSION_SCOPE_CHANGED")
                binding = binding["source_owner_binding"]
            else:
                need(binding.get("owner_scope") == scope,
                     "USER_DATA_PACKAGE_HISTORICAL_OWNER_SCOPE_CHANGED")
            need(type(binding) is dict and set(binding) == {"policy_ref", "owner_scope", "original_owner_binding", "fixture_only"}
                 and binding["fixture_only"] is self.fixture_only,
                 "USER_DATA_PACKAGE_HISTORICAL_SOURCE_OWNER_CHANGED")
            original = binding["original_owner_binding"]
            need(type(original) is dict and set(original) == {"policy_ref", "qualification_ref", "owner_scope"}
                 and original["owner_scope"] == binding["owner_scope"]
                 and original["policy_ref"] == original["qualification_ref"],
                 "USER_DATA_PACKAGE_HISTORICAL_ORIGINAL_OWNER_CHANGED")
            return binding

        previous_owner, current_owner = source_owner(saved["owner_binding"]), source_owner(current)
        need(previous_owner["owner_scope"] == current_owner["owner_scope"],
             "USER_DATA_PACKAGE_HISTORICAL_SOURCE_SCOPE_CHANGED")

        def retained_policy(reference):
            need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"}
                 and type(reference["relative_path"]) is str
                 and not reference["relative_path"].startswith("/") and ":" not in reference["relative_path"]
                 and "\\" not in reference["relative_path"]
                 and all(part not in ("", ".", "..") for part in reference["relative_path"].split("/"))
                 and type(reference["bytes"]) is int and reference["bytes"] > 0
                 and type(reference["sha256"]) is str and re.fullmatch(r"[0-9a-f]{64}", reference["sha256"]),
                 "USER_DATA_PACKAGE_EXACT_HISTORICAL_POLICY_REF_REQUIRED")
            aliases = authority.policy.get("historical_user_data_package_policy_aliases", [])
            need(type(aliases) is list and all(type(item) is dict and set(item) == {"original_ref", "retained_ref"}
                     for item in aliases), "USER_DATA_PACKAGE_EXACT_HISTORICAL_POLICY_ALIASES_REQUIRED")
            matches = [item for item in aliases if item["original_ref"] == reference]
            need(len(matches) <= 1, "USER_DATA_PACKAGE_HISTORICAL_POLICY_ALIAS_AMBIGUOUS")
            retained = reference if not matches else matches[0]["retained_ref"]
            need(type(retained) is dict and set(retained) == {"relative_path", "bytes", "sha256"}
                 and retained["bytes"] == reference["bytes"] and retained["sha256"] == reference["sha256"]
                 and type(retained["relative_path"]) is str and not retained["relative_path"].startswith("/")
                 and ":" not in retained["relative_path"] and "\\" not in retained["relative_path"]
                 and all(part not in ("", ".", "..") for part in retained["relative_path"].split("/")),
                 "USER_DATA_PACKAGE_HISTORICAL_POLICY_ALIAS_BYTES_CHANGED")
            need(len([item for item in authority.policy.get("source_files", []) if type(item) is dict
                      and all(item.get(key) == retained[key] for key in ("relative_path", "bytes", "sha256"))]) == 1,
                 "USER_DATA_PACKAGE_HISTORICAL_POLICY_NOT_CURRENTLY_RETAINED")
            raw = authority.sources.raw.get(retained["relative_path"])
            need(type(raw) is bytes and len(raw) == reference["bytes"]
                 and hashlib.sha256(raw).hexdigest() == reference["sha256"],
                 "USER_DATA_PACKAGE_HISTORICAL_POLICY_BYTES_CHANGED")
            value = document(raw)
            need(value.get("issuer") == authority.policy["issuer"] and value.get("fixture_only") is False
                 and value.get("formal_search_enabled") is False and value.get("LLM_execution") is False,
                 "USER_DATA_PACKAGE_HISTORICAL_ROOT_POLICY_REQUIRED")
            return value

        old_pipeline = retained_policy(previous_owner["policy_ref"])
        old_original = retained_policy(previous_owner["original_owner_binding"]["policy_ref"])
        current_original = authority.original.policy
        base_scope = previous_owner["owner_scope"]
        need(old_pipeline.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
             and old_pipeline.get("decision") == "accepted_exact_pipeline_original_store_use"
             and old_pipeline.get("original_eight_agent_policy_ref") == previous_owner["original_owner_binding"]["policy_ref"]
             and base_scope in old_pipeline.get("owner_scopes", [])
             and "read_material_intake_operation" in old_pipeline.get("allowed_operations", [])
             and old_original.get("schema_version") == "structure-mas-eight-agent-owner-use/1.0"
             and old_original.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
             and old_original.get("mode_id") == current_original.get("mode_id") == scope.get("mode_id")
             and old_original.get("workflow_path") == current_original.get("workflow_path") == "path_b"
             and old_original.get("original_store") == current_original.get("original_store") == journal.entry.project["store"]
             and old_original.get("project_id") == current_original.get("project_id") == journal.entry.project["project_id"]
             and old_original.get("role_mapping") == current_original.get("role_mapping")
             and base_scope in old_original.get("owner_scopes", [old_original.get("owner_scope")]),
             "USER_DATA_PACKAGE_HISTORICAL_POLICY_SCOPE_CHANGED")
        namespace = {key: saved["manifest"]["source_package"][key] for key in ("producer_domain", "schema_version")}
        old_capability = old_pipeline.get("user_data_package_import", {})
        need(old_capability.get("schema_version") == CAPABILITY_SCHEMA and old_capability.get("enabled") is True
             and old_capability.get("purpose") == "source_data_transport_only"
             and old_capability.get("scientific_execution") is False
             and old_capability.get("runtime_admission_created") is False
             and old_capability.get("fixture_only") is self.fixture_only
             and old_capability.get("allowed_actions") == list(ACTIONS)
             and old_capability.get("package_schema_version") in (PACKAGE_SCHEMA,"mas-evidence-batch/1.1")
             and identity["mode_id"] in old_capability.get("mode_ids", [])
             and namespace in old_capability.get("allowed_source_packages", [])
             and namespace in capability["allowed_source_packages"]
             and (scope == base_scope and scope in old_capability.get("owner_scopes", [])
                  or old_capability.get("scope_binding") == "same_qualified_original_owner_session"),
             "USER_DATA_PACKAGE_HISTORICAL_OR_CURRENT_PACKAGE_USE_UNBOUND")
        # Recheck the current native-protected authority after consuming the
        # already-held metadata. No historical object is activated or rewritten.
        self._guard()
        return saved["owner_binding"]

    def _source_record_owner(self, record, record_key, saved=None):
        """An old alias must be the complete original row of its granted package."""
        journal = self.journal
        need(record.get("fixture_only") is self.fixture_only,
             "USER_DATA_PACKAGE_SOURCE_ALIAS_OWNER_CHANGED")
        if record.get("owner_binding") == journal._owner_binding:
            return True
        identity = record.get("package_identity")
        need(type(identity) is dict and set(identity) == {"mode_id", "package_id", "package_version"}
             and identity["mode_id"] == journal.entry.project["scope"].get("mode_id"),
             "USER_DATA_PACKAGE_HISTORICAL_SOURCE_PACKAGE_IDENTITY_CHANGED")
        if saved is None:
            saved = self._load("mas-user-data-package:sha256:" + digest(identity))
        need(saved is not None, "USER_DATA_PACKAGE_SOURCE_ALIAS_PACKAGE_MISSING")
        need(saved["record_id"] == "mas-user-data-package:sha256:" + digest(identity)
             and all(saved["transport_binding"].get(key) == value for key, value in identity.items()),
             "USER_DATA_PACKAGE_HISTORICAL_SOURCE_PACKAGE_IDENTITY_CHANGED")
        members = {item["path"]: item for item in saved["transport_binding"]["members"]}
        source = saved["manifest"]["source_package"]
        matches = [item for item in saved["manifest"]["records"] if digest({
            "mode_id": identity["mode_id"], "producer_domain": source["producer_domain"],
            "source_schema_version": item["source_schema_version"], "permanent_id": item["permanent_id"],
            "record_version": item["record_version"]}) == record_key]
        need(len(matches) == 1, "USER_DATA_PACKAGE_HISTORICAL_SOURCE_RECORD_NOT_IN_PACKAGE")
        item = matches[0]
        expected = {"schema_version": "mas-user-data-package-source-record/1.0",
            "binding": {"record": item, "members": [members[path] for path in item["member_paths"]]},
            "owner_binding": saved["owner_binding"], "package_identity": identity, "source_package": source,
            "fixture_only": saved["fixture_only"], "scientific_ready": False}
        need(canonical(record) == canonical(expected), "USER_DATA_PACKAGE_HISTORICAL_SOURCE_RECORD_CHANGED")
        return True

    def _load(self, record_id):
        journal = self.journal
        row = journal.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
            (journal._scope, KIND, record_id)).fetchone()
        if row is None:
            return None
        saved = _document(row[0])
        need(saved.get("schema_version") == "mas-original-user-data-package/1.0"
             and saved.get("record_id") == record_id
             and saved.get("owner_scope") == journal.entry.project["scope"]
             and saved.get("fixture_only") is self.fixture_only
             and saved.get("scientific_ready") is False and saved.get("runtime_admission_created") is False,
             "USER_DATA_PACKAGE_SAVED_OWNER_BINDING_CHANGED")
        if saved.get("owner_binding") != journal._owner_binding:
            self._historical_owner_binding(saved, hashlib.sha256(row[0]).hexdigest())
        return saved

    @staticmethod
    def _response(request, saved):
        value = disposition(request, status="registered", format_status="valid", package=saved["summary"],
                            recovery_available=True, no_operation=False)
        value.update(record_id=saved["record_id"], record_sha256=digest(saved), owning_store="original",
                     source_provenance_status="declared_not_scientifically_verified", fixture_only=saved["fixture_only"])
        value["missing_requirements"] = ["DOMAIN_OWNER_SCIENTIFIC_QUALIFICATION_REQUIRED"]
        return value

    def register(self, command, package):
        self._write_entered = False
        self._guard()
        journal = self.journal
        need(self.shared_broker._writer_thread == threading.get_ident(),
             "USER_DATA_PACKAGE_EXISTING_SHARED_WRITER_REQUIRED")
        with journal.mutex:
            journal._authorize("commit_material_intake_operation")
            cap = self._guard()
            need(storage_mode(command) == journal.entry.project["scope"]["mode_id"] == package.identity["mode_id"],
                 "USER_DATA_PACKAGE_OWNER_MODE_CONFLICT")
            source = package.manifest["source_package"]
            need({"producer_domain": source["producer_domain"], "schema_version": source["schema_version"]}
                 in cap["allowed_source_packages"], "USER_DATA_PACKAGE_SOURCE_NAMESPACE_UNBOUND")
            identity = package.transport_binding
            request = canonical({"schema_version": UPLOAD_SCHEMA, "request_id": command["request_id"],
                "mode_id": storage_mode(command), "filename": command["filename"], "transport_binding": identity})
            old = journal._operation(OP, command["request_id"])
            if old is not None:
                need(old[0] == request, "USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT")
                response = _document(old[1])
                saved = self._load(response["record_id"])
                need(saved is not None and saved["transport_binding"] == identity
                     and response == self._response(command, saved), "USER_DATA_PACKAGE_SAVED_OPERATION_CONFLICT")
                return response
            record_id = "mas-user-data-package:sha256:" + digest(package.identity)
            saved = self._load(record_id)
            if saved is not None:
                need(saved["transport_binding"] == identity, "USER_DATA_PACKAGE_VERSION_IMMUTABILITY_CONFLICT")
            else:
                saved = {"schema_version": "mas-original-user-data-package/1.0", "record_id": record_id,
                    "transport_binding": identity, "summary": package.summary,
                    "manifest": package.manifest, "archive_base64": command["package_base64"],
                    "owner_scope": journal.entry.project["scope"], "owner_binding": journal._owner_binding,
                    "scientific_ready": False, "runtime_admission_created": False, "fixture_only": self.fixture_only}
            source_records = []
            by_path = {item["path"]: item for item in package.inventory}
            for record in package.manifest["records"]:
                key = digest({"mode_id": package.identity["mode_id"], "producer_domain": source["producer_domain"],
                    "source_schema_version": record["source_schema_version"],
                    "permanent_id": record["permanent_id"], "record_version": record["record_version"]})
                binding = {"record": record, "members": [by_path[path] for path in record["member_paths"]]}
                row = journal.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
                    (journal._scope, SOURCE_RECORD_KIND, key)).fetchone()
                if row is not None:
                    old_source = _document(row[0])
                    self._source_record_owner(old_source, key)
                    need(old_source.get("binding") == binding,
                         "USER_DATA_PACKAGE_SOURCE_RECORD_VERSION_CONFLICT")
                else:
                    source_records.append((key, {"schema_version": "mas-user-data-package-source-record/1.0",
                        "binding": binding, "owner_binding": journal._owner_binding,
                        "package_identity": package.identity, "source_package": source,
                        "fixture_only": self.fixture_only, "scientific_ready": False}))
            response = self._response(command, saved)
            self._write_entered = True
            with journal._transaction(journal.owner):
                if self._load(record_id) is None:
                    journal._insert(KIND, record_id, canonical(saved), "IMMUTABLE_USER_SOURCE_PACKAGE")
                for key, source_record in source_records:
                    journal._insert(SOURCE_RECORD_KIND, key, canonical(source_record), "IMMUTABLE_SOURCE_RECORD_BINDING")
                journal.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (journal._scope, OP, command["request_id"], request, canonical(response)))
            journal._guard()
            return _document(canonical(response))

    def recover(self, command):
        self._guard()
        journal = self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            need(storage_mode(command) == journal.entry.project["scope"]["mode_id"],
                 "USER_DATA_PACKAGE_OWNER_MODE_CONFLICT")
            old = journal._operation(OP, command["request_id"])
            if old is None:
                return disposition(command, status="unknown", reason="USER_DATA_PACKAGE_ORIGINAL_OPERATION_NOT_FOUND",
                                   recovery_available=True, no_operation=True)
            request, response = _document(old[0]), _document(old[1])
            need(request["request_id"] == command["request_id"] and storage_mode(request) == storage_mode(command),
                 "USER_DATA_PACKAGE_RECOVERY_IDENTITY_CONFLICT")
            saved = self._load(response["record_id"])
            need(saved is not None and saved["transport_binding"] == request["transport_binding"]
                 and response == self._response(command, saved), "USER_DATA_PACKAGE_SAVED_OPERATION_CONFLICT")
            raw = base64.b64decode(saved["archive_base64"], validate=True)
            binding = saved["transport_binding"]
            need(len(raw) == binding["archive_bytes"]
                 and hashlib.sha256(raw).hexdigest() == binding["archive_sha256"],
                 "USER_DATA_PACKAGE_SAVED_ARCHIVE_CHANGED")
            journal._guard()
            return response

    def bind_shared_import(self, command, receipt, *, source_input_readiness=None):
        """Metadata link only, after the independent shared import committed.

        This original transaction never copies source/archive bytes back into
        each project's result Store. The upload request ID/command stay exact.
        """
        self._write_entered = False
        self._guard()
        journal = self.journal
        need(self.shared_broker._writer_thread == threading.get_ident(), "USER_DATA_PACKAGE_EXISTING_SHARED_WRITER_REQUIRED")
        need(receipt.get("original_request_sha256") == digest(command)
             and receipt["package_identity"]["mode_id"] == storage_mode(command) == _entry_storage_key(journal.entry),
             "SHARED_POOL_ORIGINAL_UPLOAD_COMMAND_OR_MODE_CHANGED")
        with journal.mutex:
            journal._authorize("commit_material_intake_operation")
            prior = journal._operation(SHARED_OP, command["request_id"])
            if prior is not None:
                need(prior[0] == canonical(command), "USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT")
                return self.recover_shared_binding({"mode_id": storage_mode(command), "request_id": command["request_id"]})
            body = {"schema_version": "mas-original-shared-evidence-project-binding/1.0", "shared_import": receipt,
                    "owner_scope": journal.entry.project["scope"], "owner_binding": journal._owner_binding,
                    "fixture_only": self.fixture_only, "scientific_ready": False, "runtime_admission_created": False}
            raw = canonical(body)
            record_id = "mas-shared-evidence-project-binding:sha256:" + hashlib.sha256(raw).hexdigest()
            result = disposition(command, status="registered", format_status="valid", package=receipt["package_identity"],
                                 recovery_available=True, no_operation=False)
            result.update(record_id=record_id, record_sha256=hashlib.sha256(raw).hexdigest(), owning_store="original",
                          shared_import=receipt, shared_import_status="committed", project_binding_status="bound",
                          fixture_only=self.fixture_only)
            if source_input_readiness is not None:
                result['source_input_readiness']=source_input_readiness
            self._write_entered = True
            with journal._transaction(journal.owner):
                old = journal.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                         (journal._scope, SHARED_KIND, record_id)).fetchone()
                need(old is None or old == (raw, "IMMUTABLE_SHARED_EVIDENCE_BINDING"), "SHARED_POOL_PROJECT_BINDING_BYTES_CONFLICT")
                if old is None:
                    journal._insert(SHARED_KIND, record_id, raw, "IMMUTABLE_SHARED_EVIDENCE_BINDING")
                journal.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                                   (journal._scope, SHARED_OP, command["request_id"], canonical(command), canonical(result)))
                if hasattr(journal.authority,'_installed_runtime'):
                    # The original1.1 Entry guard is an outside-transaction
                    # boundary; the original transaction retains its resources.
                    journal.authority.replay()
                else:self._guard();journal._authorize("commit_material_intake_operation")
            self._guard();journal._authorize("commit_material_intake_operation")
            return result

    def recover_shared_binding(self, command):
        self._guard()
        journal = self.journal
        need(storage_mode(command) == _entry_storage_key(journal.entry), "USER_DATA_PACKAGE_OWNER_MODE_CONFLICT")
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            prior = journal._operation(SHARED_OP, command["request_id"])
            if prior is None:
                return None
            request, response = _document(prior[0]), _document(prior[1])
            need(request["request_id"] == command["request_id"] and storage_mode(request) == storage_mode(command),
                 "SHARED_POOL_PROJECT_OPERATION_IDENTITY_CHANGED")
            row = journal.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                     (journal._scope, SHARED_KIND, response["record_id"])).fetchone()
            need(row is not None and row[1] == "IMMUTABLE_SHARED_EVIDENCE_BINDING"
                 and hashlib.sha256(row[0]).hexdigest() == response["record_sha256"], "SHARED_POOL_PROJECT_BINDING_BYTES_CHANGED")
            saved = _document(row[0])
            need(saved["owner_scope"] == journal.entry.project["scope"]
                 and saved["shared_import"] == response["shared_import"],
                 "SHARED_POOL_PROJECT_BINDING_OWNER_CONTINUATION_REQUIRED")
            binding_matches = saved['owner_binding'] == journal._owner_binding
            installed = getattr(journal.authority, '_installed_runtime', None)
            if not binding_matches and installed is not None:
                # Current read permission covers the same original persisted
                # data; a prior software-policy ref remains provenance, not a grant.
                old=dict(saved['owner_binding']);current=dict(journal._owner_binding)
                if set(old)==set(current)=={'policy_ref','owner_scope','fixture_only','original_owner_binding'}:
                    old.pop('policy_ref');current.pop('policy_ref')
                    old['original_owner_binding']=dict(old['original_owner_binding']);current['original_owner_binding']=dict(current['original_owner_binding'])
                    old['original_owner_binding'].pop('policy_ref',None);current['original_owner_binding'].pop('policy_ref',None)
                    binding_matches = old == current or self._shared_binding_continuity_matches(installed, old, current)
            need(binding_matches, "SHARED_POOL_PROJECT_BINDING_OWNER_CONTINUATION_REQUIRED")
            return response

    def _shared_binding_continuity_matches(self, installed, old, current):
        choice = installed.legacy_append_request_reader
        continuity = installed.lifecycle.store_continuity
        if choice is None or continuity is None or old['fixture_only'] is not False or current['fixture_only'] is not False:
            return False
        old_owner, current_owner = old['original_owner_binding'], current['original_owner_binding']
        old_context, current_context = old_owner.get('run_context'), current_owner.get('run_context')
        before, after = old_owner.get('original_store'), continuity['after']
        scope = self.journal.entry.project['scope']
        if (old['owner_scope'] != scope or current['owner_scope'] != scope
                or type(old_context) is not dict or type(current_context) is not dict
                or continuity['projects'].get(scope['project_id']) != current_context.get('project_creation_receipt_ref')
                or before not in installed.historical_project_stores() or old_context.get('original_store') != before
                or current_owner.get('original_store') != after or current_context.get('original_store') != after):
            return False
        old_owner['original_store'] = after
        old_owner['run_context'] = {**old_context, 'original_store': after}
        if old != current:
            return False
        accepted = installed.lifecycle.verify_store_successor_for_reader(
            self.journal.owner, format=choice['format'], continuity_ref=choice['continuity_ref'])
        need(accepted == {'store_id': choice['successor_store_id'], 'native_database': choice['native_database'],
                          'continuity_ref': choice['continuity_ref']} and choice['native_database'] == after,
             'SHARED_POOL_PROJECT_BINDING_OWNER_CONTINUATION_REQUIRED')
        installed._read(choice['continuity_ref'])
        return True

    def saved_publications(self):
        """Explicit Owner startup read; HTTP reads never call this method."""
        self._guard()
        journal = self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            rows = journal.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? ORDER BY rowid",
                (journal._scope, OP)).fetchall()
            results = []
            for raw_request, raw_response in rows:
                request, response = _document(raw_request), _document(raw_response)
                saved = self._load(response["record_id"])
                need(saved is not None and storage_mode(request) == journal.entry.project["scope"]["mode_id"]
                     and request["transport_binding"] == saved["transport_binding"]
                     and response == self._response(request, saved), "USER_DATA_PACKAGE_SAVED_OPERATION_CONFLICT")
                results.append(response)
            for (raw_request,) in journal.db.execute('SELECT request FROM operations WHERE scope=? AND op=? ORDER BY rowid',(journal._scope,SHARED_OP)):
                results.append(self.recover_shared_binding(_document(raw_request)))
            return results

    def resolve_registered_record(self, *, package_id, package_version, member_record_id, member_sha256):
        """Exact Owner-side source lookup, without a path or a latest selector.

        The returned bytes are transport evidence only. The existing domain
        Owner must still match an admitted release and its permitted use.
        """
        self._guard()
        for name, value in (("package_id", package_id), ("package_version", package_version),
                            ("member_record_id", member_record_id)):
            _text(value, name)
        need(type(member_sha256) is str and re.fullmatch(r"[0-9a-f]{64}", member_sha256),
             "USER_DATA_PACKAGE_EXACT_MEMBER_HASH_REQUIRED")
        journal = self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            identity = {"mode_id": journal.entry.project["scope"]["mode_id"],
                        "package_id": package_id, "package_version": package_version}
            record_id = "mas-user-data-package:sha256:" + digest(identity)
            saved = self._load(record_id)
            need(saved is not None, "USER_DATA_PACKAGE_EXACT_REGISTERED_PACKAGE_NOT_FOUND")
            records = [row for row in saved["manifest"]["records"] if row["record_id"] == member_record_id]
            need(len(records) == 1, "USER_DATA_PACKAGE_EXACT_REGISTERED_RECORD_NOT_FOUND")
            record = records[0]
            members = [row for row in saved["transport_binding"]["members"]
                       if row["path"] in record["member_paths"] and row["sha256"] == member_sha256]
            need(len(members) == 1, "USER_DATA_PACKAGE_EXACT_RECORD_MEMBER_HASH_CONFLICT")
            member = members[0]
            raw_archive = base64.b64decode(saved["archive_base64"], validate=True)
            need(len(raw_archive) == saved["transport_binding"]["archive_bytes"]
                 and hashlib.sha256(raw_archive).hexdigest() == saved["transport_binding"]["archive_sha256"],
                 "USER_DATA_PACKAGE_SAVED_ARCHIVE_CHANGED")
            with zipfile.ZipFile(BytesIO(raw_archive)) as archive:
                raw = archive.read(member["path"])
            need(len(raw) == member["bytes"] and hashlib.sha256(raw).hexdigest() == member_sha256,
                 "USER_DATA_PACKAGE_SAVED_MEMBER_CHANGED")
            return {"raw": raw, "record": record, "source_package": saved["manifest"]["source_package"],
                "source_ref": {"owning_store": "original", "record_id": record_id,
                    "package_identity": identity, "archive_sha256": saved["transport_binding"]["archive_sha256"],
                    "member_record_id": member_record_id, "member": member},
                "scientific_ready": False, "runtime_admission_created": False, "fixture_only": self.fixture_only}

    def resolve_source_alias(self, *, source_package, source_schema_version, permanent_id, record_version,
                             original_raw, read_lease):
        result = self.resolve_source_member(source_package=source_package,
            source_schema_version=source_schema_version, permanent_id=permanent_id,
            record_version=record_version, member_sha256=hashlib.sha256(original_raw).hexdigest(),
            read_lease=read_lease)
        if result is not None:
            need(result['raw'] == original_raw, 'USER_DATA_PACKAGE_ADMITTED_SOURCE_ALIAS_BYTES_CONFLICT')
        return result

    def resolve_source_member(self, *, source_package, source_schema_version, permanent_id, record_version,
                              member_sha256, read_lease):
        """Exact immutable source-key and member-hash transport lookup.

        A scope-local read lease avoids rereading/decompressing one ZIP for
        every file of every Common member. It expires with the caller's read.
        No old raw file is required. Current domain admission and Use remain
        separate from this transport lookup. No latest or other Mode is selected.
        """
        self._guard()
        need(type(member_sha256) is str and re.fullmatch(r'[0-9a-f]{64}', member_sha256),
             'USER_DATA_PACKAGE_EXACT_MEMBER_HASH_REQUIRED')
        key = digest({"mode_id": self.journal.entry.project["scope"]["mode_id"],
            "producer_domain": source_package["producer_domain"], "source_schema_version": source_schema_version,
            "permanent_id": permanent_id, "record_version": record_version})
        journal = self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            record_key = journal._scope, key
            source_records = read_lease.setdefault("source_records", {})
            if record_key not in source_records:
                row = journal.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
                    (journal._scope, SOURCE_RECORD_KIND, key)).fetchone()
                source_records[record_key] = None if row is None else _document(row[0])
            record = source_records[record_key]
            if record is None:
                return None
            need(record.get("fixture_only") is self.fixture_only,
                 "USER_DATA_PACKAGE_SOURCE_ALIAS_OWNER_CHANGED")
            if any(record["source_package"].get(name) != value for name, value in source_package.items()):
                return None
            need(type(record.get("binding")) is dict and set(record["binding"]) == {"record", "members"}
                 and type(record["binding"]["members"]) is list
                 and all(type(item) is dict and {"bytes", "sha256"} <= set(item)
                         for item in record["binding"]["members"]),
                 "USER_DATA_PACKAGE_HISTORICAL_SOURCE_RECORD_CHANGED")
            token = member_sha256
            members = [row for row in record["binding"]["members"]
                       if row["sha256"] == token]
            if not members:
                return None
            identity = record["package_identity"]
            package_id = "mas-user-data-package:sha256:" + digest(identity)
            packages = read_lease.setdefault("packages", {})
            package_key = journal._scope, package_id
            if package_key not in packages:
                saved = self._load(package_id)
                need(saved is not None, "USER_DATA_PACKAGE_SOURCE_ALIAS_PACKAGE_MISSING")
                raw_archive = base64.b64decode(saved["archive_base64"], validate=True)
                need(len(raw_archive) == saved["transport_binding"]["archive_bytes"]
                     and hashlib.sha256(raw_archive).hexdigest() == saved["transport_binding"]["archive_sha256"],
                     "USER_DATA_PACKAGE_SAVED_ARCHIVE_CHANGED")
                packages[package_key] = saved, raw_archive, {}
                read_lease["archive_load_count"] = read_lease.get("archive_load_count", 0) + 1
            saved, raw_archive, raw_members = packages[package_key]
            self._source_record_owner(record, key, saved)
            need(saved["manifest"]["source_package"] == record["source_package"],
                 "USER_DATA_PACKAGE_SOURCE_ALIAS_PACKAGE_IDENTITY_CHANGED")
            # Equal-content paths are retained together. A unique immutable
            # source key anchors this alias; no chronological selection occurs.
            path = min(row["path"] for row in members)
            if token not in raw_members:
                with zipfile.ZipFile(BytesIO(raw_archive)) as archive:
                    raw_members[token] = archive.read(path)
                read_lease['member_decode_count'] = read_lease.get('member_decode_count', 0) + 1
            raw = raw_members[token]
            need(all(len(raw) == member['bytes'] for member in members)
                 and hashlib.sha256(raw).hexdigest() == token,
                 "USER_DATA_PACKAGE_ADMITTED_SOURCE_ALIAS_BYTES_CONFLICT")
            return {"raw": raw, "import_used": True,
                "registered_source_refs": [{"owning_store": "original", "record_id": package_id,
                    "package_identity": identity, "member_record_id": record["binding"]["record"]["record_id"],
                    "member": member} for member in members],
                "qualification_created": False, "fixture_only": self.fixture_only}


class UserDataPackageController:
    def __init__(self, service):
        self.service, self.ports, self.publications = service, {}, {}
        self._active_sessions = {}
        self._session_errors = {}
        self.operation_ports, self.operation_publications = {}, {}
        self.public_capabilities = {}
        self.refresh_bindings()

    def refresh_bindings(self):
        service = self.service
        self.ports = {}
        reasons = []
        if service.pipeline_authority is not None:
            grouped = {}
            if hasattr(service.pipeline_authority,'_installed_runtime') and getattr(service,'package_source_entry',None) is not None:
                if not hasattr(self,'_installed_journal'):
                    self._installed_journal=OriginalStoreOptimizationJournal(existing_original_entry=service.package_source_entry,
                        authority=service.pipeline_authority,capability=service.pipeline_authority.capability)
                need(self._installed_journal.entry is service.package_source_entry,'USER_DATA_PACKAGE_ORIGINAL_ENTRY_CHANGED')
                self._active_sessions['material_mode']=self._installed_journal
            for journal in (*service._journals.values(), *self._active_sessions.values()):
                mode = _entry_storage_key(journal.entry)
                grouped.setdefault(mode, {})[journal._scope] = journal
            for mode, journals in grouped.items():
                if mode not in MODES:
                    continue
                if mode in self._session_errors:
                    reasons.append(self._session_errors[mode])
                    continue
                if mode in self._active_sessions:
                    journals = {self._active_sessions[mode]._scope: self._active_sessions[mode]}
                if len(journals) != 1:
                    reasons.append("USER_DATA_PACKAGE_EXACT_SESSION_SCOPE_AMBIGUOUS")
                    continue
                try:
                    self.ports[mode] = OriginalStoreUserDataPackageOperations(
                        journal=next(iter(journals.values())), shared_broker=service.shared_broker)
                except ValueError as error:
                    reasons.append(public_reason(error))
        if not self.ports and not reasons:
            reasons.append("USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND")
        self.public_capabilities = {"schema_version": "mas-user-data-package-capabilities/1.0",
            "status": "available" if self.ports else "unavailable", "mode_ids": sorted(self.ports),
            "max_package_bytes": MAX_PACKAGE_BYTES, "accepted_formats": ["zip"],
            "supported_package_kinds": list(KINDS), "import_available": bool(self.ports),
            "recover_available": bool(self.ports), "missing_requirements": sorted(set(reasons)),
            "startup_imports": False, "reads_import": False, "scientific_ready": False,
            "runtime_admission_created": False, "formal_search_runtime_enabled": False,
            "LLM_execution_enabled": False}
        self.public_capabilities["fixture_only"] = service.fixture_only
        if service.__dict__.get("_shared_evidence_pool_selected"):
            self.public_capabilities["shared_pool"] = {
                "status": "available" if service.__dict__.get("_shared_evidence_pool") is not None else "unavailable",
                "reason": service.__dict__.get("_shared_evidence_pool_error"),
                "independent_import_and_project_binding": True, "scientific_admission_created": False}
            if service.__dict__.get("_shared_evidence_pool") is None:
                self.public_capabilities.update(status="unavailable", import_available=False, recover_available=False)
                self.public_capabilities["missing_requirements"] = sorted(set(
                    [*self.public_capabilities["missing_requirements"], "SHARED_POOL_SELECTED_CONFIG_UNAVAILABLE"]))
        self.public_capabilities["recent_operations"] = [{
            "request_id": value["request_id"], "mode_id": storage_mode(value), "status": value["status"],
            "package_id": value.get("package", {}).get("package_id"),
            "package_version": value.get("package", {}).get("package_version"),
            "recovery_available": value.get("recovery_available") is True}
            for value in self.publications.values()]

    def normal_capabilities(self):
        self.refresh_bindings()
        pool=self.service.__dict__.get('_shared_evidence_pool')
        ready=pool is not None
        value=dict(self.public_capabilities)
        value.update(schema_version='mas-user-data-package-capabilities/1.1',collection='canonical_material',
            status='available' if ready else 'unavailable',import_available=ready,recover_available=bool(pool),
            upload_schema=LIBRARY_UPLOAD,recovery_schema=LIBRARY_RECOVER,
            max_upload_body_bytes=MAX_UPLOAD_BODY_BYTES,library_read_protocol='mas-canonical-binding-read-continuation/1.0')
        value.pop('mode_ids',None)
        value['recent_operations']=[dict(request_id=row['request_id'],project_id=row.get('project_id'),
            assessment_session_id=row.get('assessment_session_id'),filename=row.get('filename'),status=row['status'],
            package_kind=row.get('package_kind'),
            archive_sha256=(row.get('shared_import') or {}).get('archive_sha256'),
            package_id=(row.get('package') or {}).get('package_id'),package_version=(row.get('package') or {}).get('package_version'),
            recovery_available=row.get('recovery_available') is True) for row in self.publications.values()
            if row.get('schema_version') in (VIEW_SCHEMA.replace('/1.0','/1.1'), LIBRARY_VIEW)]
        if not ready:value['missing_requirements']=sorted(set(value['missing_requirements']+['USER_DATA_PACKAGE_ORDINARY_VALIDATOR_UNAVAILABLE']))
        if ready:
            from .project_library_lifecycle_r1 import capabilities, PACKAGE_KINDS
            value['supported_package_kinds'] = list(PACKAGE_KINDS)
            value['missing_requirements'] = [reason for reason in value['missing_requirements']
                if reason != 'USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND']
            value['library_management'] = capabilities(self)
            if not hasattr(self, '_retained_library_imports'):
                self._retained_library_imports = pool.broker.writer_call(pool.writer.recent_library_import_metadata)
            known = {row['request_id'] for row in value['recent_operations']}
            for item in self._retained_library_imports:
                command, receipt = item['command'], item['receipt']
                if command['request_id'] in known:
                    continue
                value['recent_operations'].append(dict(request_id=command['request_id'],
                    filename=command['filename'], package_kind=command['package_kind'], status='registered',
                    archive_sha256=receipt['archive_sha256'], package_id=receipt['package_identity']['package_id'],
                    package_version=receipt['package_identity']['package_version'], recovery_available=True))
        return value

    def active_project_imports(self, project_id):
        from .project_library_lifecycle_r1 import active_imports
        return active_imports(self, project_id)

    def project_library_binding_ref(self):
        from .project_library_lifecycle_r1 import selection
        port = self.ports.get('material_mode')
        return None if port is None else selection(port)['project_library_binding_ref']

    def selected_library_release(self, package_kind):
        from .project_library_lifecycle_r1 import selected_release
        port = self.ports.get('material_mode')
        return selected_release(port, package_kind) if port is not None else None

    def project_library_inputs(self):
        return self.project_library_publication()[1]

    def project_library_publication(self):
        from .project_library_lifecycle_r1 import selection, release_reference
        port = self.ports.get('material_mode')
        if port is None:
            return None, {}
        current = selection(port)
        return current['project_library_binding_ref'], {
            row['package_kind']: release_reference(row) for row in current['libraries']}

    def journal_for_verified_session(self, existing_original_entry, *, source_original_entry=None):
        """Resolve an exact original entry without changing the UI selection."""
        self.service._serial()
        candidates=list(self.service._journals.values())
        if hasattr(self,'_installed_journal'):candidates.append(self._installed_journal)
        matches = {id(journal.entry): journal for journal in candidates
                   if existing_original_entry.owner is journal.owner
                   and existing_original_entry.db is journal.db and existing_original_entry.mutex is journal.mutex}
        # Prefer the exact original application entry, not an arbitrary journal
        # sharing its Store. A captured second instance may borrow only the
        # source entry explicitly retained by the original application factory.
        source = existing_original_entry if source_original_entry is None else source_original_entry
        exact = {key: journal for key, journal in matches.items()
                 if source is journal.entry or
                 (source.owner is journal.owner and source.db is journal.db and source.mutex is journal.mutex
                  and source.project_scope_raw == journal.entry.project_scope_raw)}
        if source_original_entry is not None or exact:
            matches = exact
        need(len(matches) == 1, "USER_DATA_PACKAGE_ORIGINAL_SESSION_OWNER_AMBIGUOUS")
        base = next(iter(matches.values()))
        selected = (base if existing_original_entry is base.entry else
                    _VerifiedOriginalOwnerSessionJournal(original_journal=base,
                        existing_original_entry=existing_original_entry))
        return selected

    def attach_verified_session(self, existing_original_entry, *, source_original_entry=None):
        """Original application session event, never an HTTP/user scope input."""
        selected = self.journal_for_verified_session(existing_original_entry,
            source_original_entry=source_original_entry)
        mode = _entry_storage_key(existing_original_entry)
        self._session_errors.pop(mode, None)
        # One explicit current application session per Mode. Do not pick a
        # different session by creation time, request order or directory scan.
        self._active_sessions[mode] = selected
        self.publications = {key: value for key, value in self.publications.items() if storage_mode(value) != mode}
        self.refresh_bindings()
        if mode in self.ports:
            for result in self.ports[mode].saved_publications():
                self.publications[result["request_id"]] = result
                self._publish_operation(self.ports[mode], result)
            pool = self.service.__dict__.get('_shared_evidence_pool')
            if pool is not None:
                from .project_library_lifecycle_r1 import saved_operations
                for result in saved_operations(self.ports[mode], pool, self.service.shared_broker):
                    self.publications[result['request_id']] = result
        self.refresh_bindings()

    def reject_session_binding(self, mode_id, reason):
        """Keep a failed current selection from falling back to a prior scope."""
        self.service._serial()
        need(mode_id in MODES, "USER_DATA_PACKAGE_CURRENT_SESSION_MODE_REQUIRED")
        self._active_sessions.pop(mode_id, None)
        self._session_errors[mode_id] = str(reason)
        self.refresh_bindings()

    def restore_publications(self):
        self.service._serial()
        self.refresh_bindings()
        for port in self.ports.values():
            for result in port.saved_publications():
                self.publications[result["request_id"]] = result
                self._publish_operation(port, result)
        pool=self.service.__dict__.get('_shared_evidence_pool')
        if pool is not None:
            for port in self.ports.values():
                from .project_library_lifecycle_r1 import saved_operations
                for value in saved_operations(port, pool, self.service.shared_broker):
                    self.publications[value['request_id']] = value
                for held in self.service.shared_broker.writer_call(pool.writer.retained_import_metadata,'material_mode',port.journal.entry.project['scope']):
                    command,receipt=held['metadata'],held['receipt']
                    if command['request_id'] in self.publications:continue
                    value=disposition(command,status='unknown',reason='SHARED_POOL_PROJECT_BINDING_PENDING',format_status='valid',recovery_available=True,no_operation=False)
                    value.update(shared_import_status='committed',shared_import=receipt,project_binding_status='not_bound',startup_is_read_only=True)
                    self.publications[command['request_id']]=value;self._publish_operation(port,value)
        self.refresh_bindings()

    def resolve_registered_record(self, *, mode_id, package_id, package_version, member_record_id, member_sha256):
        self.service._serial()
        self.refresh_bindings()
        port = self.ports.get(mode_id)
        need(port is not None, "USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND")
        if self.service.__dict__.get("_shared_evidence_pool_selected"):
            port._guard()
            reader = self.service.shared_evidence_pool_reader(mode_id)
            binding = self.service._shared_evidence_pool.binding
            namespaces = {row["producer_domain"] for row in port._guard()["allowed_source_packages"]}
            namespaces |= {row["producer_domain"] for row in binding["allowed_batch_sources"]}
            matched = []
            for producer in namespaces:
                ref = reader.registered_record_ref(producer_domain=producer, package_id=package_id, package_version=package_version,
                    member_record_id=member_record_id, member_sha256=member_sha256)
                if ref is not None:
                    matched.append(producer)
            need(len(matched) == 1, "SHARED_POOL_EXACT_REGISTERED_PRODUCER_NOT_UNIQUE_OR_MISSING")
            return reader.resolve_registered_record(producer_domain=matched[0], package_id=package_id, package_version=package_version,
                member_record_id=member_record_id, member_sha256=member_sha256)
        return port.resolve_registered_record(package_id=package_id, package_version=package_version,
            member_record_id=member_record_id, member_sha256=member_sha256)

    def _publish_operation(self, port, result):
        key = (storage_mode(result), result['request_id'])
        old = self.operation_ports.get(key)
        need(old is None or old.journal._scope == port.journal._scope,
             'USER_DATA_PACKAGE_REQUEST_SCOPE_CONFLICT')
        self.operation_ports[key] = port
        self.operation_publications[key] = result

    def _original_operation_ports(self, command):
        key=(storage_mode(command),command['request_id'])
        retained=self.operation_ports.get(key)
        if retained is not None:return [retained]
        journals = {journal._scope: journal for journal in self.service._journals.values()
                    if journal.entry.project['scope']['mode_id'] == storage_mode(command)}
        original = getattr(self.service.original, '_wall_owner', None)
        for state in getattr(original, '_walls', {}).values():
            if state._entry.project['scope']['mode_id'] != storage_mode(command):
                continue
            journal = self.journal_for_verified_session(state._entry,
                source_original_entry=self.service.package_source_entry)
            journals[journal._scope] = journal
        return [OriginalStoreUserDataPackageOperations(journal=journal,shared_broker=self.service.shared_broker) for journal in journals.values()]

    def _recover_original_operation(self, command, *, shared=False):
        """Explicit original operation read, independent of the selected wall."""
        matches = []
        for port in self._original_operation_ports(command):
            result = port.recover_shared_binding(command) if shared else port.recover(command)
            if shared and result is None:
                continue
            if result.get('status') == 'registered':
                matches.append((port, result))
            else:
                need(result.get('no_operation') is True,
                     'USER_DATA_PACKAGE_ORIGINAL_RECOVERY_UNAVAILABLE')
        need(len(matches) <= 1, 'USER_DATA_PACKAGE_ORIGINAL_REQUEST_SCOPE_AMBIGUOUS')
        if shared:
            return matches[0] if matches else (None, None)
        return matches[0] if matches else (None, disposition(command, status='unknown',
            reason='USER_DATA_PACKAGE_ORIGINAL_OPERATION_NOT_FOUND', recovery_available=True, no_operation=True))

    def dispatch(self, command, *, recover=False):
        self.service._serial()
        self.refresh_bindings()
        if command.get('schema_version') in (LIBRARY_UPLOAD, LIBRARY_RECOVER):
            pool = self.service.__dict__.get('_shared_evidence_pool')
            if pool is None:
                return 503, disposition(command, status='unavailable', reason='SHARED_POOL_SELECTED_CONFIG_UNAVAILABLE')
            status, result = dispatch_library_upload(pool, command, recover=recover)
            if result['status'] == 'registered':
                self.operation_publications[(storage_mode(command), command['request_id'])] = result
                self.__dict__.pop('_retained_library_imports',None)
            if self.publications.get(command['request_id'], {}).get('status') != 'registered' or result['status'] == 'registered':
                self.publications[command['request_id']] = result
            return status, public_view(result)
        if command.get('schema_version','').endswith('/1.1'):
            need(self.service.__dict__.get('_shared_evidence_pool_selected'),'USER_DATA_PACKAGE_NORMAL3_POOL_REQUIRED')
            port=self.ports.get('material_mode')
            need(port is not None and port._guard().get('package_schema_version') in ('mas-evidence-batch/1.1','mas-evidence-batch/1.2'),'USER_DATA_PACKAGE_ORDINARY_VALIDATOR_UNAVAILABLE')
            current=self.service.pipeline_authority.policy.get('canonical_assessment_scope',{})
            if not recover:
                need(all(current.get(k) and command[k]==current[k] for k in ('project_id','assessment_session_id')),'USER_DATA_PACKAGE_PROJECT_SESSION_SCOPE_CHANGED')
        if self.service.__dict__.get("_shared_evidence_pool_selected"):
            status,value=self._dispatch_shared_pool(command, recover=recover)
            return status,public_view(value)
        key = (storage_mode(command), command['request_id'])
        retained = self.operation_ports.get(key)
        port = retained if recover else self.ports.get(storage_mode(command))
        if not recover and retained is not None:
            need(port is not None and retained.journal._scope == port.journal._scope,
                 'USER_DATA_PACKAGE_REQUEST_SCOPE_CONFLICT')
        if port is None and not recover:
            result = disposition(command, status="rejected",
                reason="USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND")
            result["registration_status"] = "unavailable"
            result["missing_requirements"] = [result["reason"]]
            self.publications[command["request_id"]] = result
            return 503, result
        if recover:
            try:
                port, result = self._recover_original_operation(command)
            except Exception:
                result = disposition(command, status="unknown", reason="USER_DATA_PACKAGE_ORIGINAL_RECOVERY_UNAVAILABLE",
                                     recovery_available=True, no_operation=False)
                self.publications[command["request_id"]] = result
                return 503, result
            self.publications[command["request_id"]] = result
            if port is not None:self._publish_operation(port, result)
            return (200 if result["status"] == "registered" else 404), result
        try:
            package = parse_package(command)
        except (ValueError, KeyError, TypeError) as error:
            result = disposition(command, status="rejected", reason=str(error), format_status="invalid")
            self.publications[command["request_id"]] = result
            return 422, result
        try:
            self.operation_ports[key] = port
            result = self.service.shared_broker.writer_call(port.register, command, package)
        except ValueError as error:
            if getattr(port, "_write_entered", False):
                result = disposition(command, status="unknown", reason="USER_DATA_PACKAGE_ORIGINAL_RESPONSE_UNKNOWN",
                                     format_status="valid", package=package, recovery_available=True, no_operation=False)
                self.publications[command["request_id"]] = result
                return 503, result
            result = disposition(command, status="rejected", reason=str(error), format_status="valid", package=package)
            if self.publications.get(command["request_id"], {}).get("status") != "registered":
                self.publications[command["request_id"]] = result
            return (409 if "CONFLICT" in str(error) else 422), result
        except Exception:
            # A committed transaction may have lost its response. Keep the exact
            # ID and offer explicit original read/recover; never retry a write.
            result = disposition(command, status="unknown", reason="USER_DATA_PACKAGE_ORIGINAL_RESPONSE_UNKNOWN",
                                 format_status="valid", package=package, recovery_available=True, no_operation=False)
            self.publications[command["request_id"]] = result
            return 503, result
        self.publications[command["request_id"]] = result
        self._publish_operation(port, result)
        return 200, result

    def _dispatch_shared_pool(self, command, *, recover=False):
        """Same explicit upload/recover entry; never a GET/write retry loop."""
        key = (storage_mode(command), command["request_id"])
        port = self.ports.get(storage_mode(command))
        retained = self.operation_ports.get(key)
        if not recover and retained is not None:
            need(port is not None and retained.journal._scope == port.journal._scope,
                 "USER_DATA_PACKAGE_REQUEST_SCOPE_CONFLICT")
        pool = self.service.__dict__.get("_shared_evidence_pool")
        if pool is None or not recover and port is None:
            result = disposition(command, status="unavailable", reason="SHARED_POOL_SELECTED_CONFIG_OR_ORIGINAL_PROJECT_UNAVAILABLE",
                                 no_operation=not recover)
            result.update(shared_import_status="unavailable_unknown", project_binding_status="unavailable_unknown", new_write_attempted=False)
            self.publications[command["request_id"]] = result
            return 503, result
        receipt = None
        source_input_readiness = None
        try:
            if port is not None:
                port._guard()
            pool.replay("recover_shared_evidence_import", None if command.get("schema_version","").endswith("/1.1") else storage_mode(command))
            receipt = self.service.shared_broker.writer_call(pool.writer.recover_import, storage_mode(command), command["request_id"])
            recovered_port, binding = self._recover_original_operation(command, shared=True)
            if binding is not None:
                if not recover:
                    need(binding["shared_import"]["original_request_sha256"] == digest(command),
                         "USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT")
                need(receipt == binding["shared_import"], "SHARED_POOL_COMMITTED_IMPORT_BINDING_CHANGED")
                if command.get('schema_version','').endswith('/1.1'):
                    need(all(binding.get(k)==command[k] for k in ('project_id','assessment_session_id')),'USER_DATA_PACKAGE_PROJECT_SESSION_SCOPE_CHANGED')
                self.publications[command["request_id"]] = binding
                self._publish_operation(recovered_port, binding)
                return 200, binding
            if recover and receipt is not None and command.get('schema_version','').endswith('/1.1'):
                retained=self.service.shared_broker.writer_call(pool.writer.recover_import_command,storage_mode(command),command['request_id'])
                if retained is not None:
                    original=retained['command']
                    need(all(original[k]==command[k] for k in ('project_id','assessment_session_id')),'USER_DATA_PACKAGE_PROJECT_SESSION_SCOPE_CHANGED')
                    ports=[p for p in self._original_operation_ports(command) if p.journal.entry.project['scope']==retained['owner_scope']]
                    need(len(ports)==1,'USER_DATA_PACKAGE_ORIGINAL_OWNER_SCOPE_UNAVAILABLE')
                    recovered_port=ports[0]
                    result=self.service.shared_broker.writer_call(recovered_port.bind_shared_import,original,receipt)
                    result=dict(result,recovered_original_project_binding=True)
                    self.publications[command['request_id']]=result;self._publish_operation(recovered_port,result)
                    return 200,result
            if recover:
                result = disposition(command, status="unknown", reason="SHARED_POOL_PROJECT_BINDING_PENDING" if receipt else
                                     "USER_DATA_PACKAGE_ORIGINAL_OPERATION_NOT_FOUND", recovery_available=True, no_operation=receipt is None)
                result.update(shared_import_status="committed" if receipt else "not_found", shared_import=receipt,
                              project_binding_status="not_bound", recovery_is_read_only=True)
                self.publications[command["request_id"]] = result
                return (200 if receipt else 404), result
            if receipt is None:
                from material_pipeline_r1.resources import ResourceUnavailable
                with ExitStack() as prepared_resources:
                    try:
                        package = _prepare_shared_package(command, pool, prepared_resources)
                    except (ValueError, KeyError, TypeError, zipfile.BadZipFile, ResourceUnavailable) as error:
                        unavailable = isinstance(error, ResourceUnavailable)
                        prior_unknown=self.publications.get(command['request_id'],{}).get('status')=='unknown'
                        result = disposition(command, status="unavailable" if unavailable else "rejected",
                                             reason=public_reason(error), format_status="not_checked" if unavailable else "invalid",
                                             no_operation=not unavailable and not prior_unknown)
                        if hasattr(error,'validation_findings'):result['validation_findings']=error.validation_findings
                        result.update(shared_import_status="not_committed", project_binding_status="not_bound")
                        self.publications[command["request_id"]] = result
                        return (503 if unavailable else 422), result
                    try:
                        from unified_assessment_r1.source_input_readiness import summarize_prepared_source_inputs
                        source_input_readiness=summarize_prepared_source_inputs(package)
                    except Exception as error:
                        source_input_readiness={'schema_version':'mas-source-input-readiness/1.0',
                            'status':'not_checked','reason_codes':['SOURCE_INPUT_READINESS_PROJECTION_UNAVAILABLE:'+str(error)],
                            'records':[],'counts':{},'calculation_started':False,
                            'scope':'Source-input summary unavailable; import validation and explicit Analyze checks remain separate.'}
                    try:
                        receipt = self.service.shared_broker.writer_call(pool.writer.import_package, command["request_id"], package,
                                                                       original_request_sha256=digest(command),
                            **({'original_request_metadata':{'command':{k:v for k,v in command.items() if k!='package_base64'},
                               'owner_scope':port.journal.entry.project['scope']}} if command.get('schema_version','').endswith('/1.1') else {}))
                    finally:
                        package = None
            else:
                need(receipt.get("original_request_sha256") == digest(command), "USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT")
            self.operation_ports[key] = port
            result = self.service.shared_broker.writer_call(port.bind_shared_import, command, receipt,
                source_input_readiness=source_input_readiness)
        except Exception as error:
            if str(error)=='USER_DATA_PACKAGE_PROJECT_SESSION_SCOPE_CHANGED':
                # No bind was entered. Keep the other original operation's
                # publication; this refused recovery cannot replace it.
                return 422,disposition(command,status='rejected',reason=str(error),no_operation=True)
            # Import and project commit can each lose a response. Keep the
            # original ID; explicit recovery reads both, never retries import.
            if str(error) == "USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT":
                result = disposition(command, status="rejected", reason=str(error), recovery_available=True, no_operation=False)
                if self.publications.get(command["request_id"], {}).get("status") != "registered":
                    self.publications[command["request_id"]] = result
                return 409, result
            if isinstance(error, ValueError) and getattr(error, "shared_pool_no_new_commit", False):
                result = disposition(command, status="rejected", reason=public_reason(error), format_status="valid")
                result.update(shared_import_status="not_committed", project_binding_status="not_bound")
                self.publications[command["request_id"]] = result
                return (409 if "CONFLICT" in str(error) or "DIVERGENT" in str(error) else 422), result
            result = disposition(command, status="unknown", reason=public_reason(error),
                                 recovery_available=True, no_operation=False)
            result.update(shared_import_status="unknown" if receipt is None else "committed", shared_import=receipt,
                          project_binding_status="unknown", retry_authorized=False)
            self.publications[command["request_id"]] = result
            return 503, result
        self.publications[command["request_id"]] = result
        self._publish_operation(port, result)
        return 200, result
