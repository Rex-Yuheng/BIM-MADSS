"""One presentation of the original canonical preparation/sealed result."""
from .canonical_source_fields import source_field_references
import copy
import hashlib
from decimal import Decimal, ROUND_HALF_UP, localcontext
from fractions import Fraction

from .canonical_env_evaluator import canonical, digest
from .canonical_lcc_contracts import CATEGORIES
from .canonical_lcc_kernel import JOINT, SCAFFOLD_REQUIRED
from .owner_snapshot import _area
from .unified_assessment import PHASES, _metric, _aggregate, _amount as presentation_amount, _lifecycle as _original_lifecycle, building_env_intensity_sum, slot_display_name, display_catalogue

# Autodesk.Revit.DB.BuiltInCategory.OST_Rooms in legacy accepted observations.
NATIVE_ROOMS_CATEGORY_ID = -2000160


def _saved_service_gap_details(prepared, ledger):
    """Explain retained preparation gaps; never amend saved amounts or coverage."""
    family=(prepared or {}).get('lifecycle_cost_input') or {}
    services=family.get('operands',{}).get('resolved_services',{})
    details={}
    for reason in (ledger or {}).get('cost_summary',{}).get('total',{}).get('missing_inputs',[]):
        prefix='LCC_RULE_EXACT_OWNER_EVENT_BINDING_REQUIRED:'
        if not reason.startswith(prefix):continue
        for token,service in services.items():
            if not reason.startswith(prefix+token+':'):continue
            slot=reason[len(prefix+token+':'):]
            rows=[row for row in (ledger or {}).get('service_event_coverage_missing',[])
                if row.get('rule_ref')==service.get('companion_rule_ref')
                and row.get('object_tokens')==[slot] and row.get('reason_codes')]
            if len(rows)==1:
                row=rows[0]
                details[reason]={'event_id':row['event_id'],'event_kind':row['event_kind'],
                    'slot_id':slot,'rule_ref':copy.deepcopy(row['rule_ref']),
                    'reason_codes':copy.deepcopy(row['reason_codes'])}
    return details


def _project_module_D(d):
    """Present the owning event total or the declared source reference separately."""
    if d.get('status') == 'available':
        return {**presentation_amount(repr(d['value']), 'kgCO2eq', 'ENV'),
                'value_basis':'qualified_event_total','included_in_cumulative':False}
    reference = d.get('source_D_reference')
    if reference is not None:
        return {**copy.deepcopy(reference), **presentation_amount(reference['source_value_lexeme'],reference['unit'],'ENV'),
                'value_basis':'source_native_factor_not_event_total',
                'reason_codes':[d.get('reason') or 'D_EVENT_APPLICABILITY_UNRESOLVED']}
    raw = d.get('raw_selected_factor') or {}
    if raw.get('fixed_recipe'):
        return {key:d[key] for key in ('status','value','unit','reason','included_in_cumulative')}
    if raw.get('status') == 'available':
        # Retained single-source projections predate the explicit documentary field.
        return {**presentation_amount(repr(raw['value']), raw['raw_unit'], 'ENV'),
                'value_basis':'source_native_factor_not_event_total','included_in_cumulative':False,
                'declared_reference_flow':copy.deepcopy(raw.get('declared_reference_flow')),
                'reason_codes':[d.get('reason') or 'D_EVENT_APPLICABILITY_UNRESOLVED'],'source_ref':copy.deepcopy(raw['source_ref'])}
    return copy.deepcopy(d)


def _bounded_recipe_display(env):
    """Project limits from the sealed ENV input already located by result_refs."""
    factors = (env.get('input_object') or {}).get('factors') or {}
    recipe = (factors.get('A1-A3') or {}).get('fixed_recipe') or {}
    method = recipe.get('bounded_method_context') or {}
    terminal = recipe.get('terminal_declaration') or {}
    if (method.get('classification') == 'bounded_early_design_recipe'
            and method.get('common_method_proven') is False
            and terminal.get('source_proven_handover') is False
            and env.get('selected_C_modules') == ['C3']):
        return {'common_method_proven':False, 'source_proven_handover':False, 'selected_C_modules':['C3']}
    return None


def _lifecycle(instance, qualification):
    """Project the new declared attribution without changing the original cashflows."""
    view = _original_lifecycle(instance, qualification)
    value = instance.get('qualified_cashflow_result') or {}
    attribution = value.get('cost_attribution')
    if not attribution or not view.get('result_ref'):return view
    view['cost_attribution'] = copy.deepcopy(attribution)
    view['cost_scope'] = value['cost_scope']
    flows = [row for row in value['cashflows'] if row['purpose']=='main_lcc']
    view['cashflow_ids'] = [row['cashflow_id'] for row in flows]
    view['service_event_coverage']=copy.deepcopy(value.get('service_event_coverage',[]))
    view['service_event_coverage_missing']=copy.deepcopy(value.get('service_event_coverage_missing',[]))
    details=instance.get('service_gap_details') or {}
    if details:
        view['saved_gap_explanations']=copy.deepcopy(details)
        targets=[view,*view['categories'],*view['phases'].values()]
        if view.get('combined_demolition_disposal'):targets.append(view['combined_demolition_disposal'])
        for target in targets:
            for key in ('reason_codes','missing_inputs'):
                reasons=target.get(key)
                if not isinstance(reasons,list) or not any(reason in details for reason in reasons):continue
                target['original_'+key]=copy.deepcopy(reasons)
                target[key]=list(dict.fromkeys(code for reason in reasons for code in
                    ([item+':'+details[reason]['event_kind']+':'+details[reason]['slot_id']
                        for item in details[reason]['reason_codes']] if reason in details else [reason])))
    for category in view['categories']:
        state = category['status']
        if state in ('not_required','not_applicable','project_shared_separately','inseparable_joint_charge','included_in_installation') and not category.get('missing_inputs'):
            category['display_status'] = state
            category['display_value'] = {'not_required':'Not required','not_applicable':'Not applicable',
                'project_shared_separately':'Project shared service', 'inseparable_joint_charge':'Included in joint demolition/disposal',
                'included_in_installation':'Included in installation'}[state]
    for name, phase in view['phases'].items():
        coverage = value.get('phase_coverage',{}).get(name,{})
        if coverage.get('status')=='not_required':
            phase.update(status='not_required',value_lexeme=None,display_value='Not required',reason_codes=[])
        elif name=='Maintenance' and (value.get('primary_maintenance') or {}).get('included_in_main_lcc') and coverage.get('status')!='unavailable':
            selected=[row for row in flows if row.get('event_kind')=='maintenance']
            if selected and all(row['status']=='calculated' and row.get('present_value') is not None for row in selected):
                phase.update(status='available',value_lexeme=phase['known_subtotal_lexeme'],
                    display_value=phase['known_subtotal_display'],reason_codes=[])
    joint=view.get('combined_demolition_disposal')
    if joint is not None:
        available=joint.get('status')=='calculated' and not joint.get('missing_inputs')
        joint.update(display_status='available' if available else 'not_required' if not joint.get('joint_cashflow_ids') and joint.get('status')=='not_applicable' else 'unknown',
            display_value=presentation_amount(joint.get('present_value') if available else None,'EUR','ECO')['display_value'])
    if attribution['level']=='project':
        total=value['cost_summary']['total']
        complete=total.get('status')=='calculated' and total.get('present_value') is not None and not total.get('missing_inputs')
        view.update(status='available' if complete else 'unknown',value_lexeme=total.get('present_value') if complete else None,
            full_building_LCC_claimed=False)
    return view


def _amount(value, reasons=(), refs=(), context=None):
    return {"actual_status": "available" if value is not None else "unknown", "actual_lexeme": value,
        "range_status": "unknown", "reason_codes": list(reasons), "result_refs": list(refs),
        "context_binding": context, "color": "#808080"}


def _installation_service(slot, eco, area, result_refs):
    """Display source facts and the original initial charge; never calculate a charge."""
    from .canonical_preparation import need
    from .unified_assessment import _divide
    prepared = slot.get('ECO') or {}
    initial = (eco or {}).get('construction_contribution') or {}
    cost = prepared.get('cost_input') or {}
    source = cost.get('source') or {}
    permission = prepared.get('permitted_service_use') or {}
    line = initial.get('original_cost_line') or {}
    reasons = list(initial.get('reason_codes') or prepared.get('reason_codes') or [])
    qualified = permission.get('ECO') is True and bool(source)
    if line:
        need(qualified and line.get('event_year') == 0 and line.get('operation') == 'initial_installation'
            and line.get('service_line_id') == cost['service']['service_line_id'],
            'SLOT_INSTALLATION_SERVICE_EXACT_INITIAL_CHARGE_REQUIRED')
    price = line.get('price', {}).get('value_lexeme') if line else source.get('price_lexeme') if qualified else None
    unit = line.get('price', {}).get('unit') if line else ('EUR/' + source['native_unit']) if qualified else None
    quantity = line.get('billed_native_quantity') if line else (
        {'value_lexeme': cost['billing_quantity_lexeme'], 'unit': source['native_unit']} if qualified else {})
    amount = initial.get('value_lexeme') if initial.get('status') == 'available' and line else None
    if slot.get('dimension_comparison', {}).get('status') == 'mismatch':
        amount = None
        reasons.append('MATERIAL_REGISTERED_DIMENSION_MISMATCH')
    if amount is None and not reasons:
        reasons.append('ORIGINAL_INITIAL_INSTALLATION_CHARGE_NOT_AVAILABLE')
    intensity = _divide(amount, area['value_lexeme']) if amount is not None and area else None
    refs = copy.deepcopy(line.get('source_refs') or source.get('source_refs') or [])
    return {'schema_version': 'mas-slot-installation-service-view/1.0', 'attribution_level': 'material_slot',
        'event_kind': 'initial_installation', 'status': 'available' if amount is not None else 'partial' if price is not None else 'unknown',
        'cost_scope': 'initial_installed_service_only', 'full_lifecycle_cost_claimed': False,
        'net_unit_price': presentation_amount(price, unit, 'ECO', [] if price is not None else reasons),
        'billing_quantity': presentation_amount(quantity.get('value_lexeme'), quantity.get('unit'), 'ECO',
            [] if quantity.get('value_lexeme') is not None else reasons),
        'initial_amount': presentation_amount(amount, 'EUR', 'ECO', reasons if amount is None else []),
        'initial_intensity': presentation_amount(intensity, 'EUR/m2 BE', 'ECO',
            ['FORMAL_COMPONENT_REFERENCE_AREA_UNAVAILABLE'] if area is None else reasons if amount is None else []),
        'reference_area': copy.deepcopy(area), 'reason_codes': list(dict.fromkeys(reasons)),
        'source_refs': refs, 'result_refs': copy.deepcopy(result_refs) if amount is not None else [],
        'source_position': line.get('source_position', source.get('source_position')),
        'included_service_scope': copy.deepcopy(line.get('source_service_scope') or source.get('service_scope') or
            {key: source.get(key) for key in ('included_scopes', 'excluded_scopes', 'unknown_scopes')}),
        'net_basis': 'net' if qualified else None, 'amount_field': source.get('source_amount_field','Mittel') if qualified else None,
        **({'research_estimate':copy.deepcopy(source['reference_recipe_estimate'])} if source.get('reference_recipe_estimate') else {})}


def _coverage_cell(entries):
    states = {entry['status'] for entry in entries}
    status = next((state for state in ('unknown', 'available', 'included', 'shared', 'not_required', 'not_applicable')
        if state in states), 'unknown')
    reasons = list(dict.fromkeys(code for entry in entries for code in entry.get('reason_codes', [])))
    return {'status': status, 'reason_codes': reasons or (['LCC_SLOT_COVERAGE_NOT_BOUND'] if not entries else []),
        'entries': entries}


