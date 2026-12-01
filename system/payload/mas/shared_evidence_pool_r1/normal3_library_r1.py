"""Read accepted release choices; never choose a profile/Use or create a native material."""
from copy import deepcopy
from .batch_contract import canonical,need,sha
from .standalone_material_codec_r7 import pointer

def declared_use_slot(use):
    values=[use[k] for k in ('canonical_slot_id','slot_id') if k in use]
    need(not values or all(v==values[0] for v in values),'DECLARED_USE_SLOT_FIELDS_CONFLICT')
    return values[0] if values else None

def registered_identity(data):
    direct='material_identity' in data
    original=data['material_identity'] if direct else data['library_object_identity']
    result={k:original[k] for k in ('authority_namespace_id','permanent_object_id')}
    result['database_version']=original['database_version'] if direct else data['database_version']
    need(all(type(v) is str and v for v in result.values()),'NATIVE_REGISTERED_LIBRARY_IDENTITY_REQUIRED')
    return result

def physical_binding(ref,data,pid,uid,slot,*,normal3=True):
    direct='material_identity' in data
    profiles=[data['profile']] if direct else data['technical_evidence']['profiles']
    uses=data['Uses'] if direct else data['technical_evidence']['selected_Uses']
    ps=[p for p in profiles if p['source_profile_id']==pid];us=[u for u in uses if u['use_id']==uid]
    need(len(ps)==len(us)==1,'NATIVE_LIBRARY_EXACT_PROFILE_USE_REQUIRED')
    profile,use=ps[0],us[0]
    need(pid in use.get('profile_ids',[use['source_profile_id']] if 'source_profile_id' in use else []),'NATIVE_LIBRARY_USE_PROFILE_MISMATCH')
    if normal3:
        registered=registered_identity(data)
        need(registered['permanent_object_id']==ref['permanent_id'] and declared_use_slot(use)==slot,'NATIVE_REGISTERED_IDENTITY_USE_SLOT_CHANGED')
        actual=use.get('object_identity')
        if actual is not None:
            need(type(actual) is dict and all(actual.get(k)==registered[k] for k in ('authority_namespace_id','permanent_object_id'))
                and ('database_version' not in actual or actual['database_version']==registered['database_version']),
                'NATIVE_REGISTERED_USE_IDENTITY_CHANGED')
        root='/profile/physical' if direct else '/technical_evidence/profiles/'+str(profiles.index(profile))+'/physical_profile'
        specification='sha256:'+sha(canonical(dict(record_ref=ref,source_profile_id=pid,data_pointer=root,value_sha256=sha(canonical(pointer(data,root))))))
        return dict(canonical_slot_id=slot,library_identity=registered,
            release_binding=dict(schema_version='mas-canonical-native-record-binding/1.1',record_ref=ref,source_profile_id=pid,physical_specification_key=specification),
            imported_record_ref=ref,source_profile_id=pid,qualified_Use_ref=dict(use_id=uid,canonical_slot_id=slot,object_identity=registered))
    physical=profile.get('object_identity') or data.get('library_object_identity') or use.get('object_identity')
    need(type(physical) is dict and all(type(physical.get(k)) is str and physical[k] for k in
        ('authority_namespace_id','permanent_object_id','option_version')),'NATIVE_PHYSICAL_OPTION_IDENTITY_NOT_DECLARED')
    physical={k:physical[k] for k in ('authority_namespace_id','permanent_object_id','option_version')}
    database=data.get('database_version') if not direct else data['material_identity']['database_version']
    primary=data['material_identity'] if direct else data['library_object_identity']
    need(physical['permanent_object_id']==ref['permanent_id'] and all(physical[k]==primary[k] for k in
        ('authority_namespace_id','permanent_object_id')),'NATIVE_LIBRARY_ROOT_IDENTITY_MISMATCH')
    need(declared_use_slot(use)==slot and use.get('object_identity',physical)==physical,'NATIVE_PHYSICAL_USE_SLOT_IDENTITY_NOT_DECLARED')
    return dict(canonical_slot_id=slot,library_identity=dict(physical,database_version=database),
        release_binding=dict(schema_version='mas-canonical-native-record-binding/1.0',record_ref=ref,source_profile_id=pid),
        imported_record_ref=ref,source_profile_id=pid,
        qualified_Use_ref=dict(use_id=uid,canonical_slot_id=slot,object_identity=physical))

