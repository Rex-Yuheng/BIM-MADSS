"""Declared portable prototype inputs; integrity never claims independent review."""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from .batch_contract import PreparedPackage,PreparedRecord,canonical,document,need,sha
from .normal3_codec_r1 import decode_user_files
from .normal3_material_package_r1 import _validate_use_profile_pointers
from .normal3_index_r1 import build_index

MANIFEST='mas-evidence-batch/1.2'
RECORDS='mas-evidence-batch-records/1.4'
REVIEWS='mas-evidence-batch-reviews/1.2'
PRODUCER='user_provided'
RULE='mas-user-material-normalized-record/1.0'
VALIDATION_RULE='mas-user-material-input-validation/1.1'
SUPPORTED_VALIDATION_RULES=(VALIDATION_RULE,RULE)
MATURITY={'evidence_maturity':'user_provided','formal_review_status':'not_independently_verified'}


def selected_validation_rule(pool, ref, *, expected_validation_ref=None):
    """Current reads require the current rule; exact historical pins remain auditable."""
    identity,_=pool._record(ref)
    rows=pool.db.execute('SELECT v.rule_version,v.validation_sha,length(b.raw) FROM static_validations v '
        'JOIN blobs b ON b.sha256=v.validation_sha WHERE v.identity=? AND v.content_sha=? '
        'AND v.rule_version IN (?,?)', (identity,ref['sha256'],*SUPPORTED_VALIDATION_RULES)).fetchall()
    available={rule:{'sha256':digest,'bytes':size} for rule,digest,size in rows}
    rules=(VALIDATION_RULE,) if expected_validation_ref is None else SUPPORTED_VALIDATION_RULES
    for rule in rules:
        if rule in available and (expected_validation_ref is None or available[rule]==expected_validation_ref):
            return rule
    raise ValueError('USER_MATERIAL_CURRENT_VALIDATION_REQUIRED' if expected_validation_ref is None
                     else 'USER_MATERIAL_SELECTED_VALIDATION_NOT_FOUND')


class UserMaterialValidationError(ValueError):
    def __init__(self,code,*,record_index=None,record_ref=None,json_pointer=None):
        super().__init__(code)
        self.validation_findings=[dict(code=code,record_index=record_index,record_ref=deepcopy(record_ref),
            json_pointer=json_pointer,message=code.replace('_',' ').capitalize()+'.')]


def _declared_values(value,files,*,record_index,record_ref,path):
    def require(ok,code,where):
        if not ok:raise UserMaterialValidationError(code,record_index=record_index,record_ref=record_ref,json_pointer=where)
    if type(value) is list:
        for index,item in enumerate(value):_declared_values(item,files,record_index=record_index,record_ref=record_ref,path=path+'/'+str(index))
    elif type(value) is dict:
        if 'unit' in value and value['unit'] is not None:
            require(type(value['unit']) is str and bool(value['unit'].strip()),'USER_MATERIAL_DECLARED_UNIT_REQUIRED',path+'/unit')
        if 'value_lexeme' in value and value['value_lexeme'] is not None:
            try:valid=type(value['value_lexeme']) is str and Decimal(value['value_lexeme']).is_finite()
            except InvalidOperation:valid=False
            require(valid,'USER_MATERIAL_FINITE_DECLARED_LEXEME_REQUIRED',path+'/value_lexeme')
        if 'attachment_ref' in value:
            ref=value['attachment_ref'];require(type(ref) is dict and set(ref)=={'bytes','sha256'},'USER_MATERIAL_EXACT_ATTACHMENT_REF_REQUIRED',path+'/attachment_ref')
            raw=files.get('attachments/'+ref['sha256'])
            require(type(raw) is bytes and type(ref['bytes']) is int and len(raw)==ref['bytes'] and sha(raw)==ref['sha256'],
                'USER_MATERIAL_REFERENCED_ATTACHMENT_MISSING_OR_CHANGED',path+'/attachment_ref')
        for key,item in value.items():_declared_values(item,files,record_index=record_index,record_ref=record_ref,
            path=path+'/'+key.replace('~','~0').replace('/','~1'))