def _slot_lifecycle_coverage(prepared, slots, ledger, ledger_ref):
    """Use the sealed charges and their coverage, with the frozen schedule as the event denominator."""
    frozen = {slot['slot_id']:slot for slot in prepared['slots']}
    family = prepared.get('lifecycle_cost_input') or {}
    operands = family.get('operands') or {}
    requirements = operands.get('owner_context', {}).get('required_categories', {})
    main = [(index, row) for index, row in enumerate((ledger or {}).get('cashflows', []))
        if row['purpose'] == 'main_lcc'] if ledger_ref else []
    own = (ledger or {}).get('cost_attribution', {}).get('level') == 'component'
    summary = (ledger or {}).get('cost_summary') or {}
    component = prepared['scope']['component_instance_id']
    bindings = {slot['slot_id']:{'component_instance_id':component, 'slot_id':slot['slot_id'],
        'slot_instance_id':slot['slot_instance_id']} for slot in slots}
    schedules = {key:slot['ENV_input']['replacement_schedule'] for key, slot in frozen.items()}
    events = {event['event_id']:event for event in operands.get('event_set', {}).get('events', [])}
    local_events = {}
    for event_id, event in events.items():
        owner = event.get('owner_binding') or {}
        fields = event['project_fields']
        if owner.get('event_year') is not None:
            for token in fields['object_tokens']:
                local_events.setdefault((fields['kind'], Decimal(str(owner['event_year'])), token), []).append(event_id)
    event_costs = {event['event_id']:event.get('cost') or {} for event in summary.get('events', [])}
    missed = {}
    for item in (ledger or {}).get('service_event_coverage_missing', []):
        for token in item['object_tokens']:
            missed.setdefault((item['event_id'], token), []).extend(item.get('reason_codes', []))
    outgoing = {(row['event_id'], row['service_id'], row['service_version'], frozenset(row['covered_slots'])):row['outgoing_batch_ids']
        for row in (ledger or {}).get('service_event_coverage', [])}
    primary = (ledger or {}).get('primary_maintenance') or {}
    cells = primary.get('fixed_base', {}).get('cells', [])
    direct = {key:[] for key in frozen}
    for index, row in main:
        kind, category = row.get('event_kind'), row.get('category')
        if kind not in PHASES.values() or category not in (*CATEGORIES, JOINT) or category == 'scaffolding':
            continue
        atoms = row.get('coverage') or []
        tokens = {atom['object_token'] for atom in atoms if atom.get('object_token') in bindings} if own else set()
        if not tokens and kind == 'initial_installation' and row.get('original_cost_line') and row.get('slot_id') in bindings:
            tokens = {row['slot_id']}
        if not tokens or row.get('event_year') is None:
            continue
        categories = ['demolition', 'disposal'] if category == JOINT else [category]
        batches = outgoing.get((row.get('event_id'), row.get('service_id'), row.get('service_version'), frozenset(tokens)), {})
        if kind in ('replacement', 'terminal') and not batches:
            owner_event = events.get(row.get('event_id'), {}).get('owner_binding') or {}
            batches = owner_event.get('terminal_batch_bindings') or {}
            if kind == 'replacement':
                schedule_event = owner_event.get('shared_schedule_event_id')
                batches = next((event['removed_batches'] for event in operands.get('shared_schedule', {}).get('events', [])
                    if event['event_id'] == schedule_event), {})
        complete = row['status'] == 'calculated' and row.get('present_value') is not None and not row.get('missing_inputs')
        if kind in ('replacement', 'terminal') and category in (JOINT, 'demolition', 'disposal'):
            year = Decimal(str(row['event_year']))
            expected = {key:schedules[key].get('final_cohort_id') if kind == 'terminal' else next(
                (event['retired_cohort_id'] for event in schedules[key].get('events') or []
                    if Decimal(str(event['year'])) == year), None) for key in tokens}
            complete = complete and all(batch and batches.get(key) == batch for key, batch in expected.items())
        status = ('included' if category == JOINT else 'shared' if len(tokens) > 1 else 'available') if complete else 'unknown'
        covered = [{**bindings[token], **({'outgoing_batch_id':batches[token]} if token in batches else {})}
            for token in bindings if token in tokens]
        initial = row.get('original_cost_line') or {}
        detail = {'status':status, 'categories':categories, 'event_kind':kind, 'event_year':row['event_year'],
            'event_id':row.get('event_id'), 'cashflow_id':row['cashflow_id'], 'owner_level':'component',
            'coverage_refs':covered, 'result_ref':{**ledger_ref, 'json_pointer':
                ledger_ref.get('json_pointer', '/facts/lifecycle_eco') + '/cashflows/' + str(index)},
            'service_id':row.get('service_id', initial.get('service_line_id')), 'service_version':row.get('service_version'),
            'use_id':row.get('use_id'), 'use_version':row.get('use_version'),
            'operations':copy.deepcopy(row.get('operations') or ([initial['operation']] if initial.get('operation') else [])),
            'source_position':row.get('source_position', initial.get('source_position')),
            'billing_quantity':copy.deepcopy(row.get('billed_native_quantity') or initial.get('billed_native_quantity')),
            'source_refs':copy.deepcopy(row.get('source_refs') or initial.get('source_refs') or []),
            'reason_codes':copy.deepcopy(row.get('missing_inputs') or ([] if complete else ['LCC_EXACT_SLOT_SERVICE_COVERAGE_NOT_BOUND']))}
        if status == 'available':
            detail['present_value'] = presentation_amount(row['present_value'], 'EUR', 'ECO')
        for token in tokens:
            direct[token].append((detail, [atom for atom in atoms if atom.get('object_token') == token]))

    for slot in slots:
        token = slot['slot_id']
        schedule = schedules[token]
        mismatch = slot.get('dimension_comparison', {}).get('status') == 'mismatch'
        basis = {key:schedule[key] for key in ('schedule_id', 'schedule_sha256', 'source_ref') if key in schedule}
        schedule_known = (not mismatch and schedule.get('status') == 'complete' and bool(basis.get('schedule_sha256'))
            and bool(basis.get('source_ref')) and isinstance(schedule.get('events'), list) and bool(schedule.get('final_cohort_id')))
        entries = []
        claims = {}
        for entry, atoms in direct[token] if not mismatch else []:
            entries.append(entry)
            if entry['status'] == 'unknown':
                continue
            kind, year = entry['event_kind'], Decimal(str(entry['event_year']))
            for category in entry['categories']:
                key = (kind, year, category)
                operation = 'installation' if category in ('initial_installation', 'replacement_installation') else category
                covered = claims.setdefault(key, {})
                for atom in atoms:
                    if operation in atom['operations']:
                        scope_id = atom['scope_id']
                        covered[scope_id] = covered.get(scope_id, Fraction(0)) + Fraction(atom['fraction'])
                if not atoms and kind == 'initial_installation':
                    covered['original_slot_installation'] = Fraction(1)

        def gap(kind, category, code, *, year=None, batch=None, status='unknown', sources=()):
            entry = {'status':status, 'categories':[category], 'event_kind':kind, 'event_year':year,
                'owner_level':'project' if category == 'scaffolding' else 'component',
                'coverage_refs':[{**bindings[token], **({'outgoing_batch_id':batch} if batch else {})}],
                'reason_codes':list(code), 'source_refs':copy.deepcopy(list(sources))}
            entries.append(entry)
            return entry

        def require(kind, year, category, *, batch=None):
            requirement = requirements.get(category, {})
            key = kind, Decimal(str(year)), category
            covered = claims.get(key) or {}
            if covered and all(value == 1 for value in covered.values()) and not mismatch:
                return
            if requirement.get('state') == 'not_required' and requirement.get('source_refs') and not covered:
                gap(kind, category, [], year=year, batch=batch, status='not_required', sources=requirement['source_refs'])
                return
            reasons = []
            for event_id in local_events.get((kind, key[1], token), []):
                operation = 'installation' if category.endswith('installation') else category
                reasons.extend(code for code in event_costs.get(event_id, {}).get('missing_inputs', [])
                    if code == 'LCC_INCOMPLETE_EVENT_OPERATION_COVERAGE:' + operation + ':' + token)
                if category in ('demolition', 'disposal'):
                    reasons.extend(missed.get((event_id, token), []))
            if category == 'replacement_installation':
                reasons.extend(request['reason_code'] for request in family.get('replacement_installation_requests', [])
                    if request['slot_id'] == token and any(Decimal(str(event['year'])) == key[1]
                        for event in request['replacement_events']))
            if mismatch:
                reasons.append('MATERIAL_REGISTERED_DIMENSION_MISMATCH')
            if kind == 'initial_installation':
                reasons.extend(slot['installation_service'].get('reason_codes', []))
            gap(kind, category, reasons or ['LCC_SLOT_EXPECTED_SERVICE_COVERAGE_NOT_BOUND'], year=year, batch=batch)

        require('initial_installation', '0', 'initial_installation')
        if schedule_known:
            if not schedule['events']:
                item = gap('replacement', 'replacement_installation', [], status='not_required', sources=[basis])
                item['present_value'] = presentation_amount('0', 'EUR', 'ECO')
            for event in schedule['events']:
                year = str(event['year'])
                require('replacement', year, 'replacement_installation')
                for category in ('demolition', 'disposal'):
                    require('replacement', year, category, batch=event['retired_cohort_id'])
            for category in ('demolition', 'disposal'):
                require('terminal', '50', category, batch=schedule['final_cohort_id'])
        else:
            reason = 'MATERIAL_REGISTERED_DIMENSION_MISMATCH' if mismatch else 'LCC_SLOT_QUALIFIED_REPLACEMENT_SCHEDULE_NOT_BOUND'
            gap('replacement', 'replacement_installation', [reason])
            for kind in ('replacement', 'terminal'):
                for category in ('demolition', 'disposal'):
                    gap(kind, category, [reason])

        maintenance = next((row for row in summary.get('categories', []) if row['category'] == 'maintenance'), {})
        initial_ids = {entry['cashflow_id'] for entry in entries if entry.get('categories') == ['initial_installation']
            and entry.get('cashflow_id') and entry['status'] in ('available', 'shared')}
        fixed_refs = [index for index, cell in enumerate(cells) if initial_ids.intersection(cell['original_cashflow_ids'])]
        maintenance_complete = (not mismatch and maintenance.get('status') == 'calculated'
            and maintenance.get('present_value') is not None and not maintenance.get('missing_inputs'))
        if maintenance_complete and primary.get('included_in_main_lcc') and fixed_refs:
            item = gap('maintenance', 'maintenance', [], status='shared')
            item['result_ref'] = copy.deepcopy(ledger_ref)
            item['basis_pointers'] = ['/primary_maintenance/fixed_base/cells/' + str(index) for index in fixed_refs]
        else:
            maintenance_years = sorted(year for kind, year, slot_id in local_events
                if kind == 'maintenance' and slot_id == token)
            if maintenance_years:
                for year in maintenance_years:
                    require('maintenance', str(year), 'maintenance')
            else:
                requirement = requirements.get('maintenance', {})
                excluded = requirement.get('state') == 'not_required' and requirement.get('source_refs')
                gap('maintenance', 'maintenance', [] if excluded else (
                    maintenance.get('missing_inputs') or ['LCC_SLOT_MAINTENANCE_COVERAGE_NOT_BOUND']),
                    status='not_required' if excluded else 'unknown', sources=requirement.get('source_refs', []))

        outside = prepared.get('building_scaffold_scope_status') == 'component_outside_confirmed_facade_scope'
        gap('initial_installation', 'scaffolding', [] if outside else ['LCC_BUILDING_SCAFFOLD_COVERAGE_NOT_BOUND'],
            status='not_applicable' if outside else 'unknown')
        categories = [{'category':category, **_coverage_cell([entry for entry in entries if category in entry['categories']])}
            for category in CATEGORIES]
        phases = {name:_coverage_cell([entry for entry in entries if entry['event_kind'] == kind
            and entry['categories'] != ['scaffolding']]) for name, kind in PHASES.items()}
        available = sum(cell['status'] != 'unknown' for cell in phases.values())
        slot['lifecycle_eco_coverage'] = {'schema_version':'mas-slot-lifecycle-eco-coverage/1.0',
            'status':'available' if available == len(phases) else 'partial' if available or any(
                entry['status'] in ('available', 'shared', 'included', 'not_required') for entry in entries) else 'unknown',
            'categories':categories, 'phases':phases, 'schedule_ref':basis if schedule_known else None,
            'full_lifecycle_cost_claimed':False}


def _thickness(native_width):
    """Display the qualified metre quantity in mm without changing that input."""
    if native_width is None:
        return {'status':'unknown','value_lexeme':None,'unit':None,
            'reason_codes':['ACTUAL_NATIVE_THICKNESS_NOT_AVAILABLE']}
    value = Decimal(native_width["lexeme"])
    with localcontext() as context:
        context.prec = max(40, len(value.as_tuple().digits) + abs(value.as_tuple().exponent) + 8)
        millimetres = (value * Decimal(1000)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"value_lexeme": native_width["lexeme"], "unit": native_width["unit"],
        "display_value": native_width["lexeme"],
        "display_value_mm": "0.00" if millimetres == 0 else format(millimetres, ".2f"), "display_unit": "mm"}


def _reference_display_facts(reference_ranges):
    return reference_ranges.get('projection_facts', reference_ranges['result']['facts'])


def _reference_coverage_summary(slots, reference_rows):
    from .environment_reference_ranges import reference_coverage, REFERENCE_SOURCE_PRECISION_POLICY
    rows = [{'slot_id':slot['slot_id'], **reference_coverage(reference_rows.get(slot['slot_id'],{}))} for slot in slots]
    numeric = sum(reference_rows.get(slot['slot_id'],{}).get('status')=='available' for slot in slots)
    coverage = ('complete' if rows and numeric==len(rows) and all(row.get('coverage_status')=='complete' for row in rows)
        else 'partial' if numeric else 'unavailable')
    return {'policy':'qualified_comparable_reference_set_with_explicit_exclusions', 'coverage_status':coverage,
        'source_precision_policy':copy.deepcopy(REFERENCE_SOURCE_PRECISION_POLICY),
        'required_slot_count':len(rows), 'numeric_slot_count':numeric, 'slots':rows}


def _reference_range_gaps(slots, reference_rows):
    """Retain saved per-slot reasons without creating a reference range."""
    gaps=[{'slot_id':slot['slot_id'],'reason_codes':copy.deepcopy(reference_rows.get(slot['slot_id'],{}).get('reason_codes',[]))}
        for slot in slots if reference_rows.get(slot['slot_id'],{}).get('reason_codes')]
    return {'reason_codes':list(dict.fromkeys(code for gap in gaps for code in gap['reason_codes'])),
        'dependent_gaps':gaps}


def _checked_domain_results(prepared, saved, domain_results):
    """Accept only original sealed domain results of this exact immutable input."""
    from .canonical_preparation import need
    from .domain_execution import domain_input
    need(type(domain_results) is dict and set(domain_results) <= {'ENV','ECO'}
        and not (saved is not None and domain_results), 'PARTIAL_DOMAIN_RESULTS_CANNOT_MIX_WITH_WHOLE_RESULT')
    expected = [row['slot_id'] for row in prepared['slots']]
    for domain, wrapper in domain_results.items():
        result = wrapper['result'];facts = result['facts'];sha = digest(domain_input(prepared,domain))
        need(wrapper['result_id'] == result['result_id'] and wrapper['result_sha256'] == digest(result)
            and result.get('sealed') is True and result['scope'] == prepared['scope']
            and facts.get('schema_version') == 'mas-canonical-domain-result/1.0'
            and facts.get('domain') == domain and facts.get('scope') == prepared['scope']
            and result['input_sha256'] == facts.get('consumed_input_sha256') == sha,
            'EXACT_SAVED_DOMAIN_INPUT_SCOPE_HASH_REQUIRED:' + domain)
        ids = [row['slot_id'] for row in facts['slots']]
        need(len(ids) == len(set(ids)) and set(ids) == set(expected), 'EXACT_SAVED_DOMAIN_SLOT_INVENTORY_REQUIRED:' + domain)
    return domain_results


def _reference_reuse_matches(scope, actual, reference_ranges):
    """Check the bounded internal Owner proof; no Store reads or wrapper hashing."""
    proof = reference_ranges.get('reference_reuse_binding') or {}
    try:
        facts = actual['result']['facts']
        current = {key:actual[key] for key in ('result_id','result_sha256')}
        env = current if facts.get('domain') == 'ENV' else facts['domain_result_refs']['ENV']
        return (proof.get('read_only') is True and proof.get('validated_by_original_namespace') is True
            and proof['scope'] == scope and actual['result']['scope'] == scope
            and proof['current_actual_result_ref'] == current and proof['ENV_result_ref'] == env
            and proof['source_actual_result_ref'] == reference_ranges['result']['facts']['actual_result_ref']
            and proof['reference_result_ref'] == {key:reference_ranges[key] for key in ('result_id','result_sha256')}
            and (facts.get('domain') == 'ENV' or proof['current_preparation_sha256'] == actual['result']['input_sha256']))
    except (KeyError,TypeError):
        return False


