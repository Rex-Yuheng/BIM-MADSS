"""Display-only UUID reference ranges; actual assessment inputs stay untouched."""
from copy import deepcopy
from contextlib import nullcontext
from normal_entry_pool_bridge_r1 import protected_admission_replay
from decimal import Decimal, InvalidOperation, localcontext
import re
from uuid import UUID

from .canonical_env_evaluator import canonical, digest, evaluate_shared_object_candidate, resolve_C_coverage, C_coverage_comparison_key
from .canonical_preparation import need
from .numeric_comparison import compare_numeric_group
from .owner_snapshot import _area

METHOD = "gwp-environment-uuid-at-model-layer-thickness/1.5"
LABEL = "Reference range at model layer thickness"
REFERENCE_UUID_VIEW_VERSION = "mas-imported-functional-slot-env-uuid-view/1.10"
REFERENCE_QUANTITY_ROUTE_POLICY = "mas-gwp-reference-native-area-mass/1.0"
REFERENCE_OUTPUT_EVIDENCE_FORMAT = 'mas-reviewed-range-source-evidence-refs/1.0'
_REFERENCE_INPUT_POINTER = re.compile(
    r'/slots/(0|[1-9][0-9]*)/(?:members/(?:0|[1-9][0-9]*)/(?:reference_provenance|'
    r'reference_datasets/(?:0|[1-9][0-9]*)|ENV_input/factors/(?:A1-A3|C3|C4)/source_ref)|'
    r'uuid_inventory/(?:0|[1-9][0-9]*)/provenance)')
REFERENCE_SOURCE_PRECISION_POLICY = {'schema_version':'mas-env-reference-source-precision/1.0', 'comparison':'max_symmetric_relative_spread', 'relative_limit':'0.001', 'display_relative_limit':'0.1%', 'source_values':'retained_original_no_average_no_overwrite'}
DIMENSION_REASONS = frozenset((
    "ACTUAL_NATIVE_THICKNESS_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION",
    "QUALIFIED_SOURCE_LAYER_THICKNESS_NOT_DECLARED_OR_NOT_PREPARED",
))


def _uuid(value):
    if type(value) is not str:return False
    try:return str(UUID(value))==value.lower()
    except ValueError:return False


from .canonical_source_env import _legacy_datasets


def reference_datasets(member):
    """Identity sideband only: actual ENV_input and its consumed hash stay exact."""
    rows=[]
    for module,factor in (member.get('ENV_input') or {}).get('factors',{}).items():
        if module != 'D':
            for index,item in enumerate(factor.get('source_datasets', [])):
                if _uuid(item.get('dataset_uuid')):
                    rows.append({**deepcopy(item),'lineage':{'source_ref':deepcopy(factor.get('source_ref')),
                        'relative_input_field_pointer':'/ENV_input/factors/'+module+'/source_datasets/'+str(index)}})
        item=factor.get('source_dataset')
        if module!='D' and type(item) is dict and _uuid(item.get('dataset_uuid')):
            rows.append({**deepcopy(item),'lineage':{'source_ref':deepcopy(factor.get('source_ref')),
                'relative_input_field_pointer':'/ENV_input/factors/'+module+'/source_dataset'}})
    if rows:return rows
    provenance=member.get('reference_provenance') or {}
    source=provenance.get('source_binding') or {};binding=member.get('binding') or {}
    keys=('library_identity','imported_record_ref','qualified_Use_ref','source_profile_id')
    if source and all(source.get(key)==binding.get(key) for key in keys):
        for item in provenance.get('environment_dataset_declarations',[]):
            fields=item.get('identity_source_refs') or []
            valid=(item.get('record_ref')==binding.get('imported_record_ref')
                and item.get('source_profile_id')==binding.get('source_profile_id')
                and item.get('use_id')==binding.get('qualified_Use_ref',{}).get('use_id')
                and type(item.get('validation_ref',{}).get('bytes')) is int and item['validation_ref']['bytes']>0
                and re.fullmatch('[0-9a-f]{64}',str(item['validation_ref'].get('sha256',''))) and _uuid(item.get('dataset_uuid'))
                and fields and all(type(field.get('field_id')) is str and type(field.get('data_pointer')) is str
                    and re.fullmatch('[0-9a-f]{64}',str(field.get('field_value_sha256',''))) for field in fields))
            if valid:
                rows.append({'dataset_uuid':item['dataset_uuid'],'dataset_version':item.get('dataset_version'),
                    'lineage':{'source_binding':deepcopy(source),'record_ref':deepcopy(item['record_ref']),
                        'validation_ref':deepcopy(item['validation_ref']),'source_field_refs':deepcopy(fields),
                        'identity_only_no_factor_or_eligibility_created':True}})
    if rows:return rows
    # The original native parser also retains a selected tuple when an indicator is missing.
    from .canonical_source_env import native_environment_projection
    for view in member.get('source_field_views',[]):
        if view.get('availability')!='present' or not view.get('validation_ref') or 'value' not in view or not view.get('binding',{}).get('field_pointer','').endswith(('/bounded_ENV','/ENV_candidate')):continue
        projected=native_environment_projection(view['value'])
        if _uuid(projected.get('dataset_uuid')):
            rows.append({key:projected.get(key) for key in ('dataset_uuid','dataset_version')})
            rows[-1]['lineage']={'source_field_binding':deepcopy(view['binding']),'validation_ref':deepcopy(view['validation_ref'])}
    if rows:return rows
    from .canonical_source_fields import source_field_matches_value
    binding=member.get('binding') or {}
    declared_refs={digest(factor['source_ref']['record_ref']):factor['source_ref']['record_ref']
        for factor in (member.get('ENV_input') or {}).get('factors',{}).values()
        if type(factor.get('source_ref',{}).get('record_ref')) is dict}
    expected_record=binding.get('imported_record_ref') or (next(iter(declared_refs.values())) if len(declared_refs)==1 else None)
    expected_use=binding.get('qualified_Use_ref',binding.get('use_identity'))
    for item in _legacy_datasets(member.get('physical_profile') or {}):
        rows.append({key:item[key] for key in ('dataset_uuid','dataset_version')})
        rows[-1]['lineage']={'source_binding':deepcopy(member.get('binding')),
            'relative_profile_field_pointers':item['relative_profile_field_pointers'],
            'source_field_bindings':[{**deepcopy(view['binding']),
                'field_pointer':view['binding']['field_pointer']+path[len('/physical_profile'):],
                'validation_ref':deepcopy(view['validation_ref'])}
                for view in member.get('source_field_views',[]) if view.get('availability')=='present'
                    and view.get('validation_ref') and view.get('binding',{}).get('field_pointer')
                    and expected_record is not None and source_field_matches_value(view,member.get('physical_profile'),
                        record_ref=expected_record,source_profile_id=binding.get('source_profile_id'),
                        use_identity=expected_use) for path in item['relative_profile_field_pointers']]}
    return rows


def _qualified_native_reference_routes(prepared, method, legacy_quantity_routes):
    return (not legacy_quantity_routes and method in ('gwp-environment-uuid-at-model-layer-thickness/1.4', METHOD)
        and (prepared.get("ENV_context") or {}).get("quantity_method") == "declared_flow_count_times_factor")


def _reference_member_reasons(member, native_routes, *, package_totals=False):
    reconciliation = member["ENV_input"].get("quantity_reconciliation", {})
    unit = (reconciliation.get("declared_reference_flow") or {}).get("unit")
    # Owner decision 2026-11-24: the bounds cover every option that can be placed in the
    # sub-component layer, whatever its registered thickness. An m² option is billed on the layer
    # area and an m³ option on the layer volume, so a thickness mismatch never removes them.
    # A kg/t option at another thickness counts only where its mass is thickness-independent or
    # bulk: a sheet or board product is never re-cast as a solid layer of the model thickness.
    placeable = DIMENSION_REASONS | {'ACTUAL_NATIVE_GLAZING_BUILD_UP_OUTSIDE_EXACT_QUALIFIED_SOURCE_APPLICATION'}
    if unit in ("kg", "t"):
        source = reconciliation.get('source_quantity') or {}
        bulk = source.get('physical_state') in ('dry_product', 'loose_aggregate')
        areal = 'area' in str((source.get('origin') or {}).get('kind', ''))
        reference_mass = package_totals and bool((source.get('origin') or {}).get('reference_geometry'))
        if native_routes and not (bulk or areal or reference_mass):
            return list(member["ENV_reasons"])
    return [reason for reason in member["ENV_reasons"] if reason not in placeable]


def _reference_native_context(capture):
    """Keep reference preparation on the frozen capture's original adapter."""
    from .canonical_preparation import binding_applicability
    from .component_assessment import CAPTURE, COMPACT_CAPTURE, INPUT, applicability
    from .component_preparation import CAPTURE_SCHEMA, NATIVE_SCHEMA, component_applicability
    routes = (("assessment_native_inputs", INPUT, applicability),
              ("optimization_native_inputs", NATIVE_SCHEMA, component_applicability))
    present = [(key, schema, adapter) for key, schema, adapter in routes if key in capture]
    need(len(present) <= 1, 'REFERENCE_NATIVE_INPUT_AMBIGUOUS')
    if present:
        key, schema, adapter = present[0]
        native = capture[key]
        need(type(native) is dict and native.get('schema_version') == schema,
             'REFERENCE_NATIVE_INPUT_INVALID')
        return native, adapter
    need(capture.get('schema_version') not in (CAPTURE, COMPACT_CAPTURE, CAPTURE_SCHEMA),
         'REFERENCE_NATIVE_INPUT_REQUIRED')
    return None, binding_applicability


def _reference_design(slot, prepared):
    """A candidate axis uses its proved design thickness, retaining native history."""
    proof = (slot.get('ENV_input') or {}).get('candidate_design_quantity')
    if proof is None:
        return None
    from .candidate_quantities import _design_volume, _specification_width
    width = proof.get('thickness_si') or {}
    need(proof.get('schema_version') == 'mas-candidate-design-quantity/1.0'
         and proof.get('quantity_class') == 'candidate_design_estimate'
         and proof.get('Revit_observed') is False
         and proof.get('ENV_context_sha256') == prepared['ENV_context']['context_sha256']
         and proof.get('selected_binding') == slot['binding']
         and proof.get('frozen_capture_sha256') == digest(prepared['capture'])
         and proof.get('scope') == prepared['scope']
         and width == slot['dimension_comparison'].get('candidate_design_thickness_si')
         and width.get('unit') == 'm' and Decimal(width['lexeme']) > 0
         and ((Decimal(proof['design_thickness']['value']) / Decimal(1000)) if 'design_thickness' in proof else
              _specification_width({'dimension_comparison':{
             'registered_source_thickness':proof['registered_source_thickness']}})) == Decimal(width['lexeme'])
         and proof.get('volume') == _design_volume(proof['reference_area'], width),
         'REFERENCE_CANDIDATE_DESIGN_GEOMETRY_CHANGED')
    return proof


