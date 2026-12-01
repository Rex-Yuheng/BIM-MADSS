"""NORMAL3 bytes into the original immutable pool DTO; no writer or authority creation."""
from .batch_contract import PreparedPackage,PreparedRecord,canonical,document,need,sha
from .canonical_material_input_r1 import CanonicalMaterialInput
from .normal3_codec_r1 import decode_files
from .normal3_index_r1 import build_index

MANIFEST='mas-evidence-batch/1.1'
RULE='col-material-static-normalized-record/1.1'

class Normal3OwnerProvider:
    def __init__(self,*,read_owner_acceptance,replay_current):
        need(callable(read_owner_acceptance) and callable(replay_current),'CANONICAL_OWNER_RESOURCE_PORTS_REQUIRED')
        self.read,self.replay=read_owner_acceptance,replay_current
    def verify_carryforward(self,*,manifest,records,reviews,read_attachment,raw):
        need(self.replay() is not False,'CANONICAL_OWNER_CURRENT_RESOURCE_REFUSED')
        original=None;receipt=None;expected=[]
        for selected,review in zip(manifest['records'],reviews['reviews']):
            received=self.read(material_identity=review['material_identity'],record_ref=selected['record_ref'])
            need(type(received) is bytes,'NORMAL3_INDEPENDENT_OWNER_BYTES_REQUIRED')
            if original is None:
                original=received;receipt=document(original)
                need(set(receipt)=={'schema_version','accepted','status','acceptance_id','package_ref','coverage_map_ref','members'} and receipt.get('schema_version')=='col-owner-mechanical-equivalence-acceptance/1.1'
                    and receipt.get('accepted') is True and receipt.get('status')=='accepted','NORMAL3_INDEPENDENT_OWNER_ACCEPTANCE_REQUIRED')
                package=receipt['package_ref']
                need(package['bytes']==len(raw) and package['sha256']==sha(raw),'NORMAL3_OWNER_PACKAGE_BYTES_CHANGED')
            else:need(received is original or received==original,'NORMAL3_WHOLE_BATCH_OWNER_RECEIPT_CHANGED')
            expected.append(dict(material_identity=review['material_identity'],record_ref=selected['record_ref'],
                data_sha256=review['data_sha256'],scope_sha256=sha(canonical(review['scope']))))
        need(receipt['members']==expected,'NORMAL3_COMPLETE_OWNER_MEMBERSHIP_CHANGED')
        need(self.replay() is not False,'CANONICAL_OWNER_CURRENT_RESOURCE_REFUSED')

def _validate_use_profile_pointers(records):
    from .standalone_material_codec_r7 import pointer
    for index,row in enumerate(records['records']):
        data=row['data'];direct='material_identity' in data
        profiles=[data['profile']] if direct else data['technical_evidence']['profiles']
        uses=data['Uses'] if direct else data['technical_evidence']['selected_Uses']
        for use in uses:
            if 'profile_local_pointer' not in use:continue
            location=use['profile_local_pointer'];bound=use.get('profile_ids',[use['source_profile_id']] if 'source_profile_id' in use else [])
            targets={}
            for i,profile in enumerate(profiles):
                local='/profile' if direct else '/technical_evidence/profiles/'+str(i)
                if profile['source_profile_id'] in bound:
                    targets[local]=profile;targets['/records/'+str(index)+'/data'+local]=profile
            need(location in targets,'NORMAL3_USE_PROFILE_POINTER_RECORD_SCOPE_CHANGED')
            actual=pointer(records,location) if location.startswith('/records/') else pointer(data,location)
            need(actual is targets[location] and actual['source_profile_id'] in bound,
                 'NORMAL3_USE_PROFILE_POINTER_TARGET_CHANGED')

class Normal3PreparePackage:
    def __init__(self,catalogue,read_representation_bridge=None):self.catalogue,self.read_bridge=catalogue,read_representation_bridge
    def __call__(self,raw,*,manifest,records,reviews,read_attachment,files):
        from unified_assessment_r1.typed_source_inputs import material_capabilities
        decoded=decode_files(files,documents=(manifest,records,reviews))
        _validate_use_profile_pointers(records)
        members=tuple((canonical(meta),files[meta['path']]) for meta in manifest['members'])
        # Whole records/reviews stay once on the package, linked by the original
        # package_records table; a row never rehashes both full documents.
        prepared=tuple(PreparedRecord(identity=canonical(dict(mode_id='material_mode',**{k:v for k,v in selected['record_ref'].items() if k!='sha256'})),
            raw=canonical(row),members=(),format=MANIFEST,
            representation_proof_raw=None if self.read_bridge is None else self.read_bridge(selected['record_ref']),
            validation_raw=canonical(dict(rule_version=RULE,status='incomplete' if row.get('known_missing') else 'valid',
                known_missing=row.get('known_missing',[]),limits=[dict(record_ref=selected['record_ref'],source_scope_sha256=sha(canonical(review['scope'])),
                    limits=row.get('limits',[]),numeric_project_permission=False,
                    source_input_capabilities=material_capabilities(row['data'],self.catalogue,material_identity=review['material_identity']))])))
            for row,selected,review in zip(records['records'],manifest['records'],reviews['reviews']))
        missing=[dict(record_ref=selected['record_ref'],known_missing=row.get('known_missing',[]))
            for row,selected in zip(records['records'],manifest['records']) if row.get('known_missing')]
        report=dict(rule_version=RULE,status='incomplete' if missing else 'valid',known_missing=missing,
            limits=[dict(record_ref=selected['record_ref'],limits=row.get('limits',[])) for row,selected in zip(records['records'],manifest['records'])]
                +[dict(owner_authority_verified_by_codec=False,numeric_project_permission=False,Source_issuance_permission=False)])
        return PreparedPackage(identity=canonical(dict(mode_id='material_mode',**{k:manifest[k] for k in ('producer_domain','package_id','package_version')})),
            raw=raw,manifest_raw=files['manifest.json'],reviews_raw=files['reviews.json'],members=members,records=prepared,
            validation_raw=canonical(report),external_refs=(),index_rows=build_index(records['records'],reviews['reviews'],self.catalogue))

def bind_normal3_input(*,read_owner_acceptance,replay_current,catalogue,read_representation_bridge=None):
    from .material_static_reader_r1 import read_field,read_fields
    provider=Normal3OwnerProvider(read_owner_acceptance=read_owner_acceptance,replay_current=replay_current)
    return CanonicalMaterialInput(records_version='mas-evidence-batch-records/1.3',manifest_schema=MANIFEST,validation_rule=RULE,
        prepare_package=Normal3PreparePackage(catalogue,read_representation_bridge),verify_carryforward=provider.verify_carryforward,
        replay_current=replay_current,read_field=read_field,read_fields=read_fields)
