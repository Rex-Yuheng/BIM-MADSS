"""Finite Root selection and borrowed genuine Owner; no resolver or new Store."""
from contextlib import ExitStack, contextmanager
from dataclasses import asdict, fields
import hashlib
import importlib
from pathlib import Path
import sys
import threading
import types

from material_pipeline_r1.contracts import FileRef, digest, document, pointer
from material_pipeline_r1.contracts_v3 import ValueOrigin, ProvenancePin, PROFILE, SCOPE
from material_pipeline_r1.reader_v3 import AcceptedGrainSelection
from material_pipeline_r1.custody import NativeOrigin, NativeReadLease, native_path, fingerprint, no_reparse
from material_numeric_mapper_r1.mapper import ROLES
from .ports import need

ROW_KEY = "accepted_numeric_read_profiles"
ROW_FIELDS = frozenset(("schema_version", "selection_id", "current_binding", "owner_scope", "component_instance_id",
    "selection_ref", "allowed_actions", "scientific_execution", "fixture_only"))
SELECTION_FIELDS = frozenset(("schema_version", "selection_id", "reader_selection", "technical_inputs_ref",
    "field_contract_ref", "env_domain_acceptance_ref", "code_closure_ref", "fixture_only"))
RUNTIME = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/"
MODULES = {
    "material_numeric_owner_ports_r1": "material_numeric_owner_ports_r1/__init__.py",
    "material_numeric_owner_ports_r1.ports": "material_numeric_owner_ports_r1/ports.py",
    "material_numeric_owner_ports_r1.binding": "material_numeric_owner_ports_r1/binding.py",
    "material_numeric_mapper_r1.mapper": "material_numeric_mapper_r1/mapper.py",
    "material_numeric_mapper_r1": "material_numeric_mapper_r1/__init__.py",
    "material_numeric_mapper_r1.retained_pipeline_types_r1": "material_numeric_mapper_r1/retained_pipeline_types_r1/__init__.py",
    "material_numeric_mapper_r1.retained_pipeline_types_r1.contracts": "material_numeric_mapper_r1/retained_pipeline_types_r1/contracts.py",
    "material_numeric_mapper_r1.retained_pipeline_types_r1.contracts_v3": "material_numeric_mapper_r1/retained_pipeline_types_r1/contracts_v3.py",
    **{"material_pipeline_r1." + n: "material_pipeline_r1/" + n + ".py"
       for n in ("contracts", "contracts_v3", "reader_v3", "owner", "resources", "cache", "custody")},
    "material_pipeline_r1": "material_pipeline_r1/__init__.py",
    "material_pipeline_integration_r1.admission": "material_pipeline_integration_r1/admission.py",
    "material_pipeline_integration_r1.service": "material_pipeline_integration_r1/service.py",
    "env_candidate_execution_seam.owner_source_successor_r2.adapter.api": "env_candidate_execution_seam/owner_source_successor_r2/adapter/api.py",
}
REQUIRED_SYMBOLS = {
    "material_numeric_owner_ports_r1": set(), "material_numeric_mapper_r1": set(),
    "material_numeric_mapper_r1.retained_pipeline_types_r1": set(), "material_pipeline_r1": set(),
    "material_numeric_owner_ports_r1.ports": {"require_read_profile", "RootGrainReadAuthority.assert_current",
        "RootGrainReadAuthority.verify_adopted_index", "RootGrainReadAuthority.verify_value_origin",
        "RootGrainReadAuthority.map_source_fields", "OriginalENVDomainUsePort.verify_domain_use", "ReadPorts.create_reader"},
    "material_numeric_owner_ports_r1.binding": {"verify_executing_function", "OriginalReadContext.__init__", "OriginalReadContext.guard",
        "OriginalReadContext.root_document", "OriginalReadContext._decode_selection", "OriginalReadContext._code_closure",
        "OriginalReadContext.read", "OriginalReadContext.verify_origin", "OriginalReadContext.value", "OriginalReadContext.env_acceptance"},
    "material_numeric_mapper_r1.mapper": {"NumericMapperCandidate.from_preparation_manifest", "NumericMapperCandidate.map_source",
        "NumericMapperCandidate._map", "validate_technical_domain_use"},
    "material_numeric_mapper_r1.retained_pipeline_types_r1.contracts": {"FileRef.verify", "document", "pointer"},
    "material_numeric_mapper_r1.retained_pipeline_types_r1.contracts_v3": {"ValueOrigin.from_source", "Selector.select"},
    "material_pipeline_r1.contracts": {"FileRef.verify", "document", "pointer"},
    "material_pipeline_r1.contracts_v3": {"ValueOrigin.from_source", "Selector.select", "CompactIndex.from_bytes"},
    "material_pipeline_r1.reader_v3": {"MaterialGrainOwner.__init__", "MaterialGrainOwner.assert_current", "MaterialGrainOwner.read_view"},
    "material_pipeline_r1.owner": {"MaterialPipelineOwner.assert_current", "MaterialPipelineOwner.close"},
    "material_pipeline_r1.resources": {"SharedResourceBroker.writer_call", "SharedResourceBroker.snapshot"},
    "material_pipeline_r1.cache": {"SharedEvidenceCache.put"},
    "material_pipeline_r1.custody": {"NativeReadLease.__init__", "NativeReadLease.chunks", "NativeReadLease.read",
        "NativeReadLease.replay", "NativeReadLease.close"},
    "material_pipeline_integration_r1.admission": {"MaterialPipelineAdmission.authorize", "MaterialPipelineAdmission.replay"},
    "material_pipeline_integration_r1.service": {"MaterialPipelineOwnerService._serial"},
    "env_candidate_execution_seam.owner_source_successor_r2.adapter.api": {"_borrow_original_entry"},
}