def _reference_member(member, prepared, method, *, design=None):
    """Resolve display quantities at captured or proved candidate geometry."""
    previous = member['ENV_input'].get('quantity_reconciliation', {})
    design_area = design is not None and (previous.get('declared_reference_flow') or {}).get('unit') == 'm2'
    if method != METHOD or (not member.get('reference_quantity_rule') and not design_area):
        return member
    from .component_preparation import native_slot, package_product_mass, native_reconciliation
    from .canonical_env_evaluator import seal
    native_inputs, _ = _reference_native_context(prepared['capture'])
    if native_inputs is None:return member
    if previous.get('status') != 'unavailable' and design is None:return member
    # The selected candidate already carries its qualified design quantity.
    if design is not None and member['ENV_input'].get('candidate_design_quantity') == design:
        return member
    bound = deepcopy(native_slot(native_inputs, member['binding']))
    native = deepcopy(bound['native_quantity'])
    if design is not None:
        bound['thickness_si'] = deepcopy(design['thickness_si'])
        native['volume'] = {'status':'available', 'si':{
            'lexeme':design['volume']['lexeme'], 'unit':'m3'},
            'quantity_class':'candidate_design_estimate', 'Revit_observed':False,
            'reference_design_sha256':digest(design)}
        native['area'] = {'status':'available', 'si':{
            'lexeme':design['reference_area']['value_lexeme'], 'unit':'m2'},
            'quantity_class':'candidate_design_estimate', 'Revit_observed':False,
            'reference_design_sha256':digest(design)}
    rule_state = ((member.get('reference_quantity_rule') or {}).get('entry', {}).get('quantity_rule') or {}).get('physical_state', '')
    if member.get('reference_quantity_rule') and 'sheet' in str(rule_state) and design is None:
        # Owner rule 2026-11-24 (option A): a sheet product keeps its own registered thickness;
        # its mass is the layer area x registered thickness x its own density, never a solid layer
        # of the model thickness. The upper end of a registered range is used (the lower end of a
        # sheet range is never the slot minimum in the current data).
        registered = (member.get('dimension_comparison') or {}).get('registered_source_thickness') or {}
        high = registered.get('maximum_value_mm', registered.get('value'))
        area_si = ((native.get('area') or {}).get('si') or {}).get('lexeme')
        try:
            thickness_m = Decimal(str(high)) / Decimal(1000)
            if area_si is not None and thickness_m > 0:
                native['volume'] = {'status':'available', 'si':{'lexeme':str(Decimal(area_si) * thickness_m), 'unit':'m3'},
                    'quantity_class':'candidate_design_estimate', 'Revit_observed':False,
                    'basis':'layer_area_times_registered_sheet_thickness'}
            else:
                native['volume'] = {'status':'unavailable'}
        except (InvalidOperation, TypeError):
            native['volume'] = {'status':'unavailable'}
    if member.get('reference_quantity_rule'):
        mass = package_product_mass(member['reference_quantity_rule'], native, bound, member['binding'],
                                    reference_geometry=True, source_use=member.get('source_Use'))
        if design is not None and mass.get('status') == 'available':
            mass['origin']['reference_geometry'].update(
                basis='published_candidate_density_at_proved_design_volume',
                reference_design_sha256=digest(design), Revit_observed=False)
        native['mass'] = mass
    result = deepcopy(member)
    obj = result['ENV_input']
    previous = obj.get('quantity_reconciliation', {})
    quantity, gaps = native_reconciliation(native, previous.get('declared_reference_flow'), member['binding'])
    obj['quantity_reconciliation'] = quantity
    if design is not None:
        obj['quantity_basis']['reference_design_geometry'] = {
            'proof_sha256':digest(design), 'Revit_observed':False, 'display_only':True}
    if quantity.get('source_quantity'):
        obj['quantity_basis']['source_quantity_evidence_id'] = quantity['source_quantity']['evidence_id']
    obj.pop('object_sha256')
    result['ENV_input'] = seal(obj, 'object_sha256')
    result['ENV_reasons'] = list(dict.fromkeys([reason for reason in result['ENV_reasons']
        if reason != previous.get('reason')] + gaps))
    return result


def reference_input(prepared, saved, *, owner=None, reference_method=None, legacy_quantity_routes=False, read_imports=None):
    """The existing Store keys a separate display operation, not a new assessment."""
    from .imported_candidate_ranges import source_identity
    method = METHOD if reference_method is None else reference_method
    need(method in ('gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4','gwp-environment-uuid-at-model-layer-thickness/1.5'), 'REFERENCE_METHOD_CODEC_UNAVAILABLE')
    native_routes = _qualified_native_reference_routes(prepared, method, legacy_quantity_routes)
    raw = canonical(prepared["capture"])
    native, _ = _reference_native_context(prepared['capture'])
    if 'optimization_native_inputs' in prepared['capture']:
        from .component_preparation import formal_component_area
        area = (formal_component_area(prepared, {'scope':prepared['scope'], 'input_sha256':digest(prepared)})
                if native.get('reference_area', {}).get('status') == 'available' else None)
    else:
        area = _area(prepared["capture"], {"capture_pin": {"bytes": len(raw), "sha256": digest(prepared["capture"])},
            "snapshot_id": prepared["scope"]["snapshot_id"]}, prepared["scope"]["component_instance_id"], {"denominator_refs": []})
    slots = []
    for slot in prepared["slots"]:
        design = _reference_design(slot, prepared) if method == METHOD else None
        members = [_reference_member(member, prepared, method, design=design)
            for member in slot.get("candidate_pool", {}).get("members", [])]
        slots.append({"slot_id": slot["slot_id"], "width": deepcopy(design['thickness_si'] if design is not None
                else slot["dimension_comparison"]["actual_native_width"]),
            "actual_source_key": slot.get("candidate_source_key") or (digest(source_identity(slot["binding"])) if slot.get("binding", {}).get("imported_record_ref") else None),
            "pool_ref": slot.get("candidate_pool", {}).get("pool_ref"),
            "pool_gaps": slot.get("candidate_pool_gaps", []),
            "uuid_inventory": deepcopy((slot.get('candidate_pool',{}).get('selection') or {}).get('environment_uuid_inventory',[])),
            "outside_uuid_set": deepcopy((slot.get('candidate_pool',{}).get('selection') or {}).get('outside_environment_uuid_set',[])),
            "display_envelope_policy_ref": slot.get("candidate_pool", {}).get("display_envelope_policy_ref"),
            "members": [{"candidate_source_key": member.get("candidate_source_key"),
                "reference_datasets": reference_datasets(member),
                "ENV_input": member["ENV_input"], "ENV_reasons": _reference_member_reasons(member, native_routes, package_totals=method == METHOD),
                **({'reference_provenance':deepcopy(member['reference_provenance'])}
                        if member.get('reference_provenance') is not None else {})} for member in members]})
    result = {"schema_version": method, "source_precision_policy": deepcopy(REFERENCE_SOURCE_PRECISION_POLICY), "scope": prepared["scope"], "ENV_context": prepared["ENV_context"],
        "reference_uuid_view_version": REFERENCE_UUID_VIEW_VERSION,
        "area": area, "slots": slots, "actual_result_ref": {key: saved[key] for key in ("result_id", "result_sha256")}}
    if native_routes:
        result["reference_quantity_route_policy"] = REFERENCE_QUANTITY_ROUTE_POLICY
    if prepared.get("accepted_model_ref") is not None:
        result["accepted_model_ref"] = deepcopy(prepared["accepted_model_ref"])
        if owner is not None:
            from .model_acceptance import reference_snapshot
            snapshot=reference_snapshot(owner,prepared)
        else:snapshot=prepared.get('reference_dependencies')
        if snapshot is not None:
            result['reference_dependencies']={slot['slot_id']:deepcopy(snapshot['slots'].get(slot['slot_id'])) for slot in prepared['slots']}
    if owner is not None and any(not slot.get("candidate_pool") for slot in prepared["slots"]):
        from .imported_candidate_ranges import registered_imports
        missing = [slot["binding"]["imported_record_ref"] for slot in prepared["slots"] if not slot.get("candidate_pool") and slot.get("binding", {}).get("imported_record_ref")]
        # A legacy freeze has no candidate view. Bind its reference-only task
        # to exact already imported package membership, never to "latest".
        snapshot=getattr(owner,'_model_reference_dependencies',None) or {}
        dependencies=[snapshot.get('slots',{}).get(slot['slot_id'],{}) for slot in prepared['slots']]
        reference_packages=([package for dependency in dependencies for package in dependency.get('selected_package_refs',[])]
            if dependencies and all('selected_package_refs' in dependency for dependency in dependencies)
            else snapshot.get('contributing_packages',[])) if prepared.get('accepted_model_ref') else None
        imports = registered_imports(owner) if read_imports is None else read_imports()
        selected = {digest(package): [package, refs] for package, refs in imports
                    if (package in reference_packages if reference_packages is not None else any(ref in refs for ref in missing))}
        result["reference_imports"] = [selected[key] for key in sorted(selected)]
    return result


def _reference_declarations(owner, provider, imports, task_pools):
    from .project_source_choices import DeclarationReader
    read_revision = getattr(provider, 'publication_pool_revision', None)
    if task_pools is None or not callable(read_revision):
        return DeclarationReader(provider, imports)
    key = ('terminal-declarations', provider, getattr(provider, 'rule_version', None),
           digest(owner._session()), digest(owner.catalogue['selected_ref']))
    exact_imports = digest(imports)
    revision = read_revision()
    held = task_pools.get(key)
    if held is not None and held[:2] == (revision, exact_imports) and revision == read_revision():
        return held[2]
    reader = DeclarationReader(provider, imports)
    task_pools.pop(key, None)
    if revision == read_revision():
        task_pools[key] = (revision, exact_imports, reader)
    return reader


def prepare_missing_reference_pools(owner, prepared, bundle, adapter, *, task_facts=None, reference_pools=None):
    """Resolve old freezes for display only; never replace their scientific input."""
    if "reference_imports" not in bundle:
        return prepared
    from .imported_candidate_ranges import bind_imported_candidate_pools, source_identity
    from .canonical_preparation import pool_fields, prepare_slot
    native_inputs, binding_applicability = _reference_native_context(prepared['capture'])
    from .catalogue.canonical_capture import validate_selected_membership
    from .catalogue.coverage_carryforward import bind_current_C_coverage
    candidate_packet = deepcopy(prepared["capture"])
    candidate_packet["observation"]["slot_bindings"] = [deepcopy(slot["binding"]) for slot in prepared["slots"] if slot.get("source_state") != "unresolved"]
    options={'reference_only':True, 'reference_pools':reference_pools} if prepared.get('accepted_model_ref') else {}
    pools, gaps = bind_imported_candidate_pools(owner, candidate_packet, imports=bundle["reference_imports"],**options)
    authority, provider = owner.service.pipeline_authority, owner._provider()
    declarations = _reference_declarations(owner, provider, bundle['reference_imports'], options.get('reference_pools'))
    expanded = deepcopy(prepared)
    if prepared.get('accepted_model_ref') and 'reference_dependencies' in bundle:
        expanded['reference_dependencies']={'accepted_model_ref':deepcopy(prepared['accepted_model_ref']),
            'slots':deepcopy(bundle['reference_dependencies'])}
    for slot in expanded["slots"]:
        if slot.get("candidate_pool"):
            continue
        if slot.get('source_state')=='unresolved':
            slot['candidate_pool_gaps']=['REFERENCE_ACTUAL_SLOT_QUANTITY_OR_BINDING_NOT_AVAILABLE']
            continue
        pool = pools.get(slot["slot_id"])
        if pool is None:
            slot["candidate_pool_gaps"] = gaps.get(slot["slot_id"], ["REFERENCE_UUID_POOL_UNAVAILABLE"])
            continue
        members = []
        for source in pool["members"]:
            binding = {**deepcopy(slot["binding"]), **deepcopy(source["source_binding"])}
            validate_selected_membership([binding], owner.catalogue, prepared["scope"]["component_category"])
            key = digest(source_identity(binding))
            if source_identity(binding) == source_identity(slot["binding"]):
                item = deepcopy(slot)
            else:
                profile, use, views = pool_fields(provider, binding, task_facts=task_facts, reference_views=True,
                                                  declaration_reader=declarations)
                applicability = binding_applicability(binding, profile, use,
                    authority.policy.get("canonical_use_applicability", {}).get(binding["library_identity"]["permanent_object_id"]),
                    prepared["ENV_context"], lambda binding, profile: bind_current_C_coverage(authority, binding, profile=profile))
                item = prepare_slot(binding=binding, observation=prepared["capture"]["observation"], profile=profile,
                    use=use, views=views, scope=prepared["scope"], context=prepared["ENV_context"],
                    schedule_adapter=adapter, applicability=applicability,
                    native_inputs=native_inputs,
                    source_limited_terminal_required=declarations.requires_source_limited_terminal(binding),
                    views_are_references=True)
            item["candidate_source_key"] = key
            if source.get('package_refs') is not None:
                item['reference_provenance']={key:deepcopy(source.get(key)) for key in ('source_binding','source_evidence','package_refs','environment_dataset_declarations')}
            members.append(item)
        slot["candidate_pool"] = {"pool_ref": deepcopy(pool["pool_ref"]), "members": members,
            "selection": deepcopy(pool["selection"]), "display_envelope_policy_ref": deepcopy(pool.get("display_envelope_policy_ref"))}
    return expanded