def require_physical_coverage(data,pid,uid,fields):
    direct='material_identity' in data
    profiles=[data['profile']] if direct else data['technical_evidence']['profiles']
    found=[i for i,p in enumerate(profiles) if p['source_profile_id']==pid]
    need(len(found)==1,'NATIVE_LIBRARY_EXACT_PROFILE_USE_REQUIRED')
    root='/profile/physical' if direct else '/technical_evidence/profiles/'+str(found[0])+'/physical_profile'
    covered=[f['data_pointer'] for f in fields if f['source_profile_id']==pid and f['use_id']==uid
        and f['facet']=='physical' and f['availability']=='present']
    def complete(value,path):
        if any(path==p or path.startswith(p+'/') for p in covered):return True
        if type(value) is dict and value:
            return all(complete(v,path+'/'+str(k).replace('~','~0').replace('/','~1')) for k,v in value.items())
        if type(value) is list and value:return all(complete(v,path+'/'+str(i)) for i,v in enumerate(value))
        return False
    physical=pointer(data,root)
    qualified_core=(type(physical) is dict and all(k in physical and complete(physical[k],root+'/'+k)
                    for k in ('source_basic','source_technical')))
    need(complete(physical,root) or qualified_core,'NATIVE_PHYSICAL_SPECIFICATION_NOT_SOURCE_COVERED')

