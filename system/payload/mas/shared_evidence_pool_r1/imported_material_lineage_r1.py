"""Optional, mechanically checked identity lineage from one original imported package.

The attachment is provenance, not independent review. Nothing here imports a
package, changes current selection, grants science, or reads an external path.
"""
from copy import deepcopy
from .batch_contract import canonical, document, need, sha
from .normal3_library_r1 import declared_use_slot, physical_binding, registered_identity, require_physical_coverage
from .standalone_material_codec_r7 import pointer

QUERY = 'mas-material-library-migration-query/1.0'
PHYSICAL_QUERY = 'mas-material-library-migration-query/1.1'
VIEW = 'mas-imported-material-identity-lineage/1.0'
IDENTITY = ('authority_namespace_id', 'database_version', 'permanent_object_id')
LEDGER = {'original_Owner_plan_ref', 'original_Owner_selection_ref', 'selection_binding_ref',
          'original_review_lineage_ref', 'members'}
SOURCE = {'library_identity', 'canonical_slot_id', 'source_profile_id', 'use_id'}


def validate_query(query):
    need(type(query) is dict and set(query)=={'schema_version','package_ref','source_materials'}
         and query['schema_version'] in (QUERY, PHYSICAL_QUERY), 'IMPORTED_LINEAGE_CLOSED_QUERY_REQUIRED')
    package=query['package_ref']
    need(type(package) is dict and set(package)=={'producer_domain','package_id','package_version'}
         and all(type(v) is str and v for v in package.values()), 'IMPORTED_LINEAGE_EXACT_PACKAGE_REQUIRED')
    sources=query['source_materials']
    need(type(sources) is list and 0<len(sources)<=64, 'IMPORTED_LINEAGE_BOUNDED_SOURCE_SELECTION_REQUIRED')
    need(len({canonical(v) for v in sources})==len(sources), 'IMPORTED_LINEAGE_DUPLICATE_SOURCE_SELECTION')
    for source in sources:
        if query['schema_version'] == PHYSICAL_QUERY:
            validate_physical_source(source)
            continue
        need(type(source) is dict and set(source)==SOURCE, 'IMPORTED_LINEAGE_EXACT_SOURCE_PROFILE_USE_REQUIRED')
        identity=source['library_identity']
        need(type(identity) is dict and set(identity)==set(IDENTITY)
             and all(type(v) is str and v for v in identity.values()), 'IMPORTED_LINEAGE_FULL_SOURCE_IDENTITY_REQUIRED')
        need(all(type(source[k]) is str and source[k] for k in SOURCE-{'library_identity'}),
             'IMPORTED_LINEAGE_EXACT_SOURCE_PROFILE_USE_REQUIRED')


def validate_physical_source(source):
    """Exact retained physical metadata; no project or scientific Use selection."""
    from .batch_contract import digest
    need(type(source) is dict and set(source) == {'library_identity', 'canonical_slot_id', 'release_binding'},
         'IMPORTED_LINEAGE_EXACT_PHYSICAL_SOURCE_REQUIRED')
    identity, release = source['library_identity'], source['release_binding']
    need(type(identity) is dict and set(identity) in (set(IDENTITY), set(IDENTITY) | {'option_version'})
         and all(type(v) is str and v for v in identity.values())
         and type(source['canonical_slot_id']) is str and source['canonical_slot_id'],
         'IMPORTED_LINEAGE_FULL_PHYSICAL_IDENTITY_REQUIRED')
    need(type(release) is dict and release.get('schema_version') in (
        'mas-canonical-native-record-binding/1.0', 'mas-canonical-native-record-binding/1.1'),
        'IMPORTED_LINEAGE_EXACT_PHYSICAL_RELEASE_REQUIRED')
    normal = release['schema_version'].endswith('/1.1')
    need(set(release) == {'schema_version', 'record_ref', 'source_profile_id'} |
         ({'physical_specification_key'} if normal else set())
         and type(release['source_profile_id']) is str and release['source_profile_id'],
         'IMPORTED_LINEAGE_EXACT_PHYSICAL_RELEASE_REQUIRED')
    ref = release['record_ref']
    need(type(ref) is dict and set(ref) == {'producer_domain','source_schema_version','permanent_id','record_version','sha256'}
         and all(type(v) is str and v for v in ref.values())
         and ref['permanent_id'] == identity['permanent_object_id'], 'IMPORTED_LINEAGE_EXACT_PHYSICAL_RECORD_REQUIRED')
    digest(ref['sha256'])
    if normal:
        need(set(identity) == set(IDENTITY) and type(release['physical_specification_key']) is str
             and release['physical_specification_key'].startswith('sha256:'),
             'IMPORTED_LINEAGE_EXACT_PHYSICAL_SPECIFICATION_REQUIRED')
        digest(release['physical_specification_key'][7:])


