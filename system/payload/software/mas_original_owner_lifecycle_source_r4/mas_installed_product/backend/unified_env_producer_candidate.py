"""Actual shared-evaluator adapter; Source mechanisms never become qualification."""
from __future__ import annotations

from .unified_env_reader_candidate import read_unified_env_inputs_candidate
from .shared_env_entries_candidate import (
    prepare_session_candidate, evaluate_path_a_env_candidate, evaluate_path_b_env_candidate,
)

INPUT_KEYS = frozenset(('original_input_raw', 'supplement_raw', 'evidence_items', 'item_roles'))


class UnifiedOwnerQualificationUnavailable(RuntimeError):
    def __init__(self, code):
        self.code = code
        self.status = 'unavailable_unqualified_successor_owner'
        self.ENV_called = False
        self.Store_called = False
        super().__init__(code)


def prepare_unified_env_source_candidate(**inputs):
    """Reader plus immutable shared session; no ENV impact or Store call."""
    read = read_unified_env_inputs_candidate(**inputs)
    session = prepare_session_candidate(session_id=read['session_id'],
        workflow_path=read['workflow_path'], profile=read['profile'], objects=read['objects'])
    return read, session


def produce_unified_env_source_mechanism_candidate(**inputs):
    """Explicit pure mechanism export, tested with synthetic raw source inputs.

    This is not the production entry, not an owner-qualified ENV result, and
    has no Store operation. It directly invokes the one shared evaluator.
    """
    read, session = prepare_unified_env_source_candidate(**inputs)
    # Pure preparation is allowed; this mechanism export cannot become an
    # alternative production route around the fixed installed owner inspector.
    if any(row['shared_source_exception_facts']['status'] != 'not_applicable'
           for row in read['source_joins']):
        raise UnifiedOwnerQualificationUnavailable('SHARED_EXCEPTION_REQUIRES_FIXED_NORMAL_OWNER')
    evaluator = (evaluate_path_a_env_candidate if read['workflow_path'] == 'path_a'
                 else evaluate_path_b_env_candidate)
    delivery = evaluator(session=session, profile=read['profile'], objects=read['objects'])
    return {'schema_version':'mas-unified-env-producer-return/0.1-source-candidate',
        'status':'SOURCE_MECHANISM_NOT_OWNER_QUALIFIED',
        'original_input_sha256':read['original_input_sha256'],
        'supplement_sha256':read['supplement_sha256'], 'source_joins':read['source_joins'],
        'original_instance_selection':read['original_instance_selection'],'snapshot_binding':read['snapshot_binding'],
        'session':session, 'delivery':delivery, 'scientific_ready':False,
        'production_consumption_allowed':False, 'Store_called':False}


def produce_unified_env_qualified_candidate(*, owner_binding=None, **inputs):
    """Production-facing successor refuses before ENV/Store until owner integration.

    A dict, a caller hash, a Source test or legacy A1A3 acceptance cannot supply
    the missing installed independent owner export. No callback injection API.
    """
    if owner_binding is None:
        raise UnifiedOwnerQualificationUnavailable('UNIFIED_ENV_CURRENT_OWNER_BINDING_NOT_DELIVERED')
    raise UnifiedOwnerQualificationUnavailable('UNIFIED_ENV_SUCCESSOR_OWNER_EXPORT_NOT_INTEGRATED')


def start_unified_env_entry_candidate(*, scientific_inputs):
    """New normal-entry API: fixed lifecycle DTO, no legacy A1A3 fallback.

    Called by the proposed R6 normal-entry patch. It cannot touch original Store
    until the independently installed successor owner integration exists.
    """
    if type(scientific_inputs) is not dict or set(scientific_inputs) not in (
            INPUT_KEYS, INPUT_KEYS | {'owner_binding'}):
        raise UnifiedOwnerQualificationUnavailable('UNIFIED_ENV_LEGACY_A1A3_OR_UNKNOWN_INPUT_RETIRED')
    inputs = {name:scientific_inputs[name] for name in INPUT_KEYS}
    # Structural preparation is independent Source work, never scientific impact.
    prepare_unified_env_source_candidate(**inputs)
    return produce_unified_env_qualified_candidate(
        owner_binding=scientific_inputs.get('owner_binding'), **inputs)
