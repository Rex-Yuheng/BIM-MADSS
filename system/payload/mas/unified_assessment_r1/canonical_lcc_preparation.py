"""Original native/event/service preparation, with canonical identity transport."""
from copy import deepcopy
from fractions import Fraction
import re
from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme, digest, need
from .canonical_lcc_contracts import RELATIVE_EVENT_SET, TEXT
from .numeric_comparison import quantities_agree, quantity_records_agree

def native_quantity_candidate(task, tokens, source_unit):
    """Notation aliases only; a quantity candidate is not a qualified measurement."""
    unit={"m²":"m2","m³":"m3"}.get(source_unit,source_unit)
    values=[task["quantities"].get(token,{}).get(unit) for token in tokens]
    if unit not in ("m2","m3","m","kg","t","piece") or not values or any(
            value is None or value.get("unit") != unit for value in values):return None
    return {"value":lexeme(sum((decimal(value["value"]) for value in values),Fraction(0))),"unit":source_unit}

def derive_service_scope(*,task,objects,service,event_kind,event_id,bound_token,event_tokens=None,event_year=None):
    """One distinct terminal service over exact physical members and final cohorts."""
    use=service["service_use"]
    if 'companion_rule' in service:
        from .canonical_service_rules import project_rule
        if service['companion_rule']['scope_classification']['pricing_grain']=='material_layer':return None
        choices=[]
        for row in task.get('condition_bindings',[]):
            if row.get('use_id')!=use['use_id'] or row.get('use_version')!=use['use_version'] or row.get('event_id')!=event_id:continue
            tokens=row.get('object_tokens',[])
            if not tokens or len(set(tokens))!=len(tokens) or not set(tokens)<=set(objects):continue
            proof,gap=project_rule(task=task,objects=objects,service=service,event_kind=event_kind,event_id=event_id,tokens=tokens)
            if gap is not None:continue
            # Source grains remain whole_wall/complete_system. No invented
            # material version or flattened layer subject is introduced.
            primary=[token for token in tokens if objects[token]['subject']['canonical_slot_id'] in
                service['companion_rule']['scope_classification']['primary_roles']]
            if len(primary)!=1:continue
            subject={key:deepcopy(value) for key,value in objects[primary[0]]['subject'].items()
                if key in ('object_id','grain','material_class_id','location_id','system_token','thickness_m','substrate_id')}
            subject['grain']=service['companion_rule']['scope_classification']['pricing_grain']
            subject['material_class_id']=service['material_correspondences'][primary[0]]['semantic_attributes']['material_class_id']
            system=row.get('fields',{}).get('system_class_id')
            if system is not None:subject['system_token']=system['value']
            token=bound_token('service-scope',{'freeze_ref':task['freeze_ref'],'event_id':event_id,
                'rule_ref':service['companion_rule_ref'],'binding':proof['binding']})
            subject['object_id']=token
            choices.append({'service_scope_token':token,'subject':subject,'object_tokens':sorted(tokens),
                'frozen_input_ref':deepcopy(task['frozen_input_ref']),'source_refs':deepcopy(row['source_refs']),
                'companion_rule_binding':proof,'material_bindings':{t:deepcopy(objects[t]['material_binding']) for t in tokens},
                'terminal_batch_bindings':deepcopy(row['outgoing_batch_ids']) if event_kind=='terminal' else {},
                'outgoing_batch_bindings':deepcopy(row['outgoing_batch_ids']) if event_kind=='replacement' else {}})
        return choices[0] if len(choices)==1 else None
    uploaded = service.get('uploaded_removal_projection')
    groups=[row for row in use["subject_conditions"] if row.get("grain")=="service"]
    if (event_kind not in use['allowed_event_kinds'] or len(groups) != 1 or
        (uploaded is None and (event_kind != 'terminal' or set(use['operations']) != {'demolition','disposal'}))):
        return None
    applicability = (uploaded or {}).get('applicability')
    subject = {'grain':'service'}
    if applicability is not None:
        from .canonical_service_rules import scoped_removal_members
        exiting = event_tokens if event_tokens is not None else task['terminal_batches'] if event_kind == 'terminal' else ()
        tokens = scoped_removal_members(applicability, {key:row['subject'] for key,row in objects.items()}, exiting)
        if tokens is None:
            return None
    else:
        required=groups[0].get("permanent_ids",[])
        identities=[(row.get("id"),row.get("version")) for row in required]
        if not identities or len(set(identities))!=len(identities):return None
        tokens=[]
        for identity in identities:
            rows=[token for token,value in objects.items() if (value["subject"].get("permanent_id"),
                value["subject"].get("object_version"))==identity]
            if len(rows)!=1:return None
            tokens+=rows
        tokens=sorted(tokens)
        subject['member_refs']=[{"id":key,"version":version} for key,version in sorted(identities)]
    if uploaded and applicability is None and set(tokens) != set(uploaded['sub_component_types']):return None
    if event_tokens is not None and not set(tokens) <= set(event_tokens):return None
    batches = (task['terminal_batches'] if event_kind == 'terminal' else
               next((workpack['outgoing_batch_ids'] for workpack in task['workpacks']
                     if workpack['objects'] == event_tokens and event_id == 'lcc-frozen-project-event:' + digest({
                         'freeze': task['freeze_ref'], 'kind': event_kind, 'year': workpack['event']['year']})), {}))
    if any(token not in batches for token in tokens):return None
    measure = scoped_group_quantity(task,tokens,service,event_kind=event_kind,event_id=event_id,
                                    event_year=event_year,exiting=batches)
    quantity = ({key:measure[key] for key in ('value','unit')} if measure is not None else service_quantity(task,tokens,service))
    if quantity is None:return None
    batches={token:batches[token] for token in tokens}
    scope=bound_token("service-scope",{"freeze_ref":task["freeze_ref"],"event_id":event_id,
        "use_id":use["use_id"],"use_version":use["use_version"],
        **({'applicability':applicability} if applicability is not None else {'members':subject['member_refs']}),
        "physical_members":tokens,"terminal_batches":batches,"quantity":quantity})
    return {"service_scope_token":scope,"subject":dict(subject,object_id=scope),"object_tokens":tokens,
        'terminal_batch_bindings': batches if event_kind == 'terminal' else {},
        **({'outgoing_batch_bindings': batches} if event_kind == 'replacement' else {}),
        **({'_prepared_measurement':measure} if measure is not None else {}),
        "frozen_input_ref":deepcopy(task["frozen_input_ref"]),"source_refs":[deepcopy(task["frozen_input_ref"])]}


def service_quantity(task, tokens, service):
    unit = service['price_fact']['quantity_unit']
    marker = service.get('uploaded_removal_projection')
    if marker is None:
        return native_quantity_candidate(task, tokens, unit)
    basis = marker['quantity_basis']
    if (basis == 'source_native_measured' and len(tokens) == 1 or
        basis == 'sum_frozen_native_volumes' and unit == 'm3') and 'source_native_measured' in service['service_use']['allowed_quantity_bases']:
        return native_quantity_candidate(task, tokens, unit)
    if basis == 'single_shared_native_area' and unit == 'm2':
        from .lifecycle_event_scope import project_area
        measured = project_area(task, tokens, service)
        if measured is not None:
            return {'value': measured['value'], 'unit': unit}
    return None

def native_project_condition(*,task,objects,line,use,condition):
    """Resolve only a declared native thickness predicate; coats/patches/method stay unknown."""
    if condition["condition_id"]!=use["use_id"]+".source_maximum_plaster_thickness":return None
    limits=[row["maximum_thickness_m"] for row in use["subject_conditions"] if row.get("maximum_thickness_m") is not None]
    measured=[objects[token]["subject"].get("thickness_m") for token in line["object_tokens"]]
    if len(set(limits))!=1 or not measured or any(value is None for value in measured):return None
    if "frozen_native_measurement" not in condition["allowed_evidence_bases"]:return None
    return {"state":"known","actual":{"value":all(decimal(value)<=decimal(limits[0]) for value in measured),"unit":None},
        "evidence_basis":"frozen_native_measurement","source_refs":[deepcopy(task["frozen_input_ref"])]}


def removal_event_scope(task, tokens, *, event_id, exiting):
    if not all(exiting.get(token) for token in tokens):
        return None
    keys = ('project_id','assessment_session_id','component_instance_id')
    scope = {key: task['freeze_ref'].get(key) for key in keys}
    if not all(scope.values()) or not task.get('input_snapshot_id') or not task.get('scenario_ref'):
        return None
    batches = {token: exiting[token] for token in tokens}
    return {**scope, 'snapshot_id':task['input_snapshot_id'], 'scenario_ref':deepcopy(task['scenario_ref']),
        'event_id':event_id, 'workzone_id':'native-removal-workzone:' + digest({
            'freeze_ref':task['freeze_ref'], 'event_id':event_id, 'covered_slots':tokens, 'batches':batches}),
        'outgoing_batch_ids':batches}


def removal_work_scope(task, tokens, service, *, event_id, exiting, measurement=None):
    """Bind accepted model scope, actual outgoing batches and one native billing quantity."""
    quantity = ({key:measurement[key] for key in ('value','unit')} if measurement is not None else service_quantity(task,tokens,service))
    scope = removal_event_scope(task,tokens,event_id=event_id,exiting=exiting)
    return {**scope, 'native_billing_quantity':quantity} if scope is not None and quantity is not None else None


