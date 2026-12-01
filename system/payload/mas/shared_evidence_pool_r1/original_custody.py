"""Finite original-byte providers owned by one original application lifetime.

The qualification is a retained document value, not a file, Store receipt or
scientific grant. Only this factory resolves it; detached matching hashes do
not confer custody. Original domain/admission/Use validators still own use.
"""
from contextlib import contextmanager, ExitStack
from contextvars import ContextVar
import copy
import threading

from .batch_contract import canonical, document, need, sha, member_path

ROOT_SELECTION_PIN = (37013, "47f885cd40b9b3efeebf1c2c6d67af6358c883dd26bd8e4a6807f58bdffe3ba5")
INPUTS = "mas-original-source-custody-factory-inputs/1.0"
CARRIER = "mas-qualified-original-source-custody-carrier/1.0"
QUALIFICATION = "mas-original-source-custody-carrier-qualification/1.0"
DECISION = "accepted_exact_original_raw_source_custody_carrier"
_CURRENT = ContextVar("mas_original_application_source_custody", default=None)
_RECORD = {"producer_domain", "source_schema_version", "permanent_id", "record_version", "member_sha256"}
_PACKAGE = {"producer_domain", "package_id", "package_version", "member_sha256"}


def _ref(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}
         and type(value["relative_path"]) is str and bool(value["relative_path"])
         and type(value["bytes"]) is int and value["bytes"] > 0
         and type(value["sha256"]) is str and len(value["sha256"]) == 64
         and all(c in "0123456789abcdef" for c in value["sha256"]), "ORIGINAL_CARRIER_EXACT_REF_REQUIRED")
    member_path(value["relative_path"])
    return value


def _pin(raw, ref):
    _ref(ref)
    need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == ref["sha256"],
         "ORIGINAL_CARRIER_EXACT_BYTES_CHANGED")
    return raw


def _key(ref):
    return ref["relative_path"], ref["bytes"], ref["sha256"]


