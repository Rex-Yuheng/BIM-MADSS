"""Exact two-plaster Source facts and installed-owner input joins; no IO/ENV.

Caller bytes are rejoined to fixed candidate pins, never accepted as authority.
The four historical review originals are reused without creating a signature.
The current join is called only by the fixed normal owner inspector after its
existing selected-record validation. A direct pure call creates no authority.
"""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal

POLICY_POINTER = '/time_and_source_locks/environmental/material_shared_env_exact_source_use_exceptions'
POLICY_PIN = (67382, 'bea4f5d4042ca4caad3ae9faa8544c46ff892b80be2a6e1ac61123c7b5aca131')
PATH_PIN = (27738, '3b63d9603a752408355a859b03c404279fa06504a4c203bc33d2dddaa8faf560')
SUBJECTS = {
    'M-EW-EXTF-001': ('external_wall_exterior_finish', 'dca9f05c-036b-40e5-ae81-c957c2420fd8'),
    'M-EW-INTF-001': ('external_wall_interior_finish', '7e0c008a-009d-4357-92c1-afb2cec3bc0a'),
}
NO_GRANTS = {'current_activation': False, 'release_admitted': False,
             'runtime_consumable': False, 'scientific_ready': False,
             'project_applicability_accepted': False, 'schedule_accepted': False,
             'impact_calculation_performed': False, 'new_signature_created': False}


def _need(ok, code):
    if not ok:
        raise ValueError(code)


def _pointer(value, pointer):
    for token in pointer.split('/')[1:]:
        token = token.replace('~1', '/').replace('~0', '~')
        value = value[int(token)] if isinstance(value, list) else value[token]
    return value


def _pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def _read(raws, expected):
    """Select by fixed pin, not caller key/path or a mutable provider."""
    found = [raw for raw in raws if type(raw) is bytes and _pin(raw) == expected]
    _need(bool(found), 'EXACT_SOURCE_BYTES_NOT_DELIVERED:' + expected[1])
    return json.loads(found[0])


def _ref_pin(ref):
    return ref['bytes'], ref['sha256']


def _final_profile_bridge_join(binding, item, obj, raws):
    """Join final Source profile, own bridge and the exact native object trace.

    Review pointers are copied facts, not a fresh scientific review. This is
    performed after native object validation in the normal shared reader.
    """
    profile_ref = binding['source_profile']
    bridge_ref = binding['subject_specific_bridge_acceptance']
    source_profile = _read(raws, _ref_pin(profile_ref))
    _need('reviewed_application_scoped_RSL' not in source_profile,
          'AFFECTED_RSL_CONTAINER_REQUIRES_AFFECTED_BRIDGE')
    bridge = _read(raws, _ref_pin(bridge_ref))
    _need(bridge['schema_version'] == 'structure-common-env-review-bridge-acceptance/1.0' and
          bridge['decision'] == 'accepted_unchanged_source_only' and
          bridge['scientific_use_granted'] is False and bridge['new_human_signature_created'] is False,
          'FINAL_SOURCE_ONLY_BRIDGE_KIND')
    _need(bridge['object_identity'] == item['object_identity'] and
          bridge['canonical_slot_id'] == item['catalogue']['slot'] and
          _ref_pin(bridge['source_profile']) == _ref_pin(profile_ref), 'FINAL_BRIDGE_PROFILE_SUBJECT_JOIN')
    _need(bridge['review_id'] == binding['review_id'] and bridge['signature_id'] == binding['signature_id'] and
          binding['signed_binding_pointer'].startswith(bridge['reviewed_subject_pointer'] + '/') and
          _ref_pin(bridge['original_subject']) == _ref_pin(binding['evidence']['REVIEW_SUBJECT_R1']) and
          _ref_pin(bridge['original_final_review']) == _ref_pin(binding['evidence']['FINAL_HUMAN_REVIEW_R1']),
          'FINAL_BRIDGE_ORIGINAL_REVIEW_JOIN')
    identity = source_profile['identity']
    _need(identity['permanent_id'] == item['object_identity']['permanent_object_id'] and
          identity['namespace'] == item['object_identity']['authority_namespace_id'] and
          identity['mode'] == 'material_mode' and identity['database_version'] == '1.0.0' and
          _ref_pin(source_profile['source_record']) == _ref_pin(bridge['current_record']),
          'FINAL_PROFILE_IDENTITY_RECORD_JOIN')
    _need(binding['source_profile_common_ENV_pointer'] == '/common_ENV' and
          binding['source_profile_C_coverage_pointer'] == '/native_volume_consumer_mapping/C_coverage',
          'EXPLICIT_FINAL_PROFILE_POINTERS_REQUIRED')
    common = _pointer(source_profile, binding['source_profile_common_ENV_pointer'])
    coverage = _pointer(source_profile, binding['source_profile_C_coverage_pointer'])
    mapping = source_profile['native_volume_consumer_mapping']
    _need(mapping['effective_scope_id'] == 'path_a_b_shared_A1A3_B4_selected_C_direct_kernel_source_candidate_v2' and
          mapping['selected_C_modules'] == common['selected_C_modules'] == obj['selected_C_modules'] == ['C4'] and
          coverage['process_relationship'] == 'single' and coverage['source_selection_ref'] is None and
          obj['C_coverage'] == coverage, 'FINAL_PROFILE_OBJECT_C_COVERAGE_JOIN')
    if 'C_coverage' in common:
        _need(common['C_coverage'] == coverage, 'CONFLICTING_FINAL_C_COVERAGE_NODES')
    for module in ('A1-A3', 'C4'):
        native_binding = obj['factors'][module]['native_source_binding']
        native = native_binding['validated_native_factor']
        selected = common['factors'][module]['selected_factor']
        _need(_ref_pin(native_binding['profile_ref']) == _ref_pin(profile_ref) and
              _ref_pin(native_binding['source_record_pin']) == _ref_pin(bridge['current_record']) and
              native_binding['permanent_material_id'] == identity['permanent_id'] and
              native_binding['selected_C_modules'] == ['C4'], 'FINAL_PROFILE_NATIVE_OBJECT_PIN_JOIN:' + module)
        _need(Decimal(str(selected['value'])) == Decimal(str(native['value_original_literal'])) and
              selected['unit'] == native['raw_unit'] and selected['origin'] == native['origin'] and
              all(selected[key] == native['source_ref'][key] for key in
                  ('dataset_uuid', 'dataset_version', 'reference_flow', 'scenario')),
              'FINAL_PROFILE_NATIVE_OBJECT_FACTOR_JOIN:' + module)
    return {'subject_profile_binding': copy.deepcopy(profile_ref),
            'subject_specific_bridge_binding': copy.deepcopy(bridge_ref),
            'C_coverage_source_binding': {'profile': copy.deepcopy(profile_ref),
                                         'json_pointer': binding['source_profile_C_coverage_pointer']},
            'profile_bridge_join': 'exact_source_only_not_registered_release_or_current_use'}