def _scoped_project_removal_choices(task,tokens,*,event_kind,event_year,scope):
    if scope is None:
        return []
    project_scope={**scope,'snapshot_id':task.get('accepted_model_snapshot_id',scope['snapshot_id'])}
    return [row for row in task.get('uploaded_removal_choices',())
          if row['instance_id']==scope['component_instance_id'] and row['slot_ids']==tokens
          and row['event_kind']==event_kind and row['event_year']==event_year
          and all(quantity_records_agree(row['scope_binding'].get(key),value) if key=='native_billing_quantity'
                  else row['scope_binding'].get(key)==value for key,value in project_scope.items())]


def project_removal_choice(task,tokens,service,*,event_kind,event_year,scope):
    use=service['service_use']
    reference=service.get('pool_source_refs',{}).get('service_use')
    if reference is None:
        return None
    identity={key:use[key] for key in ('use_id','use_version')}
    rows=[row for row in _scoped_project_removal_choices(task,tokens,
          event_kind=event_kind,event_year=event_year,scope=scope)
          if row['service_use_ref']==reference and row['use_identity']==identity]
    return rows[0] if len(rows)==1 else None


def _selected_uploaded_removal_choices(task,choices,*,kind,year,event_id,exiting):
    """A saved exact work choice resolves overlap without changing qualification."""
    selected=set()
    for _,service,scope in choices:
        if not service.get('uploaded_removal_projection'):
            continue
        tokens=sorted(scope['object_tokens'])
        actual=removal_work_scope(task,tokens,service,event_id=event_id,exiting=exiting,
                                  measurement=scope.get('_prepared_measurement'))
        for row in _scoped_project_removal_choices(task,tokens,event_kind=kind,event_year=year,scope=actual):
            selected.add((digest(row['service_use_ref']),digest(row['use_identity'])))
    if not selected:
        return choices
    return [row for row in choices if
            (digest(row[1].get('pool_source_refs',{}).get('service_use')),
             digest({key:row[1]['service_use'][key] for key in ('use_id','use_version')})) in selected]


def _prefer_inclusive_upper_boundary(choices, objects):
    """At a shared endpoint, prefer the qualified interval ending there.

    This ranks already eligible quotes; it never widens a source interval or
    resolves unrelated overlaps by price, identity or iteration order.
    """
    from .numeric_comparison import compare_conversion_boundary
    endpoints = []
    for _, service, scope in choices:
        lower, upper = set(), set()
        rule = (service.get('uploaded_removal_projection') or {}).get('applicability') or {}
        for member in rule.get('members', []):
            token = member['slot_id']
            if token not in scope['object_tokens'] or token not in objects:
                continue
            condition = member['subject_condition']
            for dimension in ('thickness_m', 'width_m'):
                actual = objects[token]['subject'].get(dimension)
                if actual is None:
                    continue
                for prefix, found in (('minimum_', lower), ('maximum_', upper)):
                    limit = condition.get(prefix + dimension)
                    if limit is None or (prefix == 'minimum_' and
                            condition.get('minimum_thickness_exclusive') and dimension == 'thickness_m'):
                        continue
                    if compare_conversion_boundary(decimal(actual), decimal(limit), 'equals'):
                        found.add((token, dimension, decimal(limit)))
        endpoints.append((lower, upper))
    # A point interval or a tie between upper bounds has no automatic winner.
    losers = {i for i, (lower, upper) in enumerate(endpoints)
              if any((lower - upper) & (other_upper - other_lower)
                     for j, (other_lower, other_upper) in enumerate(endpoints) if i != j)}
    remaining = [row for i, row in enumerate(choices) if i not in losers]
    return remaining or choices


_PRIMARY_ORDER = ('core_structure', 'loadbearing_structure', 'screed', 'waterproofing', 'insulation', 'surface',
                  'glazing', 'exterior_finish', 'covering', 'upper_finish', 'interior_finish', 'finish_side_a',
                  'finish_side_b', 'underside_finish')


def _primary_layer(tokens):
    """The layer a multi-layer rule is filed under (rule-coding spec, main-layer order)."""
    ranked = sorted(tokens, key=lambda t: next((i for i, part in enumerate(_PRIMARY_ORDER) if t.endswith(part)),
                                               len(_PRIMARY_ORDER)))
    return ranked[0] if ranked else None


def _prefer_specific(choices):
    """Priority levels 2-4 of the rule-coding spec, applied to quotes already eligible for the same layers.

    2. Revit-measured quantity before a project approximation.
    3. Fewer early-default requirements.
    4. More own clauses on the primary layer (the more specific quote; owner decision 2026-11-24).
    A tie after level 4 stays ambiguous and is reported, never resolved by price or order.
    """
    from .qualified_facts import service_scope_rule, condition_rule

    def measured(row):
        return (row[1].get('uploaded_removal_projection') or {}).get('quantity_basis') != 'explicit_project_approximation'

    def defaults(row):
        # Only requirements a default alone can meet count (default_only_requirements). A condition with
        # its own fact clauses is decided by facts; the method-selection condition is abolished by the spec
        # (choosing the method is the result of this ranking, not an input to it).
        use = row[1]['service_use']
        container = (row[1].get('uploaded_removal_projection') or {}).get('condition_rules') or {}
        ruled = set()
        for entry in container.get('uses', []):
            if (entry['use_id'], entry['use_version']) == (use['use_id'], use['use_version']):
                ruled |= set(entry.get('conditions', {}))
        return sum(1 for (use_id, cond), (kind, _d, _n) in early_estimate_conditions.items()
                   if use_id == use['use_id'] and kind == 'early_default'
                   and cond not in ruled and cond != 'exact_work_method_selected')

    def clauses(row):
        _, service, scope = row
        primary = _primary_layer(scope['object_tokens'])
        count = 0
        rules = [service_scope_rule(service)]
        container = (service.get('uploaded_removal_projection') or {}).get('condition_rules') or {}
        use = service['service_use']
        for entry in container.get('uses', []):
            if (entry['use_id'], entry['use_version']) == (use['use_id'], use['use_version']):
                rules.extend(entry.get('conditions', {}).values())
        seen = set()
        for rule in rules:
            for branch in ((rule or {}).get('any') or [rule or {}]):
                for clause in branch.get('all', []):
                    key = (clause.get('fact'), clause.get('operator'), repr(clause.get('expected')))
                    if clause.get('target') == primary and key not in seen:
                        seen.add(key)
                        count += 1
        applicability = (service.get('uploaded_removal_projection') or {}).get('applicability') or {}
        for member in applicability.get('members', []):
            if member.get('slot_id') == primary:
                count += len([k for k in (member.get('subject_condition') or {}) if k != 'grain'])
        return count

    for key, best in ((measured, max), (defaults, min), (clauses, max)):
        if len(choices) < 2:
            break
        scores = [key(row) for row in choices]
        target = best(scores)
        choices = [row for row, score in zip(choices, scores) if score == target]
    return choices


def scoped_group_quantity(task, tokens, service, *, event_kind, event_id, event_year, exiting):
    """Resolve one saved quantity over the exact workzone and outgoing cohorts."""
    marker = service.get('uploaded_removal_projection') or {}
    quantity_basis=marker.get('quantity_basis')
    if quantity_basis not in ('source_native_group_measured','explicit_project_approximation'):
        return None
    use = service['service_use']
    ref = service.get('pool_source_refs',{}).get('service_use')
    scope = removal_event_scope(task,tokens,event_id=event_id,exiting=exiting)
    basis='explicit_project_approximation' if quantity_basis=='explicit_project_approximation' else 'source_native_measured'
    if scope is None or ref is None or basis not in use['allowed_quantity_bases']:
        return None
    if basis=='explicit_project_approximation':
        row=project_removal_choice(task,tokens,service,event_kind=event_kind,event_year=event_year,scope=scope)
        if row is None or not row.get('declaration_ref'):
            # Early-estimate policy: the owner-approved group measurement is the sum of the
            # exiting members' own Revit layer volumes (quantity_default rows).
            quantity = (early_estimate_group_volume(task, tokens, service)
                        or early_estimate_group_area(task, tokens, service))
            if quantity is None:
                return None
            return {**quantity, 'measurement_basis':basis, 'measurement_rule_ref':deepcopy(use['measurement_rule_ref']),
                    'source_refs':[deepcopy(early_estimate_conditions_ref), deepcopy(task['frozen_input_ref'])],
                    '_early_estimate':True}
        quantity=row['scope_binding']['native_billing_quantity']
        source_refs=[row['declaration_ref']]
        if row['conditions'].get('group_measurement') == {'value':'sum_native_layer_volumes','unit':None}:
            if not matches_layer_volumes(task,tokens,service,row):
                return None
            source_refs.append(task['frozen_input_ref'])
    else:
        rows = [row for row in task.get('condition_bindings',[]) if all(row.get(key)==value for key,value in scope.items())
            and row.get('event_kind') == event_kind and row.get('selected_service_use_ref') == ref
            and row.get('use_id') == use['use_id'] and row.get('use_version') == use['use_version']
            and row.get('object_tokens') == tokens and row.get('quantity_evidence_basis') == 'frozen_native_measurement'
            and row.get('measurement_rule_ref') == use['measurement_rule_ref'] and row.get('quantity_source_refs')]
        if not rows:
            choice=project_removal_choice(task,tokens,service,event_kind=event_kind,event_year=event_year,scope=scope)
            measured=reviewed_group_quantity(task,tokens,service,choice)
            if measured is None and choice is None:
                # Early-estimate rule (audit 2026-11-24): an m² group position over the stacked
                # layers of one floor, slab or roof is billed once on their common Revit area.
                area=(early_estimate_group_area(task,tokens,service)
                      or early_estimate_group_volume(task,tokens,service))
                if area is not None:
                    return {**area,'measurement_basis':basis,'measurement_rule_ref':deepcopy(use['measurement_rule_ref']),
                            'source_refs':[deepcopy(early_estimate_conditions_ref),deepcopy(task['frozen_input_ref'])],
                            '_early_estimate':True}
            return measured
        if len(rows) != 1:
            return None
        row=rows[0]
        quantity=row.get('native_billing_quantity')
        source_refs=row['quantity_source_refs']
    if type(quantity) is not dict or set(quantity) != {'value','unit'} or quantity['unit'] != service['price_fact']['quantity_unit']:
        return None
    try:
        if decimal(quantity['value']) <= 0:
            return None
    except (ValueError, TypeError, ArithmeticError):
        return None
    return {**quantity,'measurement_basis':basis,
        'measurement_rule_ref':deepcopy(use['measurement_rule_ref']), 'source_refs':deepcopy(source_refs)}