def _environment_reference_inventory(data,fields,pid,uid):
    from unified_assessment_r1.canonical_source_env import _nodes,_tuples,_SELECTIONS,_UNITS,_TUPLE_KEYS
    from unified_assessment_r1.canonical_source_env import _legacy_datasets
    from uuid import UUID
    selected={};seen=set();non_product=[];proofs={}
    def method_role(path,node):
        # This declared Source field is an LCIA method, not a product process.
        return ('GWP_total_method' in path.split('/') or
            any(node.get(key)=='LCIAMethodDataSet' for key in ('type','reference_type','ref_type')))
    def add(pair,units,field,path,role):
        selected.setdefault(pair,set()).update(units)
        proof={'field_id':field['field_id'],'data_pointer':field['data_pointer'],'field_value_sha256':field['value_sha256'],
            'relative_pointer':path,'declared_role':role}
        if proof not in proofs.setdefault(pair,[]):proofs[pair].append(proof)
    for field in fields:
        if (field.get('kind')!='field' or field.get('facet') not in ('environment','physical') or field.get('availability')!='present'
                or field.get('source_profile_id')!=pid or (uid is not None and field.get('use_id')!=uid)):continue
        path=field['data_pointer'];marker=(field['facet'],path)
        if marker in seen:continue
        seen.add(marker);evidence=pointer(data,path)
        if field['facet']=='physical':
            if isinstance(evidence,dict):
                for row in _legacy_datasets(evidence):
                    for declared_path in row['relative_profile_field_pointers']:
                        relative=declared_path[len('/physical_profile'):] if declared_path.startswith('/physical_profile') else declared_path
                        add((row['dataset_uuid'],row['dataset_version']),[],field,relative,'declared_product_dataset')
            continue
        from unified_assessment_r1.typed_source_inputs import dataset_inventory
        typed=dataset_inventory(evidence)
        if typed is not None:
            for row in typed:
                add((row['dataset_uuid'],row['dataset_version']),row['units'],field,row['pointer'],'declared_environment_dataset')
            continue
        nodes=list(_nodes(evidence))
        method_paths=[path for path,node in nodes if method_role(path,node)]
        for relative,node in nodes:
            if any(relative==path or relative.startswith(path+'/') for path in method_paths):
                for uuid,version in _tuples(node):
                    item={'reference_uuid':uuid,'reference_version':version,'declared_role':'LCIA_method_reference',
                        'field_id':field['field_id'],'data_pointer':field['data_pointer'],'relative_pointer':relative,
                        'field_value_sha256':field['value_sha256'],'reason':'DECLARED_METHOD_REFERENCE_NOT_PRODUCT_DATASET'}
                    if item not in non_product:non_product.append(item)
        selected_nodes=[node[key] for _,node in nodes for key in _SELECTIONS if type(node.get(key)) is dict]
        roots=selected_nodes or [evidence]
        for root in roots:
            all_facts=list(_nodes(root));method_paths=[path for path,node in all_facts if method_role(path,node)]
            facts=[]
            for relative,node in all_facts:
                if any(relative==path or relative.startswith(path+'/') for path in method_paths):
                    continue
                facts.append((relative,node))
            tuples={pair for _,node in facts for pair in _tuples(node)}
            for _,node in facts:
                if 'exact_selected_official_UUID' in node and 'native_version' in node:
                    tuples.update(_tuples({'UUID':node['exact_selected_official_UUID'],'native_version':node['native_version']}))
            # A declared UUID remains visible when its version is unresolved.
            for _,node in facts:
                for key in {a for a,_ in _TUPLE_KEYS}|{'exact_selected_official_UUID'}:
                    value=node.get(key)
                    if type(value) is not str:continue
                    try:valid=str(UUID(value))==value.lower()
                    except ValueError:valid=False
                    if valid and not any(uuid==value for uuid,_ in tuples):tuples.add((value,None))
            # Multiple explicit selected tuples are shown separately; no display selection is made.
            units={node[key] for _,node in facts for key in _UNITS if type(node.get(key)) is str}
            for uuid,version in tuples:
                add((uuid,version),units,field,'','declared_environment_dataset')
    # Complete same-record/profile/Use declarations resolve only partial duplicates.
    # Conflicting complete versions are retained, never selected or guessed.
    rows=[dict(dataset_uuid=uuid,dataset_version=version,declared_units=sorted(units),identity_source_refs=proofs[(uuid,version)],
            partial_identity_source_refs=proofs.get((uuid,None),[]) if version is not None else [])
        for (uuid,version),units in sorted(selected.items(),key=lambda item:(item[0][0],item[0][1] or ''))
        if version is not None or not any(u==uuid and v is not None for u,v in selected)]
    return {'datasets':rows,'non_product_references':non_product}


def _environment_datasets(data,fields,pid,uid):
    return _environment_reference_inventory(data,fields,pid,uid)['datasets']


def indexed_reference_inventory(data, fields, pid, uid):
    """Use imported facts; old unchanged libraries remain readable until rebuild."""
    from .normal3_index_r1 import REFERENCE_INDEX_VERSION
    rows = [row for row in fields if row.get('kind') == 'environment_reference'
        and row.get('source_profile_id') == pid and row.get('use_id') == uid
        and row.get('index_version') == REFERENCE_INDEX_VERSION]
    if rows:
        need(len(rows) == 1, 'IMPORTED_REFERENCE_INDEX_NOT_UNIQUE')
        return deepcopy(rows[0]['inventory'])
    return _environment_reference_inventory(data, fields, pid, uid)


def stored_source_capabilities(loaded):
    """Project the original import diagnostic; browsing never re-evaluates sources."""
    rows = [limit['source_input_capabilities'] for limit in loaded.get('validation', {}).get('limits', [])
        if type(limit) is dict and 'source_input_capabilities' in limit]
    need(len(rows) <= 1, 'IMPORTED_SOURCE_CAPABILITIES_NOT_UNIQUE')
    if not rows:
        return None
    report = rows[0]
    need(type(report) is dict and report.get('schema_version') == 'mas-source-input-capabilities/1.0'
        and report.get('project_computed') is False and report.get('scientific_permission_created') is False,
        'IMPORTED_SOURCE_CAPABILITIES_SHAPE_CHANGED')
    return deepcopy(report)


