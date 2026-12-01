"""Exact accepted-installation policy provenance for publication reads only.

No filesystem lookup, Store access, old authority activation or execution port.
Every resource is supplied by the current qualified held-source reader.
"""
from copy import deepcopy
import hashlib
from .admission import need
from .installed_runtime_admission import document,exact_ref

ROOT_ISSUER={'owner':'structure_control_plane','role':'Root','thread_id':'01a1231f-0068-7a00-b17e-4a00e7dd78ff'}
ORDINARY_PUBLICATION_PAIRS = (('structure-qualified-installed-ordinary-runtime/1.0', 'structure-installed-ordinary-runtime-software-resources-return/1.0', {'owner': 'structure_control_plane', 'role': 'Root', 'thread_id': '01a1231f-0068-7a00-b17e-4a00e7dd78ff'}), ('structure-qualified-installed-ordinary-runtime/1.1', 'structure-installed-ordinary-runtime-software-resources-return/1.1', {'owner': 'structure_control_plane', 'role': 'Root', 'thread_id': '01a1c276-670d-78a1-a1cd-d2dbc5490221'}))
SCHEMA='mas-accepted-installation-role-publication-predecessor/1.0'
FIELDS={'schema_version','accepted_update_result_ref','accepted_installation_record_ref','installed_release_manifest_ref',
 'deployment_ref','lifecycle_profile_ref','initialization_ref','owner_genesis_ref','ordinary_policy',
 'ordinary_qualification_selection_ref','ordinary_qualification_ref','root_qualification_provenance_ref'}

def content_equal(a,b):return all(a.get(key)==b.get(key) for key in ('bytes','sha256'))

