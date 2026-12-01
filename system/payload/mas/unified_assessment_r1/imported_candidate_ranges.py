"""Freeze catalogue candidates from exact project-linked original pool imports."""
from copy import deepcopy
from hashlib import sha256

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need

RECORD_KEYS = ("producer_domain", "source_schema_version", "permanent_id", "record_version", "sha256")
SOURCE_KEYS = ("library_identity", "imported_record_ref", "qualified_Use_ref", "source_profile_id")
PACKAGE_KEYS = ("producer_domain", "package_id", "package_version")
LIFECYCLE_FIELDS = ("scenario", "lifecycle_cost_input", "lifecycle_cost_preparation_gaps", "lifecycle_cost_gaps",
                    "building_scaffold_preparation_gaps", "building_scaffold_scope_status")


def source_identity(binding):
    return {key: deepcopy(binding[key]) for key in SOURCE_KEYS}


def registered_imports(owner):
    """Read exact material-package membership adopted by this project."""
    scope = owner._session()
    controller = owner.service.__dict__.get("user_data_packages")
    if controller is None:
        return []
    # BIM-MAS speed-up: one analysis batch runs on the serial Owner, so the adopted package
    # selection cannot change inside it; read it once per batch instead of once per call.
    batch = getattr(owner, '_model_analysis_batch', None)
    if type(batch) is dict:
        held = batch.get('registered_imports')
        if held is not None and held[0] == scope['project_id']:
            return deepcopy(held[1])
        value = controller.active_project_imports(scope['project_id'])
        batch['registered_imports'] = (scope['project_id'], deepcopy(value))
        return value
    return controller.active_project_imports(scope['project_id'])


def _current_library_proofs(provider, checked_records):
    try:
        for proof in checked_records:
            provider.check_current(proof['record_ref'], proof['validation_ref'])
    except ValueError as error:
        if str(error) != 'CANONICAL_FROZEN_VALIDATION_REFERENCE_CHANGED':
            raise
        return False
    return True


def binding_library_choices(provider, scope, query, *, task_facts=None, record_refs=None):
    """Read exact package/slot bindings used to join each accepted native instance."""
    from shared_evidence_pool_r1.normal3_library_r1 import library_choices, library_binding_choices
    read_revision = getattr(provider, 'publication_pool_revision', None)
    reusable = task_facts is not None and callable(read_revision) and callable(getattr(provider, 'check_current', None))
    if reusable:
        key = (provider, getattr(provider, 'rule_version', None), 'native-binding-choices', canonical((scope, query, record_refs)))
        revision = read_revision()
        held = task_facts.pop(key, None)
        if (held is not None and held[0] == revision and _current_library_proofs(provider, held[1])
                and revision == read_revision()):
            task_facts[key] = held
            return held[2]
    view = (library_choices(provider, assessment_scope=scope, query=query) if record_refs is None else
        library_binding_choices(provider, assessment_scope=scope, query=query, record_refs=record_refs))
    need(view.get('assessment_scope') == scope and view.get('query') == query
        and view.get('pool_id') == provider.pool_id, 'EXACT_SELECTED_LIBRARY_READ_SCOPE_REQUIRED')
    if reusable and revision == read_revision():
        choices = [{'record_ref': row['record_ref'], 'source_profile_id': row['source_profile_id'],
            'Use_choices': [{'source_binding': option.get('source_binding')} for option in row['Use_choices']]}
            for row in view['choices']]
        task_facts[key] = (revision, view['checked_records'], choices)
        return choices
    return view['choices']


