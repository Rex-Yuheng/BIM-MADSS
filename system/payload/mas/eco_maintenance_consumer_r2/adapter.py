"""One exact-C0/r maintenance engine behind a fixed current-owner resolver.

Normal callers supply declarations, never qualification flags, adapters, roots,
raw evidence or callbacks. Only the existing ECO service owner anchor may return
the authenticated owner. Its current bridge must additionally qualify this exact
consumer Source, inputs, admitted members and execution use. The DTO below is a
private integration output, not a caller authentication token.

Fixtures replace that private owner seam only. Original parameter evidence,
quantity/coverage/use checks and the unchanged pure discount computation are
the same engine. No Store, old Agent or price lookup is imported or called.
"""
from __future__ import annotations

from contextlib import contextmanager
import copy
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from eco_service_profile import _workspace
from types import MappingProxyType
from typing import Any, Mapping, Protocol

import eco_maintenance_consumer_r1.adapter as r1
from eco_service_intake_candidate import intake
from eco_service_intake_candidate.file_custody import HeldFiles, no_reparse, relative


CONTRACT = "mas-eco-maintenance-consumer/0.2-source-candidate"
OWNER_ANCHOR = "eco_service_profile.py::resolve_current_eco_service_owner"
ENGINE = "eco_maintenance_consumer_r2.adapter::_engine"
_RUNTIME = Path(__file__).resolve().parents[2]
_R1 = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/eco_maintenance_consumer_r1/adapter.py",
       "bytes": 14449, "sha256": "dfaa12f9753b002ffbde5867769c24ec82b14abed653bad36eacd20a00a6e7f1"}
_CONTEXT_FIELDS = ("project_id", "snapshot_id", "scope_id", "assessment_context_sha256", "price_date_or_year")
_COVERAGE_FIELDS = ("cost_service_id", "coverage_scope_ids", "operation", "event_year", "included_scopes", "unknown_scopes")
_MEMBER_POINTER_KEYS = {"native_unit", "amount", "included_scopes", "permitted_use"}
_INLINE_FACTS_POINTERS = {"native_unit": "/facts/native_unit", "amount": "/facts/amount_lexeme",
    "included_scopes": "/facts/included_scopes", "permitted_use": "/facts/permitted_use",
    "source_price_context": "/facts/price_date_or_year"}


@dataclass(frozen=True)
class _MaintenanceBinding:
    """Returned only by the authenticated owner after its actual owning checks."""
    request_sha256: str
    consumer_source_refs_sha256: str
    bound_claims: Mapping[str, str]
    evidence_root: Path
    fixture_only: bool
    owner_qualification_ref: str
    release_admission_ref: str
    execution_authorization_ref: str


class _MaintenanceOwner(Protocol):
    """Extension of the existing original owner adapter, not a new registry.

    The owner must authenticate its current registration/nonrevocation, exact
    consumer Source/schema, permitted maintenance use, exact project/snapshot,
    C0 owner result, official local member admission, original final reviews,
    native quantities, disjoint year-0 coverage and current execution permission.
    JSON booleans and signed-looking fields are not an implementation of these
    owning checks. No caller can supply this port to the normal public API.
    """
    def qualify_maintenance_inputs(self, binding, *, request, candidate_source_refs,
                                   context, installed_cost_basis, discount_context) -> _MaintenanceBinding: ...


def _need(value, code):
    if not value:
        raise ValueError(code)


def _sha(value):
    return hashlib.sha256(r1._canonical(value)).hexdigest()


def _request(context, basis, rate):
    quantities = [line.get("native_quantity") for line in basis.get("cost_lines", [])] if isinstance(basis, dict) else None
    coverage = [{key: line.get(key) for key in _COVERAGE_FIELDS} for line in basis.get("cost_lines", [])] if isinstance(basis, dict) else None
    claims = {"project_context": _sha(context), "installed_cost_basis": _sha(basis), "discount_context": _sha(rate),
              "native_quantities": _sha(quantities), "installed_coverage": _sha(coverage),
              "admitted_source_members": _sha([line.get("source_member_ref") for line in basis.get("cost_lines", [])]
                                              if isinstance(basis, dict) else None),
              "original_source_use_and_pointers": _sha([{key: line.get(key) for key in ("source_permitted_use", "source_field_pointers")}
                                                        for line in basis.get("cost_lines", [])] if isinstance(basis, dict) else None),
              "permitted_use": _sha({"method_profile_id": r1._PROFILE, "use": "maintenance_sensitivity",
                                     "rate_permitted_use": rate.get("permitted_use") if isinstance(rate, dict) else None})}
    return MappingProxyType({"consumer_contract": CONTRACT, "operation": "consume_exact_project_maintenance",
                             "method_profile_id": r1._PROFILE, "claim_hashes": claims})