class OriginalSourceCustodyFactory:
    """Created by the original factory from retained current Source and native ports.

    inputs is an explicit current Owner policy operand, never selected by pool
    presence or by finding newly installed interface files. source_read resolves
    exact retained current Source/control refs; source_replay is the original
    current Source guard. No caller callback may substitute a scientific pass.
    """
    def __init__(self, *, lifetime, source_read, source_replay, inputs, evidence):
        from .owner_lifetime import SharedPoolLifetime, OriginalNativePoolCustody
        from .bootstrap import EarlyPoolLifetime
        need(type(lifetime) in (SharedPoolLifetime, EarlyPoolLifetime)
             and type(lifetime.custody) is OriginalNativePoolCustody,
             "ORIGINAL_CARRIER_GENUINE_NATIVE_LIFETIME_REQUIRED")
        if type(lifetime) is EarlyPoolLifetime:
            need(source_read == lifetime.read and source_replay == lifetime.source_replay,
                 "ORIGINAL_CARRIER_ORIGINAL_FACTORY_SOURCE_PORTS_REQUIRED")
        else:
            need(lifetime.service.fixture_only is True, "ORIGINAL_CARRIER_PRODUCTION_REQUIRES_ORIGINAL_EARLY_FACTORY")
        self.lifetime, self.source_read, self.source_replay = lifetime, source_read, source_replay
        self.closed, self.thread = False, threading.get_ident()
        self.counters = {"selection_parses": 0, "vector_parses": 0, "route_validations": 0,
                         "qualification_parses": 0, "member_reads": 0, "validity_reads": 0,
                         "raw_loads": 0, "raw_hits": 0, "replays": 0}
        self.routes, self.proofs, self.raw = {}, {}, {}
        self.documents = {}
        self.resources = ExitStack()
        self.evidence = copy.deepcopy(evidence)
        need(type(inputs) is dict and set(inputs) == {"schema_version", "routes"}
             and inputs["schema_version"] == INPUTS and type(inputs["routes"]) is list,
             "ORIGINAL_CARRIER_EXPLICIT_FACTORY_INPUTS_REQUIRED")
        self.inputs = copy.deepcopy(inputs)
        need(set(evidence) == {"software_qualification_ref", "current_owner_policy_ref", "profile_ref",
             "native_binding_ref", "owner_scope"}, "ORIGINAL_CARRIER_CURRENT_EVIDENCE_REQUIRED")
        for name in ("software_qualification_ref", "current_owner_policy_ref", "profile_ref", "native_binding_ref"):
            _ref(evidence[name])
            _pin(source_read(evidence[name]), evidence[name])
        profile = document(source_read(evidence["profile_ref"]))
        selected_profile = profile.get("shared_evidence_pool")
        need(type(selected_profile) is dict and selected_profile.get("pool_id") == lifetime.config["pool_id"]
             and selected_profile.get("config_ref") == lifetime.binding["config_ref"],
             "ORIGINAL_CARRIER_PROFILE_CONFIG_POOL_CHANGED")
        native_document = document(source_read(evidence["native_binding_ref"]))
        need(native_document.get("native", native_document.get("shared_evidence_pool", {}).get("native")) == lifetime.binding["native"],
             "ORIGINAL_CARRIER_NATIVE_BINDING_CHANGED")
        policy = document(source_read(evidence["current_owner_policy_ref"]))
        need(policy == lifetime.authority.policy and policy.get("shared_evidence_pool") == lifetime.binding,
             "ORIGINAL_CARRIER_CURRENT_OWNER_POLICY_CHANGED")
        need(type(evidence["owner_scope"]) is dict and evidence["owner_scope"].get("mode_id") == "material_mode",
             "ORIGINAL_CARRIER_CURRENT_MATERIAL_SCOPE_REQUIRED")
        self.replay()
        try:
            for route in inputs["routes"]:
                self._admit(route)
        except BaseException:
            self.resources.close()
            raise

    def replay(self):
        need(not self.closed and threading.get_ident() == self.thread, "ORIGINAL_CARRIER_LIFETIME_OR_THREAD_CLOSED")
        self.source_replay()
        self.lifetime.replay("read_shared_evidence", "material_mode")
        self.counters["replays"] += 1

    def _read_source(self, ref):
        _ref(ref)
        return _pin(self.source_read(ref), ref)

    def _source_document(self, ref, counter):
        key = _key(_ref(ref))
        if key not in self.documents:
            self.documents[key] = document(self._read_source(ref))
            self.counters[counter] += 1
        return self.documents[key]

    def _admit(self, route):
        need(type(route) is dict and route.get("owning_gate_kind") in ("Common", "installed_cost")
             and route["owning_gate_kind"] not in self.routes, "ORIGINAL_CARRIER_DUPLICATE_OR_UNKNOWN_GATE")
        kind = route["owning_gate_kind"]
        if route.get("interface_version") == "1.0":
            need(set(route) == {"owning_gate_kind", "interface_version"}, "ORIGINAL_CARRIER_LEGACY_SELECTION_MALFORMED")
            self.routes[kind] = {"route": copy.deepcopy(route)}
            return
        required = {"owning_gate_kind", "interface_version", "selection_ref", "original_source_binding_ref",
                    "logical_namespace", "original_logical_byte_vector_ref", "finite_members",
                    "original_intake_admission_control_refs"}
        if kind == "installed_cost":
            required |= {"technical_interface_ref", "technical_binding_ref", "legacy_interface_ref"}
        need(set(route) == required and route["interface_version"] == "1.1", "ORIGINAL_CARRIER_EXPLICIT_11_ROUTE_REQUIRED")
        need((route["selection_ref"]["bytes"], route["selection_ref"]["sha256"]) == ROOT_SELECTION_PIN,
             "ORIGINAL_CARRIER_ISSUED_ROOT_SELECTION_REQUIRED")
        selection = self._source_document(route["selection_ref"], "selection_parses")
        contract = selection["selected_custody_contract"]
        need(contract["record_carrier"]["schema_version"] == CARRIER and contract["mode_id"] == "material_mode"
             and contract["original_logical_byte_vector_ref"] == route["original_logical_byte_vector_ref"]
             and kind in contract["allowed_gate_kinds"], "ORIGINAL_CARRIER_ROOT_SELECTION_CHANGED")
        vector = self._source_document(route["original_logical_byte_vector_ref"], "vector_parses")
        need(type(vector.get("rows")) is list and vector.get("count") == len(vector["rows"]),
             "ORIGINAL_CARRIER_ROOT_VECTOR_REQUIRED")
        selected = [row for row in vector["rows"] if row["scope"] == kind]
        expected = {_key(_ref(row["logical_ref"])): row["kind"] for row in selected}
        need(len(expected) == len(selected) and bool(expected), "ORIGINAL_CARRIER_ROOT_VECTOR_DUPLICATE")
        namespace = route["logical_namespace"]
        need(type(namespace) is str and namespace and not namespace.endswith("/")
             and all(ref[0].startswith(namespace + "/") for ref in expected), "ORIGINAL_CARRIER_LOGICAL_NAMESPACE_CHANGED")
        need(type(route["finite_members"]) is list and len(route["finite_members"]) == len(expected),
             "ORIGINAL_CARRIER_FINITE_CLOSURE_CHANGED")
        members = {}
        reader = self.lifetime.reader("material_mode")
        for row in route["finite_members"]:
            need(type(row) is dict and set(row) == {"logical_ref", "kind", "locator"}, "ORIGINAL_CARRIER_MEMBER_SHAPE_CHANGED")
            key = _key(_ref(row["logical_ref"]))
            need(key in expected and key not in members, "ORIGINAL_CARRIER_MEMBER_OMITTED_EXTRA_OR_DUPLICATE")
            expected_kind = "package_control" if expected[key] == "package_control" else "record_member"
            need(expected[key] in ("package_control", "scoped_original_record_member") and row["kind"] == expected_kind,
                 "ORIGINAL_CARRIER_BUSINESS_CONTROL_RELABELLED")
            locator = row["locator"]
            need(type(locator) is dict and set(locator) == (_PACKAGE if row["kind"] == "package_control" else _RECORD)
                 and all(type(value) is str and value for value in locator.values())
                 and locator["member_sha256"] == key[2], "ORIGINAL_CARRIER_EXACT_LOCATOR_REQUIRED")
            record_ref = None
            if row["kind"] == "record_member":
                record_ref = reader.source_record_ref(**locator)
                need(record_ref["mode_id"] == "material_mode", "ORIGINAL_CARRIER_WRONG_RECORD_MODE")
            members[key] = {"row": copy.deepcopy(row), "record_ref": copy.deepcopy(record_ref)}
        need(set(members) == set(expected), "ORIGINAL_CARRIER_FINITE_CLOSURE_CHANGED")
        controls = route["original_intake_admission_control_refs"]
        need(type(controls) is list and controls and len({_key(_ref(ref)) for ref in controls}) == len(controls),
             "ORIGINAL_CARRIER_ACTUAL_ORIGINAL_INTAKE_CONTROLS_REQUIRED")
        for ref in controls:
            # Exact actual original controls are current-policy-selected inputs;
            # the unchanged owning gate verifies their domain/admission meaning.
            self._read_source(ref)
        self._read_source(route["original_source_binding_ref"])
        if kind == "installed_cost":
            for name in ("technical_interface_ref", "technical_binding_ref", "legacy_interface_ref"):
                self._read_source(route[name])
            technical = document(self._read_source(route["technical_binding_ref"]))
            need(technical.get("source_custody_carrier_ref") == route["selection_ref"], "ORIGINAL_CARRIER_TECHNICAL_SELECTION_CHANGED")
        carrier = {"schema_version": CARRIER, "owning_gate_kind": kind, "mode_id": "material_mode",
            "pool_id": self.lifetime.config["pool_id"], "config_ref": copy.deepcopy(self.lifetime.binding["config_ref"]),
            "current_owner_policy_ref": copy.deepcopy(self.evidence["current_owner_policy_ref"]),
            "selected_static_rule_version": self.lifetime.binding["static_validation_rule"],
            **{name: copy.deepcopy(route[name]) for name in ("logical_namespace", "original_source_binding_ref",
                "original_logical_byte_vector_ref", "finite_members", "original_intake_admission_control_refs")}}
        qualification = {"schema_version": QUALIFICATION, "decision": DECISION,
            "selection_ref": copy.deepcopy(route["selection_ref"]), "carrier_binding_sha256": sha(canonical(carrier)),
            **copy.deepcopy(self.evidence), "config_ref": copy.deepcopy(carrier["config_ref"]),
            "original_logical_byte_vector_ref": copy.deepcopy(route["original_logical_byte_vector_ref"]),
            "original_intake_admission_control_refs": copy.deepcopy(controls), "mode_id": "material_mode", "owning_gate_kind": kind}
        need(set(qualification) == {"schema_version", "decision"} | set(contract["concrete_instance_qualification"]["required_bindings"]),
             "ORIGINAL_CARRIER_QUALIFICATION_BINDING_TUPLE_CHANGED")
        raw = canonical(qualification)
        proof_ref = {"bytes": len(raw), "sha256": sha(raw)}
        carrier["qualification_ref"] = proof_ref
        need(set(carrier) == set(contract["record_carrier"]["exact_keys"]), "ORIGINAL_CARRIER_CLOSED_SHAPE_CHANGED")
        self.proofs[(proof_ref["bytes"], proof_ref["sha256"])] = raw
        self.routes[kind] = {"route": copy.deepcopy(route), "members": members,
                             "carrier": carrier, "qualification_raw": raw, "reader": reader}
        self.counters["route_validations"] += 1
        # Resolve every exact locator once before qualification can be borrowed.
        # Repeated gate reads reuse only immutable raw; relevant validity is live.
        for ref in route["finite_members"]:
            self._read(self.routes[kind], ref["logical_ref"])

    def resolve_qualification(self, ref):
        self.replay()
        need(type(ref) is dict and set(ref) == {"bytes", "sha256"}
             and type(ref["bytes"]) is int and ref["bytes"] > 0
             and type(ref["sha256"]) is str and len(ref["sha256"]) == 64
             and all(c in "0123456789abcdef" for c in ref["sha256"]), "ORIGINAL_CARRIER_DOCUMENT_VALUE_REF_REQUIRED")
        raw = self.proofs.get((ref["bytes"], ref["sha256"]))
        need(raw is not None, "ORIGINAL_CARRIER_ORPHAN_QUALIFICATION")
        need(len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "ORIGINAL_CARRIER_FORGED_QUALIFICATION_BYTES")
        return raw

    def _read(self, state, ref):
        self.replay()
        key = _key(_ref(ref))
        member = state["members"].get(key)
        need(member is not None, "ORIGINAL_CARRIER_UNSELECTED_LOGICAL_REF")
        reader, row = state["reader"], member["row"]
        if row["kind"] == "record_member":
            validity = reader.get_validity(member["record_ref"])
            self.counters["validity_reads"] += 1
            need(validity.get("status") == "active", "ORIGINAL_CARRIER_RECORD_REVOKED")
            member["last_validity"] = copy.deepcopy(validity)
        if key not in self.raw:
            reservation = self.lifetime.broker.raw_bytes(ref["bytes"])
            self.resources.callback(reservation.close)
            raw = (reader.get_package_attachment(**row["locator"]) if row["kind"] == "package_control" else
                   reader.get_member(member["record_ref"], row["locator"]["member_sha256"]))
            self.raw[key] = _pin(raw, ref)
            self.counters["raw_loads"] += 1
        else:
            self.counters["raw_hits"] += 1
        self.counters["member_reads"] += 1
        self.replay()
        return self.raw[key]

    def borrow(self, *, owning_gate_kind, selection_ref, original_source_binding_ref):
        self.replay()
        state = self.routes.get(owning_gate_kind)
        need(state is not None and state["route"]["interface_version"] == "1.1", "ORIGINAL_CARRIER_SELECTED_11_UNAVAILABLE")
        route = state["route"]
        need(selection_ref == route["selection_ref"] and original_source_binding_ref == route["original_source_binding_ref"],
             "ORIGINAL_CARRIER_WRONG_OWNING_BINDING")
        need(self.resolve_qualification(state["carrier"]["qualification_ref"]) is state["qualification_raw"],
             "ORIGINAL_CARRIER_FOREIGN_QUALIFICATION")
        return BorrowedOriginalSource(self, state)

    def selected_cost(self, *, legacy_interface_ref, original_source_binding_ref):
        need(not self.closed and threading.get_ident() == self.thread, "ORIGINAL_CARRIER_LIFETIME_OR_THREAD_CLOSED")
        self.source_replay()
        state = self.routes.get("installed_cost")
        if state is None:
            return None  # The existing original wrapper still selects1.0.
        route = state["route"]
        if route["interface_version"] == "1.0":
            return None
        self.replay()
        need(route["legacy_interface_ref"] == legacy_interface_ref and route["original_source_binding_ref"] == original_source_binding_ref,
             "ORIGINAL_CARRIER_COST_SCIENTIFIC_ANCHOR_CHANGED")
        return {"interface_ref": copy.deepcopy(route["technical_interface_ref"]),
                "interface_raw": self._read_source(route["technical_interface_ref"]),
                "binding_ref": copy.deepcopy(route["technical_binding_ref"]),
                "binding_raw": self._read_source(route["technical_binding_ref"]), "selection_ref": copy.deepcopy(route["selection_ref"])}

    @contextmanager
    def activate(self):
        self.replay()
        need(_CURRENT.get() in (None, self), "ORIGINAL_CARRIER_SECOND_APPLICATION_REFUSED")
        token = _CURRENT.set(self)
        try:
            yield self
        finally:
            _CURRENT.reset(token)

    def close(self):
        if not self.closed:
            try:
                self.resources.close()
            finally:
                self.closed = True
                self.raw.clear()
                self.proofs.clear()
                self.documents.clear()


