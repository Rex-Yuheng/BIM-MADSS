"""Exact normal3 batch/representation joins. This module grants no NR or Source authority."""
from .batch_contract import canonical,document,need,sha
ROOT_ISSUER={'role':'structure_control','thread_id':'01a1231f-0068-7a00-b17e-4a00e7dd78ff'}
RECEIVING='structure-exact-issued-static-material-source-receiving-qualification/1.1'
DECISION='accepted_exact_static_material_source_batch_for_original_receiver_only'
COVERAGE=('covered_field_ids','covered_profile_ids','covered_use_ids')

def key(identity,ref):return canonical({'material_identity':identity,'record_ref':ref})
def scope_member(member):
    scope=member['exact_reviewed_static_scope']
    return dict(material_identity=member['material_identity'],record_ref=scope['record_ref'],data_sha256=scope['data_sha256'],scope_sha256=scope['scope_sha256'])
def _unique(rows,select,reason):
    result={}
    for row in rows:
        selected=select(row);need(selected not in result,reason);result[selected]=row
    return result

def verify_current_batch(received,*,envelope,roles,owner_raw,origin,selected,source_state_id):
    need(received.get('schema_version')==RECEIVING and received.get('decision')==DECISION
         and received.get('issuer')==ROOT_ISSUER and received.get('source_state_id')==source_state_id,
         'NORMAL3_ROOT_BATCH_RECEIVING_REQUIRED')
    members=received['members'];need(type(members) is list and bool(members),'NORMAL3_COMPLETE_RECEIVING_MEMBERS_REQUIRED')
    current=[m for m in members if 'original_issued_subject' not in m]
    chosen=_unique(selected,lambda m:canonical(m['material_identity']),'NORMAL3_DUPLICATE_SELECTED_IDENTITY')
    whole=_unique(members,lambda m:canonical(m['material_identity']),'NORMAL3_DUPLICATE_RECEIVING_IDENTITY')
    need(set(chosen)==set(whole),'NORMAL3_COMPLETE_SELECTED_RECEIVING_SET_CHANGED')
    need(envelope.get('schema_version')=='col-material-normal-source-envelope/1.1' and roles.get('schema_version')=='col-material-normal-source-roles/1.1',
         'NORMAL3_SOURCE_ENVELOPE_ROLES_FAMILY_REQUIRED')
    need(envelope['Source_identity']=={k:received['source_package'][k] for k in ('id','version')}, 'NORMAL3_SOURCE_IDENTITY_CHANGED')
    issuer=envelope['issuer']
    need(issuer.get('owner_domain')=='construction_options_library' and issuer.get('control_thread_id')==origin['original_owner_task_id']
         and issuer.get('writer_task_id')==origin['original_writer_task_id'],'NORMAL3_ORIGINAL_SOURCE_ISSUER_CHANGED')
    need(origin.get('schema_version')=='col-original-owner-reviewed-source-fact/1.1','NORMAL3_ORIGINAL_OWNER_FACT_REQUIRED')
    scopes=origin['accepted_static_scope']['members']
    need([m['material_identity'] for m in scopes]==origin['material_identities'],'NORMAL3_ORIGIN_COMPLETE_IDENTITIES_CHANGED')
    subjects=envelope['subjects'];role_rows=roles['members']
    need([m['subject'] for m in role_rows]==subjects==[m['subject'] for m in current], 'NORMAL3_COMPLETE_SOURCE_SUBJECT_ROLES_CHANGED')
    expected_current=[scope_member(m) for m in current]
    origins=_unique(scopes,lambda m:key(m['material_identity'],m['record_ref']),'NORMAL3_DUPLICATE_ORIGIN_MEMBER')
    owner=document(owner_raw)
    need(set(owner)=={'schema_version','accepted','status','acceptance_id','package_ref','coverage_map_ref','members'}
         and owner.get('schema_version')=='col-owner-mechanical-equivalence-acceptance/1.1'
         and owner.get('accepted') is True and owner.get('status')=='accepted','NORMAL3_WHOLE_OWNER_ACCEPTANCE_REQUIRED')
    need(owner['members']==[scope_member(m) for m in members], 'NORMAL3_COMPLETE_OWNER_MEMBERS_CHANGED')
    need(origin['actual_owner_mechanical_acceptance_ref']['sha256']==sha(owner_raw)
         and origin['actual_owner_mechanical_acceptance_ref']['bytes']==len(owner_raw),'NORMAL3_ORIGIN_OWNER_BYTES_CHANGED')
    need(all(owner['package_ref'][k]==received['material_package_ref'][k] for k in ('bytes','sha256')),'NORMAL3_RECEIVING_PACKAGE_BYTES_CHANGED')
    need(all(envelope['role_inventory_ref'][k]==received['Source_roles_ref'][k] for k in ('bytes','sha256')),'NORMAL3_SOURCE_ROLE_BYTES_CHANGED')
    need(envelope['current_owner_acceptance']['acceptance_id']==owner['acceptance_id']
         and envelope['current_owner_acceptance']['sha256']==sha(owner_raw),'NORMAL3_SOURCE_OWNER_BYTES_CHANGED')
    need(set(origins)=={key(m['material_identity'],m['record_ref']) for m in owner['members']},'NORMAL3_COMPLETE_ORIGIN_SCOPE_CHANGED')
    for member,subject,role in zip(current,subjects,role_rows):
        scope=member['exact_reviewed_static_scope'];identity=member['material_identity'];ref=scope['record_ref']
        original=origins[key(identity,ref)]
        need(subject['material_identity']==identity and subject['record_ref']==ref and subject['data_sha256']==scope['data_sha256']
             and subject['scope_canonical_sha256']==scope['scope_sha256'],'NORMAL3_FULL_SOURCE_SUBJECT_SCOPE_CHANGED')
        need(all(original[k]==v for k,v in scope_member(member).items()),'NORMAL3_ORIGIN_CURRENT_SCOPE_CHANGED')
        for name,role_name in zip(COVERAGE,('fields','profile_ids','Use_ids')):
            values=scope[name]
            role_values=[f['field_id'] for f in role[role_name]] if role_name=='fields' else role[role_name]
            need(original[name]==values==role_values,'NORMAL3_PROFILE_USE_FIELD_COVERAGE_CHANGED')
    return {key(m['material_identity'],m['exact_reviewed_static_scope']['record_ref']):owner_raw for m in members}