def project_current(*, prepared, saved, catalogue, analyze_command, reference_ranges=None, domain_results=None,
                    owner=None):
    from .domain_execution import assessment_domain_results, is_reference_parent
    parent = is_reference_parent(saved)
    if parent:
        from .canonical_preparation import need
        need(owner is not None and not domain_results, 'CANONICAL_DOMAIN_REFERENCE_PROJECTION_OWNER_REQUIRED')
        domain_results = assessment_domain_results(owner, prepared, saved)
    else:
        domain_results = _checked_domain_results(prepared,saved,{} if domain_results is None else domain_results)
    scope = prepared["scope"]
    native = prepared["capture"]["observation"]
    context = {"snapshot_id": scope["snapshot_id"], "project_scenario_id": prepared["scenario"]["scenario_id"],
        "method_id": prepared["scenario"]["method_id"], "assessment_session_id": scope["assessment_session_id"]}
    env_context = {**context, 'project_scenario_id': prepared['ENV_context']['scenario_id'],
        'method_id': prepared['ENV_context']['method_id']}
    capture_raw = canonical(prepared["capture"])
    area = _area(prepared["capture"], {"capture_pin": {"bytes": len(capture_raw),
        "sha256": hashlib.sha256(capture_raw).hexdigest()}, "snapshot_id": scope["snapshot_id"]},
        scope["component_instance_id"], {"denominator_refs": []})
    rows = {row["slot_id"]: row for row in saved["result"]["facts"]["slots"]} if saved and not parent else {}
    domain_rows = {domain: {row['slot_id']:(index,row) for index,row in enumerate(wrapper['result']['facts']['slots'])}
        for domain,wrapper in domain_results.items()}
    domain_refs = {domain:{key:wrapper[key] for key in ('result_id','result_sha256')} for domain,wrapper in domain_results.items()}
    reference_rows, reference_ordinals, reference_ref = {}, {}, None
    if reference_ranges is not None:
        from .canonical_preparation import need
        reference_facts = _reference_display_facts(reference_ranges)
        reference_actual = saved or domain_results.get('ENV')
        need(reference_actual is not None and reference_facts["scope"] == scope and ((not reference_ranges.get('reference_reuse_binding') and reference_facts["actual_result_ref"] ==
            {key: reference_actual[key] for key in ("result_id", "result_sha256")}) or
            _reference_reuse_matches(scope,reference_actual,reference_ranges)), "GWP_REFERENCE_ACTUAL_RESULT_BINDING_MISMATCH")
        reference_rows = {row["slot_id"]: row for row in reference_facts["slots"]}
        reference_ordinals = {row["slot_id"]: index for index,row in enumerate(reference_ranges['result']['facts']['slots'])}
        reference_ref = {key: reference_ranges[key] for key in ("result_id", "result_sha256")}
    slots, domain_metrics = [], {"ENV": [], "ECO": []}
    for index, slot in enumerate(prepared["slots"]):
        metrics = {}
        for domain in ("ENV", "ECO"):
            result_index,result = domain_rows.get(domain,{}).get(slot['slot_id'],(index,rows.get(slot['slot_id'])))
            wrapper = domain_results.get(domain) or saved
            base = {key:wrapper[key] for key in ('result_id','result_sha256')} if wrapper else None
            metric_context = env_context if domain == 'ENV' else context
            ref = [{**base, "json_pointer": "/facts/slots/" + str(result_index) + "/" + domain}] if wrapper else []
            if not result:
                metric = _amount(None, ["SAVED_DOMAIN_RESULT_NOT_AVAILABLE:" + domain] if domain_results else
                    ["EXPLICIT_ANALYSIS_NOT_EXECUTED"], context=metric_context)
            elif domain == "ENV":
                reuse=result.get('ENV_reuse_provenance')
                if reuse is not None:
                    from .canonical_preparation import need
                    evidence=slot.get('source_evidence')
                    evidence=evidence if type(evidence) is list else [evidence] if evidence else []
                    original=reuse.get('original_result_ref') or {}
                    need(reuse.get('reexecuted') is False and reuse.get('ENV_input_sha256')==digest(slot['ENV_input'])
                        and reuse.get('ENV_context_sha256')==digest(prepared['ENV_context'])
                        and reuse.get('source_evidence_sha256')==digest(evidence)
                        and reuse.get('ENV_value_sha256')==digest(result['ENV'])
                        and set(original)=={'result_id','result_sha256'} and bool(original['result_id'])
                        and type(original['result_sha256']) is str and len(original['result_sha256'])==64
                        and type(reuse.get('json_pointer')) is str and reuse['json_pointer'].startswith('/facts/slots/')
                        and reuse['json_pointer'].endswith('/ENV'), 'ENV_REUSED_VALUE_PROVENANCE_BINDING')
                    ref=[{**copy.deepcopy(original),'json_pointer':reuse['json_pointer']}]
                env = result["ENV"]
                from .result_coverage import module_coverage
                cumulative = env["cumulative_excluding_D"] if env else {}
                value = repr(cumulative["value"]) if cumulative.get("status") == "available" else None
                reasons = result["ENV_reasons"] or [row["reason"] for row in (env or {}).get("evidence_requests", [])]
                metric = _amount(value, reasons, ref, metric_context)
                metric['module_coverage'] = module_coverage(env)
                if 'partial' in metric['module_coverage'].values():
                    metric['source_coverage_partial'] = True
                # Per-module GWP of this slot, as the sealed ENV result states it (display only).
                metric['module_totals'] = {module: {'status': row.get('status'), 'included': row.get('included_in_cumulative', True),
                                                    'value_lexeme': repr(row['value']) if row.get('value') is not None else None}
                                           for module, row in ((env or {}).get('module_totals') or {}).items()}
                if reuse is not None:
                    metric['reuse_provenance']=copy.deepcopy(reuse)
                metric['module_D'] = _project_module_D(env['module_D']) if env else None
                if value is not None:
                    bounded = _bounded_recipe_display(env)
                    if bounded:
                        metric['bounded_recipe'] = bounded
            else:
                eco = result["ECO"]
                complete = eco.get("cost_scope") == "scoped_lcc_without_repair" and eco.get("study_period_years") == 50 and eco.get("value_basis") == "present_value"
                metric = _amount(eco.get("value_lexeme") if complete and eco["status"] == "available" else None,
                    eco["reason_codes"] if complete else ["INITIAL_CONSTRUCTION_IS_NOT_FULL_LIFECYCLE_COST"], ref, metric_context)
                metric["known_subtotal_lexeme"] = eco.get("known_subtotal_lexeme", eco.get("value_lexeme"))
            if slot.get('source_evidence'):
                metric['source_evidence'] = [copy.deepcopy(slot['source_evidence'])]
            if domain == "ENV":
                from .environment_reference_ranges import project_range
                project_range(metric, reference_rows.get(slot["slot_id"]), reference_ref,
                              slot_index=reference_ordinals.get(slot["slot_id"]))
            domain_metrics[domain].append(metric)
            metrics[domain] = _metric(metric, domain, area)
            if 'bounded_recipe' in metric:
                metrics[domain]['bounded_recipe'] = metric['bounded_recipe']
            if domain == "ENV" and metric.get("reuse_provenance") is not None:
                metrics[domain]["reuse_provenance"] = copy.deepcopy(metric["reuse_provenance"])
            if domain == "ECO":
                metrics[domain]["known_subtotal"] = presentation_amount(metric.get("known_subtotal_lexeme"), "EUR", domain)
            if domain == "ENV":
                metrics[domain]["range"].update({"reason_codes": [] if metric.get("range_status") == "available" else
                    metric.get("range_reason_codes", ["QUALIFIED_SAME_QUANTITY_SCENARIO_CANDIDATE_POOL_NOT_BOUND"]),
                    "range_kind": metric.get("range_kind"), "pool_ref": metric.get("candidate_pool_ref")})
                if domain == "ENV":
                    metrics[domain]["range"].update(reference_coverage=copy.deepcopy(metric.get('reference_coverage')),
                        coverage_status=(metric.get('reference_coverage') or {}).get('coverage_status'), position_status=metric.get('position_status'))
                    metrics[domain]["range"].update({key: copy.deepcopy(metric[key]) for key in
                        ("reference_method", "reference_label", "environment_uuid_count", "reference_members_ref",
                         "reference_result_ref", "reference_bound_reuse", "lower_uuid", "upper_uuid", "lower_reference", "upper_reference", "native_endpoint_roundoff") if key in metric})
                if metric.get("display_envelope_policy_ref"):
                    metrics[domain]["range"].update(display_envelope_policy_ref=metric["display_envelope_policy_ref"],
                        comparison_scope="early_screening_display_only_not_uniform_comparison_or_optimization")
        definition = next(row for row in catalogue["material_slots"] if row["slot_id"] == slot["slot_id"])
        binding=slot['binding'];identity=binding.get('library_identity')
        slots.append({"slot_id": slot["slot_id"], "slot_instance_id": binding.get("current_slot_instance_id"),
            "display_name": slot_display_name(slot["slot_id"], definition["display_name"]), "material_id": identity.get("permanent_object_id") if identity else None,
            "option_identity": copy.deepcopy(identity), "metrics": metrics,
            "installation_service": _installation_service(slot, (result or {}).get("ECO"), area, ref),
            "source_state": slot.get('source_state','bound'),
            "quantity_binding": copy.deepcopy(slot["native_quantity"]),
            "thickness": _thickness(slot["dimension_comparison"]["actual_native_width"]),
            "source_Use": copy.deepcopy(slot["source_Use"]), "source_refs": source_field_references(slot["source_field_views"]),
            "dimension_comparison": copy.deepcopy(slot["dimension_comparison"])})
        native_inputs = prepared['capture'].get('assessment_native_inputs')
        if native_inputs is not None and binding.get('current_slot_instance_id'):
            from .component_preparation import native_slot
            row = native_slot(native_inputs, binding)
            slots[-1]['native_slot_binding'] = {
                'accepted_model_ref': copy.deepcopy(native_inputs['accepted_model_ref']),
                'component_instance_id': scope['component_instance_id'], 'component_category': scope['component_category'],
                'native_pointer': row['native_pointer'], 'material': copy.deepcopy(row['material']),
                'canonical_slot_id': slot['slot_id']}
            slots[-1]['native_observation_ref'] = copy.deepcopy(native_inputs['native_observation_ref'])
    eco_wrapper = domain_results.get('ECO') or saved
    ledger = eco_wrapper['result']['facts'].get('lifecycle_eco') if eco_wrapper else None
    ledger_ref = {"result_id": eco_wrapper["result_id"], "result_sha256": eco_wrapper["result_sha256"],
        "json_pointer": "/facts/lifecycle_eco"} if eco_wrapper and ledger else None
    lifecycle = _lifecycle({"qualified_cashflow_result": ledger, "cashflow_result_ref": ledger_ref,
        "service_gap_details":_saved_service_gap_details(prepared,ledger)},
        {"result_refs": [ledger_ref] if ledger_ref else []})
    _slot_lifecycle_coverage(prepared, slots, ledger, ledger_ref)
    component_metrics, building_metrics = {}, {}
    for domain, metrics in domain_metrics.items():
        metric_context = env_context if domain == 'ENV' else context
        aggregate = _aggregate(metrics, domain, permitted=True, reason="FROZEN_COMPONENT_SLOT_COVERAGE_INCOMPLETE", context=metric_context)
        if domain == "ECO":
            aggregate = _amount(lifecycle.get("value_lexeme") if lifecycle["status"] == "available" else None,
                lifecycle.get("reason_codes") or ([] if lifecycle["status"] == "available" and lifecycle.get("value_lexeme") is not None else ["EXACT_SIX_CATEGORY_LIFECYCLE_COVERAGE_NOT_BOUND"]),
                [ledger_ref] if ledger_ref else [], metric_context)
            aggregate["known_subtotal_lexeme"] = lifecycle.get("known_subtotal_lexeme")
        evidence = list({digest(item):item for metric in metrics for item in metric.get('source_evidence', [])}.values())
        if evidence:
            aggregate['source_evidence'] = copy.deepcopy(evidence)
        component_metrics[domain] = _metric(aggregate, domain, area)
        if domain == "ENV":
            component_metrics[domain]["range"].update(bound_kind="sum_of_per_slot_extrema_envelope", attainability_not_claimed=True,
                pool_refs=[copy.deepcopy(metric.get("candidate_pool_ref")) for metric in metrics])
        if domain == "ENV" and reference_ref:
            from .environment_reference_ranges import METHOD, LABEL
            coverage = _reference_coverage_summary(prepared['slots'], reference_rows)
            component_metrics[domain]['range'].update(reference_coverage=coverage, coverage_status=coverage['coverage_status'],
                position_status=aggregate.get('position_status'),
                **({'native_endpoint_roundoff':copy.deepcopy(aggregate['native_endpoint_roundoff'])}
                    if 'native_endpoint_roundoff' in aggregate else {}))
            component_metrics[domain]["range"].update(**_reference_range_gaps(prepared["slots"],reference_rows))
            component_metrics[domain]["range"].update(reference_method=METHOD, reference_label=LABEL,
                reference_result_ref=reference_ref, slot_references=[{"slot_id": slot["slot_id"],
                    "environment_uuid_count": reference_rows.get(slot["slot_id"], {}).get("uuid_count", 0),
                    "lower_uuid": reference_rows.get(slot["slot_id"], {}).get("lower_uuid"),
                    "upper_uuid": reference_rows.get(slot["slot_id"], {}).get("upper_uuid"),
                    "lower_reference": reference_rows.get(slot["slot_id"], {}).get("lower_reference"),
                    "upper_reference": reference_rows.get(slot["slot_id"], {}).get("upper_reference")} for slot in prepared["slots"]])
        if domain == 'ENV' and reference_ranges and reference_ranges.get('reference_reuse_binding'):
            component_metrics[domain]['range']['reuse_binding'] = copy.deepcopy(reference_ranges['reference_reuse_binding'])
        if domain == 'ENV' and reference_ranges and reference_ranges.get('reference_bound_reuse'):
            component_metrics[domain]['range']['reference_bound_reuse'] = copy.deepcopy(reference_ranges['reference_bound_reuse'])
            component_metrics[domain]['range']['projection_base_result_ref'] = copy.deepcopy(reference_ref)
            component_metrics[domain]['range']['reference_result_ref'] = None
            component_metrics[domain]['range']['reference_result_refs'] = list({digest(metric['reference_result_ref']):
                copy.deepcopy(metric['reference_result_ref']) for metric in metrics if metric.get('reference_result_ref')}.values())
        component_metrics[domain]["known_subtotal"] = presentation_amount(aggregate["known_subtotal_lexeme"],
            "kgCO2eq" if domain == "ENV" else "EUR", domain)
        # This capture proves one component, not complete building inventory.
        missing_building = _amount(None, ["COMPLETE_BUILDING_COMPONENT_INVENTORY_NOT_FROZEN"], context=metric_context)
        if evidence:
            missing_building['source_evidence'] = copy.deepcopy(evidence)
        building_metrics[domain] = _metric(missing_building, domain, building=True)
        building_metrics[domain]["known_subtotal"] = presentation_amount(aggregate["known_subtotal_lexeme"],
            "kgCO2eq" if domain == "ENV" else "EUR", domain)
        bounded = next((metric['bounded_recipe'] for metric in metrics if 'bounded_recipe' in metric), None)
        if bounded and aggregate['known_subtotal_lexeme'] is not None:
            component_metrics[domain]['bounded_recipe'] = bounded
            building_metrics[domain]['bounded_recipe'] = bounded
    geometry, geometries = None, {}
    if native.get("whole_wall_geometry"):
        value = copy.deepcopy(native["whole_wall_geometry"])
        value.update(snapshot_id=scope["snapshot_id"], document_id=scope["native_document_unique_id"])
        raw = canonical(value)
        sha = hashlib.sha256(raw).hexdigest()
        geometries[sha] = raw
        geometry = {"status": "available", "endpoint": "/api/assessment/geometry/" + sha + ".json",
            "sha256": sha, "bytes": len(raw), "snapshot_id": scope["snapshot_id"], "document_id": scope["native_document_unique_id"]}
    native_identity = native.get('element') or native.get('wall')
    instance = {"instance_id": scope["component_instance_id"], "component_id": scope["component_category"],
        "display_name": ("External wall " + str(native_identity["element_id"]) if scope['component_category']=='external_wall'
                         else native_identity.get('name') or scope['component_category'].replace('_',' ').title()),
        "identity_binding": {"document_id": scope["native_document_unique_id"], "element_unique_id": scope["component_instance_id"],
            "element_id": native_identity["element_id"], "version_id": native_identity.get("version_guid")},
        "context_binding": context, "reference_area": area, "component_reference_area": area,
        "metrics": component_metrics, "slots": slots, "geometry": geometry,
        "lifecycle_eco": lifecycle,
        "scientific_reuse": {"ENV_slots_reused":sum(1 for row in slots if row['metrics']['ENV'].get('reuse_provenance')),
            "ENV_slots_total":len(slots), "ENV_whole_result_reused":False, "ECO_whole_result_reused":False}}
    absent = (prepared['capture'].get('assessment_native_inputs') or {}).get('not_applicable_slot_ids', [])
    if absent:
        instance['not_applicable_slot_ids'] = copy.deepcopy(absent)
    if domain_refs:instance['saved_domain_results'] = copy.deepcopy(domain_refs)
    view = {"schema_version": "mas-assessment-view/1.0", "status": "available" if saved else "partial" if domain_refs else "pending_evidence",
        "project_id": scope["project_id"], "assessment_session_id": scope["assessment_session_id"],
        "snapshot_id": scope["snapshot_id"], "workflow_path": "path_a", "catalogue": display_catalogue(catalogue),
        "component_instances": [instance], "groups": [], "building": {"metrics": building_metrics},
        "actions": {"analyze": {"enabled": True, "endpoint": "/api/assessment/analyze", "method": "POST",
            "body": copy.deepcopy(analyze_command), "registration": "original_serial_owner_canonical_assessment_v1"}},
        "history": {"status": "preserved", "result_refs": []}, "read_starts_calculation": False,
        "optimization": {"formal_search_runtime_enabled": False, "LLM_execution_enabled": False,
            "objectives": ["component_gwp_50y_kgco2e", "scoped_lcc_without_repair"]},
        "saved_result": {key: saved[key] for key in ("result_id", "result_sha256")} if saved else None,
        "execution": {"path_a": {"agent_calls": 0, "LLM_calls": 0, "status": "completed" if saved else "not_executed"},
            "path_b": {"status": "registered_not_yet_executed", "agent_calls": 0, "LLM_calls": 0,
                "reason": "CANONICAL_SESSION_ROLE_EXECUTION_NOT_REQUESTED_OR_SAVED"}},
        "input_sha256": digest(prepared), "publication_read": {"source": "existing_original_owner_publication", "geometry_separate": True}}
    if domain_refs:
        view['saved_domain_results'] = copy.deepcopy(domain_refs)
        if not saved:
            view['execution']['path_a']['status'] = 'partial_domains_saved'
    from discrete_optimization_r1.contracts import initial_objective_definition, initial_objective_definition_ref
    view['optimization']['optional_objective_definitions'] = [{'definition_ref':initial_objective_definition_ref(),
        'definition':initial_objective_definition()}]
    view['optimization']['selected_objective_definition_ref'] = None
    evidence = list({digest(slot['source_evidence']):slot['source_evidence'] for slot in prepared['slots'] if slot.get('source_evidence')}.values())
    if evidence:
        view['source_evidence'] = copy.deepcopy(evidence)
        view['calculation_scope'] = 'provisional_early_screening'
        view['qualification'] = {'source_evidence': copy.deepcopy(evidence), 'formal_admission_allowed': False}
    view["gwp_reference_result"] = reference_ref
    view["gwp_reference_method"] = reference_facts["schema_version"] if reference_ref else None
    return canonical(view), geometries