def _prepared_reference_datasets(member):
    # A prepared empty declaration is meaningful; fallback only for legacy absence.
    return member['reference_datasets'] if 'reference_datasets' in member else reference_datasets(member)


def _declared_recipe_identity(member):
    """A package-bound whole-recipe factor can trace to several source datasets."""
    obj = member['ENV_input']
    use = _reference_use_ref(member)
    declaration = (obj.get('C_coverage') or {}).get('package_declaration_ref') or {}
    record = use.get('record_ref')
    profile = use.get('source_profile_id')
    if (not record or not profile or not declaration.get('package_ref')
            or declaration.get('record_ref') != record or declaration.get('source_profile_id') != profile
            or not declaration.get('use_id') or declaration['use_id'] != use.get('qualified_Use_ref', {}).get('use_id')):
        return None
    factors = obj.get('factors', {})
    a = factors.get('A1-A3', {})
    # This typed input points to the issued aggregate; multi-UUID provenance alone
    # cannot authorize mixing independent datasets or choosing their extrema.
    if a.get('source_field_pointers') != ['/data/profile/ENV_candidate/fixed_recipe_reference_factors/per_1m2_stage_values/A1-A3/value_literal']:
        return None
    for module in ('A1-A3', *obj.get('selected_C_modules', [])):
        source = (factors.get(module) or {}).get('source_ref') or {}
        if source.get('record_ref') != record or source.get('source_profile_id') != profile:
            return None
    sources = {}
    for row in _prepared_reference_datasets(member):
        uuid, version = row.get('dataset_uuid'), row.get('dataset_version')
        if not _uuid(uuid) or not version or sources.setdefault(uuid, version) != version:
            return None
    if not sources:
        return None
    identity = {'reference_kind':'package_recipe', 'package_declaration_ref':deepcopy(declaration),
                'source_datasets':[{'dataset_uuid':u,'dataset_version':v} for u,v in sorted(sources.items())]}
    return {**identity,'dataset_uuid':None,'dataset_version':None,'reference_key':'package-recipe:'+digest(identity)}


def _identity(member, *, declared_recipes=False):
    composition = _composition_identity(member)
    if composition is not None:
        return composition
    if declared_recipes:
        released = _declared_recipe_identity(member)
        if released is not None:
            return released
    identities = {(row['dataset_uuid'],row.get('dataset_version'))
        for row in _prepared_reference_datasets(member) if _uuid(row.get('dataset_uuid'))}
    if len(identities) != 1:
        return None
    uuid, version = next(iter(identities))
    return {"dataset_uuid": uuid, "dataset_version": version}


def _composition_identity(member):
    """A declared recipe is one reference candidate, never constituent extrema."""
    factors = member['ENV_input'].get('factors', {})
    marker = (factors.get('A1-A3') or {}).get('fixed_recipe')
    if type(marker) is not dict or marker.get('schema_version') != 'mas-fixed-recipe-env/1.0':
        return None
    recipe = marker.get('recipe') or {}
    sources = marker.get('source_datasets') or []
    if not (recipe.get('recipe_id') and recipe.get('recipe_version') and sources
            and all(type(row) is dict and _uuid(row.get('dataset_uuid'))
                    and row.get('dataset_version') and row.get('component_role') for row in sources)):
        return None
    identity = {'reference_kind':'fixed_recipe', 'recipe_id':recipe['recipe_id'],
        'recipe_version':recipe['recipe_version'], 'recipe_sha256':digest(recipe),
        'source_datasets':sorted(deepcopy(sources),key=lambda row:
            (row['component_role'],row['dataset_uuid'],row['dataset_version']))}
    identity['reference_key'] = 'fixed-recipe:' + digest(identity)
    return {'dataset_uuid':None, 'dataset_version':None, **identity}


def _composition_reasons(member, *, adopted_context=None):
    """Representation of a composite does not grant method comparability."""
    obj = member['ENV_input']; factors = obj.get('factors', {})
    marker = factors['A1-A3']['fixed_recipe']
    reasons = []
    expected = {(row['component_role'],row['dataset_uuid'],row['dataset_version'])
        for row in marker['source_datasets']}
    methods = set()
    for module in ['A1-A3', *obj.get('selected_C_modules', [])]:
        factor = factors.get(module) or {}
        if factor.get('fixed_recipe') != marker:
            reasons.append('REFERENCE_COMPOSITE_STAGE_RECIPE_CONFLICT')
        contributions = (factor.get('source_field') or {}).get('source_contributions', [])
        declared = {(row.get('component_role'),row.get('dataset_uuid'),row.get('dataset_version')) for row in contributions}
        if declared != expected or len(contributions) != len(expected):
            reasons.append('REFERENCE_COMPOSITE_CONTRIBUTION_COVERAGE_REQUIRED')
        for row in contributions:
            source = row.get('source_factor') or {}
            retained = source.get('source_method_records') or []
            for claim in retained:
                method = claim.get('method') or {}
                # The production field reader already qualifies GWP-total from
                # either the typed indicator or its retained source labels.
                key = (method.get('method_uuid'),method.get('method_version'))
                if not all(key): reasons.append('REFERENCE_COMPOSITE_EXACT_METHOD_REQUIRED')
                else: methods.add(key)
            if not retained: reasons.append('REFERENCE_COMPOSITE_EXACT_METHOD_REQUIRED')
    if len(methods) != 1 and adopted_context is None:
        reasons.append('REFERENCE_COMPOSITE_COMMON_METHOD_NOT_PROVEN')
    if adopted_context is None and (marker.get('bounded_method_context') or {}).get('common_method_proven') is False:
        reasons.append('REFERENCE_COMPOSITE_COMMON_METHOD_NOT_PROVEN')
    terminal = marker.get('terminal_declaration') or {}
    if adopted_context is None and terminal.get('source_proven_handover') is False:
        reasons.append('REFERENCE_COMPOSITE_TERMINAL_HANDOVER_NOT_PROVEN')
    return list(dict.fromkeys(reasons))


def _adopted_recipe_context(obj, scope):
    """Consume the preparation layer's adopted model, not source equivalence."""
    marker = (obj.get('factors', {}).get('A1-A3') or {}).get('fixed_recipe') or {}
    context = marker.get('bounded_method_context') or {}
    choice = context.get('project_selection_ref') or {}
    adopted_scope = choice.get('scope') or {}
    required = ('project_id', 'assessment_session_id', 'native_document_unique_id',
                'component_instance_id', 'component_category', 'catalogue_ref')
    terminal = marker.get('terminal_declaration') or {}
    if (context.get('classification') != 'bounded_early_design_recipe'
            or context.get('common_method_proven') is not False
            or not context.get('normalized_source_sha256') or not context.get('source_refs')
            or not context.get('method_interpretation') or not context.get('terminal_model')
            or not all(choice.get(key) for key in ('choice_id', 'input_sha256', 'project_context_revision_id'))
            or any(not scope.get(key) or adopted_scope.get(key) != scope[key] for key in required)
            or obj.get('selected_C_modules') != ['C3']
            or terminal.get('selected_C_modules') != ['C3']
            or terminal.get('scope') != 'whole_fixed_recipe'
            or terminal.get('additional_constituent_terminal_events') is not False
            or terminal.get('source_proven_handover') is not False):
        return None
    return context


def _recipe_framework(obj):
    """The adopted recipe uses its matrix framework; constituents stay intact."""
    methods = set()
    for module in ['A1-A3', *obj.get('selected_C_modules', [])]:
        factor = obj.get('factors', {}).get(module) or {}
        matrix = [row for row in (factor.get('source_field') or {}).get('source_contributions', [])
                  if row.get('component_role') == 'concrete_matrix']
        if len(matrix) != 1:return None
        method = _exact_comparison_method({'selected_C_modules': [],
            'factors': {'A1-A3': matrix[0].get('source_factor') or {}}})
        if method is None:return None
        methods.add(method)
    return next(iter(methods)) if len(methods) == 1 else None


def _bounded_comparison(member_obj, current_obj, scope):
    candidate = _adopted_recipe_context(member_obj, scope)
    current = _adopted_recipe_context(current_obj, scope)
    if candidate is None and current is None:return None
    # A declaration without project adoption must not borrow another recipe's choice.
    def framework(obj, context):
        recipe = (obj.get('factors', {}).get('A1-A3') or {}).get('fixed_recipe')
        return _recipe_framework(obj) if context else None if recipe else _exact_comparison_method(obj)
    method = framework(member_obj, candidate)
    if method is None or method != framework(current_obj, current):return None
    return {'policy': 'mas-adopted-recipe-reference-comparison/1.0',
        'classification': 'provisional_early_design_comparison',
        'common_method_proven': False, 'source_proven_handover': False,
        'framework_method': {'method_uuid': method[0], 'method_version': method[1]},
        'adopted_contexts': [deepcopy(value) for value in (candidate, current) if value is not None],
        'limitation': 'Adopted mixed-source model; no exact CF equivalence or conservative-bound claim.'}


def _exact_comparison_method(obj):
    methods = set()
    for module in ['A1-A3', *obj.get('selected_C_modules', [])]:
        factor = obj.get('factors', {}).get(module) or {}
        records = _method_semantics(factor.get('source_method') or factor.get('source_method_records'))
        if type(records) is not list or not records:return None
        for row in records:
            method = row.get('method') if type(row) is dict else None
            if (type(method) is not dict or not _uuid(method.get('method_uuid'))
                    or not method.get('method_version')):return None
            methods.add((method['method_uuid'], method['method_version']))
    return next(iter(methods)) if len(methods) == 1 else None


def _identity_datasets(identity):
    if identity.get('reference_kind') in ('fixed_recipe', 'package_recipe'):
        return identity['source_datasets']
    return [identity]


def _endpoint(item, side):
    keys = ('reference_kind','reference_key','recipe_id','recipe_version','recipe_sha256','source_datasets')
    if item.get('reference_kind') == 'package_recipe':
        result = {key:deepcopy(item[key]) for key in ('reference_kind','reference_key','package_declaration_ref','source_datasets')}
    elif item.get('reference_kind') == 'fixed_recipe':
        result = {key:deepcopy(item[key]) for key in keys}
    else:
        result = {'reference_kind':'environment_dataset', 'dataset_uuid':item['dataset_uuid'],
            'dataset_version':item['dataset_version']}
    result['use_variant_key'] = item[side + '_use_variant_key']
    variant = next(row for row in item['use_variants'] if row['use_variant_key'] == result['use_variant_key'])
    result['source_Use_ref'] = deepcopy(variant['source_Use_ref'])
    result['reference_input_sha256'] = variant['reference_input_sha256']
    return result


def _method_semantics(value):
    """Compare typed scientific identity, retaining provenance in the input."""
    if type(value) is not list:return deepcopy(value)
    methods = {}
    for row in value:
        method = row.get('method') if type(row) is dict else None
        if (type(method) is dict and _uuid(method.get('method_uuid'))
                and type(method.get('method_version')) is str and method['method_version'].strip()):
            identity = {key:method[key] for key in ('method_uuid','method_version')}
            methods[canonical(identity)] = {'method':identity}
    if not methods:return deepcopy(value)
    identities = [row['method'] for row in methods.values()]
    conflicts = {}
    for row in value:
        if type(row) is not dict:continue
        method, declared = row.get('method'), row.get('declared_method_attributes')
        claims = []
        if type(method) is dict:
            claims.append({key:method[key] for key in ('method_uuid','method_version') if method.get(key) not in (None,'')})
        if type(declared) is dict:
            claims.append({key:declared[source] for key,source in (('method_uuid','refObjectId'),('method_version','version'))
                if declared.get(source) not in (None,'')})
        for claim in claims:
            if claim and not any(all(identity[key]==item for key,item in claim.items()) for identity in identities):
                conflicts[canonical(claim)] = {'contradictory_method_declaration':deepcopy(claim)}
    return [row for _,row in sorted({**methods,**conflicts}.items())]

def _factor_source_value(factor):
    value = factor.get('source_value_lexeme')
    if value is None:value = factor.get('value')
    return Decimal(str(value)) if value is not None else None


