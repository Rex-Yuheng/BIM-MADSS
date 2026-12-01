"""MAT-01: same scope is insufficient when original contribution steps differ."""
from dataclasses import replace
from unittest import TestCase,main
from ..contracts import PipelineRefusal
from ..resources import SharedResourceBroker
from .grain_fixture_v3 import fixture_inputs,open_reader


class Mat01ContributionStepTests(TestCase):
    def test_same_scope_wrong_step_and_swapped_contributions_refuse_without_new_selector_grant(self):
        for variation in ('conversion_points_to_official_environment','swapped_contributions'):
            with self.subTest(variation=variation):
                f=fixture_inputs();entry=f['index'].entries[0];coverage=entry.review_coverages[0]
                changed=replace(coverage,source_conversion=coverage.official_environment,
                    official_environment=coverage.source_conversion if variation=='swapped_contributions' else coverage.official_environment)
                index=replace(f['index'],entries=(replace(entry,review_coverages=(changed,*entry.review_coverages[1:])),*f['index'].entries[1:]))
                with SharedResourceBroker() as broker:
                    owner=open_reader(f,broker,index)
                    before=owner.selection.allowed_value_origins
                    try:
                        with self.assertRaisesRegex(PipelineRefusal,'ORIGINAL_CONTRIBUTION_STEP_IDENTITY_MISMATCH'):
                            owner.read_view(entry.entry_id,domain=coverage.domain,field_id=coverage.field_id)
                        self.assertEqual(owner.selection.allowed_value_origins,before)
                        self.assertEqual(owner.metrics['payload_reads'],0)
                    finally:owner.close()
                    self.assertEqual(broker.snapshot()['used'],{'raw_cache_bytes':0,'file_leases':0})


if __name__=='__main__':main()