class BorrowedOriginalSource:
    def __init__(self, factory, state):
        self.factory, self.state, self.closed = factory, state, False
        self.exposed = {}
    def replay(self):
        need(not self.closed, "ORIGINAL_CARRIER_BORROWED_SCOPE_CLOSED")
        self.factory.replay()
        for record_ref, captured in self.exposed.values():
            current = self.state["reader"].get_validity(record_ref)
            self.factory.counters["validity_reads"] += 1
            need(current == captured and current.get("status") == "active",
                 "ORIGINAL_CARRIER_RELEVANT_VALIDITY_CHANGED")
    def read(self, ref):
        self.replay()
        raw = self.factory._read(self.state, ref)
        member = self.state["members"][_key(ref)]
        if member["record_ref"] is not None:
            key = canonical(member["record_ref"])
            captured = (copy.deepcopy(member["record_ref"]), copy.deepcopy(member["last_validity"]))
            if key in self.exposed:
                need(self.exposed[key] == captured, "ORIGINAL_CARRIER_RELEVANT_VALIDITY_CHANGED")
            else:
                self.exposed[key] = captured
        self.replay()
        return raw
    def close(self):
        self.closed = True
    def __enter__(self):
        self.replay()
        return self
    def __exit__(self, *_):
        self.close()