def early_estimate_group_area(task, tokens, service):
    """One shared plan area for an m² position over stacked horizontal layers (floor, slab, roof).
    Every exiting layer's own Revit area must agree; faces are never summed."""
    # Walls too: the layers of one wall share its face, so their own Revit areas agree (never summed).
    if service['price_fact']['quantity_unit'] != 'm2' or not tokens:
        return None
    values = [task['quantities'].get(token, {}).get('m2') for token in tokens]
    if any(value is None or value.get('unit') != 'm2' for value in values):
        return None
    first = values[0]['value']
    if not all(quantities_agree(first, value['value']) for value in values[1:]):
        return None
    try:
        if decimal(first) <= 0:
            return None
    except (ValueError, TypeError, ArithmeticError):
        return None
    return {'value': first, 'unit': 'm2'}


def early_estimate_group_volume(task, tokens, service):
    # Quantity method of every m3 rule (rule scope.quantity.method = sum_native_layer_volumes): the
    # exiting members' own Revit layer volumes, summed.
    if service['price_fact']['quantity_unit'] != 'm3' or not tokens:
        return None
    quantity = native_quantity_candidate(task, tokens, 'm3')
    try:
        if quantity is None or decimal(quantity['value']) <= 0:
            return None
    except (ValueError, TypeError, ArithmeticError):
        return None
    return {'value': quantity['value'], 'unit': 'm3'}


def _coarsest_first(viable):
    """Rule (data side R10 / owner principle): when services of different granularity match the same
    exiting layers, the coarsest one whose conditions are all met takes its layers first (whole
    component, then sub-component group, then a single layer). Layers it took are not priced again and
    are not an overlap. Services of equal granularity keep their own rules (mutual exclusion, ambiguity)."""
    # Priority level 1 of the rule-coding spec ("the most components with complete cost"): among the
    # unambiguous quotes, take the disjoint combination that covers the most exiting layers; between
    # equally complete combinations, fewer and therefore coarser quotes win. A greedy coarsest-first
    # pass could strand a layer (a three-layer quote taking the screed its insulation needs).
    def keys_of(group):
        members, operations = group
        return frozenset((token, operation) for token in members for operation in operations)
    unique = sorted((g for g, choices in viable.items() if len(choices) == 1), key=lambda g: (-len(g[0]), g))
    best = (-1, 0, ())
    def search(index, taken, used, count):
        nonlocal best
        score = (len(used), -count)
        if score > best[:2]:
            best = (len(used), -count, tuple(taken))
        if index == len(unique) or len(used) + sum(len(keys_of(g)) for g in unique[index:]) <= best[0]:
            return
        group = unique[index]
        keys = keys_of(group)
        if not keys & used:
            search(index + 1, taken + [group], used | keys, count + 1)
        search(index + 1, taken, used, count)
    if len(unique) <= 24:
        search(0, [], frozenset(), 0)
        chosen = list(best[2])
    else:
        chosen, claimed = [], set()
        for group in unique:
            if not keys_of(group) & claimed:
                chosen.append(group)
                claimed |= keys_of(group)
    claimed = set().union(*(keys_of(g) for g in chosen)) if chosen else set()
    kept = {g: viable[g] for g in chosen}
    for group, choices in viable.items():
        if len(choices) != 1 and not keys_of(group) & claimed:
            kept[group] = choices
    return kept


def _joint_trace(task, event_id, viable, overlap=None):
    """Test diagnostics (rebind.debug): which services competed for one event's members."""
    from .normal_pool_lifecycle import _rebind_trace
    _rebind_trace((task.get('freeze_ref') or {}).get('component_instance_id'), 'joint_overlap' if overlap else 'joint_ambiguous',
                  event_id=event_id, overlap=overlap,
                  candidates=[{'members': list(members), 'operations': list(operations),
                               'services': [service['service_use']['service_id'] for _, service, _ in choices]}
                              for (members, operations), choices in viable.items()])


def early_estimate_condition(use, required, bases, *, measure=None):
    """An owner-approved early-estimate default for a detail the early stage cannot know."""
    row = early_estimate_conditions.get((use['use_id'], required['condition_id']))
    if row is None:
        return None
    kind, default, note = row
    if kind == 'quantity_default':
        if default == 'sum_native_layer_volumes' and not (measure or {}).get('_early_estimate'):
            return None
        default = True
    if type(default) is not bool:
        return None
    basis = next((b for b in ('explicit_project_declaration', 'reviewed_project_evidence', 'frozen_native_measurement')
                  if b in bases), None)
    if basis is None:
        return None
    return {'state':'known', 'actual':{'value':default, 'unit':None}, 'evidence_basis':basis,
            'source_refs':[deepcopy(early_estimate_conditions_ref)],
            'reason':('Early-estimate assumption: ' + ' '.join(str(note).split()))[:256]}


def matches_layer_volumes(task, tokens, service, choice):
    """One reviewed m³ rate over the disjoint exiting layers of the selected Use."""
    marker=service['uploaded_removal_projection']
    review=choice.get('project_review') or {}
    if (service['price_fact']['quantity_unit']!='m3' or len(tokens)<2 or len(tokens)!=len(set(tokens))
            or set(tokens)!=set(marker['sub_component_types']) or set(tokens)!=set(review.get('materials',{}))):
        return False
    layers=set()
    native_materials=set()
    for token in tokens:
        profile=task.get('removal_material_profiles',{}).get(token)
        material=review['materials'][token]
        member=task.get('native_volume_observations',{}).get(token,{})
        index=member.get('bound_layer_index')
        uid=(member.get('material') or {}).get('unique_id')
        if (not profile or any(material.get(key)!=profile[1].get(key) for key in ('permanent_id','record_version'))
                or type(index) is not int or index<0 or index in layers or member.get('native_layer_indices')!=[index]
                or not uid or uid in native_materials):
            return False
        layers.add(index)
        native_materials.add(uid)
        volume=task['quantities'].get(token,{}).get('m3')
        observed=member.get('volume') or {}
        if 'si' in observed:
            from eco_functional_quantities import _validate_native_quantity
            try:
                _validate_native_quantity(observed,'m3')
            except (KeyError, TypeError, ValueError, OverflowError):
                return False
        elif observed.get('unit')!='m3':
            return False
        value=(observed.get('si') or {}).get('lexeme',observed.get('value_lexeme'))
        if (observed.get('status')!='available' or not volume or volume.get('unit')!='m3' or decimal(value)<=0):
            return False
        if not quantities_agree(value,volume['value']):
            return False
    return quantity_records_agree(native_quantity_candidate(task,tokens,'m3'),choice['scope_binding']['native_billing_quantity'])


def reviewed_group_quantity(task, tokens, service, choice):
    """Read the selected group's actual native face or disjoint layer volumes once."""
    if not choice or not choice.get('declaration_ref') or not choice.get('project_review'):
        return None
    marker = service['uploaded_removal_projection']
    from .qualified_facts import service_scope_rule
    # Measuring a group is separate from admitting its Use. The typed scope is
    # checked with this measurement in uploaded_removal_conditions before billing.
    if (service_scope_rule(service) is None
            and declared_role_match(marker.get('role_material_rules',{}),tokens,choice['conditions']) is not True):
        return None
    if (marker['quantity_basis']=='source_native_group_measured'
            and choice['conditions'].get('group_measurement')=={'value':'sum_native_layer_volumes','unit':None}
            and matches_layer_volumes(task,tokens,service,choice)):
        return {**native_quantity_candidate(task,tokens,'m3'),'measurement_basis':'source_native_measured',
            'measurement_rule_ref':deepcopy(service['service_use']['measurement_rule_ref']),
            'source_refs':[deepcopy(task['frozen_input_ref']),deepcopy(choice['declaration_ref'])]}
    if choice['conditions'].get('group_measurement') != {'value':'one_measured_wall_face','unit':None}:
        return None
    if (service['price_fact']['quantity_unit'] != 'm2' or marker['quantity_basis'] != 'source_native_group_measured'
            or task['freeze_ref'].get('component_category') not in ('internal_wall','external_wall')
            or len(tokens) < 2 or set(tokens) != set(task['frozen_scope']['scope_object_tokens'])
            or set(tokens) != set(marker['sub_component_types'])):
        return None
    area = task.get('native_wall_area') or {}
    native = area.get('native_source') or {}
    if (native.get('source_parameter') != 'HOST_AREA_COMPUTED' or native.get('status') != 'available'
            or native.get('unit') != 'm2' or area.get('status') != 'available' or area.get('unit') != 'm2'
            or not quantities_agree(native.get('value_lexeme'),area.get('lexeme')) or not area.get('source_pointer')):
        return None
    quantity = {'value':area['lexeme'], 'unit':'m2'}
    if not quantity_records_agree(quantity,choice['scope_binding']['native_billing_quantity']) or decimal(quantity['value']) <= 0:
        return None
    for token in tokens:
        member = task['quantities'].get(token,{}).get('m2')
        if not quantity_records_agree(member,quantity):
            return None
    return {**quantity, 'measurement_basis':'source_native_measured',
            'measurement_rule_ref':deepcopy(service['service_use']['measurement_rule_ref']),
            'source_refs':[deepcopy(task['frozen_input_ref']),deepcopy(choice['declaration_ref'])]}