def _semantics(member, *, native_methods=False, package_totals=False):
    """Only source comparability; a qualified Use keeps its own life and plan."""
    obj = member['ENV_input']
    result = {'factors': {module: {key: _method_semantics(factor.get(key)) if key == 'source_method'
        else _factor_source_value(factor) if key == 'value' else factor.get(key)
        for key in ('status', 'raw_unit', 'indicator', 'method_id', 'source_method', 'scenario_id', 'declared_reference_flow')}
        for module, factor in obj.get('factors', {}).items() if module != 'D'
        and (factor.get('status') == 'available' if package_totals
             else factor.get('status') not in (None, 'unknown', 'unavailable'))},
        'selected_C_modules': obj.get('selected_C_modules'),
        'process_relationship': obj.get('C_coverage', {}).get('process_relationship')}
    for module, factor in result['factors'].items():
        if native_methods and not factor.get('source_method'):
            factor['source_method'] = _method_semantics(obj['factors'][module].get('source_method_records'))
        methods = factor.get('source_method')
        if not (type(methods) is list and any(type(row) is dict and type(row.get('method')) is dict
                and _uuid(row['method'].get('method_uuid')) and row['method'].get('method_version') for row in methods)):
            factor.pop('source_method', None)
        for key in list(factor):
            if factor[key] is None or factor[key] in ('', [], {}):factor.pop(key)
    for key in ('selected_C_modules', 'process_relationship'):
        # Current totals compare each Use's own source-resolved terminal plan.
        # Its C selection remains in the immutable operand and result, but is
        # not a contradiction between otherwise compatible UUID declarations.
        if package_totals or result.get(key) in (None, '', [], {}, 'unavailable'):result.pop(key, None)
    return result


def _merge_source_semantics(left, right):
    """Missing claims add no contradiction; two differing declared claims do."""
    merged, conflict = deepcopy(left), False
    for key, value in right.items():
        if key not in merged:merged[key] = deepcopy(value)
        elif type(merged[key]) is dict and type(value) is dict:
            merged[key], changed = _merge_source_semantics(merged[key], value);conflict |= changed
        elif merged[key] != value:conflict = True
    return merged, conflict


def _reference_use_ref(member):
    binding = (member.get('reference_provenance') or {}).get('source_binding') or member.get('binding') or {}
    use = binding.get('qualified_Use_ref') or {}
    return {key: deepcopy(value) for key, value in {
        'record_ref': binding.get('imported_record_ref'), 'source_profile_id': binding.get('source_profile_id'),
        'qualified_Use_ref': use}.items() if value is not None and value != {}}


def _reference_use_key(member, context):
    identities = {canonical({key:row.get(key) for key in ('dataset_uuid','dataset_version')}):
        {key:row.get(key) for key in ('dataset_uuid','dataset_version')}
        for row in _prepared_reference_datasets(member)}
    return digest({'ENV_context': context, 'ENV_input': member['ENV_input'],
        'ENV_reasons': sorted(set(member['ENV_reasons'])), 'source_Use_ref': _reference_use_ref(member),
        'reference_dataset_identities':[row for _,row in sorted(identities.items())]})