@contextmanager
def _source_custody():
    """Finite exact Source set, retained throughout qualification and calculation."""
    dynamic = [Path(__file__).resolve(), Path(__file__).resolve().with_name("__init__.py"),
               Path(intake.__file__).resolve(), Path(intake.__file__).resolve().with_name("contracts.py"),
               Path(intake.__file__).resolve().with_name("file_custody.py")]
    fixed = [_R1, r1._IMPLEMENTATION, r1._PREPARATION]
    names = [path.relative_to(_workspace()).as_posix() for path in dynamic] + [pin["relative_path"] for pin in fixed]
    with HeldFiles(_workspace(), names) as held:
        for pin in fixed:
            _need(r1._pin(held.raw[pin["relative_path"]]) == {key: pin[key] for key in ("bytes", "sha256")},
                  "EXACT_MAINTENANCE_SOURCE_PIN_MISMATCH")
        refs = tuple({"path": name, **r1._pin(held.raw[name])} for name in names)
        yield refs


def _resolve_current_owner(request):
    # The already-owned normal resolver is the sole real anchor. No alternate
    # resolver, setter, caller port or directory scan is supported.
    return intake._resolve_current_owner(request)


def _strict(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            _need(key not in value, "DUPLICATE_PARAMETER_EVIDENCE_KEY")
            value[key] = item
        return value
    def nonfinite(_):
        raise ValueError("NONFINITE_PARAMETER_EVIDENCE_JSON")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)
    _need(type(value) is dict, "PARAMETER_EVIDENCE_OBJECT_REQUIRED")
    return value


def _same_context(record, context):
    for name in _CONTEXT_FIELDS:
        _need(record.get(name) == context.get(name), "PARAMETER_EVIDENCE_CONTEXT_IDENTITY_MISMATCH:" + name)


def _projected_mittel_field(original, line, pointers, *, fixture):
    """Replay the exact admitted inline projection after fixed-owner checks."""
    facts, member = original.get("facts", {}), line["source_member_ref"]
    _need(original.get("schema_version") == "col-material-mode-installed-service-cost-facts/1.0-source-candidate" and
          original.get("family") == "material_mode_installed_service_cost_facts" and
          original.get("mode_id") == "material_mode" and original.get("workflow_path") == "path_b" and
          original.get("member_record_id") == member.get("member_record_id") and
          pointers == original.get("source_field_pointers") == _INLINE_FACTS_POINTERS and
          line.get("source_amount_field") == facts.get("amount_field") == "Mittel" and
          facts.get("amount_origin") == "original_full_installed_service_Mittel_no_EP_reconstruction" and
          facts.get("source_type") == "SIRADOS" and facts.get("native_unit") == "m2" and
          facts.get("currency") == "EUR" and facts.get("tax_basis") == "net_excluding_MwSt" and
          facts.get("amount_lexeme") == line.get("source_price_lexeme") and
          facts.get("price_date_or_year") == line.get("source_price_date_or_year") and
          facts.get("unknown_scopes") == line.get("unknown_scopes") and
          original.get("runtime_external_dossier_dereference_allowed") is False and
          original.get("raw_whole_record_transfer_to_MAS") is False,
          "ORIGINAL_INSTALLED_AMOUNT_FIELD_BINDING_MISMATCH")
    release = original.get("release_binding", {})
    commit = release.get("producer_commit")
    _need(fixture or (release.get("state") == "issued" and release.get("release_id") == member.get("release_id") and
          type(commit) is str and len(commit) == 40 and all(char in "0123456789abcdef" for char in commit) and
          commit == member.get("producer_commit")), "UNISSUED_INLINE_COST_FACTS_NOT_CONSUMABLE")
    context, metadata = line.get("source_price_context"), line.get("price_context_field_pointers")
    _need(type(context) is dict and context.get("currency") == "EUR" and
          context.get("price_date_or_year") == facts.get("price_date_or_year"), "ORIGINAL_PRICE_CONTEXT_LITERAL_MISMATCH")
    if metadata is not None:
        _need(type(metadata) is dict and set(metadata) == set(context), "EXACT_PRICE_CONTEXT_POINTER_SET_REQUIRED")
        for key, pointer in metadata.items():
            _need(r1._pointer(original, pointer) == context[key], "ORIGINAL_PRICE_CONTEXT_LITERAL_MISMATCH")


