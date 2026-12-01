"""Read-only historical record-version decisions; native material writes are retired."""
from copy import deepcopy
from contextlib import nullcontext
import re
import threading

from .journal import canonical, digest, _document
from .admission import need

SCHEMA='mas-shared-library-command/1.1'
ACTION='adopt_record_versions'
VIEW='mas-material-record-version-adoption/1.0'
KIND='material_pipeline_record_version_adoption'
QUERY='mas-material-record-version-adoption-read/1.0'


def _resolve_current(service,command,catalogue):
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    installed=getattr(service.pipeline_authority,'_installed_runtime',None)
    with protected_admission_replay(),(installed.library_read_scope() if installed is not None else nullcontext()):
        return resolve(service._shared_evidence_pool.material_provider(),command,catalogue)


def validate_extension(value):
    need(value.get('schema_version')==SCHEMA and value.get('action')==ACTION,
         'RECORD_ADOPTION_EXPLICIT_ACTION_REQUIRED')
    need(type(value.get('native_document_unique_id')) is str and value['native_document_unique_id']
         and type(value.get('native_preimage_sha256')) is str and re.fullmatch('[0-9a-f]{64}',value['native_preimage_sha256']),
         'RECORD_ADOPTION_EXACT_NATIVE_PREIMAGE_REQUIRED')
    from shared_evidence_pool_r1.imported_material_lineage_r1 import validate_physical_source
    sources=value['source_materials']
    need(type(sources) is list and 0<len(sources)<=64 and len({canonical(row) for row in sources})==len(sources),
         'RECORD_ADOPTION_BOUNDED_UNIQUE_MATERIALS_REQUIRED')
    for source in sources:
        validate_physical_source(source)
        need(source['release_binding']['schema_version']=='mas-canonical-native-record-binding/1.1',
             'RECORD_ADOPTION_CURRENT_PHYSICAL_BINDING_REQUIRED')


def _field_dependencies(provider,ref,pid,uses,slot):
    rows={}
    for use in uses:
        pids=use.get('profile_ids',[use['source_profile_id']] if 'source_profile_id' in use else [])
        from shared_evidence_pool_r1.normal3_library_r1 import declared_use_slot
        if pid not in pids or declared_use_slot(use)!=slot:continue
        for field in provider.lookup_fields(ref,source_profile_id=pid,use_id=use['use_id']):
            value={key:deepcopy(field.get(key)) for key in ('field_id','facet','data_pointer','value_sha256',
                'covered_field_value_sha256','availability','source_profile_id','use_id','canonical_slot_id')}
            value['whole_declared_Use_sha256']=digest(use)
            rows[canonical(value)]=value
    return sorted(rows.values(),key=canonical)


