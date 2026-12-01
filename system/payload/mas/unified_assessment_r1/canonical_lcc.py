"""Canonical six-category LCC using the original monetary/service/maintenance cores."""
import copy

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import evaluate_initial_cost, need
from .canonical_lcc_contracts import CATEGORIES

SCOPE = "scoped_lcc_without_repair"
META = {"cost_scope": SCOPE, "study_period_years": 50, "value_basis": "present_value", "unit": "EUR"}
PHASES = {"Construction": "initial_installation", "Replacement": "replacement",
    "Maintenance": "maintenance", "End_of_life": "terminal"}
SHARED_SCOPE_RULE_VERSION = 'mas-shared-building-scaffold-scope/1.1'


def _project_only_gap(gap):
    return (gap in ('SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT','LCC_REQUIRED_COST_INPUT_MISSING:scaffolding')
        or gap.startswith('LCC_SCAFFOLD_EXACT_COMPATIBLE_SYSTEM_AND_COVERAGE_REQUIRED:')
        or gap.startswith('LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE:scaffold_'))


def _sum(values):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
    return lexeme(sum((decimal(value) for value in values), decimal("0"))) if values else None


def _forbidden(value):
    if type(value) is dict:
        need(not set(value).intersection({"mode_id", "mode_session_id", "regionalization", "regional_factor",
            "regional_multiplier", "regional_coefficient", "regional_dataset", "region_factor"}), "CANONICAL_LCC_RETIRED_SELECTOR_OR_REGION_FACTOR")
        for item in value.values(): _forbidden(item)
    elif type(value) is list:
        for item in value: _forbidden(item)


def dependencies(prepared):
    return {"project_id": prepared["scope"]["project_id"], "assessment_session_id": prepared["scope"]["assessment_session_id"],
        "native_document_unique_id": prepared["scope"]["native_document_unique_id"],
        "component_instance_id": prepared["scope"]["component_instance_id"],
        "project_context_revision_id": prepared["project_context"]["revision_id"],
        "slots": [{"slot_id": row["slot_id"], "binding": row["binding"], "native_quantity": row["native_quantity"],
            "replacement_schedule": row["ENV_input"]["replacement_schedule"]} for row in prepared["slots"]]}


def _maintenance(original, binding):
    # Reuse fixed-B0 reconciliation and exact nominal arithmetic; no regional branch.
    from standard_sensitivity_r1 import primary_lcc as core
    from standard_sensitivity_r1.contracts import METHOD, FIXED_METHOD, RELATIVE_METHOD
    profile, refs = binding["profile"], binding["evidence_refs"]
    if binding.get("derive_fixed_B0"):
        from .canonical_lcc_fixed_initial import plan_fixed_initial
        plan = plan_fixed_initial(original_result=original, profile=profile,
            scope_object_tokens=binding["scope_object_tokens"], inclusion_bindings=binding.get("inclusion_bindings",()),
            detailed_plans=binding.get("detailed_plans",()), project_shared_base=binding.get("project_shared_base", False))
    else:
        plan = binding["plan"]
    need(plan.get("status") == "prepared_for_original_owner_qualification" and
         plan.get("method_id") in (FIXED_METHOD, RELATIVE_METHOD) and profile.get("method_id") == plan["method_id"],
         "CANONICAL_LCC_QUALIFIED_FIXED_B0_MAINTENANCE_PLAN_REQUIRED")
    existing = {row["cashflow_id"]: row for row in original["cashflows"]}
    detail = set()
    for row in plan["detailed_plans"]:
        ids = row["cashflow_ids"]
        need(ids and len(set(ids)) == len(ids), "PRIMARY_LCC_DETAILED_PLAN_EXACT_ORIGINAL_CASHFLOWS_REQUIRED")
        for key in ids:
            need(key in existing and existing[key]["category"] == "maintenance" and existing[key]["purpose"] == "main_lcc" and
                 existing[key]["status"] == "calculated", "PRIMARY_LCC_DETAILED_PLAN_MUST_USE_ORIGINAL_QUALIFIED_MAIN_SERVICE")
        detail.update(ids)
    need(detail == {key for key,row in existing.items() if row["category"] == "maintenance" and row["purpose"] == "main_lcc"},
         "PRIMARY_LCC_DETAIL_AND_ESTIMATE_COVERAGE_MUST_BE_EXPLICITLY_RECONCILED")
    excluded = set(plan.get("included_charge_exclusions", []))
    flows = [core._scenario_flow(row, profile, refs) for row in original["cashflows"] if row["cashflow_id"] not in excluded]
    flows.extend(core._estimated_flows(plan, profile, refs))
    return core._finish(original, flows, profile, plan)


