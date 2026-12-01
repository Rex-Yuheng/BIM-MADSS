"""Read-only display projections over the original Owner's held publication."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json


DISPLAY_MAX_BYTES = 32 * 1024 * 1024
REPORT_MAX_BYTES = 16 * 1024 * 1024
DETAIL_MAX_BYTES = 32 * 1024 * 1024


def _ledger_summary(value):
    if not isinstance(value, dict):
        return value
    result = {k: v for k, v in value.items() if k not in ('cashflow_ids', 'result_refs', 'source_evidence')}
    if 'phases' in result:
        result['phases'] = {k: _ledger_summary(v) for k, v in result['phases'].items()}
    if 'categories' in result:
        result['categories'] = [_ledger_summary(v) for v in result['categories']]
    if 'combined_demolition_disposal' in result:
        result['combined_demolition_disposal'] = _ledger_summary(result['combined_demolition_disposal'])
    return result


def aggregate_display(row, ref, kind):
    """Keep aggregate values on screen and exact evidence behind the original detail route."""
    from .canonical_env_evaluator import canonical
    from .agents.result_presentation import with_result_organization
    row = with_result_organization(row)
    identity = row['group_id'] if kind == 'group' else 'building'
    exact = canonical({'schema_version': 'mas-assessment-aggregate-display-detail/1.0',
        'accepted_model_ref': ref, 'aggregate_kind': kind, 'aggregate_id': identity,
        'aggregate': row, 'read_starts_calculation': False})
    digest = sha256(exact).hexdigest()
    summary = {k: v for k, v in row.items() if k not in ('metrics', 'slots', 'lifecycle_eco', 'env_intensity_sum',
        'shared_work_package_contributions')}
    binding = summary.get('scope_binding')
    if kind == 'building' and isinstance(binding, dict) and 'component_snapshots' in binding:
        summary['scope_binding'] = {key: value for key, value in binding.items() if key != 'component_snapshots'}
    summary['metrics'] = _display_metrics(row)
    if 'slots' in row:
        summary['slots'] = [{**_fields(s, 'slot_id slot_instance_id display_name material_id thickness'),
                             **({'installation_service': _installation_summary(s['installation_service'])}
                                if s.get('installation_service') else {}),
                             'metrics': _display_metrics(s)} for s in row['slots']]
    if 'lifecycle_eco' in row:
        summary['lifecycle_eco'] = _ledger_summary(row['lifecycle_eco'])
    if 'env_intensity_sum' in row:
        summary['env_intensity_sum'] = {k: v for k, v in row['env_intensity_sum'].items()
            if k not in ('included_contributions', 'excluded_contributions', 'result_refs')}
    summary['detail_ref'] = {'sha256': digest, 'bytes': len(exact), 'aggregate_kind': kind,
        'aggregate_id': identity, 'endpoint': '/api/assessment/details/' + digest + '.json'}
    return summary, exact


def split_aggregate_details(view):
    view = dict(view)
    details = {}
    def split(row, kind):
        if row.get('detail_ref', {}).get('aggregate_kind') == kind:
            return row
        summary, exact = aggregate_display(row, view['accepted_model_ref'], kind)
        details[summary['detail_ref']['sha256']] = exact
        return summary
    if view.get('accepted_model_ref'):
        view['groups'] = [split(row, 'group') for row in view.get('groups', [])]
        if view.get('building'):
            view['building'] = split(view['building'], 'building')
    return view, details


def _fields(value, names):
    return {key: value[key] for key in names.split() if key in value}


def _thickness_check(dimension):
    """Display-only: the material's registered thickness rule against the Revit layer width."""
    return {key: dimension.get(key) for key in ('status', 'registered_source_thickness', 'actual_native_width',
                                                 'comparison_kind') if key in dimension}


def _installation_summary(value):
    return {key: val for key, val in value.items() if key not in ('reference_area', 'source_refs', 'result_refs')}