def borrow_original_source_custody(**kwargs):
    factory = _CURRENT.get()
    need(type(factory) in (OriginalSourceCustodyFactory, UnavailableSourceCustodyFactory), "ORIGINAL_CARRIER_CURRENT_FACTORY_REQUIRED")
    return factory.borrow(**kwargs)


def selected_original_cost_custody(**kwargs):
    factory = _CURRENT.get()
    # The historical installed interface1.0 remains its explicit selector when
    # there is no new factory operand. New DATA/pool presence selects nothing.
    return None if factory is None else factory.selected_cost(**kwargs)


class UnavailableSourceCustodyFactory:
    """Preserve explicit selection when native/evidence readiness is unavailable."""
    def __init__(self, *, routes, guard, reason):
        self.routes, self.guard, self.reason = copy.deepcopy(routes), guard, reason
        self.closed = False
    def replay(self):
        need(not self.closed, "ORIGINAL_CARRIER_FACTORY_CLOSED")
        self.guard()
    def borrow(self, **kwargs):
        self.replay()
        need(False, "ORIGINAL_CARRIER_SELECTED_11_UNAVAILABLE:" + self.reason)
    def selected_cost(self, **kwargs):
        self.replay()
        rows = [row for row in self.routes if row.get("owning_gate_kind") == "installed_cost"]
        if not rows or (len(rows) == 1 and rows[0] == {"owning_gate_kind": "installed_cost", "interface_version": "1.0"}):
            return None
        need(False, "ORIGINAL_CARRIER_SELECTED_11_UNAVAILABLE:" + self.reason)
    @contextmanager
    def activate(self):
        self.replay()
        need(_CURRENT.get() is None, "ORIGINAL_CARRIER_SECOND_APPLICATION_REFUSED")
        token = _CURRENT.set(self)
        try:
            yield self
        finally:
            _CURRENT.reset(token)
    def close(self):
        self.closed = True
