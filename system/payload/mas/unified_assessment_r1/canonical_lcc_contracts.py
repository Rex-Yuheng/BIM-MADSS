"""Inner LCC records; the mas-user-data-package/1.0 ZIP stays unchanged.

References and Owner bindings are read-only application output, never user
qualification flags. These schemas describe data and confer no admission.
"""
from copy import deepcopy
from datetime import date
import re

METHOD = "mas-lcc-service-cashflow/1.0"
EVENT_SET = "mas-lcc-project-event-set/1.1"
PROFILE = "mas-lcc-economic-profile/1.0"
RELATIVE_EVENT_SET = "mas-lcc-relative-project-event-set/2.0"
RELATIVE_PROFILE = "mas-lcc-relative-economic-profile/2.0"
PROJECT_PROFILE = "mas-lcc-project-economic-profile/3.0"
RELATIVE_PROFILES = (RELATIVE_PROFILE, PROJECT_PROFILE)
PRICE_FACT = "mas-lcc-service-price-fact/1.0"
SERVICE_USE = "mas-canonical-lcc-service-use/1.0"
OWNER_CONTEXT = "mas-canonical-lcc-owner-context/1.0"
SCHEDULE = "mas-canonical-lcc-shared-schedule-view/1.0"
RESULT = "mas-lcc-service-cashflow-result/1.0"
CATEGORIES = ("initial_installation", "replacement_installation", "maintenance", "scaffolding", "demolition", "disposal")
OPERATIONS = ("installation", "maintenance", "scaffold_setup", "scaffold_rental", "scaffold_dismantling", "scaffold_alteration", "scaffold_additional_service", "demolition", "disposal")
KINDS = ("initial_installation", "replacement", "maintenance", "terminal")
PURPOSES = ("main_lcc", "maintenance_sensitivity")
DECIMAL_PATTERN = r"^(0|[1-9][0-9]*)(\.[0-9]+)?$"
TEXT = {"type": "string", "minLength": 1, "maxLength": 256, "pattern": r"^[^\x00-\x1f]+$"}
DECIMAL = {"type": "string", "maxLength": 1000, "pattern": DECIMAL_PATTERN}
DATE = {"type": "string", "format": "date"}


class LccContractError(ValueError):
    pass


def obj(properties, required=(), **kw):
    return {"type": "object", "additionalProperties": False, "properties": properties, "required": list(required), **kw}


def array(items, *, nonempty=False, unique=False):
    return {"type": "array", "items": items, "minItems": int(nonempty), **({"uniqueItems": True} if unique else {})}


def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def mapping(schema):
    return {"type": "object", "additionalProperties": schema}


REF = obj({"record_id": TEXT, "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
           "package_id": TEXT, "package_version": TEXT,
           "member_path": {"type": "string", "minLength": 1, "maxLength": 512},
           "bytes": {"type": "integer", "minimum": 1}}, ("record_id", "sha256"))
REFS = array(REF, nonempty=True)
QTY = obj({"value": DECIMAL, "unit": TEXT}, ("value", "unit"))
CONDITION_VALUE = obj({"value": {"anyOf": [TEXT, {"type": "boolean"}]},
                       "unit": nullable(TEXT)}, ("value", "unit"))
CONDITION_INPUT = obj({"value": {"anyOf": [TEXT, {"type": "boolean"}, {"type": "null"}]},
                       "unit": nullable(TEXT), "notes": TEXT}, ("value", "unit"))
CONDITION_BASES = ("frozen_native_measurement", "reviewed_project_evidence", "explicit_project_declaration")
REQUIRED_CONDITION = obj({"condition_id": TEXT,
    "operator": {"enum": ["equals", "at_most", "at_least"]}, "expected": CONDITION_VALUE,
    "allowed_evidence_bases": array({"enum": list(CONDITION_BASES)}, nonempty=True, unique=True),
    "source_refs": REFS}, ("condition_id", "operator", "expected", "allowed_evidence_bases", "source_refs"))