def _display_metrics(row):
    metrics = {}
    for domain, metric in row.get('metrics', {}).items():
        item = _fields(metric, 'status value_lexeme display_value unit display_unit reason_codes total intensity known_subtotal '
                       'module_D module_coverage module_totals module_D_reported bounded_recipe cost_scope study_period_years value_basis')
        if type(item.get('module_D')) is dict:
            item['module_D'] = _fields(item['module_D'], 'status value value_lexeme display_value unit display_unit '
                'value_basis declared_reference_flow included_in_cumulative reason reason_codes')
        # The compact row already carries these exact reasons. Preserve the
        # full nested evidence in the component detail, not in every number.
        reasons = set(item.get('reason_codes') or [])
        for name in ('total', 'intensity', 'known_subtotal'):
            value = item.get(name)
            if (type(value) is dict and value.get('reason_codes')
                    and set(value['reason_codes']).issubset(reasons)):
                item[name] = deepcopy(value)
                item[name].pop('reason_codes')
        if type(metric.get('range')) is dict:
            bounds = metric['range']
            item['range'] = _fields(bounds, 'status color marker position_status lower_lexeme upper_lexeme '
                                     'lower_display upper_display reason_codes range_kind coverage_status uuid_count use_count')
            reasons = bounds.get('reason_codes')
            if domain == 'ENV' and bounds.get('status') == 'available' and type(reasons) is list:
                # Per-UUID exclusions remain in the exact detail.
                item['range']['reason_codes'] = [reason for reason in reasons if not (
                    type(reason) is str and reason.startswith('REFERENCE_UUID_NATIVE_ENV_FACTS_UNAVAILABLE:'))]
        metrics[domain] = item
    return metrics


def component_display(row, ref, roles, outcomes):
    from .canonical_projection import canonical
    from .agents.result_presentation import with_result_organization
    from .execution_summary import component_execution, glazing_identity_conflict
    row = {**row, 'execution_summary': component_execution(row)}
    if (row['execution_summary']['has_saved_assessment'] and
            row.get('assessment_scope') == 'observed_model_object_not_scientifically_prepared'):
        row['assessment_scope'] = 'saved_component_assessment_with_explicit_coverage'
    conflict = glazing_identity_conflict(row)
    if conflict:
        row['input_conflicts'] = [conflict]
    row = with_result_organization(row)
    uid = row['instance_id']
    exact = canonical({'schema_version': 'mas-assessment-component-display-detail/1.0',
        'accepted_model_ref': ref, 'instance_id': uid, 'component': row,
        'saved_role_publications': roles, 'workflow_outcomes': outcomes,
        'read_starts_calculation': False})
    digest = sha256(exact).hexdigest()
    summary = _fields(row, 'instance_id component_id display_name display_group display_ordinal native_category_display_name '
                      'identity_binding native_category material_bindings '
                      'assessment_scope model_binding reason_codes context_binding display_state geometry assessment_capability not_applicable_slot_ids '
                      'group_id saved_result saved_domain_results preparation_ref scientific_reuse actions execution_summary input_conflicts')
    summary['metrics'] = _display_metrics(row)
    summary['result_organization'] = {'soc_coverage': row['result_organization']['soc_coverage']}
    area = row.get('component_reference_area') or {}
    if ref and (area.get('binding_ref') or {}).get('accepted_model_ref') == ref:
        summary['component_reference_area'] = _fields(area, 'basis unit value_lexeme component_instance_id')
    from .result_coverage import cost_coverage
    summary['cost_coverage'] = cost_coverage(row.get('lifecycle_eco'))
    joint = (row.get('lifecycle_eco') or {}).get('combined_demolition_disposal') or {}
    if joint.get('known_present_value_subtotal') is not None:
        # Demolition + disposal of this component (joint pricing, present value), for the per-line display.
        summary['removal_known_subtotal'] = {'value_lexeme': joint['known_present_value_subtotal'],
                                             'status': joint.get('display_status') or joint.get('status')}
    summary['slots'] = [{**_fields(slot, 'slot_id slot_instance_id display_name material_id captured_material_record_ref '
                                'option_identity binding_status display_state thickness'), 'metrics': _display_metrics(slot),
                         **({'thickness_check': _thickness_check(slot['dimension_comparison'])}
                            if type(slot.get('dimension_comparison')) is dict else {})}
                        for slot in row['slots']]
    observed = row.get('native_observation') or {}
    operation = (((observed.get('window_glazing_scope') or {}).get('declaration_ref') or {}).get('operation'))
    if isinstance(operation, dict) and operation.get('value') in ('fixed', 'operable'):
        # Fixed and operable panes are priced with different removal positions (06.030 / 06.010).
        summary['glazing_operation'] = {'value': operation['value'], 'value_origin': operation.get('value_origin')}
    if observed:
        validation = _fields(observed, 'wall_type native_type')
        validation['slot_bindings'] = [_fields(item, 'material') for item in observed.get('slot_bindings', [])]
        validation['compound_structure'] = {'layers': [_fields(item, 'material')
            for item in (observed.get('compound_structure') or {}).get('layers', [])]}
        if 'material_quantities' in observed:
            materials = {}
            for item in observed['material_quantities']:
                material = item.get('material')
                if material is not None:
                    identity = _fields(material, 'unique_id version_guid')
                    materials[(identity.get('unique_id'), identity.get('version_guid'))] = {'material': identity}
            validation['material_quantities'] = list(materials.values())
        summary['native_validation'] = validation
    summary['detail_ref'] = {'sha256': digest, 'bytes': len(exact), 'instance_id': uid,
                             'endpoint': '/api/assessment/details/' + digest + '.json'}
    return summary, exact