def resolve(provider,command,catalogue):
    """One explicit target release, exact source records; no latest/name search."""
    from shared_evidence_pool_r1.normal3_library_r1 import registered_identity
    from shared_evidence_pool_r1.imported_material_lineage_r1 import _profiles_uses,_physical_target
    from shared_evidence_pool_r1.standalone_material_codec_r7 import pointer
    package={key:command['release_ref'][key] for key in ('producer_domain','package_id','package_version')}
    evidence=provider._storage.package_evidence(package)
    need(evidence['archive_sha256']==command['release_ref']['archive_sha256']
         and evidence['manifest_ref']['sha256']==command['release_ref']['manifest_sha256'],
         'RECORD_ADOPTION_EXACT_TARGET_RELEASE_CHANGED')
    descriptors=evidence['manifest']['records'];mappings=[]
    slots={row['slot_id'] for row in catalogue['material_slots']}
    for source in command['source_materials']:
        need(source['canonical_slot_id'] in slots,'RECORD_ADOPTION_CATALOGUE_SLOT_UNKNOWN')
        old_ref=source['release_binding']['record_ref'];old=provider.get_record(old_ref)
        need(registered_identity(old['data'])==source['library_identity'],'RECORD_ADOPTION_OLD_PHYSICAL_IDENTITY_CHANGED')
        targets=[row for row in descriptors if row['material_identity']==source['library_identity']]
        need(len(targets)==1,'RECORD_ADOPTION_TARGET_VERSION_MISSING_OR_AMBIGUOUS')
        new_ref=targets[0]['record_ref'];new=provider.get_record(new_ref)
        need(registered_identity(new['data'])==source['library_identity']
             and old_ref['producer_domain']==new_ref['producer_domain']
             and old_ref['source_schema_version']==new_ref['source_schema_version']
             and old_ref['permanent_id']==new_ref['permanent_id'],'RECORD_ADOPTION_REGISTERED_FAMILY_CHANGED')
        need(old_ref==new_ref or old_ref['record_version']!=new_ref['record_version'],
             'RECORD_ADOPTION_SAME_VERSION_CONTENT_CONFLICT')
        before,before_uses=_profiles_uses(old['data']);after,after_uses=_profiles_uses(new['data'])
        pid=source['release_binding']['source_profile_id']
        indices=[i for i,p in enumerate(before) if p['source_profile_id']==pid]
        target_indices=[i for i,p in enumerate(after) if p['source_profile_id']==pid]
        need(len(indices)==len(target_indices)==1,'RECORD_ADOPTION_EXACT_PROFILE_REQUIRED')
        def root(data,index):return '/profile/physical' if 'profile' in data else '/technical_evidence/profiles/'+str(index)+'/physical_profile'
        physical_before=pointer(old['data'],root(old['data'],indices[0]));physical_after=pointer(new['data'],root(new['data'],target_indices[0]))
        need(canonical(physical_before)==canonical(physical_after),'RECORD_ADOPTION_PHYSICAL_FACTS_CHANGED_REQUIRES_SEPARATE_SELECTION')
        target,coverage=_physical_target(provider,old['data'],new['data'],source,new_ref)
        need(target['source_profile_id']==pid and target['library_identity']==source['library_identity'],
             'RECORD_ADOPTION_TARGET_PROFILE_OR_IDENTITY_CHANGED')
        old_fields=_field_dependencies(provider,old_ref,pid,before_uses,source['canonical_slot_id'])
        new_fields=_field_dependencies(provider,new_ref,pid,after_uses,source['canonical_slot_id'])
        facets=sorted({row['facet'] for row in old_fields+new_fields})
        dependencies={facet:{'old_fields':[r for r in old_fields if r['facet']==facet],
            'new_fields':[r for r in new_fields if r['facet']==facet],
            'field_values_and_declared_Uses_equal':canonical([r for r in old_fields if r['facet']==facet])==canonical([r for r in new_fields if r['facet']==facet]),
            'result_reuse_automatically_granted':False} for facet in facets}
        mappings.append({'source_material':deepcopy(source),'target_binding':target,'physical_coverage':coverage,
            'change_kind':'same_record' if old_ref==new_ref else 'explicit_record_version_adoption',
            'physical_field_sha256':digest(physical_after),'old_validation_ref':old['validation_ref'],
            'new_validation_ref':new['validation_ref'],'field_dependencies':dependencies,
            'whole_Uses_equal':canonical(before_uses)==canonical(after_uses),
            'evidence_maturity':new.get('evidence_maturity'),'formal_review_status':new.get('formal_review_status'),
            'independent_review_created':False,'scientific_Use_selected':False})
    return {'schema_version':VIEW,'package_ref':package,'native_document_unique_id':command['native_document_unique_id'],
        'native_preimage_sha256':command['native_preimage_sha256'],'mappings':mappings,
        'administrative_equivalence_claimed':False,'scientific_admission_created':False,'model_writes':0}






def readback(service,assessment_scope,query,catalogue):
    """Current data guards over an exact restored journal outcome; no writes."""
    from .project_library_lifecycle_r1 import parse_command
    need(type(query) is dict and set(query)=={'schema_version','command','adoption_record_ref'} and query['schema_version']==QUERY,
         'RECORD_ADOPTION_CLOSED_READBACK_QUERY_REQUIRED')
    command=parse_command(canonical(query['command']),allow_retired_history=True);validate_extension(command)
    need(all(command[key]==assessment_scope[key] for key in ('project_id','assessment_session_id')),'RECORD_ADOPTION_READBACK_PROJECT_SESSION_CHANGED')
    controller=service.user_data_packages;outcome=controller.publications.get(command['request_id'])
    need(type(outcome) is dict and outcome.get('status')=='completed' and outcome.get('original_command_sha256')==digest(command)
         and outcome.get('result',{}).get('adoption_record_ref')==query['adoption_record_ref'],
         'RECORD_ADOPTION_ORIGINAL_SAVED_DECISION_REQUIRED')
    package={key:command['release_ref'][key] for key in ('producer_domain','package_id','package_version')}
    need(any(p==package for p,_ in controller.active_project_imports(assessment_scope['project_id'])),
         'RECORD_ADOPTION_TARGET_NOT_USED_BY_PROJECT')
    # The original library-read dispatcher owns this serial read's fresh entry
    # and exit admission. Do not enter its non-nestable window a second time.
    installed=getattr(service.pipeline_authority,'_installed_runtime',None)
    need(installed is None or getattr(installed,'_library_read_scope',None) is not None,
         'RECORD_ADOPTION_READBACK_REQUIRES_ORIGINAL_LIBRARY_SCOPE')
    current=resolve(service._shared_evidence_pool.material_provider(),command,catalogue)
    need(current==outcome['result']['record_version_adoption'],'RECORD_ADOPTION_CURRENT_SOURCE_DEPENDENCIES_CHANGED')
    return deepcopy(current)