def _join_single_wall_scaffold(original, prepared):
    """Union original cashflows at exactly identical scope, without slot allocation."""
    from .canonical_lcc_kernel import _amounts, installation_access_overlaps
    packages = prepared.get('shared_building_work_packages') or []
    scoped = [row for row in packages if row.get('component_allocation') == 'identical_explicit_component_scope']
    if not scoped:
        return original, False
    need(len(packages) == len(scoped) == 1, 'ONE_IDENTICAL_COMPONENT_SCAFFOLD_PACKAGE_REQUIRED')
    package = scoped[0];binding = package['component_scope_binding']
    need(binding['schema_version'] == 'mas-identical-component-scaffold-scope/1.0'
        and binding['assessment_scope'] == prepared['scope'] and binding['slot_allocation'] == 'not_permitted'
        and binding['adoption']['component_instance_id'] == prepared['scope']['component_instance_id']
        and [row['element_unique_id'] for row in binding['native_facade_inventory']] == [prepared['scope']['component_instance_id']],
        'SINGLE_WALL_COMPONENT_SCAFFOLD_SCOPE_CHANGED')
    addition = package['component_cashflow_result']
    need(addition['economic_profile'] == original['economic_profile'], 'SINGLE_WALL_SCAFFOLD_ECONOMIC_PROFILE_CHANGED')
    flows = original['cashflows'];new = addition['cashflows']
    need(not any(row.get('category') == 'scaffolding' for row in flows)
        and all(row['category'] == 'scaffolding' and row['purpose'] == 'main_lcc' for row in new),
        'SINGLE_WALL_SCAFFOLD_MUST_ENTER_UNIQUE_LEDGER_ONCE')
    need(len({row['cashflow_id'] for row in flows + new}) == len(flows) + len(new), 'DUPLICATE_UNIQUE_CASHFLOW_REFUSED')
    result = copy.deepcopy(original);result['cashflows'].extend(copy.deepcopy(new))
    available = not addition['cost_summary']['total']['missing_inputs']
    install = [row for row in flows if row['category'] in ('initial_installation','replacement_installation')]
    accounting_known = all(row.get('project_accounting',{}).get('state') == 'excluded_by_explicit_human_demo_policy'
        or {'scaffold_setup','scaffold_rental','scaffold_dismantling'} <= set(row.get('source_scope',{}).get('excluded_operations',[])) for row in install)
    covered = {(row['event_kind'], row['event_year']) for row in new if row['status'] == 'calculated'}
    def cleaned(reasons, kind=None, year=None):
        if not available or (kind is not None and (kind, year) not in covered):return list(reasons)
        return [reason for reason in reasons if reason != 'LCC_REQUIRED_COST_INPUT_MISSING:scaffolding'
            and reason != 'LCC_EVENT_ACCESS_REQUIRED_DECISION_MISSING'
            and not reason.startswith('LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE:scaffold_')]
    summary = result['cost_summary'];original_events = summary['events']
    operands = prepared['lifecycle_cost_input']['operands']
    schedule_years = {row['event_id']:str(row['event_year']) for row in operands['shared_schedule']['events']}
    event_years = {event['event_id']: ('0' if event['project_fields']['kind']=='initial_installation'
        else '50' if event['project_fields']['kind']=='terminal'
        else schedule_years[event['project_fields']['schedule_event_token']]) for event in operands['event_set']['events']}
    for event in original_events:
        kind=event['kind'];year=event_years.get(event['event_id'])
        selected=[row for row in result['cashflows'] if event['event_id'] in row.get('observation_event_ids', [])
            or row in new and row['event_kind'] == kind and row['event_year'] == year]
        event['cost']=_amounts(selected, missing=cleaned(event['cost']['missing_inputs'],kind,year))
        if kind in ('initial_installation','replacement') and not accounting_known:
            event['cost']['missing_inputs'].append('LCC_SINGLE_WALL_INSTALLATION_SCAFFOLD_ACCOUNTING_NOT_BOUND')
            event['cost'].update(status='unavailable',present_value=None)
    category = next(row for row in summary['categories'] if row['category']=='scaffolding')
    category.update(_amounts(new,missing=addition['cost_summary']['total']['missing_inputs']))
    missing = cleaned(summary['total']['missing_inputs'])
    missing.extend(addition['cost_summary']['total']['missing_inputs'])
    if not accounting_known:missing.append('LCC_SINGLE_WALL_INSTALLATION_SCAFFOLD_ACCOUNTING_NOT_BOUND')
    main = [row for row in result['cashflows'] if row['purpose']=='main_lcc']
    if installation_access_overlaps(main):missing.append('LCC_INSTALLATION_AND_SCAFFOLD_SOURCE_COVERAGE_OVERLAP_UNRESOLVED')
    summary['total'].update(_amounts(main,missing=list(dict.fromkeys(missing))))
    result['component_scaffold_scope_binding']=copy.deepcopy(binding)
    result['resolved_scaffold_preparation_gaps'] = (['LCC_SCAFFOLD_EXACT_COMPATIBLE_SYSTEM_AND_COVERAGE_REQUIRED:' + event['event_id']
        for event in operands['event_set']['events'] if event['project_fields']['kind'] in ('initial_installation','replacement')]
        if available else [])
    result['source_component_kernel_result_ref']={key:original[key] for key in ('result_id','result_sha256')}
    result['source_scaffold_work_package_result_ref']=copy.deepcopy(package['building_work_package_result_ref'])
    for key in ('result_id','result_sha256','input_sha256'):result.pop(key,None)
    result['input_sha256']=digest({'component':result['source_component_kernel_result_ref'],
        'work_package':result['source_scaffold_work_package_result_ref'],'scope_binding':binding})
    result['result_sha256']=digest(result)
    result['result_id']='mas-identical-scope-lcc-ledger:'+result['result_sha256']
    return result, available