def split_display_header(view):
    view = dict(view)
    roles, outcomes = defaultdict(list), defaultdict(list)
    role_index = []
    for row in view.get('saved_role_publications', []):
        roles[row['instance_id']].append(row)
        role_index.append(_fields(row, 'instance_id accepted_model_ref scientific_input_ref'))
    analysis = view.get('model_analysis')
    if analysis and 'workflow_outcomes' in analysis:
        rows = []
        for row in analysis['workflow_outcomes']:
            if 'agent_run' in row:
                outcomes[row['instance_id']].append(row)
                row = {key: value for key, value in row.items() if key != 'agent_run'}
                row['agent_run_detail_separate'] = True
            rows.append(row)
        view['model_analysis'] = {**analysis, 'workflow_outcomes': rows}
    if role_index:
        view['saved_role_publications'] = role_index
    view['publication_read'] = {**view['publication_read'], 'component_details_separate': True}
    return view, roles, outcomes


def display_publication(raw):
    """Keep the original view and expose heavy, exact current-object details separately."""
    from .canonical_projection import canonical
    view = json.loads(raw)
    model = view.get('current_model') or {}
    ref = view.get('accepted_model_ref')
    if model.get('status') != 'accepted' or not ref or ref != model.get('ref'):
        return raw, {}
    view, roles, outcomes = split_display_header(view)
    view, aggregate_details = split_aggregate_details(view)
    summaries, details = [], {}
    details.update(aggregate_details)
    for row in view['component_instances']:
        uid = row['instance_id']
        summary, exact = component_display(row, ref, roles[uid], outcomes[uid])
        details[summary['detail_ref']['sha256']] = exact
        summaries.append(summary)
    view['component_instances'] = summaries
    return canonical(view), details


def read_assessment(*, catalogue_provider, since=None, compact=False, report=False):
    from application_endpoints_r1 import current_owner_endpoint
    from production_owner_bridge_r1.owner_port import _get
    from production_owner_bridge_r1.core import Refusal, document, need
    status, raw = _get(current_owner_endpoint()["base_url"] + "/assessment/display.json"
                       + ("?since=" + since + ("&compact=1" if compact else "") if since is not None else "?report=1" if report else ""))
    view = document(raw)
    if status == 503 and view.get('detail') in ('UNIFIED_ASSESSMENT_RESPONSE_LIMIT', 'CURRENT_ASSESSMENT_DISPLAY_CHANGED'):
        raise Refusal(view['detail'])
    catalogue = catalogue_provider()["selected_ref"]
    if view.get("schema_version") == "mas-assessment-view-delta/1.0":
        ref = view.get("accepted_model_ref") or {}
        if view.get('unchanged') is True:
            need(since == view.get('from_publication_version') == view.get('publication_version')
                 and ref.get('scope', {}).get('catalogue_ref') == catalogue
                 and view.get('read_starts_calculation') is False and view.get('component_instances') == [],
                 'EXACT_COMPACT_ORIGINAL_ASSESSMENT_DELTA_REQUIRED')
            return view
        summary = view.get("summary") or {}
        removed = view.get("removed_summary_keys", [])
        need(since is not None and since == view.get("from_publication_version")
             and ref == summary.get("accepted_model_ref")
             and ref.get("scope", {}).get("catalogue_ref") == catalogue
             and summary.get("read_starts_calculation") is False
             and summary.get("publication_read", {}).get("publication_version") == view.get("publication_version")
             and ("removed_summary_keys" not in view or (compact and type(removed) is list
                  and all(type(key) is str and key not in summary and key not in ("catalogue", "component_instances")
                          for key in removed))),
             "EXACT_COMPACT_ORIGINAL_ASSESSMENT_DELTA_REQUIRED")
    else:
        need(view.get("schema_version") == "mas-assessment-view/1.0" and view.get("read_starts_calculation") is False and
            (view.get("catalogue") or {}).get("selected_ref") == catalogue,
            "EXACT_COMPACT_ORIGINAL_ASSESSMENT_PUBLICATION_REQUIRED")
    return view