def validate_facade_display(display, facades, confirmation, document_id):
    """Keep actual context shapes separate from assessed facade contributions."""
    from .canonical_preparation import need
    walls={row['native_identity_refs'][0]['element_unique_id']:row['native_identity_refs'][0] for row in facades}
    ids=[row['instance_id'] for row in display]
    context=confirmation.get('geometry_only_context_unique_ids',[])
    need(len(ids)==len(set(ids)) and set(ids)==set(walls)|set(context) and not set(walls)&set(context),
        'BUILDING_DISPLAY_EXACT_NATIVE_INVENTORY_REQUIRED')
    for row in display:
        uid=row['instance_id'];identity=row['identity_binding']
        need(identity['document_id']==document_id and identity['element_unique_id']==uid
            and type(identity['version_id']) is str and bool(identity['version_id']), 'BUILDING_DISPLAY_NATIVE_IDENTITY_REQUIRED')
        if uid in walls:
            need(row['component_id']=='external_wall' and row['assessment_scope']=='assessed_facade'
                and identity['version_id'].lower()==walls[uid]['version_guid'].lower(), 'BUILDING_DISPLAY_FACADE_VERSION_MISMATCH')
        else:
            need(row['component_id'] in ('roof','foundation') and row['assessment_scope']=='geometry_only_excluded_from_assessment'
                and confirmation.get('context_assessment_scope')=='geometry_only_excluded_from_assessment',
                'BUILDING_CONTEXT_MUST_BE_GEOMETRY_ONLY')
        geometry=row['geometry']
        need(geometry.get('status')=='available' and geometry.get('unit')=='Revit_internal_length'
            and type(geometry.get('triangles')) is list and bool(geometry['triangles']), 'BUILDING_DISPLAY_ACTUAL_NATIVE_TRIANGLES_REQUIRED')
        for triangle in geometry['triangles']:
            points=triangle.get('points_native_lexemes')
            need(type(points) is list and len(points)==3 and all(type(point) is list and len(point)==3
                and all(Decimal(value).is_finite() for value in point) for point in points), 'BUILDING_DISPLAY_FINITE_NATIVE_TRIANGLE_REQUIRED')


