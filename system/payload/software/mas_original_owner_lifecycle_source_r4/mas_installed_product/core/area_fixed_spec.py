"""AREA-FIXED-SPEC-20260925, noncurrent synthetic qualification only.

No catalogue discovery, admission, database, host or production search. Exact
decimal strings are evaluated as rational numbers; no invented BIM tolerance.
"""
import copy
import hashlib
import json
import re
from fractions import Fraction

SCHEMA = "mas-area-fixed-spec-fixture/1.0"
SLOT_COMPONENT = {slot: component for component, slots in {
    "foundation": ("foundation_loadbearing_structure", "foundation_insulation", "foundation_flooring"),
    "external_wall": ("external_wall_interior_finish", "external_wall_core_structure", "external_wall_insulation", "external_wall_exterior_finish"),
    "internal_wall": ("internal_wall_finish_side_a", "internal_wall_core_structure", "internal_wall_finish_side_b"),
    "floor": ("floor_upper_finish", "floor_screed_load_distribution", "floor_insulation", "floor_loadbearing_structure", "floor_underside_finish"),
    "roof": ("roof_interior_finish", "roof_loadbearing_structure", "roof_insulation", "roof_weatherproofing_covering"),
    "window": ("window_glazing",),
}.items() for slot in slots}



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


def need(condition, code):
    if not condition:
        raise ValueError(code)


def closed(value, fields):
    need(type(value) is dict and set(value) == set(fields.split()), "CLOSED_WORLD")


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"),
                          ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "core.area_fixed_spec.canonical") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "core.area_fixed_spec.canonical") from error


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def number(value, *, positive=False, nonnegative=False):
    try:
        need(type(value) is str and
             re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", value), "DECIMAL_STRING")
        result = Fraction(value)
        need(not positive or result > 0, "POSITIVE_REQUIRED")
        need(not nonnegative or result >= 0, "NONNEGATIVE_REQUIRED")
        return result
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "core.area_fixed_spec.number") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "core.area_fixed_spec.number") from error


def text(value):
    need(type(value) is str and 0 < len(value), "IDENTITY_REQUIRED")


def render(value):
    try:
        # All operations here use finite decimal factors, addition and multiplication.
        sign = "-" if value < 0 else ""
        numerator, denominator = abs(value.numerator), value.denominator
        finite_denominator = denominator
        for factor in (2, 5):
            while finite_denominator % factor == 0:
                finite_denominator //= factor
        need(finite_denominator == 1, "NON_TERMINATING_DECIMAL_FORMAT_UNSUPPORTED")
        integer, rem = divmod(numerator, denominator)
        digits = []
        while rem:
            digit, rem = divmod(rem * 10, denominator)
            digits.append(str(digit))
        return sign + str(integer) + ("." + "".join(digits) if digits else "")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "core.area_fixed_spec.render") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "core.area_fixed_spec.render") from error


def spec_valid(spec):
    closed(spec, "triple mode_id runtime_unit thickness_m cost_per_m2 cost_source_ref environment")
    closed(spec["triple"], "authority_namespace_id permanent_object_id option_version")
    for value in spec["triple"].values():
        text(value)
    need(spec["mode_id"] in ("material_mode", "component_mode"), "MODE")
    need(spec["runtime_unit"] == "m2", "RUNTIME_M2_ONLY")
    thickness = number(spec["thickness_m"], positive=True)
    number(spec["cost_per_m2"], nonnegative=True)
    text(spec["cost_source_ref"])
    env = spec["environment"]
    closed(env, "source_ref version method boundary_id unit route parameter parameter_source_ref modules")
    text(env["source_ref"])
    text(env["version"])
    text(env["method"])
    text(env["boundary_id"])
    need(env["unit"] in ("m2", "m3", "kg"), "ENV_SOURCE_UNIT")
    if env["unit"] == "m2":
        need(env["route"] == "same_specification" and env["parameter"] is None
             and env["parameter_source_ref"] is None, "M2_NO_THICKNESS_MULTIPLIER")
        multiplier = Fraction(1)
    else:
        text(env["parameter_source_ref"])
        if env["unit"] == "m3":
            need(env["route"] == "homogeneous_thickness" and env["parameter"] is None,
                 "HOMOGENEOUS_APPLICABILITY_REQUIRED")
            multiplier = thickness
        elif env["route"] == "reviewed_areal_mass":
            multiplier = number(env["parameter"], positive=True)
        else:
            need(env["route"] == "homogeneous_density_thickness", "ENV_CONVERSION_ROUTE")
            multiplier = number(env["parameter"], positive=True) * thickness
    need(type(env["modules"]) is dict and 0 < len(env["modules"]), "MODULES")
    need(set(env["modules"]) <= {"A1-A3", "B4", "C3", "C4", "D"}, "MODULE_BOUNDARY")
    for value in env["modules"].values():
        if value is not None:
            number(value)
    return multiplier