def _shared_scope_operands(prepared, operands):
    """Reference an original building package without charging it to a layer."""
    from .canonical_lcc_kernel import SHARED_SCOPE_BASIS
    packages = prepared.get('shared_building_work_packages') or []
    if not packages or any(row.get('component_allocation') != 'unallocated' or
            row.get('status') != 'evaluated' or not row.get('building_work_package_result_ref') for row in packages):
        return []
    need(len(packages) == 1, 'ONE_EXACT_SHARED_BUILDING_SCAFFOLD_SCOPE_REQUIRED')
    package = packages[0]
    context = prepared['project_context']
    publication = context.get('building_quantity_publication') or {}
    task = prepared['scenario'].get('building_scaffold_work_package_task_ref')
    quantity = publication.get('building_quantity_ref')
    native = publication.get('native_capture_ref')
    scope = prepared['scope']
    need(task and quantity and native and package['scope_grain'] == 'building_work_package'
        and package.get('component_amount') is None
        and task['scope'] == quantity['scope'] == package['scope'] == package['building_work_package_result_ref']['scope']
        and all(task['scope'].get(key) == scope.get(key) for key in
            ('project_id','assessment_session_id','native_document_unique_id'))
        and all(task['scope'].get(key) == prepared['scenario'].get(key) for key in ('scenario_id','method_id'))
        and package['selected_scaffold_kit_ref'] == context['context'].get('selected_scaffold_kit_ref'),
        'SHARED_BUILDING_SCAFFOLD_CURRENT_SCOPE_OR_KIT_CHANGED')
    wall = prepared['capture']['observation']['state_before']['wall']
    inventory = {row['unique_id']: row['version_guid'] for row in publication.get('native_facade_inventory', [])}
    expectation = prepared['capture'].get('native_expectation_after') or {}
    current = {row['unique_id']: row['version_guid'] for row in expectation.get('objects', [])}
    need(wall['unique_id'] == scope['component_instance_id'] and inventory.get(wall['unique_id']) == wall['version_guid']
        and expectation.get('document_unique_id') == scope['native_document_unique_id']
        and inventory and all(current.get(uid) == version for uid, version in inventory.items()),
        'SHARED_BUILDING_SCAFFOLD_NATIVE_MEMBERSHIP_OR_VERSION_CHANGED')
    kit = package['selected_scaffold_kit_ref']
    refs = copy.deepcopy([
        operands['owner_context']['frozen_input_ref'],
        {'record_id':task['preparation_id'],'sha256':task['input_sha256']},
        {'record_id':quantity['preparation_id'],'sha256':quantity['input_sha256']},
        {'record_id':native['preparation_id'],'sha256':native['input_sha256']},
        {'record_id':kit['permanent_id']+'@'+kit['record_version'],'sha256':kit['sha256']}])
    resolved = []
    for event in operands['event_set']['events']:
        fields = event['project_fields']
        if fields['kind'] not in ('initial_installation','replacement'):
            continue
        resolved.append('LCC_SCAFFOLD_EXACT_COMPATIBLE_SYSTEM_AND_COVERAGE_REQUIRED:'+event['event_id'])
        if not event.get('owner_binding'):
            # No priced service is not proof of an event. Its existing missing
            # service/Use gap remains; do not fabricate an Owner binding.
            continue
        need(not any(set(line['operations']) & {'scaffold_setup','scaffold_rental','scaffold_dismantling'}
            for line in fields['services']), 'SHARED_BUILDING_SCAFFOLD_CANNOT_ALSO_CHARGE_COMPONENT')
        scaffold = copy.deepcopy(fields.get('scaffolding') or {})
        scaffold.update(access_required=True, sharing_basis=SHARED_SCOPE_BASIS,
            setup_token=task['preparation_id'], work_zone=task['scope']['building_scope_id'],
            system_token=kit['permanent_id']+'@'+kit['record_version'],
            coverage_geometry_token=quantity['preparation_id'], served_object_tokens=copy.deepcopy(fields['object_tokens']),
            allocation={'method':'unallocated','rationale':'Original shared building package; no component or slot allocation.'})
        fields['scaffolding'] = scaffold
        event['owner_binding']['scaffold_evidence'] = {key:scaffold[key] for key in
            ('setup_token','work_zone','system_token','coverage_geometry_token')}
        event['owner_binding']['scaffold_evidence']['source_refs'] = copy.deepcopy(refs)
    operands['owner_context']['required_categories']['scaffolding']['source_refs'] = copy.deepcopy(refs)
    return resolved