CONDITION_EVIDENCE = obj({"state": {"enum": ["known", "unknown"]},
    "actual": nullable(CONDITION_VALUE), "evidence_basis": nullable({"enum": list(CONDITION_BASES)}),
    "source_refs": array(REF), "reason": TEXT}, ("state", "actual", "evidence_basis", "source_refs"))
LINE_CONDITION_BINDING = obj({"use_id": TEXT, "use_version": TEXT,
    "conditions": mapping(CONDITION_EVIDENCE)}, ("use_id", "use_version", "conditions"))
CONVERSION = obj({"input": QTY, "factor": DECIMAL, "rule_refs": REFS}, ("input", "factor", "rule_refs"))
OWNED_QTY = obj({"value": DECIMAL, "unit": TEXT, "measurement_rule_ref": REF,
                 "measurement_basis": {"enum": ["source_native_measured", "source_native_converted", "explicit_project_approximation"]},
                 "source_refs": REFS, "conversion": CONVERSION}, ("value", "unit", "measurement_rule_ref", "measurement_basis", "source_refs"))
COVERAGE = obj({"object_token": TEXT, "scope_id": TEXT,
                "operations": array({"enum": list(OPERATIONS)}, nonempty=True, unique=True),
                "fraction": DECIMAL}, ("object_token", "scope_id", "operations", "fraction"))
TIME = obj({"tau_years": DECIMAL, "t_years": DECIMAL, "source_refs": REFS}, ("tau_years", "t_years", "source_refs"))
WEIGHT = obj({"object_token": TEXT, "weight": DECIMAL}, ("object_token", "weight"))
AREA = obj({"object_token": TEXT, "area": DECIMAL, "unit": {"const": "m2"},
            "partition_ids": array(TEXT, nonempty=True, unique=True)}, ("object_token", "area", "unit", "partition_ids"))
ALLOCATION = obj({"method": {"enum": ["service_area", "explicit_weights", "unallocated"]},
                  "rationale": TEXT, "weights": array(WEIGHT), "service_areas": array(AREA)}, ("method", "rationale"))
SCAFFOLD = obj({"access_required": {"type": "boolean"}, "setup_token": TEXT,
                "work_zone": TEXT, "system_token": TEXT, "load_class": TEXT,
                 "width_m": DECIMAL, "width_class_literal": TEXT, "coverage_geometry_token": TEXT,
                "duration_weeks": DECIMAL, "served_object_tokens": array(TEXT, nonempty=True, unique=True),
                "sharing_basis": TEXT, "allocation": ALLOCATION}, ("access_required",))
SERVICE_LINE = obj({"line_id": TEXT, "service_token": TEXT,
                    "service_scope_token": TEXT,
                    "purpose": {"enum": list(PURPOSES)},
                    "operations": array({"enum": list(OPERATIONS)}, nonempty=True, unique=True),
                    "object_tokens": array(TEXT, nonempty=True, unique=True),
                    "quantity": nullable(QTY), "payment_date": nullable(DATE)},
                   ("line_id", "service_token", "purpose", "operations", "object_tokens", "quantity"))
PROJECT_FIELDS = obj({"kind": {"enum": list(KINDS)}, "occurrence_date": DATE,
                      "payment_date": nullable(DATE), "object_tokens": array(TEXT, nonempty=True, unique=True),
                      "schedule_event_token": nullable(TEXT), "services": array(SERVICE_LINE),
                      "scaffolding": nullable(SCAFFOLD), "notes": TEXT,
                      "condition_inputs": mapping(mapping(CONDITION_INPUT))},
                     ("kind", "occurrence_date", "payment_date", "object_tokens", "services", "scaffolding"))
PARTITION_EVIDENCE = obj({"same_work_conditions": {"type": "boolean"}, "complete": {"type": "boolean"},
                          "non_overlapping": {"type": "boolean"},
                          "object_tokens": array(TEXT, nonempty=True, unique=True),
                          "partition_ids": array(TEXT, nonempty=True, unique=True),
                          "service_areas": array(AREA, nonempty=True), "source_refs": REFS},
                         ("same_work_conditions", "complete", "non_overlapping", "object_tokens", "partition_ids", "service_areas", "source_refs"))
