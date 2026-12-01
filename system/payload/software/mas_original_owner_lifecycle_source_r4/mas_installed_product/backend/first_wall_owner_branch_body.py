"""Three-phase owner BODY over a genuine local installed binding.

Source successor only. Local owning boundary enters and settles the original
phase lease; the original Store retains business CAS and independent readback.
Scientific production intake remains required before any Store preparation.
Source DATA replay supplies no installation or scientific qualification.
"""
import json
import sys
from decimal import Decimal
from types import FunctionType, ModuleType
from .first_wall_original_binding import _OriginalFirstWallBinding
from .first_wall_request_candidate import (canonical, closed, need, parse_raw,
    sha, text, digest, _tree, raw_map_snapshot,
    validate_first_wall_owner_request_source, validate_first_wall_result_read_request_source)

class FirstWallOwnerPortUnbound(RuntimeError):
    pass

def _original_scientific_input_value(raw):
    # The protected consumer already validated the exact original R3 raw.
    # Decimal parsing is for scope/facts joins only; never reserialize this input.
    need(type(raw) is bytes, "ORIGINAL_SCIENTIFIC_INPUT_BYTES_REQUIRED")
    def nonfinite(token):
        raise FirstWallOwnerPortUnbound("ORIGINAL_SCIENTIFIC_INPUT_NONFINITE:" + token)
    value = json.loads(raw.decode("utf-8", errors="strict"),
                       parse_float=Decimal, parse_constant=nonfinite)
    need(type(value) is dict, "ORIGINAL_SCIENTIFIC_INPUT_OBJECT_REQUIRED")
    return value