def _check_qualification(owner, binding, qualification, request, source_refs, *, fixture):
    _need(type(qualification) is _MaintenanceBinding, "EXACT_MAINTENANCE_OWNER_BINDING_REQUIRED")
    _need(qualification.request_sha256 == _sha(dict(request)) and dict(qualification.bound_claims) == request["claim_hashes"],
          "MAINTENANCE_OWNER_EXACT_INPUT_HASH_MISMATCH")
    _need(qualification.consumer_source_refs_sha256 == _sha(list(source_refs)), "MAINTENANCE_OWNER_CONSUMER_SOURCE_HASH_MISMATCH")
    _need(type(qualification.fixture_only) is bool and qualification.fixture_only is fixture and binding.fixture_only is fixture,
          "MAINTENANCE_FIXTURE_PROMOTION_FORBIDDEN")
    root = no_reparse(Path(qualification.evidence_root))
    _need(root == binding.local_root, "MAINTENANCE_OWNER_EVIDENCE_NAMESPACE_MISMATCH")
    _need(fixture or root == _workspace(), "PRODUCTION_FIXED_NAMESPACE_REQUIRED")
    _need(owner.authenticated_role() == intake.ECO_ROLE, "ROLE_SCOPE_FORBIDDEN")
    for ref in (qualification.owner_qualification_ref, qualification.release_admission_ref, qualification.execution_authorization_ref):
        _need(type(ref) is str and bool(ref), "EXACT_MAINTENANCE_OWNER_REFERENCE_REQUIRED")
        _need(fixture or not ref.startswith(("SYNTHETIC", "_fixture/")), "MAINTENANCE_FIXTURE_PROMOTION_FORBIDDEN")
    return root