def evaluate(request, registry, *, production=False):
    try:
        need(production is False, "PRODUCTION_ADAPTER_NOT_DELIVERED")
        closed(registry, "qualification scope specifications optional_slot_ids slot_bindings")
        need(registry["qualification"] == "VERIFY_SYNTHETIC", "FIXTURE_ONLY")
        need(type(registry["specifications"]) is list, "SPEC_LIMIT")
        need(type(registry["optional_slot_ids"]) is list and
             len(set(registry["optional_slot_ids"])) == len(registry["optional_slot_ids"]), "OPTIONAL_SLOTS")
        specs = {}
        for spec in registry["specifications"]:
            spec_valid(spec)
            sid = digest(spec["triple"])
            need(sid not in specs, "DUPLICATE_SPEC_ID")
            specs[sid] = spec
        closed(request, "schema_version qualification mode_id path_id case_id snapshot_id boundary_id slots total_thickness_constraint")
        need(request["schema_version"] == SCHEMA and request["qualification"] == "VERIFY_SYNTHETIC", "FIXTURE_ONLY")
        need(request["mode_id"] in ("material_mode", "component_mode"), "MODE")
        need(request["path_id"] in ("path_a", "path_b"), "PATH")
        for key in ("case_id", "snapshot_id", "boundary_id"):
            text(request[key])
        need(registry["scope"] == {k: request[k] for k in ("case_id", "mode_id", "boundary_id")}, "REGISTRY_SCENARIO_SCOPE")
        # A complete Component option is indivisible, not a mutable layer roster.
        if request["mode_id"] == "component_mode":
            need(len(request["slots"]) == 1, "COMPONENT_INTERNAL_MUTATION_FORBIDDEN")
        need(type(request["slots"]) is list and 0 < len(request["slots"]) <= 20, "SLOT_LIMIT")
        rows, seen, thicknesses = [], set(), {}
        for slot in request["slots"]:
            closed(slot, "slot_id state triple specification_sha256 bim_thickness_m area")
            sid = slot["slot_id"]
            text(sid)
            need(sid not in seen, "DUPLICATE_SLOT")
            seen.add(sid)
            state = slot["state"]
            allowed_roles = SLOT_COMPONENT if request["mode_id"] == "material_mode" else {
                "complete_" + c + "_option": c for c in set(SLOT_COMPONENT.values())}
            need(sid in allowed_roles, "CANONICAL_SLOT_OR_TYPE_REQUIRED")
            matches = [b for b in registry["slot_bindings"] if b.get("slot_id") == sid]
            need(len(matches) == 1, "SLOT_APPLICABILITY_UNKNOWN")
            position = matches[0]
            closed(position, "slot_id component_category component_id face_id specification_sha256s evidence_ref")
            need(position["component_category"] == allowed_roles[sid], "SLOT_COMPONENT_MISMATCH")
            text(position["evidence_ref"])
            need(state in ("fixed", "variable", "intentionally_unused", "unknown"), "SLOT_STATE")
            if state in ("intentionally_unused", "unknown"):
                need(all(slot[k] is None for k in ("triple", "specification_sha256", "area")), "NULL_BINDING_REQUIRED")
                if state == "intentionally_unused":
                    need(sid in registry["optional_slot_ids"] and slot["bim_thickness_m"] == "0", "EXPLICIT_OPTIONAL_ZERO_REQUIRED")
                    thicknesses[sid] = Fraction(0)
                    rows.append({"slot_id": sid, "status": "intentional_zero", "cost_EUR": "0", "modules_kgCO2e": {"A1-A3": "0"}})
                else:
                    need(slot["bim_thickness_m"] is None, "UNKNOWN_NOT_ZERO")
                    thicknesses[sid] = None
                    rows.append({"slot_id": sid, "status": "unknown", "cost_EUR": None, "modules_kgCO2e": None})
                continue
            spec = specs.get(digest(slot["triple"]))
            need(spec is not None and spec["triple"] == slot["triple"] and digest(spec) == slot["specification_sha256"], "SPEC_TRIPLE_HASH_BINDING")
            need(spec["mode_id"] == request["mode_id"], "CROSS_MODE_SPEC")
            need(slot["specification_sha256"] in position["specification_sha256s"], "SPEC_POSITION_NOT_QUALIFIED")
            need(spec["environment"]["boundary_id"] == request["boundary_id"], "ENV_BOUNDARY_MISMATCH")
            t = number(spec["thickness_m"], positive=True)
            need(number(slot["bim_thickness_m"], positive=True) == t, "BIM_THICKNESS_MISMATCH")
            thicknesses[sid] = t
            area = slot["area"]
            closed(area, "value unit component_id face_id basis sides coverage source_ref")
            need(all(area[k] == position[k] for k in ("component_id", "face_id")), "AREA_POSITION_MISMATCH")
            need(area["unit"] == "m2", "RUNTIME_M2_ONLY")
            need(area["basis"] in ("gross", "net") and type(area["sides"]) is int
                 and area["sides"] in (1, 2), "AREA_BASIS")
            for key in ("component_id", "face_id", "coverage", "source_ref"):
                text(area[key])
            amount = number(area["value"], positive=True)
            multiplier = spec_valid(spec)
            modules = {m: None if v is None else render(amount * multiplier * number(v))
                       for m, v in spec["environment"]["modules"].items()
                       if request["path_id"] == "path_b" or m == "A1-A3"}
            rows.append({"slot_id": sid, "status": "available" if modules and all(v is not None for v in modules.values()) else "unknown",
                         "cost_EUR": render(amount * number(spec["cost_per_m2"])),
                         "modules_kgCO2e": modules, "specification": copy.deepcopy(spec),
                         "area": copy.deepcopy(area), "thickness_m": spec["thickness_m"]})
        constraint = request["total_thickness_constraint"]
        constraint_status = "not_assessed"
        if constraint is not None:
            closed(constraint, "slot_ids maximum_m source_ref")
            text(constraint["source_ref"])
            need(type(constraint["slot_ids"]) is list and constraint["slot_ids"] and
                 len(set(constraint["slot_ids"])) == len(constraint["slot_ids"]) and
                 set(constraint["slot_ids"]) <= seen, "THICKNESS_CONSTRAINT_SCOPE")
            limit = number(constraint["maximum_m"], positive=True)
            values = [thicknesses[s] for s in constraint["slot_ids"]]
            constraint_status = "unknown" if None in values else "pass" if sum(values) <= limit else "fail"
        return {"schema_version": SCHEMA + "/result", "qualification": "VERIFY_SYNTHETIC",
                "input_sha256": digest(request), "registry_sha256": digest(registry),
                "input_snapshot": copy.deepcopy(request), "rows": rows,
                "thickness_constraint": constraint_status, "formal_consumption_allowed": False,
                "limitations": ["NONCURRENT_SYNTHETIC_ONLY", "NO_SOURCE_OR_RELEASE_ADMISSION",
                                "PATH_B_MODULE_LEDGER_NOT_COMPLETE_LCC_OR_LIFECYCLE_RESULT",
                                "NO_RANKING_RECOMMENDATION_OR_SELECTION"]}
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "core.area_fixed_spec.evaluate") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "core.area_fixed_spec.evaluate") from error


