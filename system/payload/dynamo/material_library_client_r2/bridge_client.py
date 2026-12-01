"""GET-only consumer of the existing bounded original-owner collection API."""
import copy
import hashlib
import re
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN
import urllib.parse
import urllib.error
import urllib.request

from .contracts import need, strict
from .applicability_projection import select_wall_state

API = "http://127.0.0.1:44919/api/current-design"
LIMIT = 16 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http(method, suffix="", **fields):
    need(method == "GET" and ((suffix == "/collection" and not fields) or
         (suffix == "/observation" and (not fields or set(fields) == {"wall_unique_id"}
          and type(fields["wall_unique_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", fields["wall_unique_id"])))),
         "CLIENT_PARTIAL_FIXED_READ_ONLY_OPERATION_REQUIRED")
    request = urllib.request.Request((API + suffix if suffix == "/collection" else "http://127.0.0.1:44919/api/project-assessment/observation" +
        ("?" + urllib.parse.urlencode(fields) if fields else "")), method="GET", headers={"Accept": "application/json"})
    try:
        response = urllib.request.build_opener(NoRedirect()).open(request, timeout=50)
    except urllib.error.HTTPError as error:
        raise ValueError("CLIENT_PARTIAL_COLLECTION_HTTP_" + str(error.code)) from error
    except urllib.error.URLError as error:
        raise ValueError("CLIENT_PARTIAL_COLLECTION_UNAVAILABLE:" + str(error.reason)) from error
    with response:
        raw = response.read(LIMIT + 1)
        need(200 <= response.status < 300 and len(raw) <= LIMIT
             and response.headers.get("Content-Type", "").startswith("application/json"),
             "CLIENT_PARTIAL_COLLECTION_JSON_REQUIRED")
    return strict(raw)


def read_collection():
    return _http("GET", "/collection")


def read_wall(wall_uid):
    return select_wall_state(read_collection(), wall_uid)


def _pinned_text(text, reference):
    need(type(text) is str and type(reference) is dict, "CLIENT_AUXILIARY_ORIGINAL_BYTES_REQUIRED")
    raw = text.encode("utf-8")
    need(reference.get("bytes") == len(raw) and reference.get("sha256") == hashlib.sha256(raw).hexdigest(),
         "CLIENT_AUXILIARY_ORIGINAL_PIN_MISMATCH")
    return strict(raw)


def parse_result_bundle(envelope):
    need(type(envelope) is dict and envelope.get("schema_version") == "mas-project-assessment-read-envelope/0.1-source-candidate",
         "CLIENT_AUXILIARY_READ_ENVELOPE_REQUIRED")
    bundle = envelope.get("client_read")
    need(type(bundle) is dict and bundle.get("schema_version") == "mas-current-model-client-read/1.0"
         and bundle.get("mode_id") == "material_mode" and bundle.get("read_only") is True
         and bundle.get("atomic_snapshot") is False and bundle.get("calculation_started") is False
         and bundle.get("publication_semantics") == "collection_and_ECO_are_separate_original_owner_publications",
         "CLIENT_AUXILIARY_READ_CONTEXT_REQUIRED")
    endpoint = bundle.get("owner_endpoint") or {}
    port = endpoint.get("port")
    need(endpoint.get("host") == "127.0.0.1" and type(port) is int and 1024 <= port < 49152
         and endpoint.get("base_url") == "http://127.0.0.1:" + str(port), "CLIENT_AUXILIARY_EXACT_LOOPBACK_REQUIRED")
    entry = bundle.get("collection") or {}
    need(entry.get("status") == "available" and entry.get("http_status") == 200
         and (entry.get("source_ref") or {}).get("url") == endpoint["base_url"] + "/current-design/collection.json",
         "CLIENT_AUXILIARY_COLLECTION_UNAVAILABLE")
    collection = _pinned_text(entry.get("raw_utf8"), entry.get("projection_pin"))
    need(collection.get("fixture_only") is False, "CLIENT_AUXILIARY_PRODUCTION_COLLECTION_REQUIRED")
    # The unchanged selected reader checks collection effects, exact originals,
    # current wall association and native scope before feedback is accepted.
    return {"collection": collection, "eco_reads": copy.deepcopy(bundle.get("eco_reads") or []),
        "lcc_results_read": copy.deepcopy(bundle.get("lcc_results_read") or {}),
        "observation": copy.deepcopy(envelope.get("observation")), "owner_base": endpoint["base_url"],
        "publication_semantics": bundle["publication_semantics"]}


def read_result_bundle(wall_uid=None):
    fields = {} if wall_uid is None else {"wall_unique_id": wall_uid}
    return parse_result_bundle(_http("GET", "/observation", **fields))


def _unavailable(reason):
    return {"status": "unavailable", "reason": reason, "amounts": [], "score": None}


def saved_lifecycle_results(bundle, result):
    """Link each saved publication to its exact frozen native object version."""
    row = bundle.get("lcc_results_read") or {}
    reference = row.get("source_ref") or {}
    need(row.get("status") == "available" and row.get("http_status") == 200
         and row.get("atomic_with_collection_or_ECO") is False
         and reference.get("url") == bundle["owner_base"] + "/material-pipeline/lifecycle-cost/results",
         "CLIENT_SAVED_LCC_ORIGINAL_PUBLICATION_REQUIRED")
    packet = _pinned_text(row.get("raw_utf8"), reference)
    need(packet.get("schema_version") == "mas-lcc-results-read/1.0"
         and packet.get("read_only") is True and packet.get("status") == "available"
         and type(packet.get("results")) is list, "CLIENT_SAVED_LCC_READ_SCHEMA_REQUIRED")
    prepared = result["preparation"]
    native, scope = prepared["native_binding"], prepared["owner_scope"]
    identity = {"document_id": native["document"]["unique_id"], "element_unique_id": native["wall"]["unique_id"],
        "element_type_id": native["wall_type"]["unique_id"],
        "design_option_id": ((native.get("model_scope") or {}).get("design_option") or {}).get("unique_id"),
        "design_variant_id": None, "version_id": native["wall"].get("version_guid")}
    need(scope.get("mode_id") == "material_mode" and all(type(identity[key]) is str and identity[key]
         for key in ("document_id", "element_unique_id", "element_type_id", "version_id")),
         "CLIENT_SAVED_LCC_EXACT_NATIVE_VERSION_REQUIRED")
    matches, seen = [], set()
    for saved in packet["results"]:
        refs = saved.get("instance_refs") or []
        freeze = saved.get("freeze_ref") or {}
        if not (saved.get("selection_status") in ("current_for_selection", "historical") and len(refs) == 1
                and refs[0].get("instance_id") == result["wall_unique_id"]
                and refs[0].get("component_id") == native["native_association"]["component_scope_kind"]
                and all((freeze.get("identity") or {}).get(key) == scope.get(key)
                        for key in ("mode_id", "case_id", "mode_session_id"))
                and all((refs[0].get("identity_binding") or {}).get(key) == value for key, value in identity.items())):
            continue
        sha, frozen = saved.get("result_sha256"), freeze.get("sha256")
        need(saved.get("schema_version") == "mas-lcc-owning-result-view/1.0" and saved.get("fixture_only") is False
             and saved.get("original_store_persisted") is True
             and type(sha) is str and re.fullmatch(r"[a-f0-9]{64}", sha)
             and saved.get("result_id") == "mas-lcc-record:sha256:" + sha
             and type(frozen) is str and re.fullmatch(r"[a-f0-9]{64}", frozen) and freeze.get("freeze_id") == frozen
             and type(freeze.get("record_sha256")) is str and re.fullmatch(r"[a-f0-9]{64}", freeze["record_sha256"])
             and saved.get("frozen_input_ref") == {"record_id": "original-path-b-freeze:" + frozen, "sha256": frozen}
             and re.fullmatch(r"lcc-revision:[a-f0-9]{64}", saved.get("event_revision_token", ""))
             and re.fullmatch(r"lcc-profile:[a-f0-9]{64}", saved.get("economic_profile_token", ""))
             and saved["result_id"] not in seen, "CLIENT_SAVED_LCC_RESULT_OR_FROZEN_REFERENCE_CHANGED")
        seen.add(saved["result_id"])
        matches.append(copy.deepcopy(saved))
    need(matches, "CLIENT_SAVED_LCC_NO_EXACT_FROZEN_OBJECT_VERSION")
    return {"status": "saved_frozen_version", "results": matches, "source_ref": copy.deepcopy(reference),
            "raw_utf8": row["raw_utf8"], "atomic_with_collection_or_ECO": False}


def auxiliary_for(bundle, result):
    """Join one accepted ENV read to separate existing ECO/SOC publications."""
    uid, prepared = result["wall_unique_id"], result["preparation"]
    aux = {"ECO": _unavailable("CURRENT_ECO_NOT_READ"), "SOC": _unavailable("CURRENT_SOC_NOT_READ"),
        "LCC": _unavailable("SAVED_LCC_NOT_READ"),
        "read_only": True, "same_wall_only": True, "atomic_snapshot": False}
    try:
        rows = [row for row in bundle["eco_reads"] if row.get("wall_unique_id") == uid]
        need(len(rows) == 1, "CLIENT_AUXILIARY_EXACT_ECO_ROW_REQUIRED")
        row = rows[0]
        need(row.get("status") == "available" and row.get("http_status") == 200,
             row.get("reason") or "CURRENT_ECO_PENDING_OR_UNAVAILABLE")
        reference = row.get("source_ref") or {}
        need(reference.get("url") == bundle["owner_base"] + "/current-design/eco.json?wall_unique_id=" + urllib.parse.quote(uid, safe=""),
             "CLIENT_AUXILIARY_ECO_SOURCE_MISMATCH")
        packet = _pinned_text(row.get("raw_utf8"), reference)
        need(packet.get("schema_version") == "mas-current-design-eco-owner-return/0.1-source"
             and packet.get("fixture_only") is False and packet.get("mode_id") == "material_mode"
             and packet.get("wall_unique_id") == uid and packet.get("owner_scope") == prepared.get("owner_scope")
             and packet.get("capture_pin") == prepared.get("capture_pin")
             and packet.get("preparation_sha256") == prepared.get("preparation_sha256")
             and packet.get("current_design_result_sha256") == result["owner_pin"]["sha256"]
             and packet.get("base_binding") == prepared.get("base_binding")
             and packet.get("project_context_id") == prepared.get("project_context_id")
             and packet.get("project_context") == prepared.get("project_context"), "CLIENT_AUXILIARY_ECO_BINDING_MISMATCH")
        effects = packet.get("read_effects") or {}
        need(effects.get("read_only") is True and effects.get("Store_written") is False
             and effects.get("ENV_called") is False and effects.get("ECO_called") is False,
             "CLIENT_AUXILIARY_ECO_READ_ONLY_REQUIRED")
        need(not packet.get("stale") and packet.get("status") != "stale", "CLIENT_AUXILIARY_ECO_STALE")
        need((result.get("material_dimension_identity") or {}).get("current_component_dimension_eligible") is True,
             "CLIENT_AUXILIARY_CURRENT_MATERIAL_DIMENSION_REQUIRED")
        scopes = (packet.get("eco") or {}).get("scope_results") or {}
        # Reuse the existing current Owner masks; this read grants no new Use.
        eligibility = (result.get("material_thickness_applicability") or {}).get("eligibility") or {}
        decisions = (result.get("material_thickness_applicability") or {}).get("slots") or []
        blocked = eligibility.get("installed_cost_eligible") is not True and any(
            (row.get("decision") or {}).get(domain, {}).get("status") == "mismatch"
            for row in decisions for domain in ("material_specification", "installed_cost"))
        amounts = []
        for key, title, field, basis in (("initial_installation", "Installation", "amount_real_lexeme", "Complete Mittel · initial service"),
                ("whole_wall_demolition", "End-of-life", "amount_real_lexeme", "Undiscounted event"),
                ("maintenance", "Maintenance", "npv_value_lexeme", "Sensitivity NPV · excluded from LCC")):
            scope = scopes.get(key) or {}
            value = scope.get(field, scope.get("value_lexeme")) if scope.get("calculated") is True else None
            if key != "maintenance" and value is None and scope.get("calculated") is True:
                value = scope.get("value_lexeme")
            if blocked and key in {"initial_installation", "maintenance"}:
                value = None
            if key == "whole_wall_demolition":
                years = {line.get("event_year") for line in scope.get("lines", []) if type(line.get("event_year")) is int}
                if len(years) == 1:
                    basis += " · year " + str(next(iter(years)))
            if key == "maintenance" and type(scope.get("real_discount_rate_lexeme")) is str:
                rate = Decimal(scope["real_discount_rate_lexeme"])
                if rate.is_finite():
                    basis += " · " + format((rate * 100).normalize(), "f") + "% real rate"
            amounts.append({"title": title, "value_lexeme": value, "unit": scope.get("unit", "EUR"), "basis": basis})
        aux["ECO"] = {"status": "bound", "amounts": amounts, "full_LCC_status": "unavailable",
            "source_ref": copy.deepcopy(reference), "original_result_pin": copy.deepcopy(packet.get("original_eco_result_pin")),
            "persistence": copy.deepcopy(packet.get("persistence")), "raw_utf8": row["raw_utf8"], "packet": packet}
    except (ValueError, KeyError, TypeError) as error:
        aux["ECO"] = _unavailable(str(error))
    try:
        aux["LCC"] = saved_lifecycle_results(bundle, result)
    except (ValueError, KeyError, TypeError) as error:
        aux["LCC"] = _unavailable(str(error))
    try:
        observation = bundle.get("observation") or {}
        need(observation.get("mode_id") == "material_mode" and observation.get("fixture_only") is False,
             "CLIENT_AUXILIARY_SOC_MODE_REQUIRED")
        instances = [row for row in observation.get("component_instances", []) if row.get("instance_id") == uid]
        need(len(instances) == 1, "CLIENT_AUXILIARY_EXACT_SOC_INSTANCE_REQUIRED")
        instance = instances[0]
        identity = instance.get("identity_binding") or {}
        need(identity.get("element_unique_id") == uid
             and instance.get("capture_pin") == prepared.get("capture_pin")
             and instance.get("preparation_sha256") == prepared.get("preparation_sha256")
             and instance.get("owner_result_pin") == result.get("owner_pin")
             and instance.get("current_design_id") == prepared.get("current_design_id")
             and instance.get("base_binding") == prepared.get("base_binding")
             and (instance.get("context_binding") or {}).get("project_context_id") == prepared.get("project_context_id"),
             "CLIENT_AUXILIARY_SOC_BINDING_MISMATCH")
        expected = {row["slot_instance_id"] for row in prepared.get("selected_slots", [])}
        slots = instance.get("slot_results") or []
        need(len({row.get("slot_instance_id") for row in slots}) == len(slots)
             and {row.get("slot_instance_id") for row in slots} == expected, "CLIENT_AUXILIARY_SOC_SLOT_BINDING_MISMATCH")
        fields = [copy.deepcopy((row.get("common_base_fields") or {}).get("social")) for row in slots]
        aux["SOC"] = {"status": "source_diagnostics", "fields": fields, "score": None,
            "assessment_status": "unavailable", "new_decision_issued": False,
            "source_refs": copy.deepcopy(instance.get("source_use_refs", []))}
    except (ValueError, KeyError, TypeError) as error:
        aux["SOC"] = _unavailable(str(error))
    return aux


def auxiliary_summary(auxiliary):
    eco, soc = auxiliary.get("ECO") or {}, auxiliary.get("SOC") or {}
    rows = ["ECO · Current-design cost references"]
    for row in eco.get("amounts", []):
        value = row.get("value_lexeme")
        amount = "Unavailable"
        if type(value) is str and re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value):
            number = Decimal(value)
            if number.is_finite():
                amount = format(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), ",.2f") + " " + row["unit"]
        rows.append(row["title"] + ": " + amount + " · " + row["basis"])
    if not eco.get("amounts"):
        rows.append("Cost evidence pending or unavailable.")
    rows.append("Independent cost bases; no combined total.")
    lcc = auxiliary.get("LCC") or {}
    for saved in lcc.get("results", []):
        summary, qualification = saved.get("cost_summary") or {}, saved.get("final_lcc_qualification") or {}
        historical = saved.get("selection_status") == "historical"
        rows.extend(["", ("Historical saved lifecycle analysis" if historical else "Saved lifecycle analysis") + " · Matching frozen object version",
            "Separate frozen analysis; not added to current-design cost references.",
            "Publication status: " + str(saved.get("selection_status")),
            "Assessment: " + str(qualification.get("status", summary.get("status", "unavailable"))),
            "Method: " + ("Source prices as published · 50 years" if (saved.get("monetary_scope") or {}).get("method_id")
                == "mas-lcc-relative-source-price-as-published-reporting/1.0" else "Original recorded method")])
        def amount(value):
            if type(value) is not str or not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
                return "Unavailable"
            return format(Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN), ",.2f") + " " + summary.get("currency", "EUR")
        total = summary.get("total") or {}
        source_price = (saved.get("monetary_scope") or {}).get("method_id") == "mas-lcc-relative-source-price-as-published-reporting/1.0"
        scoped = qualification.get("eligible_for_scoped_lcc") is True or (
            "eligible_for_scoped_lcc" not in qualification and qualification.get("status") == "source_price_complete")
        complete_source = source_price and scoped and qualification.get("status") == "source_price_complete" \
            and total.get("status") == "calculated" and total.get("price_basis") == "source_price_as_published" \
            and total.get("regional_factor_application_count") == 0 \
            and type(qualification.get("source_price_total")) is str \
            and qualification["source_price_total"] == total.get("present_value")
        final = qualification.get("source_price_total") if complete_source else None
        if not source_price and qualification.get("eligible_for_budget_and_objective") is True:
            final = qualification.get("present_value")
        if historical:
            rows.append("Retained original implementation; current calculation eligibility is not inferred.")
        label = "Scoped source-price LCC" if source_price else "Original qualified LCC"
        rows.append(label + (" (historical): " if historical else ": ") + amount(final))
        if source_price:
            rows.append("Original source-price scope; no regional adjustment or budget qualification is inferred.")
            subtotal = qualification.get("known_source_price_subtotal")
            if not complete_source and type(subtotal) is str and subtotal == total.get("known_present_value_subtotal"):
                rows.append("Known source-price subtotal · incomplete: " + amount(subtotal))
        for key, title in (("initial_installation", "Initial installation"), ("replacement_installation", "Replacement installation"),
                ("maintenance", "Maintenance"), ("scaffolding", "Scaffolding"), ("demolition", "Demolition"), ("disposal", "Disposal")):
            found = [row for row in summary.get("categories", []) if row.get("category") == key]
            category = found[0] if len(found) == 1 else {"status": "unavailable"}
            usable = category.get("status") in ("available", "calculated", "not_required")
            rows.append(title + ": " + amount(category.get("present_value") if usable else None) + " · " + str(category.get("status")))
            if not usable and category.get("known_present_value_subtotal") is not None:
                rows.append("Known subtotal · incomplete: " + amount(category["known_present_value_subtotal"]))
            rows.extend("Missing: " + re.sub(r"\b[a-f0-9]{64}\b", "saved reference", str(reason), flags=re.IGNORECASE)
                for reason in category.get("missing_inputs", []))
        combined = summary.get("combined_demolition_disposal") or {}
        if combined and combined.get("status") != "not_applicable":
            rows.append("Combined demolition and disposal · recorded once: " + amount(combined.get("present_value")
                if combined.get("status") in ("available", "calculated", "not_required") else None))
        rows.append("Original saved-result references are retained in the evidence.")
    if not lcc.get("results"):
        rows.append("Saved LCC unavailable for this exact object version.")
    rows.append("SOC · Source evidence diagnostics" if soc.get("status") == "source_diagnostics" else "SOC · Evidence unavailable")
    for index, field in enumerate(soc.get("fields", []), 1):
        status = (field or {}).get("status")
        text = {"available": "Source field available", "accepted": "Accepted source field", "not_declared": "Not declared", "not_applicable": "Not applicable", "unavailable": "Unavailable", "unknown": "Unknown"}.get(status, "Unavailable")
        rows.append("Material " + str(index) + ": " + text)
    rows.append("Auxiliary evidence only; no social performance score.")
    return "\n".join(rows)


def result_summary(result):
    rows = ["Saved results · Original frozen inputs", "ENV · Selected-module GWP · 50 years"]
    labels = {"COMPONENT": "Whole wall", "CORE": "Core", "EXTF": "Exterior finish", "INSL": "Insulation", "INTF": "Interior finish"}
    for panel in result["display"]["panels"]:
        value = panel.get("value_lexeme")
        text = "Unavailable"
        if type(value) is str:
            number = Decimal(value)
            need(number.is_finite(), "CLIENT_AUXILIARY_ENV_FINITE_DISPLAY_REQUIRED")
            text = format(number.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), ",.2f") + " kgCO2eq"
        if panel.get("L") is None or panel.get("H") is None:
            text += " · Comparison range unavailable"
        elif panel.get("status") == "eligible_complete" and panel["L"] == panel["H"]:
            text += " · Equal limits; no relative percentage"
        rows.append(labels.get(panel["role"], "Material") + ": " + text)
    rows.extend(["", auxiliary_summary(result["auxiliary_results"])])
    return "\n".join(rows)