class UserMaterialInput:
    """One ordinary validator, not a per-release Source authority or review token."""
    manifest_schema=MANIFEST
    validation_rule=VALIDATION_RULE
    def __init__(self,*,catalogue,replay_current):
        from unified_assessment_r1.catalogue.canonical_identity import validate_catalogue
        validate_catalogue(catalogue);need(callable(replay_current),'USER_MATERIAL_ORIGINAL_OWNER_REPLAY_REQUIRED')
        self.catalogue=deepcopy(catalogue);self.replay_current=replay_current

    def prepare(self,raw,*,files,documents):
        try:return self._prepare(raw,files=files,documents=documents)
        except UserMaterialValidationError:raise
        except (ValueError,KeyError,TypeError,IndexError) as error:
            code=str(error) if isinstance(error,ValueError) else 'USER_MATERIAL_NORMALIZED_STRUCTURE_REQUIRED'
            raise UserMaterialValidationError(code,json_pointer='/') from error

    def _prepare(self,raw,*,files,documents):
        from unified_assessment_r1.typed_source_inputs import material_capabilities
        self.replay_current();manifest,records,reviews=documents
        decode_user_files(files,documents=documents);_validate_use_profile_pointers(records)
        reports=[]
        for index,(row,review,selected) in enumerate(zip(records['records'],reviews['reviews'],manifest['records'])):
            need(set(row)=={'record_id','permanent_id','record_version','source_schema_version','category','data',
                 'source_refs','review_refs','limits','known_missing'} and row['source_schema_version']==RULE
                 and row['category']=='common_fact','USER_MATERIAL_NORMALIZED_RECORD_REQUIRED')
            need(all(type(row[key]) is list for key in ('source_refs','review_refs','limits','known_missing'))
                 and bool(row['source_refs']),'USER_MATERIAL_PROVENANCE_AND_LIMITS_REQUIRED')
            need(set(review)=={'material_identity','record_ref','data_sha256','scope','claimed_reviews'}
                 and type(review['claimed_reviews']) is list,'USER_MATERIAL_DECLARATION_NOT_VERIFIED_REVIEW_REQUIRED')
            _declared_values(row,files,record_index=index,record_ref=selected['record_ref'],path='/records/'+str(index))
            from unified_assessment_r1.typed_source_inputs import source_scope_disclosure, typed_terminal_offer
            env = row['data'].get('profile', {}).get('ENV_candidate') or {}
            typed_terminal_offer(env)
            source_scope_disclosure(env.get('applicability'))
            for dataset in (env.get('datasets', env.get('component_references')) or []):
                if type(dataset) is dict:
                    source_scope_disclosure(dataset.get('applicability'))
            facts = row['data'].get('profile', {}).get('physical', {}).get('qualified_facts')
            if facts is not None:
                from unified_assessment_r1.qualified_facts import validate_material_facts
                validate_material_facts(facts)
            cost = row['data'].get('profile', {}).get('complete_installed_service') or {}
            if 'structured_service_scope' in cost:
                from unified_assessment_r1.qualified_facts import validate_installed_scope
                validate_installed_scope(cost['structured_service_scope'])
            for use in row['data'].get('Uses', []):
                for container in ('source_use_conditions', 'service_life'):
                    value = use.get(container)
                    if type(value) is dict:
                        source_scope_disclosure(value.get('source_scope'))
                if 'applicability_rules' in use:
                    from unified_assessment_r1.qualified_facts import validate_material_use_rules
                    validate_material_use_rules(use['applicability_rules'])
                if 'service_life_selection' in use:
                    from unified_assessment_r1.qualified_facts import validate_service_life_selection
                    validate_service_life_selection(use['service_life_selection'])
            _declared_values(review['claimed_reviews'],files,record_index=index,record_ref=selected['record_ref'],path='/reviews/'+str(index)+'/claimed_reviews')
            reports.append(canonical(dict(rule_version=VALIDATION_RULE,status='incomplete' if row['known_missing'] else 'valid',
                known_missing=row['known_missing'],limits=[{**MATURITY,'source_refs':row['source_refs'],
                    'claimed_reviews':review['claimed_reviews'],'declared_limits':row['limits'],
                    'declaration_scope_sha256':sha(canonical(review['scope'])),
                    'source_input_capabilities':material_capabilities(row['data'],self.catalogue,material_identity=review['material_identity']),
                    'structural_validation_only':True,'formal_scientific_admission_created':False}])))
        prepared=tuple(PreparedRecord(identity=canonical(dict(mode_id='material_mode',**{k:v for k,v in selected['record_ref'].items() if k!='sha256'})),
            raw=canonical(row),members=(),format=MANIFEST,validation_raw=report)
            for row,selected,report in zip(records['records'],manifest['records'],reports))
        missing=[dict(record_ref=selected['record_ref'],known_missing=row['known_missing'])
            for row,selected in zip(records['records'],manifest['records']) if row['known_missing']]
        package=PreparedPackage(identity=canonical(dict(mode_id='material_mode',**{k:manifest[k] for k in ('producer_domain','package_id','package_version')})),
            raw=raw,manifest_raw=files['manifest.json'],reviews_raw=files['reviews.json'],
            members=tuple((canonical(member),files[member['path']]) for member in manifest['members']),records=prepared,
            validation_raw=canonical(dict(rule_version=VALIDATION_RULE,status='incomplete' if missing else 'valid',known_missing=missing,
                limits=[{**MATURITY,'structural_validation_only':True,'formal_scientific_admission_created':False}])),
            external_refs=(),index_rows=tuple(canonical({**document(row),**MATURITY})
                for row in build_index(records['records'],reviews['reviews'],self.catalogue,user_declared=True)))
        self.replay_current();return package


