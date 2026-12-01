"""Noncurrent event-ledger source; no activation, factor calculation or admission.

Inputs are explicit Environmental-owned per-event product impacts, not raw EPD
factors or an initial-cycle multiplier. The accepted shared schedule must be
supplied separately; its authority is not established by this pure function.
"""
import copy
import hashlib
from fractions import Fraction

from .area_fixed_spec import closed, need, number, render, text

METHOD_BYTES = 13270
METHOD_SHA = "5977a747170e37fd51f60d5a9ea837c32c36dd2b2f2aae7215dd7bae1202f734"
COL_SCOPE_SHA = "91a019c6336102e20a1cd578c79f9d38b27fe74956a3de5be6918b18b1fd8ff6"



def _resource_unavailable(error, subject):
    refusal = ValueError("RESOURCE_UNAVAILABLE")
    refusal.code = "RESOURCE_UNAVAILABLE"
    refusal.subject = subject
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    message = str(error)
    return (type(error) is ValueError and message.startswith("Exceeds the limit (")
            and "for integer string conversion" in message)


def allocate(request, method_raw):
    try:
        need(type(method_raw) is bytes and len(method_raw) == METHOD_BYTES and
             hashlib.sha256(method_raw).hexdigest() == METHOD_SHA, "EVENT_METHOD_IDENTITY")
        closed(request, "schema_version assessment_id position_id boundary_id shared_schedule_sha256 schedule_evidence events products")
        need(request["schema_version"] == "mas-path-b-event-allocation-input/1.0-candidate", "EVENT_SCHEMA")
        for key in ("assessment_id", "position_id", "boundary_id"):
            text(request[key])
        digest = request["shared_schedule_sha256"]
        need(type(digest) is str and len(digest) == 64 and all(c in "0123456789abcdef" for c in digest), "SCHEDULE_HASH")
        evidence = request["schedule_evidence"]
        need(type(evidence) is list, "SCHEDULE_EVIDENCE")
        for item in evidence:
            text(item)
        products, events = request["products"], request["events"]
        need(type(products) is dict and 0 < len(products), "PRODUCT_LIMIT")
        need(type(events) is list and 2 <= len(events), "EVENT_LIMIT")
        for incarnation, product in products.items():
            text(incarnation)
            closed(product, "specification_sha256 boundary_id quantity_receipt_sha256 source_modules")
            need(product["boundary_id"] == request["boundary_id"], "COMPARISON_BOUNDARY_DRIFT")
            for key in ("specification_sha256", "quantity_receipt_sha256"):
                value = product[key]
                need(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value), "PRODUCT_BINDING")
            need(type(product["source_modules"]) is dict, "SOURCE_MODULES")
        ledger, disclosures, groups, gaps = [], [], [], []
        identities, seen_events, installed, retired = set(), set(), set(), set()
        current, previous_year = None, -1
        if not evidence:
            gaps.append({"reason": "SHARED_SCHEDULE_EVIDENCE_MISSING"})

        def contribution(event, incarnation, module, *, disclosure=False):
            key = (request["assessment_id"], request["position_id"], incarnation, event["event_id"], module)
            need(key not in identities, "DUPLICATE_EVENT_MODULE")
            identities.add(key)
            product = products[incarnation]
            source = product["source_modules"].get(module)
            amount, status = None, "not_declared"
            applicable = "unknown"
            if source is not None:
                closed(source, "declaration_status applicability value_kgCO2e evidence_ids")
                status, applicable = source["declaration_status"], source["applicability"]
                need(status in ("declared_value", "not_declared", "unknown", "not_applicable_by_evidence",
                                "explicit_zero_by_evidence", "included_elsewhere_by_evidence"), "MODULE_STATE")
                need(applicable in ("applicable", "not_applicable", "unknown"), "MODULE_APPLICABILITY")
                refs = source["evidence_ids"]
                need(type(refs) is list, "MODULE_EVIDENCE")
                for ref in refs:
                    text(ref)
                if source["value_kgCO2e"] is not None:
                    number(source["value_kgCO2e"])
                if status in ("declared_value", "explicit_zero_by_evidence") and applicable == "applicable" and refs:
                    need(source["value_kgCO2e"] is not None, "DECLARED_VALUE_MISSING")
                    amount = number(source["value_kgCO2e"])
                    need(status != "explicit_zero_by_evidence" or amount == 0, "EXPLICIT_ZERO_DRIFT")
                elif status == "not_applicable_by_evidence" and applicable == "not_applicable" and refs and module != "A1-A3":
                    need(source["value_kgCO2e"] is None, "NONAPPLICABILITY_IS_NOT_NUMERIC")
                else:
                    status = "unresolved"
            omitted = status == "not_applicable_by_evidence" and applicable == "not_applicable"
            if amount is None and not omitted and not disclosure:
                gaps.append({"event_id": event["event_id"], "incarnation": incarnation,
                             "module": module, "reason": "MODULE_OR_OVERLAP_EVIDENCE_UNRESOLVED"})
            row = {"identity": list(key), "year": event["year"], "kind": event["kind"],
                   "status": status, "applicability": applicable,
                   "value_kgCO2e": render(amount) if amount is not None else None,
                   "omitted_by_evidence_not_zero": omitted,
                   "source": copy.deepcopy(source), "specification_sha256": product["specification_sha256"],
                   "quantity_receipt_sha256": product["quantity_receipt_sha256"]}
            (disclosures if disclosure else ledger).append(row)
            return key

        for index, event in enumerate(events):
            closed(event, "event_id kind year incoming outgoing")
            text(event["event_id"])
            need(event["event_id"] not in seen_events, "DUPLICATE_EVENT")
            seen_events.add(event["event_id"])
            year = event["year"]
            need(type(year) is int and previous_year < year <= 50, "EVENT_YEAR_ORDER")
            previous_year = year
            if index == 0:
                need(event["kind"] == "initial" and year == 0 and event["outgoing"] is None, "INITIAL_EVENT")
            elif index == len(events) - 1:
                need(event["kind"] == "final" and year == 50 and event["incoming"] is None, "FINAL_EVENT")
            else:
                need(event["kind"] == "replacement" and 1 <= year <= 49, "REPLACEMENT_EVENT")
            keys = []
            if event["kind"] != "initial":
                outgoing = event["outgoing"]
                need(outgoing == current and outgoing not in retired, "OUTGOING_INCARCATION_DRIFT")
                retired.add(outgoing)
                for module in ("C3", "C4"):
                    keys.append(contribution(event, outgoing, module))
                contribution(event, outgoing, "D", disclosure=True)
                current = None
            if event["kind"] != "final":
                incoming = event["incoming"]
                need(type(incoming) is str and incoming in products and incoming not in installed, "INCOMING_INCARCATION_DRIFT")
                installed.add(incoming)
                current = incoming
                keys.append(contribution(event, incoming, "A1-A3"))
            if event["kind"] == "replacement":
                groups.append({"event_id": event["event_id"], "contribution_ids": [list(k) for k in keys],
                               "additional_term": False})
        need(installed == set(products) and current is None and retired == installed, "INCARNATION_COVERAGE")
        total = None if gaps else render(sum((number(r["value_kgCO2e"]) for r in ledger
                                             if r["value_kgCO2e"] is not None), Fraction(0)))
        return {"schema_version": "mas-path-b-event-ledger/1.0-candidate",
                "qualification": "NONCURRENT_NOT_ADMITTED",
                "event_method_sha256": METHOD_SHA, "col_scope_contract_sha256": COL_SCOPE_SHA,
                "shared_schedule_sha256": digest, "contributions": ledger,
                "B4_groups": groups, "D_separate_report": disclosures,
                "excluded_modules": {m: "excluded_by_scope_not_zero" for m in ("C1", "C2", "B6")},
                "source_products_unmodified": copy.deepcopy(products), "gaps": gaps,
                "provisional_scoped_sum_kgCO2e": total,
                "owner_evidence_verification": "not_performed_by_allocator",
                "calculation_admission": False, "runtime_eligible": False, "formal_consumption_allowed": False}
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "core.path_b_event_allocation.allocate") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "core.path_b_event_allocation.allocate") from error