def compare(current, previous, expected_previous_sha256):
    need(digest(previous) == expected_previous_sha256, "PREDECESSOR_HASH")
    a, b = current["input_snapshot"], previous["input_snapshot"]
    need(all(a[k] == b[k] for k in ("case_id", "mode_id", "path_id", "boundary_id")), "PREDECESSOR_SCOPE")

    def cost_value(result, item):
        # Only declared synthetic installed cost at the original m2 area grain.
        # ENV availability, method, version and module set are separate predicates.
        snapshot = result.get("input_snapshot")
        if (result.get("schema_version") != SCHEMA + "/result"
                or result.get("qualification") != "VERIFY_SYNTHETIC"
                or result.get("formal_consumption_allowed") is not False
                or type(snapshot) is not dict
                or snapshot.get("qualification") != "VERIFY_SYNTHETIC"):
            return None, "SYNTHETIC_RESULT_REQUIRED"
        area, spec = item.get("area"), item.get("specification")
        if type(area) is not dict:
            return None, "AREA_QUANTITY_UNAVAILABLE"
        if type(spec) is not dict:
            return None, "COST_SPECIFICATION_UNAVAILABLE"
        if area.get("unit") != "m2" or spec.get("runtime_unit") != "m2":
            return None, "COST_RUNTIME_UNIT_UNSUPPORTED"
        if spec.get("mode_id") != snapshot.get("mode_id"):
            return None, "COST_SPECIFICATION_MODE_MISMATCH"
        try:
            closed(area, "value unit component_id face_id basis sides coverage source_ref")
            need(area["basis"] in ("gross", "net") and type(area["sides"]) is int
                 and area["sides"] in (1, 2), "AREA_BASIS")
            for key in ("component_id", "face_id", "coverage", "source_ref"):
                text(area[key])
            amount = number(area["value"], positive=True)
        except ValueError as error:
            if getattr(error, "code", None) == "RESOURCE_UNAVAILABLE":
                raise
            return None, "AREA_QUANTITY_OR_IDENTITY_INVALID"
        try:
            text(spec.get("cost_source_ref"))
        except ValueError:
            return None, "COST_SOURCE_UNAVAILABLE"
        try:
            price = number(spec.get("cost_per_m2"), nonnegative=True)
        except ValueError as error:
            if getattr(error, "code", None) == "RESOURCE_UNAVAILABLE":
                raise
            return None, "COST_PRICE_INVALID"
        value = item.get("cost_EUR")
        if value is None:
            return None, "COST_TOTAL_UNAVAILABLE"
        # evaluate can multiply two legal inputs into a total longer than either
        # input. Do not apply an input-length estimate to that exact output.
        if type(value) is not str or not re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", value):
            return None, "COST_TOTAL_INVALID"
        try:
            total = Fraction(value)
        except ValueError as error:
            if _integer_conversion_unavailable(error):
                raise _resource_unavailable(error, "core.area_fixed_spec.compare.cost_total") from error
            return None, "COST_TOTAL_INVALID"
        if total < 0 or total != amount * price:
            return None, "COST_TOTAL_ARITHMETIC_MISMATCH"
        return total, None

    old = {row["slot_id"]: row for row in previous["rows"]}
    deltas = []
    for row in current["rows"]:
        prior = old.get(row["slot_id"])
        same_area = prior is not None and row.get("area") == prior.get("area")
        comparable = same_area and row["status"] == prior["status"] == "available"
        # Module sets and source method/version must agree; changing a factor is
        # not implicit permission to compare incompatible assessment boundaries.
        comparable = comparable and all(row["specification"]["environment"][k] == prior["specification"]["environment"][k]
                                        for k in ("version", "method", "boundary_id"))
        comparable = comparable and set(row["modules_kgCO2e"]) == set(prior["modules_kgCO2e"])
        modules = {} if not comparable else {m: {
            "current": value, "previous": prior["modules_kgCO2e"][m],
            "delta": render(number(value) - number(prior["modules_kgCO2e"][m]))}
            for m, value in row["modules_kgCO2e"].items()}
        cost_delta, cost_reason = None, None
        if prior is None:
            cost_reason = "PREVIOUS_SLOT_MISSING"
        elif not same_area:
            cost_reason = "AREA_IDENTITY_MISMATCH"
        else:
            value, cost_reason = cost_value(current, row)
            if cost_reason is None:
                prior_value, cost_reason = cost_value(previous, prior)
                if cost_reason is None:
                    cost_delta = render(value - prior_value)
        deltas.append({"slot_id": row["slot_id"], "cost_delta_EUR": cost_delta,
                       "cost_status": "comparable" if cost_reason is None else "incomparable",
                       "cost_reason": cost_reason,
                       "cost_scope": "VERIFY_SYNTHETIC_INSTALLED_COST_EUR_AT_SAME_M2_AREA_ONLY",
                       "modules_kgCO2e": modules,
                       "status": "comparable" if comparable else "incomparable",
                       "reason": None if comparable else "AREA_IDENTITY_METHOD_MODULE_OR_EVIDENCE_MISMATCH",
                       "status_semantics": "ENV_COMPARISON_ONLY_NOT_OVERALL_APPROVAL"})
    return {"current_sha256": digest(current), "previous_sha256": expected_previous_sha256,
            "deltas": deltas, "previous_unchanged": copy.deepcopy(previous)}