def _physical_target(provider, original, data, source, ref):
    """Map one physical profile; coverage Uses are locators, not a selected Use."""
    validate_physical_source(source)
    release = source['release_binding']; slot = source['canonical_slot_id']
    old_profiles, old_uses = _profiles_uses(original); profiles, uses = _profiles_uses(data)
    pi = [i for i,p in enumerate(old_profiles) if p['source_profile_id'] == release['source_profile_id']]
    need(len(pi) == 1 and len(profiles) == len(old_profiles) and len(uses) == len(old_uses),
         'IMPORTED_LINEAGE_PHYSICAL_PROFILE_MISSING_OR_AMBIGUOUS')
    ordinal = pi[0]; pid = profiles[ordinal]['source_profile_id']
    old_root = '/profile/physical' if 'profile' in original else '/technical_evidence/profiles/' + str(ordinal) + '/physical_profile'
    if release['schema_version'].endswith('/1.1'):
        expected = 'sha256:' + sha(canonical({'record_ref': release['record_ref'],
            'source_profile_id': release['source_profile_id'], 'data_pointer': old_root,
            'value_sha256': sha(canonical(pointer(original, old_root)))}))
        need(expected == release['physical_specification_key'], 'IMPORTED_LINEAGE_SOURCE_PHYSICAL_CONTENT_CHANGED')
    projected = {}; coverage = []
    for index, old_use in enumerate(old_uses):
        old_pids = old_use.get('profile_ids', [old_use['source_profile_id']] if 'source_profile_id' in old_use else [])
        if release['source_profile_id'] not in old_pids or declared_use_slot(old_use) != slot:
            continue
        use = uses[index]
        need(declared_use_slot(use) == slot, 'IMPORTED_LINEAGE_TARGET_APPLICATION_SLOT_CHANGED')
        fields = provider.lookup_fields(ref, source_profile_id=pid, use_id=use['use_id'], facet='physical')
        try:
            require_physical_coverage(data, pid, use['use_id'], fields)
        except ValueError as error:
            if str(error) != 'NATIVE_PHYSICAL_SPECIFICATION_NOT_SOURCE_COVERED':
                raise
            continue
        binding = physical_binding(ref, data, pid, use['use_id'], slot)
        physical = {k: deepcopy(binding[k]) for k in (
            'canonical_slot_id', 'library_identity', 'release_binding', 'imported_record_ref', 'source_profile_id')}
        projected[canonical(physical)] = physical
        coverage.append({'use_id': use['use_id'], 'field_refs': deepcopy(fields)})
    need(len(projected) == 1, 'IMPORTED_LINEAGE_PHYSICAL_TARGET_MISSING_OR_AMBIGUOUS')
    return next(iter(projected.values())), coverage


def _parent(value, path):
    need(type(path) is str and path.startswith('/') and path!='/', 'IMPORTED_LINEAGE_DATA_POINTER_REQUIRED')
    head, tail=path.rsplit('/',1)
    return (pointer(value,head) if head else value),tail.replace('~1','/').replace('~0','~')


def _administrative(change, source, target):
    """Do not let a claimed inverse conceal changed dimensions, units or factors."""
    need(type(change) is dict and set(change)=={'kind','path','old_value','new_value'},
         'IMPORTED_LINEAGE_EXACT_ADMINISTRATIVE_INVERSE_REQUIRED')
    key=change['path'].rsplit('/',1)[-1];old=change['old_value'];new=change['new_value']
    if change['kind']=='replace':
        if key in IDENTITY:
            return (old,new)==(source[key],target[key])
        if key=='value':
            return (old,new)==(source['permanent_object_id'],target['permanent_object_id'])
        return key in ('source_profile_id','profile_id','use_id','Use_id') and all(type(v) is str and v for v in (old,new))
    if change['kind']=='remove' and new is None:
        if key in ('option_version','compat_option_version_semantics'):
            return type(old) is str and bool(old)
        if key=='original_library_identity_exact':
            return type(old) is dict and set(old)<=set(IDENTITY)|{'mode_id','option_version'}
    return False