def evaluate_ranges(bundle, saved, *, kernel, validated_reused_ENV=None, actual_ENV=None,
                    reference_output_evidence=False):
    """One UUID identity; an interval over all its qualified exact Use plans."""
    package_totals = bundle.get('schema_version') == METHOD
    output_method = METHOD if package_totals else 'gwp-environment-uuid-at-model-layer-thickness/1.4'
    actual = {row['slot_id']: row for row in (actual_ENV or saved)['result']['facts']['slots']}
    route_policy = bundle.get('reference_quantity_route_policy')
    need(route_policy in (None, REFERENCE_QUANTITY_ROUTE_POLICY), 'REFERENCE_QUANTITY_ROUTE_POLICY_UNAVAILABLE')
    native_routes = route_policy == REFERENCE_QUANTITY_ROUTE_POLICY
    area = Decimal(bundle['area']['value_lexeme']) if bundle['area'] is not None else None
    results = []
    for slot_index, slot in enumerate(bundle['slots']):
        def evidence_copy(value, pointer):
            if reference_output_evidence and type(value) is dict and value:
                exact = '/slots/'+str(slot_index)+pointer
                if len(exact) <= 120 and _REFERENCE_INPUT_POINTER.fullmatch(exact):
                    return {'resolved_reference_input_pointer':exact}
            return deepcopy(value)

        groups, gaps = {}, list(slot.get('pool_gaps', []))
        current = actual.get(slot['slot_id'], {})
        current_env = current.get('ENV') or {}
        current_coverage = current_env.get('coverage_comparison_key')
        reused = (validated_reused_ENV or {}).get(slot['slot_id'])
        if reused is not None:
            need(reused == current_env, 'REFERENCE_REUSED_ACTUAL_VALUE_CHANGED')
            current_coverage = C_coverage_comparison_key(bundle['ENV_context'], current_env['C_coverage'])
        outside = deepcopy(slot.get('outside_uuid_set', []));resolved = set()
        for member_index, member in enumerate(slot['members']):
            member_path = '/members/'+str(member_index)
            identity = _identity(member, declared_recipes=bundle.get('reference_uuid_view_version') == REFERENCE_UUID_VIEW_VERSION)
            if identity is None:
                declarations = _prepared_reference_datasets(member)
                declared = {row['dataset_uuid'] for row in declarations if _uuid(row.get('dataset_uuid'))}
                if declared:
                    for uuid in sorted(declared):
                        versions = sorted({row['dataset_version'] for row in declarations if row.get('dataset_uuid') == uuid
                            and type(row.get('dataset_version')) is str and row['dataset_version']})
                        version = versions[0] if len(versions) == 1 else None
                        group = groups.setdefault(uuid, {'identity': {'dataset_uuid': uuid, 'dataset_version': version},
                            'member': None, 'variants': {}, 'source_refs': []})
                        use_key = _reference_use_key(member, bundle['ENV_context'])
                        group.setdefault('unresolved_variants', {})[use_key] = member
                        group.setdefault('excluded_variant_reasons', {})[use_key] = ['REFERENCE_MEMBER_ENV_DATASET_DECLARATIONS_NOT_UNIQUE:' + uuid]
                        group.setdefault('reference_provenance', []).append(
                            evidence_copy(member.get('reference_provenance'),member_path+'/reference_provenance'))
                        previous = group['identity'].get('dataset_version')
                        group['declared_dataset_versions'] = sorted(set(group.get('declared_dataset_versions', []))
                            | set(versions) | ({previous} if previous else set()))
                        group['identity']['dataset_version'] = (group['declared_dataset_versions'][0]
                            if len(group['declared_dataset_versions']) == 1 else None)
                        if len(group['declared_dataset_versions']) > 1:
                            group.setdefault('unresolved_reasons', []).append('REFERENCE_UUID_MULTIPLE_DECLARED_VERSIONS:' + uuid)
                elif not any(member.get('candidate_source_key') is not None and
                        declared['provenance'].get('candidate_source_key') == member['candidate_source_key']
                        for declared in slot.get('uuid_inventory', [])):
                    outside.append({'candidate_source_key': member.get('candidate_source_key'),
                        'reason': 'NO_DECLARED_ENV_UUID_IN_IMPORTED_PROFILE_VIEW'})
                continue
            composite = identity.get('reference_kind') == 'fixed_recipe'
            grouped_recipe = composite or identity.get('reference_kind') == 'package_recipe'
            uuid = identity['reference_key'] if grouped_recipe else identity['dataset_uuid']
            if grouped_recipe:
                resolved.update((member.get('candidate_source_key'), row['dataset_uuid'], row['dataset_version'])
                    for row in identity['source_datasets'])
            exclusion = None
            current_obj = current_env.get('input_object') or {}
            current_recipe = (current_obj.get('factors', {}).get('A1-A3') or {}).get('fixed_recipe')
            comparison = _bounded_comparison(member['ENV_input'], current_obj, bundle['scope'])
            if composite:
                exclusion = _composition_reasons(member, adopted_context=(
                    _adopted_recipe_context(member['ENV_input'], bundle['scope']) if comparison else None)) or None
            if composite or current_recipe:
                method = _exact_comparison_method(member['ENV_input'])
                if comparison is None and (method is None or method != _exact_comparison_method(current_obj)):
                    exclusion = list(dict.fromkeys((exclusion or []) + ['REFERENCE_COMPOSITE_METHOD_NOT_COMPARABLE']))
            if not package_totals and not slot.get('display_envelope_policy_ref'):
                if not (type(current_coverage) is str and len(current_coverage)==64
                        and all(char in '0123456789abcdef' for char in current_coverage)):
                    exclusion = 'REFERENCE_CURRENT_SLOT_ENV_COVERAGE_UNAVAILABLE'
                elif member['ENV_reasons']:
                    exclusion = list(dict.fromkeys((exclusion or []) + member['ENV_reasons']))
                elif exclusion is None:
                    try:
                        member_coverage = C_coverage_comparison_key(bundle['ENV_context'], resolve_C_coverage(member['ENV_input']))
                        if member_coverage != current_coverage:exclusion = 'REFERENCE_ENV_MODULE_COVERAGE_NOT_COMPARABLE'
                    except (ValueError,KeyError,TypeError):
                        exclusion = 'REFERENCE_ENV_MODULE_COVERAGE_NOT_COMPARABLE'
            if exclusion is not None:
                group = groups.setdefault(uuid, {'identity':identity, 'member':None, 'variants':{}, 'source_refs':[]})
                key = _reference_use_key(member, bundle['ENV_context'])
                group.setdefault('unresolved_variants', {})[key] = member
                group.setdefault('excluded_variant_reasons', {})[key] = exclusion if type(exclusion) is list else [exclusion]
                versions = set(group.get('declared_dataset_versions', []))
                versions.update(v for v in (group['identity'].get('dataset_version'),identity.get('dataset_version')) if v)
                group['declared_dataset_versions'] = sorted(versions)
                if len(versions)>1:group.setdefault('unresolved_reasons', []).append('REFERENCE_UUID_MULTIPLE_DECLARED_VERSIONS:'+uuid)
                group.setdefault('identity_lineage', []).extend(
                    evidence_copy(item,member_path+'/reference_datasets/'+str(index))
                    for index,item in enumerate(member.get('reference_datasets', [])))
                if member.get('reference_provenance') is not None:
                    group.setdefault('reference_provenance', []).append(
                        evidence_copy(member['reference_provenance'],member_path+'/reference_provenance'))
                continue
            resolved.add((member.get('candidate_source_key'), uuid, identity.get('dataset_version')))
            source_unit = (member['ENV_input'].get('quantity_reconciliation', {}).get('source_quantity') or {}).get('unit')
            incoming_semantics = _semantics(member, native_methods=native_routes and source_unit in ('m2', 'kg', 't'),
                package_totals=package_totals)
            group = groups.setdefault(uuid, {'identity': identity, 'member': member, 'semantics': incoming_semantics,
                'variants': {}, 'source_refs': []})
            if not grouped_recipe and not identity.get('dataset_version'):
                use_key = _reference_use_key(member, bundle['ENV_context'])
                group.setdefault('unresolved_variants', {})[use_key] = member
                group.setdefault('excluded_variant_reasons', {})[use_key] = ['REFERENCE_UUID_DECLARED_VERSION_UNAVAILABLE:' + uuid]
                if not group['variants']:group['member'] = None
                continue
            if group.get('member') is None:
                group.update(identity=identity, member=member, semantics=incoming_semantics)
            group['semantics'], source_conflict = _merge_source_semantics(group['semantics'], incoming_semantics)
            method_conflict = not composite and any(len(factor.get('source_method', [])) > 1 for factor in incoming_semantics['factors'].values())
            if group['identity'] != identity or source_conflict or method_conflict:
                group.setdefault('unresolved_reasons', []).append('REFERENCE_UUID_VERSION_OR_ENV_SEMANTICS_CONFLICT:' + uuid)
                group.setdefault('conflicting_declarations', []).append({'identity': deepcopy(identity),
                    'reference_provenance': evidence_copy(member.get('reference_provenance'),member_path+'/reference_provenance'),
                    'candidate_source_key': member.get('candidate_source_key')})
            versions = set(group.get('declared_dataset_versions', []))
            versions.update(value for value in (group['identity'].get('dataset_version'), identity.get('dataset_version')) if value)
            group['declared_dataset_versions'] = sorted(versions)
            if not grouped_recipe:
                group['identity']['dataset_version'] = group['declared_dataset_versions'][0] if len(versions) == 1 else None
            key = _reference_use_key(member, bundle['ENV_context'])
            group['variants'].setdefault(key, member)
            group.setdefault('variant_operand_paths', {}).setdefault(key, member_path)
            group['source_refs'].append(evidence_copy(member['ENV_input'].get('factors', {}).get('A1-A3', {}).get('source_ref'),
                member_path+'/ENV_input/factors/A1-A3/source_ref'))
            group.setdefault('identity_lineage', []).extend(
                evidence_copy(item,member_path+'/reference_datasets/'+str(index))
                for index,item in enumerate(member.get('reference_datasets', [])))
            if member.get('reference_provenance') is not None:
                group.setdefault('reference_provenance', []).append(
                    evidence_copy(member['reference_provenance'],member_path+'/reference_provenance'))
        for inventory_index, declared in enumerate(slot.get('uuid_inventory', [])):
            uuid, version = declared['dataset_uuid'], declared.get('dataset_version')
            key = declared['provenance'].get('candidate_source_key')
            if key is not None and any(k == key and u == uuid and (version is None or v == version) for k, u, v in resolved):continue
            group = groups.setdefault(uuid, {'identity': {'dataset_uuid': uuid, 'dataset_version': version},
                'member': None, 'variants': {}, 'source_refs': []})
            versions = set(group.get('declared_dataset_versions', []))
            versions.update(value for value in (group['identity'].get('dataset_version'), version) if value)
            group['declared_dataset_versions'] = sorted(versions)
            if len(versions)>1:
                group['identity']['dataset_version'] = None
                group.setdefault('unresolved_reasons', []).append('REFERENCE_UUID_MULTIPLE_DECLARED_VERSIONS:' + uuid)
            reason = ('REFERENCE_UUID_DECLARED_VERSION_UNAVAILABLE:' if version is None else 'REFERENCE_UUID_NATIVE_ENV_FACTS_UNAVAILABLE:') + uuid
            declared_proof = evidence_copy(declared['provenance'],'/uuid_inventory/'+str(inventory_index)+'/provenance')
            group.setdefault('inventory_exclusions', []).append({'reason':reason, 'provenance':declared_proof})
            group.setdefault('reference_provenance', []).append(declared_proof)
        width = slot['width']
        row = {'slot_id': slot['slot_id'], 'status': 'unknown', 'method': output_method, 'label': LABEL,
            'uuid_count': len(groups), 'pool_ref': deepcopy(slot['pool_ref']), 'width': deepcopy(width),
            'members': [], 'reason_codes': gaps, 'outside_uuid_set': outside,
            'within_uuid_policy': 'qualified_comparable_Use_plan_extrema_with_explicit_exclusions'}
        if not groups:gaps.append('REFERENCE_UUID_POOL_UNAVAILABLE')
        try:
            width_value = Decimal(width['lexeme']) if type(width) is dict and width.get('unit') == 'm' else None
            valid_width = width_value is not None and width_value.is_finite() and width_value > 0
        except (InvalidOperation, KeyError, TypeError):
            valid_width = False
        if bundle['area'] is None:gaps.append('REFERENCE_FORMAL_COMPONENT_AREA_UNAVAILABLE')
        current = actual.get(slot['slot_id'], {})
        prior = {item.get('candidate_source_key'): item for item in current.get('candidate_pool', {}).get('members', [])}
        current_key = current.get('candidate_source_key') or slot.get('actual_source_key')
        if current_key:prior[current_key] = current
        for uuid, group in sorted(groups.items()):
            all_variants = {**group.get('unresolved_variants', {}), **group['variants']}
            item = {**group['identity'], 'source_refs': group['source_refs'], 'status': 'unknown',
                'use_variant_count': len(all_variants), 'qualified_use_count': 0, 'use_variants': []}
            for key in ('identity_lineage', 'conflicting_declarations', 'reference_provenance', 'declared_dataset_versions'):
                if group.get(key):item[key] = deepcopy(group[key])
            unresolved = list(group.get('unresolved_reasons', []))
            factor_intervals = {}
            for module in sorted({module for member in all_variants.values() for module in member['ENV_input'].get('factors', {}) if module != 'D'}):
                declarations = [{'value_lexeme': str(_factor_source_value(member['ENV_input']['factors'][module])),
                    'source_Use_ref': _reference_use_ref(member),
                    'source_ref': evidence_copy(member['ENV_input']['factors'][module].get('source_ref'),
                        group['variant_operand_paths'][use_key]+'/ENV_input/factors/'+module+'/source_ref')}
                    for use_key,member in group['variants'].items() if module in member['ENV_input'].get('factors', {})
                    and member['ENV_input']['factors'][module].get('status') == 'available'
                    and _factor_source_value(member['ENV_input']['factors'][module]) is not None]
                if declarations:
                    comparison = compare_numeric_group([row['value_lexeme'] for row in declarations], relative_limit=REFERENCE_SOURCE_PRECISION_POLICY['relative_limit'])
                    factor_intervals[module] = {**comparison, 'declarations': declarations}
                    if not comparison['within_limit']:unresolved.append('REFERENCE_SOURCE_FACTOR_PRECISION_SPREAD_EXCEEDED:' + uuid + ':' + module)
            item['source_factor_intervals'] = factor_intervals
            item['source_precision_policy'] = deepcopy(REFERENCE_SOURCE_PRECISION_POLICY)
            item['excluded_declarations'] = deepcopy(group.get('inventory_exclusions', []))
            gaps.extend(row['reason'] for row in item['excluded_declarations'])
            if 'reference_key' not in group['identity'] and not group['identity'].get('dataset_version'):
                unresolved.append(('REFERENCE_UUID_MULTIPLE_DECLARED_VERSIONS:' if len(group.get('declared_dataset_versions', [])) > 1
                    else 'REFERENCE_UUID_DECLARED_VERSION_UNAVAILABLE:') + uuid)
            if not group['variants'] or unresolved:
                details = [reason for reasons in group.get('excluded_variant_reasons', {}).values() for reason in reasons]
                details.extend(row['reason'] for row in item['excluded_declarations'])
                item['reason_codes'] = list(dict.fromkeys(unresolved + details or ['REFERENCE_UUID_NATIVE_ENV_FACTS_UNAVAILABLE:' + uuid]))
                item['use_variants'] = [{'use_variant_key': key, 'source_Use_ref': _reference_use_ref(member),
                    'reference_input_sha256': key, 'status': 'unknown', 'reason_codes': item['reason_codes']}
                    for key, member in sorted(all_variants.items())]
                gaps.extend(item['reason_codes']);row['members'].append(item);continue
            for key, member in sorted(group.get('unresolved_variants', {}).items()):
                reasons = group['excluded_variant_reasons'][key]
                item['use_variants'].append({'use_variant_key':key, 'source_Use_ref':_reference_use_ref(member),
                    'reference_input_sha256':key, 'status':'unknown', 'reason_codes':reasons})
                gaps.extend(reasons)
            for key, member in sorted(group['variants'].items()):
                variant = {'use_variant_key': key, 'reference_input_sha256': key,
                    'source_Use_ref': _reference_use_ref(member), 'candidate_source_key': member.get('candidate_source_key'),
                    'status': 'unknown'}
                comparison = _bounded_comparison(member['ENV_input'], current_env.get('input_object') or {}, bundle['scope'])
                if comparison is not None:variant['comparison_basis'] = comparison
                reasons = list(member['ENV_reasons'])
                obj = member['ENV_input'];quantity = obj.get('quantity_reconciliation', {}).get('source_quantity') or {}
                unit = quantity.get('unit')
                if package_totals and unit is None:
                    unit = (obj.get('quantity_reconciliation', {}).get('declared_reference_flow') or {}).get('unit')
                native_extent = native_routes and unit in ('m2', 'kg', 't')
                if not native_extent and not valid_width:
                    reasons.append('REFERENCE_MODEL_LAYER_THICKNESS_UNAVAILABLE')
                try:amount = Decimal(str(quantity.get('value')))
                except InvalidOperation:amount = None
                if native_extent:
                    if amount is None or not amount.is_finite() or amount <= 0:
                        reasons.append('REFERENCE_POSITIVE_QUALIFIED_NATIVE_EXTENT_REQUIRED')
                    if area is None or not area.is_finite() or area <= 0:
                        reasons.append('REFERENCE_FORMAL_COMPONENT_AREA_UNAVAILABLE')
                    if unit in ('kg', 't') and (not quantity.get('origin') or not quantity.get('physical_state')):
                        reasons.append('ACCEPTED_PRODUCT_MASS_INPUT_BINDING_REQUIRED')
                elif unit != 'm3' or amount is None or not amount.is_finite() or amount <= 0:
                    reasons.append('REFERENCE_POSITIVE_NATIVE_VOLUME_REQUIRED')
                if not reasons:
                    env = prior.get(member.get('candidate_source_key'), {}).get('ENV')
                    reuse_env = False
                    if env is not None and (env.get('input_object') != obj or env.get('input_context') != bundle['ENV_context']):
                        from .domain_execution import _ENV_dependencies
                        reuse_env = (reused == env and
                            _ENV_dependencies(env['input_context'], 'context_sha256') ==
                                _ENV_dependencies(bundle['ENV_context'], 'context_sha256') and
                            _ENV_dependencies(env['input_object'], 'object_sha256') ==
                                _ENV_dependencies(obj, 'object_sha256'))
                        if not reuse_env:env = None
                    if env is None or env['cumulative_excluding_D']['status'] != 'available':
                        try:env = evaluate_shared_object_candidate(bundle['ENV_context'], obj, kernel=kernel)
                        except ValueError as error:reasons.append('REFERENCE_ENV_INPUT_REFUSED:' + str(error));env = None
                    if env is not None:
                        value = env['cumulative_excluding_D']
                        if value['status'] != 'available':
                            reasons.extend(request['reason'] for request in env.get('evidence_requests', []))
                            reasons.append('REFERENCE_FIFTY_YEAR_ENV_UNAVAILABLE')
                        else:
                            with localcontext() as context:
                                context.prec = 50
                                total = Decimal(str(value['value']))
                                if native_extent:
                                    intensity = total / area
                                    variant.update(reference_intensity_basis='qualified_native_extent_per_formal_component_area',
                                        reference_native_quantity_unit=unit)
                                else:
                                    factor = total / amount
                                    intensity = factor * Decimal(width['lexeme'])
                                    variant['factor_50y_per_m3_lexeme'] = str(factor)
                                variant.update(status='available', intensity_lexeme=str(intensity),
                                    selected_C_modules=deepcopy(obj['selected_C_modules']),
                                    coverage_comparison_key=(C_coverage_comparison_key(bundle['ENV_context'], env['C_coverage'])
                                        if reuse_env else env['coverage_comparison_key']))
                variant['reason_codes'] = list(dict.fromkeys(reasons))
                gaps.extend(reasons);item['use_variants'].append(variant)
            reasons = [reason for variant in item['use_variants'] for reason in variant['reason_codes']]
            qualified = [variant for variant in item['use_variants'] if variant['status'] == 'available' and not variant['reason_codes']]
            factor_variants = []
            for variant in qualified:
                member = group['variants'][variant['use_variant_key']]
                signature = {module: _factor_source_value(factor) for module, factor in member['ENV_input']['factors'].items() if module != 'D'}
                same = next((row for row in factor_variants if row['signature'] == signature), None)
                origin = {'reference_use_key': variant['use_variant_key'], 'source_Use_ref': _reference_use_ref(member),
                    'factor_refs': {module: evidence_copy(factor.get('source_ref'),group['variant_operand_paths'][variant['use_variant_key']]
                        +'/ENV_input/factors/'+module+'/source_ref') for module, factor in member['ENV_input']['factors'].items() if module != 'D'}}
                if same is None:factor_variants.append({'signature':signature, 'member':member, 'origins':[origin], 'key':variant['use_variant_key']})
                else:same['origins'].append(origin)
                variant.update(lower_intensity_lexeme=variant['intensity_lexeme'], upper_intensity_lexeme=variant['intensity_lexeme'])
            item['factor_variant_count'] = len(factor_variants)
            item['factor_variants'] = [{'factor_variant_key':row['key'], 'source_origins':row['origins'],
                'coherent_module_values':{module:str(value) if value is not None else None for module,value in row['signature'].items()}}
                for row in factor_variants]
            coverages = {variant['coverage_comparison_key'] for variant in qualified}
            if not package_totals and len(coverages) > 1:reasons.append('REFERENCE_ENV_MODULE_COVERAGE_NOT_COMPARABLE')
            if qualified and (package_totals or len(coverages) == 1):
                low = min(qualified, key=lambda variant: Decimal(variant['lower_intensity_lexeme']))
                high = max(qualified, key=lambda variant: Decimal(variant['upper_intensity_lexeme']))
                item.update(status='available', lower_intensity_lexeme=low['lower_intensity_lexeme'],
                    upper_intensity_lexeme=high['upper_intensity_lexeme'], lower_use_variant_key=low['use_variant_key'],
                    upper_use_variant_key=high['use_variant_key'], coverage_comparison_key=low['coverage_comparison_key'],
                    qualified_use_count=len(qualified), coverage_status='complete' if len(qualified)==len(item['use_variants']) else 'partial')
                if low['lower_intensity_lexeme'] == high['upper_intensity_lexeme']:
                    item.update(intensity_lexeme=low['lower_intensity_lexeme'])
            item['reason_codes'] = list(dict.fromkeys(reasons));gaps.extend(reasons);row['members'].append(item)
        coverages = {item['coverage_comparison_key'] for item in row['members'] if item['status'] == 'available'}
        current_env = current.get('ENV');current_coverage = current_env.get('coverage_comparison_key') if current_env else None
        if reused is not None:
            current_coverage = C_coverage_comparison_key(bundle['ENV_context'], current_env['C_coverage'])
        if not package_totals and not slot.get('display_envelope_policy_ref') and (len(coverages) > 1 or
                (current_coverage and coverages and current_coverage not in coverages)):
            gaps.append('REFERENCE_ENV_MODULE_COVERAGE_NOT_COMPARABLE')
            for item in row['members']:
                if item['status'] == 'available' and (not current_coverage or item['coverage_comparison_key'] != current_coverage):
                    item.update(status='unknown', qualified_use_count=0)
                    item['reason_codes'].append('REFERENCE_ENV_MODULE_COVERAGE_NOT_COMPARABLE')
        qualified = [item for item in row['members'] if item['status'] == 'available']
        use_keys = {variant['use_variant_key'] for item in row['members'] for variant in item['use_variants']}
        qualified_keys = {variant['use_variant_key'] for item in qualified for variant in item['use_variants']
            if variant['status'] == 'available' and not variant['reason_codes']}
        all_uuids = {source['dataset_uuid'] for item in row['members'] for source in _identity_datasets(item)}
        qualified_uuids = {source['dataset_uuid'] for item in qualified for source in _identity_datasets(item)}
        row.update(uuid_count=len(all_uuids), qualified_uuid_count=len(qualified_uuids), excluded_uuid_count=len(all_uuids-qualified_uuids),
            reference_candidate_count=len(row['members']), qualified_reference_candidate_count=len(qualified),
            use_variant_count=len(use_keys), qualified_use_count=len(qualified_keys), excluded_use_count=len(use_keys-qualified_keys),
            excluded_uuids=[{'dataset_uuid':source['dataset_uuid'],'dataset_version':source['dataset_version'],
                'reason_codes':deepcopy(item['reason_codes'])}
                for item in row['members'] if item['status'] != 'available' for source in _identity_datasets(item)
                if source['dataset_uuid'] not in qualified_uuids],
            excluded_uses=[{'dataset_uuid':item['dataset_uuid'], 'dataset_version':item['dataset_version'],
                **({key:deepcopy(item[key]) for key in ('reference_kind','reference_key','source_datasets')}
                    if 'reference_key' in item else {}), **deepcopy(variant),
                'reason_codes':list(dict.fromkeys(variant['reason_codes']+item['reason_codes']))}
                for item in row['members'] for variant in item['use_variants'] if variant['use_variant_key'] not in qualified_keys])
        row['precision_intervals'] = [{'dataset_uuid':item['dataset_uuid'], 'dataset_version':item['dataset_version'],
            'modules':{module:{key:value for key,value in facts.items() if key!='declarations'}
                for module,facts in item['source_factor_intervals'].items() if Decimal(facts['absolute_difference_lexeme'])!=0}}
            for item in qualified if any(Decimal(facts['absolute_difference_lexeme'])!=0 for facts in item['source_factor_intervals'].values())]
        row['precision_interval_uuid_count'] = len(row['precision_intervals'])
        row['coverage_status'] = 'complete' if qualified and not gaps and not outside and len(qualified)==len(groups) else 'partial' if qualified else 'unavailable'
        row['reason_codes'] = list(dict.fromkeys(gaps))
        adopted = [variant['comparison_basis'] for item in qualified for variant in item['use_variants']
                   if variant['status'] == 'available' and variant.get('comparison_basis')]
        if adopted:
            row['comparison_basis'] = {'classification': 'provisional_early_design_comparison',
                'policy': 'mas-adopted-recipe-reference-comparison/1.0',
                'common_method_proven': False, 'source_proven_handover': False,
                'references': list({digest(value): value for value in adopted}.values())}
        if qualified and area is not None and area.is_finite() and area > 0:
            low = min(qualified, key=lambda item: Decimal(item['lower_intensity_lexeme']))
            high = max(qualified, key=lambda item: Decimal(item['upper_intensity_lexeme']))
            with localcontext() as context:
                context.prec = 50;area = Decimal(bundle['area']['value_lexeme'])
                row.update(status='available', lower_intensity_lexeme=low['lower_intensity_lexeme'],
                    upper_intensity_lexeme=high['upper_intensity_lexeme'],
                    lower_lexeme=str(Decimal(low['lower_intensity_lexeme']) * area),
                    upper_lexeme=str(Decimal(high['upper_intensity_lexeme']) * area),
                    lower_uuid=low['dataset_uuid'], upper_uuid=high['dataset_uuid'],
                    lower_reference=_endpoint(low,'lower'), upper_reference=_endpoint(high,'upper'))
        if package_totals:
            row['comparison_policy'] = 'complete_package_declared_50y_totals'
            row['selected_C_modules_may_differ'] = True
        results.append(row)
    return {'schema_version': output_method, 'scope': bundle['scope'], 'actual_result_ref': bundle['actual_result_ref'],
        **({'reference_output_evidence_format':REFERENCE_OUTPUT_EVIDENCE_FORMAT} if reference_output_evidence else {}),
        'area': bundle['area'], 'slots': results, 'display_only': True, 'actual_assessment_recalculated': False}


