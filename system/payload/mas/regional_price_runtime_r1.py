"""Root-bound normal regional lookup on an existing serial Owner capability.

No selector is scanned or loaded here. The original Owner supplies its already
loaded DemoContextAdmission and its own new command revision in a bounded scope.
The geographic lookup and the original price-application eligibility are separate
DTOs. Neither returns a project cost or applies the factor.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import copy
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from regional_price_context_r1 import _RegionalFactorDatabase, _canonical, _unavailable


BINDING_SCHEMA = "mas-regional-price-release-owner-binding/1.0"
LOOKUP_SCHEMA = "mas-local-regional-price-factor-lookup/0.1-source"
RELEASE_ID = "COL-REGIONAL-PRICE-FACTORS-SIRADOS-2026-STATE-R1"
PRODUCER_COMMIT = "06e5a7fd12b26393aa14b5da7091bb1dd29c268d"
MEMBER_PINS = {
    "database": (69632, "60a21b3c384c91bcecb94c0a54f40f47d759817bac40a4cc75713d4e495b95ff"),
    "facts": (7673, "be8ee8cfba86f6d849841e0b6dd6bf175a01c733ad55c8d42457849d46583534"),
    "contract": (7679, "5ee5769daf765c0f37ee4548190a2dbfb78289a9391841e22fd76671f65681d3"),
}
IDENTITY_KEYS = ("mode", "workflow_path", "project_id", "session_id", "context_revision")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_REVISION = re.compile(r"context-input:sha256:[0-9a-f]{64}\Z")
_OWNER = ContextVar("mas_regional_price_normal_owner_capability_r1", default=None)


def _need(value, reason):
    if not value:
        raise ValueError(reason)


def _pin(ref):
    _need(type(ref) is dict and type(ref.get("relative_path")) is str and
          type(ref.get("bytes")) is int and ref["bytes"] > 0 and
          type(ref.get("sha256")) is str and _SHA.fullmatch(ref["sha256"]), "library_not_admitted")
    name = ref["relative_path"]
    relative = Path(name)
    _need(not relative.is_absolute() and ".." not in relative.parts and "\\" not in name and
          relative.as_posix() == name, "library_not_admitted")
    return {key: ref[key] for key in ("relative_path", "bytes", "sha256")}


def _bound_policy(policy, identity, source_refs, source_raw):
    """Replay the exact regional subsection of an already genuine Root policy."""
    _need(type(policy) is dict and policy.get("fixture_only", False) is False, "library_not_admitted")
    _need(type(identity) is dict and set(identity) == set(IDENTITY_KEYS) and
          all(type(identity[k]) is str and identity[k] for k in IDENTITY_KEYS) and
          _REVISION.fullmatch(identity["context_revision"]), "context_binding_mismatch")
    binding = policy.get("regional_release_binding")
    _need(type(binding) is dict and binding.get("schema_version") == BINDING_SCHEMA and
          binding.get("status") == "admitted" and binding.get("fixture_only", False) is False,
          "library_not_admitted")
    scope = policy.get("owner_scope") or {}
    _need(identity["mode"] == binding.get("mode_id") == policy.get("mode_id") == scope.get("mode_id") and
          identity["workflow_path"] == binding.get("workflow_path") == policy.get("workflow_path") and
          identity["project_id"] == binding.get("project_id") == policy.get("project_id") and
          identity["session_id"] == binding.get("mode_session_id") == scope.get("mode_session_id"),
          "context_binding_mismatch")
    _need(binding.get("release_id") == RELEASE_ID and
          binding.get("producer_domain") == "construction_options_library" and
          binding.get("producer_commit") == PRODUCER_COMMIT, "library_not_admitted")
    _need(type(binding.get("allowed_uses")) is list and "state_factor_lookup" in binding["allowed_uses"],
          "library_not_admitted")
    members = binding.get("members") or {}
    _need(type(members) is dict and set(members) == set(MEMBER_PINS), "library_not_admitted")
    known = [_pin(row) for row in source_refs]
    prefix = "authority/construction_release_projections/" + identity["mode"] + "/" + RELEASE_ID + "/"
    normalized = {}
    for key, expected in MEMBER_PINS.items():
        ref = _pin(members[key])
        _need(ref["relative_path"].startswith(prefix) and
              (ref["bytes"], ref["sha256"]) == expected and ref in known, "library_not_admitted")
        raw = source_raw.get(ref["relative_path"])
        _need(type(raw) is bytes and (len(raw), hashlib.sha256(raw).hexdigest()) == expected,
              "database_identity_or_hash_mismatch")
        normalized[key] = ref
    external = _pin(binding.get("external_owner_admission_ref"))
    _need(external in known and external["relative_path"].endswith(".json"), "library_not_admitted")
    raw = source_raw.get(external["relative_path"])
    _need(type(raw) is bytes and len(raw) == external["bytes"] and
          hashlib.sha256(raw).hexdigest() == external["sha256"], "library_not_admitted")
    # Root's exact signed policy governs this immutable external receipt. The
    # producer DB's external_gate_required/null signature fields are unchanged.
    external_document = json.loads(raw)
    _need(type(external_document) is dict and external_document.get("fixture_only", False) is False,
          "library_not_admitted")
    facts = json.loads(source_raw[normalized["facts"]["relative_path"]])
    contract = json.loads(source_raw[normalized["contract"]["relative_path"]])
    _need(facts.get("release_id") == contract.get("release_id") == RELEASE_ID,
          "database_identity_or_hash_mismatch")
    first_use = contract.get("first_actual_runtime_acceptance_scope") or {}
    _need(first_use.get("mode") == identity["mode"] and first_use.get("path") == identity["workflow_path"],
          "context_binding_mismatch")
    return {**copy.deepcopy(binding), "members": normalized, "external_owner_admission_ref": external}


class _OwnerCapability:
    fixture_only = False

    def __init__(self, admission, identity):
        from project_demo_context_r1.admission import DemoContextAdmission
        _need(type(admission) is DemoContextAdmission, "library_not_admitted")
        self.admission, self.identity = admission, copy.deepcopy(identity)
        self.binding = self.policy_ref = self.root = None
        self.replay()

    def replay(self):
        admission = self.admission
        # These retain the original fixed-selector/Root projection/common-base
        # qualification. This bridge does not load another authority or Store.
        admission.replay()
        _need(admission.policy is not None and admission.held is not None and admission.source is not None,
              "library_not_admitted")
        policy_raw = admission.held.raw[admission.policy_ref["relative_path"]]
        _need(json.loads(policy_raw) == admission.policy, "library_not_admitted")
        binding = _bound_policy(admission.policy, self.identity, admission.policy["source_files"], admission.source.raw)
        if self.binding is not None:
            _need(binding == self.binding and self.policy_ref == admission.policy_ref and
                  self.root == Path(admission.root), "context_binding_mismatch")
        self.binding, self.policy_ref, self.root = binding, copy.deepcopy(admission.policy_ref), Path(admission.root)


@contextmanager
def owner_regional_price_context(*, admission, server_identity):
    """Scope only an existing loaded original Owner and its generated revision.

    Use around context preparation on the serial Owner, after constructing
    context-input:sha256 from the closed save command. Never take this identity
    or admission from HTTP JSON. Missing regional admission stays a typed lookup
    failure and does not stop independent project-context saving.
    """
    try:
        capability = _OwnerCapability(admission, server_identity)
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        capability = None
    token = _OWNER.set(capability)
    try:
        yield
    finally:
        _OWNER.reset(token)


class _AdmittedRegionalDatabase(_RegionalFactorDatabase):
    fixture_only = False

    def __init__(self, capability):
        _need(type(capability) is _OwnerCapability, "library_not_admitted")
        capability.replay()
        ref = capability.binding["members"]["database"]
        super().__init__(database_path=capability.root / ref["relative_path"], database_bytes=ref["bytes"],
                         database_sha256=ref["sha256"], release_id=capability.binding["release_id"],
                         bound_context=capability.identity, repository_root=capability.root)


def _lookup_unavailable(reason, *, fixture=False):
    return {**_unavailable(reason, fixture=fixture), "schema_version": LOOKUP_SCHEMA,
            "lookup_scope": "explicit_human_selected_state_estimate",
            "application_eligibility": {"status": "not_evaluated", "factor_applied": False,
                "reason_code": "independent_price_application_qualification_required"}}


def _geographic_read(provider, request):
    """Shared immutable DB mechanism; output class follows the reader's origin."""
    fixture = provider.fixture_only
    if provider.reason or provider.connection is None:
        return _lookup_unavailable(provider.reason or "database_identity_or_hash_mismatch", fixture=fixture)
    try:
        provider._replay()
        _need(type(request) is dict and set(request) == set(IDENTITY_KEYS) | {"selection"} and
              all(request.get(k) == provider.context.get(k) for k in IDENTITY_KEYS), "context_binding_mismatch")
        selection = request["selection"]
        _need(type(selection) is dict and set(selection) == {"state_name", "coarse_state_estimate_explicitly_selected"}
              and type(selection["state_name"]) is str and bool(selection["state_name"]), "location_unavailable")
        _need(selection["coarse_state_estimate_explicitly_selected"] is True, "unapproved_granularity_fallback")
        rows = provider.connection.execute("""
            SELECT f.factor_id,f.numerator,f.denominator,f.source_literal,r.region_id,r.country_code,r.level,
                   r.source_name,fr.provider,fr.release_id,fr.edition_year,fr.series_as_of_month,
                   fr.review_state,fr.final_review_ref,fr.source_owner_acceptance_ref,
                   sd.sha256 AS source_sha256,f.page_index,f.printed_page,f.row_locator
              FROM region_lookup_key k JOIN region r USING(region_id)
              JOIN factor_record f USING(region_id) JOIN factor_release fr USING(release_id)
              JOIN source_document sd ON sd.source_id=f.source_id
             WHERE fr.release_id=? AND r.country_code='DE' AND r.level='Bundesland'
               AND k.key_type='state_name_exact' AND k.key_value=?
        """, (provider.release_id, selection["state_name"])).fetchall()
        provider._replay()
        _need(bool(rows), "location_unavailable")
        _need(len(rows) == 1, "location_ambiguous")
        row = dict(rows[0])
        n, d = row["numerator"], row["denominator"]
        _need(type(n) is int and n > 0 and d == 1000, "database_identity_or_hash_mismatch")
        result = {"schema_version": LOOKUP_SCHEMA, "status": "available", "reason_code": None,
            "lookup_scope": "explicit_human_selected_state_estimate", "factor": {"numerator": n, "denominator": d},
            "factor_numerator": n, "factor_denominator": d, "factor_decimal_string": f"{n//d}.{n%d:03d}",
            "source_literal": row["source_literal"], "factor_id": row["factor_id"],
            "database_release_id": row["release_id"], "database_file_sha256": provider.expected_sha,
            "country_code": row["country_code"], "region_id": row["region_id"], "region_level": row["level"],
            "source_region_name": row["source_name"], "provider": row["provider"],
            "edition_year": row["edition_year"], "series_as_of_month": row["series_as_of_month"],
            "source_file_sha256": row["source_sha256"], "source_page_index": row["page_index"],
            "source_printed_page": row["printed_page"], "source_row_locator": row["row_locator"],
            "database_review_state": row["review_state"], "database_final_review_ref": row["final_review_ref"],
            "database_source_owner_acceptance_ref": row["source_owner_acceptance_ref"],
            "granularity_selection": copy.deepcopy(selection),
            "project_location_mapping_status": "not_established_by_explicit_state_selection",
            "application_eligibility": {"status": "not_evaluated", "factor_applied": False,
                "reason_code": "independent_price_application_qualification_required"},
            "fixture_only": fixture, "scientific_ready": False, "production_bridge_bound": not fixture,
            "project_cost_returned": False, "factor_applied": False}
        return result
    except ValueError as error:
        reason = str(error) if str(error) in ("context_binding_mismatch", "location_unavailable",
            "location_ambiguous", "unapproved_granularity_fallback", "database_identity_or_hash_mismatch") else "database_identity_or_hash_mismatch"
        return _lookup_unavailable(reason, fixture=fixture)
    except (OSError, KeyError, TypeError, sqlite3.Error):
        return _lookup_unavailable("database_identity_or_hash_mismatch", fixture=fixture)