def verify_legacy_representation(member,*,read,envelope=None,nr=None):
    required=('original_issued_subject','current_representation_subject','original_receiving_qualification_ref','representation_equivalence_ref')
    need(all(k in member for k in required),'NORMAL3_EXPLICIT_ORIGINAL_REPRESENTATION_BRIDGE_REQUIRED')
    original=document(read(member['original_receiving_qualification_ref']))
    need(original.get('issuer')==ROOT_ISSUER and original.get('decision')=='accepted_exact_static_material_source_subject_for_original_receiver_only',
         'NORMAL3_GENUINE_ORIGINAL_RECEIVING_QUALIFICATION_REQUIRED')
    if envelope is None:envelope=document(read(original['Source_envelope_ref']))
    if nr is None:nr=document(read(original['owner_acceptance_NR_ref']))
    old=member['original_issued_subject'];scope=original['exact_reviewed_static_scope'];status=nr['source_owner_acceptance']
    need(envelope['subject']==old and scope['record_ref']==old['record_ref'] and scope['data_sha256']==old['data_sha256']
         and scope['content_set_digest']==old['content_set_digest'],'NORMAL3_ORIGINAL_ISSUED_SCOPE_CHANGED')
    need(status['decision']=='accepted_not_revoked' and status['Source_identity']==envelope['Source_identity']=={k:original['source_package'][k] for k in ('id','version')}
         and all(status['actual_original_review_scope'][k]==scope[k] for k in ('record_ref','data_sha256','content_set_digest',*COVERAGE)),
         'NORMAL3_ORIGINAL_SOURCE_NR_OR_SCOPE_CHANGED')
    current=member['current_representation_subject'];new=member['exact_reviewed_static_scope']
    need(current['material_identity']==member['material_identity'] and current['record_ref']==new['record_ref']
         and current['data_sha256']==new['data_sha256'] and current['scope_canonical_sha256']==new['scope_sha256'],
         'NORMAL3_CURRENT_REPRESENTATION_SCOPE_CHANGED')
    equivalence=document(read(member['representation_equivalence_ref']))
    if equivalence.get('schema_version')=='col-existing-issued-source-current-representation-exact-owner-equivalence/1.0':
        from .standalone_material_codec_r7 import pointer
        row=pointer(equivalence,member['representation_equivalence_member_pointer'])
        need(equivalence.get('accepted') is True and equivalence.get('representation_only') is True
             and equivalence.get('status')=='accepted_exact_original_issued_subject_to_current_representation_static_scope'
             and equivalence.get('owner_task_id')==nr['issuer']['thread_id']
             and row['material_identity']==member['material_identity'] and row['original_issued_Source']==member['source_package']
             and same_content(row['original_receiving_qualification_ref'],member['original_receiving_qualification_ref'])
             and same_content(row['original_COL_NR_ref'],member['owner_acceptance_NR_ref'])
             and row['current_data_sha256']==new['data_sha256'] and row['current_scope_sha256']==new['scope_sha256']
             and row['profile_ids']==new['covered_profile_ids'] and row['Use_ids']==new['covered_use_ids']
             and [f['field_id'] for f in row['fields']]==new['covered_field_ids'],
             'NORMAL3_GENUINE_CURRENT_REPRESENTATION_EQUIVALENCE_REQUIRED')
    else:
        need(equivalence.get('schema_version')=='col-owner-mechanical-equivalence-acceptance/1.1'
             and equivalence.get('accepted') is True and equivalence.get('status')=='accepted'
             and scope_member(member) in equivalence['members'],'NORMAL3_GENUINE_CURRENT_REPRESENTATION_EQUIVALENCE_REQUIRED')
    return current


