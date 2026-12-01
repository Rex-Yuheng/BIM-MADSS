"""Injected original Owner ports; these protocols confer no qualification.

The original Store selects its versioned record and transaction mechanism.
There is no connection, table or file fallback here. create_once atomically
deduplicates an explicit POST; append is the original Store revision CAS. The
same broker's writer_call preserves the coordinator's original caller thread.

The assessment Owner supplies eligibility, dependency-sensitive complete whole
component aggregation, unrounded values, event-set identity and exact refs.
evaluate_batch binds the idempotent batch_id to the frozen input/candidates.
read_completed only reads: unknown is never permission to retry calculation.
"""
from typing import Protocol


class SharedBrokerPort(Protocol):
    @property
    def path_a_active(self) -> bool: ...
    def submit_background(self, fn, *args, **kwargs): ...
    def writer_call(self, fn, *args, **kwargs): ...
    def snapshot(self) -> dict: ...


class OriginalOptimizationJournalPort(Protocol):
    def create_once(self, request_id: str, input_sha256: str, checkpoint: dict) -> dict:
        """{run_id,revision,checkpoint}; compare start_request_sha256 on reuse."""
        ...
    def read(self, run_id: str) -> dict: ...
    def append(self, run_id: str, expected_revision: int, checkpoint: dict, event: dict) -> dict:
        """{run_id,revision,checkpoint,checkpoint_record_sha256}; event has event_type."""
        ...


class OriginalAssessmentBatchPort(Protocol):
    def evaluate_batch(self, *, batch_id: str, input_bundle, candidates: list[dict]) -> list[dict]:
        """Exact one assessment per candidate; no independent pool or Store writer."""
        ...
    def read_completed(self, *, batch_id: str, input_bundle, candidates: list[dict]) -> dict:
        """Read only, bound to these exact original batch/input/candidates.

        {status:completed,assessments:[...]} settles original results;
        {status:terminal_no_result,reason_code:<explicit Owner code>} confirms
        no result is possible. Every other disposition remains unknown and
        never permits retry. A transport exception is not a terminal verdict.
        """
        ...