def reference_position(actual, lower, upper):
    """A known interval does not invent a position for an outside actual value."""
    from assessment_bounds_r1.assessment_bounds import _position, GREY
    try:
        result = _position(actual, lower, upper)
        kind = result['range_kind'] if result['range_kind']=='single_value_no_difference_claim' else 'qualified_reference_set_interval'
        return {**result, 'position_status':'within_reference_set', 'range_kind':kind}
    except ValueError as error:
        if str(error) != 'ACTUAL_OUTSIDE_CANDIDATE_POOL':raise
        import math
        with localcontext() as context:
            context.prec = max(80, sum(len(Decimal(value).as_tuple().digits) for value in (actual,lower,upper)) + 20)
            number = Decimal(actual)
            for side, endpoint in (('lower',lower),('upper',upper)):
                bound = Decimal(endpoint)
                if (number == 0) != (bound == 0) or number.is_signed() != bound.is_signed():continue
                binary = float(endpoint)
                if not math.isfinite(binary):continue
                # Preserve the existing maximum relative budget under unit rescaling.
                relative_limit = Decimal(2) ** -52 * 32
                limit = abs(bound) * relative_limit
                difference = abs(number - Decimal(endpoint))
                if difference <= limit:
                    result = reference_position(endpoint,lower,upper)
                    result['native_endpoint_roundoff'] = {'policy':'mas-native-binary64-endpoint-display/1.1',
                        'binary64_epsilon_multiple':32,'relative_limit_lexeme':str(relative_limit),'endpoint':side,'actual_lexeme':actual,'endpoint_lexeme':endpoint,
                        'absolute_difference_lexeme':str(difference),'maximum_difference_lexeme':str(limit),
                        'actual_and_bounds_unchanged':True,'display_position_only':True}
                    return result
        with localcontext() as context:
            context.prec = 50;middle = (Decimal(lower) + Decimal(upper))/2
        return {'midpoint_lexeme':str(middle), 'color':GREY, 'marker':None,
            'position_status':'outside_reference_set', 'range_kind':'actual_outside_qualified_reference_set'}


def reference_coverage(row):
    keys = ('coverage_status','uuid_count','qualified_uuid_count','excluded_uuid_count','use_variant_count',
        'qualified_use_count','excluded_use_count','excluded_uuids','excluded_uses','outside_uuid_set','reason_codes',
        'precision_interval_uuid_count','precision_intervals','reference_candidate_count','qualified_reference_candidate_count','comparison_basis')
    return {'policy':'qualified_comparable_reference_set_with_explicit_exclusions',
        'source_precision_policy':deepcopy(REFERENCE_SOURCE_PRECISION_POLICY),
        **{key:deepcopy(row[key]) for key in keys if key in row}}


def reference_output_evidence(facts, *, slot_index=None):
    """Expand exact source pointers for explicit evidence detail."""
    if 'reference_output_evidence_format' not in facts:
        return deepcopy(facts if slot_index is None else facts['slots'][slot_index])
    need(facts['reference_output_evidence_format'] == REFERENCE_OUTPUT_EVIDENCE_FORMAT,
         'REFERENCE_OUTPUT_EVIDENCE_FORMAT_REQUIRED')
    inputs = facts.get('resolved_reference_inputs')
    need(type(inputs) is dict and inputs.get('scope') == facts['scope']
         and inputs.get('schema_version') == facts['schema_version']
         and inputs.get('actual_result_ref') == facts['actual_result_ref'],
         'REFERENCE_OUTPUT_EVIDENCE_ORIGINAL_INPUT_REQUIRED')

    def restore(value, slot_index):
        if type(value) is list:
            return [restore(item, slot_index) for item in value]
        if type(value) is not dict:
            return value
        if 'resolved_reference_input_pointer' not in value:
            return {key:restore(item, slot_index) for key,item in value.items()}
        pointer = value['resolved_reference_input_pointer']
        match = _REFERENCE_INPUT_POINTER.fullmatch(pointer) if type(pointer) is str and len(pointer) <= 120 else None
        need(set(value) == {'resolved_reference_input_pointer'} and match is not None
             and int(match[1]) == slot_index, 'REFERENCE_OUTPUT_EVIDENCE_POINTER_REQUIRED')
        target = inputs
        try:
            for field in pointer.split('/')[1:]:
                target = target[int(field)] if type(target) is list else target[field]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise ValueError('REFERENCE_OUTPUT_EVIDENCE_POINTER_REQUIRED') from error
        need(type(target) is dict and bool(target), 'REFERENCE_OUTPUT_EVIDENCE_POINTER_REQUIRED')
        return deepcopy(target)

    need([row['slot_id'] for row in facts['slots']] == [row['slot_id'] for row in inputs['slots']],
         'REFERENCE_OUTPUT_EVIDENCE_SLOT_ORDER_CHANGED')
    if slot_index is not None:
        return restore(facts['slots'][slot_index],slot_index)
    slots = [restore(row, index) for index,row in enumerate(facts['slots'])]
    return {**{key:deepcopy(value) for key,value in facts.items() if key not in ('slots','reference_output_evidence_format')},
            'slots':slots}