def _checked_full(prepared, binding):
    from .canonical_lcc_kernel import evaluate_lcc
    from .canonical_lcc_contracts import validate_record, EVENT_SET, PROFILE, RELATIVE_EVENT_SET, RELATIVE_PROFILES
    from standard_sensitivity_r1.relative import relative_time, validate_clock
    operands = copy.deepcopy(binding["operands"])
    need(binding["assessment_scope"] == prepared["scope"], "CANONICAL_LCC_EXACT_FROZEN_ASSESSMENT_SCOPE_REQUIRED")
    _forbidden(operands)
    # Scope is carried by the immutable task; objects retain exact actual identities.
    subjects = operands["owner_context"]["object_bindings"]
    expected = {row["binding"]["library_identity"]["permanent_object_id"] for row in prepared["slots"]}
    need({row.get("permanent_id") for row in subjects.values()} == expected, "CANONICAL_LCC_EXACT_CURRENT_OBJECT_SET_REQUIRED")
    schedule_gaps = []
    for slot in prepared["slots"]:
        schedule = slot["ENV_input"]["replacement_schedule"]
        ident = slot["binding"]["library_identity"]
        release = slot["binding"].get("release_binding", {})
        version_key = (release["physical_specification_key"] if release.get("schema_version") ==
            "mas-canonical-native-record-binding/1.1" else ident["option_version"])
        tokens = [key for key,row in subjects.items() if row.get("permanent_id") == ident["permanent_object_id"] and
            row.get("object_version") == version_key]
        need(len(tokens) == 1, "LCC_EXACT_CURRENT_OBJECT_VERSION_REQUIRED")
        token = tokens[0]
        if schedule.get("status") != "complete":
            need(not any(token in row["object_tokens"] for row in operands["shared_schedule"]["events"])
                and token not in operands["shared_schedule"]["terminal_batches"],
                "LCC_UNKNOWN_SCHEDULE_CANNOT_SUPPLY_EVENTS_OR_TERMINAL_COHORT:" + slot["slot_id"])
            schedule_gaps.append("LCC_SHARED_REPLACEMENT_SCHEDULE_UNAVAILABLE:" + slot["slot_id"])
            continue
        actual = [(float(row["event_year"]), row["removed_batches"].get(token), row["installed_batches"].get(token))
            for row in operands["shared_schedule"]["events"] if token in row["object_tokens"]]
        expected_schedule = [(float(row["year"]), row["retired_cohort_id"], row["replacement_cohort_id"]) for row in schedule["events"]]
        need(actual == expected_schedule and operands["shared_schedule"]["terminal_batches"].get(token) == schedule["final_cohort_id"],
             "LCC_SHARED_SCHEDULE_OR_TERMINAL_COHORT_CHANGED:" + slot["slot_id"])
    relative = operands["economic_profile"].get("schema_version") in RELATIVE_PROFILES
    def validate(value, schema):
        if relative:
            schema = {EVENT_SET: RELATIVE_EVENT_SET, PROFILE: operands["economic_profile"]["schema_version"]}.get(schema, schema)
        return validate_record(value, schema)
    if relative:
        validate_clock(operands["economic_profile"])
        validate_clock(operands["event_set"])
    from .canonical_preparation import ECO_ATTRIBUTION_VERSION
    own_scope = prepared.get("ECO_attribution_version") == ECO_ATTRIBUTION_VERSION
    scoped_gaps = [] if own_scope else _shared_scope_operands(prepared, operands)
    result = evaluate_lcc(**operands, record_validator=validate,
        time_resolver=relative_time if relative else None, source_price_reporting=True, component_own_scope=own_scope)
    if binding.get('removal_service_source_gaps'):
        result['removal_service_source_gaps'] = copy.deepcopy(binding['removal_service_source_gaps'])
    if scoped_gaps:
        result['resolved_scaffold_preparation_gaps'] = scoped_gaps
    result, same_scope_scaffold = (result, False) if own_scope else _join_single_wall_scaffold(result, prepared)
    if binding.get("maintenance") is not None and (own_scope or not (prepared.get('shared_building_work_packages') and
            not same_scope_scaffold and binding['maintenance'].get('derive_fixed_B0'))):
        binding = copy.deepcopy(binding)
        if same_scope_scaffold:
            binding['maintenance']['scope_object_tokens'] = sorted(set(binding['maintenance']['scope_object_tokens']) |
                {token for row in result['cashflows'] if row['category']=='scaffolding' for token in row['object_tokens']})
        from standard_sensitivity_r1.contracts import SensitivityRefusal
        try:
            result = _maintenance(result, binding["maintenance"])
        except SensitivityRefusal as error:
            result["cost_summary"]["total"]["missing_inputs"].append("LCC_FIXED_B0_MAINTENANCE_LOCAL_GAP:" + str(error))
    if own_scope:
        result['cost_attribution'] = {'schema_version': 'mas-eco-cost-attribution/1.0',
            'level': 'component', 'component_own_lifecycle': True, 'project_shared_included': False,
            'slot_lifecycle_allocation_required': False}
        result['shared_building_work_packages'] = copy.deepcopy(prepared.get('shared_building_work_packages', []))
        result['service_event_coverage'] = copy.deepcopy(binding.get('normalized_service_event_coverage',[]))
        result['service_event_coverage_missing'] = copy.deepcopy(binding.get('normalized_service_event_coverage_missing',[]))
        scaffold_row = next(row for row in result['cost_summary']['categories'] if row['category'] == 'scaffolding')
        scaffold_row.update(status='project_shared_separately', present_value=None, base_amount=None,
            nominal_amount=None, known_present_value_subtotal=None, missing_inputs=[], attribution_level='project',
            included_in_component_total=False)

        if not operands['shared_schedule']['events'] and not schedule_gaps:
            result.setdefault('phase_coverage', {})['Replacement'] = {'status':'not_required','reason_codes':[]}
    if schedule_gaps:
        result['phase_coverage'] = {**result.get('phase_coverage', {}), **{
            phase: {'status': 'unavailable', 'reason_codes': list(schedule_gaps)}
            for phase in ('Replacement', 'End_of_life')}}
        for category in result['cost_summary']['categories']:
            if (category['category'] in ('replacement_installation', 'scaffolding', 'demolition', 'disposal')
                    and operands['owner_context']['required_categories'].get(category['category'], {}).get('state') == 'required'):
                category['missing_inputs'] = list(dict.fromkeys([*category.get('missing_inputs', []), *schedule_gaps]))
                category.update(status='unavailable', present_value=None)
    for gap in [*binding.get("preparation_gaps", []), *schedule_gaps]:
        if own_scope and _project_only_gap(gap):continue
        if gap in result.get('resolved_scaffold_preparation_gaps', []):continue
        result["cost_summary"]["total"]["missing_inputs"].append(gap)
    # Empty event lines cannot prove expected service coverage merely by omission.
    missing = result["cost_summary"]["total"]["missing_inputs"]
    for event in operands["event_set"]["events"]:
        if not any(row["purpose"] == "main_lcc" for row in event["project_fields"]["services"]):
            missing.append("LCC_EXPECTED_EVENT_SERVICE_COVERAGE_UNBOUND:" + event["event_id"])
    need(set(CATEGORIES) == {row["category"] for row in result["cost_summary"]["categories"]}, "CANONICAL_LCC_SIX_CATEGORY_COVERAGE_REQUIRED")
    if missing:
        result["cost_summary"]["total"].update(status="unavailable", present_value=None)
    return result