def bind_imported_candidate_pools(owner, packet, *, imports=None, reference_only=False, reference_pools=None):
    """Unique imported package membership selects a pool, never a material."""
    if reference_only:
        return _bind_reference_pools(owner, packet, imports=imports, reference_pools=reference_pools)
    from shared_evidence_pool_r1.normal3_library_r1 import library_choices
    scope = owner._session()
    need(all(packet["assessment_scope"].get(key) == scope[key] for key in
             ("project_id", "assessment_session_id")), "IMPORTED_CANDIDATE_PROJECT_SESSION_MISMATCH")
    provider = owner._provider()
    imports = registered_imports(owner) if imports is None else imports
    pools, gaps = {}, {}
    for current in packet["observation"]["slot_bindings"]:
        slot = current["canonical_slot_id"]
        packages = {digest(package): package for package, refs in imports if current["imported_record_ref"] in refs}
        if len(packages) != 1:
            gaps[slot] = ["IMPORTED_CANDIDATE_CATALOGUE_AMBIGUOUS" if packages else "IMPORTED_CANDIDATE_CATALOGUE_NOT_BOUND"]
            continue
        package = next(iter(packages.values()))
        query = {"schema_version": "mas-material-library-query/1.0", "package_ref": package, "canonical_slot_id": slot}
        try:
            view = library_choices(provider, assessment_scope=scope, query=query)
            need(view.get("assessment_scope") == scope and view.get("query") == query
                 and view.get("pool_id") == provider.pool_id, "IMPORTED_CANDIDATE_LIBRARY_READ_SCOPE_CHANGED")
            checked = {digest(row["record_ref"]): row for row in view["checked_records"]}
            members, excluded, seen = [], [], set()
            for choice in view["choices"]:
                proof = checked.get(digest(choice["record_ref"]))
                need(proof is not None and proof.get("validation_ref"), "IMPORTED_CANDIDATE_VALIDATION_NOT_BOUND")
                for option in choice["Use_choices"]:
                    binding = option.get("source_binding")
                    if binding is None:
                        excluded.append({"record_ref": deepcopy(choice["record_ref"]),
                            "source_profile_id": choice["source_profile_id"], "use_id": option.get("use_id"),
                            "reason": option.get("native_binding_unavailable_reason")})
                        continue
                    need(binding["canonical_slot_id"] == slot and binding["imported_record_ref"] == choice["record_ref"]
                         and binding["source_profile_id"] == choice["source_profile_id"], "IMPORTED_CANDIDATE_EXACT_PROFILE_SLOT_CHANGED")
                    selected = source_identity(binding)
                    selected["release_binding"] = deepcopy(binding["release_binding"])
                    key = digest(source_identity(binding))
                    need(key not in seen, "DUPLICATE_IMPORTED_CANDIDATE_PROFILE_USE")
                    seen.add(key)
                    members.append({"source_binding": selected, "applicability": {},
                        "source_evidence": {key: deepcopy(choice[key]) for key in
                            ("evidence_maturity", "formal_review_status") if key in choice}})
            need(digest(source_identity(current)) in seen, "CURRENT_MEMBER_MISSING_FROM_IMPORTED_CANDIDATE_POOL")
            members.sort(key=lambda row: digest(source_identity(row["source_binding"])))
            selection = {"schema_version": "mas-imported-candidate-pool-selection/1.0", "pool_id": provider.pool_id,
                "package_ref": deepcopy(package), "canonical_slot_id": slot, "assessment_scope": deepcopy(scope),
                "catalogue_ref": deepcopy(packet["catalogue_ref"]), "snapshot_id": packet["snapshot_identity"]["snapshot_id"],
                "members": deepcopy(members), "checked_records": deepcopy(view["checked_records"]), "excluded_bindings": excluded}
            sha = digest(selection)
            pools[slot] = {"status": "complete_selected_imported_pool", "selection": selection, "members": members,
                "pool_ref": {"record_id": "imported-slot-candidate-pool:" + sha, "bytes": len(canonical(selection)), "sha256": sha},
                "scientific_permission_created": False}
        except (ValueError, KeyError, TypeError) as error:
            gaps[slot] = ["IMPORTED_CANDIDATE_POOL_LOCAL_GAP:" + str(error)]
    return pools, gaps


def _reference_pool(selection, members, snapshot_id):
    selection = {**selection, 'snapshot_id': snapshot_id}
    raw = canonical(selection)
    sha = sha256(raw).hexdigest()
    return {'status': 'complete_selected_imported_pool', 'selection': selection, 'members': members,
        'pool_ref': {'record_id': 'imported-slot-candidate-pool:' + sha, 'bytes': len(raw), 'sha256': sha},
        'scientific_permission_created': False}