def affected_shared_exception_candidate(instance):
    identity = instance.get('object_identity', {})
    source = instance.get('source_identity', {})
    return (identity.get('permanent_object_id') in SUBJECTS or
            source.get('record_id') in {item[1] for item in SUBJECTS.values()})


def inspect_shared_source_exception_candidate(*, instance, workflow_path, profile,
                                             obj, raw_by_key):
    """Called after native-object verification at the unified reader seam.

    Direct calls establish only byte/schema compatibility, not native custody or
    authority. Both workflows use the same exact source/use facts. The normal
    reader cannot consume this noncurrent proposal as an activated exception.
    """
    base = {'schema_version': 'mas-shared-source-exception-facts/0.1-source-candidate',
            **NO_GRANTS}
    if not affected_shared_exception_candidate(instance):
        return {**base, 'status': 'not_applicable', 'reason': 'UNRELATED_SOURCE_UNCHANGED'}
    try:
        raws = tuple(raw_by_key.values())
        policy = _pointer(_read(raws, POLICY_PIN), POLICY_POINTER)
        path = _read(raws, PATH_PIN)
        link = path['shared_environmental_module_event_semantics']['admission']['source_label_exception_policy']
        _need(link['json_pointer'] == POLICY_POINTER and
              _ref_pin(link['contract_candidate']) == POLICY_PIN and
              link['old_Path_A_only_exception_satisfies_shared_scope'] is False,
              'EXPLICIT_SHARED_POLICY_PATH_JOIN_REQUIRED')
        identity = instance['object_identity']
        selected = [item for item in policy['items'] if item['object_identity'] == identity]
        _need(len(selected) == 1, 'EXACT_SHARED_EXCEPTION_OBJECT_IDENTITY')
        item = selected[0]
        _need(instance.get('material_slot_id') == item['catalogue']['slot'], 'EXACT_SHARED_EXCEPTION_SLOT')
        _need(instance.get('source_identity') == item['source_identity'], 'EXACT_SHARED_EXCEPTION_UUID_VERSION')
        _need(workflow_path in ('path_a', 'path_b') and
              profile.get('mode_id') == 'material_mode' and
              profile.get('study_period_years') == 50 and
              profile.get('quantity_method') == 'native_volume_times_intensity',
              'EXACT_SHARED_EXCEPTION_PATH_MODE_PERIOD_QUANTITY')
        _need(obj.get('selected_C_modules') == ['C4'], 'EXACT_SHARED_EXCEPTION_SELECTED_C')
        binding = item['reviewed_source_use_binding']
        evidence = {key: _read(raws, _ref_pin(ref)) for key, ref in binding['evidence'].items()}
        submitted = _pointer(evidence['PATH_B_REVIEW_PREPARATION_R1'], binding['submitted_scope_pointer'])
        # Original review used one LF; this is NOT the MAS wire-hash algorithm.
        submitted_raw = (json.dumps(submitted, ensure_ascii=False, sort_keys=True,
                                   separators=(',', ':')) + '\n').encode('utf-8')
        _need(hashlib.sha256(submitted_raw).hexdigest() == binding['submitted_content_sha256'],
              'ORIGINAL_SIGNED_CONTENT_HASH_JOIN')
        signed = _pointer(evidence['REVIEW_SUBJECT_R1'], binding['signed_binding_pointer'])
        _need(signed['reviewed_content_hash'] == binding['submitted_content_sha256'] and
              signed['permanent_id'] == identity['permanent_object_id'] and
              signed['decision'] == 'accepted' and signed['accepted_claims'] == binding['accepted_claims'] and
              signed['limits'] == binding['limits'], 'ORIGINAL_SIGNED_SCOPE_JOIN')
        review = evidence['FINAL_HUMAN_REVIEW_R1']
        signature = evidence['REVIEW_SIGNATURE_EXECUTION_R1']
        _need(review['review_id'] == signature['review_id'] == binding['review_id'] and
              review['decision'] == 'accepted_with_declared_limits' and
              review['signature_event']['event_id'] == signature['signature_id'] == binding['signature_id'] and
              _ref_pin(review['review_subject_pin']) == _ref_pin(binding['evidence']['REVIEW_SUBJECT_R1']),
              'ORIGINAL_REVIEW_SIGNATURE_PIN_JOIN')
        final_binding = _final_profile_bridge_join(binding, item, obj, raws)
        rows = {row['Module']: row for row in submitted['environment']}
        for module in ('A1-A3', 'C4'):
            factor = obj['factors'][module]
            native = factor['native_source_binding']['validated_native_factor']
            source = native['source_ref']
            row = rows[module]
            _need(factor['status'] == 'available' and factor['raw_unit'] == row['Native unit'] == 'kgCO2eq/m3'
                  and Decimal(str(factor['value'])) == Decimal(str(row['Native factor']))
                  and native['source_module'] == module and native['factor_arithmetic_performed'] is False,
                  'EXACT_REVIEWED_NATIVE_MODULE_VALUE:' + module)
            fields = {'dataset_uuid': 'Dataset UUID', 'dataset_version': 'Dataset version',
                      'reference_flow': 'Declared reference flow', 'scenario': 'Scenario',
                      'method_marker': 'Method or source A2 marker', 'indicator': 'Indicator'}
            for field, original in fields.items():
                _need(source[field] == row[original], 'EXACT_REVIEWED_NATIVE_SOURCE:' + module + ':' + field)
            _need(source['dataset_uuid'] == item['source_identity']['record_id'] and
                  source['dataset_version'] == item['source_identity']['version'], 'POLICY_NATIVE_SOURCE_JOIN')
        for module in ('C3', 'D'):
            _need(rows[module]['Value state'] == 'not_declared' and rows[module]['Native factor'] is None and
                  obj['factors'][module]['status'] != 'available' and obj['factors'][module]['value'] is None,
                  'NOT_DECLARED_MUST_NOT_BECOME_ZERO:' + module)
        return {**base, 'status': 'source_facts_compatible_not_current',
                'reason': 'FORMAL_RELEASE_REGISTRATION_AND_CURRENT_OWNER_BINDING_NOT_DELIVERED',
                'policy_id': policy['policy_id'], 'policy_status': policy['status'],
                'policy_pin': {'bytes': POLICY_PIN[0], 'sha256': POLICY_PIN[1]},
                'policy_pointer': POLICY_POINTER, 'workflow_path': workflow_path,
                'path_contract_pin': {'bytes': PATH_PIN[0], 'sha256': PATH_PIN[1]},
                'object_identity': copy.deepcopy(identity), 'slot': instance['material_slot_id'],
                'source_identity': copy.deepcopy(item['source_identity']),
                'selected_C_modules': ['C4'], 'source_review': copy.deepcopy(binding),
                'reviewed_native_rows': copy.deepcopy(rows),
                'service_life_source': copy.deepcopy(submitted['service_life']),
                'conditional_source_planning': copy.deepcopy(submitted['recorded_replacement_preparation']),
                'source_planning_is_instance_schedule': False,
                'policy_method_label': item['native_factor']['method_source_label'],
                'reviewed_method_label': rows['A1-A3']['Method or source A2 marker'],
                'cross_method_or_formal_LCIA_equivalence_inferred': False,
                'release_binding': None, **final_binding, 'current_owner_binding': None}
    except (ValueError, KeyError, IndexError, TypeError) as error:
        return {**base, 'status': 'unavailable', 'reason': str(error),
                'historical_path_a_fallback_used': False}