def facade_component_gap(prepared, baseline, native, identity):
    """A retained wall is usable only within this explicitly accepted native scope."""
    scope=prepared['scope'];expected=baseline['scope'];building=native['scope']
    if any(scope.get(key)!=expected.get(key) for key in ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')):
        return 'BUILDING_COMPONENT_PROJECT_DOCUMENT_OR_CATALOGUE_MISMATCH'
    if scope.get('component_instance_id')!=identity['element_unique_id'] or scope.get('component_category')!='external_wall':
        return 'BUILDING_COMPONENT_NATIVE_IDENTITY_MISMATCH'
    observation=prepared['capture']['observation'];wall=observation['wall']
    if wall.get('version_guid','').lower()!=identity['version_guid'].lower():
        return 'BUILDING_COMPONENT_NATIVE_VERSION_CHANGED_RECAPTURE_REQUIRED'
    from .component_assessment import native_expectation_document
    current=native_expectation_document(prepared['capture'])
    accepted=native['original_native_expectation']
    if (current.get('document_unique_id')!=building['native_document_unique_id'] or
            current.get('document_version_guid')!=accepted.get('document_version_guid') or
            observation['document']['unique_id']!=building['native_document_unique_id']):
        return 'BUILDING_COMPONENT_DOCUMENT_VERSION_MISMATCH'
    if (any(prepared['scenario'].get(key)!=building.get(key) for key in ('scenario_id','method_id')) or
            {key:value for key,value in prepared.get('ENV_context',{}).items() if key not in ('snapshot_id','context_sha256')}!=
            {key:value for key,value in baseline.get('ENV_context',{}).items() if key not in ('snapshot_id','context_sha256')} or
            prepared.get('project_economic_profile')!=baseline.get('project_economic_profile')):
        return 'BUILDING_COMPONENT_SCENARIO_OR_METHOD_MISMATCH'
    return None


def project_facades(*, view, native, native_ref, components, gaps):
    """Project exact saved wall views; never execute a kernel or allocate shared cost."""
    from .canonical_preparation import need
    display=native.get('display_objects',[])
    if display:
        validate_facade_display(display,native['facades'],native['scope_confirmation'],native['scope']['native_document_unique_id'])
    shapes={row['instance_id']:row for row in display};instances=[];geometries={};contributions=[]
    context_snapshot='accepted-building-facades:'+native_ref['input_sha256']
    unknown=lambda reason,domain: _metric(_amount(None,[reason]),domain)
    for facade in native['facades']:
        identity=facade['native_identity_refs'][0];uid=identity['element_unique_id']
        instance=copy.deepcopy(components.get(uid))
        if instance is None:
            reason=gaps.get(uid,'BUILDING_COMPONENT_SAVED_RESULT_NOT_AVAILABLE')
            instance={'instance_id':uid,'component_id':'external_wall','display_name':'External wall '+str(identity.get('element_id',uid)),
                'identity_binding':{'document_id':identity['document_unique_id'],'element_unique_id':uid,
                    'element_id':identity.get('element_id'),'version_id':identity['version_guid']},
                'context_binding':{'snapshot_id':context_snapshot},'slots':[],
                'metrics':{domain:unknown(reason,domain) for domain in ('ENV','ECO')},'assessment_gap':reason}
        instance['assessment_scope']='assessed_facade'
        instances.append(instance)
        contributions.append(instance)
    for row in display:
        if row['assessment_scope']!='geometry_only_excluded_from_assessment':continue
        instance={key:copy.deepcopy(row[key]) for key in ('instance_id','component_id','display_name','identity_binding','native_category','assessment_scope')}
        instance.update(context_binding={'snapshot_id':context_snapshot},slots=[],
            metrics={domain:unknown('GEOMETRY_ONLY_CONTEXT_EXCLUDED_FROM_ASSESSMENT',domain) for domain in ('ENV','ECO')})
        instances.append(instance)
    for instance in instances:
        shape=shapes.get(instance['instance_id'])
        if shape and not instance.get('geometry'):
            geometry=copy.deepcopy(shape['geometry']);snapshot=instance['context_binding']['snapshot_id']
            geometry.update(snapshot_id=snapshot,document_id=shape['identity_binding']['document_id'],
                native_identity_binding=copy.deepcopy(shape['identity_binding']),native_capture_ref=copy.deepcopy(native_ref))
            raw=canonical(geometry);sha=hashlib.sha256(raw).hexdigest();geometries[sha]=raw
            instance['geometry']={'status':'available','endpoint':'/api/assessment/geometry/'+sha+'.json',
                'sha256':sha,'bytes':len(raw),'snapshot_id':snapshot,'document_id':geometry['document_id']}
    aggregate,ledger=_project_building_metrics(view,contributions,'ACCEPTED_FACADE_SCOPE_CONTRIBUTIONS_INCOMPLETE',accepted_instance_count=len(instances))
    view['component_instances']=instances
    view['building']['display_name']='Building · external-wall assessment'
    view['building']['scope_description']=str(len(contributions))+' accepted facade walls form the assessed scope. Roof/foundation geometry is context only and excluded from all assessed contributions. Incomplete coverage shows known subtotals and Unknown.'
    view['snapshot_display_name']='Accepted external-wall scope · individual saved component snapshots'
    view['status']='available' if aggregate['actual_status']=='available' and ledger['status']=='available' else 'partial'
    view['included_instance_ids']=[row['instance_id'] for row in contributions]
    view['building']['scope_binding']={'scope_kind':'accepted_building_facades_only','native_capture_ref':copy.deepcopy(native_ref),
        'scope':copy.deepcopy(native['scope']),'component_snapshots':[{key:copy.deepcopy(row.get(key)) for key in
            ('instance_id','context_binding','saved_result','preparation_ref','assessment_gap')} for row in contributions],
        'geometry_only_context_ids':[row['instance_id'] for row in instances if row['assessment_scope']=='geometry_only_excluded_from_assessment']}
    view['scope_completeness']={'full_model_snapshot':False,'building_total_available':False,
        'facade_ENV_total_available':aggregate['actual_status']=='available',
        'reason':'EXPLICIT_ASSESSED_FACADE_SCOPE_ONLY_CONTEXT_EXCLUDED_OTHER_COMPONENTS_NOT_ASSESSED'}
    return view,geometries


def project_facade_lifecycle(instances, shared, *, superseded_refs=(), attributable_only=False):
    """Add disjoint component-own and independent project cashflows exactly once."""
    from assessment_bounds_r1.assessment_bounds import _sum
    from .canonical_preparation import need
    components=[row.get('lifecycle_eco',{}) for row in instances]
    projects=[item['lifecycle_eco'] for item in shared if item.get('lifecycle_eco')]
    if not any(row.get('cost_attribution') for row in [*components,*projects]):
        return _legacy_facade_lifecycle(instances,shared)
    ledgers=components+projects
    reasons=[];shared_gaps=[]
    for ledger in components:
        if ledger.get('result_ref') and ledger.get('cost_attribution',{}).get('level')!='component':
            reasons.append('BUILDING_COMPONENT_OWN_ATTRIBUTION_NOT_BOUND')
    for ledger in projects:
        need(ledger.get('cost_attribution',{}).get('level')=='project','BUILDING_PROJECT_LEDGER_ATTRIBUTION_REQUIRED')
    def saved_key(ref):return digest({k:ref[k] for k in ('result_id','result_sha256')})
    actual={saved_key(row['result_ref']) for row in projects if row.get('result_ref')}
    superseded={saved_key(ref) for ref in superseded_refs}
    for component in components:
        for item in component.get('shared_building_work_packages',[]):
            ref=item.get('building_work_package_result_ref')
            if not ref or saved_key(ref) not in actual|superseded:
                shared_gaps.append('BUILDING_SHARED_WORK_PACKAGE_SAVED_RESULT_REQUIRED')
    if not projects and any(row.get('status')=='project_shared_separately' for ledger in components for row in ledger.get('categories',[])):
        shared_gaps.append('BUILDING_SHARED_WORK_PACKAGE_SAVED_RESULT_REQUIRED')
    if len(projects)!=len(shared):shared_gaps.append('BUILDING_SHARED_WORK_PACKAGE_SAVED_RESULT_REQUIRED')
    if attributable_only:
        need(not shared,'COMPONENT_GROUP_CANNOT_OWN_PROJECT_CHARGES')
        shared_gaps=[]
    reasons.extend(shared_gaps)
    refs=[row['result_ref'] for row in ledgers if row.get('result_ref')]
    ids=[key for ledger in ledgers for key in ledger.get('cashflow_ids',[])]
    disjoint=bool(ids) and len(ids)==len(set(ids))
    if not disjoint:reasons.append('BUILDING_UNIQUE_SIX_CATEGORY_CASHFLOW_COVERAGE_NOT_BOUND')
    scope_gaps=[] if ledgers and len(refs)==len(ledgers) else ['BUILDING_COMPONENT_SAVED_LIFECYCLE_RESULT_NOT_AVAILABLE']
    reasons.extend(scope_gaps)
    reasons.extend(code for ledger in ledgers for code in ledger.get('reason_codes',[]))
    complete=bool(components) and not reasons and all(row.get('status')=='available' for row in ledgers)
    if not complete and not reasons:reasons.append('BUILDING_EXPECTED_SIX_CATEGORY_EVENT_COVERAGE_INCOMPLETE')
    safe=disjoint and not any(row.get('result_ref') and not row.get('cost_attribution') for row in components)
    known=[row['known_subtotal_lexeme'] for row in ledgers if row.get('result_ref') and row.get('known_subtotal_lexeme') is not None]
    result={'status':'available' if complete else 'unknown','cost_scope':'scoped_lcc_without_repair','study_period_years':50,
        'cost_attribution':{'schema_version':'mas-eco-cost-attribution/1.0','level':'building','component_and_project_disjoint':True},
        'value_basis':'present_value','reason_codes':list(dict.fromkeys(reasons)),'result_refs':refs,
        'cashflow_ids':ids,'value_lexeme':_sum([row['value_lexeme'] for row in ledgers]) if complete else None,
        'known_subtotal_lexeme':_sum(known) if safe and known else None,
        'known_subtotal_scope':'disjoint_saved_component_own_and_project_shared_cashflows',
        'source_evidence':list({digest(ref):copy.deepcopy(ref) for ledger in ledgers for ref in ledger.get('source_evidence',[])}.values()),
        'categories':[],'phases':{},'shared_building_work_packages':copy.deepcopy(shared),'views_are_additive_to_each_other':False}
    for phase in ('Construction','Replacement','Maintenance','End_of_life'):
        rows=[ledger.get('phases',{}).get(phase,{}) for ledger in ledgers]
        missing=list(scope_gaps)
        if phase in ('Construction','Maintenance') or phase=='Replacement' and any(row.get('status')!='not_required' for row in rows):missing.extend(shared_gaps)
        if any(not row for row in rows):missing.append('BUILDING_SAVED_PHASE_ROW_NOT_AVAILABLE:'+phase)
        missing.extend(code for row in rows for code in row.get('reason_codes',[]))
        phase_complete=bool(rows) and safe and not missing and all(row.get('status') in ('available','not_required') for row in rows)
        values=[row['value_lexeme'] for row in rows if row.get('status')=='available' and row.get('value_lexeme') is not None]
        known=[row.get('known_subtotal_lexeme',row.get('value_lexeme')) for row in rows if row.get('known_subtotal_lexeme',row.get('value_lexeme')) is not None]
        subtotal=_sum(known) if safe and known else None
        if not phase_complete and not missing:missing.append('BUILDING_EXPECTED_PHASE_EVENT_COVERAGE_INCOMPLETE:'+phase)
        result['phases'][phase]={**presentation_amount(_sum(values) if phase_complete and values else None,'EUR','ECO',list(dict.fromkeys(missing))),
            'known_subtotal_lexeme':subtotal,'known_subtotal_display':presentation_amount(subtotal,'EUR','ECO')['display_value'],
            'cashflow_ids':[key for row in rows for key in row.get('cashflow_ids',[])]}
        if phase_complete and not values:result['phases'][phase].update(status='not_required',display_value='Not required')
    for category in ('initial_installation','replacement_installation','maintenance','scaffolding','demolition','disposal'):
        rows=[next((row for row in ledger.get('categories',[]) if row['category']==category),{}) for ledger in ledgers]
        missing=list(scope_gaps)
        if category in ('maintenance','scaffolding'):missing.extend(shared_gaps)
        if any(not row for row in rows):missing.append('BUILDING_SAVED_CATEGORY_ROW_NOT_AVAILABLE:'+category)
        missing.extend(code for row in rows for code in row.get('missing_inputs',[]))
        accepted={'calculated','not_required','not_applicable','project_shared_separately','inseparable_joint_charge','included_in_installation'}
        category_complete=bool(rows) and safe and not missing and all(row.get('status') in accepted for row in rows)
        joint=any(row.get('status')=='inseparable_joint_charge' for row in rows)
        values=[row['present_value'] for row in rows if row.get('status')=='calculated' and row.get('present_value') is not None]
        known=[row.get('known_present_value_subtotal',row.get('present_value')) for row in rows if row.get('known_present_value_subtotal',row.get('present_value')) is not None]
        subtotal=_sum(known) if safe and known else None
        value=_sum(values) if category_complete and values and not joint else None
        state='inseparable_joint_charge' if category_complete and joint else 'calculated' if category_complete and values else 'not_required' if category_complete else 'unavailable'
        if not category_complete and not missing:missing.append('BUILDING_EXPECTED_CATEGORY_EVENT_COVERAGE_INCOMPLETE:'+category)
        result['categories'].append({'category':category,'status':state,'present_value':value,
            'known_present_value_subtotal':subtotal,'display_status':state if state in ('not_required','inseparable_joint_charge') else 'available' if category_complete else 'unknown',
            'display_value':'Included in joint demolition/disposal' if state=='inseparable_joint_charge' else 'Not required' if state=='not_required' else presentation_amount(value,'EUR','ECO')['display_value'],
            'known_subtotal_display':presentation_amount(subtotal,'EUR','ECO')['display_value'],'missing_inputs':list(dict.fromkeys(missing))})
    joint_rows=[(row.get('combined_demolition_disposal') or {}) for row in ledgers]
    joint_values=[row['present_value'] for row in joint_rows if row.get('status')=='calculated' and row.get('present_value') is not None]
    joint_missing=list(scope_gaps)
    covered={'calculated','not_required','not_applicable','inseparable_joint_charge','included_in_installation'}
    for ledger in ledgers:
        rows=[next((row for row in ledger.get('categories',[]) if row['category']==name),{}) for name in ('demolition','disposal')]
        if any(row.get('status') not in covered or row.get('missing_inputs') for row in rows):
            joint_missing.append('BUILDING_EXPECTED_JOINT_DEMOLITION_DISPOSAL_COVERAGE_INCOMPLETE')
        joint_missing.extend(code for row in rows for code in row.get('missing_inputs',[]))
        if any(row.get('status')=='inseparable_joint_charge' for row in rows) and (ledger.get('combined_demolition_disposal') or {}).get('status')!='calculated':
            joint_missing.append('BUILDING_EXPECTED_JOINT_DEMOLITION_DISPOSAL_COVERAGE_INCOMPLETE')
    if not safe:joint_missing.append('BUILDING_UNIQUE_SIX_CATEGORY_CASHFLOW_COVERAGE_NOT_BOUND')
    joint_known=_sum(joint_values) if safe and joint_values else None
    result['combined_demolition_disposal']={**presentation_amount(joint_known if not joint_missing else None,'EUR','ECO',list(dict.fromkeys(joint_missing))),
        'known_subtotal_lexeme':joint_known,'known_subtotal_display':presentation_amount(joint_known,'EUR','ECO')['display_value'],
        'amounts_enter_unique_total_once':True,'independently_separable':False}
    if not joint_values and not joint_missing:result['combined_demolition_disposal'].update(status='not_required',display_value='Not required')
    return result


def _legacy_facade_lifecycle(instances, shared):
    """Project saved disjoint rows independently; keep whole-ledger completeness separate."""
    from assessment_bounds_r1.assessment_bounds import _sum
    ledgers=[row.get('lifecycle_eco',{}) for row in instances]
    ids=[cashflow for ledger in ledgers for phase in ledger.get('phases',{}).values() for cashflow in phase.get('cashflow_ids',[])]
    refs=[ledger['result_ref'] for ledger in ledgers if ledger.get('result_ref')]
    disjoint=bool(ids) and len(ids)==len(set(ids))
    reasons=list(dict.fromkeys(reason for ledger in ledgers for reason in ledger.get('reason_codes',[])))
    if not disjoint:reasons.append('BUILDING_UNIQUE_SIX_CATEGORY_CASHFLOW_COVERAGE_NOT_BOUND')
    if any(row.get('component_allocation')=='unallocated' for row in shared):
        reasons.extend(reason for row in shared for reason in row.get('reason_codes',[]))
        reasons.append('BUILDING_SHARED_WORK_PACKAGE_COVERAGE_NOT_INCLUDED_IN_COMPONENT_LEDGERS')
    complete=bool(ledgers) and disjoint and len(refs)==len(ledgers) and not reasons and all(ledger.get('status')=='available' for ledger in ledgers)
    if not complete and not reasons:reasons.append('BUILDING_EXPECTED_SIX_CATEGORY_EVENT_COVERAGE_INCOMPLETE')
    referenced=[ledger for ledger in ledgers if ledger.get('result_ref')]
    known_ids=[cashflow for ledger in referenced for phase in ledger.get('phases',{}).values() for cashflow in phase.get('cashflow_ids',[])]
    known_disjoint=bool(known_ids) and len(known_ids)==len(set(known_ids))
    known=[ledger.get('known_subtotal_lexeme') for ledger in referenced if ledger.get('known_subtotal_lexeme') is not None]
    result={'status':'available' if complete else 'unknown','cost_scope':'scoped_lcc_without_repair','study_period_years':50,
        'source_evidence':list({digest(item):copy.deepcopy(item) for ledger in ledgers for item in ledger.get('source_evidence',[])}.values()),
        'value_basis':'present_value','reason_codes':list(dict.fromkeys(reasons)),'result_refs':refs,
        'value_lexeme':_sum([ledger['value_lexeme'] for ledger in ledgers]) if complete else None,
        'known_subtotal_lexeme':_sum(known) if known and known_disjoint else None,'known_subtotal_scope':'saved_component_cashflows_only_shared_unallocated_packages_excluded',
        'categories':[],'phases':{},'shared_building_work_packages':copy.deepcopy(shared)}
    scope_gaps=[] if ledgers and len(refs)==len(ledgers) else ['BUILDING_COMPONENT_SAVED_LIFECYCLE_RESULT_NOT_AVAILABLE']
    for phase in ('Construction','Replacement','Maintenance','End_of_life'):
        amounts=[]
        for ledger in ledgers:
            amount=ledger.get('phases',{}).get(phase,{})
            if ledger.get('result_ref') and ledger.get('phase_coverage',{}).get(phase,{}).get('status')=='not_required':
                amount={'status':'not_required','reason_codes':[]}
            amounts.append(amount)
        missing=list(scope_gaps)
        if any(not amount for amount in amounts):missing.append('BUILDING_SAVED_PHASE_ROW_NOT_AVAILABLE:'+phase)
        missing.extend(code for amount in amounts for code in amount.get('reason_codes',[]))
        not_required=bool(amounts) and not missing and all(amount.get('status')=='not_required' for amount in amounts)
        if not disjoint and not not_required:missing.append('BUILDING_UNIQUE_SIX_CATEGORY_CASHFLOW_COVERAGE_NOT_BOUND')
        phase_complete=bool(amounts) and not missing and all(amount.get('status')=='not_required' or
            (amount.get('status')=='available' and amount.get('value_lexeme') is not None) for amount in amounts)
        values=[amount['value_lexeme'] for amount in amounts if amount.get('status')=='available' and amount.get('value_lexeme') is not None]
        subtotal_values=[(amount.get('known_subtotal_lexeme') if amount.get('known_subtotal_lexeme') is not None else amount.get('value_lexeme')) for ledger,amount in zip(ledgers,amounts)
            if ledger.get('result_ref') and (amount.get('known_subtotal_lexeme') if amount.get('known_subtotal_lexeme') is not None else amount.get('value_lexeme')) is not None and amount.get('status')!='not_required']
        known_phase=_sum(subtotal_values) if subtotal_values and known_disjoint else None
        if not phase_complete and not missing:missing.append('BUILDING_EXPECTED_PHASE_EVENT_COVERAGE_INCOMPLETE:'+phase)
        result['phases'][phase]={**presentation_amount(_sum(values) if phase_complete and values else None,
            'EUR','ECO',list(dict.fromkeys(missing))),
            'known_subtotal_lexeme':known_phase,'known_subtotal_display':presentation_amount(known_phase,'EUR','ECO')['display_value']}
        if not_required:result['phases'][phase].update(status='not_required',display_value='Not required')
    for category in ('initial_installation','replacement_installation','maintenance','scaffolding','demolition','disposal'):
        rows=[next((row for row in ledger.get('categories',[]) if row['category']==category),{}) for ledger in ledgers]
        missing=list(scope_gaps)
        if any(not row for row in rows):missing.append('BUILDING_SAVED_CATEGORY_ROW_NOT_AVAILABLE:'+category)
        missing.extend(code for row in rows for code in row.get('missing_inputs',[]))
        not_required=bool(rows) and not missing and all(row.get('status')=='not_required' for row in rows)
        if not disjoint and not not_required:missing.append('BUILDING_UNIQUE_SIX_CATEGORY_CASHFLOW_COVERAGE_NOT_BOUND')
        category_complete=bool(rows) and not missing and all(row.get('status')=='not_required' or
            (row.get('status')=='calculated' and row.get('present_value') is not None) for row in rows)
        amounts=[row['present_value'] for row in rows if row.get('status')=='calculated' and row.get('present_value') is not None]
        value=_sum(amounts) if category_complete and amounts else None
        values=[(row.get('known_present_value_subtotal') if row.get('known_present_value_subtotal') is not None else row.get('present_value')) for ledger,row in zip(ledgers,rows)
            if ledger.get('result_ref') and (row.get('known_present_value_subtotal') if row.get('known_present_value_subtotal') is not None else row.get('present_value')) is not None and row.get('status')!='not_required']
        subtotal=_sum(values) if values and known_disjoint else None
        if not category_complete and not missing:missing.append('BUILDING_EXPECTED_CATEGORY_EVENT_COVERAGE_INCOMPLETE:'+category)
        result['categories'].append({'category':category,'status':'not_required' if not_required else 'calculated' if category_complete else 'unavailable',
            'present_value':value,'known_present_value_subtotal':subtotal,'display_status':'not_required' if not_required else 'available' if category_complete else 'unknown',
            'display_value':'Not required' if not_required else presentation_amount(value,'EUR','ECO')['display_value'],
            'known_subtotal_display':presentation_amount(subtotal,'EUR','ECO')['display_value'],
            'missing_inputs':list(dict.fromkeys(missing))})
    return result


def _project_building_metrics(view, contributions, reason, *, accepted_instance_count):
    """Original saved-contribution projection, shared by accepted inventory views."""
    from .canonical_preparation import need
    metrics=[]
    for instance in contributions:
        metric=instance['metrics']['ENV'];total=metric['total']
        metrics.append({'actual_status':total['status'],'actual_lexeme':total['value_lexeme'],
            'module_coverage':copy.deepcopy(metric.get('module_coverage',{})),
            **({'module_totals':copy.deepcopy(metric['module_totals'])} if metric.get('module_totals') else {}),
            **({'module_D_reported':copy.deepcopy(metric['module_D_reported'])} if metric.get('module_D_reported') is not None else {}),
            'result_refs':copy.deepcopy(metric.get('result_refs',[])),'source_evidence':copy.deepcopy(metric.get('source_evidence',[])),
            **({'bounded_recipe':metric['bounded_recipe']} if metric.get('bounded_recipe') else {})})
    aggregate=_aggregate(metrics,'ENV',permitted=True,reason=reason)
    partial=[]
    for instance in contributions:
        metric=instance['metrics']['ENV']
        amount=metric['total'] if metric['total']['status']=='available' else metric.get('known_subtotal',{})
        partial.append({'actual_status':amount.get('status'),'actual_lexeme':amount.get('value_lexeme')})
    aggregate['known_subtotal_lexeme']=_aggregate(partial,'ENV',permitted=True,
        reason=reason)['known_subtotal_lexeme']
    view['building']['metrics']['ENV']=_metric(aggregate,'ENV',building=True)
    view['building']['metrics']['ENV']['known_subtotal']=presentation_amount(aggregate['known_subtotal_lexeme'],'kgCO2eq','ENV')
    bounded = next((metric['bounded_recipe'] for metric in metrics if 'bounded_recipe' in metric), None)
    if bounded and aggregate['known_subtotal_lexeme'] is not None:
        view['building']['metrics']['ENV']['bounded_recipe'] = bounded
    view['building']['env_intensity_sum']=building_env_intensity_sum(contributions,accepted_instance_count=accepted_instance_count)
    shared={digest(item):copy.deepcopy(item) for instance in contributions for item in instance.get('lifecycle_eco',{}).get('shared_building_work_packages',[])}
    unique={}
    for item in shared.values():
        key=digest(item.get('building_work_package_result_ref') or item)
        need(key not in unique or unique[key]==item,'BUILDING_SHARED_PACKAGE_PROJECTION_CONFLICT')
        unique[key]=item
    ledger=project_facade_lifecycle(contributions,list(unique.values()))
    view['building']['lifecycle_eco']=ledger
    cost=_amount(ledger.get('value_lexeme'),ledger['reason_codes'],ledger['result_refs'])
    cost['source_evidence']=copy.deepcopy(ledger['source_evidence'])
    view['building']['metrics']['ECO']=_metric(cost,'ECO',building=True)
    view['building']['metrics']['ECO']['known_subtotal']=presentation_amount(ledger.get('known_subtotal_lexeme'),'EUR','ECO')
    return aggregate,ledger


def _project_slot_scaffolding(instances, packages):
    for index, instance in enumerate(instances):
        uid = instance['instance_id']
        slots = []
        for slot in instance.get('slots', []):
            coverage = slot.get('lifecycle_eco_coverage')
            if not coverage or not coverage.get('schedule_ref'):
                slots.append(slot)
                continue
            references = []
            categories = coverage['categories']
            phases = coverage['phases']
            replacement_years = {Decimal(str(entry['event_year'])) for entry in phases['Replacement']['entries']
                if entry.get('event_year') is not None and entry['status'] != 'not_required'}
            for dependencies, events in packages:
                dependency = dependencies.get(uid) or {}
                schedule = next((row for row in dependency.get('material_schedules', []) if row['slot_id'] == slot['slot_id']), {})
                if (dependency.get('native_identity') != instance.get('identity_binding') or not schedule
                        or schedule['schedule_sha256'] != coverage['schedule_ref']['schedule_sha256']):
                    continue
                for (kind, year), rows in events.items():
                    if kind == 'replacement' and year not in replacement_years:
                        continue
                    references.extend({**row, 'coverage_refs':[{'component_instance_id':uid, 'slot_id':slot['slot_id'],
                        'slot_instance_id':slot.get('slot_instance_id')}]} for row in rows)
            if references:
                covered_years = {Decimal(str(row['event_year'])) for row in references if row['event_kind'] == 'replacement'}
                scaffold = [row for row in references if row['event_kind'] == 'initial_installation']
                complete = bool(scaffold) and replacement_years <= covered_years
                categories = [row if row['category'] != 'scaffolding' else {'category':'scaffolding',
                    **_coverage_cell(references if complete else [*references, *(entry for entry in row['entries']
                        if entry['status'] == 'unknown')])} for row in categories]
                phases = {name:{**cell, 'entries':[*(entry for entry in cell['entries'] if entry['owner_level'] != 'project'),
                    *(row for row in references
                    if row['event_kind'] == PHASES[name])]} for name, cell in phases.items()}
                slot = {**slot, 'lifecycle_eco_coverage':{**coverage, 'categories':categories, 'phases':phases}}
            slots.append(slot)
        if any(old is not new for old, new in zip(instance.get('slots', []), slots)):
            instances[index] = {**instance, 'slots':slots}


def _scaffolding_display_basis(facts, ledger):
    quantity = facts.get('quantity') or {}
    kit = facts.get('selected_scaffold_kit_ref') or {}
    weeks = {}
    for flow in ledger.get('cashflows', []):
        if (flow.get('category') == 'scaffolding' and flow.get('purpose') == 'main_lcc'
                and flow.get('status') == 'calculated' and 'scaffold_rental' in flow.get('operations', ())
                and flow.get('event_kind') in ('initial_installation', 'replacement')
                and flow.get('duration_weeks') is not None):
            weeks.setdefault(flow['event_kind'], set()).add(str(flow['duration_weeks']))
    return {
        'kit_id': kit.get('permanent_id'), 'kit_record_version': kit.get('record_version'),
        'facade_area': presentation_amount(quantity.get('area_lexeme'), 'm2', 'ECO')
            if quantity.get('status') == 'available' and quantity.get('unit') == 'm2' else None,
        'rental_weeks': {phase: sorted(values) for phase, values in weeks.items()},
    }


def project_shared_building_contributions(view, envelope, model_ref):
    """Exact separate original building ledger; no component allocation or resums."""
    from .canonical_preparation import need
    need(type(envelope) is dict and envelope.get('schema_version')=='mas-current-building-work-package-contributions/1.0'
        and envelope.get('accepted_model_ref')==model_ref,'BUILDING_CONTRIBUTION_CURRENT_MODEL_BINDING')
    refs=[];display=[];resolved=[];slot_packages=[]
    for item in envelope['contributions']:
        saved=item['original_saved_result'];result=saved['result'];task=item['task_ref']
        need(digest(result)==saved['result_sha256'] and result.get('result_id')==saved['result_id']
            and result['input_sha256']==task['input_sha256'] and result['scope']==task['scope']
            and result['facts']['scope']==task['scope'],'BUILDING_CONTRIBUTION_ORIGINAL_RESULT_BINDING')
        need(all(task['scope'][key]==model_ref['scope'][key] for key in
            ('project_id','assessment_session_id','native_document_unique_id')),'BUILDING_CONTRIBUTION_PROJECT_DOCUMENT_BINDING')
        result_ref={key:saved[key] for key in ('result_id','result_sha256')}
        need(result_ref not in refs,'BUILDING_CONTRIBUTION_DUPLICATE_RESULT')
        refs.append(result_ref)
        facts=result['facts'];ledger=facts.get('cashflow_result') or {};summary=ledger.get('cost_summary') or {}
        total=summary.get('total') or {};missing=list(total.get('missing_inputs') or [])
        complete=total.get('status')=='calculated' and total.get('present_value') is not None and not missing
        lifecycle=_lifecycle({'qualified_cashflow_result':ledger if summary else None,'cashflow_result_ref':result_ref},
            {'result_refs':[result_ref]})
        for phase,coverage in ledger.get('phase_coverage',{}).items():
            if phase in lifecycle['phases'] and coverage.get('status')=='not_required':
                lifecycle['phases'][phase]={**presentation_amount(None,'EUR','ECO'),
                    'status':'not_required','display_value':'Not required','reason_codes':[],
                    'not_required_source_ref':copy.deepcopy(result_ref)}
        allocation_reason='SHARED_BUILDING_SCAFFOLD_COST_NOT_ALLOCATED_TO_COMPONENT'
        scoped_reasons=list(dict.fromkeys([*facts.get('reason_codes',[]),*missing,*item.get('reason_codes',[])]))
        covered=item.get('facade_schedule_binding',{}).get('replacement_event_coverage')=='complete_declared_building_facade_schedule'
        dependencies = item.get('facade_schedule_binding', {}).get('facade_dependencies') or {}
        if dependencies and ledger.get('cost_attribution', {}).get('level') == 'project':
            events = {}
            for index, flow in enumerate(ledger['cashflows']):
                if (flow.get('category') != 'scaffolding' or flow.get('purpose') != 'main_lcc'
                        or flow.get('event_kind') not in ('initial_installation', 'replacement')
                        or (flow['event_kind'] == 'replacement' and not covered)
                        or flow.get('status') != 'calculated' or flow.get('present_value') is None or flow.get('missing_inputs')
                        or not flow.get('coverage')):
                    continue
                event_key = flow['event_kind'], Decimal(str(flow['event_year']))
                events.setdefault(event_key, []).append({'status':'shared', 'categories':['scaffolding'],
                    'owner_level':'project', 'event_kind':flow['event_kind'], 'event_year':flow['event_year'],
                    'event_id':flow['event_id'], 'cashflow_id':flow['cashflow_id'], 'operations':copy.deepcopy(flow['operations']),
                    'service_id':flow['service_id'], 'service_version':flow['service_version'],
                    'use_id':flow['use_id'], 'use_version':flow['use_version'], 'duration_weeks':flow['duration_weeks'],
                    'billing_quantity':copy.deepcopy(flow['billed_native_quantity']), 'source_refs':copy.deepcopy(flow['source_refs']),
                    'result_ref':{**result_ref, 'json_pointer':'/facts/cashflow_result/cashflows/' + str(index)}})
            slot_packages.append((dependencies, {event:rows for event, rows in events.items()
                if {operation for row in rows for operation in row['operations']} == SCAFFOLD_REQUIRED}))
        older=copy.deepcopy(item.get('superseded_construction_result_refs',[])) if covered else []
        if covered and 'BUILDING_FACADE_REPLACEMENT_EVENT_COVERAGE_NOT_BOUND' not in facts.get('reason_codes',[]):resolved.extend(older)
        display.append({'scope_grain':'building_work_package','label':'Building scaffolding work package',
            'status':item.get('status',envelope['status']),'result_ref':result_ref,'scope':copy.deepcopy(task['scope']),
            'present_value':presentation_amount(total.get('present_value') if complete else None,'EUR','ECO',missing),
            'known_subtotal':presentation_amount(total.get('known_present_value_subtotal'),'EUR','ECO'),
            'phases':copy.deepcopy(lifecycle['phases']),'reason_codes':[code for code in scoped_reasons if code!=allocation_reason],
            'allocation_reason_codes':[code for code in scoped_reasons if code==allocation_reason],
            'replacement_coverage':'complete_declared_building_facade_schedule' if covered else 'not_bound',
            'source_evidence':copy.deepcopy(ledger.get('source_evidence',[])),
            'scaffolding_basis':_scaffolding_display_basis(facts, ledger),
            'superseded_construction_result_refs':older,'component_allocation':'unallocated',
            'full_building_LCC_claimed':False,'amount_added_to_component_subtotal':False,
            'lifecycle_eco':copy.deepcopy(lifecycle),'attribution_level':'project'})
        if ledger.get('replacement_event_policy'):
            category_values = {}
            for flow in ledger['cashflows']:
                category = flow.get('component_category_attribution')
                if (category and flow.get('category') == 'scaffolding' and flow.get('purpose') == 'main_lcc'
                        and flow.get('event_kind') == 'replacement' and flow.get('status') == 'calculated'
                        and flow.get('present_value') is not None and not flow.get('missing_inputs')):
                    need(category in ('external_wall','window','roof'), 'SCAFFOLD_REPORT_CATEGORY_INVALID')
                    category_values.setdefault(category, []).append(Decimal(str(flow['present_value'])))
            display[-1]['replacement_category_amounts'] = {
                category:presentation_amount(_aggregate([
                    {'actual_status':'available','actual_lexeme':str(value)} for value in values
                ], 'ECO', permitted=True, reason='REPORT_KNOWN_DATA_ONLY')['known_subtotal_lexeme'],'EUR','ECO')
                for category,values in category_values.items()}
            display[-1]['replacement_event_policy'] = ledger['replacement_event_policy']
    view['building']['shared_work_package_contributions']=copy.deepcopy(envelope)
    view['building']['shared_work_package_contribution_basis']='separate_original_building_ledger_no_component_allocation'
    view['building']['shared_work_package_display']={'status':envelope['status'],'items':display,
        'reason_codes':copy.deepcopy(envelope.get('reason_codes',[])),
        'resolved_historical_construction_result_refs':resolved}
    view.setdefault('assessment_coverage',{})['shared_work_package_result_refs']=refs
    included=set(view['included_instance_ids']) if view.get('scientific_scope') is not None else None
    instances=[row for row in view.get('component_instances',[]) if (row['instance_id'] in included if included is not None
        else row.get('assessment_scope')!='geometry_only_excluded_from_assessment')]
    if instances and any(row['lifecycle_eco'].get('cost_attribution') for row in display):
        ledger=project_facade_lifecycle(instances,display,superseded_refs=resolved)
        view['building']['lifecycle_eco']=ledger
        amount=_amount(ledger['value_lexeme'],ledger['reason_codes'],ledger['result_refs'])
        amount['source_evidence']=copy.deepcopy(ledger['source_evidence'])
        view['building']['metrics']['ECO']=_metric(amount,'ECO',building=True)
        view['building']['metrics']['ECO']['known_subtotal']=presentation_amount(ledger.get('known_subtotal_lexeme'),'EUR','ECO')
    if slot_packages:
        _project_slot_scaffolding(view.get('component_instances', []), slot_packages)
    return view


def _model_component_gap(component, obj, scope):
    """An old prepared/result view cannot replace accepted current-model state."""
    identity=component.get('identity_binding',{});expected=obj['identity_binding']
    if identity.get('document_id')!=scope['native_document_unique_id']:
        return 'CURRENT_MODEL_COMPONENT_DOCUMENT_MISMATCH'
    if (component.get('instance_id')!=obj['instance_id'] or identity.get('element_unique_id')!=obj['instance_id']
            or component.get('component_id')!=obj['component_id']):
        return 'CURRENT_MODEL_COMPONENT_INSTANCE_MISMATCH'
    if not identity.get('version_id') or str(identity['version_id']).lower()!=str(expected.get('version_id','')).lower():
        return 'CURRENT_MODEL_COMPONENT_NATIVE_VERSION_MISMATCH'
    preparation=component.get('preparation_ref',{}).get('scope',{})
    if any(preparation.get(key)!=scope.get(key) for key in
            ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')):
        return 'CURRENT_MODEL_COMPONENT_PREPARATION_SCOPE_MISMATCH'
    if (preparation.get('component_instance_id')!=obj['instance_id'] or
            preparation.get('component_category')!=obj['component_id'] or
            not preparation.get('snapshot_id') or preparation['snapshot_id']!=component.get('context_binding',{}).get('snapshot_id')):
        return 'CURRENT_MODEL_COMPONENT_PREPARATION_SNAPSHOT_MISMATCH'
    return None


def _accepted_layer_thickness(obj, slot_id, *, native=None):
    """Display an unambiguous captured layer width; never qualify scientific input."""
    bindings=[row for row in obj['material_bindings'] if type(row.get('physical_binding')) is dict
        and row['physical_binding'].get('canonical_slot_id')==slot_id]
    missing=lambda reason: {**_thickness(None),'reason_codes':[reason]}
    if obj.get('component_id') == 'window' and native is not None:
        # Glazing is a declared assembly, not a Revit compound-structure layer.
        slots=[row for row in native['slots'] if row['canonical_slot_id']==slot_id]
        reasons=[gap['reason_code'] for gap in native['input_gaps']]
        if reasons:return {**_thickness(None), 'reason_codes':reasons}
        if len(slots)!=1:return missing('NATIVE_LAYER_SLOT_BINDING_NOT_UNIQUE')
        width=slots[0]['thickness_si']
        return {**_thickness(width), 'source':'accepted_native_glazing_declaration',
            'native_material_identity':copy.deepcopy(slots[0]['material']),
            'native_width':copy.deepcopy(width),'scientific_input_qualified':False}
    if len(bindings)!=1:return missing('NATIVE_LAYER_SLOT_BINDING_NOT_UNIQUE')
    material=bindings[0].get('material',{})
    keys=('unique_id','element_id','version_guid')
    if any(material.get(key) in (None,'') for key in keys):
        return missing('NATIVE_LAYER_MATERIAL_IDENTITY_UNAVAILABLE')
    same=lambda row: type(row) is dict and all(row.get(key)==material[key] for key in keys)
    same_uid=lambda row: type(row) is dict and row.get('unique_id')==material['unique_id']
    if sum(same_uid(row.get('material',{})) for row in obj['material_bindings'])!=1:
        return missing('NATIVE_LAYER_MATERIAL_BINDING_NOT_UNIQUE')
    layers=obj.get('native_observation',{}).get('compound_structure',{}).get('layers',[])
    matches=[row for row in layers if same_uid(row.get('material',{}))]
    if len(matches)!=1 or not same(matches[0].get('material',{})):
        return missing('NATIVE_LAYER_MATERIAL_MATCH_NOT_UNIQUE')
    layer=matches[0];width=layer.get('width') or {};si=width.get('si') or {}
    if ('si' not in width and obj.get('native_observation',{}).get('schema_version')
            == 'mas-native-component-observation/1.0'):
        si={'unit':width.get('unit'),'lexeme':width.get('value_lexeme')}
    try:value=Decimal(si.get('lexeme','NaN'))
    except (ValueError,ArithmeticError,TypeError):value=Decimal('NaN')
    if (width.get('status')!='available' or si.get('unit')!='m' or type(si.get('lexeme')) is not str
            or not value.is_finite() or value<0):
        return missing('NATIVE_LAYER_SI_WIDTH_UNAVAILABLE')
    return {**_thickness(si),'source':'accepted_native_compound_layer',
        'native_layer_index':layer.get('native_index'),'native_material_identity':copy.deepcopy(material),
        'native_width':copy.deepcopy(width),'scientific_input_qualified':False}


def _model_display_labels(objects, catalogue):
    """Label accepted identities without interpreting native names or changing scope."""
    component_labels = {'foundation': 'Foundation', 'external_wall': 'External wall',
        'internal_wall': 'Internal wall', 'floor': 'Floor', 'roof': 'Roof', 'window': 'Window glazing'}
    native_labels = {-2000011: 'Wall', -2000023: 'Door', -2000032: 'Floor', -2000151: 'Generic model',
        -2000160: 'Room context', -2000171: 'Curtain wall mullion', -2000321: 'Curtain wall grid'}
    result, ordinals = {}, {}
    for obj in sorted(objects, key=lambda item: item['instance_id']):
        native = obj['native_category']
        native_label = native_labels.get(native.get('id') if isinstance(native, dict) else None, 'Physical object')
        category = obj['component_id']
        assessed_group = category in catalogue['main_components'] and obj['assessment_scope'] != 'geometry_only_excluded_from_assessment'
        group = category if assessed_group else 'native_context'
        label = component_labels.get(category, category.replace('_', ' ').capitalize()) if assessed_group else native_label
        key = (group, label)
        ordinal = ordinals.get(key, 0) + 1
        ordinals[key] = ordinal
        result[obj['instance_id']] = {'display_name': f'{label} {ordinal:02d}', 'display_group': group,
            'display_ordinal': ordinal, 'native_category_display_name': native_label, 'source_display_name': obj['display_name']}
    return result


def project_glazing_groups(view):
    """Project native opening totals once; member billing and saved results remain intact."""
    from .catalogue.capture_selection import validate_glazing_groups
    from assessment_bounds_r1.assessment_bounds import _sum
    groups=(view.get('selection_scope') or {}).get('glazing_groups',[])
    instances=view['component_instances'];by_id={row['instance_id']:row for row in instances}
    validate_glazing_groups(instances,groups)
    result=[]
    for definition in groups:
        members=[by_id[uid] for uid in definition['instance_ids']]
        complete=definition['status']=='complete'
        group={**copy.deepcopy(definition),'metrics':{},'slots':[],
            'model_binding':{'accepted_model_ref':copy.deepcopy(view['accepted_model_ref']),'snapshot_id':view['snapshot_id']},
            'quantity_basis':'sum_of_native_member_reference_areas',
            'billing_basis':'each_member_retains_its_source_price_and_quantity'}
        areas=[row['metrics']['ENV'].get('reference_area') for row in members]
        area=None
        if complete and all(item and item.get('unit')=='m2' and Decimal(item['value_lexeme'])>0 for item in areas):
            area={'basis':'sum_of_nonoverlapping_formal_component_reference_areas','unit':'m2',
                'value_lexeme':_sum([item['value_lexeme'] for item in areas]),
                'member_area_bindings':[{'instance_id':row['instance_id'],'area':copy.deepcopy(item)} for row,item in zip(members,areas)]}
        for domain in ('ENV','ECO'):
            amounts=[]
            for row,member_area in zip(members,areas):
                metric=row['metrics'][domain];total=metric['total']
                amount=_amount(total.get('value_lexeme') if total.get('status')=='available' else None,
                    metric.get('reason_codes',[]),metric.get('result_refs',[]))
                bounds=metric.get('range') or {}
                if domain=='ENV' and member_area and bounds.get('status')=='available':
                    with localcontext() as ctx:
                        ctx.prec=80
                        amount.update(range_status='available',reference_set_policy='qualified_comparable_reference_set_with_explicit_exclusions',
                            **{key:format(Decimal(bounds[key])*Decimal(member_area['value_lexeme']),'f') for key in ('lower_lexeme','upper_lexeme')})
                amounts.append(amount)
            aggregate=_aggregate(amounts,domain,permitted=complete,reason='GLAZING_OPENING_MEMBER_COVERAGE_INCOMPLETE')
            group['metrics'][domain]=_metric(aggregate,domain,area)
            group['metrics'][domain]['known_subtotal']=presentation_amount(aggregate['known_subtotal_lexeme'],
                'kgCO2eq' if domain=='ENV' else 'EUR',domain)
        ledger=project_facade_lifecycle(members,[],attributable_only=True)
        if ledger.get('cost_attribution'):
            ledger['cost_attribution']={'schema_version':'mas-eco-cost-attribution/1.0','level':'component',
                'component_own_lifecycle':True,'project_shared_included':False,
                'member_instance_ids':copy.deepcopy(definition['instance_ids'])}
        if not complete:
            ledger.update(status='unknown',value_lexeme=None,
                reason_codes=[*ledger.get('reason_codes',[]),'GLAZING_OPENING_MEMBER_COVERAGE_INCOMPLETE'])
        group['lifecycle_eco']=ledger
        cost=_amount(ledger.get('value_lexeme'),ledger.get('reason_codes',[]),ledger.get('result_refs',[]))
        group['metrics']['ECO']=_metric(cost,'ECO',area)
        group['metrics']['ECO']['known_subtotal']=presentation_amount(ledger.get('known_subtotal_lexeme'),'EUR','ECO')
        group['slots']=[{'slot_id':'window_glazing','display_name':'Window glazing',
            'metrics':copy.deepcopy(group['metrics']),
            'member_contributions':[{'instance_id':row['instance_id'],'slot_id':slot['slot_id'],
                'installation_service':copy.deepcopy(slot.get('installation_service'))}
                for row in members for slot in row.get('slots',[]) if slot['slot_id']=='window_glazing']}]
        slot=group['slots'][0]
        actual_slots=[slot for member in members for slot in member.get('slots',[]) if slot['slot_id']=='window_glazing']
        for key in ('material_id','thickness_display','registered_dimensions'):
            values=[item.get(key) for item in actual_slots]
            if len(values)==len(members) and values and all(item==values[0] for item in values):slot[key]=copy.deepcopy(values[0])
        services=[item.get('installation_service') or {} for item in actual_slots]
        charges=[_amount((item.get('initial_amount') or {}).get('value_lexeme')
            if (item.get('initial_amount') or {}).get('status')=='available' else None,
            item.get('reason_codes',[]),item.get('result_refs',[])) for item in services]
        initial=_aggregate(charges,'ECO',permitted=complete and len(charges)==len(members),
            reason='GLAZING_OPENING_INSTALLATION_MEMBER_COVERAGE_INCOMPLETE')
        amount=initial.get('actual_lexeme')
        from .unified_assessment import _divide
        slot['installation_service']={'schema_version':'mas-slot-installation-service-view/1.0',
            'attribution_level':'material_slot','event_kind':'initial_installation',
            'status':'available' if amount is not None else 'unknown','cost_scope':'initial_installed_service_only',
            'full_lifecycle_cost_claimed':False,'reference_area':copy.deepcopy(area),
            'initial_amount':presentation_amount(amount,'EUR','ECO',initial['reason_codes']),
            'initial_intensity':presentation_amount(_divide(amount,area['value_lexeme']) if area and amount is not None else None,'EUR/m2 BE','ECO'),
            'net_unit_price':presentation_amount(None,'EUR','ECO',['MEMBER_SPECIFIC_PRICES_RETAINED']),
            'billing_quantity':presentation_amount(None,None,'ECO',['MEMBER_SPECIFIC_BILLING_QUANTITIES_RETAINED']),
            'reason_codes':initial['reason_codes'],'result_refs':initial['result_refs'],
            'source_refs':list({digest(ref):ref for item in services for ref in item.get('source_refs',[])}.values())}
        result.append(group)
        for member in members:member['group_id']=definition['group_id']
    view['groups']=result
    # Absolute totals and cashflows still use leaves; the display index uses opening units.
    if result and view.get('building',{}).get('env_intensity_sum') is not None:
        included=set(view.get('included_instance_ids',[]))
        eligible=[group for group in result if set(group['instance_ids'])<=included]
        grouped={uid for group in eligible for uid in group['instance_ids']}
        units=[row for row in instances if row['instance_id'] in included-grouped]
        units.extend({**group,'instance_id':group['group_id']} for group in eligible)
        view['building']['env_intensity_sum']=building_env_intensity_sum(units,accepted_instance_count=len(units))
    return view


def project_model(model, model_ref, catalogue, component_views, gaps, actions, *, scientific_scope=None,
                  geometry_cache=None, verified_model_ref=None, as_document=False, instance_cache=None,
                  changed_instance_ids=(), object_indexes=None):
    """Pure current-model projection; geometry and saved science have separate lifetimes."""
    from .canonical_preparation import need
    scope=model['scope'];objects=model['objects'];ids=[row['instance_id'] for row in objects]
    # Only the serial in-progress publisher supplies its entry-verified immutable model.
    exact=digest(model)==model_ref['input_sha256'] if verified_model_ref is None else verified_model_ref==model_ref
    need(model.get('schema_version')=='mas-canonical-accepted-model-snapshot/1.0'
        and model_ref['scope']==scope and exact
        and scope['catalogue_ref']==catalogue['selected_ref'], 'EXACT_ACCEPTED_CURRENT_MODEL_REF_REQUIRED')
    need(len(ids)==len(set(ids)) and all(type(uid) is str and uid for uid in ids),
        'CURRENT_MODEL_EXACT_INSTANCE_INVENTORY_REQUIRED')
    included = None if scientific_scope is None else set(scientific_scope['instance_ids'])
    labels = _model_display_labels(objects, catalogue)
    selection=model.get('selection_scope')
    if selection is not None:
        need(selection.get('schema_version')=='mas-native-selection-scope/1.0'
            and selection.get('kind') in ('selected_elements','entire_building')
            and selection.get('instance_ids')==sorted(ids)
            and model.get('scope_kind')==('explicit_bounded_building' if selection['kind']=='entire_building' else 'explicit_selected_objects')
            and selection.get('confirmation')==('explicit_building_inventory' if selection['kind']=='entire_building' else 'explicit_selected_inventory'),
            'CURRENT_MODEL_ACCEPTED_SELECTION_SCOPE_MISMATCH')
    kind=selection['kind'] if selection is not None else 'selected_elements'
    category_counts={key:sum(obj['component_id']==key for obj in objects) for key in catalogue['main_components']}
    summary={'kind':kind,'label':'Entire building' if kind=='entire_building' else 'Selected elements',
        'object_count':len(ids),'instance_ids':sorted(ids),'category_counts':category_counts,
        'unclassified_count':sum(obj['component_id'] is None for obj in objects),
        'gaps':copy.deepcopy(model.get('selection_gaps',[])),'legacy_scope':selection is None}
    from .catalogue.capture_selection import scope_inventory_summary
    summary['assessment_inventory']=scope_inventory_summary(objects,catalogue['main_components'],(selection or {}).get('glazing_groups',[]))
    context={'snapshot_id':scope['snapshot_id'],'assessment_session_id':scope['assessment_session_id']}
    unknown=lambda codes,domain: _metric(_amount(None,codes,context=context),domain)
    instances=[];contributions=[];geometries={};rejected=[]
    spatial_display_excluded_count=0
    for obj in objects:
        uid=obj['instance_id'];identity=obj['identity_binding'];category=obj['component_id']
        need(identity['document_id']==scope['native_document_unique_id'] and identity['element_unique_id']==uid
            and (category is None or category in catalogue['main_components']), 'CURRENT_MODEL_NATIVE_OBJECT_IDENTITY_REQUIRED')
        excluded=obj['assessment_scope']=='geometry_only_excluded_from_assessment'
        background=included is not None and uid not in included
        cached = instance_cache.get(uid) if instance_cache is not None and uid not in changed_instance_ids else None
        if cached is not None:
            instance, rejection, spatial = cached
            if rejection is not None:
                rejected.append(rejection)
            spatial_display_excluded_count += spatial
            if instance['geometry']['status'] == 'available':
                pin = instance['geometry']['sha256']
                geometries[pin] = geometry_cache[uid][0]
            if not excluded and not background:
                contributions.append(instance)
            instances.append(instance)
            continue
        codes=gaps.get(uid,[]);codes=[codes] if type(codes) is str else list(codes)
        component=component_views.get(uid)
        rejection = None
        if component is not None:
            gap=_model_component_gap(component,obj,scope)
            if gap:
                codes.append(gap)
                rejection = {'instance_id':uid,'reason':gap,'preparation_ref':copy.deepcopy(component.get('preparation_ref')),
                    'saved_result':copy.deepcopy(component.get('saved_result'))}
                rejected.append(rejection)
                component=None
        if excluded:codes.append('GEOMETRY_ONLY_CONTEXT_EXCLUDED_FROM_ASSESSMENT')
        if background:codes.append('OUTSIDE_SIX_CATEGORY_SCIENTIFIC_SCOPE')
        if category is None:codes.append('CATALOGUE_COMPONENT_NOT_BOUND')
        if component is None:
            reason=codes or ['CURRENT_MODEL_NOT_ASSESSED']
            instance={'instance_id':uid,'component_id':category,'slots':[],
                'metrics':{domain:unknown(reason,domain) for domain in ('ENV','ECO')}}
            bindings=obj['material_bindings']
            display_native=None
            from .catalogue.canonical_capture import optional_slots
            if category=='window' or (category and not excluded and not background and optional_slots(catalogue,category)):
                from .component_native_inputs import _assessment_native_inputs
                display_native=_assessment_native_inputs(model,obj,catalogue,verified_model_ref=model_ref,
                    **({'object_index': object_indexes[uid]} if object_indexes is not None else {}))
            absent = (display_native or {}).get('not_applicable_slot_ids', [])
            if absent:
                instance['not_applicable_slot_ids'] = absent
            for definition in catalogue['material_slots']:
                if definition['slot_id'] in absent:
                    continue
                if definition['main_component_id']!=category:continue
                matches=[row['physical_binding'] for row in bindings if type(row.get('physical_binding')) is dict
                    and row['physical_binding'].get('canonical_slot_id')==definition['slot_id']]
                binding=matches[0] if len(matches)==1 else None
                material=binding.get('library_identity') if binding else None
                from .catalogue.canonical_capture import portable_material_reference
                try:captured=portable_material_reference(binding,catalogue) if binding else None
                except ValueError:captured=None
                slot_codes=reason if material or captured else ['CURRENT_MODEL_MATERIAL_BINDING_NOT_AVAILABLE']
                instance['slots'].append({'slot_id':definition['slot_id'],'display_name':definition['display_name'],
                    'slot_instance_id':None,'material_id':captured['permanent_id'] if captured else material.get('permanent_object_id') if material else None,
                    **({'captured_material_record_ref':{key:captured[key] for key in ('permanent_id','record_version')}} if captured else {}),
                    'option_identity':copy.deepcopy(material),'binding_status':'not_assessed' if material or captured else 'unavailable',
                    'thickness':_accepted_layer_thickness(obj,definition['slot_id'],native=display_native),
                    'metrics':{domain:unknown(slot_codes,domain) for domain in ('ENV','ECO')}})
        else:instance=copy.deepcopy(component)
        instance.update(instance_id=uid,component_id=category,**labels[uid],
            identity_binding=copy.deepcopy(identity),native_category=copy.deepcopy(obj['native_category']),
            material_bindings=copy.deepcopy(obj['material_bindings']),assessment_scope=obj['assessment_scope'],
            model_binding={'accepted_model_ref':copy.deepcopy(model_ref),'snapshot_id':scope['snapshot_id']},
            reason_codes=list(dict.fromkeys([*obj['reason_codes'],*codes])))
        if 'native_observation' in obj:instance['native_observation']=copy.deepcopy(obj['native_observation'])
        instance['assessment_context_binding']=copy.deepcopy(instance.get('context_binding'))
        instance['context_binding']=copy.deepcopy(context)
        mismatched=[]
        for slot in instance['slots']:
            slot['display_name']=slot_display_name(slot['slot_id'],slot.get('display_name',slot['slot_id']))
            if slot.get('dimension_comparison',{}).get('status')=='mismatch':
                mismatched.append(slot['slot_id']);slot['binding_status']='mismatch'
                slot['metrics']={domain:unknown(['MATERIAL_REGISTERED_DIMENSION_MISMATCH'],domain) for domain in ('ENV','ECO')}
            slot['display_state']='material_mismatch' if slot.get('binding_status')=='mismatch' else 'partial' if instance.get('saved_domain_results') and not instance.get('saved_result') else 'not_assessed' if not instance.get('saved_result') else 'saved'
        if mismatched:
            for domain in ('ENV','ECO'):
                original=instance['metrics'].get(domain,{})
                metric=unknown(['MATERIAL_REGISTERED_DIMENSION_MISMATCH'],domain)
                if original.get('total',{}).get('status')!='available' and original.get('known_subtotal',{}).get('status')=='available':
                    metric['known_subtotal']=copy.deepcopy(original['known_subtotal'])
                instance['metrics'][domain]=metric
            if instance.get('lifecycle_eco',{}).get('status')=='available':
                instance['lifecycle_eco']={'status':'unknown','reason_codes':['MATERIAL_REGISTERED_DIMENSION_MISMATCH'],
                    'result_ref':copy.deepcopy(instance.get('saved_result')),'known_subtotal_lexeme':None}
        instance['display_state']='material_mismatch' if mismatched else 'partial' if instance.get('saved_domain_results') and not instance.get('saved_result') else 'not_assessed' if not instance.get('saved_result') else 'saved'
        geometry=obj['geometry']
        native_category=obj['native_category']
        spatial = isinstance(native_category,dict) and native_category.get('id')==NATIVE_ROOMS_CATEGORY_ID
        if spatial:
            spatial_display_excluded_count+=1
            instance['geometry']={'status':'not_applicable',
                'reason_codes':['NATIVE_SPATIAL_CONTEXT_EXCLUDED_FROM_PHYSICAL_DISPLAY']}
        elif geometry and geometry.get('triangles'):
            cached=geometry_cache.get(uid) if geometry_cache is not None else None
            if cached is None:
                payload=copy.deepcopy(geometry)
                payload.update(snapshot_id=scope['snapshot_id'],project_id=scope['project_id'],
                    assessment_session_id=scope['assessment_session_id'],document_id=scope['native_document_unique_id'],
                    instance_id=uid,native_identity_binding=copy.deepcopy(identity),accepted_model_ref=copy.deepcopy(model_ref))
                raw=canonical(payload);sha=hashlib.sha256(raw).hexdigest()
                descriptor={'status':'available','endpoint':'/api/assessment/geometry/'+sha+'.json',
                    'sha256':sha,'bytes':len(raw),'snapshot_id':scope['snapshot_id'],'document_id':scope['native_document_unique_id'],
                    'project_id':scope['project_id'],'assessment_session_id':scope['assessment_session_id'],'instance_id':uid,
                    'native_identity_binding':copy.deepcopy(identity)}
                if geometry_cache is not None:geometry_cache[uid]=(raw,descriptor)
            else:raw,descriptor=cached
            geometries[descriptor['sha256']]=raw
            instance['geometry']=copy.deepcopy(descriptor)
        else:instance['geometry']={'status':'missing','reason_codes':['NATIVE_GEOMETRY_NOT_AVAILABLE']}
        if excluded:
            instance['metrics']={domain:unknown(['GEOMETRY_ONLY_CONTEXT_EXCLUDED_FROM_ASSESSMENT'],domain) for domain in ('ENV','ECO')}
        if instance_cache is not None:
            instance_cache[uid] = instance, rejection, spatial
        if not excluded and not background:contributions.append(instance)
        instances.append(instance)
    scope_description=(summary['label']+' · '+str(len(ids))+' accepted objects. Inspection does not change this saved Run/Analyze scope. '
        'Shared building packages remain separate; incomplete coverage keeps totals unavailable.')
    if included is not None:
        scope_description+=f' Scientific scope covers {len(included)} objects. {len(ids)-len(included)} background objects are outside scientific totals.'
    if spatial_display_excluded_count:
        summary['spatial_display_excluded_count']=spatial_display_excluded_count
        scope_description+=f' {spatial_display_excluded_count} spatial context records excluded from physical display.'
    view={'schema_version':'mas-assessment-view/1.0','status':'available',
        'project_id':scope['project_id'],'assessment_session_id':scope['assessment_session_id'],
        'native_document_unique_id':scope['native_document_unique_id'],'snapshot_id':scope['snapshot_id'],
        'project_name':model.get('display_name') or 'Current project','snapshot_display_name':'Accepted current model',
        'catalogue':display_catalogue(catalogue),'component_instances':instances,'groups':[],
        'building':{'display_name':summary['label'],'metrics':{},
            'scope_description':scope_description},
        'current_model':{'status':'accepted','ref':copy.deepcopy(model_ref),'scope':copy.deepcopy(scope),'selection_scope':copy.deepcopy(selection),
            'native_document':{key:copy.deepcopy(model.get('source_packet',{}).get('native_expectation_after',{}).get(key))
                for key in ('document_unique_id','document_version_guid','document_is_modified')}},
        'selection_scope':copy.deepcopy(selection),'selection_summary':summary,
        'accepted_model_ref':copy.deepcopy(model_ref),
        'saved_result':None,'actions':copy.deepcopy(actions),'workflow_path':'path_a',
        'history':{'status':'separate','model_refs':[],'rejected_component_results':rejected,'result_refs':[]},
        'read_starts_calculation':False,'publication_read':{'source':'existing_original_owner_publication','geometry_separate':True},
        'optimization':{'formal_search_runtime_enabled':False,'LLM_execution_enabled':False},
        'scope_completeness':{'accepted_model_inventory':True,'building_total_available':False}}
    if scientific_scope is not None:view['scientific_scope']=copy.deepcopy(scientific_scope)
    aggregate,ledger=_project_building_metrics(view,contributions,'CURRENT_MODEL_ASSESSMENT_COVERAGE_INCOMPLETE',
        accepted_instance_count=len(objects) if included is None else len(included))
    partial_domains=any(row.get('saved_domain_results') and not row.get('saved_result') for row in (instances if included is None else contributions))
    complete=aggregate['actual_status']=='available' and ledger['status']=='available' and not partial_domains
    view['scope_completeness'].update(assessed_scope_totals_available=complete,
        full_model_snapshot=False,building_total_available=kind=='entire_building' and complete and not summary['gaps'])
    view['assessment_status']='not_assessed' if not any(row.get('saved_result') or row.get('saved_domain_results') for row in (instances if included is None else contributions)) else 'available' if complete else 'partial'
    view['included_instance_ids']=[row['instance_id'] for row in contributions]
    view['building']['scope_binding']={'scope_kind':'accepted_model_snapshot','accepted_model_ref':copy.deepcopy(model_ref),
        'scope':copy.deepcopy(scope),'selection_scope':copy.deepcopy(selection),'component_snapshots':[{key:copy.deepcopy(row.get(key)) for key in
            ('instance_id','preparation_ref','saved_result','assessment_context_binding', *(['saved_domain_results'] if row.get('saved_domain_results') else []))} for row in contributions]}
    return (view if as_document else canonical(view)),geometries