def reconstruct_original(data, member):
    source,target=member['source_identity'],member['target_identity']
    need(all(type(i) is dict and set(i)==set(IDENTITY) for i in (source,target)),
         'IMPORTED_LINEAGE_FULL_REGISTERED_IDENTITIES_REQUIRED')
    need(registered_identity(data)==target and sha(canonical(data))==member['current_Data_sha256'],
         'IMPORTED_LINEAGE_CURRENT_DATA_OR_IDENTITY_CHANGED')
    inverse=member['Data_administrative_inverse']
    need(type(inverse) is list and len({c['path'] for c in inverse})==len(inverse),
         'IMPORTED_LINEAGE_UNIQUE_ADMINISTRATIVE_PATHS_REQUIRED')
    original=deepcopy(data)
    for change in inverse:
        need(_administrative(change,source,target), 'IMPORTED_LINEAGE_NONADMINISTRATIVE_SPECIFICATION_CHANGE')
        parent,key=_parent(original,change['path'])
        need(type(parent) is dict, 'IMPORTED_LINEAGE_ADMINISTRATIVE_OBJECT_PATH_REQUIRED')
        if change['kind']=='replace':
            need(key in parent and canonical(parent[key])==canonical(change['new_value']),
                 'IMPORTED_LINEAGE_CURRENT_ADMINISTRATIVE_VALUE_CHANGED')
        else:
            need(key not in parent, 'IMPORTED_LINEAGE_REMOVED_ADMINISTRATIVE_VALUE_PRESENT')
        parent[key]=deepcopy(change['old_value'])
    need(sha(canonical(original))==member['original_Data_sha256'] and registered_identity(original)==source,
         'IMPORTED_LINEAGE_ORIGINAL_DATA_RECONSTRUCTION_MISMATCH')
    fields=member['field_bindings']
    need(type(fields) is list and type(member['original_scientific_field_count']) is int
         and len(fields)==member['original_scientific_field_count'],
         'IMPORTED_LINEAGE_FIELD_INVENTORY_CHANGED')
    for field in fields:
        need(sha(canonical(pointer(data,field['data_pointer'])))==field['current_value_sha256']
             and sha(canonical(pointer(original,field['data_pointer'])))==field['original_value_sha256']
             ==field['reconstructed_original_value_sha256'], 'IMPORTED_LINEAGE_FIELD_BYTES_CHANGED')
    return original


def _profiles_uses(data):
    return ([data['profile']],data['Uses']) if 'profile' in data else (
        data['technical_evidence']['profiles'],data['technical_evidence']['selected_Uses'])


def _target_selection(original,data,source):
    old_profiles,old_uses=_profiles_uses(original);profiles,uses=_profiles_uses(data)
    pi=[i for i,p in enumerate(old_profiles) if p['source_profile_id']==source['source_profile_id']]
    ui=[i for i,u in enumerate(old_uses) if u['use_id']==source['use_id']]
    need(len(pi)==len(ui)==1, 'IMPORTED_LINEAGE_SOURCE_PROFILE_USE_NOT_UNIQUE')
    old_profile,old_use=old_profiles[pi[0]],old_uses[ui[0]]
    need(source['source_profile_id'] in old_use.get('profile_ids',
         [old_use['source_profile_id']] if 'source_profile_id' in old_use else [])
         and declared_use_slot(old_use)==source['canonical_slot_id'], 'IMPORTED_LINEAGE_SOURCE_USE_SLOT_CHANGED')
    need(len(profiles)==len(old_profiles) and len(uses)==len(old_uses), 'IMPORTED_LINEAGE_PROFILE_USE_INVENTORY_CHANGED')
    profile,use=profiles[pi[0]],uses[ui[0]]
    need(declared_use_slot(use)==source['canonical_slot_id'], 'IMPORTED_LINEAGE_TARGET_APPLICATION_SLOT_CHANGED')
    return profile['source_profile_id'],use['use_id']