def construction_result(prepared_slot):
    return evaluate_initial_cost(prepared_slot["ECO"])


def evaluate_component(prepared):
    """Execute on Analyze; original Store owns this outcome with ENV independently saved."""
    from .canonical_preparation import ECO_ATTRIBUTION_VERSION
    own_scope = prepared.get("ECO_attribution_version") == ECO_ATTRIBUTION_VERSION
    binding = prepared.get("lifecycle_cost_input")
    shared = prepared.get('shared_building_work_packages') or []
    if shared and binding:
        need(not any(set(line['operations']) & {'scaffold_setup', 'scaffold_rental', 'scaffold_dismantling'}
            for event in binding['operands']['event_set']['events'] for line in event['project_fields']['services']),
            'COMPONENT_TASK_MUST_REFERENCE_SHARED_BUILDING_SCAFFOLD_WITHOUT_WALL_CHARGE')
    construction = {row["slot_id"]: construction_result(row) for row in prepared["slots"]}
    if binding is not None:
        result = _checked_full(prepared, binding)
        result.update(META)
        result["binding_ref"] = binding["input_ref"]
        result["slot_attribution"] = copy.deepcopy(binding.get("slot_attribution", {}))
    else:
        flows = []
        gaps = ["LCC_REQUIRED_COST_INPUT_MISSING:" + name for name in CATEGORIES if name != "initial_installation"] + list(prepared.get("lifecycle_cost_gaps", []))
        for slot in prepared["slots"]:
            initial = construction[slot["slot_id"]]
            if initial["status"] != "available":
                gaps.extend("LCC_CONSTRUCTION_SLOT:" + slot["slot_id"] + ":" + reason for reason in initial["reason_codes"])
                continue
            flows.append({"cashflow_id": "canonical-construction:" + digest({"scope": prepared["scope"], "slot_id": slot["slot_id"], "line": initial}),
                "category": "initial_installation", "purpose": "main_lcc", "event_kind": "initial_installation", "event_year": "0",
                "slot_id": slot["slot_id"], "status": "calculated", "base_amount": initial["value_lexeme"],
                "nominal_amount": initial["value_lexeme"], "present_value": initial["value_lexeme"],
                "original_cost_line": initial["original_cost_line"], "missing_inputs": []})
        categories = [{"category": name, "status": "unavailable", "missing_inputs": [item for item in gaps if name in item],
            "present_value": None} for name in CATEGORIES]
        if own_scope:
            gaps=[gap for gap in gaps if not _project_only_gap(gap)]
            initial_row=next(row for row in categories if row['category']=='initial_installation')
            initial_gaps=[gap for gap in gaps if gap.startswith('LCC_CONSTRUCTION_SLOT:')]
            amount=_sum([row['present_value'] for row in flows])
            initial_row.update(status='unavailable' if initial_gaps else 'calculated',
                present_value=None if initial_gaps else amount,known_present_value_subtotal=amount,missing_inputs=initial_gaps)
            next(row for row in categories if row['category']=='scaffolding').update(status='project_shared_separately',
                missing_inputs=[],present_value=None,attribution_level='project',included_in_component_total=False)
        events = [{"event_id": "construction", "kind": "initial_installation", "cost": {"missing_inputs": [item for item in gaps if item.startswith("LCC_CONSTRUCTION_SLOT:")]}}]
        for slot in prepared["slots"]:
            for event in slot["ENV_input"]["replacement_schedule"].get("events") or []:
                events.append({"event_id": slot["slot_id"] + ":" + digest(event), "kind": "replacement",
                    "cost": {"missing_inputs": ["LCC_REPLACEMENT_SERVICE_USE_AND_BILLING_NOT_BOUND:" + slot["slot_id"]]}})
        events.extend({"event_id": kind, "kind": kind, "cost": {"missing_inputs": ["LCC_QUALIFIED_" + kind.upper() + "_INPUT_NOT_BOUND"]}} for kind in ("maintenance", "terminal"))
        result = {**META, "cashflows": flows, "cost_summary": {"categories": categories, "events": events,
            "total": {"status": "unavailable", "present_value": None, "missing_inputs": gaps}}, "slot_attribution": {},
            "primary_maintenance": None, "binding_ref": None}
    if own_scope:
        result['cost_attribution'] = {'schema_version':'mas-eco-cost-attribution/1.0',
            'level':'component','component_own_lifecycle':True,'project_shared_included':False,
            'slot_lifecycle_allocation_required':False}
        result['shared_building_work_packages'] = copy.deepcopy(shared)
    flows = result["cashflows"]
    if binding is not None and binding.get("scenario_assumptions"):
        result["scenario_assumptions"] = copy.deepcopy(binding["scenario_assumptions"])
    if binding is not None:
        # Independently qualified canonical initial services remain a construction
        # subtotal where a legacy-family project predicate is still unresolved.
        for slot in prepared["slots"]:
            initial = construction[slot["slot_id"]]
            supplied = any(row.get("category") == "initial_installation" and row.get("status") == "calculated" and
                slot["slot_id"] in row.get("object_tokens",[]) for row in flows)
            if initial["status"] == "available" and not supplied:
                flows.append({"cashflow_id":"canonical-construction:"+digest({"scope":prepared["scope"],"slot_id":slot["slot_id"],"line":initial}),
                    "category":"initial_installation","purpose":"main_lcc","event_kind":"initial_installation","event_year":"0",
                    "slot_id":slot["slot_id"],"object_tokens":[slot["slot_id"]],"status":"calculated",
                    "base_amount":initial["value_lexeme"],"nominal_amount":initial["value_lexeme"],"present_value":initial["value_lexeme"],
                    "original_cost_line":initial["original_cost_line"],"missing_inputs":[],
                    **({"project_accounting":copy.deepcopy(binding["project_accounting"])} if binding.get("project_accounting") else {})})
    if own_scope:
        for row in flows:row['attribution_level']='component'
    need(len({row["cashflow_id"] for row in flows}) == len(flows), "DUPLICATE_UNIQUE_CASHFLOW_REFUSED")
    total = result["cost_summary"]["total"]
    for gap in prepared.get("lifecycle_cost_preparation_gaps",[]):
        if own_scope and _project_only_gap(gap):continue
        if gap in result.get('resolved_scaffold_preparation_gaps', []):continue
        if gap not in total["missing_inputs"]:
            total["missing_inputs"].append(gap)
            total.update(status="unavailable",present_value=None)
    result.update(status="available" if total["status"] == "calculated" and not total["missing_inputs"] else "unknown",
        value_lexeme=total.get("present_value") if total["status"] == "calculated" and not total["missing_inputs"] else None,
        known_subtotal_lexeme=_sum([row["present_value"] for row in flows if row["purpose"] == "main_lcc" and row["status"] == "calculated" and row.get("present_value") is not None]),
        reason_codes=list(dict.fromkeys(total["missing_inputs"])), repair="excluded_by_scope_not_zero")
    slots = []
    for slot in prepared["slots"]:
        attributed = None if own_scope else result["slot_attribution"].get(slot["slot_id"])
        if attributed:
            need(attributed.get("coverage_status") == "complete_exact_attributed_lifecycle" and attributed.get("qualification_ref"),
                 "LCC_SHARED_COMPONENT_COST_CANNOT_BE_ALLOCATED_TO_SLOT")
            ids = attributed["cashflow_ids"]
            selected = [row for row in flows if row["cashflow_id"] in ids]
            need(len(ids) == len(set(ids)) == len(selected) and all(row.get("object_tokens") == [attributed["object_token"]] for row in selected),
                 "LCC_SLOT_ATTRIBUTION_REQUIRES_EXACT_EXCLUSIVE_PHYSICAL_CASHFLOWS")
            amount = _sum([row["present_value"] for row in selected]) if result["status"] == "available" else None
        else:
            amount = None
        initial = construction[slot["slot_id"]]
        slots.append({"slot_id": slot["slot_id"], "ECO": {**META, "status": "available" if amount is not None else "unknown",
            "value_lexeme": amount, "known_subtotal_lexeme": initial.get("value_lexeme"),
            "construction_contribution": initial, "reason_codes": [] if amount is not None else
            ["SLOT_LCC_NOT_APPLICABLE_INSTALLATION_SERVICE_ONLY"] if own_scope else ["EXACT_ATTRIBUTED_SIX_CATEGORY_SLOT_LIFECYCLE_COVERAGE_NOT_BOUND"],
            "lifecycle_coverage_key": digest(attributed) if attributed else None}})
    if shared and not own_scope and not result.get('component_scaffold_scope_binding'):
        result['shared_building_work_packages'] = copy.deepcopy(shared)
        reason = 'SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT'
        total = result['cost_summary']['total']
        total['missing_inputs'] = list(dict.fromkeys([*total.get('missing_inputs', []), reason]))
        total.update(status='unavailable', present_value=None)
        result['phase_coverage'] = {**result.get('phase_coverage', {}), **{
            phase: {'status': 'unavailable', 'reason_codes': list(dict.fromkeys([
                *result.get('phase_coverage', {}).get(phase, {}).get('reason_codes', []), reason]))}
            for phase in ('Construction', 'Replacement')}}
        for event in result['cost_summary'].get('events', []):
            if event.get('kind') in ('initial_installation', 'replacement'):
                cost = event['cost'];cost['missing_inputs'] = list(dict.fromkeys([*cost.get('missing_inputs', []), reason]))
                cost.update(status='unavailable', present_value=None)
        for category in result['cost_summary'].get('categories', []):
            if category.get('category') == 'scaffolding':
                category['missing_inputs'] = list(dict.fromkeys([*category.get('missing_inputs', []), reason]))
                category.update(status='unavailable', present_value=None)
        result.update(status='unknown', value_lexeme=None, reason_codes=total['missing_inputs'])
    return {"component": result, "slots": slots}