def closed(value, names, reason):
    need(type(value) is dict and set(value) == set(names), reason)
    return value


def logical(value):
    need(type(value) is str and value and not value.startswith("/") and ":" not in value and "\\" not in value
         and all(x not in ("", ".", "..") for x in value.split("/")), "CLOSED_READ_SOURCE_PATH_REQUIRED")
    need(not any(x.lower().endswith((".db", ".sqlite", ".sqlite3", "-wal", "-shm")) for x in value.split("/")),
         "READ_PROFILE_DATABASE_PATH_REFUSED")
    return value


def file_ref(value):
    closed(value, ("path", "bytes", "sha256"), "EXACT_READ_FILE_REF_REQUIRED")
    return FileRef(**value)


def _code_at(code, name):
    parts = name.split(".")
    for part in parts:
        matches = [x for x in code.co_consts if isinstance(x, types.CodeType) and x.co_name == part]
        need(len(matches) == 1, "EXACT_EXECUTING_READ_SYMBOL_REQUIRED")
        code = matches[0]
    return code


def verify_executing_function(module, raw, name, expected_path):
    """Mechanical origin/code check only; this does not invoke the function."""
    need(type(module) is types.ModuleType and native_path(module.__file__) == native_path(expected_path),
         "READ_EXECUTING_MODULE_ORIGIN_CHANGED")
    value = module
    for part in name.split("."):
        value = vars(value).get(part)
        need(value is not None, "READ_EXECUTING_SYMBOL_MISSING")
    if isinstance(value, (classmethod, staticmethod)):
        value = value.__func__
    need(type(value) is types.FunctionType and native_path(value.__code__.co_filename) == native_path(module.__file__),
         "READ_EXECUTING_FUNCTION_ORIGIN_CHANGED")
    compiled = compile(raw, value.__code__.co_filename, "exec", dont_inherit=True, optimize=sys.flags.optimize)
    need(_code_at(compiled, name) == value.__code__, "READ_EXECUTING_FUNCTION_CODE_CHANGED")