def _bind_reference_pools(owner, packet, *, imports, reference_pools):
    """Freeze each functional slot's adopted source union, independently of current product."""
    from shared_evidence_pool_r1.normal3_library_r1 import library_reference_sources
    scope=owner._session()
    need(all(packet['assessment_scope'].get(key)==scope[key] for key in ('project_id','assessment_session_id')),
         'IMPORTED_CANDIDATE_PROJECT_SESSION_MISMATCH')
    provider=owner._provider()
    imports=registered_imports(owner) if imports is None else imports
    packages, membership = None, None
    snapshot_id = packet['snapshot_identity']['snapshot_id']
    read_revision = getattr(provider, 'publication_pool_revision', None)
    reusable = reference_pools is not None and callable(read_revision) and callable(getattr(provider, 'check_current', None))
    scope_key = (provider, getattr(provider, 'rule_version', None), canonical(scope), canonical(packet['catalogue_ref'])) if reusable else None
    pools,gaps={},{}
    for current in packet['observation']['slot_bindings']:
        slot=current['canonical_slot_id']
        try:
            if reusable:
                key = (*scope_key, slot)
                revision = read_revision()
                held = reference_pools.pop(key, None)
                if (held is not None and held[0] == revision and held[1] == imports
                        and _current_library_proofs(provider, held[2]['checked_records']) and revision == read_revision()):
                    selection = deepcopy(held[2])
                    pools[slot] = _reference_pool(selection, deepcopy(selection['members']), snapshot_id)
                    reference_pools[key] = held
                    continue
            if packages is None:
                packages = {digest(package): deepcopy(package) for package, _ in imports}
                membership = {}
                for package, refs in imports:
                    membership.setdefault(digest(package), set()).update(digest(ref) for ref in refs)
            need(bool(packages),'IMPORTED_REFERENCE_CATALOGUE_NOT_BOUND')
            members,proofs,checked,excluded,contributing={},{},{},[],{}
            uuid_inventory,outside_uuid_set,uuid_source_keys=[],[],set()
            non_product_references=[]
            for package_key,package in sorted(packages.items()):
                query={'schema_version':'mas-material-library-query/1.0','package_ref':package,'canonical_slot_id':slot}
                view=library_reference_sources(provider,assessment_scope=scope,query=query)
                need(view.get('assessment_scope')==scope and view.get('query')==query and view.get('pool_id')==provider.pool_id,
                     'IMPORTED_CANDIDATE_LIBRARY_READ_SCOPE_CHANGED')
                excluded.extend({**deepcopy(row), 'package_ref':deepcopy(package),
                    'source_profile_id':None, 'use_id':None} for row in view.get('excluded_records', []))
                local_checked={digest(row['record_ref']):row for row in view['checked_records']}
                for choice in view['choices']:
                    record_key=digest(choice['record_ref']);proof=local_checked.get(record_key)
                    need(proof is not None and proof.get('validation_ref') and record_key in membership[package_key],
                         'IMPORTED_REFERENCE_EXACT_ADOPTED_RECORD_VALIDATION_REQUIRED')
                    need(record_key not in checked or checked[record_key]==proof,
                         'CONTRADICTORY_IMPORTED_REFERENCE_RECORD_VALIDATION')
                    checked[record_key]=deepcopy(proof);contributing[package_key]=package
                    for option in choice['Use_choices'] or [None]:
                        from .environment_reference_ranges import _legacy_datasets,_uuid
                        datasets=(option or {}).get('environment_datasets',[]) if option else choice.get('reference_environment_datasets',[])
                        declared=[{'dataset_uuid':row['dataset_uuid'],
                            'dataset_version':row.get('dataset_version') or None,
                            'identity_source_refs':deepcopy(row.get('identity_source_refs',[])),
                            'partial_identity_source_refs':deepcopy(row.get('partial_identity_source_refs',[]))}
                            for row in datasets if _uuid(row.get('dataset_uuid'))]
                        if not declared:
                            declared=[{key:row[key] for key in ('dataset_uuid','dataset_version')}
                                for field in choice.get('physical_fields',[]) if field.get('availability')=='present' and type(field.get('value')) is dict
                                for row in _legacy_datasets(field['value'])]
                        source=(option or {}).get('source_binding')
                        provenance={'record_ref':deepcopy(choice['record_ref']),'source_profile_id':choice['source_profile_id'],
                            'use_id':(option or {}).get('use_id'),'package_ref':deepcopy(package),'validation_ref':deepcopy(proof['validation_ref']),
                            'candidate_source_key':digest(source_identity(source)) if source is not None else None,
                            'native_binding_unavailable_reason':(option or {}).get('native_binding_unavailable_reason') or ('IMPORTED_REFERENCE_NO_QUALIFIED_SLOT_USE' if option is None else None)}
                        non_product_references.extend({**deepcopy(row),'provenance':deepcopy(provenance)}
                            for row in (option or {}).get('non_product_environment_references',[]))
                        if declared:
                            uuid_inventory.extend({**deepcopy(row),'provenance':deepcopy(provenance)} for row in declared)
                            if source is not None:uuid_source_keys.add(digest(source_identity(source)))
                        else:outside_uuid_set.append({**provenance,'reason':'NO_DECLARED_ENV_UUID_IN_IMPORTED_PROFILE_VIEW'})
                        need(len(uuid_inventory)+len(outside_uuid_set)<=4096,'IMPORTED_REFERENCE_UUID_INVENTORY_BUDGET_EXCEEDED')
                    if not choice['Use_choices']:
                        excluded.append({'record_ref':deepcopy(choice['record_ref']),'source_profile_id':choice['source_profile_id'],
                            'use_id':None,'reason':'IMPORTED_REFERENCE_NO_QUALIFIED_SLOT_USE','package_ref':deepcopy(package)})
                    for option in choice['Use_choices']:
                        binding=option.get('source_binding')
                        if binding is None:
                            excluded.append({'record_ref':deepcopy(choice['record_ref']),
                                'source_profile_id':choice['source_profile_id'],'use_id':option.get('use_id'),
                                'reason':option.get('native_binding_unavailable_reason'),'package_ref':deepcopy(package)})
                            contributing[package_key]=package
                            continue
                        need(binding['canonical_slot_id']==slot and binding['imported_record_ref']==choice['record_ref']
                             and binding['source_profile_id']==choice['source_profile_id'], 'IMPORTED_CANDIDATE_EXACT_PROFILE_SLOT_CHANGED')
                        if digest(source_identity(binding)) not in uuid_source_keys:continue
                        selected=source_identity(binding);selected['release_binding']=deepcopy(binding['release_binding'])
                        key=digest(source_identity(binding))
                        declarations=[]
                        for row in option.get('environment_datasets',[]):
                            declarations.append({'dataset_uuid':row['dataset_uuid'],
                                'dataset_version':row.get('dataset_version'),
                                'record_ref':deepcopy(choice['record_ref']),'source_profile_id':choice['source_profile_id'],
                                'use_id':option['use_id'],'validation_ref':deepcopy(proof['validation_ref']),
                                'identity_source_refs':deepcopy(row.get('identity_source_refs',[]))})
                        member={'source_binding':selected,'applicability':{},'environment_dataset_declarations':declarations,'source_evidence':{
                            field:deepcopy(choice[field]) for field in ('evidence_maturity','formal_review_status') if field in choice}}
                        evidence={'member':member,'validation':proof}
                        need(key not in proofs or proofs[key]==evidence,'CONTRADICTORY_IMPORTED_REFERENCE_BINDING_EVIDENCE')
                        if key not in members:
                            proofs[key]=deepcopy(evidence);members[key]={**member,'package_refs':[]}
                        if package not in members[key]['package_refs']:members[key]['package_refs'].append(deepcopy(package))
                        contributing[package_key]=package
                        need(len(members)<=4096,'IMPORTED_REFERENCE_ORIGINAL_MEMBER_BUDGET_EXCEEDED')
            need(bool(members or uuid_inventory or outside_uuid_set or excluded),'IMPORTED_REFERENCE_FUNCTIONAL_SLOT_HAS_NO_IMPORTED_SOURCE')
            ordered=[members[key] for key in sorted(members)]
            for member in ordered:member['package_refs'].sort(key=digest)
            selection={'schema_version':'mas-imported-reference-pool-selection/1.0','pool_id':provider.pool_id,
                'package_refs':[contributing[key] for key in sorted(contributing)],'canonical_slot_id':slot,
                'assessment_scope':deepcopy(scope),'catalogue_ref':deepcopy(packet['catalogue_ref']),
                'members':deepcopy(ordered),
                'checked_records':[checked[key] for key in sorted(checked)],'excluded_bindings':excluded,
                'environment_uuid_inventory':uuid_inventory,'outside_environment_uuid_set':outside_uuid_set}
            selection['non_product_environment_references']=non_product_references
            if reusable and revision == read_revision():
                reference_pools[(*scope_key, slot)] = (revision, deepcopy(imports), deepcopy(selection))
            pools[slot] = _reference_pool(selection, ordered, snapshot_id)
        except (ValueError,KeyError,TypeError) as error:
            gaps[slot]=['IMPORTED_REFERENCE_POOL_LOCAL_GAP:'+str(error)]
    return pools,gaps