@contextmanager
def _parameter_evidence(root, basis, rate, context, *, fixture, fixture_owner):
    pins = {}
    for pin in r1._all_pins([basis, rate]):
        _need(r1.preparation._pin_valid(pin), "EXACT_PARAMETER_EVIDENCE_PIN_INVALID")
        name = str(relative(pin["relative_path"]))
        _need(name not in pins or pins[name] == pin, "CONFLICTING_PARAMETER_EVIDENCE_PIN")
        pins[name] = pin
    _need(pins, "EXACT_PARAMETER_EVIDENCE_REQUIRED")
    with HeldFiles(root, tuple(pins)) as held:
        records = {}
        if fixture:
            _need(set(fixture_owner.raw_by_path) == set(pins), "EXACT_FIXTURE_EVIDENCE_SET_MISMATCH")
        for name, pin in pins.items():
            raw = held.raw[name]
            _need(r1._pin(raw) == {key: pin[key] for key in ("bytes", "sha256")}, "EXACT_PARAMETER_EVIDENCE_PIN_MISMATCH")
            if fixture:
                _need(fixture_owner.raw_by_path[name] == raw, "EXACT_PARAMETER_EVIDENCE_PIN_MISMATCH")
            record = _strict(raw)
            _need(record.get("fixture_only") is fixture, "MAINTENANCE_FIXTURE_EVIDENCE_REFUSED")
            records[name] = record
        initial = records[basis["initial_cost_result_ref"]["relative_path"]]
        discount = records[rate["context_pin"]["relative_path"]]
        coverage = records[basis["coverage_receipt_ref"]["relative_path"]]
        for record in (initial, discount, coverage):
            _same_context(record, context)
        _need(r1._pointer(initial, basis.get("amount_source_pointer")) == basis["amount_lexeme"], "C0_ORIGINAL_LITERAL_BINDING_MISMATCH")
        _need(r1._pointer(discount, rate.get("rate_source_pointer")) == rate["real_discount_rate_lexeme"], "RATE_ORIGINAL_LITERAL_BINDING_MISMATCH")
        _need(initial.get("currency") == "EUR" and initial.get("cost_lines") == basis["cost_lines"], "OWNING_C0_ORIGINAL_LEDGER_BINDING_MISMATCH")
        _need(discount.get("rate_kind") == "real" and type(discount.get("study_period_years")) is int and
              discount["study_period_years"] == 50 and discount.get("permitted_use") == rate["permitted_use"],
              "EXACT_RATE_PERIOD_OR_PERMITTED_USE_BINDING_MISMATCH")
        expected_coverage = [{key: line[key] for key in _COVERAGE_FIELDS} for line in basis["cost_lines"]]
        _need(r1._pointer(coverage, basis.get("coverage_source_pointer")) == expected_coverage,
              "ORIGINAL_INSTALLED_COVERAGE_BINDING_MISMATCH")
        for line in basis["cost_lines"]:
            quantity, member = line["native_quantity"], line["source_member_ref"]
            measurement = records[quantity["measurement_ref"]["relative_path"]]
            _same_context(measurement, context)
            _need(r1._pointer(measurement, quantity.get("quantity_source_pointer")) == {
                "value_lexeme": quantity["value_lexeme"], "unit": quantity["unit"]}, "ORIGINAL_NATIVE_QUANTITY_LITERAL_BINDING_MISMATCH")
            sources = [pin for pin in line["source_pins"] if pin["sha256"] == member["member_sha256"]]
            _need(len(sources) == 1, "EXACT_INSTALLED_MEMBER_ORIGINAL_HASH_REQUIRED")
            original = records[sources[0]["relative_path"]]
            # Member/manifest identity is authenticated by the existing owner
            # against the external immutable index. Do not require circular
            # member/manifest hashes or project fields inside a COL profile.
            pointers = line.get("source_field_pointers")
            _need(type(pointers) is dict and set(pointers) in (_MEMBER_POINTER_KEYS, set(_INLINE_FACTS_POINTERS)),
                  "EXACT_MEMBER_FIELD_POINTERS_REQUIRED")
            source_amount = r1._pointer(original, pointers["amount"])
            _need(type(source_amount) is str and r1.preparation._number(source_amount) is not None,
                  "ORIGINAL_INSTALLED_SOURCE_AMOUNT_LEXEME_REQUIRED")
            if pointers["amount"].rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~") == line["source_amount_field"]:
                _need(set(pointers) == _MEMBER_POINTER_KEYS, "EXACT_MEMBER_FIELD_POINTERS_REQUIRED")
            else:
                _projected_mittel_field(original, line, pointers, fixture=fixture)
            _need(r1._pointer(original, pointers["native_unit"]) == line["source_native_unit"] and
                  r1._pointer(original, pointers["included_scopes"]) == line["included_scopes"] and
                  type(line.get("source_permitted_use")) is list and bool(line["source_permitted_use"]) and
                  r1._pointer(original, pointers["permitted_use"]) == line["source_permitted_use"],
                  "INSTALLED_MEMBER_UNIT_SCOPE_OR_PERMITTED_USE_MISMATCH")
        yield records, held.observations()


def _unavailable(result, code, *, invalid=False):
    result.update(status="invalid" if invalid else "unavailable", reason=code,
                  maintenance_NPV_EUR=None, fixture_maintenance_NPV_EUR=None,
                  exact_original_parameter_evidence_verified=False, current_owner_binding_verified=False,
                  formula_evaluated=False, annual_amount_real_eur=None, cash_flow_ledger=None)
    # A post-use custody rejection may leave calculation_attempted=True, but it
    # never returns an eligible formula result or numeric candidate ledger.
    result["consumer_binding"].update(status="invalid" if invalid else "unbound", reason=code)
    if invalid:
        result["invalid"].append({"path": "/maintenance_consumer", "reason": code})
    return result


