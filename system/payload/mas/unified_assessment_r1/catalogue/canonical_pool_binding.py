"""Serial original-Owner read over its selected shared pool; no second lifetime."""
import copy
from .canonical_capture import validate_selected_membership
from .canonical_identity import validate_active_payload


def _record_key(reference):
    keys=('producer_domain','source_schema_version','permanent_id','record_version','sha256')
    if type(reference) is not dict or any(type(reference.get(key)) is not str or not reference[key] for key in keys):
        raise ValueError('CANONICAL_PUBLIC_RECORD_REFERENCE_REQUIRED')
    return tuple(reference[key] for key in keys)


def _project_libraries(service, project_id):
    controller=getattr(service,'user_data_packages',None)
    if controller is None:raise ValueError('CURRENT_PROJECT_LIBRARY_SELECTION_REQUIRED')
    imports=controller.active_project_imports(project_id)
    return ([package for package,_ in imports],{_record_key(reference) for _,refs in imports for reference in refs})


def _current_provider(service, *, assessment_scope, source_bindings, catalogue):
    service._serial()
    current = service.pipeline_authority.policy.get("canonical_assessment_scope")
    if type(current) is not dict:
        raise ValueError("CURRENT_CANONICAL_ASSESSMENT_SCOPE_NOT_SELECTED")
    validate_active_payload(assessment_scope)
    stable = ("project_id", "assessment_session_id")
    if (type(assessment_scope) is not dict or any(not current.get(key) or
            assessment_scope.get(key) != current[key] for key in stable) or
            assessment_scope.get("catalogue_ref") != catalogue["selected_ref"]):
        raise ValueError("CANONICAL_BINDING_PROJECT_SESSION_CATALOGUE_SCOPE_MISMATCH")
    validate_selected_membership(source_bindings, catalogue)
    _,records=_project_libraries(service,assessment_scope['project_id'])
    if any(_record_key(binding['imported_record_ref']) not in records for binding in source_bindings):
        raise ValueError('CANONICAL_NATIVE_RECORD_NOT_SELECTED_FOR_CURRENT_PROJECT')
    if not service._shared_evidence_pool_selected or service._shared_evidence_pool is None:
        raise ValueError("NO_CURRENT_SELECTED_CANONICAL_POOL_READER")
    from shared_evidence_pool_r1.canonical_material_collection_r1 import canonical_material_collection
    return canonical_material_collection(service._shared_evidence_pool)


def read_canonical_bindings(service, *, assessment_scope, source_bindings, catalogue):
    provider = _current_provider(service, assessment_scope=assessment_scope,
        source_bindings=source_bindings, catalogue=catalogue)
    checked = []
    for binding in source_bindings:
        ref = binding["imported_record_ref"]
        if set(ref) != {"producer_domain", "source_schema_version", "permanent_id", "record_version", "sha256"}:
            raise ValueError("CANONICAL_PUBLIC_RECORD_REFERENCE_REQUIRED")
        identity = binding["library_identity"]
        if ref["permanent_id"] != identity["permanent_object_id"]:
            raise ValueError("CANONICAL_POOL_RECORD_ID_VERSION_MISMATCH")
        loaded = provider.get_record(ref)
        from shared_evidence_pool_r1.normal3_library_r1 import physical_binding,require_physical_coverage
        normal3=loaded['validation']['rule_version'] in ('col-material-static-normalized-record/1.1','mas-user-material-normalized-record/1.0')
        if normal3:
            fields=provider.lookup_fields(ref,source_profile_id=binding['source_profile_id'],use_id=binding['qualified_Use_ref']['use_id'],facet='physical')
            require_physical_coverage(loaded['data'],binding['source_profile_id'],binding['qualified_Use_ref']['use_id'],fields)
        else:
            # Explicit original1.0 history keeps its original accepted reader.
            provider.read_fields(ref,[dict(source_profile_id=binding['source_profile_id'],use_identity=binding['qualified_Use_ref'],
                field_pointer='/data/library_object_identity')])
        actual=physical_binding(ref,loaded['data'],binding['source_profile_id'],binding['qualified_Use_ref']['use_id'],binding['canonical_slot_id'],normal3=normal3)
        if actual!=binding:
            raise ValueError('CANONICAL_NATIVE_SOURCE_PROFILE_PHYSICAL_USE_BINDING_CHANGED')
        use=binding['qualified_Use_ref']
        view={'validation_ref':loaded['validation_ref']}
        checked.append({"library_identity": copy.deepcopy(identity), "canonical_slot_id": binding["canonical_slot_id"],
            "imported_record_ref": copy.deepcopy(ref), "qualified_Use_ref": copy.deepcopy(use),
            "validation_ref": copy.deepcopy(view["validation_ref"]),
            "database_version": identity["database_version"]})
    return {"schema_version": "mas-canonical-native-binding-read/1.0", "assessment_scope": copy.deepcopy(assessment_scope),
            "checked_bindings": checked, "pool_id": provider.pool_id,
            "scientific_permission_created": False, "Store_called": False, "ENV_called": False, "ECO_called": False}


def check_canonical_bindings(service, *, command, proof, catalogue):
    """Fresh relevant checks over one retained read; no record/field replay."""
    provider = _current_provider(service, assessment_scope=command["assessment_scope"],
        source_bindings=command["source_bindings"], catalogue=catalogue)
    if (proof.get("schema_version") != "mas-canonical-native-binding-read/1.0"
            or proof.get("assessment_scope") != command["assessment_scope"]
            or proof.get("pool_id") != provider.pool_id):
        raise ValueError("ORIGINAL_CANONICAL_POOL_READ_SCOPE_CHANGED")
    checked = proof.get("checked_bindings", [])
    if len(checked) != len(command["source_bindings"]):
        raise ValueError("ORIGINAL_CANONICAL_POOL_READ_BINDINGS_CHANGED")
    for binding, previous in zip(command["source_bindings"], checked):
        if any(binding[key] != previous.get(key) for key in (
                "library_identity", "canonical_slot_id", "imported_record_ref", "qualified_Use_ref")):
            raise ValueError("ORIGINAL_CANONICAL_POOL_READ_BINDINGS_CHANGED")
        provider.check_current(binding["imported_record_ref"], previous["validation_ref"])
    return copy.deepcopy(proof)