def validate_predecessor(*,resource,read,current_record,current_initialization,saved_policy_ref):
    """Validate a currently selected predecessor; return immutable provenance."""
    exact_ref(resource)
    def load(ref):
        exact_ref(ref);raw=read(ref)
        need(type(raw) is bytes and len(raw)==ref['bytes'] and hashlib.sha256(raw).hexdigest()==ref['sha256'],
             'CANONICAL_ROLE_RETAINED_RESOURCE_BYTES_CHANGED')
        return document(raw),raw
    predecessor,_=load(resource)
    need(type(predecessor) is dict and set(predecessor)==FIELDS and predecessor['schema_version']==SCHEMA,
         'CANONICAL_ROLE_ACCEPTED_PREDECESSOR_RESOURCE_REQUIRED')
    old_ref=predecessor['ordinary_policy']
    need(type(old_ref) is dict and set(old_ref)=={'original_ref','retained_ref'},'CANONICAL_ROLE_EXACT_OLD_POLICY_REFS_REQUIRED')
    exact_ref(old_ref['original_ref']);exact_ref(old_ref['retained_ref'])
    need(old_ref['original_ref']==saved_policy_ref and content_equal(old_ref['original_ref'],old_ref['retained_ref']),
         'CANONICAL_ROLE_SAVED_POLICY_NOT_ACCEPTED_PREDECESSOR')
    old_policy,_=load(old_ref['retained_ref'])
    need(old_policy.get('schema_version')=='mas-installed-original-owner-runtime-policy/1.0' and old_policy.get('owner')=='multi_agent_system'
         and old_policy.get('fixture_only') is False and old_policy.get('formal_search_enabled') is False
         and old_policy.get('LLM_execution') is False and 'read_assessment' in old_policy.get('ordinary_runtime_ports',[]),
         'CANONICAL_ROLE_OLD_QUALIFIED_READ_POLICY_REQUIRED')
    record,record_raw=load(predecessor['accepted_installation_record_ref'])
    wrapped,_=load(predecessor['accepted_update_result_ref']);accepted=wrapped.get('original_updater_result',{})
    transaction=accepted.get('installation_instance',{})
    need(wrapped.get('action')=='update' and accepted.get('status')=='COMMITTED_ORIGINAL_PORTABLE_UPDATE'
         and transaction.get('schema_version')=='mas-original-installer-instance-readback/1.0'
         and transaction.get('status')=='COMMITTED_WITH_ORIGINAL_INSTALLER_TRANSACTION'
         and all(transaction.get(key) is True for key in ('normal_close_returned','original_LifetimeLock_required',
             'original_instance_retained','release_member_closure_returned','record_readback_returned'))
         and record.get('schema_version') in ("mas-installation-instance/1.2", "mas-installation-instance/1.3") and transaction.get('record')==record
         and transaction.get('operation_id')==accepted.get('operation_id')==record.get('selected_by_operation_id')
         and accepted.get('installation_id')==record.get('installation_id')
         and accepted.get('source_origin')==record.get('source_origin')
         and transaction.get('record_pin')=={'bytes':len(record_raw),'sha256':hashlib.sha256(record_raw).hexdigest()},
         'CANONICAL_ROLE_ACCEPTED_ORIGINAL_INSTALLATION_TRANSACTION_REQUIRED')
    need(current_record.get('schema_version') in ("mas-installation-instance/1.2", "mas-installation-instance/1.3")
         and all(current_record.get(key)==record.get(key) for key in ('installation_id','created_utc','created_by_operation_id','deployment_root'))
         and all(current_record.get('root_layout',{}).get(key)==record.get('root_layout',{}).get(key)
                 for key in ('app_root','shared_data_root')),
         'CANONICAL_ROLE_PREDECESSOR_OTHER_INSTALLATION_OR_NATIVE_ROOT')
    initialization,_=load(predecessor['initialization_ref']);genesis,_=load(predecessor['owner_genesis_ref'])
    need(initialization==current_initialization and initialization.get('installation_id')==record['installation_id']
         and genesis.get('installation_id')==record['installation_id']
         and content_equal(initialization.get('runtime_genesis',{}).get('genesis_ref',{}),predecessor['owner_genesis_ref'])
         and genesis.get('schema_version')=='mas-runtime-lifecycle-genesis/1.0' and genesis.get('runtime_started_by_genesis') is False,
         'CANONICAL_ROLE_INITIALIZATION_OR_GENESIS_LINEAGE_CHANGED')
    before=accepted.get('metadata_before',{}).values()
    need(any(content_equal(row.get('pin',{}),predecessor['initialization_ref']) for row in before if type(row) is dict)
         and any(content_equal(row.get('pin',{}),predecessor['owner_genesis_ref']) for row in before if type(row) is dict),
         'CANONICAL_ROLE_ACCEPTED_BASE_INITIALIZATION_JOIN_REQUIRED')
    manifest,_=load(predecessor['installed_release_manifest_ref']);configuration=record['configuration_refs']
    need(manifest.get('schema_version')=='mas-release-artifact/1.0' and manifest.get('source_origin')==record['source_origin']
         and manifest.get('artifact_id')==record['release_artifact']['artifact_id']
         and content_equal(record['release_artifact']['manifest'],predecessor['installed_release_manifest_ref'])
         and configuration.get('runtime_profile')==old_ref['original_ref'],
         'CANONICAL_ROLE_ACCEPTED_BASE_SOFTWARE_MANIFEST_JOIN_REQUIRED')
    members=manifest.get('members');need(type(members) is list and len({row.get('relative_path') for row in members})==len(members),
        'CANONICAL_ROLE_EXACT_BASE_MEMBER_VECTOR_REQUIRED')
    by_path={row['relative_path']:row for row in members}
    def member(ref):
        return content_equal(by_path.get(ref['relative_path'],{}),ref)
    need(member(old_ref['original_ref']),'CANONICAL_ROLE_OLD_POLICY_NOT_IN_ACCEPTED_MANIFEST')
    deployment,_=load(predecessor['deployment_ref']);lifecycle,_=load(predecessor['lifecycle_profile_ref'])
    need(content_equal(configuration['deployment'],predecessor['deployment_ref'])
         and content_equal(configuration['lifecycle_profile'],predecessor['lifecycle_profile_ref'])
         and member(configuration['deployment']) and member(configuration['lifecycle_profile'])
         and deployment.get('owner_cold_start_binding',{}).get('ordinary_runtime_profile_ref')==old_ref['original_ref']
         and deployment.get('owner_cold_start_binding',{}).get('lifecycle_profile_ref')==configuration['lifecycle_profile']
         and old_policy.get('lifecycle_profile_ref')==configuration['lifecycle_profile']
         and lifecycle.get('schema_version')=='mas-qualified-installation-lifecycle/1.0'
         and lifecycle.get('decision')=='accepted_parameterized_original_installation_lifecycle'
         and lifecycle.get('fixture_only') is False,
         'CANONICAL_ROLE_OLD_CONFIGURATION_LINEAGE_CHANGED')
    selection,_=load(predecessor['ordinary_qualification_selection_ref']);qualification,qraw=load(predecessor['ordinary_qualification_ref'])
    provenance,_=load(predecessor['root_qualification_provenance_ref']);root=selection.get('root_source',{})
    qref=selection.get('runtime_qualification_ref',{})
    issuer=next((owner for qschema,rschema,owner in ORDINARY_PUBLICATION_PAIRS
                 if qualification.get('schema_version')==qschema and provenance.get('schema_version')==rschema),None)
    need(content_equal(configuration['runtime_qualification'],predecessor['ordinary_qualification_selection_ref'])
         and member(configuration['runtime_qualification']) and content_equal(qref,predecessor['ordinary_qualification_ref'])
         and any(row.get('logical_relative_path')==qref.get('relative_path') and content_equal(row,qref) for row in members)
         and issuer is not None
         and qualification.get('issuer')==issuer and qualification.get('owner')=='multi_agent_system'
         and qualification.get('fixture_only') is False and qualification.get('production_solver_authorized') is False
         and qualification.get('decision')=='qualified_exact_parameterized_original_ordinary_runtime'
         and qualification.get('scientific_admission')=='original_independent_scientific_and_candidate_gates'
         and qualification.get('policy_ref')==old_ref['original_ref']
         and qualification.get('qualified_code_refs')==old_policy.get('qualified_code_refs')
         and qualification.get('ordinary_runtime_ports')==old_policy.get('ordinary_runtime_ports')
         and all(member(ref) for ref in old_policy['qualified_code_refs']),
         'CANONICAL_ROLE_OLD_ROOT_CODE_AND_READ_QUALIFICATION_REQUIRED')
    blob=hashlib.sha1(b'blob '+str(len(qraw)).encode()+b'\0'+qraw).hexdigest()
    proof=[row for row in root.get('members',[]) if content_equal(row,predecessor['ordinary_qualification_ref'])
           and row.get('installed_relative_to_workspace')==qref.get('relative_path') and row.get('git_blob')==blob]
    need(len(proof)==1 and type(root.get('commit')) is str and len(root['commit'])==40
         and type(root.get('tree')) is str and len(root['tree'])==40
         and issuer is not None
         and provenance.get('issuer')==issuer
         and provenance.get('status')=='ACTUAL_SOFTWARE_QUALIFICATION_AND_JSON_FIELDS_READY_FOR_ORIGINAL_INSTALLER_COMPOSITION'
         and provenance.get('actual_qualification_root_source')==root
         and content_equal(provenance.get('qualification_ref',{}),predecessor['ordinary_qualification_ref'])
         and content_equal(provenance.get('selection_ref',{}),predecessor['ordinary_qualification_selection_ref']),
         'CANONICAL_ROLE_OLD_ROOT_SOURCE_MEMBER_PROVENANCE_REQUIRED')
    return {'policy_ref':deepcopy(old_ref['original_ref']),'catalogue_ref':deepcopy(old_policy['catalogue_ref'])}


def publication_bindings(*,saved_owner,saved_command,current_command,predecessor):
    owner_keys={'schema_version','owner_scope','pipeline_policy_ref'}
    need(type(current_command) is dict and set(current_command)==owner_keys|{'freeze_ref'}
         and current_command.get('schema_version')=='mas-canonical-agent-owner-binding/1.0'
         and current_command.get('pipeline_policy_ref')!=predecessor['policy_ref']
         and type(saved_owner) is dict and set(saved_owner)==owner_keys
         and saved_owner['schema_version']=='mas-canonical-agent-owner-binding/1.0'
         and type(saved_command) is dict and set(saved_command)==owner_keys|{'freeze_ref'}
         and {key:saved_command[key] for key in owner_keys}==saved_owner
         and saved_owner['owner_scope']==current_command['owner_scope']
         and saved_owner['pipeline_policy_ref']==predecessor['policy_ref']
         and saved_command['freeze_ref']==current_command['freeze_ref']
         and saved_owner['owner_scope']['catalogue_ref']==predecessor['catalogue_ref'],
         'CANONICAL_ROLE_EXACT_HISTORICAL_OWNER_COMMAND_REQUIRED')
    return {'owner_binding':deepcopy(saved_owner),'command_binding':deepcopy(saved_command)}