def material_rule_fact(task, tokens, service, condition_id):
    marker = service['uploaded_removal_projection']
    rules = marker.get('role_material_rules', {})
    if not isinstance(rules, dict) or not all(isinstance(rule, dict) for rule in rules.values()):
        return None
    members = [(role, rule) for role, rule in rules.items() if rule.get('required_condition') == condition_id]
    if not members:
        return None
    refs = list(service['service_use']['source_refs'])
    for role, rule in members:
        profile = task.get('removal_material_profiles', {}).get(role)
        allowed = rule.get('allowed_classes')
        if role not in tokens or not profile or rule.get('state') != 'limited' or not isinstance(allowed,list) or not allowed:
            return None
        physical, ref = profile
        fields = rule.get('source_fields')
        if not isinstance(physical, dict) or not isinstance(fields, list) or not all(isinstance(v, str) and v for v in allowed):
            return None
        values = set()
        for spec in fields:
            if not isinstance(spec, dict) or spec.get('one_of') != allowed:
                return None
            pointer = spec.get('pointer')
            if pointer == '/data/profile/physical/Source_original_notes_de' and isinstance(spec.get('exact_label'),str):
                notes = physical.get('Source_original_notes_de')
                for line in notes.splitlines() if isinstance(notes,str) else ():
                    label, sep, value = line.partition(':')
                    if sep and label.strip() == spec['exact_label']:
                        values.add(value.strip())
            elif pointer == '/data/profile/physical/Source_technical/facts' and isinstance(spec.get('named_field'),str):
                technical = physical.get('Source_technical', {})
                if not isinstance(technical, dict) or not isinstance(technical.get('facts', []), list):
                    return None
                for fact in technical.get('facts', []):
                    if not isinstance(fact, dict):
                        return None
                    if fact.get('field') == spec['named_field'] and fact.get('source_reported') is True and isinstance(fact.get('value'),str):
                        values.add(fact['value'])
            else:
                return None
        if len(values) != 1 or not values.issubset(allowed):
            return None
        refs.append({'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']})
    return {'state':'known','actual':{'unit':None,'value':True},'evidence_basis':'frozen_native_measurement',
            'source_refs':[*refs,deepcopy(task['frozen_input_ref'])]}


def verified_glazing_removal(task, tokens, service, condition_id):
    """Resolve the V1.10 source condition using a registered build-up and one captured IGU area."""
    if condition_id != 'vf3_two_4mm_panes_and_source_size_verified' or tokens != ['window_glazing']:
        return None
    source = service.get('source_condition_text', {}).get(condition_id)
    if not isinstance(source, str):
        return None
    # The published condition has a controlled literal in this version. Unrecognised
    # wording stays unresolved. Both area bounds are read from this exact service Use.
    bounds = re.fullmatch(r'Source shows dichtstofffreier Falzraum \(Vf 3\), 2 × 4 mm and pane size '
                          r'(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?) m²\. Verify actual individual panes and rebate system\.', source)
    slot = tokens[0]
    match = task.get('glazing_build_ups', {}).get(slot, {})
    layers = match.get('actual_mm')
    profile = task.get('removal_material_profiles', {}).get(slot)
    amount = task['quantities'].get(slot, {}).get('m2')
    if not (bounds and profile and amount and amount.get('unit') == 'm2'
            and match.get('status') == 'applicable' and isinstance(layers, list) and len(layers) == 3
            and layers[::2] == [4, 4] and match.get('registered', {}).get('pane_thicknesses_mm') == ['4', '4']):
        return None
    physical, ref = profile
    facts = physical.get('Source_technical', {}).get('facts', [])
    systems = {f['value'] for f in facts if isinstance(f, dict) and isinstance(f.get('value'), str)
               and f.get('field') == f.get('object_scope') == 'Verglasungssystem'
               and f.get('source_reported') is True and not f.get('source_placeholder')}
    if systems != {'dichtstofffreier Falzraum (Vf3)'}:
        return None
    try:
        in_band = 0 < decimal(bounds[1]) <= decimal(amount.get('value'), signed=True) <= decimal(bounds[2])
    except (ValueError, TypeError, ArithmeticError):
        return None
    if not in_band:
        return None
    return {'state':'known', 'actual':{'value':True,'unit':None}, 'evidence_basis':'frozen_native_measurement',
            'source_refs':[deepcopy(task['frozen_input_ref']), *deepcopy(service['service_use']['source_refs']),
                           {'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']}]}


def declared_role_match(rules, tokens, conditions):
    """Match an exact event's declared material options and priced functions."""
    entries = {k:v for k,v in conditions.items() if k.startswith(('material_class:', 'within_function:'))}
    if not entries:
        return None
    expected = {}
    for slot in tokens:
        rule = rules.get(slot, {})
        if not isinstance(rule, dict):
            return False
        if rule.get('state') == 'limited' and isinstance(rule.get('allowed_classes'), list) and rule['allowed_classes']:
            expected['material_class:' + slot] = rule['allowed_classes']
        elif rule.get('state') != 'generic' or not rule.get('within_function'):
            return False
        if rule.get('within_function'):
            expected['within_function:' + slot] = [rule['within_function']]
    return expected.keys() == entries.keys() and all(
        entries[key].get('unit') is None and entries[key].get('value') in options
        for key, options in expected.items())


def saved_method_finding(choice, task, tokens, required):
    """A project review follows its saved event, measured extent and exact material revisions."""
    review = choice.get('project_review')
    name = required['condition_id']
    if not review or 'reviewed_project_evidence' not in required['allowed_evidence_bases']:
        return None
    if name in ('all_priced_members_exit', 'covered_members_not_already_charged', 'native_billing_scope_confirmed',
                'source_material_and_function_matches', 'exact_work_method_selected'):
        return None
    finding = review['findings'].get(name)
    if (finding is None or required['operator'] != 'equals' or type(required['expected']['value']) is not bool
            or required['expected']['unit'] is not None or set(review['materials']) != set(tokens)
            or not choice.get('declaration_ref')):
        return None
    refs = [choice['declaration_ref']]
    for token in tokens:
        profile = task.get('removal_material_profiles', {}).get(token)
        if not profile:
            return None
        _, ref = profile
        material = review['materials'][token]
        if not ref.get('sha256') or any(ref.get(k) != v for k, v in material.items()):
            return None
        refs.append({'record_id':ref['permanent_id']+'@'+ref['record_version'], 'sha256':ref['sha256']})
    # The full review remains at declaration_ref; this is only a bounded display excerpt.
    reason = ' '.join(review['observation'].split())
    limit = TEXT['maxLength']
    if len(reason) > limit:
        reason = reason[:limit - 3] + '...'
    return {'state':'known', 'actual':deepcopy(finding), 'evidence_basis':'reviewed_project_evidence',
            'source_refs':deepcopy(refs), 'reason':reason}