SCAFFOLD_EVIDENCE = obj({"setup_token": TEXT, "work_zone": TEXT, "system_token": TEXT,
                         "load_class": TEXT, "width_m": DECIMAL, "width_class_literal": TEXT, "coverage_geometry_token": TEXT,
                        "source_refs": REFS, "allocation_partition": PARTITION_EVIDENCE,
                        "weight_basis_refs": REFS, "access_not_required_refs": REFS}, ("source_refs",))
OWNER_BINDING = obj({"physical_event_id": TEXT, "event_year": DECIMAL, "frozen_input_ref": REF,
                     "source_refs": REFS, "shared_schedule_event_id": nullable(TEXT),
                     "terminal_batch_bindings": mapping(TEXT),
                     "quantity_bindings": mapping(OWNED_QTY), "coverage_bindings": mapping(array(COVERAGE, nonempty=True)),
                     "cashflow_time_bindings": mapping(TIME), "scaffold_evidence": SCAFFOLD_EVIDENCE,
                     "condition_bindings": mapping(LINE_CONDITION_BINDING)},
                    ("physical_event_id", "event_year", "frozen_input_ref", "source_refs", "quantity_bindings", "coverage_bindings"),
                    readOnly=True)
EVENT = obj({"event_id": TEXT, "project_fields": PROJECT_FIELDS, "owner_binding": OWNER_BINDING}, ("event_id", "project_fields"))
SUBJECT = obj({"object_id": TEXT, 
               "member_refs": array(obj({"id": TEXT, "version": TEXT}, ("id", "version")), nonempty=True, unique=True),
               "grain": {"enum": ["material_layer", "complete_system", "whole_wall", "service"]},
               "permanent_id": TEXT, "object_version": TEXT, "material_class_id": TEXT,
               "thickness_m": DECIMAL, "substrate_id": TEXT, "system_token": TEXT,
               "location_id": TEXT, "layer_count": {"type": "integer", "minimum": 1}, "spray_coat": {"type": "boolean"},
                "load_class": TEXT, "width_m": DECIMAL, "width_class_literal": TEXT}, ("object_id", "grain"))
OWNER_BINDING["properties"]["service_scope_bindings"] = mapping(obj({
    "service_scope_token": TEXT, "subject": SUBJECT,
    "object_tokens": array(TEXT, nonempty=True, unique=True), "terminal_batch_bindings": mapping(TEXT),
    "frozen_input_ref": REF, "source_refs": REFS},
    ("service_scope_token", "subject", "object_tokens", "terminal_batch_bindings", "frozen_input_ref", "source_refs")))
OWNER_BINDING['properties']['companion_rule_bindings'] = mapping({'type':'object'})
OWNER_BINDING['properties']['service_scope_bindings']['additionalProperties']['properties'].update({
    'companion_rule_binding':{'type':'object'},'material_bindings':{'type':'object'},'outgoing_batch_bindings':mapping(TEXT)})
SCOPE_REQUIREMENT = obj({"state": {"enum": ["required", "not_required"]}, "source_refs": REFS}, ("state", "source_refs"))
CONDITIONS = obj({"grain": {"enum": ["material_layer", "complete_system", "whole_wall", "service"]},
                  "permanent_ids": array(obj({"id": TEXT, "version": TEXT}, ("id", "version"))),
                  "material_class_ids": array(TEXT), "minimum_thickness_m": nullable(DECIMAL),
                  "maximum_thickness_m": nullable(DECIMAL), "substrate_ids": array(TEXT), "system_tokens": array(TEXT)}, ("grain",))
CONDITIONS["properties"].update({"location_ids": array(TEXT), "layer_count": {"type": "integer", "minimum": 1},
    "spray_coat": {"type": "boolean"}, "load_classes": array(TEXT),
    "minimum_thickness_exclusive": {"type": "boolean"},
    "minimum_width_m": nullable(DECIMAL), "maximum_width_m": nullable(DECIMAL)})