class _FirstWallOwnerBranchBody:
    """Private conditional BODY. Construction is not a qualification API."""
    def __init__(self, original_binding):
        caller = sys._getframe(1)
        if (type(original_binding) is not _OriginalFirstWallBinding or
            caller.f_code is not _construct_first_wall_body_after_held_prelaunch.__code__ or
            caller.f_globals is not globals()):
            raise FirstWallOwnerPortUnbound("LOCAL_FIXED_BODY_CONSTRUCTION_REQUIRED")
        _OriginalFirstWallBinding._same_scope(original_binding)
        self._original_binding = original_binding
        self._original_ports = None
        self._input_raw = None
        self._prepared_raw = None
        self._scientific_report = None
        self._readback_raw = None
        self._environmental_result = None
        self._environmental_attempts = []
        self._first_cause = None
        self._phase = "SOURCE_BODY_RETAINED"

    def _check(self):
        if self._first_cause is not None:
            raise FirstWallOwnerPortUnbound("ORIGINAL_FIRST_WALL_UNKNOWN_NO_RETRY") from self._first_cause

    def _retain_first(self, error):
        if self._first_cause is None:
            self._first_cause = error
        self._phase = "UNKNOWN_RETAINED"

    def _resolve_same_ports(self, request_raw, inputs):
        # The fixed Source-bound resolver must first qualify the actual Origin.
        # Tuple types and identity checks here never grant that qualification.
        ports, packet = self._original_binding.resolve_original_first_wall_ports(
            request_raw, exact_release_inputs=inputs)
        need(type(ports) is tuple and len(ports) == 4, "ORIGINAL_PORT_TUPLE_REQUIRED")
        namespace, kernel_module, producer_module, transport_module = ports
        need(all(type(module) is ModuleType for module in
                 (kernel_module, producer_module, transport_module)),
             "HELD_SOURCE_MODULE_SHAPE_REQUIRED")
        if self._original_ports is None:
            self._original_ports = ports
        else:
            need(all(current is original for current, original in
                     zip(ports, self._original_ports)), "SAME_ORIGINAL_PORT_CUSTODY_REQUIRED")
        return namespace, kernel_module, producer_module, transport_module, packet

    def _current_phase_lease(self):
        # Same installed Scope, namespace, owner, DB and outer hold. This getter
        # does not construct a lease or authenticate a caller-supplied object.
        lease = self._original_binding.current_original_phase_lease()
        need(lease is not None, "ORIGINAL_PHASE_LEASE_REQUIRED")
        return lease

    @staticmethod
    def _commit(lease, operation, arguments):
        returned = lease.commit_original_business(operation=operation, arguments=arguments)
        need(type(returned) is tuple and len(returned) == 2,
             "ORIGINAL_BUSINESS_COMMIT_RETURN_REQUIRED")
        result, original_operation = returned
        need(original_operation.committed_readback is True,
             "ORIGINAL_BUSINESS_COMMITTED_READBACK_REQUIRED")
        return result

    @staticmethod
    def _scope(value):
        return {k: value[k] for k in
            ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")}

    @staticmethod
    def _readback(readback, result_id, result_sha256, scope, exact_result_raw=None):
        need(type(readback) is dict, "ORIGINAL_READBACK_DATA_REQUIRED")
        _tree(readback)
        closed(readback, ("result", "result_sha256", "result_id"), "readback")
        need(type(readback["result"]) is dict, "ORIGINAL_RESULT_DATA_REQUIRED")
        result_raw = canonical(readback["result"])
        need(readback["result_id"] == result_id and
             readback["result_sha256"] == result_sha256 and
             sha(result_raw) == result_sha256 and
             readback["result"].get("result_id") == result_id and
             readback["result"].get("scope") == scope,
             "EXACT_ORIGINAL_STORE_READBACK_JOIN")
        if exact_result_raw is not None:
            need(result_raw == exact_result_raw, "EXACT_ORIGINAL_RESULT_BYTES_REQUIRED")
        return canonical(readback)

    def _accepted_scientific_input(self, request_raw, inputs):
        request = validate_first_wall_owner_request_source(request_raw)
        self._original_binding.validate_original_request_scope(request["scope"])
        namespace, kernel, producer, custody, packet_raw = self._resolve_same_ports(request_raw, inputs)
        report = self._original_binding.consume_original_scientific_packet(
            request_raw, exact_release_inputs=inputs)
        need(type(report) is dict and
             report.get("production_consumption_allowed") is True and
             report.get("scientific_admission") == "ACCEPTED" and
             report.get("status") == "SCIENTIFIC_INTAKE_ACCEPTED",
             "INDEPENDENT_PRODUCTION_SCIENTIFIC_INTAKE_REQUIRED")
        # These DATA assertions are not the authorization mechanism. Authorization
        # must have been enforced inside the fixed Source-bound production export.
        raw = report.get("original_project_input_raw")
        need(type(raw) is bytes and report.get("original_project_input_sha256") == sha(raw)
             and report.get("original_project_input_bytes") == len(raw)
             and report.get("request_sha256") == sha(request_raw)
             and report.get("packet_sha256") == sha(packet_raw),
             "EXACT_SCIENTIFIC_CONSUMER_REPORT_JOIN")
        value = _original_scientific_input_value(raw)
        need(value.get("schema_version") == "mas-first-wall-scientific-input/0.2-source-proposed"
             and self._scope(value) == request["scope"] and
             value.get("request_id") == request["request_id"] and
             value.get("operation_id") == request["operation_id"] and
             value.get("request_sha256") == sha(request_raw) and
             value.get("scientific_packet_sha256") == sha(packet_raw),
             "QUALIFIED_REQUEST_SCIENTIFIC_SCOPE_JOIN")
        need(value.get("predecessor_snapshot_id") is None and
             value.get("predecessor_result_id") is None and
             value.get("predecessor_result_sha256") is None and
             value.get("delta") is None and
             value.get("delta_reason") == "no_accepted_predecessor",
             "FIRST_BASELINE_PREDECESSOR_REQUIRED")
        self._scientific_report = report  # retains original bytes/tuple, never serialized whole
        return request, value, raw, kernel, producer

    def prepare_first_wall(self, request_raw, *, exact_release_inputs):
        self._check()
        need(type(request_raw) is bytes, "BUILTIN_BYTES_REQUIRED")
        need(self._prepared_raw is None, "PREPARE_ONCE_USE_RESULT_READ_FOR_REPLAY")
        inputs = raw_map_snapshot(exact_release_inputs, "original_release_inputs")
        try:
            with self._original_binding.enter_first_wall_original_boundary(
                    request_raw, exact_release_inputs=inputs, phase="PREPARE"):
                self._phase = "SCIENTIFIC_INTAKE_ATTEMPTED"
                request, value, input_raw, kernel, producer = self._accepted_scientific_input(
                    request_raw, inputs)
                self._input_raw = input_raw
                scope = request["scope"]
                lease = self._current_phase_lease()
                self._phase = "ORIGINAL_STORE_PREPARE_ATTEMPTED"
                persisted_raw = self._commit(lease, "prepare_original_raw",
                    (request["request_id"], scope, sha(input_raw), input_raw))
                need(type(persisted_raw) is bytes and persisted_raw == input_raw and
                     sha(persisted_raw) == sha(input_raw),
                     "EXACT_ORIGINAL_PREPARATION_BYTES_JOIN")
                prepared = {"preparation_id": request["request_id"], "scope": scope,
                    "input_sha256": sha(input_raw), "state": "PREPARED"}
                self._prepared_raw = canonical(prepared)
                self._phase = "ORIGINAL_PREPARATION_RETAINED"
                return json.loads(self._prepared_raw.decode("utf-8"))
        except BaseException as error:
            self._retain_first(error)
            raise

    def start_first_wall(self, request_raw, *, exact_release_inputs):
        self._check()
        need(type(request_raw) is bytes, "BUILTIN_BYTES_REQUIRED")
        need(self._readback_raw is None, "START_ONCE_USE_RESULT_READ_FOR_REPLAY")
        inputs = raw_map_snapshot(exact_release_inputs, "original_release_inputs")
        try:
            with self._original_binding.enter_first_wall_original_boundary(
                    request_raw, exact_release_inputs=inputs, phase="EXPLICIT_START"):
                request, value, input_raw, kernel, producer = self._accepted_scientific_input(
                    request_raw, inputs)
                need(self._input_raw is not None and self._prepared_raw is not None,
                     "ORIGINAL_EXPLICIT_PREPARATION_REQUIRED")
                need(input_raw == self._input_raw, "EXACT_PREPARED_SCIENTIFIC_INPUT_REQUIRED")
                scope = request["scope"]
                lease = self._current_phase_lease()
                self._phase = "ORIGINAL_ONCE_CLAIM_ATTEMPTED"
                claim = self._commit(lease, "claim",
                    (request["request_id"], request["operation_id"], scope, sha(input_raw)))
                need(type(claim) is tuple and len(claim) == 2,
                     "ORIGINAL_ONCE_WITH_STATUS_REQUIRED")
                pair, running_status = claim
                need(type(pair) is tuple and len(pair) == 2 and
                     type(pair[0]) is str and 0 < len(pair[0]) <= 256 and pair[1] is True,
                     "ORIGINAL_ONCE_OUTCOME_DATA_REQUIRED")
                job = pair[0]
                need(type(running_status) is dict and running_status.get("job_id") == job and
                     running_status.get("preparation_id") == request["request_id"] and
                     running_status.get("scope") == scope and
                     running_status.get("input_sha256") == sha(input_raw) and
                     running_status.get("state") == "RUNNING" and
                     running_status.get("sealed_result") is None,
                     "EXACT_ORIGINAL_RUNNING_STATUS_JOIN")
                self._phase = "OWNER_ENV_CALL_ATTEMPTED"
                routed = producer.produce_baseline_qualified(input_raw,
                    original_attempts=self._environmental_attempts)
                # Retain the original ENV object before validation or copying.
                # BODY must not conceal an upstream input mismatch by relabelling it.
                self._environmental_result = routed
                need(type(routed) is dict and type(routed.get("facts")) is dict,
                     "OWNER_ENV_RESULT_DATA_REQUIRED")
                _tree(routed)
                original_facts = routed["facts"]
                need(routed.get("input_sha256") == sha(input_raw) and
                     original_facts.get("request_sha256") == sha(request_raw) and
                     original_facts.get("scientific_packet_sha256") ==
                         self._scientific_report["packet_sha256"] and
                     original_facts.get("raw_snapshot_sha256") == value["raw_snapshot_sha256"] and
                     original_facts.get("component_id") == value["component_id"] and
                     original_facts.get("coverage") == value["coverage"],
                     "EXACT_OWNER_ENV_INPUT_AND_COVERAGE_JOIN")
                # Enrich an independent JSON DATA copy; keep original ENV output intact.
                routed = json.loads(canonical(routed).decode("utf-8"))
                facts = routed["facts"]
                facts["scientific_input_sha256"] = sha(input_raw)
                facts["scientific_packet_sha256"] = self._scientific_report["packet_sha256"]
                facts["request_sha256"] = sha(request_raw)
                facts["input_coverage"] = value["coverage"]
                # Preserve all owning ENV output claim flags. BODY does not upgrade
                # a Source mechanism result into a scientific or formal result.
                result = {"result_id": job + "_RESULT", "scope": scope,
                    "input_sha256": sha(input_raw), "sealed": True,
                    "formal_consumption_allowed": False, "facts": facts,
                    "report_view": facts, "explanation_view": facts, "mechanism": routed}
                result_raw = canonical(result)
                self._phase = "ORIGINAL_STORE_SEAL_ATTEMPTED"
                sealed_status = self._commit(lease, "seal",
                    (job, scope, sha(input_raw), result))
                need(type(sealed_status) is dict and sealed_status.get("job_id") == job and
                     sealed_status.get("preparation_id") == request["request_id"] and
                     sealed_status.get("scope") == scope and
                     sealed_status.get("input_sha256") == sha(input_raw) and
                     sealed_status.get("state") == "COMPLETED",
                     "EXACT_ORIGINAL_COMPLETED_STATUS_JOIN")
                self._readback_raw = self._readback(sealed_status.get("sealed_result"),
                    result["result_id"], sha(result_raw), scope, result_raw)
                self._phase = "OWNER_COPY_SEALED_INDEPENDENT_RECEIPT_PENDING"
                return json.loads(self._readback_raw.decode("utf-8"))
        except BaseException as error:
            self._retain_first(error)
            raise

    def read_first_wall_result(self, request_raw):
        self._check()
        need(type(request_raw) is bytes, "BUILTIN_BYTES_REQUIRED")
        try:
            with self._original_binding.enter_first_wall_original_boundary(
                    request_raw, exact_release_inputs={}, phase="READ_ONLY_RESULT"):
                value = self._original_binding.validate_original_read_packet(request_raw)
                expected_request = validate_first_wall_result_read_request_source(request_raw)
                need(value == expected_request, "FIXED_READ_VALIDATOR_DATA_JOIN")
                scope = value["scope"]
                if self._input_raw is not None:
                    expected = self._scope(_original_scientific_input_value(self._input_raw))
                    need(scope == expected, "EXACT_ORIGINAL_READ_SCOPE_REQUIRED")
                # Independent restart needs only the exact result request and
                # actual qualified original READ lease. It does not require old
                # BODY RAM, input extraction, release consumption or ENV execution.
                lease = self._current_phase_lease()
                self._phase = "ORIGINAL_READ_ONLY_ATTEMPTED"
                readback = lease.read_original_business_result(
                    value["result_id"], value["result_sha256"], scope)
                raw = self._readback(readback, value["result_id"], value["result_sha256"], scope)
                return json.loads(raw.decode("utf-8"))
        except BaseException as error:
            self._retain_first(error)
            raise

    def read_first_wall_result_with_original_parent_member_v1(self, request_raw):
        """One genuine READ lease; return its original carrier/raw/ledger unchanged."""
        from types import MappingProxyType
        need(type(self) is _FirstWallOwnerBranchBody, "ORIGINAL_BODY_CLASS_REQUIRED")
        self._check()
        need(type(request_raw) is bytes, "BUILTIN_BYTES_REQUIRED")
        try:
            with self._original_binding.enter_first_wall_original_boundary(
                    request_raw, exact_release_inputs={}, phase="READ_ONLY_RESULT"):
                value = self._original_binding.validate_original_read_packet(request_raw)
                expected_request = validate_first_wall_result_read_request_source(request_raw)
                need(value == expected_request, "FIXED_READ_VALIDATOR_DATA_JOIN")
                scope = value["scope"]
                if self._input_raw is not None:
                    expected = self._scope(_original_scientific_input_value(self._input_raw))
                    need(scope == expected, "EXACT_ORIGINAL_READ_SCOPE_REQUIRED")
                lease = self._current_phase_lease()
                self._phase = "ORIGINAL_READ_ONLY_ATTEMPTED"
                # The original sole lease verifies this new fixed namespace
                # export/class/Code/globals and READ permission before its call.
                returned = lease.read_original_business_result_with_original_parent_member_v1(
                    value["result_id"], value["result_sha256"], scope)
                need(type(returned) is tuple and len(returned) == 3,
                     "ORIGINAL_PARENT_READ_TUPLE_THREE_REQUIRED")
                carrier, original_parent_raw, ledger = returned
                need(type(carrier) is dict and type(original_parent_raw) is bytes and
                     type(ledger) is MappingProxyType, "ORIGINAL_PARENT_READ_OBJECT_TYPES_REQUIRED")
                _tree(carrier)
                closed(carrier, ("result", "result_sha256", "result_id"), "readback")
                decoded = json.loads(original_parent_raw.decode("utf-8", errors="strict"))
                _tree(decoded)
                need(type(decoded) is dict and sha(original_parent_raw) == value["result_sha256"] and
                     carrier["result_sha256"] == value["result_sha256"] and
                     carrier["result_id"] == value["result_id"] and
                     carrier["result"] == decoded and decoded.get("result_id") == value["result_id"] and
                     decoded.get("scope") == scope and decoded.get("sealed") is True and
                     decoded.get("facts") == decoded.get("report_view") == decoded.get("explanation_view"),
                     "EXACT_ORIGINAL_PARENT_READBACK_JOIN")
                ledger_keys = ("result_id", "scope5", "input_sha256", "original_parent_raw_pin",
                               "original_parent_member_ref")
                need(all(type(key) is str for key in ledger) and set(ledger) == set(ledger_keys) and
                     type(ledger["result_id"]) is str and type(ledger["input_sha256"]) is str and
                     type(ledger["scope5"]) is MappingProxyType and
                     type(ledger["original_parent_raw_pin"]) is MappingProxyType and
                     ledger["original_parent_member_ref"] is None,
                     "ORIGINAL_PARENT_OWNER_LEDGER_CLOSED_FIVE_REQUIRED")
                scope5, pin = ledger["scope5"], ledger["original_parent_raw_pin"]
                scope_keys = ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")
                need(all(type(key) is str for key in scope5) and set(scope5) == set(scope_keys) and
                     all(type(item) is str for item in scope5.values()) and
                     all(type(key) is str for key in pin) and set(pin) == {"bytes", "sha256"} and
                     type(pin["bytes"]) is int and type(pin["sha256"]) is str and
                     ledger["result_id"] == value["result_id"] and
                     ledger["input_sha256"] == decoded.get("input_sha256") and
                     dict(scope5) == scope and pin["bytes"] == len(original_parent_raw) and
                     pin["sha256"] == value["result_sha256"],
                     "ORIGINAL_PARENT_OWNER_LEDGER_EXACT_JOIN")
                # None is truthful: the original Store has no accepted member_ref
                # source. Raw retention works; the new postseal locator is missing.
                return returned
        except BaseException as error:
            self._retain_first(error)
            raise
def _construct_first_wall_body_after_held_prelaunch(original_binding):
    # Check exact original class before reading supplied attributes or callbacks.
    if type(original_binding) is not _OriginalFirstWallBinding:
        raise FirstWallOwnerPortUnbound("LOCAL_GENUINE_ORIGINAL_BINDING_REQUIRED")
    scope = _OriginalFirstWallBinding._same_scope(original_binding)
    module, member_id, function = scope.require_original_business_export_v1(
        "c12", "bootstrap_original_first_wall_application")
    caller = sys._getframe(1)
    if (type(module) is not ModuleType or type(member_id) is not str or
        type(function) is not FunctionType or
        caller.f_code is not function.__code__ or caller.f_globals is not vars(module) or
        caller.f_locals.get("scope") is not scope or
        caller.f_locals.get("binding") is not original_binding):
        raise FirstWallOwnerPortUnbound("LOCAL_FIXED_C12_BODY_CALLER_REQUIRED")
    return _FirstWallOwnerBranchBody(original_binding)