def read_reference_members(namespace, scope, reference):
    """Read one exact owning result's source detail for an explicit caller."""
    need(type(reference) is dict and set(reference) == {'result_id','result_sha256','json_pointer'},
         'REFERENCE_MEMBER_DETAIL_EXACT_LOCATOR_REQUIRED')
    pointer = reference['json_pointer']
    match = re.fullmatch(r'/facts/slots/(0|[1-9][0-9]*)/members', pointer) if type(pointer) is str and len(pointer) <= 90 else None
    need(match is not None, 'REFERENCE_MEMBER_DETAIL_EXACT_LOCATOR_REQUIRED')
    result = namespace.read_result(reference['result_id'],reference['result_sha256'],scope)['result']
    facts = result['facts']
    index = int(match[1])
    need(facts.get('display_only') is True and facts.get('scope') == scope
         and index < len(facts['slots']), 'REFERENCE_MEMBER_DETAIL_EXACT_LOCATOR_REQUIRED')
    return reference_output_evidence(facts,slot_index=index)['members']

def _validated_reused_ENV(owner, prepared, saved, *, actual_ENV=None):
    """Original predecessor/result checks, without rebinding or executing its ENV."""
    from .domain_execution import _ENV_dependencies, _ENV_slot_dependencies, assessment_domain_results, domain_input, same_component_scope
    if actual_ENV is None:
        actual_ENV = assessment_domain_results(owner, prepared, saved).get('ENV')
    if actual_ENV is not None:
        saved = actual_ENV
    body = saved['result'];facts = body['facts']
    need(digest(body) == saved['result_sha256'] and body['scope'] == prepared['scope']
        and body['input_sha256'] == (digest(domain_input(prepared, 'ENV')) if facts.get('domain') == 'ENV'
            else digest(prepared)), 'REFERENCE_CURRENT_ORIGINAL_ACTUAL_BINDING')
    slots = {row['slot_id']:row for row in prepared['slots']}
    namespace = owner.entry.namespace
    output = {}
    source_inputs, source_results = {}, {}
    for row in facts['slots']:
        proof = row.get('ENV_reuse_provenance')
        if proof is None:continue
        ref = proof['scientific_input_ref']
        need(set(ref) == {'preparation_id','scope','input_sha256'}
            and set(proof['original_result_ref']) == {'result_id','result_sha256'}, 'REFERENCE_REUSED_ACTUAL_EXACT_SOURCE_REFS')
        source_key = canonical(ref)
        if source_key not in source_inputs:
            source = namespace.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
            need(digest(source) == ref['input_sha256'] and source['scope'] == ref['scope']
                and same_component_scope(source['scope'],prepared['scope'])
                and _ENV_dependencies(source['ENV_context'],'context_sha256') ==
                    _ENV_dependencies(prepared['ENV_context'],'context_sha256'), 'REFERENCE_REUSED_ACTUAL_SOURCE_CONTEXT')
            source_inputs[source_key] = source, digest(domain_input(source,'ENV'))
        source, sha = source_inputs[source_key]
        original = proof['original_result_ref']
        result_key = source_key, canonical(original)
        if result_key not in source_results:
            owned = namespace.read_result(original['result_id'],original['result_sha256'],source['scope'])
            source_body = owned['result']
            need(digest(source_body) == original['result_sha256'] and source_body['scope'] == source['scope']
                and source_body['facts']['scope'] == source['scope'] and source_body['input_sha256'] == sha
                and source_body['facts'].get('domain') == 'ENV'
                and source_body['facts'].get('consumed_input_sha256') == sha, 'REFERENCE_REUSED_ACTUAL_SOURCE_RESULT')
            source_results[result_key] = source_body
        source_body = source_results[result_key]
        found = [(index,value) for index,value in enumerate(source_body['facts']['slots'])
            if value['slot_id'] == row['slot_id'] and value.get('candidate_source_key') == row.get('candidate_source_key')]
        old = next(slot for slot in source['slots'] if slot['slot_id'] == row['slot_id'])
        slot = slots[row['slot_id']]
        evidence = slot.get('source_evidence');evidence = evidence if type(evidence) is list else [evidence] if evidence else []
        need(len(found) == 1 and proof['json_pointer'] == '/facts/slots/'+str(found[0][0])+'/ENV'
            and found[0][1]['ENV'] == row['ENV'] and proof.get('reexecuted') is False
            and all(old.get(key) == slot.get(key) for key in ('binding','ENV_reasons','source_evidence','candidate_source_key'))
            and _ENV_slot_dependencies(old,source['ENV_context']) == _ENV_slot_dependencies(slot,prepared['ENV_context'])
            and proof.get('ENV_input_sha256') == digest(slot['ENV_input'])
            and proof.get('ENV_context_sha256') == digest(prepared['ENV_context'])
            and proof.get('ENV_value_sha256') == digest(row['ENV'])
            and proof.get('source_ENV_context_sha256',digest(source['ENV_context'])) == digest(source['ENV_context'])
            and proof.get('source_ENV_input_sha256',digest(old['ENV_input'])) == digest(old['ENV_input'])
            and proof.get('binding_rule_version','mas-env-cross-snapshot-slot-reuse/1.0') == 'mas-env-cross-snapshot-slot-reuse/1.0'
            and proof.get('source_evidence_sha256') == digest(evidence), 'REFERENCE_REUSED_ACTUAL_ORIGINAL_PROVENANCE')
        output[row['slot_id']] = deepcopy(row['ENV'])
    return output


def _reference_slot_dependencies(slot, context):
    from .domain_execution import _ENV_slot_dependencies
    value = deepcopy(slot)
    pool = value.get('pool_ref')
    if type(pool) is dict:
        # This carrier is rehashed from the snapshot-bound member objects below.
        pool.pop('record_id', None);pool.pop('sha256', None)
    for member in value['members']:
        member['ENV_input'] = _ENV_slot_dependencies(member, context)
    return value


def _reference_area_dependencies(area):
    value = deepcopy(area)
    if type(value) is dict:
        value.pop('snapshot_id', None)
        binding = value.get('binding_ref')
        if type(binding) is dict:
            for key in ('bytes', 'sha256', 'snapshot_id'):binding.pop(key, None)
    return value


def _project_reused_bounds(owner, prepared, saved, reference, bundle, _visited=()):
    """Read exact prior bounds under current dependencies; saved bodies stay immutable."""
    need(digest(reference['result']) == reference['result_sha256']
        and reference['result']['scope'] == prepared['scope']
        and reference['result']['input_sha256'] == digest(bundle)
        and reference['result']['facts']['actual_result_ref'] ==
            {key:saved[key] for key in ('result_id','result_sha256')}, 'REFERENCE_CURRENT_ORIGINAL_BOUND_BINDING')
    reused = _validated_reused_ENV(owner, prepared, saved)
    if not reused:return reference
    current_facts = reference['result']['facts']
    if all(row['status'] == 'available' or row['slot_id'] not in reused for row in current_facts['slots']):
        return reference
    identity = (digest(prepared['scope']),digest(prepared))
    need(identity not in _visited and len(_visited) < 32, 'REFERENCE_BOUND_PREDECESSOR_CYCLE_OR_BUDGET')
    _visited = (*_visited,identity)
    namespace = owner.entry.namespace
    prior_ref = prepared.get('previous_scientific_input_ref')
    if prior_ref is None:return reference
    try:
        prior = namespace.preparation(prior_ref['preparation_id'], prior_ref['scope'], prior_ref['input_sha256'])
    except namespace.archived_restore_error as error:
        if (error.kind, error.identity) != ('preparation', prior_ref['preparation_id']):
            raise
        return reference
    need(digest(prior) == prior_ref['input_sha256'] and prior['scope'] == prior_ref['scope'],
         'REFERENCE_PRIOR_ORIGINAL_INPUT_BINDING')
    actual = namespace.assessment_operation_state(prior_ref)
    if actual['state'] != 'COMPLETED':return reference
    prior_bundle = reference_input(prior, actual['sealed_result'], reference_method=bundle['schema_version'],
        legacy_quantity_routes='reference_quantity_route_policy' not in bundle)
    for key in ('reference_dependencies', 'reference_imports'):
        if key in bundle:prior_bundle[key] = deepcopy(bundle[key])
    sha = digest(prior_bundle)
    prior_range = 'gwp-reference:' + sha
    try:
        state = namespace.known_preparation_state(prior_range, prior['scope'], sha)
    except namespace.archived_restore_error as error:
        if (error.kind, error.identity) != ('preparation', prior_range):
            raise
        return reference
    if state['state'] != 'COMPLETED':return reference
    original = state['sealed_result'];body = original['result'];facts = body['facts']
    need(digest(body) == original['result_sha256'] and body['scope'] == prior['scope']
        and body['input_sha256'] == sha and facts['scope'] == prior['scope']
        and facts['schema_version'] == bundle['schema_version']
        and facts['actual_result_ref'] == prior_bundle['actual_result_ref'], 'REFERENCE_PRIOR_ORIGINAL_BOUND_BINDING')
    recovered = _project_reused_bounds(owner,prior,actual['sealed_result'],original,prior_bundle,_visited)
    facts = recovered.get('projection_facts',facts)
    before, after = facts['resolved_reference_inputs'], current_facts['resolved_reference_inputs']
    if (_reference_area_dependencies(before['area']) != _reference_area_dependencies(after['area'])
            or before.get('reference_dependencies') != after.get('reference_dependencies')
            or before.get('source_precision_policy') != after.get('source_precision_policy')
            or before.get('reference_uuid_view_version') != after.get('reference_uuid_view_version')):return reference
    old_inputs = {row['slot_id']:row for row in before['slots']}
    new_inputs = {row['slot_id']:row for row in after['slots']}
    old_rows = {row['slot_id']:(index,row) for index,row in enumerate(facts['slots'])}
    replacements, proofs = {}, []
    for index,row in enumerate(current_facts['slots']):
        sid = row['slot_id'];found = old_rows.get(sid)
        if sid not in reused or row['status'] == 'available' or found is None or found[1]['status'] != 'available':continue
        if (_reference_slot_dependencies(old_inputs[sid], before['ENV_context']) !=
                _reference_slot_dependencies(new_inputs[sid], after['ENV_context'])):continue
        inherited = found[1].get('reference_bound_reuse')
        owning_row = {key:value for key,value in found[1].items() if key!='reference_bound_reuse'}
        proof = {'original_result_ref':deepcopy(inherited['original_result_ref']) if inherited else
                {key:original[key] for key in ('result_id','result_sha256')},
            'json_pointer':inherited['json_pointer'] if inherited else '/facts/slots/'+str(found[0]),
            'source_reference_input_sha256':inherited['source_reference_input_sha256'] if inherited else sha,
            'current_reference_input_sha256':reference['result']['input_sha256'],
            'source_slot_sha256':digest(owning_row), 'current_dependency_sha256':digest(
                _reference_slot_dependencies(new_inputs[sid], after['ENV_context'])),
            'validated_by_original_namespace':True, 'display_only':True, 'actual_assessment_recalculated':False}
        replacements[index] = {**owning_row, 'reference_bound_reuse':proof}
        proofs.append(proof)
    if not replacements:return reference
    projected = deepcopy({**current_facts, 'slots':[replacements.get(index, row)
        for index,row in enumerate(current_facts['slots'])]})
    return {**reference, 'projection_facts':projected, 'reference_bound_reuse':proofs}


def _read_bound_projection(owner, prepared, saved, reference, bundle):
    proof = reference.get('reference_reuse_binding')
    if proof is None:
        if reference['result']['input_sha256'] != digest(bundle):return reference
        return _project_reused_bounds(owner,prepared,saved,reference,bundle)
    from .canonical_projection import _reference_reuse_matches
    need(_reference_reuse_matches(prepared['scope'],saved,reference), 'REFERENCE_BOUND_ORIGINAL_ADOPTION_PROOF')
    namespace = owner.entry.namespace
    ref = proof['source_preparation_ref']
    source = namespace.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
    need(digest(source) == ref['input_sha256'], 'REFERENCE_BOUND_ORIGINAL_ADOPTED_INPUT')
    pair = proof['source_actual_result_ref']
    actual = namespace.read_result(pair['result_id'],pair['result_sha256'],source['scope'])
    sha = reference['result']['input_sha256']
    original_bundle = namespace.preparation('gwp-reference:'+sha,source['scope'],sha)
    if any(original_bundle.get(key) != bundle.get(key) for key in ('reference_dependencies','reference_imports')):return reference
    return _project_reused_bounds(owner,source,actual,reference,original_bundle)