def same_content(a,b):return all(a[k]==b[k] for k in ('bytes','sha256'))


def verify_multi_source_batch(received,*,owner_raw,selected,source_state_id,read):
    """Consume the qualified shared receipt without rebinding its original Sources.

    Historical provenance within an issued NR is retained, not recursively
    requalified. The independently selected Root receipt owns that closure.
    """
    from .standalone_material_codec_r7 import pointer
    documents={}
    def selected_document(ref):
        selected=canonical(ref)
        if selected not in documents:documents[selected]=document(read(ref))
        return documents[selected]
    need(received.get('schema_version')==RECEIVING and received.get('decision')==DECISION
         and received.get('issuer')==ROOT_ISSUER and received.get('source_state_id')==source_state_id,
         'NORMAL3_ROOT_BATCH_RECEIVING_REQUIRED')
    members=received['members']
    whole=_unique(members,lambda m:canonical(m['material_identity']),'NORMAL3_DUPLICATE_RECEIVING_IDENTITY')
    chosen=_unique(selected,lambda m:canonical(m['material_identity']),'NORMAL3_DUPLICATE_SELECTED_IDENTITY')
    need(bool(whole) and set(chosen)==set(whole),'NORMAL3_COMPLETE_SELECTED_RECEIVING_SET_CHANGED')
    owner=document(owner_raw)
    need(set(owner)=={'schema_version','accepted','status','acceptance_id','package_ref','coverage_map_ref','members'}
         and owner.get('schema_version')=='col-owner-mechanical-equivalence-acceptance/1.1'
         and owner.get('accepted') is True and owner.get('status')=='accepted'
         and owner['members']==[scope_member(m) for m in members]
         and same_content(owner['package_ref'],received['material_package_ref']), 'NORMAL3_COMPLETE_OWNER_MEMBERS_CHANGED')
    evidence=_unique(received['source_evidence'],lambda e:canonical(e['source_package']),'NORMAL3_DUPLICATE_SOURCE_EVIDENCE')
    need(set(evidence)=={canonical(p) for p in received['source_packages']}
         =={canonical(m['source_package']) for m in members},'NORMAL3_COMPLETE_SOURCE_DOMAINS_CHANGED')
    bridges={}
    for package,e in evidence.items():
        group=[m for m in members if canonical(m['source_package'])==package]
        envelope=selected_document(e['Source_envelope_ref']);nr=selected_document(e['owner_acceptance_NR_ref'])
        status=nr['source_owner_acceptance'];old=envelope.get('schema_version')=='col-material-normal-source-envelope/1.0'
        need(envelope.get('schema_version') in ('col-material-normal-source-envelope/1.0','col-material-normal-source-envelope/1.1')
             and nr.get('schema_version')=='col-material5-postissue-original-owner-source-acceptance-nonrevocation/'+('1.0' if old else '1.1'),
             'NORMAL3_ISSUED_SOURCE_NR_FAMILY_CHANGED')
        need(status['decision']=='accepted_not_revoked'
             and status['Source_identity']==envelope['Source_identity']=={k:e['source_package'][k] for k in ('id','version')}
             and status['operation_id']==envelope['operation_id'] and status['input_binding_sha256']==envelope['input_binding_sha256']
             and same_content(status['actual_Source_envelope_ref'],e['Source_envelope_ref'])
             and same_content(status['actual_Source_roles_ref'],envelope['role_inventory_ref']), 'NORMAL3_MEMBER_SOURCE_NR_CHANGED')
        subjects=[envelope['subject']] if old else envelope['subjects']
        need(subjects==[m['original_issued_subject'] for m in group]
             and all(m['subject']==m['original_issued_subject'] and same_content(m['owner_acceptance_NR_ref'],e['owner_acceptance_NR_ref']) for m in group),
             'NORMAL3_COMPLETE_ORIGINAL_SOURCE_MEMBERS_CHANGED')
        for member in group:
            current=member['current_representation_subject'];scope=member['exact_reviewed_static_scope']
            need(current['material_identity']==member['material_identity'] and current['record_ref']==scope['record_ref']
                 and current['data_sha256']==scope['data_sha256'] and current['scope_canonical_sha256']==scope['scope_sha256'],
                 'NORMAL3_CURRENT_REPRESENTATION_SCOPE_CHANGED')
            if old:
                original=selected_document(member['original_receiving_qualification_ref'])
                need(same_content(original['Source_envelope_ref'],e['Source_envelope_ref'])
                     and same_content(original['owner_acceptance_NR_ref'],e['owner_acceptance_NR_ref']), 'NORMAL3_ORIGINAL_SOURCE_SELECTION_CHANGED')
                verify_legacy_representation(member,read=read,envelope=envelope,nr=nr)
            else:
                need(nr['issuer']==envelope['issuer'] and nr['issuer']['owner_domain']=='construction_options_library',
                     'NORMAL3_NR_ORIGINAL_ISSUER_CHANGED')
                original=member['original_issued_subject'];value_ref=member['original_issued_roles_ValueRef']
                need(same_content(value_ref['FileRef'],status['actual_Source_roles_ref']),'NORMAL3_ORIGINAL_ROLES_BYTES_CHANGED')
                role=pointer(selected_document(value_ref['FileRef']),value_ref['json_pointer'])
                need(role['subject']==original,'NORMAL3_ORIGINAL_ROLE_SUBJECT_CHANGED')
                original_scope=dict(material_identity=member['material_identity'],record_ref=original['record_ref'],data_sha256=original['data_sha256'],
                    scope_canonical_sha256=original['scope_canonical_sha256'],covered_field_ids=[f['field_id'] for f in role['fields']],
                    covered_profile_ids=role['profile_ids'],covered_use_ids=role['Use_ids'])
                need(original_scope in status['actual_original_review_scope']['members'],'NORMAL3_ORIGINAL_NR_SCOPE_CHANGED')
                equivalence=selected_document(member['representation_equivalence_ref'])
                need(same_content(member['representation_equivalence_ref'],received['owner_mechanical_acceptance_ref'])
                     and pointer(equivalence,member['representation_equivalence_member_pointer'])==scope_member(member),
                     'NORMAL3_EXACT_OWNER_REPRESENTATION_MEMBER_CHANGED')
            bridges[canonical(current['record_ref'])]=member
    return {key(m['material_identity'],m['exact_reviewed_static_scope']['record_ref']):owner_raw for m in members},bridges