def uploaded_removal_conditions(task, objects, line, service, *, kind, year, event_id, exiting,
                                selecting=False, event_lines=None):
    """Read the exact Owner evidence and the scoped user declarations for this Use."""
    from .canonical_lcc_kernel import source_condition_matches
    use = service['service_use']
    requirements = use['required_conditions']
    tokens = sorted(line['object_tokens'])
    use_ref = service.get('pool_source_refs', {}).get('service_use')
    facts = task['freeze_ref']
    measure = (line.get('service_scope_binding') or line).get('_prepared_measurement')
    actual_scope = removal_work_scope(task, tokens, service, event_id=event_id, exiting=exiting, measurement=measure)
    matches = [row for row in task.get('condition_bindings', [])
               if actual_scope is not None and row.get('use_id') == use['use_id'] and row.get('use_version') == use['use_version']
               and use_ref is not None and row.get('selected_service_use_ref') == use_ref
               and row.get('event_id') == event_id and row.get('event_kind') == kind
               and task.get('scenario_ref') and task.get('input_snapshot_id')
               and row.get('scenario_ref') == task.get('scenario_ref')
               and row.get('input_snapshot_id', row.get('snapshot_id')) == task.get('input_snapshot_id')
               and row.get('workzone_id') == actual_scope['workzone_id'] and row.get('source_refs')
               and quantity_records_agree(row.get('native_billing_quantity'),actual_scope['native_billing_quantity'])
               and sorted(row.get('object_tokens', [])) == tokens
               and row.get('outgoing_batch_ids') == {slot: exiting.get(slot) for slot in tokens}
               and all(exiting.get(slot) for slot in tokens)
               and all(facts.get(key) and row.get(key) == facts[key]
                       for key in ('project_id','assessment_session_id','component_instance_id'))]
    reviewed = matches[0].get('conditions', {}) if len(matches) == 1 else {}
    declared=project_removal_choice(task,tokens,service,event_kind=kind,event_year=year,scope=actual_scope) or {}
    if not declared and actual_scope and tokens == ['window_glazing']:
        # Only the installation finding and method travel. Quantities, work zones
        # and exiting batches always come from this panel's own frozen event.
        matches = [row for row in task.get('glazing_installation_reviews', [])
                   if row['service_use_ref'] == use_ref and row['slot_ids'] == tokens
                   and row['use_identity'] == {key:use[key] for key in ('use_id','use_version')}
                   and row['event_kind'] == kind and row['event_year'] == year
                   and row['scope_binding']['scenario_ref'] == task.get('scenario_ref')]
        findings = {}
        for row in matches:
            review = row['project_review']
            inherited = {'declaration_ref':row['declaration_ref'],
                         'conditions':{key:val for key,val in row['conditions'].items() if key == 'exact_work_method_selected'},
                         'project_review':{**review, 'findings':{key:val for key,val in review['findings'].items()
                             if key == 'fixed_thermal_glazing_system_reviewed'}}}
            findings[digest([inherited['conditions'], review['project_facts'], review['materials'],
                             inherited['project_review']['findings']])] = inherited
        if len(findings) == 1:
            declared = next(iter(findings.values()))
    from .qualified_facts import condition_rule, service_scope_rule, resolve_condition, optional_service_members
    scope_rule = service_scope_rule(service)
    optional_targets = optional_service_members(service)
    role_match = None
    if scope_rule is not None:
        scope_result = resolve_condition(task, objects, tokens, scope_rule['rule'], declared=declared,
                                         measurement=measure, allowed_bases=scope_rule['allowed_evidence_bases'],
                                         optional_targets=optional_targets)
        finding = {'use_ref': deepcopy(use_ref), 'event_id': event_id, 'condition_id': 'service_use_scope',
                   'object_tokens': tokens, 'state': scope_result['condition_state'],
                   'facts': deepcopy(scope_result['fact_findings']),
                   'branches': deepcopy(scope_result.get('branch_findings', []))}
        findings = task.setdefault('structured_condition_findings', [])
        if finding not in findings:
            findings.append(finding)
        if scope_result['condition_state'] != 'satisfied':
            return {}, ['service_use_scope']
    else:
        role_match = declared_role_match(service['uploaded_removal_projection'].get('role_material_rules', {}),
                                         tokens, declared.get('conditions', {}))
        if role_match is False:
            return {}, ['source_material_and_function_matches']
    bound, missing = {}, []
    for required in requirements:
        name = required['condition_id']
        bases = required['allowed_evidence_bases']
        rule = condition_rule(service, name)
        if rule is not None:
            actual = resolve_condition(task, objects, tokens, rule, declared=declared, measurement=measure,
                                       allowed_bases=bases, optional_targets=optional_targets)
            finding = {
                'use_ref': deepcopy(use_ref), 'event_id': event_id, 'condition_id': name,
                'object_tokens': tokens, 'state': actual['condition_state'],
                'facts': deepcopy(actual['fact_findings']),
                'branches': deepcopy(actual.get('branch_findings', []))}
            findings = task.setdefault('structured_condition_findings', [])
            if finding not in findings:
                findings.append(finding)
            if actual['condition_state'] == 'missing' and actual_scope:
                early = early_estimate_condition(use, required, bases, measure=measure)
                if early is not None:
                    actual = {**early, 'condition_state': 'satisfied' if early['actual']['value'] else 'not_satisfied'}
            if (actual['state'] == 'known' and actual['source_refs']
                    and actual['evidence_basis'] in bases
                    and source_condition_matches(required, actual['actual'], evidence_basis=actual['evidence_basis'])):
                # Diagnostic findings stay on the prepared task. The arithmetic
                # kernel consumes only its closed condition-evidence contract.
                bound[name] = {key: deepcopy(actual[key]) for key in
                               ('state', 'actual', 'evidence_basis', 'source_refs', 'reason')
                               if key in actual}
            else:
                missing.append(name)
            continue
        actual = native_project_condition(task=task, objects=objects, line=line, use=use, condition=required)
        if actual_scope and 'frozen_native_measurement' in bases:
            if name == 'all_priced_members_exit':
                rule = service['uploaded_removal_projection'].get('applicability')
                if rule:
                    from .canonical_service_rules import scoped_removal_members
                    covered = scoped_removal_members(rule, {k:v['subject'] for k,v in objects.items()}, exiting)
                    if covered == tokens:
                        actual = {'state':'known','actual':{'value':True,'unit':None},
                                  'evidence_basis':'frozen_native_measurement','source_refs':[deepcopy(task['frozen_input_ref'])]}
            elif name == 'covered_members_not_already_charged':
                # Exclusivity can only be proven after all alternatives for this event are resolved.
                if selecting:
                    continue
                if event_lines is not None and any(row is line for row in event_lines):
                    unique = all(sum(token in row['object_tokens'] and op in row['operations'] for row in event_lines) == 1
                                 for token in tokens for op in use['operations'])
                    actual = {'state':'known','actual':{'value':unique,'unit':None},
                              'evidence_basis':'frozen_native_measurement','source_refs':[deepcopy(task['frozen_input_ref'])]}
            elif actual is None:
                actual = material_rule_fact(task,tokens,service,name)
                if actual is None:
                    actual = verified_glazing_removal(task,tokens,service,name)
        if actual is None and 'frozen_native_measurement' in bases and len(tokens) == 1:
            actual = native_removal_thickness(task, objects, tokens[0], service, required)
        if (actual is None and name == 'native_billing_scope_confirmed' and 'frozen_native_measurement' in bases
                and (measure is not None and measure['measurement_basis']=='source_native_measured' or len(tokens) == 1
                     and service['uploaded_removal_projection']['quantity_basis'] == 'source_native_measured'
                     and service_quantity(task,tokens,service) is not None)):
            actual = {'state':'known','actual':{'value':True,'unit':None},
                      'source_refs':deepcopy(measure['source_refs']) if measure else [deepcopy(task['frozen_input_ref'])],
                      'evidence_basis':'frozen_native_measurement'}
        if (actual is None and name == 'source_material_and_function_matches' and role_match
                and 'explicit_project_declaration' in bases):
            actual = {'state':'known','actual':{'value':True,'unit':None},'evidence_basis':'explicit_project_declaration',
                      'source_refs':[deepcopy(declared['declaration_ref'])]}
        if actual is None:
            actual = reviewed.get(name)
        if actual is None and actual_scope:
            actual = saved_method_finding(declared, task, tokens, required)
        if (actual is None and 'explicit_project_declaration' in bases
                and not (name == 'source_material_and_function_matches'
                         and service['uploaded_removal_projection'].get('role_material_rules'))
                and name in declared.get('conditions', {})):
            actual = {'state':'known','actual':deepcopy(declared['conditions'][name]),
                      'source_refs':[deepcopy(declared['declaration_ref'])],
                      'evidence_basis':'explicit_project_declaration'}
        if (actual is None and name == 'native_billing_scope_confirmed' and (measure or {}).get('_early_estimate')
                and 'frozen_native_measurement' in bases):
            # The early-estimate group volume is read only from these members' frozen Revit layers.
            actual = {'state':'known','actual':{'value':True,'unit':None},'evidence_basis':'frozen_native_measurement',
                      'source_refs':deepcopy(measure['source_refs'])}
        if actual is None and actual_scope:
            actual = early_estimate_condition(use, required, bases, measure=measure)
        valid = (type(actual) is dict and actual.get('state') == 'known' and type(actual.get('actual')) is dict
                 and set(actual['actual']) == {'value','unit'} and actual.get('evidence_basis') in bases
                 and actual.get('source_refs'))
        try:
            satisfied = valid and source_condition_matches(required, actual['actual'], evidence_basis=actual['evidence_basis'])
        except (ValueError, TypeError, ArithmeticError):
            satisfied = False
        if satisfied:
            bound[name] = deepcopy(actual)
        else:
            missing.append(name)
    return bound, missing


def native_removal_thickness(task, objects, token, service, required):
    """A declared thickness condition can use only the same member's native bound."""
    name = required['condition_id']
    limit = {'at_most':'maximum_thickness_m','at_least':'minimum_thickness_m'}.get(required['operator'])
    unit = required['expected']['unit']
    if not name.endswith('_thickness') or not limit or unit not in ('m','mm'):
        return None
    rule = service['uploaded_removal_projection'].get('applicability') or {}
    members = [row['subject_condition'] for row in rule.get('members', []) if row['slot_id'] == token]
    thickness = objects[token]['subject'].get('thickness_m')
    if len(members) != 1 or members[0].get(limit) is None or thickness is None:
        return None
    scale = 1000 if unit == 'mm' else 1
    if decimal(members[0][limit]) * scale != decimal(required['expected']['value']):
        return None
    return {'state':'known','actual':{'value':lexeme(decimal(thickness)*scale),'unit':unit},
            'source_refs':[deepcopy(task['frozen_input_ref'])], 'evidence_basis':'frozen_native_measurement'}