G23_STATE = 'state-sha256:7acfbc8c7f532baebe3ed958d2ee7be1e724b7d65c42c55770a7556be2f233d8'


def require_current_shared_exception_candidate(facts, *, binding, selected_record_raw,
                                                request_raw, profile, obj, evidence_raws):
    """Pure replay of existing owner DTOs, not a caller-supplied grant API.

Production must obtain binding and selected_record_raw through Source13 and
the fixed package-local archive, and first finish _validate_selected_record.
The normal inspector patch does exactly that. No bool/provider/path override.
"""
    if facts['status'] == 'not_applicable':
        return {'status': 'not_applicable'}
    _need(facts['status'] == 'source_facts_compatible_not_current',
          'SHARED_SOURCE_FACTS_UNAVAILABLE:' + facts.get('reason', 'unknown'))
    _need(binding['schema_version'] == 'mas-local-project-acceptance-binding/1.0' and
          binding['status'] == 'active' and
          _expected_current_shared_binding(facts, binding), 'SHARED_POLICY_NOT_CURRENT_IN_INSTALLED_BINDING')
    _need(hashlib.sha256(selected_record_raw).hexdigest() == binding['acceptance_record_sha256'],
          'SHARED_SELECTED_OWNER_RECORD_PIN')
    record = json.loads(selected_record_raw)
    request = json.loads(request_raw)
    _need(record['schema_version'] == 'mas-unified-env-local-assessment-acceptance/1.1-source-candidate'
          and record['decision'] == 'accepted' and
          record['request_sha256'] == hashlib.sha256(request_raw).hexdigest(),
          'SHARED_EXACT_REQUEST_OWNER_ACCEPTANCE')
    for key in ('current_binding', 'ordinary_entry_package', 'original_store'):
        _need(record[key] == binding[key], 'SHARED_INSTALLED_OWNER_JOIN:' + key)
    _need(request['scope'] == record['original_store']['scope'] and
          request['scope']['mode_id'] == profile['mode_id'] == 'material_mode' and
          facts['workflow_path'] in ('path_a', 'path_b') and profile['study_period_years'] == 50,
          'SHARED_OWNER_REQUEST_SCOPE')
    retained = {(r['bytes'], r['sha256']) for r in record['retained_input_refs']}
    accepted_refs = {(r['bytes'], r['sha256']) for r in record['owner_acceptance_refs']}
    raws = tuple(evidence_raws)

    def retained_read(pin):
        _need(pin in retained, 'SHARED_EVIDENCE_NOT_IN_SELECTED_OWNER_REQUEST:' + pin[1])
        return _read(raws, pin)

    # These are original activated-policy bytes retained by the actual owner
    # request. The policy's historical candidate status string is not a grant.
    _need(_expected_shared_policy_pins(facts), 'SHARED_FINAL_POLICY_PATH_PIN')
    retained_read(_ref_pin(facts['policy_pin']))
    retained_read(_ref_pin(facts['path_contract_pin']))
    retained_read(_ref_pin(facts['subject_profile_binding']))
    bridge_pin = _ref_pin(facts['subject_specific_bridge_binding'])
    retained_read(bridge_pin)
    _need(bridge_pin in accepted_refs, 'SHARED_OWN_BRIDGE_NOT_IN_OWNER_ACCEPTED_REFS')

    # Existing registered static-member grammar; registration is not scientific
    # use. Scientific use is the existing exact selected request acceptance.
    factor_ref = obj['factors']['A1-A3']['source_ref']
    _need(factor_ref == obj['factors']['C4']['source_ref'], 'SHARED_MODULE_RELEASE_JOIN')
    members = [pin for pin in retained if pin[1] == factor_ref['member_sha256']]
    _need(len(members) == 1, 'SHARED_EXACT_RELEASE_MEMBER_REQUIRED')
    member = retained_read(members[0])
    _need(member['schema_version'] == 'construction-static-material-member/1.0' and
          member['release_id'] == factor_ref['release_id'] and
          member['object_identity'] == facts['object_identity'] and
          member['object_identity']['permanent_object_id'] == factor_ref['member_record_id'] and
          member['canonical_slot_id'] == facts['slot'] and member['mode_id'] == 'material_mode',
          'SHARED_RELEASE_MEMBER_IDENTITY')
    review_pin = _ref_pin(member['review_refs']['common_review_bridge'])
    payload_pin = _ref_pin(member['source_payload'])
    review_bridge = retained_read(review_pin)
    payload = retained_read(payload_pin)
    _need(review_bridge['schema_version'] == 'construction-static-material-common-review-bridge/1.1'
          and review_bridge['decision'] == 'accepted' and
          review_bridge['scope'] == 'current_material_level_Path_A_B_input_declaration/1.0'
          and review_bridge['release_id'] == factor_ref['release_id'] and
          _ref_pin(review_bridge['accepted_bridge']) == bridge_pin,
          'SHARED_RELEASE_OWN_COMMON_BRIDGE_REQUIRED_NO_PATH_A_FALLBACK')
    _need(payload['mode_id'] == 'material_mode' and
          payload['object_identity'] == facts['object_identity'] and
          payload['canonical_slot_id'] == facts['slot'] and
          _ref_pin(payload['environment']['source_profile']) ==
          _ref_pin(facts['subject_profile_binding']) and
          payload['environment']['common_env_pointer'] == '/common_ENV',
          'SHARED_RELEASE_EXACT_PROFILE_PAYLOAD_JOIN')
    documents = [(pin, json.loads(raw)) for raw in raws if type(raw) is bytes
                 for pin in (_pin(raw),) if pin in retained and not
                 (_is_affected_extf45(facts) and pin == _extf45_INPUTS['contract'][1:])]
    manifests = [(pin, doc) for pin, doc in documents
                 if type(doc) is dict and doc.get('schema_version') == 'construction-static-material-release-manifest/1.0'
                 and doc.get('release_id') == factor_ref['release_id']]
    registrations = [(pin, doc) for pin, doc in documents
                     if type(doc) is dict and doc.get('schema_version') == 'construction-static-material-registration/1.0'
                     and doc.get('release_id') == factor_ref['release_id']]
    _need(len(manifests) == len(registrations) == 1, 'SHARED_REGISTERED_RELEASE_RECORDS_REQUIRED')
    manifest_pin, manifest = manifests[0]
    _, registration = registrations[0]
    _need(manifest['mode_id'] == registration['mode_id'] == 'material_mode' and
          manifest['producer_domain'] == 'construction_options_library' and
          len(manifest['producer_commit']) == 40 and manifest['formal_release_issued'] is True and
          registration['status'] == 'registered_for_exact_static_intake', 'SHARED_REGISTERED_RELEASE_SCOPE')
    _need(any(_ref_pin(r) == manifest_pin and r['path'] == 'RELEASE_MANIFEST_R1.json'
              for r in registration['artifacts']) and
          all(any(_ref_pin(r) == pin for r in source['artifacts'])
              for source in (manifest, registration) for pin in (members[0], review_pin, payload_pin)),
          'SHARED_REGISTRATION_MANIFEST_MEMBER_JOIN')

    schedule = obj['replacement_schedule']
    _need(schedule['status'] == 'complete' and schedule['object_id'] == obj['object_id'] and
          schedule['context_sha256'] == obj['context_sha256'] and
          schedule['service_life']['source_ref'] == factor_ref, 'SHARED_PROJECT_SCHEDULE_RSL_RELEASE_JOIN')
    for ref in (schedule['source_ref'], profile['project_context_ref']):
        pin = _ref_pin(ref)
        retained_read(pin)
        _need(pin in accepted_refs, 'SHARED_CONTEXT_SCHEDULE_NOT_IN_OWNER_ACCEPTED_REFS')
    conditions = obj.get('project_use_conditions')
    _need(type(conditions) is dict and conditions.get('adopted_conditions') and
          conditions.get('claim_ceiling'), 'SHARED_PROJECT_CONDITIONS_MUST_BE_RETAINED')
    decision_pin = _ref_pin(conditions['project_use_decision_ref'])
    retained_read(decision_pin)
    _need(decision_pin in accepted_refs, 'SHARED_PROJECT_USE_NOT_IN_OWNER_ACCEPTED_REFS')
    return {'status': 'existing_owner_inputs_joined', 'object_id': obj['object_id'],
            'policy_pin': facts['policy_pin'], 'path_contract_pin': facts['path_contract_pin'],
            'current_binding': copy.deepcopy(binding['current_binding']),
            'selected_record_sha256': binding['acceptance_record_sha256'],
            'release_binding': copy.deepcopy(factor_ref),
            'new_authority_or_scientific_acceptance_created': False}