def verify_postissue_nr(received,*,envelope,origin,nr,current_status):
    """Actual COL1.1 names, with currentness owned by original Root authority replay."""
    need(set(nr)=={'schema_version','organized_at_utc','status','issuer','source_owner_acceptance','independent_integrity_ref',
        'original_Owner_fact_ref','current_Owner_status_ref','Root_qualification_ref','limits','effects'}
        and nr['schema_version']=='col-material5-postissue-original-owner-source-acceptance-nonrevocation/1.1',
        'NORMAL3_ACTUAL_POSTISSUE_NR_FAMILY_REQUIRED')
    status=nr['source_owner_acceptance']
    need(nr['issuer']==envelope['issuer'] and nr['issuer']['owner_domain']=='construction_options_library'
        and nr['issuer']['control_thread_id']==origin['original_owner_task_id']
        and nr['issuer']['writer_task_id']==origin['original_writer_task_id'],'NORMAL3_NR_ORIGINAL_ISSUER_CHANGED')
    need(status['decision']=='accepted_not_revoked' and status['Source_identity']==envelope['Source_identity']=={k:received['source_package'][k] for k in ('id','version')}
        and status['operation_id']==envelope['operation_id'] and status['input_binding_sha256']==envelope['input_binding_sha256'],
        'NORMAL3_NR_SOURCE_OPERATION_BINDING_CHANGED')
    expected=[]
    for member in received['members']:
        if 'original_issued_subject' in member:continue
        scope=member['exact_reviewed_static_scope']
        expected.append(dict(material_identity=member['material_identity'],record_ref=scope['record_ref'],data_sha256=scope['data_sha256'],
            scope_canonical_sha256=scope['scope_sha256'],**{name:scope[name] for name in COVERAGE}))
    need(status['actual_original_review_scope']=={'members':expected}
        and status['material_identities']==[m['material_identity'] for m in expected],'NORMAL3_NR_COMPLETE_SCOPE_CHANGED')
    def content_equal(a,b):return all(a[k]==b[k] for k in ('bytes','sha256'))
    need(content_equal(status['actual_Source_envelope_ref'],received['Source_envelope_ref'])
        and content_equal(status['actual_Source_roles_ref'],received['Source_roles_ref'])
        and content_equal(nr['original_Owner_fact_ref'],received['owner_origin_ref'])
        and content_equal(nr['independent_integrity_ref'],received['independent_integrity_ref'])
        and content_equal(nr['Root_qualification_ref'],received['Root_execution_qualification_ref']),
        'NORMAL3_NR_SELECTED_SOURCE_OR_ORIGIN_REF_CHANGED')
    need(current_status['schema_version']=='col-original-owner-reviewed-scope-current-status/1.1'
        and current_status['owner_task_id']==origin['original_owner_task_id']
        and current_status['review_scope_state']=='accepted_not_revoked' and current_status['source_postissue_status']=='accepted_not_revoked'
        and current_status['actual_Source_issued'] is True and current_status['execution_state']=='qualified'
        and current_status['actual_issuer_operation_state']=='complete_custody_recorded_spent_no_replay',
        'NORMAL3_CURRENT_ORIGINAL_OWNER_POSTISSUE_STATUS_REQUIRED')
    need(current_status['source_identity']==status['Source_identity'] and current_status['source_operation_id']==status['operation_id']
        and current_status['source_input_binding_sha256']==status['input_binding_sha256']
        and current_status['source_status_scope_members']==expected and current_status['material_identities']==status['material_identities'],
        'NORMAL3_CURRENT_OWNER_SOURCE_SCOPE_CHANGED')
    for nr_name,current_name in (('actual_Source_envelope_ref','actual_source_envelope_ref'),('actual_Source_roles_ref','actual_source_roles_ref'),
        ('actual_claim_ref','actual_source_claim_ref'),('actual_commit_ref','actual_source_commit_ref'),('actual_custody_ref','actual_source_custody_ref')):
        need(status[nr_name]==current_status[current_name],'NORMAL3_CURRENT_OWNER_NATIVE_OR_SOURCE_REF_CHANGED')
    need(nr['original_Owner_fact_ref']==current_status['current_owner_review_fact_ref']
        and nr['independent_integrity_ref']==current_status['actual_source_integrity_ref']
        and nr['Root_qualification_ref']==current_status['actual_execution_qualification_ref']
        and origin['current_canonical_owner_adoption_ref']==current_status['current_local_owner_adoption_ref'],
        'NORMAL3_CURRENT_OWNER_ORIGINAL_CONTROL_REF_CHANGED')
    native=received['native_refs'];native=list(native.values()) if type(native) is dict else native
    need(type(native) is list and all(any(content_equal(status[name],ref) for ref in native) for name in
        ('actual_claim_ref','actual_commit_ref','actual_custody_ref')),'NORMAL3_RECEIVING_NATIVE_CUSTODY_CHANGED')