def native_line_binding(task, *, line, service, qualification, event_kind, event_ref, scaffolding):
    """Use exact native units once; source applicability remains the kernel's job."""
    use, fact = service["service_use"], service["price_fact"]
    if 'companion_rule' in service:
        proof=line.get('companion_rule_binding')
        if proof is None:return None
        original=proof['binding']
        quantity=proof['quantity']
        return {'quantity':deepcopy(quantity),'measurement':{**deepcopy(quantity),
            'measurement_basis':original['quantity_basis'],'measurement_rule_ref':deepcopy(use['measurement_rule_ref']),
            'source_refs':deepcopy(original['native_quantity']['source_refs'])},
            'coverage':[{'object_token':token,'scope_id':original['coverage_partition_id']+':'+token+':'+operation,
                'operations':[operation],'fraction':'1'} for token in line['object_tokens'] for operation in line['operations']]}
    unit = fact["quantity_unit"]
    native_unit={"m²":"m2","m³":"m3","m²Wo":"m2week"}.get(unit,unit)
    scaffold = set(line["operations"]) <= {"scaffold_setup", "scaffold_rental", "scaffold_dismantling",
                                          "scaffold_alteration", "scaffold_additional_service"}
    marker = service.get('uploaded_removal_projection')
    measured = (line.get('service_scope_binding') or {}).get('_prepared_measurement')
    shared_area = marker is not None and marker['quantity_basis'] == 'single_shared_native_area'
    basis = (measured['measurement_basis'] if measured is not None else
             'explicit_project_approximation' if scaffold or shared_area else 'source_native_measured')
    if basis not in use["allowed_quantity_bases"]:
        return None
    refs = [deepcopy(task['frozen_input_ref']), deepcopy(event_ref)]
    if measured is not None:
        quantity = {key:deepcopy(measured[key]) for key in ('value','unit')}
        refs = deepcopy(measured['source_refs'])
    elif scaffold:
        geometry = task["geometry"]
        if geometry is None:
            return None
        if native_unit == "m2":quantity = {"value": geometry["area_lexeme"], "unit": unit}
        elif (native_unit == "m2week" and fact["billing"]["kind"] == "once"
                and line["operations"] == ["scaffold_rental"] and type(scaffolding) is dict):
            quantity = {"value": lexeme(decimal(geometry["area_lexeme"]) * decimal(scaffolding["duration_weeks"])),
                        "unit": unit}
        else:return None
    elif shared_area:
        from .lifecycle_event_scope import project_area
        measured = project_area(task,line['object_tokens'],service)
        if measured is None:
            return None
        quantity = {'value':measured['value'],'unit':unit}
        refs = measured['source_refs']
    else:
        quantity = service_quantity(task, line['object_tokens'], service)
        if quantity is None:
            return None
    # Physical full-object work scopes are MAS-owned and exist independently of
    # Source rows. The kernel still checks each exact Use, grain, condition,
    # operation and native measurement before accepting this coverage claim.
    coverage = [{"object_token": token, "scope_id": "lcc-frozen-work-scope:" + digest({
        "freeze": task["freeze_ref"], "object": token, "operation": operation}),
        "operations": [operation], "fraction": "1"}
        for token in line["object_tokens"] for operation in line["operations"]]
    return {"quantity": quantity, "measurement": {**quantity, "measurement_basis": basis,
        "measurement_rule_ref": deepcopy(use["measurement_rule_ref"]),
        "source_refs": refs}, "coverage": coverage}

def _selected_service_matches(service, selection):
    if 'pool_service_use_ref' in selection:
        return service.get('pool_source_refs',{}).get('service_use') == selection['pool_service_use_ref']
    return service.get('retained_source_lineage',{}).get('original_use_sha256') == selection['original_use_ref']['sha256']