def library_choices(provider,*,assessment_scope,query):
    return _read_library(provider,assessment_scope=assessment_scope,query=query,presentation=True)


def library_reference_sources(provider,*,assessment_scope,query):
    """Exact profile/Use and ENV facts without material captions or display metadata."""
    return _read_library(provider,assessment_scope=assessment_scope,query=query,presentation=False,reference_only=True)


def library_binding_choices(provider,*,assessment_scope,query,record_refs):
    """Physical bindings for exact accepted records; no ENV or display preparation."""
    need(type(record_refs) is list and record_refs, 'EXACT_BINDING_RECORD_REFERENCES_REQUIRED')
    need(type(query) is dict and query.get('schema_version')=='mas-material-library-query/1.0',
        'EXPLICIT_MATERIAL_LIBRARY_RELEASE_SLOT_QUERY_REQUIRED')
    return _read_library(provider,assessment_scope=assessment_scope,query=query,presentation=False,record_refs=record_refs)


def _read_library(provider,*,assessment_scope,query,presentation,record_refs=None,reference_only=False):
    if type(query) is dict and query.get('schema_version') in ('mas-material-library-migration-query/1.0','mas-material-library-migration-query/1.1'):
        lineage=provider.imported_material_lineage(query)
        return dict(schema_version='mas-canonical-material-library-read/1.0',assessment_scope=deepcopy(assessment_scope),
            query=deepcopy(query),lineage_view=lineage,choices=[],pool_id=provider.pool_id,
            checked_records=[dict(record_ref=m['target_binding']['imported_record_ref'],validation_ref=m['validation_ref'])
                             for m in lineage['mappings']],
            scientific_permission_created=False,Store_called=False,ENV_called=False,ECO_called=False)
    if query=={'schema_version':'mas-material-library-releases-query/1.0'}:
        return dict(schema_version='mas-canonical-material-library-read/1.0',assessment_scope=deepcopy(assessment_scope),
            query=deepcopy(query),releases=provider.accepted_releases(),choices=[],checked_records=[],pool_id=provider.pool_id,
            scientific_permission_created=False,Store_called=False,ENV_called=False,ECO_called=False)
    release_wide=type(query) is dict and query.get('schema_version')=='mas-material-library-release-query/1.0'
    need(type(query) is dict and ((release_wide and set(query)=={'schema_version','package_ref'}) or
        (set(query)=={'schema_version','package_ref','canonical_slot_id'} and query['schema_version']=='mas-material-library-query/1.0')),
        'EXPLICIT_MATERIAL_LIBRARY_RELEASE_SLOT_QUERY_REQUIRED')
    exact={} if record_refs is None else dict(record_refs=record_refs,binding_only=True)
    if reference_only:exact['reference_only']=True
    index=provider.library_index(package=query['package_ref'],canonical_slot_id=None if release_wide else query['canonical_slot_id'],**exact)
    membership=provider.library_release_members(query['package_ref']) if release_wide else None
    profiles=[];record_indexes={};uses_by_profile_slot={};physical_by_profile={}
    for row in index:
        key=canonical(row['record_ref']);pid=row['source_profile_id']
        record_indexes.setdefault(key,[]).append(row)
        if row['kind']=='profile':profiles.append(row)
        elif row['kind']=='Use':uses_by_profile_slot.setdefault((key,pid,row['canonical_slot_id']),[]).append(row)
        elif row['kind']=='field' and row['facet']=='physical':physical_by_profile.setdefault((key,pid),[]).append(row)
    records={};choices=[];checked=[];excluded=[];rejected=set()
    for p in profiles:
        ref=p['record_ref'];key=canonical(ref)
        if key in rejected: continue
        if key not in records:
            try:
                records[key]=provider.get_record(ref)
            except ValueError as error:
                if not reference_only or str(error) not in (
                        'USER_MATERIAL_CURRENT_VALIDATION_REQUIRED', 'CANONICAL_CURRENT_RECORD_REVOKED'):
                    raise
                rejected.add(key)
                excluded.append(dict(record_ref=deepcopy(ref), reason=str(error)))
                continue
            checked.append(dict(record_ref=ref,validation_ref=records[key]['validation_ref']))
        data=records[key]['data'];options=[]
        record_index=record_indexes[key]
        for u in uses_by_profile_slot.get((key,p['source_profile_id'],p['canonical_slot_id']),[]):
            try:
                require_physical_coverage(data,p['source_profile_id'],u['use_id'],record_index)
                slot=p['canonical_slot_id'] if release_wide else query['canonical_slot_id']
                binding=physical_binding(ref,data,p['source_profile_id'],u['use_id'],slot);reason=None
            except ValueError as error:binding=None;reason=str(error)
            options.append(dict(use_id=u['use_id'],source_binding=binding,native_binding_unavailable_reason=reason))
        if record_refs is not None:
            choices.append(dict(record_ref=ref,source_profile_id=p['source_profile_id'],Use_choices=options))
            continue
        spec=physical_by_profile.get((key,p['source_profile_id']),[])
        physical_fields=[];seen=set();permitted_uses={}
        for field in spec:
            selected=(field['field_id'],field['data_pointer'],field['value_sha256'])
            permitted_uses.setdefault(selected,[]).append(field['use_id'])
        for field in spec:
            selected=(field['field_id'],field['data_pointer'],field['value_sha256'])
            if selected in seen:continue
            seen.add(selected)
            physical_fields.append(dict(field_id=field['field_id'],data_pointer=field['data_pointer'],
                value_sha256=field['value_sha256'],value=deepcopy(pointer(data,field['data_pointer'])),
                availability=field['availability'],permitted_use_ids=permitted_uses[selected]))
        if presentation:
            from unified_assessment_r1.catalogue.canonical_capture import material_metadata,environment_metadata,material_caption
            metadata=material_metadata(data=data,physical_fields=physical_fields)
        for option in options:
            inventory=indexed_reference_inventory(data,record_index,p['source_profile_id'],option['use_id'])
            datasets=inventory['datasets']
            option['non_product_environment_references']=deepcopy(inventory['non_product_references'])
            if not presentation:
                option['environment_datasets']=datasets
                continue
            option['display_metadata']=deepcopy(metadata)
            if datasets:
                option['display_metadata']['environment_datasets']=environment_metadata(datasets)
                for declared,source in zip(option['display_metadata']['environment_datasets'],datasets):
                    declared['identity_source_refs']=deepcopy(source['identity_source_refs'])
                    declared['partial_identity_source_refs']=deepcopy(source['partial_identity_source_refs'])
                option['display_metadata']['environment_status']='available'
        choice=dict(material_identity=p['material_identity'],record_ref=ref,source_profile_id=p['source_profile_id'],
            canonical_slot_id=p['canonical_slot_id'],
            **{k:records[key][k] for k in ('evidence_maturity','formal_review_status') if k in records[key]},
            physical_fields=physical_fields,Use_choices=options,selection_required=True,
            reference_environment_datasets=_environment_datasets(data,record_index,p['source_profile_id'],None) if not options else [])
        if presentation:
            choice.update(source_input_capabilities=stored_source_capabilities(records[key]),
                display_label=material_caption(metadata,permanent_id=ref['permanent_id']),physical_field_refs=spec,
                reference_environment_datasets=environment_metadata(choice['reference_environment_datasets']))
        choices.append(choice)
    if release_wide:
        need({canonical(ref) for ref in membership}=={canonical(row['record_ref']) for row in choices},
            'RELEASE_MATERIAL_PROFILE_MEMBERSHIP_INCOMPLETE')
    return dict(schema_version='mas-canonical-material-library-read/1.0',assessment_scope=deepcopy(assessment_scope),
        query=deepcopy(query),choices=choices,checked_records=checked,pool_id=provider.pool_id,
        **({'excluded_records':excluded} if reference_only else {}),
        **({'release_membership':membership,'list_scope':'selected_release'} if release_wide else {'list_scope':'selected_slot'}),
        scientific_permission_created=False,Store_called=False,ENV_called=False,ECO_called=False)