BILLING = obj({"kind": {"enum": ["once", "native_weeks", "additional_periods"]}, "source_refs": REFS,
               "included_weeks_lexeme": DECIMAL, "period_weeks_lexeme": DECIMAL,
               "rounding": {"enum": ["per_started_period", "pro_rata"]}}, ("kind", "source_refs"))


def schema(version, properties, required):
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "https://schemas.mas.invalid/" + version,
            **obj({"schema_version": {"const": version}, **properties}, ("schema_version", *required))}


SCHEMAS = {
    EVENT_SET: schema(EVENT_SET, {"events": array(EVENT)}, ("events",)),
    PROFILE: schema(PROFILE, {"profile_id": TEXT, "profile_version": TEXT, "method_id": {"const": METHOD},
        "study_period_years": {"const": 50}, "currency": {"const": "EUR"}, "rate_basis": {"const": "nominal"},
        "annual_growth_rate": {"const": "0.03"}, "annual_discount_rate": {"const": "0.03"},
        "compounding": {"const": "annual_effective"},
        "year_fraction_basis": {"enum": ["actual_365_fixed", "owner_explicit_elapsed_years"]},
        "valuation_date": DATE, "source_refs": REFS},
        ("profile_id", "profile_version", "method_id", "study_period_years", "currency", "rate_basis", "annual_growth_rate",
         "annual_discount_rate", "compounding", "year_fraction_basis", "valuation_date", "source_refs")),
    PRICE_FACT: schema(PRICE_FACT, {"service_id": TEXT, "service_version": TEXT, "source_position": TEXT,
        "source_amount_field": TEXT, "net_basis": {"const": "net"}, "currency": {"const": "EUR"},
        "native_unit": TEXT, "quantity_unit": TEXT, "unit_net_price": nullable(DECIMAL),
        "price_base_date": nullable(DATE), "price_region": nullable(TEXT),
        "price_period_literal": TEXT, "price_base_period": nullable(TEXT),
        "price_date_state": {"enum": ["exact_date", "source_period_only", "source_literal_only", "not_declared"]},
        "source_scope_notes": array(TEXT),
        "source_observation_or_review_state": {"enum": ["source_observation", "reviewed_source", "released_source"]},
        "review_binding_refs": array(REF),
        "price_basis": {"enum": ["original_unadjusted", "unknown", "already_adjusted"]},
        "price_kind": {"enum": ["unit_service_price", "cost_basis_rate"]}, "billing": BILLING,
        "included_operations": array(TEXT, unique=True), "excluded_operations": array(TEXT, unique=True),
        "unknown_operations": array(TEXT, unique=True), "source_refs": REFS},
        ("service_id", "service_version", "source_position", "source_amount_field", "net_basis", "currency", "native_unit",
         "quantity_unit", "unit_net_price", "price_base_date", "price_region", "price_period_literal", "price_base_period", "price_date_state",
         "source_scope_notes", "source_observation_or_review_state", "review_binding_refs", "price_basis", "price_kind", "billing",
         "included_operations", "excluded_operations", "unknown_operations", "source_refs")),
    SERVICE_USE: schema(SERVICE_USE, {"use_id": TEXT, "use_version": TEXT, "service_id": TEXT, "service_version": TEXT,
        
        "allowed_event_kinds": array({"enum": list(KINDS)}, nonempty=True, unique=True),
        "allowed_purposes": array({"enum": list(PURPOSES)}, nonempty=True, unique=True),
        "operations": array({"enum": list(OPERATIONS)}, nonempty=True, unique=True),
        "subject_conditions": array(CONDITIONS, nonempty=True),
        "required_conditions": array(REQUIRED_CONDITION), "measurement_rule_ref": REF,
        "allowed_quantity_bases": array({"enum": ["source_native_measured", "source_native_converted", "explicit_project_approximation"]}, nonempty=True, unique=True),
        "qualification_state": {"enum": ["qualified_for_declared_use", "unavailable", "not_applicable"]},
        "missing_inputs": array(TEXT), "source_refs": REFS},
        ("use_id", "use_version", "service_id", "service_version", "allowed_event_kinds", "allowed_purposes",
         "operations", "subject_conditions", "required_conditions", "measurement_rule_ref", "allowed_quantity_bases", "qualification_state", "missing_inputs", "source_refs")),
    OWNER_CONTEXT: schema(OWNER_CONTEXT, {
        "workflow_path": {"enum": ["path_a", "path_b"]}, "assessment_id": TEXT, "frozen_input_ref": REF,
        "object_bindings": mapping(SUBJECT), "required_categories": obj({name: SCOPE_REQUIREMENT for name in CATEGORIES}),
        "fixture_only": {"type": "boolean"}},
        ("workflow_path", "assessment_id", "frozen_input_ref", "object_bindings", "required_categories", "fixture_only")),
    SCHEDULE: schema(SCHEDULE, { "study_period_years": {"const": 50},
        "schedule_ref": REF, "frozen_input_ref": REF,
        "events": array(obj({"event_id": TEXT, "event_year": DECIMAL, "object_tokens": array(TEXT, nonempty=True, unique=True),
                              "removed_batches": mapping(TEXT), "installed_batches": mapping(TEXT)},
                             ("event_id", "event_year", "object_tokens", "removed_batches", "installed_batches"))),
        "terminal_batches": mapping(TEXT)},
        ("study_period_years", "schedule_ref", "frozen_input_ref", "events", "terminal_batches")),
}