# Exact affected reader is embedded in this same manifest-selected Source65.
"""Affected EXTF Source65 extension; pure exact-source joining, no execution.

The installed Source65 and its 80-member package remain unchanged. A future
owner-qualified reader can call this branch after its native-object checks.
The fixed Root acceptance pins below are independent of the proposed release.
This function does not admit that release, authenticate a human, install a
binding, derive a replacement schedule, calculate ENV or open a Store/Host.
"""

import copy
import hashlib
import json
from decimal import Decimal


_extf45_INPUTS = {
    "bridge": ("evidence/ROOT_EXTF45_AFFECTED_SOURCE_BRIDGE_ACCEPTANCE_R1.json", 2821,
               "a2d48fd49806ed5a908801e78ad790131647b9297f7538c65f451e63a7447da0"),
    "root_acceptance": ("ROOT_EXTF45_ACTUAL_BRIDGE_ISSUANCE_RECEIPT_R1.json", 9152,
                        "0dc07f8718f6d5fd5803b9c89c2086297d055f3014be439fbec60b247f78e39c"),
    "contract": ("AFFECTED_SOURCE_BRIDGE_CONTRACT.md", 3459,
                 "8b7038ceaf4af5e1dba9046796ad98ed57aade22ea2719e78f7ea78febe4f145"),
    "profile": ("evidence/EXTF45_APPLICATION_SCOPED_SOURCE_PROFILE_R3.json", 60719,
                "59c937a0c9619e1eb429ab541ec0242d0eb56cd8783f66ac51f7770c945a4dad"),
    "payload": ("source_payloads/M-EW-EXTF-001.json", 821,
                "348bed068d707e9e91e7dfbf0c8f7d8b82acda14d53780f67751a514b05deb83"),
    "review": ("evidence/EXTF45_FINAL_HUMAN_REVIEW_R1.json", 19691,
               "65f2d192b543cbac072fb9e2969f0c0a25180460d342d7bd52cc511371d69199"),
    "subject": ("evidence/EXTF45_SUBMITTED_REVIEW_SUBJECT_R1.json", 4944,
                "6d0fa2f575d808d724ce46263c35641c4a82eef2504c4c9fec1913e5aab0929c"),
}
_extf45_IDENTITY = {"authority_namespace_id": "kit-col-base-v1",
            "permanent_object_id": "M-EW-EXTF-001", "option_version": "1.0.0"}