def candidate_variant(prepared, slot_id, member):
    """Only the selected source changes; observed native quantities stay frozen."""
    variant = {key: deepcopy(value) for key, value in prepared.items() if key != "slots"}
    variant["slots"] = [{key: deepcopy(value) for key, value in (member if slot["slot_id"] == slot_id else slot).items()
                         if key not in ("candidate_pool", "candidate_lifecycle")} for slot in prepared["slots"]]
    return variant


def domain_validation_input(prepared, domain):
    if domain == "ECO":
        return prepared
    result = {**prepared, "lifecycle_cost_input": None, "slots": []}
    for slot in prepared["slots"]:
        current = dict(slot)
        if slot.get("candidate_pool"):
            current["candidate_pool"] = {**slot["candidate_pool"], "members": [
                {key: value for key, value in member.items() if key != "candidate_lifecycle"}
                for member in slot["candidate_pool"]["members"]]}
        result["slots"].append(current)
    return result


def prepare_candidate_lifecycles(owner, prepared, adopted):
    """Explicit capture prepares original task refs; Analyze alone evaluates."""
    from .normal_pool_lifecycle import prepare_normal_pool_lifecycle
    for slot in prepared["slots"]:
        for member in slot.get("candidate_pool", {}).get("members", []):
            if source_identity(member["binding"]) == source_identity(slot["binding"]) or member["dimension_comparison"]["status"] != "applicable":
                continue
            variant = candidate_variant(prepared, slot["slot_id"], member)
            try:
                variant["scenario"].pop("building_scaffold_work_package_task_ref", None)
                prepare_normal_pool_lifecycle(owner, variant, adopted)
                from .building_scaffold import prepare_construction_for_frozen_input
                prepare_construction_for_frozen_input(owner.service, variant)
                member["candidate_lifecycle"] = {key: deepcopy(variant.get(key)) for key in LIFECYCLE_FIELDS}
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                member["candidate_lifecycle"] = {"lifecycle_cost_input": None,
                    "lifecycle_cost_preparation_gaps": ["CANDIDATE_LCC_PREPARATION_LOCAL_GAP:" + str(error)]}