def _relative_schemas():
    """Explicit research clock; calendar schemas above retain their bytes/meaning."""
    clock = {"time_basis": {"const": "relative_study_years"},
        "origin": {"const": "initial_installation"}, "study_period_years": {"const": 50},
        "assessment_scope": {"const": "new_design"}}
    events = deepcopy(SCHEMAS[EVENT_SET])
    events["$id"] = "https://schemas.mas.invalid/" + RELATIVE_EVENT_SET
    events["properties"].update(schema_version={"const": RELATIVE_EVENT_SET}, **clock)
    events["required"].extend(clock)
    fields = events["properties"]["events"]["items"]["properties"]["project_fields"]
    fields["properties"].update(occurrence_date={"const": None}, payment_date={"const": None}, study_year=nullable(DECIMAL))
    fields["required"].append("study_year")
    fields["properties"]["services"]["items"]["properties"]["payment_date"] = {"const": None}
    profile = deepcopy(SCHEMAS[PROFILE])
    profile["$id"] = "https://schemas.mas.invalid/" + RELATIVE_PROFILE
    profile["properties"].update(schema_version={"const": RELATIVE_PROFILE}, **clock,
        valuation_date={"const": None}, valuation_study_year={"const": "0"},
        year_fraction_basis={"const": "relative_study_years"})
    profile["required"].extend((*clock, "valuation_study_year"))
    return {RELATIVE_EVENT_SET: events, RELATIVE_PROFILE: profile}


SCHEMAS.update(_relative_schemas())
# New explicit project assumptions do not relax the historical 3%/3% contract.
SCHEMAS[PROJECT_PROFILE] = deepcopy(SCHEMAS[RELATIVE_PROFILE])
SCHEMAS[PROJECT_PROFILE]["$id"] = "https://schemas.mas.invalid/" + PROJECT_PROFILE
SCHEMAS[PROJECT_PROFILE]["properties"]["schema_version"] = {"const": PROJECT_PROFILE}
for _rate in ("annual_growth_rate", "annual_discount_rate"):
    SCHEMAS[PROJECT_PROFILE]["properties"][_rate] = {"type": "string", "maxLength": 14}