def read_material_library(service,*,assessment_scope,library_query,catalogue):
    # Same serial Source/Owner/pool guard; no selected physical material is required to browse.
    service._serial()
    current=service.pipeline_authority.policy.get('canonical_assessment_scope')
    validate_active_payload(assessment_scope)
    if type(current) is not dict or any(assessment_scope.get(k)!=current.get(k) or not current.get(k) for k in ('project_id','assessment_session_id')) or assessment_scope.get('catalogue_ref')!=catalogue['selected_ref']:
        raise ValueError('CANONICAL_BINDING_PROJECT_SESSION_CATALOGUE_SCOPE_MISMATCH')
    slots={r['slot_id'] for r in catalogue['material_slots']}
    if library_query.get('schema_version')=='mas-material-record-version-adoption-read/1.0':
        from material_pipeline_integration_r1.record_version_adoption_r1 import readback
        value=readback(service,assessment_scope,library_query,catalogue)
        return {'schema_version':'mas-canonical-material-library-read/1.0','assessment_scope':copy.deepcopy(assessment_scope),
            'query':copy.deepcopy(library_query),'pool_id':service._shared_evidence_pool.config['pool_id'],
            'checked_records':[{'record_ref':copy.deepcopy(row['target_binding']['imported_record_ref']),
                'validation_ref':copy.deepcopy(row['new_validation_ref'])} for row in value['mappings']],
            'record_version_adoption_view':value}
    if library_query.get('schema_version') in ('mas-material-library-migration-query/1.0','mas-material-library-migration-query/1.1'):
        from shared_evidence_pool_r1.imported_material_lineage_r1 import validate_query
        validate_query(library_query)
        if any(row['canonical_slot_id'] not in slots for row in library_query['source_materials']):
            raise ValueError('SELECTED_CURRENT_LIBRARY_SLOT_REQUIRED')
    elif library_query.get('schema_version') not in ('mas-material-library-releases-query/1.0','mas-material-library-release-query/1.0') and library_query.get('canonical_slot_id') not in slots:
        raise ValueError('SELECTED_CURRENT_LIBRARY_SLOT_REQUIRED')
    if service._shared_evidence_pool is None:raise ValueError('NO_CURRENT_SELECTED_CANONICAL_POOL_READER')
    packages,_=_project_libraries(service,assessment_scope['project_id'])
    if library_query.get('package_ref') is not None and library_query['package_ref'] not in packages:
        raise ValueError('CANONICAL_LIBRARY_RELEASE_NOT_SELECTED_FOR_CURRENT_PROJECT')
    from shared_evidence_pool_r1.canonical_material_collection_r1 import canonical_material_collection
    from shared_evidence_pool_r1.normal3_library_r1 import library_choices
    value=library_choices(canonical_material_collection(service._shared_evidence_pool),assessment_scope=assessment_scope,query=library_query)
    if 'releases' in value:
        value['releases']=[row for row in value['releases'] if row['package_ref'] in packages]
        value['project_library_binding_ref']=service.user_data_packages.project_library_binding_ref()
    if any(choice.get('source_binding') is not None and choice['source_binding']['canonical_slot_id'] not in slots
            for row in value.get('choices',[]) for choice in row['Use_choices']):
        raise ValueError('SELECTED_CURRENT_LIBRARY_SLOT_REQUIRED')
    return value


def check_material_library(service,*,command,proof,catalogue):
    if proof.get('assessment_scope')!=command['assessment_scope'] or proof.get('query')!=command['library_query']:
        raise ValueError('CANONICAL_LIBRARY_READ_SCOPE_CHANGED')
    from shared_evidence_pool_r1.canonical_material_collection_r1 import canonical_material_collection
    provider=canonical_material_collection(service._shared_evidence_pool)
    # The original authority/project/catalogue guard is checked without repeating the record traversal.
    service._serial();current=service.pipeline_authority.policy.get('canonical_assessment_scope',{})
    if any(command['assessment_scope'].get(k)!=current.get(k) or not current.get(k) for k in ('project_id','assessment_session_id')) or command['assessment_scope'].get('catalogue_ref')!=catalogue['selected_ref'] or proof.get('pool_id')!=provider.pool_id:
        raise ValueError('CANONICAL_LIBRARY_READ_SCOPE_CHANGED')
    packages,records=_project_libraries(service,command['assessment_scope']['project_id'])
    if command['library_query'].get('package_ref') is not None and command['library_query']['package_ref'] not in packages:
        raise ValueError('CANONICAL_LIBRARY_RELEASE_NOT_SELECTED_FOR_CURRENT_PROJECT')
    if 'releases' in proof and [row for row in provider.accepted_releases() if row['package_ref'] in packages]!=proof['releases']:
        raise ValueError('CANONICAL_LIBRARY_RELEASE_LIST_CHANGED_EXPLICIT_FRESH_READ_REQUIRED')
    for row in proof['checked_records']:
        if _record_key(row['record_ref']) not in records:raise ValueError('CANONICAL_NATIVE_RECORD_NOT_SELECTED_FOR_CURRENT_PROJECT')
        provider.check_current(row['record_ref'],row['validation_ref'])
    return copy.deepcopy(proof)