def bind_user_material_input(*,catalogue,replay_current):
    return UserMaterialInput(catalogue=catalogue,replay_current=replay_current)


def validate_user_package(raw,*,catalogue):
    """Public pure validator/normalizer; no Owner, Store, file or network effects."""
    from .batch_contract import parse_batch
    return parse_batch(raw,mode_id='material_mode',validate_static=None,
        user_material=bind_user_material_input(catalogue=catalogue,replay_current=lambda:None))


def read_user_field(wrapper_ref,*,source_profile_id,use_identity,field_pointer,load_record):
    row,loaded=_load_user_record(wrapper_ref,load_record)
    return _read_user_loaded(row,loaded,wrapper_ref,source_profile_id,use_identity,field_pointer)


def read_user_fields(wrapper_ref,*,requests,load_record):
    """One record verification, independent field outputs, no cross-call cache."""
    row,loaded=_load_user_record(wrapper_ref,load_record)
    return [deepcopy(_read_user_loaded(row,loaded,wrapper_ref,**request)) for request in requests]


def _load_user_record(wrapper_ref,load_record):
    need(type(wrapper_ref) is dict and set(wrapper_ref)=={'mode_id','producer_domain','source_schema_version','permanent_id','record_version','sha256'}
         and wrapper_ref['mode_id']=='material_mode' and wrapper_ref['producer_domain']==PRODUCER
         and wrapper_ref['source_schema_version']==RULE,'USER_MATERIAL_EXACT_RECORD_REFERENCE_REQUIRED')
    loaded=load_record(deepcopy(wrapper_ref));raw=loaded['raw'];row=document(raw)
    need(loaded['record_ref']==wrapper_ref and sha(raw)==wrapper_ref['sha256'] and canonical(row)==raw
         and loaded['record']==row and all(row[k]==wrapper_ref[k] for k in ('permanent_id','record_version','source_schema_version'))
         and loaded['validation']['rule_version'] in SUPPORTED_VALIDATION_RULES and loaded['validation']['status'] in ('valid','incomplete'),
         'USER_MATERIAL_ORIGINAL_VALIDATED_RECORD_CHANGED')
    return row,loaded


def _read_user_loaded(row,loaded,wrapper_ref,source_profile_id,use_identity,field_pointer):
    from .material_static_reader_r1 import _read_normal3
    view=_read_normal3(row,loaded,wrapper_ref,source_profile_id,use_identity,field_pointer)
    return {**view,'schema_version':'mas-user-material-static-field-view/1.0',**MATURITY,
        'review_claims':deepcopy(loaded['validation']['limits'][0]['claimed_reviews']),
        'provisional_early_screening_only':True,'independent_review_asserted':False}