def _saved_ENV_ranges(owner, prepared, saved, bundle, *, read_imports=None):
    """A completed parent can reuse ranges already sealed for its exact ENV result."""
    if not prepared.get('accepted_model_ref') or saved['result']['facts'].get('domain') == 'ENV':
        return None
    pair = saved['result']['facts'].get('domain_result_refs', {}).get('ENV')
    if pair is None:return None
    namespace = owner.entry.namespace
    actual = namespace.read_result(pair['result_id'], pair['result_sha256'], prepared['scope'])
    prior = reference_input(prepared, actual, owner=owner, read_imports=read_imports)
    if {k:v for k,v in prior.items() if k!='actual_result_ref'} != {k:v for k,v in bundle.items() if k!='actual_result_ref'}:
        return None
    sha = digest(prior)
    state = namespace.known_preparation_state('gwp-reference:'+sha, prepared['scope'], sha)
    if state['state'] != 'COMPLETED':return None
    from .model_acceptance import _reference_ENV_reuse
    current = {'preparation_id':'canonical-assessment-preparation:'+digest(prepared),
        'scope':deepcopy(prepared['scope']), 'input_sha256':digest(prepared)}
    original = state['sealed_result']
    proof = _reference_ENV_reuse(owner,prepared,saved,current,prior,bundle,original)
    return {**original,'reference_reuse_binding':proof} if proof is not None else None


def read_ranges(owner, prepared, saved, *, read_imports=None):
    if saved is None:
        return None
    bundle = reference_input(prepared, saved, owner=owner, read_imports=read_imports)
    while True:
        sha = digest(bundle)
        state = owner.entry.namespace.known_preparation_state("gwp-reference:" + sha, prepared["scope"], sha)
        if state['state'] == 'FAILED' and (prepared.get('candidate_quantity_model') or {}).get('quantity_class') == 'candidate_design_estimate':
            successor = {**bundle, 'supersedes_failed_reference':sha}
            key = digest(successor)
            repaired = owner.entry.namespace.known_preparation_state('gwp-reference:'+key, prepared['scope'], key)
            if repaired['state'] == 'COMPLETED':
                return _read_bound_projection(owner, prepared, saved, repaired['sealed_result'], successor)
        if state["state"] == "COMPLETED":
            return _read_bound_projection(owner, prepared, saved, state['sealed_result'], bundle)
        early = _saved_ENV_ranges(owner,prepared,saved,bundle,read_imports=read_imports)
        if early is not None:return _read_bound_projection(owner,prepared,saved,early,bundle)
        if prepared.get('accepted_model_ref'):
            from .model_acceptance import compatible_ranges
            compatible = compatible_ranges(owner,prepared,saved,bundle,partial=True)
            if compatible is not None:
                return _read_bound_projection(owner,prepared,saved,compatible,bundle)
        if 'reference_quantity_route_policy' not in bundle:
            break
        bundle = reference_input(prepared, saved, owner=owner, legacy_quantity_routes=True,read_imports=read_imports)
    return None


def ensure_ranges(owner, prepared, saved, *, task_facts=None, reference_pools=None, failed_reference=None):
    """Explicit analysis only. Same input reuses the original Store operation."""
    owner._permission("analyze_assessment")
    bundle = reference_input(prepared, saved, owner=owner)
    sha, scope = digest(bundle), prepared["scope"]
    prep = "gwp-reference:" + sha
    namespace = owner.entry.namespace
    state = namespace.known_preparation_state(prep, scope, sha)
    original_bundle = bundle
    if failed_reference is not None:
        need(failed_reference == sha and state['state'] == 'FAILED'
             and (prepared.get('candidate_quantity_model') or {}).get('quantity_class') == 'candidate_design_estimate',
             'REFERENCE_CONTINUATION_ORIGINAL_FAILED_INPUT_REQUIRED')
        bundle = {**bundle, 'supersedes_failed_reference':sha}
        sha = digest(bundle)
        prep = 'gwp-reference:'+sha
        state = namespace.known_preparation_state(prep, scope, sha)
    if state['state']=='NOT_STARTED' and failed_reference is None and prepared.get('accepted_model_ref'):
        early = _saved_ENV_ranges(owner,prepared,saved,bundle)
        if early is not None:return {'state':'COMPLETED','sealed_result':early,
            'reference_reuse_binding':early['reference_reuse_binding']}
        from .model_acceptance import compatible_ranges
        compatible=compatible_ranges(owner,prepared,saved,bundle,partial=False)
        if compatible is not None:return {'state':'COMPLETED','sealed_result':compatible, **({'reference_reuse_binding':compatible['reference_reuse_binding']} if compatible.get('reference_reuse_binding') else {})}
    if state["state"] not in ("NOT_STARTED", "PREPARED"):
        return state
    from .model_acceptance import terminal_companion_predecessor_slots
    need(not terminal_companion_predecessor_slots(prepared),'SOURCE_TERMINAL_COMPANION_SCENARIO_ANALYZE_REQUIRED')
    from .imported_candidate_ranges import domain_validation_input
    owner._revalidate(domain_validation_input(prepared, "ENV"))
    namespace.prepare(prep, scope, sha, bundle)
    job, execute = namespace.claim(prep, prep, scope, sha)
    if not execute:
        return namespace.status(job, scope, sha)
    try:
        kernel, adapter = owner._helpers()
        installed = getattr(owner.service.pipeline_authority, "_installed_runtime", None)
        with protected_admission_replay(), (installed.library_read_scope() if installed is not None else nullcontext()):
            expanded = prepare_missing_reference_pools(owner, prepared, bundle, adapter,
                task_facts=task_facts, reference_pools=reference_pools)
        validation_options = {}
        if expanded is not prepared and (prepared.get('candidate_quantity_model') or {}).get('quantity_class') == 'candidate_design_estimate':
            # Rebuild the display envelope from the same verified design and package selection.
            validation_options['reference_pool_inputs'] = (bundle, adapter, task_facts, reference_pools)
        owner._revalidate(domain_validation_input(expanded, "ENV"), **validation_options)
        inputs = reference_input(expanded, saved)
        from .domain_execution import assessment_domain_results, _result_storage_format, _seal_canonical_result
        actual_ENV = assessment_domain_results(owner, prepared, saved).get('ENV')
        reference_output_evidence = (installed is not None and
            REFERENCE_OUTPUT_EVIDENCE_FORMAT in installed.lifecycle.record['minimum_store_reader']
            and 'reviewed_result_storage' in owner.service.pipeline_authority.policy)
        facts = evaluate_ranges(inputs, saved, kernel=kernel, actual_ENV=actual_ENV,
            validated_reused_ENV=_validated_reused_ENV(owner, prepared, saved, actual_ENV=actual_ENV),
            reference_output_evidence=reference_output_evidence)
        facts["resolved_reference_inputs"] = inputs
        owner._revalidate(domain_validation_input(expanded, "ENV"), **validation_options)
        need(reference_input(prepared, saved, owner=owner) == original_bundle, "REFERENCE_IMPORTED_MEMBERSHIP_CHANGED")
        authority = owner._permission("analyze_assessment")
        storage = _result_storage_format(owner, authority, permit_compact=True)
        collections = None
        if reference_output_evidence:
            need(storage is not None and authority._installed_runtime is installed
                 and REFERENCE_OUTPUT_EVIDENCE_FORMAT in installed.lifecycle.record['minimum_store_reader'],
                 'REFERENCE_OUTPUT_EVIDENCE_STORAGE_FORMAT_NOT_SELECTED')
            collections = installed.reviewed_range_collections_write_format(namespace)
        return _seal_canonical_result(owner, job, scope, sha, facts, storage_format=storage,
                                      range_collections_format=collections)
    except BaseException as primary:
        owner.entry.last_failure = primary
        try:
            namespace.terminal(job, scope, sha, "FAILED")
        except BaseException as secondary:
            owner.entry.secondary_failures.append(secondary)
        raise


def project_range(metric, row, reference, *, slot_index=None):
    """No dataset reads or ENV execution occur in projection."""
    from assessment_bounds_r1.assessment_bounds import _position
    metric["range_reason_codes"] = ["EXPLICIT_GWP_REFERENCE_RANGE_NOT_PREPARED"]
    if row is None:
        return
    proof = row.get('reference_bound_reuse')
    if proof is not None:
        need(proof.get('validated_by_original_namespace') is True and proof.get('display_only') is True
            and proof.get('actual_assessment_recalculated') is False
            and proof.get('source_slot_sha256') == digest({key:value for key,value in row.items() if key!='reference_bound_reuse'}),
            'REFERENCE_BOUND_REUSE_PROJECTION_CHANGED')
        reference = {**deepcopy(proof['original_result_ref']), 'json_pointer':proof['json_pointer']}
        metric['reference_bound_reuse'] = deepcopy(proof)
    metric.update(reference_method=row['method'], reference_label=LABEL, environment_uuid_count=row["uuid_count"],
        candidate_pool_ref=deepcopy(row["pool_ref"]),
        reference_result_ref=deepcopy(reference), range_reason_codes=row["reason_codes"])
    slot_pointer = proof['json_pointer'] if proof is not None else ('/facts/slots/'+str(slot_index) if slot_index is not None else None)
    if slot_pointer is not None:
        metric['reference_members_ref'] = {**reference, 'json_pointer':slot_pointer+'/members'}
    metric.update(reference_set_policy='qualified_comparable_reference_set_with_explicit_exclusions', reference_coverage=reference_coverage(row))
    if metric["actual_status"] != "available":
        return
    if row["status"] == "available":
        metric.update(range_status="available", lower_lexeme=row["lower_lexeme"], upper_lexeme=row["upper_lexeme"],
            lower_uuid=row["lower_uuid"], upper_uuid=row["upper_uuid"],
            lower_reference=deepcopy(row.get('lower_reference')), upper_reference=deepcopy(row.get('upper_reference')),
            **reference_position(metric["actual_lexeme"], row["lower_lexeme"], row["upper_lexeme"]))


def reference_action(current, prepared, saved, snapshot, *, reference_method=None, legacy_quantity_routes=False):
    """Pure descriptor from already held exact metadata, never preparation/read."""
    from .model_acceptance import terminal_companion_predecessor_slots
    method = METHOD if reference_method is None else reference_method
    need(method in ('gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4','gwp-environment-uuid-at-model-layer-thickness/1.5'), 'REFERENCE_METHOD_CODEC_UNAVAILABLE')
    if not saved or not snapshot or not snapshot.get('accepted_model_ref') or terminal_companion_predecessor_slots(prepared):
        return None
    slots={row['slot_id']:deepcopy(snapshot.get('slots',{}).get(row['slot_id'])) for row in prepared['slots']}
    if not slots or any(not row or row.get('status')!='available' for row in slots.values()):return None
    dependencies={'schema_version':'mas-gwp-reference-command-dependencies/1.0','reference_method':method,
        'source_precision_policy':deepcopy(REFERENCE_SOURCE_PRECISION_POLICY),
        'reference_uuid_view_version':REFERENCE_UUID_VIEW_VERSION,
        'scientific_input_ref':deepcopy(current),'actual_result_ref':{key:saved[key] for key in ('result_id','result_sha256')},
        'accepted_model_ref':deepcopy(snapshot['accepted_model_ref']),'slot_reference_indexes':slots}
    if _qualified_native_reference_routes(prepared, method, legacy_quantity_routes):
        dependencies['reference_quantity_route_policy'] = REFERENCE_QUANTITY_ROUTE_POLICY
    sha=digest(dependencies)
    body={'schema_version':'mas-canonical-assessment-analyze/1.0',**deepcopy(current),'path_id':'Path_A',
        'reference_method':method,'reference_dependency_sha256':sha,
        'request_id':'canonical-gwp-reference:Path_A:'+method+':'+current['input_sha256']+':'+sha}
    return {'enabled':True,'endpoint':'/api/assessment/analyze','method':'POST','body':body,
        'registration':'original_owner_reference_only_exact_dependencies'}