def lookup_on_owner(*, request, eligibility):
    """Normal route only. No fixture reader, fixture result or caller grant."""
    unavailable = _unavailable if eligibility else _lookup_unavailable
    capability = _OWNER.get()
    if type(capability) is not _OwnerCapability:
        return unavailable("library_not_admitted", fixture=False)
    try:
        capability.replay()
        if type(request) is not dict or any(request.get(k) != capability.identity.get(k) for k in IDENTITY_KEYS):
            return unavailable("context_binding_mismatch", fixture=False)
        if eligibility and "qualified_price_adjustment_eligibility" not in capability.binding["allowed_uses"]:
            return unavailable("library_not_admitted", fixture=False)
        with _AdmittedRegionalDatabase(capability) as provider:
            result = provider.lookup(request) if eligibility else _geographic_read(provider, request)
            capability.replay()
        if result["status"] != "available":
            return result
        if eligibility:
            source = request.get("source_price_binding")
            service = (request.get("service_applicability_binding") or {}).get("reference")
            if (source not in capability.binding.get("qualified_price_binding_refs", []) or
                    service not in capability.binding.get("service_applicability_refs", [])):
                return unavailable("service_cost_or_applicability_unavailable", fixture=False)
        result = {key: value for key, value in result.items()
                  if key not in ("regional_price_context_hash", "regional_price_context_id")}
        result.update(review_release_and_consumer_acceptance_refs=[copy.deepcopy(capability.policy_ref),
                copy.deepcopy(capability.binding["external_owner_admission_ref"])],
            external_owner_acceptance_required=True,
            external_owner_acceptance_status="accepted_exact_current_Root_binding",
            bound_context=copy.deepcopy(capability.identity), factor_applied=False)
        digest = hashlib.sha256(_canonical({"bound_context": capability.identity, "request": request,
            "factor_provenance": result, "owner_policy_ref": capability.policy_ref})).hexdigest()
        return {**result, "regional_price_context_hash": digest,
                "regional_price_context_id": "regional-price-context:sha256:" + digest}
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError) as error:
        reason = str(error) if str(error) in ("library_not_admitted", "context_binding_mismatch",
                                             "database_identity_or_hash_mismatch") else "library_not_admitted"
        return unavailable(reason, fixture=False)


def lookup_geographic_factor_fixture(*, request, database_path, database_bytes, database_sha256,
                                     release_id, bound_context, repository_root):
    """Explicit external mechanism only; never called from the normal route."""
    from regional_price_context_r1 import LocalRegionalFactorDatabase_fixture
    with LocalRegionalFactorDatabase_fixture(database_path=database_path, database_bytes=database_bytes,
            database_sha256=database_sha256, release_id=release_id, bound_context=bound_context,
            repository_root=repository_root) as provider:
        return _geographic_read(provider, request)