_extf45_SLOT = "external_wall_exterior_finish"
_extf45_SOURCE_POINTER = "/reviewed_application_scoped_RSL"
_extf45_SERVICE_LIFE_POINTER = _extf45_SOURCE_POINTER + "/submitted_content/service_life_candidate"
_extf45_SUBJECT_SHA256 = "eccb7bbb9e8b7af57e59ef6a6f12c42e83de4dd35b22c015b8fe2d7031315e82"
_extf45_REVIEW_ID = "COL-EXTF-INSULATED-SUBSTRATE-RSL-AFFECTED-FINAL-REVIEW-20261010-R1"
_extf45_SIGNATURE_ID = "COL-EXTF-INSULATED-SUBSTRATE-RSL-AFFECTED-CHAT-SIGNATURE-20261010-R1"
_extf45_RELEASE_ID = "COL-MATERIAL-1.0.0-EXTF45-AFFECTED-SOURCE-STATIC-RELEASE-20261010-R1"
_extf45_NO_GRANTS = {"current_activation": False, "release_admitted": False,
             "runtime_consumable": False, "scientific_ready": False,
             "project_applicability_accepted": False, "schedule_accepted": False,
             "impact_calculation_performed": False, "new_signature_created": False,
             "Store_called": False, "Host_called": False, "ENV_called": False}


def _extf45_need(ok, code):
    if not ok:
        raise ValueError(code)


def _extf45_pin(raw):
    return len(raw), hashlib.sha256(raw).hexdigest()


def _extf45_ref_pin(ref):
    return ref["bytes"], ref["sha256"]


def _extf45_ref(role):
    path, size, sha = _extf45_INPUTS[role]
    return {"path": path, "bytes": size, "sha256": sha}


def _extf45_read(raws, role):
    expected = _extf45_INPUTS[role][1:]
    selected = [raw for raw in raws if type(raw) is bytes and _extf45_pin(raw) == expected]
    _extf45_need(bool(selected), "EXTF45_EXACT_SOURCE_BYTES_NOT_DELIVERED:" + role)
    return selected[0]


def _extf45_require_unchanged_profile_candidate(*, bridge, source_profile):
    """Legacy branch guard: the added RSL container requires the affected branch.

    This is only a branch discriminator. Existing legacy Source65 identity,
    original-review, native-factor and owner gates must still run afterwards.
    """
    _extf45_need(bridge.get("schema_version") == "structure-common-env-review-bridge-acceptance/1.0"
          and bridge.get("decision") == "accepted_unchanged_source_only",
          "UNCHANGED_SOURCE_BRIDGE_KIND_REQUIRED")
    _extf45_need("reviewed_application_scoped_RSL" not in source_profile,
          "AFFECTED_RSL_CONTAINER_REQUIRES_AFFECTED_BRIDGE")