WORK_PACKAGE_OWNER_CONTEXT = 'mas-building-work-package-lcc-owner-context/1.0'
SCHEMAS[WORK_PACKAGE_OWNER_CONTEXT] = deepcopy(SCHEMAS[OWNER_CONTEXT])
SCHEMAS[WORK_PACKAGE_OWNER_CONTEXT]['$id'] = 'https://schemas.mas.invalid/' + WORK_PACKAGE_OWNER_CONTEXT
SCHEMAS[WORK_PACKAGE_OWNER_CONTEXT]['properties']['schema_version'] = {'const': WORK_PACKAGE_OWNER_CONTEXT}
SCHEMAS[WORK_PACKAGE_OWNER_CONTEXT]['properties']['cost_scope'] = {'const': 'building_scaffold_work_package_only'}
SCHEMAS[WORK_PACKAGE_OWNER_CONTEXT]['required'].append('cost_scope')


def initial_literal_reference_eligible(resolved, event, line):
    from .canonical_service_rules import uploaded_service_eligible
    if uploaded_service_eligible(resolved):
        return event['project_fields']['kind'] in resolved['service_use']['allowed_event_kinds'] and line['purpose'] == 'main_lcc'
    marker = resolved.get('builtin_scaffold_study_projection')
    if marker is not None:
        from .canonical_env_evaluator import digest
        fact, use = resolved['price_fact'], resolved['service_use']
        return (marker.get('schema_version') == 'mas-builtin-scaffold-study-price-projection/1.0' and
            marker.get('kit_ref', {}).get('source_schema_version') == 'mas-scaffold-study-kit/1.0' and
            marker.get('price_fact_semantic_sha256') == digest(fact) and marker.get('service_use_semantic_sha256') == digest(use) and
            event['project_fields']['kind'] in ('initial_installation', 'replacement') and line['purpose'] == 'main_lcc' and
            set(line['operations']) <= {'scaffold_setup', 'scaffold_rental', 'scaffold_dismantling'} and
            bool(line['operations']) and fact['currency'] == 'EUR' and fact['net_basis'] == 'net' and
            fact['source_amount_field'] == 'builtin_study_net_unit_rate' and bool(fact['price_period_literal']))
    marker = resolved.get("initial_installed_facts") or {}
    fact = resolved.get("price_fact") or {}
    mapping = marker.get("mapping_ref") or {}
    if marker.get("schema_version") == "mas-current-initial-facts-lifecycle-projection/1.0":
        from .canonical_env_evaluator import digest
        use = resolved.get("service_use") or {}
        return (marker.get("source_family") == "canonical_qualified_initial_installed_service_fields"
            and marker.get("new_COL_Use_created") is False and bool(mapping.get("sha256"))
            and marker.get("price_fact_semantic_sha256") == digest(fact)
            and marker.get("service_use_semantic_sha256") == digest(use)
            and use.get("allowed_event_kinds") == ["initial_installation"]
            and use.get("allowed_purposes") == ["main_lcc"] and use.get("operations") == ["installation"]
            and event["project_fields"]["kind"] == "initial_installation"
            and event.get("owner_binding",{}).get("event_year") == "0"
            and line.get("purpose") == "main_lcc" and line.get("operations") == ["installation"]
            and fact.get("price_base_date") is None and fact.get("price_base_period") is None
            and fact.get("price_date_state") == "source_literal_only"
            and type(fact.get("price_period_literal")) is str and bool(fact["price_period_literal"]))
    return (marker.get("schema_version") == "mas-existing-initial-facts-lifecycle-projection/1.0"
        and marker.get("source_family") == "material_mode_installed_service_cost_facts"
        and marker.get("new_COL_Use_created") is False
        and type(marker.get("member_record_id")) is str and bool(marker["member_record_id"])
        and "functional_trial_initial_installation" in marker.get("original_permitted_use", [])
        and type(mapping) is dict and bool(mapping.get("sha256"))
        and event["project_fields"]["kind"] == "initial_installation"
        and event.get("owner_binding", {}).get("event_year") == "0"
        and line.get("purpose") == "main_lcc" and line.get("operations") == ["installation"]
        and fact.get("price_date_state") == "source_literal_only"
        and fact.get("price_base_date") is None and fact.get("price_base_period") is None
        and type(fact.get("price_period_literal")) is str and bool(fact["price_period_literal"]))