def _engine(*, context, installed_cost_basis, discount_context, _fixture_owner=None):
    """The sole normal engine; fixtures replace only the private owner seam."""
    fixture = _fixture_owner is not None
    basis, rate = copy.deepcopy(installed_cost_basis), copy.deepcopy(discount_context)
    result = r1._prepare(context=context, installed_cost_basis=basis, discount_context=rate, fixture=fixture)
    context = result["project_context"]
    result.update(schema_version=CONTRACT, engine=ENGINE, current_owner_binding_verified=False,
                  exact_original_parameter_evidence_verified=False, current_consumer_activated=False,
                  qualification_ref=None, release_admission_ref=None, execution_authorization_ref=None)
    result["consumer_binding"].update(interface="consume_maintenance_consumer(context=..., installed_cost_basis=..., discount_context=...)",
        normal_candidate_consumer_available=True, owner_resolver_anchor=OWNER_ANCHOR,
        qualification_source="fixed_original_owner_only", status="unbound", reason=None)
    if result["invalid"]:
        return _unavailable(result, result["invalid"][0]["reason"], invalid=True)
    request = _request(context, basis, rate)
    result["request_sha256"] = _sha(dict(request))
    result["exact_claim_hashes"] = copy.deepcopy(request["claim_hashes"])
    try:
        with _source_custody() as source_refs:
            owner = _fixture_owner if fixture else _resolve_current_owner(request)
            binding = intake._check_binding(owner, request)
            _need(binding.fixture_only is fixture, "MAINTENANCE_FIXTURE_PROMOTION_FORBIDDEN")
            if result["status"] != "prepared_declared_C0_and_r_needs_exact_evidence_binding":
                return _unavailable(result, "EXACT_PROJECT_C0_AND_R_REQUIRED_BEFORE_CONSUMPTION")
            qualify = getattr(owner, "qualify_maintenance_inputs", None)
            _need(callable(qualify), "MAINTENANCE_OWNER_QUALIFICATION_NOT_BOUND")
            qualification = qualify(binding, request=request, candidate_source_refs=source_refs,
                context=context, installed_cost_basis=basis, discount_context=rate)
            root = _check_qualification(owner, binding, qualification, request, source_refs, fixture=fixture)
            with _parameter_evidence(root, basis, rate, context, fixture=fixture, fixture_owner=_fixture_owner) as (records, observations):
                c0, discount_rate = float(basis["amount_lexeme"]), float(rate["real_discount_rate_lexeme"])
                _need(math.isfinite(c0) and math.isfinite(discount_rate) and discount_rate > -1, "PARAMETER_BINARY64_RANGE_INVALID")
                # Reused method unchanged: annual rounding first, event years
                # 1..50, existing pure functions and their original float ABI.
                result["calculation_attempted"] = True
                annual = round(c0 * 0.001, 6)
                helpers = r1._pure_discount_helpers()
                try:
                    ledger = [{"method_profile_id": r1._PROFILE, "event_year": year, "amount_real_eur": annual,
                               "real_discount_rate_lexeme": rate["real_discount_rate_lexeme"],
                               "present_value_unrounded_eur": helpers["present_value_once"](annual, year, discount_rate)}
                              for year in range(1, 51)]
                    npv = helpers["present_value_series"](annual, 50, discount_rate, escalation_rate=0.0)
                except (ArithmeticError, ValueError) as error:
                    raise ValueError("EXISTING_DISCOUNT_HELPER_NUMERIC_RANGE_REFUSAL") from error
                _need(math.isfinite(annual) and math.isfinite(npv) and
                      all(math.isfinite(line["present_value_unrounded_eur"]) for line in ledger),
                      "EXISTING_DISCOUNT_HELPER_NONFINITE_REFUSAL")
            result.update(status="fixture_evaluated_not_a_project_result" if fixture else "owner_qualified_maintenance_candidate_evaluated",
                formula_evaluated=True, annual_amount_real_eur=annual, cash_flow_ledger=ledger,
                maintenance_NPV_EUR=None if fixture else round(npv, 6),
                fixture_maintenance_NPV_EUR=round(npv, 6) if fixture else None,
                exact_original_parameter_evidence_verified=True, current_owner_binding_verified=not fixture,
                qualification_ref=qualification.owner_qualification_ref, release_admission_ref=qualification.release_admission_ref,
                execution_authorization_ref=qualification.execution_authorization_ref,
                parameter_binary64={"C0": c0.hex(), "real_discount_rate": discount_rate.hex()},
                evidence_custody=observations, source_refs=copy.deepcopy(list(source_refs)),
                actual_ECO_called=not fixture, private_price_payloads_read=not fixture)
            result["consumer_binding"].update(status="fixture_verified" if fixture else "owner_qualified_candidate_consumed",
                parameter_binding_status="exact_original_bytes_pointers_context_quantity_coverage_use_verified",
                reason=None, owning_execution_qualification_created=False)
            # Result sealing, Store persistence and release/admission claims are
            # separate owning events. This adapter creates none of them.
            return result
    except (ValueError, KeyError, TypeError, OSError, ArithmeticError) as error:
        code = getattr(error, "reason_code", str(error))
        return _unavailable(result, code, invalid=code not in {
            "CURRENT_ECO_SERVICE_PROFILE_NOT_BOUND", "MAINTENANCE_OWNER_QUALIFICATION_NOT_BOUND"})