def _extf45_inspect_extf45_affected_source_candidate(*, object_identity, canonical_slot_id,
                                            mode_id, workflow_path, raw_by_key):
    """Return exact signed source facts, never current scientific qualification.

    raw_by_key contains already retained original bytes. Keys/paths are not
    selectors: every input is chosen using the fixed independent acceptance
    pin. Decimal parsing preserves the original profile's numeric precision.
    Old dossier preservation reuses Root's exact accepted check; it is not
    rerun and no external dossier path is dereferenced here.
    """
    base = {"schema_version": "mas-extf45-affected-source-facts/0.1-source-candidate",
            **_extf45_NO_GRANTS}
    try:
        _extf45_need(object_identity == _extf45_IDENTITY and canonical_slot_id == _extf45_SLOT,
              "EXTF45_EXACT_OBJECT_IDENTITY_SLOT_REQUIRED")
        _extf45_need(mode_id == "material_mode" and workflow_path in ("path_a", "path_b"),
              "EXTF45_EXACT_MODE_PATH_REQUIRED")
        raws = tuple(raw_by_key.values())
        selected = {role: _extf45_read(raws, role) for role in _extf45_INPUTS}
        docs = {role: json.loads(raw, parse_float=Decimal)
                for role, raw in selected.items() if role != "contract"}
        bridge, accepted = docs["bridge"], docs["root_acceptance"]
        profile, payload = docs["profile"], docs["payload"]
        review, subject = docs["review"], docs["subject"]
        _extf45_need(accepted["schema_version"] == "structure-actual-affected-source-bridge-issuance/1.0"
              and accepted["decision"] == "ROOT_ACCEPTED_EXACT_SIGNED_EXTF45_AFFECTED_SOURCE_BRIDGE"
              and _extf45_ref_pin(accepted["bridge"]) == _extf45_INPUTS["bridge"][1:]
              and accepted["actual_bridge_schema_and_affected_review_join"] == "PASS"
              and accepted["unchanged_source_science_rechecks"] == 0,
              "EXTF45_INDEPENDENT_ROOT_ACCEPTANCE_JOIN")
        _extf45_need(all(accepted[field] is False for field in
                  ("current_pointer_activated", "external_registration_created",
                   "formal_release_created", "scientific_use_granted", "new_human_signature_created")),
              "EXTF45_SOURCE_ACCEPTANCE_IS_NOT_RUNTIME_GRANT")
        _extf45_need(bridge["schema_version"] == "structure-common-env-affected-source-bridge-acceptance/1.0"
              and bridge["decision"] == "accepted_affected_source_after_final_review"
              and bridge["object_identity"] == _extf45_IDENTITY and bridge["canonical_slot_id"] == _extf45_SLOT
              and bridge["release_id"] == _extf45_RELEASE_ID and bridge["source_use_pointer"] == _extf45_SOURCE_POINTER
              and bridge["reviewed_subject_pointer"] == "/submitted_content"
              and bridge["scientific_use_granted"] is False
              and bridge["new_human_signature_created"] is False,
              "EXTF45_AFFECTED_BRIDGE_REQUIRED")
        for role, field in (("profile", "source_profile"), ("payload", "source_payload"),
                            ("review", "final_human_review"), ("subject", "submitted_review_subject")):
            _extf45_need(_extf45_ref_pin(bridge[field]) == _extf45_INPUTS[role][1:], "EXTF45_BRIDGE_PIN_JOIN:" + role)
        _extf45_need(profile["identity"] == {"database_version": "1.0.0", "mode": "material_mode",
                                      "namespace": "kit-col-base-v1", "permanent_id": "M-EW-EXTF-001"}
              and _extf45_ref_pin(profile["source_record"]) == _extf45_ref_pin(bridge["current_record"]),
              "EXTF45_PROFILE_IDENTITY_SOURCE_JOIN")
        container = profile["reviewed_application_scoped_RSL"]
        _extf45_need(set(container) == {"schema_version", "submitted_content", "final_human_review",
                                "submitted_review_subject", "scientific_subject_sha256", "review_id", "signature_id"}
              and container["schema_version"] == "col-reviewed-application-scoped-rsl/1.0",
              "EXTF45_EXACT_RSL_CONTAINER")
        _extf45_need(payload["schema_version"] == "col-common-env-reviewed-source-bridge/0.5-source-candidate"
              and payload["mode_id"] == "material_mode" and payload["object_identity"] == _extf45_IDENTITY
              and payload["canonical_slot_id"] == _extf45_SLOT
              and _extf45_ref_pin(payload["environment"]["source_profile"]) == _extf45_INPUTS["profile"][1:]
              and payload["environment"]["service_life_pointer"] == _extf45_SERVICE_LIFE_POINTER
              and payload["environment"]["common_env_pointer"] == "/common_ENV"
              and payload["environment"]["source_lcia_pointer"] == "/source_LCIA_method_binding"
              and payload["external_dossier_policy"]["qualification_created"] is False
              and payload["external_dossier_policy"]["runtime_external_dossier_dereference_allowed"] is False,
              "EXTF45_EXPLICIT_SELECTED_SOURCE_POINTERS")
        content = container["submitted_content"]
        content_raw = (json.dumps(content, ensure_ascii=False, sort_keys=True,
                                  separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        _extf45_need(_extf45_pin(content_raw) == (3503, _extf45_SUBJECT_SHA256)
              and content == subject["submitted_content"] == review["subject"]["exact_submitted_content"]
              and subject["submitted_content_sha256"] == _extf45_SUBJECT_SHA256,
              "EXTF45_EXACT_SIGNED_SCIENTIFIC_CONTENT")
        for doc in (bridge, container):
            _extf45_need(doc["review_id"] == _extf45_REVIEW_ID and doc["signature_id"] == _extf45_SIGNATURE_ID
                  and doc["scientific_subject_sha256"] == _extf45_SUBJECT_SHA256,
                  "EXTF45_ACTUAL_REVIEW_SIGNATURE_JOIN")
        _extf45_need(_extf45_ref_pin(container["final_human_review"]) == _extf45_INPUTS["review"][1:]
              and _extf45_ref_pin(container["submitted_review_subject"]) == _extf45_INPUTS["subject"][1:]
              and review["schema_version"] == "col-scoped-unified-final-human-review/1.0"
              and review["final_decision"] == "accepted_with_explicit_scope_limits"
              and review["review_id"] == _extf45_REVIEW_ID
              and review["signature_event"]["signature_id"] == _extf45_SIGNATURE_ID
              and review["signature_event"]["event_count"] == 1
              and review["signature_event"]["scientific_subject_sha256"] == _extf45_SUBJECT_SHA256
              and review["subject"]["submitted_content_bytes"] == 3503,
              "EXTF45_SINGLE_EXISTING_FINAL_REVIEW_JOIN")
        life = content["service_life_candidate"]
        _extf45_need(life["reference"] == "335.314.25" and life["source_numeric_value_years"] == 45
              and life["unit_source_native"] == "Jahre" and life["sheet"] == "KG 300"
              and life["range"] == "A90:D90" and life["unit_source_cell"] == "C3"
              and life["measured_actual_product_lifetime_years"] is None
              and life["minimum_years"] is None and life["no_unit_conversion"] is True,
              "EXTF45_NOMINAL_45_YEAR_SOURCE_ONLY")
        return {**base, "status": "source_facts_compatible_not_current",
                "reason": "FORMAL_RELEASE_CURRENT_OWNER_APPLICABILITY_AND_SCHEDULE_NOT_DELIVERED",
                "object_identity": copy.deepcopy(_extf45_IDENTITY), "canonical_slot_id": _extf45_SLOT,
                "mode_id": mode_id, "workflow_path": workflow_path,
                "source_profile_binding": _extf45_ref("profile"), "affected_bridge_binding": _extf45_ref("bridge"),
                "root_acceptance_binding": _extf45_ref("root_acceptance"), "source_payload_binding": _extf45_ref("payload"),
                "service_life_source": copy.deepcopy(life), "service_life_pointer": _extf45_SERVICE_LIFE_POINTER,
                "conditions_and_limits": copy.deepcopy(content["conditions_and_limits"]),
                "excluded_claims": copy.deepcopy(content["excluded_claims"]),
                "common_env_source": {"profile": _extf45_ref("profile"), "json_pointer": "/common_ENV",
                                      "preservation_check_reused_from": _extf45_ref("root_acceptance")},
                "old_service_life_used_as_fallback": False, "source_planning_is_instance_schedule": False,
                "replacement_schedule": None, "new_result": None, "current_owner_binding": None,
                "release_binding": None, "historical_path_a_fallback_used": False}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        return {**base, "status": "unavailable", "reason": str(error),
                "historical_path_a_fallback_used": False, "old_service_life_used_as_fallback": False}


G28_POLICY_PIN = (72746, 'f8fd6ea37767bd25047aef23be109d6ab70ce9b411fcc99f3a19744132060c24')
G28_PATH_PIN = (27653, '37c13ca8379152eb3496c40f589755a6c5c46526c9e3d53227ab3e41baca57ad')
G28_STATE = 'state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938'
G28_MEMBER_PIN = (1613, '3db549ba360b1b5d37339f819c834144876e8a6e7c47398c93438f6bdf13a66e')
G28_REGISTRATION_PIN = (3075, '928ae4a07378f6628bdf45b6b323bfcb651f3b4fbec1e409b94128c80e62135f')


def _is_affected_extf45(facts):
    return (facts.get('source_use_kind') == 'extf45_application_scoped_nominal_45' and
            facts.get('object_identity') == _extf45_IDENTITY and
            facts.get('slot') == _extf45_SLOT and
            _ref_pin(facts['subject_profile_binding']) == _extf45_INPUTS['profile'][1:])


def _expected_shared_policy_pins(facts):
    expected = (G28_POLICY_PIN, G28_PATH_PIN) if _is_affected_extf45(facts) else (POLICY_PIN, PATH_PIN)
    return (_ref_pin(facts['policy_pin']), _ref_pin(facts['path_contract_pin'])) == expected


def _expected_current_shared_binding(facts, binding):
    expected = (G28_STATE, 28) if _is_affected_extf45(facts) else (G23_STATE, 23)
    current = binding['current_binding']
    return (current['state_id'], current['generation']) == expected and _expected_shared_policy_pins(facts)


_legacy_shared_inspect = inspect_shared_source_exception_candidate
_legacy_shared_owner_join = require_current_shared_exception_candidate


def _affected_profile_selected(obj):
    """Dispatch by the actual native-object profile pin, never a caller flag."""
    for module in ('A1-A3', 'C4'):
        ref = obj.get('factors', {}).get(module, {}).get('native_source_binding', {}).get('profile_ref', {})
        if ref.get('sha256') == _extf45_INPUTS['profile'][2]:
            return True
    return False


def _inspect_g28_extf45(*, instance, workflow_path, profile, obj, raw_by_key):
    base = {'schema_version': 'mas-shared-source-exception-facts/0.1-source-candidate', **NO_GRANTS}
    try:
        raws = tuple(raw_by_key.values())
        policy = _pointer(_read(raws, G28_POLICY_PIN), POLICY_POINTER)
        path = _read(raws, G28_PATH_PIN)
        link = path['shared_environmental_module_event_semantics']['admission']['source_label_exception_policy']
        _need(link['json_pointer'] == POLICY_POINTER and
              _ref_pin(link['contract_candidate']) == G28_POLICY_PIN and
              link['requires_activated_policy_and_separate_qualified_release_and_project_admission'] is True and
              link['old_Path_A_only_exception_satisfies_shared_scope'] is False,
              'G28_EXPLICIT_SHARED_POLICY_PATH_JOIN')
        _need(instance['object_identity'] == _extf45_IDENTITY and
              instance.get('material_slot_id') == _extf45_SLOT,
              'G28_EXACT_EXTF_IDENTITY_SLOT')
        selected = [item for item in policy['items'] if item['object_identity'] == instance['object_identity']]
        _need(len(selected) == 1, 'G28_ONE_EXACT_SOURCE_ITEM')
        item = selected[0]
        _need(instance.get('source_identity') == item['source_identity'], 'G28_EXACT_SOURCE_UUID_VERSION')
        _need(workflow_path in ('path_a', 'path_b') and profile.get('mode_id') == 'material_mode' and
              profile.get('study_period_years') == 50 and
              profile.get('quantity_method') == 'native_volume_times_intensity',
              'G28_EXACT_PATH_MODE_PERIOD_NATIVE_QUANTITY')
        facts = _extf45_inspect_extf45_affected_source_candidate(
            object_identity=instance['object_identity'], canonical_slot_id=instance['material_slot_id'],
            mode_id=profile['mode_id'], workflow_path=workflow_path, raw_by_key=raw_by_key)
        _need(facts['status'] == 'source_facts_compatible_not_current', facts['reason'])
        binding = item['reviewed_source_use_binding']
        _need(_ref_pin(binding['source_profile']) == _extf45_INPUTS['profile'][1:] and
              _ref_pin(binding['subject_specific_bridge_acceptance']) == _extf45_INPUTS['bridge'][1:] and
              _ref_pin(binding['evidence']['EXTF45_FINAL_HUMAN_REVIEW_R1']) == _extf45_INPUTS['review'][1:] and
              _ref_pin(binding['evidence']['EXTF45_SUBMITTED_REVIEW_SUBJECT_R1']) == _extf45_INPUTS['subject'][1:] and
              binding['review_id'] == _extf45_REVIEW_ID and binding['signature_id'] == _extf45_SIGNATURE_ID and
              binding['submitted_content_sha256'] == _extf45_SUBJECT_SHA256 and
              binding['service_life_pointer'] == _extf45_SERVICE_LIFE_POINTER and
              binding['conditional_planning_pointer'] is None and
              binding['previous_uninsulated_RSL_and_planning_binding']['fallback_allowed'] is False,
              'G28_AFFECTED_REVIEW_PROFILE_BRIDGE_RSL_JOIN')
        release = item['exact_new_release_binding']
        _need(release['release_id'] == _extf45_RELEASE_ID and
              _ref_pin(release['member']) == G28_MEMBER_PIN and
              _ref_pin(release['external_registration']) == G28_REGISTRATION_PIN and
              release['scientific_use_granted'] is False, 'G28_EXACT_REGISTERED_STATIC_RELEASE_JOIN')
        source_profile = _read(raws, _extf45_INPUTS['profile'][1:])
        common, coverage = source_profile['common_ENV'], source_profile['native_volume_consumer_mapping']['C_coverage']
        _need(obj.get('selected_C_modules') == common['selected_C_modules'] == ['C4'] and
              obj.get('C_coverage') == coverage and coverage['process_relationship'] == 'single' and
              coverage['source_selection_ref'] is None, 'G28_NATIVE_C_COVERAGE_JOIN')
        rows = {}
        for module in ('A1-A3', 'C4'):
            factor = obj['factors'][module]
            native_binding = factor['native_source_binding']
            native = native_binding['validated_native_factor']
            selected_factor = common['factors'][module]['selected_factor']
            _need(_ref_pin(native_binding['profile_ref']) == _extf45_INPUTS['profile'][1:] and
                  _ref_pin(native_binding['source_record_pin']) == _ref_pin(source_profile['source_record']) and
                  native_binding['permanent_material_id'] == 'M-EW-EXTF-001' and
                  native_binding['selected_C_modules'] == ['C4'], 'G28_EXACT_NATIVE_PROFILE_JOIN:' + module)
            _need(factor['status'] == 'available' and factor['raw_unit'] == native['raw_unit'] == 'kgCO2eq/m3' and
                  Decimal(str(factor['value'])) == Decimal(str(selected_factor['value'])) ==
                  Decimal(str(native['value_original_literal'])) and
                  native['source_module'] == module and native['factor_arithmetic_performed'] is False and
                  native['origin'] == selected_factor['origin'], 'G28_UNCHANGED_NATIVE_FACTOR_JOIN:' + module)
            for field in ('dataset_uuid', 'dataset_version', 'reference_flow', 'scenario'):
                _need(native['source_ref'][field] == selected_factor[field], 'G28_NATIVE_SOURCE_JOIN:' + module + ':' + field)
            _need(native['source_ref']['dataset_uuid'] == item['source_identity']['record_id'] and
                  native['source_ref']['dataset_version'] == item['source_identity']['version'],
                  'G28_POLICY_NATIVE_SOURCE_JOIN')
            rows[module] = copy.deepcopy(common['factors'][module]['source_rows'][0]['row'])
        for module in ('C3', 'D'):
            selected_factor = common['factors'][module]['selected_factor']
            _need(selected_factor['state'] == 'not_declared' and selected_factor['value'] is None and
                  obj['factors'][module]['status'] == 'not_declared' and obj['factors'][module]['value'] is None,
                  'G28_NOT_DECLARED_MUST_NOT_BECOME_ZERO:' + module)
        return {**base, **facts, 'schema_version': base['schema_version'],
                'source_use_kind': 'extf45_application_scoped_nominal_45',
                'policy_id': policy['policy_id'], 'policy_status': policy['status'],
                'policy_pin': {'bytes': G28_POLICY_PIN[0], 'sha256': G28_POLICY_PIN[1]},
                'policy_pointer': POLICY_POINTER,
                'path_contract_pin': {'bytes': G28_PATH_PIN[0], 'sha256': G28_PATH_PIN[1]},
                'slot': instance['material_slot_id'], 'source_identity': copy.deepcopy(item['source_identity']),
                'selected_C_modules': ['C4'], 'source_review': copy.deepcopy(binding),
                'reviewed_native_rows': rows, 'conditional_source_planning': None,
                'subject_profile_binding': facts['source_profile_binding'],
                'subject_specific_bridge_binding': facts['affected_bridge_binding'],
                'C_coverage_source_binding': {'profile': facts['source_profile_binding'],
                                             'json_pointer': '/native_volume_consumer_mapping/C_coverage'},
                'policy_method_label': item['native_factor']['method_source_label'],
                'reviewed_method_label': rows['A1-A3']['Method or source A2 marker'],
                'cross_method_or_formal_LCIA_equivalence_inferred': False,
                'profile_bridge_join': 'exact_affected_source_only_not_current_project_use'}
    except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
        return {**base, 'status': 'unavailable', 'reason': str(error),
                'historical_path_a_fallback_used': False, 'old_service_life_used_as_fallback': False}


def inspect_shared_source_exception_candidate(*, instance, workflow_path, profile, obj, raw_by_key):
    if _affected_profile_selected(obj):
        return _inspect_g28_extf45(instance=instance, workflow_path=workflow_path,
                                 profile=profile, obj=obj, raw_by_key=raw_by_key)
    return _legacy_shared_inspect(instance=instance, workflow_path=workflow_path,
                                 profile=profile, obj=obj, raw_by_key=raw_by_key)


def require_current_shared_exception_candidate(facts, *, binding, selected_record_raw,
                                                request_raw, profile, obj, evidence_raws):
    # Reuse the existing normal owner gate: fixed selected request and original
    # Store, complete retained references, admitted own bridge, schedule/context
    # and project-use decision. No new grant, selector or callback is introduced.
    result = _legacy_shared_owner_join(facts, binding=binding, selected_record_raw=selected_record_raw,
        request_raw=request_raw, profile=profile, obj=obj, evidence_raws=evidence_raws)
    if not _is_affected_extf45(facts):
        return result
    record = json.loads(selected_record_raw)
    retained = {(ref['bytes'], ref['sha256']) for ref in record['retained_input_refs']}
    accepted = {(ref['bytes'], ref['sha256']) for ref in record['owner_acceptance_refs']}
    raws = tuple(evidence_raws)
    for role, (_, size, digest) in _extf45_INPUTS.items():
        pin = size, digest
        _need(pin in retained, 'G28_AFFECTED_SOURCE_NOT_RETAINED:' + role)
        _read(raws, pin) if role != 'contract' else _extf45_read(raws, role)
    _need(G28_MEMBER_PIN in retained and G28_REGISTRATION_PIN in retained,
          'G28_EXACT_MEMBER_REGISTRATION_NOT_RETAINED')
    _read(raws, G28_MEMBER_PIN)
    _read(raws, G28_REGISTRATION_PIN)
    factor_ref = obj['factors']['A1-A3']['source_ref']
    _need(factor_ref['release_id'] == _extf45_RELEASE_ID and
          factor_ref['member_sha256'] == G28_MEMBER_PIN[1], 'G28_NEW_RELEASE_CANNOT_USE_OLD_MEMBER')
    life = obj['replacement_schedule']['service_life']
    _need(life['value_kind'] == 'exact_years' and life['exact_years'] == 45 and
          life['minimum_years'] is None, 'G28_NOMINAL_45_SCHEDULE_REQUIRED_NO_OLD_ZERO_B4')
    conditions = obj['project_use_conditions']
    _need(conditions == profile.get('project_use_conditions') and
          conditions.get('runtime_qualification_created') is False,
          'G28_PROJECT_CONDITIONS_MUST_MATCH_CONTEXT_AND_REMAIN_SCOPED')
    decision_pin = _ref_pin(conditions['project_use_decision_ref'])
    _need(decision_pin in accepted, 'G28_ACTUAL_PROJECT_USE_NOT_OWNER_ACCEPTED')
    result['source_use_kind'] = facts['source_use_kind']
    result['nominal_source_is_measured_product_lifetime'] = False
    result['source_planning_used_as_instance_schedule'] = False
    return result