def _check(value, spec, path, *, user_input=False):
    if user_input and spec.get("readOnly"):
        raise LccContractError("LCC_OWNER_BINDING_NOT_USER_INPUT:" + path)
    if "anyOf" in spec:
        for choice in spec["anyOf"]:
            try:
                _check(value, choice, path, user_input=user_input)
                return
            except LccContractError:
                pass
        raise LccContractError("LCC_CONTRACT_VALUE_INVALID:" + path)
    if "const" in spec and (type(value) is not type(spec["const"]) or value != spec["const"]):
        raise LccContractError("LCC_CONTRACT_CONSTANT_REQUIRED:" + path)
    if "enum" in spec and value not in spec["enum"]:
        raise LccContractError("LCC_CONTRACT_ENUM_REQUIRED:" + path)
    expected = spec.get("type")
    types = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}
    if expected and type(value) is not types[expected]:
        raise LccContractError("LCC_CONTRACT_TYPE_REQUIRED:" + path)
    if expected == "object":
        if any(key not in value for key in spec.get("required", [])):
            raise LccContractError("LCC_CONTRACT_REQUIRED_FIELD:" + path)
        properties = spec.get("properties", {})
        for key, item in value.items():
            if type(key) is not str:
                raise LccContractError("LCC_CONTRACT_STRING_KEY_REQUIRED:" + path)
            rule = properties.get(key, spec.get("additionalProperties", {}))
            if rule is False:
                raise LccContractError("LCC_CONTRACT_CLOSED_FIELDS:" + path + "/" + key)
            _check(item, rule, path + "/" + key, user_input=user_input)
    elif expected == "array":
        if len(value) < spec.get("minItems", 0):
            raise LccContractError("LCC_CONTRACT_NONEMPTY_LIST_REQUIRED:" + path)
        if spec.get("uniqueItems") and any(item in value[:index] for index, item in enumerate(value)):
            raise LccContractError("LCC_CONTRACT_UNIQUE_LIST_REQUIRED:" + path)
        for index, item in enumerate(value):
            _check(item, spec.get("items", {}), path + "/" + str(index), user_input=user_input)
    elif expected == "string":
        if not spec.get("minLength", 0) <= len(value) <= spec.get("maxLength", 100000):
            raise LccContractError("LCC_CONTRACT_TEXT_LENGTH_INVALID:" + path)
        if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
            raise LccContractError("LCC_CONTRACT_TEXT_PATTERN_INVALID:" + path)
        if spec.get("format") == "date":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError()
            except ValueError:
                raise LccContractError("LCC_CONTRACT_ISO_DATE_REQUIRED:" + path) from None
    elif expected == "integer" and value < spec.get("minimum", value):
        raise LccContractError("LCC_CONTRACT_INTEGER_RANGE_INVALID:" + path)


def validate_record(value, schema_version, *, user_input=False):
    if schema_version not in SCHEMAS:
        raise LccContractError("LCC_UNSUPPORTED_SCHEMA_VERSION")
    _check(value, SCHEMAS[schema_version], "", user_input=user_input)
    if schema_version == PROJECT_PROFILE:
        from .project_rates import validate_rate
        try:
            for key in ("annual_growth_rate", "annual_discount_rate"):
                validate_rate(value[key])
        except ValueError as error:
            raise LccContractError(str(error)) from error
    return value


def validate_user_event_set(value):
    """One domain schema; HTTP accepts only its editable projection."""
    return validate_event_set(value, user_input=True)


def validate_event_set(value, *, user_input=False):
    version = RELATIVE_EVENT_SET if type(value) is dict and value.get("schema_version") == RELATIVE_EVENT_SET else EVENT_SET
    return validate_record(value, version, user_input=user_input)


def validate_economic_profile(value):
    version = value["schema_version"] if type(value) is dict and value.get("schema_version") in RELATIVE_PROFILES else PROFILE
    return validate_record(value, version)


def schema_documents():
    return deepcopy(SCHEMAS)
