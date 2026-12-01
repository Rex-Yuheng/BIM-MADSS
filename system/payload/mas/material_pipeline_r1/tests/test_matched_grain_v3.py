"""Only v3 grain/selector/null-navigation/qualification changes; no old reruns."""
from dataclasses import replace,asdict
import os
from pathlib import Path
from unittest import TestCase,main

from ..contracts import PipelineRefusal,encoded,FileRef
from ..contracts_v3 import CompactIndex,ValueOrigin,Selector,ProvenancePin
from ..reader_v3 import create_material_grain_owner,MaterialGrainOwner
from ..representation_v3 import inspect_col_source_batch,NavigationSelection
from ..resources import SharedResourceBroker
from .grain_fixture_v3 import fixture_inputs,open_reader


class V3GrainTests(TestCase):
    def test_distinct_five_coverages_one_signature_and_real_native_fixture_reader(self):
        f=fixture_inputs();index=f['index']
        self.assertEqual(index.statistics(),{'materials':2,'profiles':4,'uses':5,'field_use_projections':25,'original_scopes':10,'original_signature_events':1})
        self.assertEqual(CompactIndex.from_bytes(encoded(index.record())),index)
        with SharedResourceBroker() as broker:
            owner=open_reader(f,broker)
            try:
                owner.page(limit=1);self.assertEqual(owner.metrics['payload_reads'],0)
                entry=index.entries[0]
                for coverage in entry.review_coverages:
                    result=owner.read_view(entry.entry_id,domain=coverage.domain,field_id=coverage.field_id)
                    self.assertEqual(result['fields_and_claims'],list(coverage.fields_and_claims))
                    self.assertEqual(len(result['fields_and_claims']),1)
                    self.assertEqual(result['scope_id'],coverage.scope_id)
                    self.assertIsNone(result['original_main_component_id'])
                    self.assertIsNone(result['original_component_type'])
                    self.assertEqual(result['canonical_navigation']['state'],'bound_navigation_only')
                    self.assertFalse(result['scientific_ready']);self.assertFalse(result['new_signature_created'])
                    self.assertIn('/profiles/',result['profile_origin']['selector']['json_pointer'])
                    self.assertIn('/relations/',result['use_origin']['selector']['json_pointer'])
                life=next(x for x in entry.review_coverages if x.domain=='RSL')
                value=owner.read_view(entry.entry_id,domain='RSL',field_id=life.field_id)
                self.assertEqual(value['value']['service_life']['kind'],'lower_bound')
                self.assertEqual(value['value']['service_life']['original_value_literal'],'>= TEST_ONLY_VALUE')
            finally:owner.close()
            self.assertEqual(broker.snapshot()['used'],{'raw_cache_bytes':0,'file_leases':0})

    def test_missing_coverage_is_local_and_does_not_borrow_another_scope(self):
        f=fixture_inputs();entry=f['index'].entries[0]
        missing=replace(entry,review_coverages=tuple(x for x in entry.review_coverages if x.domain!='ECO'),
            domain_views=tuple(x for x in entry.domain_views if x.domain!='ECO'))
        index=replace(f['index'],entries=(missing,*f['index'].entries[1:]))
        with SharedResourceBroker() as broker:
            owner=open_reader(f,broker,index)
            try:
                env=next(x for x in entry.review_coverages if x.domain=='ENV')
                self.assertFalse(owner.read_view(entry.entry_id,domain='ENV',field_id=env.field_id)['scientific_ready'])
                eco=next(x for x in entry.review_coverages if x.domain=='ECO')
                with self.assertRaisesRegex(PipelineRefusal,'EXACT_DOMAIN_USE_COVERAGE_UNAVAILABLE'):
                    owner.read_view(entry.entry_id,domain='ECO',field_id=eco.field_id)
            finally:owner.close()

    def test_invented_union_and_wrong_contribution_pointer_are_refused(self):
        for variation in ('union','step'):
            with self.subTest(variation=variation):
                f=fixture_inputs();entry=f['index'].entries[0];coverage=entry.review_coverages[0]
                if variation=='union':
                    changed=replace(coverage,fields_and_claims=tuple(x.field_id for x in entry.review_coverages))
                    reason='EXACT_ORIGINAL_SCOPE_LITERAL_FIELDS_LIMITS_OR_BINDING_CHANGED'
                else:
                    changed=replace(coverage,source_conversion=coverage.source_conversion.with_pointer('/verification_steps/0/scope_results/1'))
                    reason='CONTRIBUTION_MUST_REMAIN_IN_ORIGINAL_SCOPE'
                index=replace(f['index'],entries=(replace(entry,review_coverages=(changed,*entry.review_coverages[1:])),*f['index'].entries[1:]))
                with SharedResourceBroker() as broker:
                    owner=open_reader(f,broker,index)
                    try:
                        with self.assertRaisesRegex(PipelineRefusal,reason):
                            owner.read_view(entry.entry_id,domain=coverage.domain,field_id=coverage.field_id)
                        self.assertEqual(owner.metrics['payload_reads'],0)
                    finally:owner.close()

    def test_pointer_is_required_and_same_hash_other_path_or_pointer_is_not_a_grant(self):
        f=fixture_inputs();origin=f['index'].entries[0].profile_origin
        raw=origin.as_source();raw.pop('json_pointer')
        with self.assertRaisesRegex(PipelineRefusal,'ORIGINAL_POINTER_MUST_NOT_BE_DISCARDED'):
            ValueOrigin.from_source(raw)
        with SharedResourceBroker() as broker:
            owner=open_reader(f,broker)
            try:
                for changed in (replace(origin,selector=Selector(replace(origin.selector.file,path='different_same_hash.json'),origin.selector.json_pointer)),
                                origin.with_pointer('/undeclared_profile')):
                    with self.assertRaisesRegex(PipelineRefusal,'SELECTOR_OUTSIDE_EXACT_V3_ORIGINAL_OWNER_SCOPE'):
                        owner._value(changed)
            finally:owner.close()

    def test_navigation_preserves_null_and_never_infers_source_exception(self):
        f=fixture_inputs();entry=f['index'].entries[0]
        self.assertIsNone(entry.original_main_component_id)
        matched=f['navigation'].lookup(entry.canonical_slot_id)
        self.assertEqual(matched.catalogue_pointer,'/ordered_material_slots/0/main_component_id')
        for declared in ('flooring','unknown_slot','prefix_'+entry.canonical_slot_id):
            missing=f['navigation'].lookup(declared)
            self.assertEqual(missing.state,'pending');self.assertIsNone(missing.component_type)
        catalogue={'ordered_material_slots':[{'slot_id':'TEST_ONLY_SLOT','main_component_id':'TEST_ONLY_A'}]}
        raw=encoded(catalogue);cat=ProvenancePin('TEST_ONLY_CAT',len(raw),FileRef.from_bytes('x',raw).sha256)
        selection={'canonical_navigation':{'catalogue_ref':asdict(cat),'source_state_id':'TEST_ONLY','rows':[
            {'slot_id':'TEST_ONLY_SLOT','component_type':'TEST_ONLY_WRONG','catalogue_pointer':'/ordered_material_slots/0/main_component_id'}]}}
        raw_selection=encoded(selection);ref=ProvenancePin('TEST_ONLY_SELECTION',len(raw_selection),FileRef.from_bytes('x',raw_selection).sha256)
        with self.assertRaisesRegex(PipelineRefusal,'ROOT_NAVIGATION_ROW_OR_DECLARED_SLOT_MISMATCH'):
            NavigationSelection.from_bytes(raw_selection,ref,raw)

    def test_real_data_not_fixture_and_unqualified_v3_no_v2_or_candidate_fallback(self):
        with self.assertRaisesRegex(PipelineRefusal,'V3_CURRENT_PRODUCTION_OWNER_UNBOUND'):
            create_material_grain_owner(Path.cwd())
        f=fixture_inputs()
        with SharedResourceBroker() as broker:
            with self.assertRaisesRegex(PipelineRefusal,'REAL_SOURCE_CANNOT_ENTER_FIXTURE_OWNER'):
                open_reader(f,broker,replace(f['index'],data_origin='real_issued_source'))
            owner=open_reader(f,broker)
            selection=replace(owner.selection,fixture_only=False)
            owner.close()
            with self.assertRaisesRegex(PipelineRefusal,'V3_ORIGINAL_OWNER_QUALIFIERS_UNBOUND'):
                MaterialGrainOwner(f['root'],selection=selection,broker=broker)
            with self.assertRaisesRegex(PipelineRefusal,'NEW_V3_ORIGINAL_OWNER_SELECTION_REQUIRED_NO_V2_INHERITANCE'):
                MaterialGrainOwner(f['root'],selection=replace(selection,profile='mas-generic-material-static-pipeline/2.0'),broker=broker)
        request=dict(f['request']);request.pop('test_only');request_raw=encoded(request)
        request_ref=ProvenancePin('TEST_ONLY_CHANGED_REQUEST',len(request_raw),FileRef.from_bytes('x',request_raw).sha256)
        with self.assertRaisesRegex(PipelineRefusal,'REAL_SOURCE_CANNOT_BE_RELABELLED_AS_FIXTURE'):
            inspect_col_source_batch(request_raw=request_raw,request_ref=request_ref,batch_raw=encoded(f['batch']),batch_ref=f['batch_ref'],
                origin_catalogue=f['catalogue'],original_documents=f['documents'],navigation=f['navigation'],data_origin='synthetic_fixture')

    def test_new_selector_reader_replays_original_bytes_even_preserved_size_mtime(self):
        f=fixture_inputs()
        with SharedResourceBroker() as broker:
            owner=open_reader(f,broker)
            try:
                entry=f['index'].entries[0];coverage=entry.review_coverages[0]
                owner.read_view(entry.entry_id,domain=coverage.domain,field_id=coverage.field_id)
                path=f['paths'][(coverage.scope_origin.namespace,'review.json')]
                before=path.read_bytes();observed=path.stat()
                with (f['root']/'preserved_original_synthetic_review.json').open('xb') as output:output.write(before)
                after=before.replace(b'TEST_ONLY original scoped reason',b'XEST_ONLY original scoped reason',1)
                self.assertEqual(len(after),len(before));path.write_bytes(after)
                os.utime(path,ns=(observed.st_atime_ns,observed.st_mtime_ns))
                with self.assertRaisesRegex(PipelineRefusal,'EXACT_ORIGINAL_BYTES_CHANGED'):
                    owner.read_view(entry.entry_id,domain=coverage.domain,field_id=coverage.field_id)
            finally:owner.close()
            self.assertEqual(broker.snapshot()['used']['file_leases'],0)


if __name__=='__main__':main()