def read_imported_lineage(provider, query):
    validate_query(query)
    package=query['package_ref'];storage=provider._storage
    evidence=storage.package_evidence(package)
    manifest,reviews=evidence['manifest'],evidence['reviews']
    need(manifest.get('schema_version')=='mas-evidence-batch/1.2', 'IMPORTED_LINEAGE_NORMAL_PACKAGE_REQUIRED')
    descriptors=manifest['records'];declarations=reviews['reviews']
    need(len(descriptors)==len(declarations), 'IMPORTED_LINEAGE_REVIEW_MEMBERSHIP_CHANGED')
    ledgers=[]
    # Only attachments of this explicit package, not other releases or an external
    # review tree. The original import already bounded and hashed these bytes.
    for meta in manifest['members']:
        if not meta['path'].startswith('attachments/') or meta.get('media_type')!='application/json':continue
        raw=storage.get_package_attachment(**package,member_sha256=meta['sha256'])
        need(len(raw)==meta['bytes'] and sha(raw)==meta['sha256'], 'IMPORTED_LINEAGE_ATTACHMENT_CHANGED')
        value=document(raw)
        if type(value) is dict and set(value)==LEDGER:
            # Optional lineage covers its declared predecessors, not newly added products.
            members=value['members']
            need(type(members) is list and 0<len(members)<=len(descriptors),
                 'IMPORTED_LINEAGE_DECLARED_MEMBER_INVENTORY_CHANGED')
            need(all(type(m) is dict and type(m.get('target_record_ordinal')) is int and 0<=m['target_record_ordinal']<len(descriptors)
                     and all(type(m.get(key)) is dict and set(m[key])==set(IDENTITY)
                             and all(type(v) is str and v for v in m[key].values()) for key in ('source_identity','target_identity'))
                     for m in members)
                 and len({m['target_record_ordinal'] for m in members})==len(members)
                 and len({canonical(m['source_identity']) for m in members})==len(members)
                 and len({canonical(m['target_identity']) for m in members})==len(members),
                 'IMPORTED_LINEAGE_EXACT_BIJECTION_AND_TARGET_ORDINALS_REQUIRED')
            for member in members:
                descriptor=descriptors[member['target_record_ordinal']]
                declaration=declarations[member['target_record_ordinal']]
                need(descriptor['record_ref']==declaration['record_ref']
                     and descriptor['material_identity']==declaration['material_identity']==member['target_identity']
                     and declaration['data_sha256']==member['current_Data_sha256'],
                     'IMPORTED_LINEAGE_TARGET_RECORD_REVIEW_DATA_JOIN_CHANGED')
            ledgers.append((meta,value))
    need(bool(ledgers), 'IMPORTED_LINEAGE_NOT_DECLARED_IN_SELECTED_PACKAGE')
    mappings=[];used_attachments={};records={};indexes={}
    for source in query['source_materials']:
        matches=[(meta,m) for meta,ledger in ledgers for m in ledger['members']
                 if m['source_identity']=={k:source['library_identity'][k] for k in IDENTITY}]
        need(len(matches)==1, 'IMPORTED_LINEAGE_SOURCE_IDENTITY_MISSING_OR_AMBIGUOUS')
        meta,member=matches[0];ordinal=member['target_record_ordinal']
        need(type(ordinal) is int and 0<=ordinal<len(descriptors), 'IMPORTED_LINEAGE_EXACT_TARGET_ORDINAL_REQUIRED')
        descriptor,declaration=descriptors[ordinal],declarations[ordinal]
        ref=descriptor['record_ref']
        need(ref==declaration['record_ref'] and descriptor['material_identity']==declaration['material_identity']
             ==member['target_identity'] and declaration['data_sha256']==member['current_Data_sha256'],
             'IMPORTED_LINEAGE_TARGET_RECORD_REVIEW_DATA_JOIN_CHANGED')
        key=canonical(ref)
        if key not in records:records[key]=provider.get_record(ref)
        loaded=records[key];data=loaded['data']
        original=reconstruct_original(data,member)
        physical = query['schema_version'] == PHYSICAL_QUERY
        coverage = None
        if physical:
            binding, coverage = _physical_target(provider, original, data, source, ref)
        else:
            pid,uid=_target_selection(original,data,source)
            selected=(key,pid,uid)
            if selected not in indexes:
                indexes[selected]=provider.lookup_fields(ref,source_profile_id=pid,use_id=uid,facet='physical')
            fields=indexes[selected]
            require_physical_coverage(data,pid,uid,fields)
            binding=physical_binding(ref,data,pid,uid,source['canonical_slot_id'])
        provider.check_current(ref,loaded['validation_ref'])
        used_attachments[meta['sha256']]=dict(bytes=meta['bytes'],sha256=meta['sha256'])
        mappings.append(dict(source_material=deepcopy(source),target_binding=binding,
            **({'physical_coverage_locators': coverage, 'scientific_Use_selected': False} if physical else {}),
            target_record_ordinal=ordinal,current_Data_sha256=member['current_Data_sha256'],
            original_Data_sha256=member['original_Data_sha256'],validation_ref=loaded['validation_ref'],
            lineage_attachment_ref=used_attachments[meta['sha256']],
            declared_source_refs=deepcopy(loaded['source_refs']),
            evidence_maturity=loaded['evidence_maturity'],formal_review_status=loaded['formal_review_status']))
    return dict(schema_version=VIEW,query=deepcopy(query),pool_id=provider.pool_id,package_ref=deepcopy(package),
        archive_sha256=evidence['archive_sha256'],manifest_ref=evidence['manifest_ref'],reviews_ref=evidence['reviews_ref'],
        lineage_attachment_refs=list(used_attachments.values()),mappings=mappings,
        equivalence_status='declared_administrative_changes_mechanically_reconstructed',
        scientific_permission_created=False,independent_review_created=False)