class OriginalReadContext:
    fixture_only = False

    def __init__(self, *, pipeline_service, entry, normal_loader, selection_id):
        need(pipeline_service is not None and entry is not None and normal_loader is not None,
             "GENUINE_EXISTING_READ_OWNER_SERVICE_REQUIRED")
        # Imports identify actual existing types; constructors are never called.
        from material_pipeline_integration_r1.service import MaterialPipelineOwnerService
        from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
        from material_pipeline_r1.resources import SharedResourceBroker
        from eight_agent_runtime_r1.service import AgentRunOwnerService
        need(type(pipeline_service) is MaterialPipelineOwnerService and pipeline_service.fixture_only is False
             and type(pipeline_service.pipeline_authority) is MaterialPipelineAdmission
             and type(pipeline_service.original) is AgentRunOwnerService
             and type(pipeline_service.shared_broker) is SharedResourceBroker,
             "GENUINE_EXISTING_READ_OWNER_SERVICE_REQUIRED")
        self.service, self.entry, self.loader = pipeline_service, entry, normal_loader
        self.authority, self.broker = pipeline_service.pipeline_authority, pipeline_service.shared_broker
        self.thread, self.closed = threading.get_ident(), False
        self.authority.replay()
        rows = self.authority.policy.get(ROW_KEY, [])
        need(type(rows) is list and all(type(r) is dict for r in rows), "READ_PROFILE_ROOT_ROW_LIST_REQUIRED")
        found = [r for r in rows if r.get("selection_id") == selection_id]
        need(len(found) == 1, "READ_PROFILE_ROOT_SELECTION_PENDING")
        self.row = document(__import__("json").dumps(found[0], allow_nan=False).encode())
        closed(self.row, ROW_FIELDS, "EXACT_READ_PROFILE_ROOT_ROW_REQUIRED")
        need(self.row["schema_version"] == "mas-original-numeric-grain-read-profile/1.0"
             and self.row["fixture_only"] is False and self.row["scientific_execution"] is False
             and type(self.row["allowed_actions"]) is list and bool(self.row["allowed_actions"])
             and len(self.row["allowed_actions"]) == len(set(self.row["allowed_actions"]))
             and set(self.row["allowed_actions"]) <= {"technical_source_map", "read_view"},
             "EXPLICIT_READ_ONLY_ACTIONS_REQUIRED")
        self.owner_scope = self.row["owner_scope"]
        self.component_instance_id = self.row["component_instance_id"]
        self.current_binding = self.row["current_binding"]
        self.allowed_actions = tuple(self.row["allowed_actions"])
        self.verified_index = None
        # Existing ENV adapter checks both the original loader and Entry class.
        from env_candidate_execution_seam.owner_source_successor_r2.adapter.api import (
            _borrow_original_entry, SOURCE_MANIFEST_SHA256, SOURCE_VERSION)
        _borrow_original_entry(entry, normal_loader)
        self.env_owner_identity = {"entry_module": "mas_installed_product.local_entry", "entry_class": "LocalProjectBaselineEntry",
            "source_manifest_sha256": SOURCE_MANIFEST_SHA256, "package_version": SOURCE_VERSION}
        self.guard()
        spec = self.root_document(file_ref(self.row["selection_ref"]))
        closed(spec, SELECTION_FIELDS, "EXACT_NUMERIC_READ_SELECTION_REQUIRED")
        need(spec["schema_version"] == "mas-original-numeric-read-selection/1.0"
             and spec["selection_id"] == selection_id and spec["fixture_only"] is False,
             "CURRENT_READ_SELECTION_CHANGED")
        self.spec = spec
        self.selection = self._decode_selection(spec["reader_selection"])
        self.selection_fingerprint = self.selection.fingerprint()
        need(self.selection.fixture_only is False and self.selection.profile == PROFILE and self.selection.scope_id == SCOPE
             and len(self.selection.current_roles) == 5 and self.selection.qualification_ref is not None
             and self.selection.validator_ref is not None and self.selection.code_closure_ref is not None
             and self.selection.adopted_selection_ref is not None, "GENUINE_READ_PROFILE_QUALIFIERS_PENDING")
        self.field_contract_ref = spec["field_contract_ref"]
        contract = self.root_document(file_ref(self.field_contract_ref))
        field = contract.get("field_contract", contract)
        need((field.get("domain"), field.get("field_id"), field.get("mode_id")) ==
             ("ENV", "source_evidence.environment", "material_mode"), "EXACT_ENV_FIELD_CONTRACT_REQUIRED")
        self.inputs = self.root_document(file_ref(spec["technical_inputs_ref"]))
        closed(self.inputs, ("schema_version", "manifest_origin", "manifest_provenance", "roles", "C_source_contribution"),
               "EXACT_EIGHT_INPUTS_PLUS_SEPARATE_C_REQUIRED")
        need(self.inputs["schema_version"] == "mas-original-numeric-source-native-inputs/1.0"
             and type(self.inputs["roles"]) is dict and set(self.inputs["roles"]) == set(ROLES),
             "EXACT_EIGHT_INPUT_ROLES_REQUIRED")
        self._code_closure(file_ref(spec["code_closure_ref"]))
        qual = self.root_document(self.selection.qualification_ref)
        need(qual == {"schema_version": "mas-original-grain-read-profile-qualification/3.0", "profile": PROFILE,
            "scope_id": SCOPE, "binding_ref": asdict(self.selection.binding_ref), "index_ref": asdict(self.selection.index_ref),
            "current_roles": [asdict(x) for x in self.selection.current_roles], "validator_ref": asdict(self.selection.validator_ref),
            "code_closure_ref": asdict(self.selection.code_closure_ref), "owner_scope": self.owner_scope,
            "current_binding": self.current_binding, "fixture_only": False}, "EXACT_READ_PROFILE_QUALIFICATION_REQUIRED")
        need(asdict(self.selection.code_closure_ref) == spec["code_closure_ref"], "ONE_EXACT_READ_CODE_CLOSURE_REQUIRED")
        # Every role is a Root-selected exact document. No actual role ID or
        # fifth actor is invented; responsibility/actor details remain Owner data.
        for role in self.selection.current_roles:
            self.root_document(role)
        self.guard()

    def guard(self):
        need(not self.closed and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self.thread, "ORIGINAL_READ_OWNER_THREAD_OR_CLOSE_CHANGED")
        self.service._serial()
        need(self.service.pipeline_authority is self.authority and self.service.shared_broker is self.broker
             and self.service.original.authority is self.authority.original and self.broker._closed is False
             and self.authority.fixture_only is False, "ORIGINAL_READ_OWNER_RESOURCES_CHANGED")
        need(self.row in self.authority.policy.get(ROW_KEY, []) and self.row["current_binding"] == self.authority.policy["current_binding"],
             "CURRENT_ROOT_READ_PROFILE_CHANGED")
        state = self.service.original._wall_owner._walls.get(self.component_instance_id)
        need(state is not None and state._entry is self.entry and self.entry.project["scope"] == self.owner_scope
             and self.owner_scope.get("mode_id") == "material_mode", "ORIGINAL_READ_ENTRY_INSTANCE_OR_MODE_CHANGED")
        # Existing original Store capability replays identity; no SQL/new Store.
        self.authority.authorize(self.entry, "read_material_intake_operation", self.authority.capability)

    def root_document(self, reference):
        name = logical(reference.path)
        members = self.authority.root_source["members"]
        need(len([r for r in members if r.get("installed_relative_to_workspace") == name
             and r.get("bytes") == reference.bytes and r.get("sha256") == reference.sha256]) == 1,
             "READ_METADATA_NOT_EXACT_CURRENT_ROOT_MEMBER")
        raw = self.authority.sources.raw.get(name)
        need(type(raw) is bytes, "READ_METADATA_NOT_RETAINED_BY_CURRENT_AUTHORITY")
        reference.verify(raw)
        return document(raw)

    def _decode_selection(self, row):
        closed(row, (f.name for f in fields(AcceptedGrainSelection)), "STANDARD_READ_SELECTION_FIELDS_REQUIRED")
        refs = ("binding_ref", "index_ref", "qualification_ref", "validator_ref", "code_closure_ref", "adopted_selection_ref")
        values = {**row, **{k: None if row[k] is None else file_ref(row[k]) for k in refs}}
        values["canonical_repository_root"] = Path(row["canonical_repository_root"])
        need(native_path(values["canonical_repository_root"]) == native_path(self.authority.root), "EXACT_ORIGINAL_READ_ROOT_REQUIRED")
        values["repository_native_identity"] = tuple(row["repository_native_identity"])
        values["current_roles"] = tuple(file_ref(r) for r in row["current_roles"])
        values["allowed_value_origins"] = tuple(ValueOrigin.from_source(r) for r in row["allowed_value_origins"])
        values["permitted_entry_ids"] = tuple(row["permitted_entry_ids"])
        origins = []
        for origin in row["origins"]:
            closed(origin, ("namespace", "file", "installed_relative_to_workspace", "expected_identity"), "EXACT_LOCAL_NATIVE_READ_ORIGIN_REQUIRED")
            f = file_ref(origin["file"])
            relative = logical(origin["installed_relative_to_workspace"])
            need("component_mode" not in relative.split("/"), "MATERIAL_READ_CANNOT_BORROW_COMPONENT_MODE_CUSTODY")
            need(len([m for m in self.authority.root_source["members"] if m.get("installed_relative_to_workspace") == relative
                and m.get("bytes") == f.bytes and m.get("sha256") == f.sha256]) == 1, "READ_ORIGIN_NOT_EXPLICIT_ROOT_LOCAL_COPY")
            identity = origin["expected_identity"]
            need(type(identity) is list and len(identity) == 5 and all(type(n) is int for n in identity)
                 and identity[2] == 1 and identity[3] == f.bytes, "EXACT_SINGLE_LINK_NATIVE_READ_IDENTITY_REQUIRED")
            origins.append(NativeOrigin(origin["namespace"], f, self.authority.root / relative, tuple(identity)))
        values["origins"] = tuple(origins)
        result = AcceptedGrainSelection(**values)
        need(fingerprint(no_reparse(result.canonical_repository_root).stat())[:3] == result.repository_native_identity,
             "READ_REPOSITORY_NATIVE_IDENTITY_CHANGED")
        self.origins = {(o.namespace, o.ref): o for o in origins}
        need(len(self.origins) == len(origins), "DUPLICATE_READ_NATIVE_ORIGINS")
        return result

    def _code_closure(self, reference):
        code = self.root_document(reference)
        closed(code, ("schema_version", "modules"), "EXACT_READ_CODE_CLOSURE_REQUIRED")
        need(code["schema_version"] == "mas-original-numeric-read-code-closure/1.0"
             and type(code["modules"]) is list and {r.get("module") for r in code["modules"]} == set(MODULES)
             and len(code["modules"]) == len(MODULES), "CLOSED_READ_EXECUTING_MODULES_REQUIRED")
        for row in code["modules"]:
            closed(row, ("module", "source_ref", "symbols"), "EXACT_READ_MODULE_SELECTION_REQUIRED")
            reference = file_ref(row["source_ref"])
            need(reference.path == RUNTIME + MODULES[row["module"]], "READ_EXECUTING_MODULE_PATH_CHANGED")
            raw = self.authority.sources.raw.get(reference.path)
            need(type(raw) is bytes, "READ_EXECUTING_SOURCE_NOT_RETAINED")
            reference.verify(raw)
            module = importlib.import_module(row["module"])
            need(native_path(module.__file__) == native_path(self.authority.root / reference.path), "READ_EXECUTING_MODULE_ORIGIN_CHANGED")
            need(type(row["symbols"]) is list and len(row["symbols"]) == len(set(row["symbols"]))
                 and set(row["symbols"]) == REQUIRED_SYMBOLS[row["module"]], "EXPLICIT_READ_EXECUTING_SYMBOLS_REQUIRED")
            for name in row["symbols"]:
                verify_executing_function(module, raw, name, self.authority.root / reference.path)

    @contextmanager
    def borrow(self, namespace, reference):
        self.guard()
        origin = self.origins.get((namespace, reference))
        need(origin is not None, "NATIVE_READ_NAMESPACE_OR_FILE_NOT_SELECTED")
        metrics = {"opens": 0, "closes": 0, "bytes": 0, "verified_reads": 0}
        with self.broker.raw_bytes(reference.bytes):
            with NativeReadLease(origin, self.broker, metrics) as lease:
                raw = lease.read()  # EOF/hash/native checks finish before use.
                yield raw
                lease.replay()
        self.guard()

    def read(self, namespace, reference):
        with self.borrow(namespace, reference) as raw:
            return raw

    def metadata(self, reference):
        return self.root_document(reference)

    def verify_origin(self, origin):
        need(origin in self.selection.allowed_value_origins, "VALUE_ORIGIN_OUTSIDE_CURRENT_READ_GRANT")
        self.read(origin.namespace, origin.selector.file)

    def value(self, origin):
        need(origin in self.selection.allowed_value_origins, "VALUE_ORIGIN_OUTSIDE_CURRENT_READ_GRANT")
        return origin.selector.select(self.read(origin.namespace, origin.selector.file))

    @contextmanager
    def borrow_inputs(self):
        self.guard()
        inputs = self.inputs
        closed(inputs["C_source_contribution"], ("origin", "original_file_ref"), "SEPARATE_ORIGINAL_C_CONTRIBUTION_REQUIRED")
        selected = {"manifest": inputs["manifest_origin"], **{k: inputs["roles"][k]["origin"] for k in ROLES},
                    "C_source_contribution": inputs["C_source_contribution"]["origin"]}
        originals = {"manifest": inputs["manifest_provenance"],
            **{k: inputs["roles"][k]["original_file_ref"] for k in ROLES},
            "C_source_contribution": inputs["C_source_contribution"]["original_file_ref"]}
        with ExitStack() as stack:
            blobs = {}
            for key, wire in selected.items():
                origin = ValueOrigin.from_source(wire)
                need(origin in self.selection.allowed_value_origins and origin.selector.json_pointer == "",
                     "EXACT_WHOLE_ORIGINAL_ROLE_READ_GRANT_REQUIRED")
                blobs[key] = stack.enter_context(self.borrow(origin.namespace, origin.selector.file))
                ProvenancePin(**originals[key]).verify(blobs[key])
            manifest = document(blobs["manifest"])
            for role in ROLES:
                r = manifest["actual_input_refs"][role]
                need(originals[role] == r.get("file_pin", r), "ORIGINAL_ROLE_LOCATOR_AND_NATIVE_COPY_JOIN_CHANGED")
            need(originals["C_source_contribution"] == manifest["actual_input_refs"]["C_source_contribution"],
                 "ORIGINAL_NINTH_C_CONTRIBUTION_CHANGED")
            yield blobs["manifest"], originals["manifest"], {k: blobs[k] for k in ROLES}, originals["C_source_contribution"]
        self.guard()

    def env_acceptance(self):
        self.guard()
        ref = self.spec["env_domain_acceptance_ref"]
        need(ref is not None, "GENUINE_ENV_DOMAIN_ACCEPTANCE_PENDING")
        return ref, self.root_document(file_ref(ref))

    def close(self):
        self.closed = True