def lifecycle_variant(prepared, slot_id, member):
    variant = candidate_variant(prepared, slot_id, member)
    binding = member.get("candidate_lifecycle") or {}
    for key in LIFECYCLE_FIELDS:
        if key == "scenario" and binding.get(key) is None:
            variant[key].pop("lifecycle_pool_task_input_ref", None)
            variant[key].pop("building_scaffold_work_package_task_ref", None)
            continue
        variant.pop(key, None)
        if binding.get(key) is not None:
            variant[key] = deepcopy(binding[key])
    variant.setdefault("lifecycle_cost_input", None)
    return variant


def evaluate_candidate_lifecycles(owner, prepared, lifecycle, evaluator):
    """Same original ECO core for each frozen alternative; no slot allocation."""
    rows = {row["slot_id"]: row for row in lifecycle["slots"]}
    for slot in prepared["slots"]:
        pool = slot.get("candidate_pool")
        if not pool:
            continue
        current = rows[slot["slot_id"]]
        current["candidate_source_key"] = slot["candidate_source_key"]
        comparison = digest({"scope": prepared["scope"], "slot_id": slot["slot_id"],
            "native_quantity": slot["native_quantity"], "economic_profile": prepared.get("project_economic_profile"),
            "scenario": prepared["scenario"], "cost_scope": "scoped_lcc_without_repair",
            "study_period_years": 50, "value_basis": "present_value", "unit": "EUR",
            "attribution": "complete_exact_exclusive_slot_lifecycle"})
        current["ECO"]["lifecycle_comparison_key"] = comparison
        members = []
        for member in pool["members"]:
            key = member["candidate_source_key"]
            if key == slot["candidate_source_key"]:
                cost = deepcopy(current["ECO"])
            elif member["dimension_comparison"]["status"] != "applicable":
                cost = {"status": "unknown", "value_lexeme": None,
                    "reason_codes": ["CANDIDATE_SOURCE_THICKNESS_NOT_APPLICABLE"]}
            else:
                variant = lifecycle_variant(prepared, slot["slot_id"], member)
                try:
                    if variant["project_context"].get("context", {}).get("selected_scaffold_kit_ref") is not None:
                        from .building_scaffold import shared_for_prepared
                        variant["shared_building_work_packages"] = shared_for_prepared(owner.service, variant)
                    evaluated = evaluator(variant)
                    cost = deepcopy(next(row["ECO"] for row in evaluated["slots"] if row["slot_id"] == slot["slot_id"]))
                except (ValueError, KeyError, TypeError) as error:
                    cost = {"status": "unknown", "value_lexeme": None,
                        "reason_codes": ["CANDIDATE_LCC_EVALUATION_LOCAL_GAP:" + str(error)]}
            cost["lifecycle_comparison_key"] = comparison
            members.append({"slot_id": slot["slot_id"], "candidate_source_key": key, "ECO": cost})
        current["candidate_pool"] = {"pool_ref": deepcopy(pool["pool_ref"]), "members": members}
    return lifecycle