class _FixtureOwner:
    """Synthetic qualification seam only; no real owner admission or approval."""
    def __init__(self, root, evidence_items):
        self.root = no_reparse(Path(root).resolve())
        _need(self.root.is_dir() and self.root.name.startswith("mas_eco_maintenance_r2_fixture_") and
              not self.root.is_relative_to(_workspace()) and not _workspace().is_relative_to(self.root),
              "FIXTURE_REQUIRES_EXTERNAL_UNIQUE_TEST_ROOT")
        _need(type(evidence_items) is list, "EXACT_FIXTURE_EVIDENCE_ITEMS_REQUIRED")
        self.raw_by_path = {}
        for item in evidence_items:
            pin, raw = item["pin"], item["raw"]
            _need(r1.preparation._pin_valid(pin) and type(raw) is bytes and
                  r1._pin(raw) == {key: pin[key] for key in ("bytes", "sha256")}, "EXACT_PARAMETER_EVIDENCE_PIN_MISMATCH")
            name = str(relative(pin["relative_path"]))
            _need(name not in self.raw_by_path, "DUPLICATE_FIXTURE_EVIDENCE_PATH")
            self.raw_by_path[name] = raw

    def verify_current_bridge(self, request, candidate_source_refs):
        _need(len(candidate_source_refs) == 9, "FIXTURE_ORIGINAL_OWNER_SOURCE_SET_MISMATCH")
        return intake.OwnerBinding(request, self.root, self.root, True, "_fixture/SYNTHETIC-maintenance-owner")

    def authenticated_role(self):
        return intake.ECO_ROLE

    def verify_member_review(self, *args):
        raise ValueError("FIXTURE_NO_REAL_REVIEW")

    def admit_local(self, *args):
        raise ValueError("FIXTURE_NO_REAL_ADMISSION")

    def require_admission(self, *args):
        raise ValueError("FIXTURE_NO_REAL_ADMISSION")

    def qualify_maintenance_inputs(self, binding, *, request, candidate_source_refs, **declarations):
        _need(binding.fixture_only and candidate_source_refs, "FIXTURE_OWNER_SEAM_ONLY")
        return _MaintenanceBinding(_sha(dict(request)), _sha(list(candidate_source_refs)), MappingProxyType(copy.deepcopy(request["claim_hashes"])),
            self.root, True, "SYNTHETIC_OWNER_QUALIFICATION_NON_EVIDENCE",
            "SYNTHETIC_RELEASE_ADMISSION_NON_EVIDENCE", "SYNTHETIC_EXECUTION_PERMISSION_NON_EVIDENCE")


def consume_maintenance_consumer(*, context: dict | None = None, installed_cost_basis: dict | None = None,
                                discount_context: dict | None = None) -> dict[str, Any]:
    """Normal exact-rate candidate consumer; unbound current use stays unavailable."""
    return _engine(context=context, installed_cost_basis=installed_cost_basis, discount_context=discount_context)


def consume_maintenance_consumer_fixture(*, context: dict, installed_cost_basis: dict, discount_context: dict,
        evidence_items: list[dict], fixture_root: Path | str) -> dict[str, Any]:
    """Inject only synthetic private qualification into the same normal engine."""
    try:
        owner = _FixtureOwner(fixture_root, evidence_items)
    except (ValueError, KeyError, TypeError, OSError) as error:
        # Keep malformed fixture evidence typed without entering calculation.
        result = r1._prepare(context=context, installed_cost_basis=installed_cost_basis,
            discount_context=discount_context, fixture=True)
        result.update(schema_version=CONTRACT, engine=ENGINE, exact_original_parameter_evidence_verified=False)
        return _unavailable(result, getattr(error, "reason_code", str(error)), invalid=True)
    return _engine(context=context, installed_cost_basis=installed_cost_basis, discount_context=discount_context,
                   _fixture_owner=owner)