def prepare_events(*, task, objects, services, bound_token):
    """Return the existing relative event-set DTO for explicit save_events.

    Only unique qualified applicable choices are selected. Missing/ambiguous
    services remain reported; six requirements do not shrink to received rows.
    """
    from .canonical_lcc_kernel import _subject_matches
    from .canonical_service_rules import project_rule, correlated_provisional_eligible, scoped_removal_members
    missing = list(task["missing_inputs"])+["LCC_MAINTENANCE_REQUIRES_QUALIFIED_FIXED_B0"]
    cases = [("initial_installation", 0, sorted(objects), None)]
    cases += [("replacement", row["event"]["year"], row["objects"], row["token"]) for row in task["workpacks"]]
    cases += [("terminal", 50, sorted(task["terminal_batches"] if task.get("component_own_scope") else objects), None)]
    events = []
    for kind, year, tokens, schedule in cases:
        event_id = "lcc-frozen-project-event:" + digest({"freeze": task["freeze_ref"], "kind": kind, "year": year})
        fields = {"kind": kind, "occurrence_date": None, "payment_date": None, "study_year": None,
                  "object_tokens": tokens, "services": [], "scaffolding": None}
        if schedule is not None:
            fields["schedule_event_token"] = schedule
        operations = ["installation"] if kind == "initial_installation" else ["demolition", "disposal"] if kind == "terminal" else ["installation", "demolition", "disposal"]
        # Demolition and disposal stay one service line when the source is joint.
        assigned = set()
        grouped, conditional_gaps = {}, {}
        subjects = {key:row['subject'] for key,row in objects.items()}
        exiting = task['terminal_batches'] if kind == 'terminal' else next(
            (row['outgoing_batch_ids'] for row in task['workpacks'] if row['token'] == schedule), {})
        for service_token,service in services.items():
            if service is None or "main_lcc" not in service["service_use"]["allowed_purposes"]:continue
            scope=derive_service_scope(task=task,objects=objects,service=service,event_kind=kind,
                event_id=event_id,bound_token=bound_token,event_tokens=tokens,event_year=year)
            if scope is not None and set(scope["object_tokens"])<=set(tokens):
                if service.get('uploaded_removal_projection'):
                    _, missing_conditions = uploaded_removal_conditions(
                        task, objects, scope, service, kind=kind, year=year, event_id=event_id, exiting=exiting, selecting=True)
                    if 'window_glazing' in scope['object_tokens']:
                        from .normal_pool_lifecycle import _rebind_trace
                        _rebind_trace((task.get('freeze_ref') or {}).get('component_instance_id'), 'glazing_service',
                                      service=service['service_use']['service_id'], kind=kind, missing=list(missing_conditions or []))
                    if missing_conditions:
                        for slot in scope['object_tokens']:
                            for operation in service['service_use']['operations']:
                                conditional_gaps.setdefault((slot,operation), []).extend(
                                    'LCC_UPLOAD_CONDITION_NOT_BOUND:'+service['price_fact']['source_position']+':'+key
                                    for key in missing_conditions)
                        continue
                identity = tuple(scope["object_tokens"]), tuple(sorted(service['service_use']['operations']))
                grouped.setdefault(identity,[]).append((service_token,service,scope))
            elif kind in ('replacement','terminal'):
                marker = service.get('uploaded_removal_projection') or {}
                rule = marker.get('applicability')
                if rule is None and kind == 'terminal':
                    from .normal_pool_lifecycle import _rebind_trace
                    _rebind_trace((task.get('freeze_ref') or {}).get('component_instance_id'), 'service_scope_none',
                                  service=service['service_use']['service_id'], event_id=event_id,
                                  in_tokens=None if scope is None else sorted(scope['object_tokens']))
                if rule is not None and kind in service['service_use']['allowed_event_kinds']:
                    covered = set(marker['sub_component_types']) & set(tokens)
                    reason = ('LCC_SCOPED_SERVICE_MEASUREMENT_OR_BATCH_REQUIRED' if
                              scoped_removal_members(rule,subjects,tokens)
                              else 'LCC_SCOPED_SERVICE_LAYER_CONDITIONS_UNMET')
                    if covered:
                        from .normal_pool_lifecycle import _rebind_trace
                        _rebind_trace((task.get('freeze_ref') or {}).get('component_instance_id'), 'scoped_service_unmet',
                                      service=service['service_use']['service_id'], reason=reason, event_id=event_id,
                                      members=rule.get('members'), subjects={token: subjects.get(token) for token in sorted(covered)})
                    for token in covered:
                        for operation in service['service_use']['operations']:
                            conditional_gaps.setdefault((token,operation),[]).append(
                                reason+':'+service['service_use']['service_id'])
        viable = {}
        for (members,operations_covered),choices in grouped.items():
            choices=_selected_uploaded_removal_choices(task,choices,kind=kind,year=year,
                                                       event_id=event_id,exiting=exiting)
            selections=[row for row in task.get('selected_service_uses',[]) if row['event_kind']==kind
                and row['object_token'] in members and set(row['operations']) & set(operations_covered)]
            if selections:
                choices=[row for row in choices if all(_selected_service_matches(row[1],selected) for selected in selections)]
            if len(choices) > 1:
                choices=_prefer_inclusive_upper_boundary(choices,objects)
            if len(choices) > 1:
                choices=_prefer_specific(choices)
            if choices:
                viable[members,operations_covered]=choices
        viable = _coarsest_first(viable)
        if any(len(choices)!=1 for choices in viable.values()):
            _joint_trace(task, event_id, viable)
        for (members,operations_covered),choices in viable.items():
            if len(choices)!=1:
                missing.append("LCC_JOINT_SERVICE_AMBIGUOUS:"+event_id);continue
            service_token,service,scope=choices[0]
            ops=sorted(service["service_use"]["operations"])
            if any(set(other_members) & set(members) and
                    (set(ops) & set(other_operations)
                     or other['service_use']['service_id'] in (service.get('uploaded_removal_projection') or {}).get('mutually_exclusive_services', ())
                     or service['service_use']['service_id'] in (other.get('uploaded_removal_projection') or {}).get('mutually_exclusive_services', ()))
                    for (other_members,other_operations), other_choices in viable.items()
                    if (other_members,other_operations)!=(members,operations_covered) for _, other, _ in other_choices):
                missing.append('LCC_JOINT_SERVICE_OVERLAP:' + event_id)
                _joint_trace(task, event_id, viable, overlap=service['service_use']['service_id'])
                continue
            assigned.update((token,operation) for token in members for operation in ops)
            fields["services"].append({"line_id":event_id+":"+digest({"service":service_token,"members":members}),
                "service_token":service_token,"purpose":"main_lcc","operations":ops,"object_tokens":list(members),
                "quantity":(deepcopy(scope["companion_rule_binding"]["quantity"]) if "companion_rule_binding" in scope else
                    {key:scope['_prepared_measurement'][key] for key in ('value','unit')} if '_prepared_measurement' in scope else
                    service_quantity(task,members,service)),
                "service_scope_token":scope["service_scope_token"],
                'service_scope_binding':deepcopy(scope),
                **({'companion_rule_binding':deepcopy(scope['companion_rule_binding'])} if 'companion_rule_binding' in scope else {})})
        for token in tokens:
            for wanted in operations:
                if (token, wanted) in assigned:
                    continue
                options = [(key, value) for key, value in services.items() if value is not None
                    and kind in value["service_use"]["allowed_event_kinds"]
                    and "main_lcc" in value["service_use"]["allowed_purposes"]
                    and wanted in value["service_use"]["operations"]
                    and (not value.get('uploaded_removal_projection') or
                         (value['uploaded_removal_projection']['sub_component_types'] == [token] and
                          service_quantity(task,[token],value) is not None))
                    and (not correlated_provisional_eligible(value)
                         or token in value.get('material_correspondences', {}))
                    and (correlated_provisional_eligible(value) or all(_subject_matches(objects[token]["subject"], condition)
                            for condition in value["service_use"]["subject_conditions"]))]
                projected={}
                rejected=[]
                for key,value in options:
                    if value.get('uploaded_removal_projection'):
                        _, gaps = uploaded_removal_conditions(task, objects, {'object_tokens':[token]},
                            value, kind=kind, year=year, event_id=event_id, exiting=exiting, selecting=True)
                        if gaps:
                            projected[key] = None
                            rejected.extend('LCC_UPLOAD_CONDITION_NOT_BOUND:'+
                                value['price_fact']['source_position']+':'+condition for condition in gaps)
                        continue
                    if 'companion_rule' not in value:continue
                    proof,gap=project_rule(task=task,objects=objects,service=value,event_kind=kind,event_id=event_id,tokens=[token])
                    if gap is None:projected[key]=proof
                    else:rejected.append(gap+':'+key+':'+token)
                options=[row for row in options if (
                    row[0] in projected and projected[row[0]] is not None or
                    row[0] not in projected and 'companion_rule' not in row[1])]
                selected = [row for row in task.get("selected_service_uses", [])
                    if row["event_kind"] == kind and row["object_token"] == token and wanted in row["operations"]]
                if selected:
                    need(len(selected) == 1, "LCC_EXACT_EVENT_SERVICE_USE_SELECTION_NOT_UNIQUE")
                    selected = selected[0]
                    options = [row for row in options if _selected_service_matches(row[1],selected)]
                if kind=="initial_installation":
                    mapped=[row for row in options if row[1].get("initial_installed_facts") is not None]
                    if mapped:options=mapped
                # A single service may cover several operations. Filling one gap
                # must not add a second charge for a previously covered operation.
                nonoverlapping = [row for row in options if not any((token,operation) in assigned
                    for operation in row[1]['service_use']['operations'])]
                if options and not nonoverlapping:
                    missing.append('LCC_JOINT_SERVICE_OVERLAP:' + event_id)
                options = nonoverlapping
                if len(options) != 1:
                    if not options:
                        missing.extend(rejected)
                        missing.extend(conditional_gaps.get((token,wanted),()))
                    missing.append(("LCC_QUALIFIED_SERVICE_MISSING:" if not options else "LCC_QUALIFIED_SERVICE_AMBIGUOUS:") + kind + ":" + token + ":" + wanted)
                    continue
                key, value = options[0]
                ops = sorted(set(value["service_use"]["operations"]) & set(operations))
                if not set(ops) <= {"installation"} and not set(ops) <= {"demolition", "disposal"}:
                    missing.append("LCC_INDIVISIBLE_UNSUPPORTED_SERVICE_COMBINATION:" + key)
                    continue
                assigned.update((token, operation) for operation in ops)
                fields["services"].append({"line_id": event_id + ":" + digest({"service": key, "object": token}),
                    "service_token": key, "purpose": "main_lcc", "operations": ops,
                    "object_tokens": [token], "quantity": service_quantity(task,[token],value),
                    **({'companion_rule_binding':deepcopy(projected[key])} if key in projected else {})})
        # One joint service for several frozen objects is one native quantity,
        # never separate demolition and disposal charges or per-layer packages.
        merged = {}
        for line in fields["services"]:
            key = line["service_token"], tuple(line["operations"]), line.get('companion_rule_binding',{}).get('coverage_key')
            if key in merged:
                merged[key]["object_tokens"] += line["object_tokens"]
            else:
                merged[key] = line
        fields["services"] = list(merged.values())
        for line in fields["services"]:
            prepared = (line.get('service_scope_binding') or {}).get('_prepared_measurement')
            if 'companion_rule_binding' in line:
                line['quantity'] = deepcopy(line['companion_rule_binding']['quantity'])
            elif prepared is None:
                line['quantity'] = service_quantity(task,line['object_tokens'],services[line['service_token']])
            elif line['object_tokens'] != line['service_scope_binding']['object_tokens']:
                raise ValueError('LCC_EXACT_GROUP_MEASUREMENT_SCOPE_CHANGED')
        covered={}
        for line in fields['services']:
            proof=line.get('companion_rule_binding')
            if proof is None:continue
            for member,batch in proof['binding']['outgoing_batch_ids'].items():
                key=(member,batch)
                need(key not in covered,'LCC_RULE_OVERLAPPING_MEMBER_OR_PROCESS')
                covered[key]=line['line_id']
        if kind in ("initial_installation", "replacement") and not task.get("component_own_scope"):
            phase = "installation" if kind == "initial_installation" else "replacement"
            choices = {}
            for operation in ("scaffold_setup", "scaffold_rental", "scaffold_dismantling"):
                rows = [(key, value) for key, value in services.items() if value is not None
                    and value["service_use"]["operations"] == [operation]
                    and kind in value["service_use"]["allowed_event_kinds"]
                    and "main_lcc" in value["service_use"]["allowed_purposes"]
                    and "explicit_project_approximation" in value["service_use"]["allowed_quantity_bases"]]
                if len(rows) == 1:
                    choices[operation] = rows[0]
            systems = []
            for _, value in choices.values():
                conditions = value["service_use"]["subject_conditions"]
                exact = [row for row in conditions if row.get("grain") == "service"
                    and len(row.get("system_tokens", [])) == len(row.get("load_classes", [])) == 1
                    and row.get("minimum_width_m") is not None
                    and row.get("minimum_width_m") == row.get("maximum_width_m")]
                if len(exact) == 1:
                    row = exact[0]
                    systems.append((row["system_tokens"][0], row["load_classes"][0], row["minimum_width_m"]))
            # Existing LK4/W09 rules declare a width class, not a numeric width.
            # These are selected Source-family attributes; required-condition
            # evidence remains separately qualified at the actual event join.
            literals=[]
            for _,value in choices.values():
                use=value["service_use"]
                loads=[row["load_classes"][0] for row in use["subject_conditions"]
                    if row.get("grain")=="service" and len(row.get("load_classes",[]))==1]
                widths=[row["expected"]["value"] for row in use.get("required_conditions",[])
                    if row["condition_id"].endswith(":width_class_literal")
                    and row.get("operator")=="equals" and row.get("expected",{}).get("unit") is None]
                if len(loads)==len(widths)==1:literals.append((loads[0],widths[0]))
            literal=(len(choices)==len(literals)==3 and len(set(literals))==1)
            if len(choices)==3 and task["geometry"] is not None and (literal or len(systems)==3 and len(set(systems))==1):
                if literal:
                    load,width_class=literals[0]
                    system=bound_token("scaffold-system",{"freeze_ref":task["freeze_ref"],
                        "family":[value["service_use"]["use_id"] for _,value in choices.values()],
                        "load_class":load,"width_class_literal":width_class})
                    width_fields={"width_class_literal":width_class}
                else:
                    system,load,width=systems[0];width_fields={"width_m":width}
                fields["scaffolding"] = {"access_required": True, "duration_weeks": str(task["phase_weeks"][phase]),
                    "setup_token": event_id + ":access", "work_zone": "frozen-wall:" + digest(task["freeze_ref"]),
                    "system_token": system, "load_class": load, **width_fields,
                    "coverage_geometry_token": "frozen-facade:" + digest(task["geometry"]),
                    "served_object_tokens": tokens, "sharing_basis": "one_package_per_same_project_event_year_not_per_slot",
                    "allocation": {"method": "unallocated", "rationale": "One physical wall work package; no invented per-layer allocation."}}
                for operation, (key, selected) in choices.items():
                    fact=selected["price_fact"]
                    amount=task["geometry"]["area_lexeme"]
                    if fact["quantity_unit"] in ("m2week","m²Wo") and fact["billing"]["kind"]=="once" and operation=="scaffold_rental":
                        amount=lexeme(decimal(amount)*Fraction(task["phase_weeks"][phase]))
                    fields["services"].append({"line_id": event_id + ":" + operation,
                        "service_token": key, "purpose": "main_lcc", "operations": [operation],
                        "object_tokens": tokens, "quantity": {"value": amount, "unit": fact["quantity_unit"]}})
            else:
                fields["scaffolding"] = {"access_required": True, "duration_weeks": str(task["phase_weeks"][phase])}
                missing.append("LCC_SCAFFOLD_EXACT_COMPATIBLE_SYSTEM_AND_COVERAGE_REQUIRED:" + event_id)
        events.append({"event_id": event_id, "project_fields": fields})
    return {"event_set": {"schema_version": RELATIVE_EVENT_SET,
        "time_basis":"relative_study_years","origin":"initial_installation","study_period_years":50,
        "assessment_scope":"new_design","events": events},
        "required_categories": deepcopy(task["required_categories"]), "frozen_scope": deepcopy(task["frozen_scope"]),
        "missing_inputs": sorted(set(missing)),
        "quantity_notation": [{"event_id":event["event_id"],"line_id":line["line_id"],
            "source_unit":line["quantity"]["unit"],"task_unit":{"m²":"m2","m³":"m3"}.get(line["quantity"]["unit"],line["quantity"]["unit"]),
            "native_quantity_lexeme":line["quantity"]["value"],"frozen_input_ref":deepcopy(task["frozen_input_ref"]),
            "measurement_qualification_created":False}
            for event in events for line in event["project_fields"]["services"] if line["quantity"] is not None],
        "calculation_started": False, "Store_called": False}


# BEGIN early-estimate conditions (generated by _tools/gen_early_estimate.py)
early_estimate_conditions_ref = {"record_id": "bim-mas-removal-condition-classes:bim-mas-removal-condition-classes/1.0", "sha256": "a9f5e7e624ccedc63863b827797565500f67620f6d83d7504c4294efdb69f5f5"}
early_estimate_conditions = {
    ('sirados-removal:1.384.0.02.650:roof_waterproofing:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.02.650:roof_waterproofing:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.02.680:roof_surface:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.02.680:roof_surface:conditional-removal', 'roof_surface_gravel_work_scope_confirmed'): ('early_default', True, 'Whole gravel layer exits'),
    ('sirados-removal:1.384.0.03.700:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.500:conditional-removal', 'gypsum_boards_fixed_to_roof_structure'): ('early_default', True, 'Roof lining boards as modelled'),
    ('sirados-removal:1.384.0.04.607:external_wall_interior_finish:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.607:internal_wall_finish_side_a:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.607:internal_wall_finish_side_b:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.610:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.665:external_wall_insulation:conditional-removal', 'intermediate_cavity_installation'): ('early_default', True, 'Insulation between studs/rafters as modelled in the layer'),
    ('sirados-removal:1.384.0.04.665:roof_insulation:conditional-removal', 'intermediate_cavity_installation'): ('early_default', True, 'Insulation between studs/rafters as modelled in the layer'),
    ('sirados-removal:1.384.0.04.668:external_wall_insulation:conditional-removal', 'intermediate_cavity_installation'): ('early_default', True, 'Insulation between studs/rafters as modelled in the layer'),
    ('sirados-removal:1.384.0.04.668:roof_insulation:conditional-removal', 'intermediate_cavity_installation'): ('early_default', True, 'Insulation between studs/rafters as modelled in the layer'),
    ('sirados-removal:1.384.0.04.680:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.680:roof_loadbearing_structure:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.04.680:roof_loadbearing_structure:conditional-removal', 'source_room_area_measurement_confirmed'): ('early_default', True, 'Revit area of the layer'),
    ('sirados-removal:1.384.0.06.010:conditional-removal', 'insulating_glazing_pane_spec_and_area_verified'): ('early_default', True, 'Glazing build-up from the material record; area class from the Revit panel area'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_a:concrete-substrate:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_a:concrete-substrate:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_a:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_b:concrete-substrate:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_b:concrete-substrate:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.010:internal_wall_finish_side_b:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.090:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.090:wdvs-render-renewal:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.090:wdvs-render-renewal:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.160:conditional-removal', 'actual_masonry_plinth_render'): ('early_default', True, 'Plinth render as modelled'),
    ('sirados-removal:1.384.0.07.178:floor_underside_finish:conditional-removal', 'actual_ceiling_full_plaster_scope_reviewed'): ('early_default', True, 'Whole plaster layer'),
    ('sirados-removal:1.384.0.07.178:floor_underside_finish:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.178:floor_underside_finish:conditional-removal', 'source_large_area_partial_surface_scope_confirmed'): ('early_default', True, 'Whole layer area'),
    ('sirados-removal:1.384.0.07.178:roof_interior_finish:conditional-removal', 'actual_ceiling_full_plaster_scope_reviewed'): ('early_default', True, 'Whole plaster layer'),
    ('sirados-removal:1.384.0.07.178:roof_interior_finish:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.178:roof_interior_finish:conditional-removal', 'source_large_area_partial_surface_scope_confirmed'): ('early_default', True, 'Whole layer area'),
    ('sirados-removal:1.384.0.07.300:joint-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.300:joint-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.300:joint-approximation:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.300:joint-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.300:joint-native:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.305:joint-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.305:joint-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.305:joint-approximation:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.305:joint-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.305:joint-native:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.310:joint-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.310:joint-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.310:joint-approximation:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.310:joint-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.310:joint-native:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.315:joint-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.07.315:joint-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.315:joint-approximation:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.315:joint-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.315:joint-native:conditional-removal', 'wdvs_joint_scope_and_separate_eps_disposal_selected'): ('early_default', True, 'Joint WDVS removal; EPS disposed separately as the source states'),
    ('sirados-removal:1.384.0.07.320:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.325:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.330:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.07.335:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.165:research-joint-demolition', 'joint_volume_matches_exact_workzone_and_members'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes of the members'),
    ('sirados-removal:1.384.0.08.165:research-joint-demolition', 'project_simplified_group_volume_selected'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes of the members'),
    ('sirados-removal:1.384.0.08.425:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:both-approximation:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.450:both-native:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:both-native:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:both-native:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:both-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:both-native:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:inside-approximation:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.450:inside-native:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:inside-native:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:inside-native:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:inside-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:inside-native:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:outside-approximation:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.450:outside-native:conditional-removal', 'aac_existing_external_wall_projection_reviewed'): ('early_default', True, 'As modelled'),
    ('sirados-removal:1.384.0.08.450:outside-native:conditional-removal', 'aac_wall_volume_before_demolition_reviewed'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes'),
    ('sirados-removal:1.384.0.08.450:outside-native:conditional-removal', 'exact_eligible_plaster_faces_and_wdvs_exclusion_reviewed'): ('early_default', True, 'Plaster faces as modelled; WDVS on its own layer'),
    ('sirados-removal:1.384.0.08.450:outside-native:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.450:outside-native:conditional-removal', 'pinned_historical_material_correspondence_reviewed'): ('early_default', True, 'Material record of the layer'),
    ('sirados-removal:1.384.0.08.610:conditional-removal', 'gypsum_boards_fixed_to_roof_structure'): ('early_default', True, 'Roof lining boards as modelled'),
    ('sirados-removal:1.384.0.08.650:external_wall_interior_finish:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.650:internal_wall_finish_side_a:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.650:internal_wall_finish_side_b:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.08.680:floor_underside_finish:conditional-removal', 'gypsum_board_suspended_on_metal_profiles'): ('early_default', True, 'Ceiling boards as modelled'),
    ('sirados-removal:1.384.0.08.680:roof_interior_finish:conditional-removal', 'gypsum_board_suspended_on_metal_profiles'): ('early_default', True, 'Ceiling boards as modelled'),
    ('sirados-removal:1.384.0.09.100:external_wall_interior_finish:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.09.100:internal_wall_finish_side_a:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.09.100:internal_wall_finish_side_b:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.09.160:conditional-removal', 'ventilated_cladding'): ('early_default', True, 'Cladding on a separate layer is ventilated'),
    ('sirados-removal:1.384.0.09.425:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.09.610:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.09.610:foundation-floor-covering:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.020:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.025:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.065:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.145:conditional-removal', 'actual_rc_storey_slab_location_reviewed'): ('early_default', True, 'RC slab as modelled'),
    ('sirados-removal:1.384.0.10.145:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.145:roof_loadbearing_structure:conditional-removal', 'approved_approximation_matches_source_work_extent'): ('early_default', True, 'Modelled extent'),
    ('sirados-removal:1.384.0.10.145:roof_loadbearing_structure:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.150:research-joint-demolition', 'actual_priced_build_up_is_fully_represented'): ('early_default', True, 'Modelled layers are the priced build-up'),
    ('sirados-removal:1.384.0.10.150:research-joint-demolition', 'joint_volume_matches_exact_workzone_and_members'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes of the members'),
    ('sirados-removal:1.384.0.10.150:research-joint-demolition', 'project_simplified_group_volume_selected'): ('quantity_default', 'sum_native_layer_volumes', 'Revit layer volumes of the members'),
    ('sirados-removal:1.384.0.10.160:roof_loadbearing_structure:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.220:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.225:conditional-removal', 'actual_foundation_xps_location_installation_reviewed'): ('early_default', True, 'XPS as modelled under the slab'),
    ('sirados-removal:1.384.0.10.225:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.240:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.280:floor_screed:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.280:floor_screed_load_distribution:formal21-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.290:floor_screed:conditional-removal', 'heated_screed'): ('early_default', False, 'Unheated screed unless the model says otherwise'),
    ('sirados-removal:1.384.0.10.290:floor_screed_load_distribution:conditional-removal', 'heated_screed'): ('early_default', False, 'Unheated screed unless the model says otherwise'),
    ('sirados-removal:1.384.0.10.315:floor_screed:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
    ('sirados-removal:1.384.0.10.315:floor_screed_load_distribution:conditional-removal', 'exact_work_method_selected'): ('early_default', True, 'The one eligible SIRADOS removal position for this layer set is the method'),
}
# END early-estimate conditions
