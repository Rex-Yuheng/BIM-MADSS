"""User-facing Dynamo entry; only explicit Manual operations access Revit.

The graph retains this exact file. The pre-existing MAS retained-file primitive
and each new implementation file below are also exact-pinned and held through
the operation. No model/Store/LLM access occurs on import or content preflight.
"""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import types

RUNTIME_RELATIVE = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1"
INPUTS_PIN = {"relative_path": RUNTIME_RELATIVE + "/mas/path_b_start_freeze_r1/inputs.py", "bytes": 31121,
              "sha256": "91f61fe6366aadad2c1618c2bc2a69ca060386a187a44c93bcbaee5c3b51f5be"}
CODE_PINS = {'project_clients': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/project_clients.py', 'bytes': 48250, 'sha256': 'cf885afefcd8344d121b86f5a094fd20555ea82f7534cc255d42ddf517581a66'}, 'process_identity': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/process_identity.py', 'bytes': 31509, 'sha256': '2cb7c83e586b49f142b1dc4e77dccdb6d63bc9d86ad29fac96f4db7d43c16dac'}, 'standalone_core': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/standalone_core.py', 'bytes': 96796, 'sha256': 'aeab90e599cd97e2bccbfb9465f7131c2eb9c8284fec2b189d2b1d9dd9b925e5'}, 'contracts': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/canonical_host_contracts.py', 'bytes': 9821, 'sha256': 'f5104ebe6619761449bd27b0c3e1bb7f41880367d36d5e3d426ef2b45217a3a7'}, 'host': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/host.py', 'bytes': 23186, 'sha256': 'ea69367e934c7ca9d950932b53bfdf89feea73f3a65872d3073f85f88c9aa5c2'}, 'canonical_identity': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/canonical_identity.py', 'bytes': 6951, 'sha256': '7f417036c48ea3a09dc7df98893e0fee18890c31ec1b74cf2f6a14b2e8cda884'}, 'canonical_capture': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/canonical_capture.py', 'bytes': 36398, 'sha256': '0558bc9331bd544a075f5699cd1e92baf79132277a314e3d63bb0645568cdf0e'}, 'native_entry': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/native_entry.py', 'bytes': 917, 'sha256': '9d1f6dc10a123925c1ffa849e74a5331dd47e98b8489044f7ad92650ba3aa037'}, 'canonical_binding_transport': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/canonical_binding_transport.py', 'bytes': 7252, 'sha256': '0314e7cb9f4e50722d70eea157c271bb9f9042b7d236e3eb74ee374ebd890a94'}, 'material_library_transport': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/material_library_transport.py', 'bytes': 24784, 'sha256': 'b7df75d544a09fa61e6519ccb43ea8c820bd0c28855d3b529b1ea399ac5425ed'}, 'material_library_ui': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/material_library_ui.py', 'bytes': 8782, 'sha256': '1f176da8d0a218992dc363945e9685c811a8624ba536054d5036e8fb4e930c44'}, 'canonical_capture_transport': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/canonical_capture_transport.py', 'bytes': 37131, 'sha256': '25cf3b4da3a9bc192fbc0911c402d75f1b6d6c45e0b32c11d3b3bf397961c820'}, 'native_guard': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/host_lifecycle/native_guard.py', 'bytes': 23441, 'sha256': '9f6289e71636c858a8a192202ba0a8b83a5715db1289d9e2005c91e5c3a693f7'}, 'saved_display': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/host_lifecycle/saved_display.py', 'bytes': 67717, 'sha256': 'c7a3c6d1006089b13a2a41462b79e14bd505a57bf4f1a83864833b6ede4e6d54'}, 'adapter': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/host_lifecycle/adapter.py', 'bytes': 33892, 'sha256': '64e3b844f692acdd3b0774903a086ddb74556a493f38e63a6f747005b62ee296'}, 'installation_instance': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/installation_instance.py', 'bytes': 39665, 'sha256': '972079bf29300f694acbf96eb009ab6f0e19885846566495ea6c15f9f4b0d91b'}, 'capture_selection': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/capture_selection.py', 'bytes': 49233, 'sha256': '49b6603ec5e868140ca20d917ab081541b643760327daf1275488c68adb2a28f'}, 'building_facade_capture': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/unified21_identity_r1/building_facade_capture.py', 'bytes': 61202, 'sha256': '986875c5dcc8cadfe69c48550c7eaf27ca1c17f329fc27f1dc9ebc180fcd38a7'}, 'capture_selection_ui': {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/capture_selection_ui.py', 'bytes': 36591, 'sha256': '8bcdff4609b0c805e8ddb282175f9dc859d34067337ee9575ad53d032390ee22'}}
ARTIFACT_PINS = {
    "source": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/PayloadString.cs", "bytes": 1135,
        "sha256": "528c39200219123c621d1ac3bcc5e6240ac18fa6e0edd7f0357167b53f6e79d5"},
    "dll": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/MAS.Revit2026.NativePayloadStorage.R5.dll", "bytes": 3072,
        "sha256": "03c95762c7ce2a55b263cd97a85ecac1ccdde0774fbbd21628c19e3a4519d918"},
    "build": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/BUILD_R5.json", "bytes": 3917,
        "sha256": "31880eb8651d70db45e3363aad7e7495044828759a25ef48d96eaa428898993e"},
    "build_script": {"relative_path": RUNTIME_RELATIVE + "/dynamo/material_binding_capture_r5/native/build_helper.ps1", "bytes": 9964,
        "sha256": "93856ce5ac03adee4cf9e57c2919bfe924bb2e55404c2a04b7d663298d187081"}
}
HELPER_FULL_NAME = "MAS.Revit2026.NativePayloadStorage.R5, Version=1.0.0.5, Culture=neutral, PublicKeyToken=null"
HELPER_TYPE_NAME = "MAS.Revit2026.NativePayloadStorage.R5.PayloadString"
HELPER_MVID = "7d7d267e-7ad9-45e6-845b-c1fe7ea717bd"


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _release_binding_reads(client, intents, *, owner_endpoint, directory, output_name, primary_error):
    """Resource cleanup follows necessary original work and cannot replace it."""
    report = {"schema_version": "mas-canonical-binding-read-cleanup/1.0", "outcomes": [],
        "primary_error": None if primary_error is None else {
            "type": type(primary_error).__name__, "reason": str(primary_error)}}
    for path in sorted(intents):
        if primary_error is not None:
            outcome = {"status": "retained", "reason": "PRIMARY_OPERATION_FAILED_CONTINUE_EXACT_READ_INTENT"}
        else:
            try:
                outcome = client.release_read(owner_endpoint=owner_endpoint, intent_path=path)
            except Exception as error:
                outcome = {"status": "unavailable", "error_type": type(error).__name__, "reason": str(error),
                    "first_cause": None if error.__cause__ is None else str(error.__cause__)}
        report["outcomes"].append({"intent_filename": path.name, "cleanup": outcome})
    try:
        import uuid
        path = directory / (output_name[:-5] + ".binding-cleanup." + uuid.uuid4().hex + ".json")
        raw = json.dumps(report, sort_keys=True, ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
        with path.open("xb") as output:
            _need(output.write(raw) == len(raw), "BINDING_READ_CLEANUP_RECEIPT_SHORT_WRITE")
            output.flush()
            os.fsync(output.fileno())
        report["cleanup_receipt"] = {"filename": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    except Exception as error:
        report["cleanup_receipt_error"] = {"type": type(error).__name__, "reason": str(error)}
    return report


def _signature(value):
    # Match the existing retained-evidence primitive. On this Windows Python,
    # path stat's ctime is creation time while fstat's ctime is modification
    # time; their native file ID, link count, size and write time still agree.
    return (value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns)


def _capture_locator(directory, scope):
    identity = {key: scope[key] for key in ("project_id", "assessment_session_id", "native_document_unique_id")}
    raw = json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return directory / ("capture-current-" + hashlib.sha256(raw).hexdigest() + ".json")


def _capture_checkpoint(session, path, value):
    """One bounded original-operation locator, using the original JSON writer."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    session.modules["standalone_core"].backed_write(path, raw)
    _need(path.read_bytes() == raw, "NATIVE_CAPTURE_LOCATOR_READBACK_REQUIRED")


def _model_capture_not_submitted(current, scope, name):
    """Settle a model action only from its exact local pre-submission proof."""
    if (type(current) is not dict
            or set(current) != {'schema_version','status','scope','output_filename','capture_ref','submission_ref','first_error'}
            or current['schema_version'] != 'mas-native-capture-current/1.0'
            or current['status'] != 'terminal_not_submitted'
            or current['scope'] != {key:scope[key] for key in ('project_id','assessment_session_id')}
            or current['output_filename'] != name
            or current['capture_ref'] is not None or current['submission_ref'] is not None):
        return None
    first_error=current['first_error']
    if (type(first_error) is not dict or set(first_error) != {'type','reason'}
            or not all(type(value) is str and value for value in first_error.values())):
        return None
    return ['CAPTURE_NOT_SUBMITTED',{'first_error':first_error,'original_operation_pending':False}]


def _capture_preflight(session, directory, scope):
    session.replay()
    path = _capture_locator(directory, scope)
    if path.exists():
        current = json.loads(path.read_bytes())
        if current.get("status") not in ("terminal_saved", "terminal_not_submitted", "historical_unknown"):
            retained = _retained_capture_completion(session, directory, current)
            if retained is not None and (not _capture_refused(retained[1]['submission'],
                    session.reader.read(current['capture_ref'])) or
                    _capture_release_acknowledged(session.reader.read(current['capture_ref']),
                        (retained[1].get('capture_release') or {}).get('outcome') or {})):
                return
            error = ValueError("ORIGINAL_NATIVE_CAPTURE_PENDING_CONTINUE_EXACT_OPERATION_NO_RECAPTURE")
            error.pending_capture_receipts = current
            raise error


def _historical_owner_refusal(previous, current, request_id, outcome):
    """A previous Owner's unknown is history, never evidence of nonexecution."""
    return (type(previous) is dict and type(current) is dict
        and type(previous.get('owner_pid')) is int and previous['owner_pid'] > 0
        and type(previous.get('transport_instance_id')) is str and bool(previous['transport_instance_id'])
        and type(current.get('owner_pid')) is int and current['owner_pid'] > 0
        and type(current.get('transport_instance_id')) is str and bool(current['transport_instance_id'])
        and previous['transport_instance_id'] != current['transport_instance_id']
        and outcome.get('http_status') == 404 and outcome.get('continuation_action') == 'read'
        and outcome.get('owner_response') == dict(status='unknown', request_id=request_id,
            reason='ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT', retry_authorized=False))


def _migrate_native_window_locators(session, directory, scope, capture_locator, analysis_locator):
    """Carry forward only this document's exact legacy locator; preserve the original."""
    old_key = hashlib.sha256(json.dumps({k:scope[k] for k in ('project_id','assessment_session_id')},
        sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    for kind, target in (('capture', capture_locator), ('analysis', analysis_locator)):
        old = directory / (kind + '-current-' + old_key + '.json')
        if target.exists() or not old.exists(): continue
        raw = old.read_bytes(); record = json.loads(raw)
        if kind == 'capture':
            if not record.get('capture_ref') or not record.get('submission_ref'): continue
            packet, _ = _capture_original_pair(session, directory, {key:record[key] for key in ('capture_ref','submission_ref')})
            document_id = json.loads(packet)['assessment_scope']['native_document_unique_id']
        else:
            sha = record.get('command_sha256')
            _need(type(sha) is str and len(sha)==64 and all(c in '0123456789abcdef' for c in sha), 'ORIGINAL_ANALYSIS_LOCATOR_HASH_REQUIRED')
            original = json.loads((directory / ('analysis-' + sha + '.submission.json')).read_bytes())
            command = original['command']
            command_raw = json.dumps(command,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode() + b'\n'
            _need(hashlib.sha256(command_raw).hexdigest()==sha, 'ORIGINAL_ANALYSIS_COMMAND_CHANGED')
            document_id = command['accepted_model_ref']['scope']['native_document_unique_id']
        if document_id == scope['native_document_unique_id']:
            _capture_checkpoint(session, target, record)


def _detach_previous_owner_requests(session, directory, capture_locator, analysis_locator, owner_base):
    """Read exact old receipts, retain uncertainty, release only the window locator."""
    owner = session.project_connection.connection.receipt['host_binding']
    current_owner = {key: owner[key] for key in ('owner_pid', 'transport_instance_id')}
    client = session.modules['canonical_capture_transport']
    records = []
    capture = json.loads(capture_locator.read_bytes()) if capture_locator.exists() else None
    analysis = json.loads(analysis_locator.read_bytes()) if analysis_locator.exists() else None
    if capture and capture.get('status') == 'pending' and capture.get('capture_ref') and capture.get('submission_ref'):
        raw, original = _capture_original_pair(session, directory, {key:capture[key] for key in ('capture_ref','submission_ref')})
        packet = json.loads(raw)
        previous = {key: packet['host_binding'][key] for key in current_owner}
        if previous['transport_instance_id'] == current_owner['transport_instance_id']: return []
        path = '/assessment/building-facades/capture' if packet['schema_version'] == 'mas-canonical-building-facade-native-capture/1.0' else '/assessment/capture'
        outcome = client.continue_capture(raw, owner_endpoint=original['continuation']['endpoint'].removesuffix('/project-lifecycle/operation-read') + path,
            outcome=original, replay=session.replay, recovery_owner_identity=current_owner,
            recovery_owner_endpoint=owner_base + path)
        if not _historical_owner_refusal(previous, current_owner, packet['request_id'], outcome): return []
        records.append((capture_locator, capture, outcome))
    if analysis and analysis.get('status') == 'pending':
        sha = analysis.get('command_sha256')
        _need(type(sha) is str and len(sha) == 64 and all(c in '0123456789abcdef' for c in sha), 'ORIGINAL_ANALYSIS_LOCATOR_HASH_REQUIRED')
        original = json.loads((directory / ('analysis-' + sha + '.submission.json')).read_bytes())
        raw = json.dumps(original['command'], sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode() + b'\n'
        _need(hashlib.sha256(raw).hexdigest() == sha, 'ORIGINAL_ANALYSIS_COMMAND_CHANGED')
        previous = original['owner_identity']
        if previous['transport_instance_id'] == current_owner['transport_instance_id']: return []
        outcome = client.continue_analysis(raw, owner_endpoint=original['owner_endpoint'], owner_identity=previous,
            outcome=original['outcome'], replay=session.replay, recovery_owner_identity=current_owner,
            recovery_owner_endpoint=owner_base + '/assessment/analyze')
        if not _historical_owner_refusal(previous, current_owner, original['command']['request_id'], outcome): return []
        records.append((analysis_locator, analysis, outcome))
    retained = []
    for locator, original, outcome in records:
        raw = locator.read_bytes()
        _need(json.loads(raw) == original, 'ORIGINAL_WINDOW_LOCATOR_CHANGED')
        archive = directory / (locator.stem + '.historical.' + hashlib.sha256(raw).hexdigest() + '.json')
        if archive.exists(): _need(archive.read_bytes() == raw, 'HISTORICAL_WINDOW_LOCATOR_CONFLICT')
        else:
            with archive.open('xb') as stream:
                _need(stream.write(raw) == len(raw), 'HISTORICAL_WINDOW_LOCATOR_SHORT_WRITE')
                stream.flush(); os.fsync(stream.fileno())
        record = {**original, 'status': 'historical_unknown', 'historical_locator': archive.name,
            'original_outcome': 'unknown', 'owner_read': outcome, 'observed_owner_identity': current_owner,
            'resubmit_authorized': False, 'connection_release_only': True}
        _capture_checkpoint(session, locator, record)
        retained.append(record)
    return retained


def _capture_saved(outcome, packet_raw):
    value = outcome.get("owner_response", {})
    packet = json.loads(packet_raw)
    if packet.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1'):
        import re
        scope = {**packet['assessment_scope'], 'snapshot_id': packet['snapshot_identity']['snapshot_id']}
        reference = value.get('accepted_model_ref', {}) if type(value) is dict else {}
        input_sha = reference.get('input_sha256', '')
        exact = (outcome.get('http_status') == 200 and type(value) is dict and
            value.get('status') == 'MODEL_ACCEPTED' and value.get('original_store_persisted') is True and
            value.get('request_id') == packet.get('request_id') == outcome.get('request_id') and
            value.get('scope') == reference.get('scope') == scope and re.fullmatch('[0-9a-f]{64}', input_sha) is not None and
            reference.get('preparation_id') == 'accepted-model-snapshot:' + input_sha and
            re.fullmatch('[0-9a-f]{64}', value.get('model_head_sha256', '')) is not None and
            value.get('original_command_sha256') == hashlib.sha256(json.dumps(packet,
                ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest() and
            outcome.get('packet_sha256') == hashlib.sha256(packet_raw).hexdigest())
        if not exact:return False
        if value.get('schema_version') == 'mas-canonical-model-capture-committed-readback/1.0':
            origin = {key:packet['host_binding'].get(key) for key in ('owner_pid','transport_instance_id')}
            return (value.get('original_owner') == origin and value.get('original_http_status') == 503
                and re.fullmatch('[0-9a-f]{64}', value.get('original_response_sha256', '')) is not None
                and value.get('immutable_model_readback_verified') is True and value.get('read_only_reconciliation') is True
                and value.get('old_request_replayed') is False and value.get('publication_outcome') == 'unverified')
        return (value.get('schema_version') == 'mas-canonical-model-capture-result/1.0'
            and all(value.get(key) is False for key in ('candidate_preparation_called', 'ENV_called', 'ECO_called', 'SOC_called'))
            and value.get('LLM_calls') == 0)
    if packet.get("schema_version") == "mas-canonical-building-facade-native-capture/1.0":
        return (outcome.get("http_status") == 200 and type(value) is dict and
            value.get("schema_version") == "mas-canonical-building-facade-capture-result/1.0" and
            value.get("status") in ("PREPARED", "WAITING") and value.get("original_store_persisted") is True and
            value.get("request_id") == packet.get("request_id") == outcome.get("request_id") and
            value.get("scope") == packet.get("assessment_scope") and
            value.get("original_command_sha256") == hashlib.sha256(json.dumps(packet, ensure_ascii=False,
                sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest() and
            outcome.get("packet_sha256") == hashlib.sha256(packet_raw).hexdigest())
    base_scope = packet.get("assessment_scope")
    response_scope = value.get("scope") if type(value) is dict else None
    scope_matches = response_scope == base_scope
    if type(base_scope) is dict and type(response_scope) is dict and not scope_matches:
        wall = packet.get("observation", {}).get("wall", {})
        observation = packet.get("snapshot_identity", {}).get("semantic_observation_sha256")
        expected = {**base_scope, "schema_version": "mas-canonical-assessment-scope/1.0",
            "component_category": packet.get("component_category"),
            "component_instance_id": wall.get("unique_id"),
            "snapshot_id": "canonical-component-observation-sha256:" + str(observation)}
        scope_matches = (type(wall.get("unique_id")) is str and bool(wall["unique_id"])
            and type(observation) is str and len(observation) == 64 and response_scope == expected)
    return (outcome.get("http_status") == 200 and type(value) is dict and
            value.get("schema_version") == "mas-canonical-assessment-capture-result/1.0" and
            value.get("status") == "PREPARED" and value.get("original_store_persisted") is True and
            outcome.get("request_id") == packet.get("request_id") and
            outcome.get("packet_sha256") == hashlib.sha256(packet_raw).hexdigest() and
            scope_matches and
            type(value.get("input_sha256")) is str and len(value["input_sha256"]) == 64 and
            all(char in "0123456789abcdef" for char in value["input_sha256"]) and
            value.get("preparation_id") == "canonical-assessment-preparation:" + str(value.get("input_sha256")))


def _capture_refused(outcome, packet_raw):
    """Only the original Owner's exact rollback readback proves nonacceptance."""
    try:
        packet = json.loads(packet_raw); value = outcome['owner_response']
        scope = {**packet['assessment_scope'], 'snapshot_id': packet['snapshot_identity']['snapshot_id']}
        ref = value['unpublished_model_ref']
        hashed = lambda x: type(x) is str and len(x) == 64 and all(c in '0123456789abcdef' for c in x)
        canonical = lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True,
            separators=(',', ':'), allow_nan=False).encode('utf-8')
        return (packet.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
            and outcome.get('http_status') == 200
            and value.get('schema_version') == 'mas-canonical-model-capture-rollback-readback/1.0'
            and value.get('status') == 'NOT_ACCEPTED'
            and value.get('request_id') == outcome.get('request_id') == packet['request_id']
            and outcome.get('packet_sha256') == hashlib.sha256(packet_raw).hexdigest()
            and value.get('original_owner') == {k: packet['host_binding'][k] for k in ('owner_pid','transport_instance_id')}
            and value.get('original_command_sha256') == hashlib.sha256(canonical(packet)).hexdigest()
            and value.get('original_http_status') == 422 and hashed(value.get('original_response_sha256'))
            and value.get('scope') == ref.get('scope') == scope and hashed(ref.get('input_sha256'))
            and ref.get('preparation_id') == 'accepted-model-snapshot:' + ref['input_sha256']
            and value.get('original_store_persisted') is False
            and value.get('read_only_reconciliation') is True and value.get('old_request_replayed') is False)
    except (KeyError, TypeError, ValueError):
        return False


def _capture_original_pair(session, directory, request):
    _need(type(request) is dict and set(request) == {"capture_ref", "submission_ref"},
        "NATIVE_CAPTURE_CONTINUATION_EXACT_REFS_REQUIRED")
    prefix = directory.relative_to(session.root).as_posix() + "/"
    capture_ref, submission_ref = request["capture_ref"], request["submission_ref"]
    _need(type(capture_ref) is dict and type(submission_ref) is dict and
        type(capture_ref.get("relative_path")) is str and capture_ref["relative_path"].startswith(prefix) and
        all(token not in capture_ref["relative_path"][len(prefix):] for token in ("/", "\\", "..")) and
        capture_ref["relative_path"].endswith(".json") and
        submission_ref.get("relative_path") == capture_ref["relative_path"][:-5] + ".submission.json",
        "NATIVE_CAPTURE_CONTINUATION_ORIGINAL_OUTPUT_PAIR_REQUIRED")
    packet = session.reader.read(capture_ref)
    original = json.loads(session.reader.read(submission_ref))
    _need(original.get("capture_ref") == capture_ref and original.get("persisted_packet_filename") ==
        Path(capture_ref["relative_path"]).name, "NATIVE_CAPTURE_CONTINUATION_ORIGINAL_RECEIPT_REQUIRED")
    return packet, original


def _remember_native_capture(session, directory, requests, command_id, capture_kind='model'):
    """Retain the exact packet/intent pair; the intent has no self-reference."""
    _need(capture_kind in ('model','facades'),'EXACT_NATIVE_CAPTURE_KIND_REQUIRED')
    path = directory / (command_id + '.' + capture_kind + '.submission.json')
    if not path.exists():
        return
    raw = path.read_bytes()
    original = json.loads(raw)
    refs = {'capture_ref': original.get('capture_ref'), 'submission_ref': {
        'relative_path': path.relative_to(session.root).as_posix(),
        'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}}
    _capture_original_pair(session, directory, refs)
    requests[command_id] = refs


def _retained_capture_completion(session, directory, current):
    """Settle only this client's already-saved receipt, never an old Owner lifetime."""
    if not current.get("capture_ref") or not current.get("submission_ref"):
        return None
    request = {key: current[key] for key in ("capture_ref", "submission_ref")}
    packet, original = _capture_original_pair(session, directory, request)
    parsed = json.loads(packet)
    continuation = original.get("continuation", {})
    endpoint = continuation.get("endpoint", "")
    path = "/assessment/building-facades/capture" if parsed.get("schema_version") == "mas-canonical-building-facade-native-capture/1.0" else "/assessment/capture"
    expected = session.modules["canonical_capture_transport"].prepare_capture_outcome(packet,
        owner_endpoint=endpoint.removesuffix("/project-lifecycle/operation-read") + path)
    _need(all(original.get(key) == expected.get(key) for key in ("request_id", "packet_sha256", "continuation")),
        "NATIVE_RETAINED_CAPTURE_ORIGINAL_IDENTITY_REQUIRED")
    locator = _capture_locator(directory, parsed["assessment_scope"])
    _need(locator.exists(), "NATIVE_RETAINED_CAPTURE_LOCATOR_REQUIRED")
    saved_locator = json.loads(locator.read_bytes())
    _need(all(saved_locator.get(key) == current.get(key) for key in ("capture_ref", "submission_ref")),
        "NATIVE_CURRENT_CAPTURE_ORIGINAL_PACKET_CHANGED")
    original_scope = {key: parsed["assessment_scope"][key] for key in ("project_id", "assessment_session_id")}
    _need(saved_locator.get("scope") == original_scope and
        ("scope" not in current or current["scope"] == original_scope), "NATIVE_RETAINED_CAPTURE_LOCATOR_SCOPE_CHANGED")
    linked = saved_locator.get("response_ref")
    if linked:
        _need(Path(linked["relative_path"]).parent == Path(request["capture_ref"]["relative_path"]).parent,
            "NATIVE_RETAINED_RESPONSE_LOCAL_OUTPUT_REQUIRED")
        candidates = [directory / Path(linked["relative_path"]).name]
    else:
        # Legacy pending locators did not index their successful Continue receipt.
        # Reuse the original 32-response retention budget; never scan pool/Store.
        candidates = []
        for candidate in directory.glob("*.continued.json"):
            _need(len(candidates) < 32, "NATIVE_RETAINED_CAPTURE_RECEIPT_BUDGET_EXCEEDED")
            candidates.append(candidate)
        response = directory / (Path(request["capture_ref"]["relative_path"]).name[:-5] + ".response.json")
        if response.exists():
            candidates.append(response)
    matches, remaining_bytes = [], 32 * 1024 * 1024
    for candidate in candidates:
        _need(candidate.stat().st_size <= remaining_bytes,
            "NATIVE_RETAINED_CAPTURE_BOUNDED_RESPONSE_REQUIRED")
        raw = candidate.read_bytes()
        _need(len(raw) <= remaining_bytes, "NATIVE_RETAINED_CAPTURE_BOUNDED_RESPONSE_REQUIRED")
        remaining_bytes -= len(raw)
        reference = {"relative_path": candidate.relative_to(session.root).as_posix(), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}
        if linked:
            _need(reference == linked, "NATIVE_RETAINED_CAPTURE_RESPONSE_REF_CHANGED")
        _need(session.reader.read(reference) == raw, "NATIVE_RETAINED_CAPTURE_RESPONSE_READBACK_REQUIRED")
        outcome = json.loads(raw)
        if outcome.get("request_id") != original["request_id"] and outcome.get("capture_ref") != original["capture_ref"]:
            continue
        if not (_capture_saved(outcome, packet) or _capture_refused(outcome, packet)):
            continue
        _need(all(outcome.get(key) == original.get(key) for key in
            ("request_id", "packet_sha256", "capture_ref", "persisted_packet_filename", "continuation")),
            "NATIVE_RETAINED_CAPTURE_RESPONSE_BINDING_CHANGED")
        body = json.dumps(outcome["owner_response"], ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode("utf-8")
        _need(outcome.get("owner_response_sha256") == hashlib.sha256(body).hexdigest() and
            (_capture_saved(outcome, packet) or _capture_refused(outcome, packet)), "NATIVE_RETAINED_CAPTURE_SAVED_PROOF_REQUIRED")
        matches.append((outcome, reference))
    if not matches:
        return None
    _need(len({row[0]["owner_response_sha256"] for row in matches}) == 1,
        "NATIVE_RETAINED_CAPTURE_SAVED_RESPONSE_CONFLICT")
    # Copies of the same immutable Owner response do not create a new outcome.
    outcome, reference = min(matches, key=lambda row: row[1]["relative_path"])
    session.replay()
    refused = _capture_refused(outcome, packet)
    release = _retained_capture_release(session, directory, saved_locator, packet, outcome) if refused else None
    _capture_checkpoint(session, locator, {**saved_locator, "status":
        ('terminal_refused' if release is not None else 'pending') if refused else 'terminal_saved', "response_ref": reference})
    return [outcome["status"], {"submission": outcome, "response_ref": reference, "capture_release": release,
        "retained_response_consumed": True, "original_owner_release_not_attempted": True,
        "continued_original_capture": True, "native_capture_called": False, "capture_resubmitted": False}]


def _capture_release_acknowledged(packet, outcome):
    data=json.loads(packet);value=outcome.get('owner_response');continuation=outcome.get('continuation') or {};host=data.get('host_binding') or {}
    return (outcome.get('http_status')==200 and value=={'status':'released','request_id':data['request_id']}
        and outcome.get('request_id')==data['request_id'] and outcome.get('packet_sha256')==hashlib.sha256(packet).hexdigest()
        and outcome.get('continuation_action')=='release' and continuation.get('operation')=='unified_assessment_capture'
        and continuation.get('expected_owner_pid')==host.get('owner_pid')
        and continuation.get('expected_owner_session_id')==host.get('transport_instance_id'))


def _capture_owner_arguments(session, packet, outcome, owner_endpoint):
    data=json.loads(packet);host=data.get('host_binding') or {};connection=getattr(session,'project_connection',None)
    if connection is None:return {'owner_endpoint':owner_endpoint}
    current=connection.connection.receipt['host_binding'];binding=connection.connection.expected_binding
    _need(all(data['assessment_scope'].get(k)==binding.get(k) for k in ('project_id','assessment_session_id')),
        'ORIGINAL_CAPTURE_RECOVERY_CURRENT_PROJECT_SCOPE_REQUIRED')
    identity={k:current[k] for k in ('owner_pid','transport_instance_id')}
    original={k:host.get(k) for k in ('owner_pid','transport_instance_id')}
    if identity==original:return {'owner_endpoint':owner_endpoint}
    _need(data.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1','mas-canonical-building-facade-native-capture/1.0'),'EXACT_ORIGINAL_NATIVE_CAPTURE_RECOVERY_REQUIRED')
    endpoint=(outcome.get('continuation') or {}).get('endpoint','')
    _need(endpoint.startswith('http://127.0.0.1:') and endpoint.endswith('/project-lifecycle/operation-read'),
        'ORIGINAL_CAPTURE_CONTINUATION_ENDPOINT_REQUIRED')
    path='/assessment/building-facades/capture' if data.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0' else '/assessment/capture'
    return {'owner_endpoint':endpoint.removesuffix('/project-lifecycle/operation-read')+path,
        'recovery_owner_identity':identity,'recovery_owner_endpoint':owner_endpoint}


def _capture_readback_matches(packet, original, observed, client=None):
    if _capture_refused(observed, packet):
        return _capture_refused(original, packet) and original['owner_response'] == observed['owner_response']
    if not _capture_saved(observed,packet):return False
    value=observed.get('owner_response') or {};base=original.get('owner_response') or {};proof=value.get('capture_recovery')
    if value.get('schema_version') == 'mas-canonical-model-capture-committed-readback/1.0':
        return _capture_saved(original,packet) and base == value
    prior=base.get('capture_recovery') or {};base={k:v for k,v in base.items() if k!='capture_recovery'}
    original_sha=prior.get('original_response_sha256',original.get('owner_response_sha256'))
    data=json.loads(packet)
    if data.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0':
        return (client is not None and client.capture_recovery_matches(data,observed)
            and {k:v for k,v in value.items() if k!='capture_recovery'}==base
            and (proof or {}).get('original_response_sha256')==original_sha)
    host=data.get('host_binding') or {};ref=base.get('accepted_model_ref') or {}
    return ({k:v for k,v in value.items() if k!='capture_recovery'}==base and proof=={
        'schema_version':'mas-canonical-model-capture-release-proof/1.0',
        'recovery_origin':{'owner_pid':host.get('owner_pid'),'transport_instance_id':host.get('transport_instance_id')},
        'original_command_sha256':hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest(),
        'original_response_sha256':original_sha,'accepted_model_ref':ref,
        'accepted_model_value_sha256':ref.get('input_sha256'),'immutable_model_readback_verified':True,
        'read_only_reconciliation':True,'old_request_replayed':False,'release_only':True})


def _retained_capture_release(session, directory, current, packet, outcome):
    ref=current.get('release_ref');pinned=ref is not None
    prefix=directory.relative_to(session.root).as_posix()+'/'
    if ref is None:
        intent=current.get('submission_ref') or {};name=Path(intent.get('relative_path','')).name
        if not name.endswith('.submission.json'):return None
        path=directory/(name[:-5]+'.capture-release.json')
        if not path.exists():return None
        raw=path.read_bytes();_need(len(raw)<=262144,'BOUNDED_ORIGINAL_CAPTURE_RELEASE_REQUIRED')
        ref={'relative_path':path.relative_to(session.root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    _need(type(ref) is dict and type(ref.get('relative_path')) is str and ref['relative_path'].startswith(prefix)
        and all(token not in ref['relative_path'][len(prefix):] for token in ('/','\\','..'))
        and ref['relative_path'].endswith('.capture-release.json'),'ORIGINAL_CAPTURE_RELEASE_OUTPUT_REF_REQUIRED')
    release=json.loads(session.reader.read(ref))
    if not _capture_release_acknowledged(packet,release):
        _need(not pinned,'ORIGINAL_CAPTURE_RELEASE_RECEIPT_REQUIRED');return None
    if release.get('recovery_owner_identity') is not None:
        _need(_capture_readback_matches(packet,outcome,release.get('capture_readback') or {},client=session.modules['canonical_capture_transport']),
            'ORIGINAL_CAPTURE_RELEASE_OWNING_READBACK_REQUIRED')
    return {'outcome':release,'receipt':{'filename':Path(ref['relative_path']).name,'bytes':ref['bytes'],'sha256':ref['sha256']},
        'retained_release_consumed':True}


def _native_capture_release_pending(session, directory, current, document_id):
    if type(current) is not dict or current.get('status')!='terminal_saved':return False
    refs={key:current.get(key) for key in ('capture_ref','submission_ref')}
    packet,original=_capture_original_pair(session,directory,refs);data=json.loads(packet)
    if (data.get('schema_version') not in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
            or data.get('assessment_scope',{}).get('native_document_unique_id')!=document_id):return False
    if not current.get('response_ref'):return True
    outcome=json.loads(session.reader.read(current['response_ref']))
    return not _capture_saved(outcome,packet) or _retained_capture_release(session,directory,current,packet,outcome) is None


def _native_facade_release_pending(session, directory, current, document_id):
    if type(current) is not dict or current.get('status')!='terminal_saved':return False
    refs={key:current.get(key) for key in ('capture_ref','submission_ref')}
    packet,original=_capture_original_pair(session,directory,refs);data=json.loads(packet)
    if (data.get('schema_version')!='mas-canonical-building-facade-native-capture/1.0'
            or data.get('assessment_scope',{}).get('native_document_unique_id')!=document_id):return False
    _need(original.get('analysis_intent') is None,'FACADE_CAPTURE_MUST_NOT_START_ANALYSIS')
    if not current.get('response_ref'):return True
    outcome=json.loads(session.reader.read(current['response_ref']))
    return not _capture_saved(outcome,packet) or _retained_capture_release(session,directory,current,packet,outcome) is None


def _native_facade_result_state(session, directory, references, result):
    value=result[1] if type(result) is list and len(result)>1 and type(result[1]) is dict else result if type(result) is dict else {}
    status=result[0] if type(result) is list and result else value.get('status')
    if type(references) is not dict:
        if status in ('CLOSED_WITHOUT_CAPTURE','CANCELLED') or status=='BUILDING_FACADE_CAPTURE_UNAVAILABLE' and not value.get('pending_capture_receipts'):
            return 'not_started','Building facade scope was not captured. '+str(value.get('reason') or status)
        return 'unknown','The original facade operation remains unconfirmed; continue its exact receipts.'
    packet,original=_capture_original_pair(session,directory,references);data=json.loads(packet)
    _need(data.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0'
        and original.get('analysis_intent') is None,'EXACT_FACADE_CAPTURE_WITHOUT_ANALYSIS_REQUIRED')
    submission=value.get('submission') or {};release=(value.get('capture_release') or {}).get('outcome') or {}
    if _capture_saved(submission,packet) and _capture_release_acknowledged(packet,release):
        prepared=(submission.get('owner_response') or {}).get('status')=='PREPARED'
        return 'completed',('Facade area saved. Preview and save the model snapshot to include the facade measurements. ' if prepared else
            'Building facade scope saved with original quantity gaps. ')+'No analysis was started.'
    return 'unknown','The original facade capture or release remains unconfirmed; continue its exact receipts.'


def _facade_action_preflight(session, directory, scope):
    _capture_preflight(session,directory,scope)
    key=hashlib.sha256(json.dumps({k:scope[k] for k in ('project_id','assessment_session_id','native_document_unique_id')},
        sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    path=directory/('analysis-current-'+key+'.json')
    _need(not path.exists() or json.loads(path.read_bytes()).get('status')!='pending',
        'ORIGINAL_ANALYSIS_PENDING_CONTINUE_BEFORE_FACADE_SCOPE')


def _retained_selection_analysis(session, directory, accepted, path_id):
    key=hashlib.sha256(json.dumps({k:accepted['scope'][k] for k in ('project_id','assessment_session_id','native_document_unique_id')},
        sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    locator=directory/('analysis-current-'+key+'.json')
    if not locator.exists():return None
    current=json.loads(locator.read_bytes());sha=current.get('command_sha256')
    _need(type(sha) is str and len(sha)==64 and all(c in '0123456789abcdef' for c in sha),
        'EXACT_ORIGINAL_SELECTION_ANALYSIS_COMMAND_REQUIRED')
    original=json.loads((directory/('analysis-'+sha+'.submission.json')).read_bytes());command=original['command']
    raw=json.dumps(command,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()+b'\n'
    same_target=command.get('accepted_model_ref')==accepted and command.get('path_id')=='Path_'+path_id
    retained_scope=(command.get('accepted_model_ref') or {}).get('scope') or {}
    same_session=all(retained_scope.get(k)==accepted['scope'][k] for k in ('project_id','assessment_session_id'))
    _need(hashlib.sha256(raw).hexdigest()==sha and (same_target or same_session and current.get('status')!='pending'),
        'EXACT_ORIGINAL_SELECTION_ANALYSIS_SCOPE_REQUIRED')
    if current.get('status')=='historical_unknown':
        # Finish capture transport without reviving an isolated unknown analysis.
        archive_name=current.get('historical_locator')
        _need(type(archive_name) is str and Path(archive_name).name==archive_name,
            'EXACT_HISTORICAL_ANALYSIS_ARCHIVE_REQUIRED')
        archive_raw=(directory/archive_name).read_bytes();archived=json.loads(archive_raw)
        client=session.modules['canonical_capture_transport']
        expected=client.prepare_analysis_outcome(raw,owner_endpoint=original['owner_endpoint'],owner_identity=original['owner_identity'])
        observed=current.get('owner_read') or {}
        _need(archive_name==locator.stem+'.historical.'+hashlib.sha256(archive_raw).hexdigest()+'.json'
            and archived.get('status')=='pending' and archived.get('command_sha256')==sha
            and archived.get('request_id')==current.get('request_id')==command['request_id']
            and current.get('connection_release_only') is True and current.get('resubmit_authorized') is False
            and current.get('original_outcome')=='unknown'
            and all(observed.get(k)==expected[k] for k in ('request_id','packet_sha256','continuation'))
            and _historical_owner_refusal(original['owner_identity'],current.get('observed_owner_identity'),command['request_id'],observed),
            'EXACT_HISTORICAL_ANALYSIS_DETACHMENT_REQUIRED')
        if not same_target:return None
        return ['ANALYSIS_HISTORICAL_UNKNOWN',{'original_outcome':'unknown',
            'historical_locator':archive_name,'analysis_request_id':command['request_id'],
            'analysis_accepted_model_ref':accepted,'analysis_path_id':command['path_id'],
            'connection_release_only':True,'analysis_resubmitted':False}]
    if current.get('status')=='pending':return None
    _need(current.get('response_ref') is not None and current.get('release_ref') is not None,
        'ORIGINAL_SELECTION_ANALYSIS_ACKNOWLEDGEMENT_REQUIRED')
    client=session.modules['canonical_capture_transport'];outcome=json.loads(session.reader.read(current['response_ref']))
    expected=client.prepare_analysis_outcome(raw,owner_endpoint=original['owner_endpoint'],owner_identity=original['owner_identity'])
    _need(all(outcome.get(k)==expected[k] for k in ('request_id','packet_sha256','continuation')),
        'ORIGINAL_SELECTION_ANALYSIS_RECEIPT_REQUIRED')
    saved=client.analysis_saved(outcome,raw);not_started=client.analysis_not_started(outcome,raw);failed=client.analysis_failed(outcome,raw)
    partial_released=client.analysis_release_only(outcome,raw)
    _need(saved or not_started or failed or partial_released,'ORIGINAL_SELECTION_ANALYSIS_TERMINAL_PROOF_REQUIRED')
    release=json.loads(session.reader.read(current['release_ref']))
    _need(release.get('http_status')==200 and release.get('owner_response')=={'status':'released','request_id':command['request_id']}
        and all(release.get(k)==expected[k] for k in ('request_id','packet_sha256','continuation'))
        and release.get('continuation_action')=='release','ORIGINAL_SELECTION_ANALYSIS_RELEASE_REQUIRED')
    if not same_target:
        terminal=('terminal_saved' if saved else 'terminal_not_started' if not_started else
                  'terminal_failed' if failed else 'terminal_released_partial')
        _need(current.get('status')==terminal and current.get('request_id')==command['request_id']
            and command.get('path_id') in ('Path_A','Path_B'),'EXACT_ORIGINAL_SELECTION_ANALYSIS_SCOPE_REQUIRED')
        return None  # The released result belongs to an earlier explicit target in this session.
    return ['ANALYSIS_SAVED' if saved else 'ANALYSIS_NOT_STARTED' if not_started else
            'ANALYSIS_FAILED' if failed else 'ANALYSIS_RELEASED_PARTIAL',
        {'submission':outcome,'response_ref':current['response_ref'],'release':release,'release_acknowledged':True,
         'retained_response_consumed':True,'continued_original_operation':True,'analysis_request_id':command['request_id'],
         'analysis_accepted_model_ref':accepted,'analysis_path_id':command['path_id'],'analysis_failed':failed,
         **({'release_only_reconciliation':True} if partial_released else {}),
         'qualified_performance_inferred':False,'analysis_resubmitted':False,'model_writes':0}]


def _await_capture_release(client, packet, accepted, replay, arguments):
    """Observe the same queued release. Only the original Owner can confirm settlement."""
    request_id = accepted['request_id']
    for _ in range(3):
        reply = client.continue_capture(packet, outcome=accepted, replay=replay, release=True, **arguments)
        if not (reply.get('http_status') == 202 and reply.get('continuation_action') == 'release'
                and reply.get('owner_response') == {'status':'pending','request_id':request_id,
                    'reason':'ORIGINAL_RELEASE_AWAITING_OWNER_COMMIT','retry_authorized':False}):
            break
    return reply


def _release_capture_response(client, packet, outcome, *, owner_endpoint, replay, directory, output_name, session=None):
    """Release an exact acceptance or proved rollback, retaining the Owner acknowledgement."""
    if not (_capture_saved(outcome, packet) or _capture_refused(outcome, packet)):return None
    locator=_capture_locator(directory,json.loads(packet)['assessment_scope']) if session is not None else None
    current=json.loads(locator.read_bytes()) if locator is not None and locator.exists() else None
    matches=(type(current) is dict and (current.get('capture_ref') or {}).get('sha256')==hashlib.sha256(packet).hexdigest()
        and (current.get('capture_ref') or {}).get('bytes')==len(packet))
    if matches:
        retained=_retained_capture_release(session,directory,current,packet,outcome)
        if retained is not None:return retained
    try:
        arguments=_capture_owner_arguments(session,packet,outcome,owner_endpoint) if session is not None else {'owner_endpoint':owner_endpoint}
        if 'recovery_owner_identity' in arguments:
            observed=outcome if _capture_readback_matches(packet,outcome,outcome,client=client) else client.continue_capture(packet,outcome=outcome,replay=replay,**arguments)
            if not _capture_readback_matches(packet,outcome,observed,client=client):release=observed
            else:
                release=_await_capture_release(client,packet,observed,replay,arguments)
                release['capture_readback']=observed
        else:release=_await_capture_release(client,packet,outcome,replay,arguments)
    except Exception as error:
        release={'status':'RELEASE_OUTCOME_UNKNOWN','error_type':type(error).__name__,'reason':str(error)}
    try:
        path=directory/(output_name[:-5]+'.capture-release.json')
        raw=json.dumps(release,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')+b'\n'
        with path.open('xb') as output:
            _need(output.write(raw)==len(raw),'NATIVE_CAPTURE_RELEASE_RECEIPT_SHORT_WRITE');output.flush();os.fsync(output.fileno())
        if session is not None:
            ref={'relative_path':path.relative_to(session.root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
            _need(session.reader.read(ref)==raw,'NATIVE_CAPTURE_RELEASE_RECEIPT_READBACK_REQUIRED')
            if matches and _capture_release_acknowledged(packet,release):
                _capture_checkpoint(session,locator,{**current,'release_ref':ref,
                    **({'status':'terminal_refused'} if _capture_refused(outcome,packet) else {})})
        return {'outcome':release,'receipt':{'filename':path.name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}}
    except Exception as error:
        return {'outcome':release,'receipt_error':{'type':type(error).__name__,'reason':str(error)}}


def _finish_selection_analysis(session, packet_raw, original, returned):
    """Continue the one user-authorized run only after exact model acceptance."""
    value = returned[1]
    if _capture_refused(value.get('submission') or {}, packet_raw):
        released = _capture_release_acknowledged(packet_raw, (value.get('capture_release') or {}).get('outcome') or {})
        return ['MODEL_CAPTURE_REFUSED' if released else 'MODEL_CAPTURE_REFUSAL_RELEASE_PENDING',
            {**value, 'capture_refusal_verified': True, 'capture_release_acknowledged': released,
             'original_operation_pending': not released, 'analysis_started': False,
             'analysis_requested': original.get('analysis_intent') is not None}]
    intent=original.get('analysis_intent')
    if intent is None:
        value=returned[1]
        if (_capture_saved(value.get('submission') or {},packet_raw)
                and _capture_release_acknowledged(packet_raw,(value.get('capture_release') or {}).get('outcome') or {})):
            return ['MODEL_CAPTURE_SAVED',{**value,'capture_only_completed':True,
                'analysis_requested':False,'original_operation_pending':False}]
        return returned
    packet=json.loads(packet_raw)
    _need(type(intent) is dict and set(intent)=={'schema_version','capture_request_id','path_id'} and
        intent['schema_version']=='mas-native-selection-analysis-intent/1.0' and
        intent['capture_request_id']==packet['request_id'] and intent['path_id'] in ('A','B') and
        packet.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1'),'EXACT_ORIGINAL_SELECTION_ANALYSIS_INTENT_REQUIRED')
    submission=returned[1]['submission']
    if not _capture_saved(submission,packet_raw):
        return [returned[0],{**returned[1],'analysis_requested':True,'analysis_started':False,
            'analysis_waiting_for_original_capture':True}]
    accepted=submission['owner_response']['accepted_model_ref']
    phases = _capture_pending_phases(submission['owner_response'])
    if any(phase != 'predecessor_retirement' for phase in phases):
        released=_capture_release_acknowledged(packet_raw,(returned[1].get('capture_release') or {}).get('outcome') or {})
        return ['MODEL_CAPTURE_SAVED_ANALYSIS_NOT_DISPATCHED', {**returned[1],
            'analysis_requested':True,'analysis_started':False,'original_operation_pending':not released}]
    if returned[1].get('continued_original_capture') is True:
        session.project_connection.connection.record_model_capture(accepted, packet['request_id'])
    cached=_retained_selection_analysis(session,session.output_directory(),accepted,intent['path_id']) if returned[1].get('continued_original_capture') is True else None
    if cached is not None and cached[0]=='ANALYSIS_HISTORICAL_UNKNOWN':
        released=_capture_release_acknowledged(packet_raw,(returned[1].get('capture_release') or {}).get('outcome') or {})
        return ['MODEL_CAPTURE_RELEASED_ANALYSIS_HISTORICAL_UNKNOWN',{
            'capture':returned[1],'analysis':cached[1],'original_operation_pending':not released,
            'capture_release_acknowledged':released,'analysis_resubmitted':False}]
    observe_analysis=False
    if cached is None and returned[1].get('continued_original_capture') is True:
        key=hashlib.sha256(json.dumps({k:accepted['scope'][k] for k in ('project_id','assessment_session_id','native_document_unique_id')},
            sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        locator=session.output_directory()/('analysis-current-'+key+'.json')
        observe_analysis=locator.exists() and json.loads(locator.read_bytes()).get('status')=='pending'
        recovery=((returned[1].get('capture_release') or {}).get('outcome') or {}).get('capture_readback') or {}
        if (recovery.get('owner_response',{}).get('capture_recovery') or {}).get('release_only') is True:
            _need(observe_analysis,
                'ORIGINAL_ANALYSIS_TARGET_REQUIRED_NO_NEW_SUBMISSION')
    # An accepted asynchronous capture still needs its first authorized dispatch.
    # Once that intent exists, continuation only observes its retained command.
    if getattr(session,'headless_native',False) and returned[1].get('continued_original_capture') is True:
        if cached is None and not observe_analysis:
            released=_capture_release_acknowledged(packet_raw,(returned[1].get('capture_release') or {}).get('outcome') or {})
            return ['MODEL_CAPTURE_RELEASED_LEGACY_ANALYSIS_NOT_DISPATCHED',{
                'capture':returned[1], 'analysis_requested':True,'analysis_started':False,
                'capture_release_acknowledged':released,'original_operation_pending':not released,
                'analysis_resubmitted':False}]
        observe_analysis=True
    analysis=cached or session.modules['adapter'].analyze_current_model(session,path_id=intent['path_id'],required_model_ref=accepted,
        observe_only=observe_analysis)
    exact=analysis[1]['analysis_accepted_model_ref']==accepted and analysis[1]['analysis_path_id']=='Path_'+intent['path_id']
    status=analysis[0] if exact else 'ORIGINAL_ANALYSIS_CONTINUED_CURRENT_SCOPE_PENDING'
    transport_released = analysis[0] in ('ANALYSIS_SAVED','ANALYSIS_NOT_STARTED','ANALYSIS_FAILED','ANALYSIS_RELEASED_PARTIAL')
    operation={'capture':returned[1],'analysis':analysis[1],'analysis_requested':True,
        'captured_scope_analysis_continued':exact,'qualified_performance_inferred':False,'model_writes':0,
        'status':status,'original_operation_pending':not transport_released,
        'current_scope_analysis_pending':not exact or analysis[0]!='ANALYSIS_SAVED'}
    if cached is not None:return [status,operation]  # Close historical transport without republishing a model.
    # Read the already-published geometry/results in this same Dynamo execution.
    # This read never requests another analysis, including when the Future is pending.
    try:display=session.modules['adapter'].read_saved_assessment(session)
    except Exception as error:
        return [status,{**operation,'saved_display_error':{'type':type(error).__name__,'reason':str(error)},
            'original_operation_replayed':False}]
    if len(display)==3 and type(display[2]) is dict:
        _need(display[2].get('assessment',{}).get('accepted_model_ref')==accepted,
            'ANALYZE_SAVED_DISPLAY_EXACT_ACCEPTED_SCOPE_REQUIRED')
        display[2]['original_analysis_operation']=operation
        return display
    return [status,{**operation,'saved_display':display,'geometry_unavailable':True}]


def _continue_capture(session, request, *, owner_endpoint, replay, directory, output_name):
    """Resume stored intent without entering the native capture implementation."""
    packet, original = _capture_original_pair(session, directory, request)
    retained = _retained_capture_completion(session, directory, request)
    if retained is not None:
        if getattr(session,'nonblocking_native',False) or _capture_refused(retained[1]['submission'],packet):
            retained[1]['capture_release']=_release_capture_response(session.modules['canonical_capture_transport'],
                packet,retained[1]['submission'],owner_endpoint=owner_endpoint,replay=replay,
                directory=directory,output_name=output_name,session=session)
        return _finish_selection_analysis(session,packet,original,retained)
    capture_ref, submission_ref = request["capture_ref"], request["submission_ref"]
    client = session.modules["canonical_capture_transport"]
    result = client.continue_capture(packet, outcome=original, replay=replay, **_capture_owner_arguments(session,packet,original,owner_endpoint))
    raw = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    path = directory / output_name
    with path.open("xb") as output:
        _need(output.write(raw) == len(raw), "NATIVE_CAPTURE_CONTINUATION_RECEIPT_SHORT_WRITE")
        output.flush()
        os.fsync(output.fileno())
    ref = {"relative_path": path.relative_to(session.root).as_posix(), "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest()}
    _need(session.reader.read(ref) == raw, "NATIVE_CAPTURE_CONTINUATION_RECEIPT_READBACK_REQUIRED")
    locator = _capture_locator(directory, json.loads(packet)["assessment_scope"])
    if locator.exists() and (_capture_saved(result, packet) or _capture_refused(result, packet)):
        current = json.loads(locator.read_bytes())
        _need(current.get("capture_ref") == capture_ref, "NATIVE_CURRENT_CAPTURE_ORIGINAL_PACKET_CHANGED")
        _capture_checkpoint(session, locator, {**current, "status":
            'pending' if _capture_refused(result, packet) else 'terminal_saved', "response_ref": ref})
    release = _release_capture_response(client, packet, result, owner_endpoint=owner_endpoint,
        replay=replay, directory=directory, output_name=output_name,session=session)
    returned=[result["status"], {"submission": result, "response_ref": ref, "capture_release": release,
        "continued_original_capture": True, "native_capture_called": False, "capture_resubmitted": False}]
    return _finish_selection_analysis(session,packet,original,returned)


def _loaded_helper_identity(assembly, artifact_path):
    """Narrow actual loaded-assembly cache check, independent of SDK calls."""
    location = str(assembly.Location)
    _need(location and Path(location).is_absolute() and
          os.path.normcase(os.path.abspath(location)) == os.path.normcase(os.path.abspath(artifact_path)),
          "NATIVE_HELPER_LOADED_LOCATION_MISMATCH")
    _need(str(assembly.FullName) == HELPER_FULL_NAME, "NATIVE_HELPER_LOADED_FULL_NAME_MISMATCH")
    mvid = str(assembly.ManifestModule.ModuleVersionId).lower()
    _need(mvid == HELPER_MVID, "NATIVE_HELPER_LOADED_MVID_MISMATCH")
    return {"assembly_full_name": str(assembly.FullName), "module_version_id": mvid,
            "loaded_location_matches_fixed_artifact": True, "loaded_identity_verified": True}


def capture_source_refs(content):
    return content["source_refs"] + [INPUTS_PIN, *CODE_PINS.values(), *ARTIFACT_PINS.values()]


def _open_exact_source(path, reference):
    for part in (path, *path.parents):
        state = part.lstat()
        _need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400,
              "INSTALLED_SOURCE_REPARSE_REFUSED")
    stream = path.open("rb")
    try:
        before = _signature(os.fstat(stream.fileno()))
        raw = stream.read()
        _need(stat.S_ISREG(path.lstat().st_mode) and path.lstat().st_nlink == 1 and
            before == _signature(os.fstat(stream.fileno())) == _signature(path.lstat()) and
            len(raw) == reference["bytes"] and hashlib.sha256(raw).hexdigest() == reference["sha256"],
            "INSTALLED_SOURCE_EXACT_RETAINED_BYTES_REQUIRED")
        return stream, raw, before
    except BaseException:
        stream.close()
        raise


class SourceSession:
    def __init__(self, source_guard):
        self.source_guard = source_guard
        self.runtime_root = Path(os.path.abspath(__file__)).parent.parent.parent
        _need(Path(os.path.abspath(__file__)) == self.runtime_root / "dynamo/unified21_identity_r1/bootstrap.py",
              "ORIGINAL_MAS_INSTALLED_BOOTSTRAP_PATH_REQUIRED")
        self.installation_stream = None
        self.inputs_stream = None
        self.reader = None
        self.native_helper_observation = None
        try:
            self.source_guard()
            path = self.runtime_root / "standalone_r1/installation_instance.py"
            self.installation_stream, raw, self.installation_state = _open_exact_source(path, CODE_PINS["installation_instance"])
            self.installation_module = types.ModuleType("mas_installed_native_layout")
            self.installation_module.__file__ = str(path)
            exec(compile(raw, str(path), "exec"), self.installation_module.__dict__)
            record, profile = self.installation_module.read_instance_and_profile(self.runtime_root)
            self.locations = self.installation_module.resolve_installation_layout(record, profile, self.runtime_root)
            self.root = self.locations["data_root"]
            manifest_ref = record["release_artifact"]["manifest"]
            manifest_raw = self.installation_module._read_exact(self.runtime_root / manifest_ref["relative_path"],
                {key: manifest_ref[key] for key in ("bytes", "sha256")})
            manifest = self.installation_module._document(manifest_raw)
            self.manifest_members = tuple(manifest["members"])
            if self.locations["legacy_existing_recovery"]:
                path = self.root / INPUTS_PIN["relative_path"]
            else:
                matches = [row for row in manifest["members"] if row["logical_relative_path"] == INPUTS_PIN["relative_path"]]
                _need(len(matches) == 1 and all(matches[0][key] == INPUTS_PIN[key] for key in ("bytes", "sha256")),
                      "INSTALLED_ORIGINAL_INPUTS_REF_REQUIRED")
                self.installation_module._relative(matches[0]["relative_path"])
                path = self.runtime_root / matches[0]["relative_path"]
            for part in (path, *path.parents):
                state = part.lstat()
                _need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400, "RETAINED_PRIMITIVE_SOURCE_REPARSE")
            before = path.lstat()
            _need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "RETAINED_PRIMITIVE_SINGLE_HARDLINK")
            self.inputs_stream = path.open("rb")
            raw = self.inputs_stream.read()
            _need(len(raw) == INPUTS_PIN["bytes"] and hashlib.sha256(raw).hexdigest() == INPUTS_PIN["sha256"]
                  and _signature(before) == _signature(os.fstat(self.inputs_stream.fileno())) == _signature(path.lstat()), "RETAINED_PRIMITIVE_SOURCE_PIN")
            inputs = types.ModuleType("mas_new_model_retained_inputs")
            inputs.__file__ = str(path)
            exec(compile(raw, str(path), "exec"), inputs.__dict__)
            self.inputs_native = inputs._native(self.inputs_stream.fileno())
            _need(type(getattr(source_guard, "source_fd", None)) is int, "GRAPH_RETAINED_BOOTSTRAP_HANDLE_REQUIRED")
            self.bootstrap_native = inputs._native(source_guard.source_fd)
            self.inputs_state, self.inputs_path, self.inputs_module = _signature(before), path, inputs
            self.installation_native = inputs._native(self.installation_stream.fileno())
            self.reader = inputs.RetainedEvidence(self.root) if self.locations["legacy_existing_recovery"] else self.installation_module.installed_evidence_reader(
                inputs.RetainedEvidence, record, profile, self.runtime_root, manifest)
            if not self.locations["legacy_existing_recovery"]:
                record_raw = self.installation_module._read_exact(self.runtime_root / self.installation_module.RECORD_RELATIVE)
                _need(self.installation_module._document(record_raw) == record, "INSTALLED_LAYOUT_RECORD_CHANGED")
                for relative, raw_metadata in ((self.installation_module.RECORD_RELATIVE, record_raw),
                        (manifest_ref["relative_path"], manifest_raw)):
                    reference = {"relative_path": relative, "bytes": len(raw_metadata),
                                 "sha256": hashlib.sha256(raw_metadata).hexdigest()}
                    _need(self.reader.app_reader.read(reference) == raw_metadata, "INSTALLED_LAYOUT_METADATA_CHANGED")
                deployment = record["configuration_refs"]["deployment"]
                profile_raw = self.reader.app_reader.read(deployment)
                _need(self.installation_module._document(profile_raw) == profile, "INSTALLED_LAYOUT_PROFILE_CHANGED")
            # All finite source/artifact original bytes and native handles are
            # held before the first helper assembly load, including direct Get.
            for pin in ARTIFACT_PINS.values():
                self.reader.read(pin)
            build = json.loads(self.reader.read(ARTIFACT_PINS["build"]))
            _need(build["artifact"] == ARTIFACT_PINS["dll"] and build["assembly_full_name"] == HELPER_FULL_NAME
                  and build["module_version_id"] == HELPER_MVID and build["type_name"] == HELPER_TYPE_NAME
                  and build["target_framework"] == ".NETCoreApp,Version=v10.0", "FIXED_NATIVE_HELPER_BUILD_BINDING_REQUIRED")
            package_name = "_mas_material_bind_capture_r5_" + CODE_PINS["contracts"]["sha256"][:16]
            package = types.ModuleType(package_name)
            package.__path__ = [str(Path(__file__).parent)]
            sys.modules[package_name] = package
            self.modules = {}
            for name, pin in CODE_PINS.items():
                module = types.ModuleType(package_name + "." + name)
                module.__file__, module.__package__ = str(self.resolve_path(pin)), package_name
                sys.modules[module.__name__] = module
                exec(compile(self.reader.read(pin), module.__file__, "exec"), module.__dict__)
                self.modules[name] = module
            self.modules["host"]._native_storage_loader = self.load_native_storage
            self.replay()
        except BaseException as first:
            try:
                self.close()
            except BaseException as cleanup:
                raise BaseExceptionGroup("Original native Source open and cleanup failed", [first, cleanup])
            raise

    def load_native_storage(self, clr):
        self.replay()
        path = self.resolve_path(ARTIFACT_PINS["dll"])
        assembly = clr.AddReference(str(path))
        observed = _loaded_helper_identity(assembly, path)
        # A same-named cached Python.NET type must also belong to the exact
        # assembly. Never infer executed Source from the pending file alone.
        from MAS.Revit2026.NativePayloadStorage.R5 import PayloadString
        native_type = clr.GetClrType(PayloadString)
        _need(str(native_type.FullName) == HELPER_TYPE_NAME, "NATIVE_HELPER_LOADED_TYPE_MISMATCH")
        _loaded_helper_identity(native_type.Assembly, path)
        self.replay()
        self.native_helper_observation = {**observed, "type_name": HELPER_TYPE_NAME,
            "loaded_location_relative_path": ARTIFACT_PINS["dll"]["relative_path"],
            "artifact_ref": ARTIFACT_PINS["dll"], "source_ref": ARTIFACT_PINS["source"],
            "build_ref": ARTIFACT_PINS["build"], "artifact_original_bytes_replayed": True,
            "source_and_artifact_native_handles_retained": True,
            "SDK_generic_calls_bound_by_CSharp_compiler": True,
            "storage_schema_or_payload_protocol_changed": False}
        return PayloadString, self.native_helper_observation

    def replay(self, *, custody_only=False):
        if custody_only:
            self.source_guard.validate_custody()
        else:
            self.source_guard()
        _need(self.inputs_state == _signature(os.fstat(self.inputs_stream.fileno())) == _signature(self.inputs_path.lstat())
              and self.inputs_native == self.inputs_module._native(self.inputs_stream.fileno()), "RETAINED_PRIMITIVE_SOURCE_CHANGED")
        _need(self.bootstrap_native == self.inputs_module._native(self.source_guard.source_fd), "GRAPH_BOOTSTRAP_NATIVE_HANDLE_CHANGED")
        _need(self.installation_state == _signature(os.fstat(self.installation_stream.fileno())) ==
            _signature((self.runtime_root / "standalone_r1/installation_instance.py").lstat()) and
            self.installation_native == self.inputs_module._native(self.installation_stream.fileno()),
            "INSTALLED_LAYOUT_CODE_CHANGED")
        self.reader.replay()

    def resolve_path(self, reference):
        if self.locations["legacy_existing_recovery"]:
            return self.root / (reference if isinstance(reference, str) else reference["relative_path"])
        return self.reader.resolve_path(reference)

    def output_directory(self):
        self.replay()
        directory = self.runtime_root / "dynamo/unified21_identity_r1/outputs" if self.locations["legacy_existing_recovery"] else self.locations["work_root"] / "native/outputs"
        directory.mkdir(parents=True, exist_ok=True)
        self.installation_module._no_reparse(directory)
        return directory

    def original_reference(self, path):
        path = Path(path)
        if self.locations["legacy_existing_recovery"]:
            raw = path.read_bytes()
            return {"relative_path": path.relative_to(self.root).as_posix(), "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()}
        physical = path.relative_to(self.runtime_root).as_posix()
        rows = [row for row in self.manifest_members if row["relative_path"] == physical]
        _need(len(rows) == 1, "INSTALLED_EXACT_ORIGINAL_SOURCE_REFERENCE_REQUIRED")
        return {"relative_path": rows[0]["logical_relative_path"], "bytes": rows[0]["bytes"], "sha256": rows[0]["sha256"]}

    def control_path(self):
        self.replay()
        path = self.runtime_root / "dynamo/unified21_identity_r1/control.json" if self.locations["legacy_existing_recovery"] else self.locations["work_root"] / "native/control.json"
        self.installation_module._no_reparse(path.parent)
        return path


    def close(self):
        names = ("reader", "inputs_stream", "installation_stream")
        if getattr(self, "close_attempted", False):
            _need(all(getattr(self, name, None) is None for name in names), "NATIVE_SOURCE_UNKNOWN_CLOSE_CANNOT_BE_RETRIED")
            return
        self.close_attempted = True
        failures = []
        for name in names:
            value = getattr(self, name, None)
            if value is not None:
                try:
                    value.close()
                except BaseException as error:
                    failures.append(error)
                else:
                    setattr(self, name, None)
        if failures:
            raise BaseExceptionGroup("Original native Source normal close failed", failures)



CATALOGUE_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/catalogue/selected_catalogue.json', 'bytes': 4695, 'sha256': 'afd9c3a9b179746dc979304a30b12f76ccb8bb33a851977fda46290739be938f'}
OWNER_TRANSPORT_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/unified21_identity_r1/owner_transport.json', 'bytes': 363, 'sha256': 'b47dd220e956031b0586b8db13ee93b04d0896334f972988efced5e8d895c191'}
LIFECYCLE_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/unified_assessment_r1/host_lifecycle/lifecycle_sources.json', 'bytes': 6217, 'sha256': 'd62371f1997efc26bc9a283a924288961e6e041bc6d1aa5bee24d7a103203c3a'}

def run(*, operation, request_json, source_guard):
    if operation == 'model_tools':
        return _open_persistent_client(request_json=request_json,source_guard=source_guard)
    if operation == "material_library":
        return _open_persistent_client(request_json=request_json, source_guard=source_guard)
    if operation == "not_started":
        return ["NOT_STARTED", {"status": "NOT_STARTED", "model_writes": 0}]
    _need(operation == "run_control", "UNIFIED_NATIVE_CONTROL_ACTION_REQUIRED")
    session = SourceSession(source_guard)
    binding_read_intents, returned = set(), None
    cleanup_directory = cleanup_name = binding_endpoint = None
    try:
        control = session.control_path()
        for part in (control, *control.parents):
            state = part.lstat()
            _need(not part.is_symlink() and not getattr(state, "st_file_attributes", 0) & 0x400,
                  "NATIVE_CONTROL_REPARSE_REFUSED")
        with control.open("rb") as held:
            raw = held.read()
            original_state = _signature(os.fstat(held.fileno()))
            command = json.loads(raw)
            saved_read = command.get("action") == "read_saved_assessment" if type(command) is dict else False
            _need(type(command) is dict and set(command) == ({"action", "request"} if saved_read else {"action", "request", "output_filename"}),
                  "NATIVE_CONTROL_CLOSED_COMMAND_REQUIRED")
            _need(command['action'] in ('capture','capture_model','capture_building_facades','continue_capture','read_saved_assessment'),
                  'NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER')
            name = None if saved_read else command["output_filename"]
            import re
            _need(saved_read or (type(name) is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.json", name)
                  and ".." not in name), "NEW_NATIVE_RECEIPT_FILENAME_REQUIRED")
            directory = session.output_directory()
            if not saved_read:
                directory.mkdir(exist_ok=True)
                _need(not directory.is_symlink() and not getattr(directory.lstat(), "st_file_attributes", 0) & 0x400,
                      "NATIVE_RECEIPT_DIRECTORY_REPARSE_REFUSED")
                _need(not (directory / name).exists(), "NATIVE_RECEIPT_ALREADY_EXISTS_READ_ORIGINAL_NO_REPLAY")
                submission_path = directory / (name[:-5] + ".submission.json")
                _need(not submission_path.exists(), "NATIVE_SUBMISSION_RECEIPT_EXISTS_READ_ORIGINAL_NO_REPLAY")
            catalogue = json.loads(session.reader.read(CATALOGUE_PIN))
            owner_transport = json.loads(session.reader.read(OWNER_TRANSPORT_PIN))
            lifecycle = json.loads(session.reader.read(LIFECYCLE_PIN))
            session.modules["canonical_identity"].validate_catalogue(catalogue)
            def retained_command():
                session.replay()
                _need(original_state == _signature(os.fstat(held.fileno())) == _signature(control.lstat()),
                      "NATIVE_CONTROL_CHANGED_DURING_OPERATION")
            adapter = session.modules["adapter"]
            adapter.bind_registered_workspace(session, metadata=lifecycle, loaded_bootstrap=source_guard.loaded_bootstrap)
            view = session.lifecycle_session
            owner = view.modules["application_endpoints"].current_owner_endpoint(view.deployment_profile)
            owner_base = owner["base_url"]
            if saved_read:
                _need(command["request"] == {}, "READ_SAVED_ASSESSMENT_EMPTY_REQUEST_REQUIRED")
                adapter.select_saved_assessment(session)
                result = adapter.read_saved_assessment(session)
                retained_command()
                return result
            if command["action"] == "continue_capture":
                returned = _continue_capture(session, command["request"],
                    owner_endpoint=owner_base + owner_transport["canonical_capture_path"], replay=retained_command,
                    directory=directory, output_name=name)
                return returned
            cleanup_directory, cleanup_name = directory, name
            binding_endpoint = owner_base + owner_transport["canonical_binding_path"]
            def source_admission_guard(plan):
                retained_command()
                client = session.modules["canonical_binding_transport"]
                intent_path = directory / (name[:-5] + ".binding-" + client.command_hash(plan) + ".intent.json")
                binding_read_intents.add(intent_path)
                result = client.guard_plan(plan,
                    owner_endpoint=owner_base + owner_transport["canonical_binding_path"],
                    intent_path=intent_path, operation_id=hashlib.sha256(raw).hexdigest(), replay=retained_command)
                retained_command()
                return result
            returned = _execute_native_action(session=session, command=command, catalogue=catalogue, lifecycle=lifecycle,
                source_admission_guard=source_admission_guard, adapter=adapter, view=view, retained_command=retained_command,
                directory=directory, name=name, submission_path=submission_path, owner_base=owner_base, owner_transport=owner_transport)
            return returned
    finally:
        first = sys.exc_info()[1]
        if binding_read_intents:
            cleanup = _release_binding_reads(session.modules["canonical_binding_transport"],
                binding_read_intents, owner_endpoint=binding_endpoint,
                directory=cleanup_directory, output_name=cleanup_name,
                primary_error=first)
            if returned is not None:
                # Keep original persisted packet/result bytes unchanged.
                returned[1] = {**returned[1], "binding_read_cleanup": cleanup}
            elif first is not None:
                first.add_note("Binding read cleanup: " + json.dumps(cleanup, sort_keys=True))
        errors = []
        for close in (lambda: session.modules["adapter"].close_session(session), session.close):
            try:
                close()
            except BaseException as close_error:
                errors.append(close_error)
        if errors:
            if first is not None:
                errors.insert(0, first)
            if len(errors) == 1:
                raise errors[0]
            raise BaseExceptionGroup("Original native operation and retained resource close failures", errors)



def _execute_native_action(**arguments):
    progress = {"capture_post_started": False, "capture_admitted": False}
    try:
        returned=_execute_native_action_impl(**arguments, progress=progress)
        if arguments['command']['action']=='capture_model':
            packet_raw=arguments['session'].reader.read(returned[1]['submission']['capture_ref'])
            packet=json.loads(packet_raw)
            if (_capture_saved(returned[1]['submission'],packet_raw)
                    and returned[1]['submission']['owner_response'].get('schema_version')!='mas-canonical-model-capture-committed-readback/1.0'
                    and _capture_release_acknowledged(packet_raw,(returned[1].get('capture_release') or {}).get('outcome') or {})):
                arguments['session'].project_connection.connection.record_model_capture(
                    returned[1]['submission']['owner_response']['accepted_model_ref'],packet['request_id'])
        if arguments['command']['action']=='capture_model' and arguments['command']['request'].get('analysis_path') is not None:
            original=json.loads(arguments['submission_path'].read_bytes())
            packet=arguments['session'].reader.read(original['capture_ref'])
            return _finish_selection_analysis(arguments['session'],packet,original,returned)
        return returned
    except BaseException as primary:
        if progress["capture_admitted"] and not progress["capture_post_started"]:
            session = arguments["session"]
            request = arguments["command"]["request"]
            scope = request["plan"]["assessment_scope"] if arguments["command"]["action"] == "capture" else request["packet"]["assessment_scope"]
            locator = _capture_locator(arguments["directory"], scope)
            if locator.exists():
                current = json.loads(locator.read_bytes())
                # Never settle a previous pending command rejected at admission.
                if current.get("output_filename") == arguments["name"]:
                    try:
                        _capture_checkpoint(session, locator, {**current, "status": "terminal_not_submitted",
                            "first_error": {"type": type(primary).__name__, "reason": str(primary)}})
                    except BaseException as secondary:
                        raise BaseExceptionGroup("Native pre-submission refusal and metadata close failed", [primary, secondary])
        raise


def _capture_dependency_target(target, publication, scope):
    if not isinstance(publication, dict) or publication.get("schema_version") != "mas-building-quantity-publication/1.0":
        return target
    if not all(publication.get("scope", {}).get(key) == scope.get(key) for key in ("project_id", "assessment_session_id")) or publication.get("native_document_unique_id") != target.get("document_unique_id"):
        return target
    inventory = publication.get("native_facade_inventory")
    if not isinstance(inventory, list) or not 0 < len(inventory) <= 64 or any(not isinstance(row, dict) or not isinstance(row.get("unique_id"), str) for row in inventory):
        return target
    identifiers = [row["unique_id"] for row in inventory]
    primary = target.get("wall_unique_id")
    if primary not in identifiers or len(set(identifiers)) != len(identifiers):
        return target
    result = {**target, "optional_wall_unique_ids": sorted(value for value in identifiers if value != primary)}
    levels = publication.get('native_facade_level_dependencies', [])
    if levels and len(identifiers) + len(levels) <= 64:
        result['optional_level_unique_ids'] = [row['unique_id'] for row in levels]
    return result


def _execute_native_action_impl(*, session, command, catalogue, lifecycle, source_admission_guard, adapter, view, retained_command, directory, name, submission_path, owner_base, owner_transport, progress, building_quantity_publication=None):
    _need(command['action'] in ('capture','capture_model','capture_building_facades'),
          'NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER')
    locator = None
    building = command["action"] == "capture_building_facades"
    model_capture = command['action'] == 'capture_model'
    capture = model_capture or building or command["action"] == "capture"
    target = command["request"]["plan"]["target"] if command["action"] == "capture" else None
    if command["action"] == "capture":
        target = _capture_dependency_target(target, building_quantity_publication, command["request"]["plan"]["assessment_scope"])
    if building:
        packet = command["request"]["packet"]
        scope = packet["assessment_scope"]
        facade_levels = session.modules['capture_selection'].facade_level_dependencies(packet["observation"]["facades"])
        target = {"document_unique_id": scope["native_document_unique_id"],
            "wall_unique_ids": packet["scope_confirmation"]["selected_wall_unique_ids"]}
        if packet["scope_confirmation"].get("geometry_only_context_unique_ids"):
            target["context_unique_ids"]=packet["scope_confirmation"]["geometry_only_context_unique_ids"]
        if facade_levels:
            target['level_unique_ids'] = [row['unique_id'] for row in facade_levels]
    if model_capture:
        packet = command['request']['packet']
        scope = packet['assessment_scope']
        target = {'document_unique_id': scope['native_document_unique_id'],
                  'element_unique_ids': [row['unique_id'] for row in session.modules['capture_selection'].model_capture_inventory(packet)]}
    if capture:
        scope = packet["assessment_scope"] if building or model_capture else command["request"]["plan"]["assessment_scope"]
        locator = _capture_locator(directory, scope)
        _capture_preflight(session, directory, scope)
        progress["capture_admitted"] = True
        _capture_checkpoint(session, locator, {"schema_version": "mas-native-capture-current/1.0", "status": "pending",
            "scope": {key: scope[key] for key in ("project_id", "assessment_session_id")}, "output_filename": name,
            "capture_ref": None, "submission_ref": None})
    expectation_before = host_binding = None
    if capture:
        expectation_before = (adapter.model_native_expectations(session,target) if model_capture
            else adapter.native_expectation(session,target))
        host_endpoint=owner_base + owner_transport["canonical_host_binding_path"]
        host_binding = (adapter.bind_model_host(session,scope=scope,expectation=expectation_before,owner_endpoint=host_endpoint)
            if model_capture else adapter.bind_canonical_host(session,scope=scope,target=target,owner_endpoint=host_endpoint))
        _need(host_binding["host_expectation"] == expectation_before, "CAPTURE_NATIVE_EXPECTATION_CHANGED_BEFORE_READ")
        if building or model_capture:
            selected_owner = command["request"]["owner_identity"]
            _need(type(selected_owner) is dict and set(selected_owner) == {"owner_pid", "transport_instance_id"} and
                all(host_binding[key] == selected_owner[key] for key in selected_owner), "BUILDING_FACADE_ORIGINAL_OWNER_CHANGED")
    if model_capture:
        observation = packet['observation'];document = observation['document_after'];expected = expectation_before['native']
        observed = session.modules['capture_selection'].model_capture_inventory(packet)
        _need(observation['document_before'] == document and document['unique_id'] == expected['document_unique_id'] and
            document['document_version_guid'].lower() == expected['document_version_guid'] and
            document['is_modified'] is expected['document_is_modified'] and observed == expected['objects'],
            'MODEL_COLLECTED_NATIVE_INVENTORY_CHANGED')
        result = json.loads(json.dumps(packet, allow_nan=False))
    elif building:
        _need(packet["observation"]["document_before"] == packet["observation"]["document_after"], "BUILDING_FACADE_DOCUMENT_CHANGED_DURING_COLLECTION")
        document = packet["observation"]["document_after"]
        expected = expectation_before["native"]
        observed = sorted([{"unique_id": row["native_identity_refs"][0]["element_unique_id"],
            "version_guid": row["native_identity_refs"][0]["version_guid"].lower()} for row in packet["observation"]["facades"]]+[{"unique_id":row["instance_id"],
            "version_guid":row["identity_binding"]["version_id"].lower()} for row in packet["observation"].get("display_objects",[])
             if row["assessment_scope"]=="geometry_only_excluded_from_assessment"]+facade_levels, key=lambda row: row["unique_id"])
        _need(document["unique_id"] == expected["document_unique_id"] and
            document["document_version_guid"].lower() == expected["document_version_guid"] and
            document["is_modified"] is expected["document_is_modified"] and observed == expected["objects"],
            "BUILDING_FACADE_COLLECTED_NATIVE_INVENTORY_CHANGED")
        result = json.loads(json.dumps(packet, allow_nan=False))
    else:
        result = session.modules["native_entry"].run(session=session, catalogue=catalogue,
            action=command["action"], request=command["request"], source_guard=source_admission_guard)
    retained_command()
    if capture:
        expectation_after = (adapter.model_native_expectations(session,target) if model_capture
            else adapter.native_expectation(session,target))
        _need(expectation_before == expectation_after, "CAPTURE_NATIVE_EXPECTATION_CHANGED_DURING_READ")
        if model_capture and host_binding['schema_version']=='mas-canonical-host-capture-batches/1.0':
            result['schema_version']='mas-canonical-model-native-capture/1.1'
        result["host_binding"] = host_binding
        result["native_expectation_before"] = expectation_before["native"]
        result["native_expectation_after"] = expectation_after["native"]
        bootstrap_raw = Path(__file__).read_bytes()
        retained_command()
        bootstrap_ref = session.original_reference(Path(__file__))
        _need(session.reader.read(bootstrap_ref) == bootstrap_raw, "NATIVE_CURRENT_COLLECTOR_SOURCE_CHANGED")
        references = [bootstrap_ref, INPUTS_PIN, *CODE_PINS.values(), *ARTIFACT_PINS.values(),
            view.guard.caller_ref, view.guard.graph_ref, lifecycle["original_r13_bootstrap"],
            *[row["source_ref"] for row in lifecycle["module_sources"]]]
        result["source_refs"] = list({ref["relative_path"]: ref for ref in references}.values())
    receipt = json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
    with (directory / name).open("xb") as output:
        _need(output.write(receipt) == len(receipt), "NATIVE_RECEIPT_SHORT_WRITE")
        output.flush()
        os.fsync(output.fileno())
    if capture:
        capture_endpoint = owner_base + ("/assessment/building-facades/capture" if building else owner_transport["canonical_capture_path"])
        # Persist the exact immutable packet before the only send.
        capture_ref = {"relative_path": (directory / name).relative_to(session.root).as_posix(),
            "bytes": len(receipt), "sha256": hashlib.sha256(receipt).hexdigest()}
        _need(session.reader.read(capture_ref) == receipt, "NATIVE_PERSISTED_CAPTURE_CHANGED")
        client = session.modules["canonical_capture_transport"]
        intent = client.prepare_capture_outcome(receipt, owner_endpoint=capture_endpoint)
        intent.update(persisted_packet_filename=name, capture_ref=capture_ref)
        if model_capture and command['request'].get('analysis_path') is not None:
            path=command['request']['analysis_path'];_need(path in ('A','B'),'EXPLICIT_SELECTION_ANALYSIS_PATH_REQUIRED')
            intent['analysis_intent']={'schema_version':'mas-native-selection-analysis-intent/1.0',
                'capture_request_id':result['request_id'],'path_id':path}
        intent_raw = json.dumps(intent, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
        with submission_path.open("xb") as output:
            _need(output.write(intent_raw) == len(intent_raw), "NATIVE_CAPTURE_SUBMISSION_INTENT_SHORT_WRITE")
            output.flush()
            os.fsync(output.fileno())
        intent_ref = {"relative_path": submission_path.relative_to(session.root).as_posix(), "bytes": len(intent_raw),
                      "sha256": hashlib.sha256(intent_raw).hexdigest()}
        _need(session.reader.read(intent_ref) == intent_raw, "NATIVE_CAPTURE_SUBMISSION_INTENT_READBACK_REQUIRED")
        current = json.loads(locator.read_bytes())
        _capture_checkpoint(session, locator, {**current, "capture_ref": capture_ref, "submission_ref": intent_ref})
        progress["capture_post_started"] = True
        submission = client.submit_capture(receipt,
            owner_endpoint=capture_endpoint, replay=retained_command)
        submission["persisted_packet_filename"] = name
        submission["capture_ref"] = capture_ref
        submission_raw = json.dumps(submission, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False).encode("utf-8") + b"\n"
        response_path = directory / (name[:-5] + ".response.json")
        with response_path.open("xb") as output:
            _need(output.write(submission_raw) == len(submission_raw), "NATIVE_SUBMISSION_RECEIPT_SHORT_WRITE")
            output.flush()
            os.fsync(output.fileno())
        submission_ref = {"relative_path": response_path.relative_to(session.root).as_posix(),
            "bytes": len(submission_raw), "sha256": hashlib.sha256(submission_raw).hexdigest()}
        _need(session.reader.read(submission_ref) == submission_raw, "NATIVE_SUBMISSION_RECEIPT_READBACK_REQUIRED")
        if _capture_saved(submission, receipt):
            current = json.loads(locator.read_bytes())
            _capture_checkpoint(session, locator, {**current, "status": "terminal_saved", "response_ref": submission_ref})
        release = _release_capture_response(session.modules["canonical_capture_transport"], receipt, submission,
            owner_endpoint=capture_endpoint, replay=retained_command,
            directory=directory, output_name=submission_path.name,session=session)
        returned = [submission["status"], {"native_packet": result, "submission": submission}]
        if release is not None:
            returned[1]["capture_release"] = release
        return returned
    returned = [result.get("status", command["action"]), result]
    return returned


PUBLIC_ENTRY_PIN = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_r1/public_entry.py', 'bytes': 18267, 'sha256': '548d3338436d18fad6af3561026991e981bcb6dc8b37478046778a8e4b89ef82'}

def _capture_pending_phases(value):
    if value.get('schema_version') == 'mas-canonical-model-capture-committed-readback/1.0':
        return ['model_publication']
    pending = value.get('follow_up_pending') or {}
    return [key for key in ('facade_context_publication','model_publication','transport_publication','predecessor_retirement')
            if key in pending]


def _native_result_state(result):
    """Terminal state comes from original receipts, never a successful UI callback."""
    if type(result) is list and len(result)==3 and type(result[2]) is dict:
        value=result[2];operation=value.get('original_analysis_operation')
        if type(operation) is dict:
            status=operation.get('status')
            if _native_partial_analysis_released(status, operation):
                return 'not_started', 'The original response was released. The model analysis is incomplete; saved results remain available.'
            return ('completed' if status in ('ANALYSIS_SAVED','ANALYSIS_NOT_STARTED','ANALYSIS_FAILED')
                and operation.get('original_operation_pending') is False
                and operation.get('captured_scope_analysis_continued') is True
                and _native_operation_released(operation) else 'unknown',
                'Original model analysis failed; no completed model result was produced. Saved component results are preserved.' if status=='ANALYSIS_FAILED' else status)
        if value.get('schema_version')=='mas-native-saved-scene/1.0':return 'completed','Saved formal assessment read.'
    status=result[0] if type(result) is list and result else result.get('status') if type(result) is dict else None
    value=result[1] if type(result) is list and len(result)>1 and type(result[1]) is dict else result if type(result) is dict else {}
    if value.get('original_operation_pending') is True or value.get('analysis_waiting_for_original_capture') is True:
        return 'unknown',status
    submission = (value.get('submission') or {}).get('owner_response') or {}
    if (status == 'MODEL_CAPTURE_REFUSED' and value.get('capture_refusal_verified') is True
            and value.get('capture_release_acknowledged') is True and value.get('analysis_started') is False
            and value.get('original_operation_pending') is False):
        return 'not_started', 'The original capture was not accepted and has been released. Capture the current model again.'
    if (submission.get('schema_version') == 'mas-canonical-model-capture-disposition/1.0'
            and submission.get('status') == 'OUTCOME_UNKNOWN'):
        return 'unknown','The original capture is unconfirmed. Read the original action.'
    if status=='MODEL_CAPTURE_RELEASED_LEGACY_ANALYSIS_NOT_DISPATCHED' and value.get('capture_release_acknowledged') is True:
        return 'completed','Original model capture released. Its legacy analysis was never dispatched. Choose Run in MAS desktop to start analysis.'
    if (status=='MODEL_CAPTURE_RELEASED_ANALYSIS_HISTORICAL_UNKNOWN'
            and value.get('capture_release_acknowledged') is True
            and (value.get('analysis') or {}).get('connection_release_only') is True):
        return 'not_started','Capture transport released. Earlier analysis outcome remains unknown in history; it was not replayed. Saved results remain available. Use Run for a new explicit scope.'
    if (status=='MODEL_CAPTURE_SAVED' and value.get('capture_only_completed') is True
            and value.get('analysis_requested') is False and value.get('original_operation_pending') is False
            or status=='MODEL_CAPTURE_SAVED_ANALYSIS_NOT_DISPATCHED' and value.get('analysis_started') is False):
        phases = _capture_pending_phases(submission)
        if phases:
            labels = {'facade_context_publication':'facade quantity publication', 'model_publication':'model publication',
                      'transport_publication':'desktop publication', 'predecessor_retirement':'predecessor retirement'}
            return 'completed','Model accepted and saved. Pending: ' + ', '.join(labels[phase] for phase in phases) + '. No analysis was started.'
        return 'completed','Model accepted. No analysis was started.'
    if status=='CAPTURE_NOT_SUBMITTED' and value.get('original_operation_pending') is False:
        return 'not_started',value['first_error']['reason']
    if _native_partial_analysis_released(status, value):
        return 'not_started', 'The original response was released. The model analysis is incomplete; saved results remain available.'
    if status in ('ANALYSIS_SAVED','ANALYSIS_NOT_STARTED','ANALYSIS_FAILED') and value.get('captured_scope_analysis_continued') is True and _native_operation_released(value):
        return 'completed',('Original model analysis failed; no completed model result was produced. Saved component results are preserved.' if status=='ANALYSIS_FAILED' else status)
    if status in ('CLOSED_WITHOUT_ANALYSIS','CAPTURE_SELECTION_UNAVAILABLE','CLOSED_WITHOUT_CAPTURE','CANCELLED'):
        return 'not_started',status
    return 'unknown',status or 'Original outcome remains unconfirmed.'


def _native_partial_analysis_released(status, operation):
    return (status == 'ANALYSIS_RELEASED_PARTIAL' and operation.get('original_operation_pending') is False
        and operation.get('captured_scope_analysis_continued') is True
        and (operation.get('analysis') or {}).get('release_only_reconciliation') is True
        and _native_operation_released(operation))


def _native_operation_released(operation):
    capture=operation.get('capture') or {};submission=capture.get('submission') or {}
    release=(capture.get('capture_release') or {}).get('outcome') or {}
    return ((operation.get('analysis') or {}).get('release_acknowledged') is True
        and release.get('http_status')==200 and (release.get('owner_response') or {}).get('status')=='released'
        and (release.get('owner_response') or {}).get('request_id')==submission.get('request_id')
        and type(submission.get('request_id')) is str)


def _wake_desktop(session):
    """Activate the one installed desktop; no business command or Revit read."""
    from System.Diagnostics import Process,ProcessStartInfo
    executable=session.runtime_root/'desktop/MAS.exe'
    members=[row for row in session.manifest_members if row['relative_path'].startswith('desktop/')]
    _need(any(row['relative_path']=='desktop/MAS.exe' for row in members),'INSTALLED_MAS_DESKTOP_REQUIRED')
    for row in members:
        session.reader.read(session.original_reference(session.runtime_root/row['relative_path']))
    record,_=session.installation_module.read_instance_and_profile(session.runtime_root)
    # Desktop activation has no Revit API action or retained Manual Run authority.
    session.replay(custody_only=True)
    launch=ProcessStartInfo(str(executable));launch.UseShellExecute=False
    launch.WorkingDirectory=str(session.runtime_root)
    launch.ArgumentList.Add('--installation-id');launch.ArgumentList.Add(record['installation_id'])


    process=Process.Start(launch)
    pid=None if process is None else int(process.Id)
    if process is not None:process.Dispose()
    return {'status':'DESKTOP_ACTIVATION_REQUESTED','launcher_pid':pid,'calculation_requested':False,'model_writes':0}


def _manual_saved_output(raw,source_guard):
    """Use the retained qualified module, in this real Manual node execution."""
    source_guard()
    projection=json.loads(str(raw))
    if projection.get('schema_version')!='mas-native-saved-scene/1.0':
        status={'status':projection.get('status','SAVED_SCENE_UNAVAILABLE'),'reason':projection.get('reason'),
            'analysis_started':False,'model_writes':0}
        message=('Waiting for a saved assessment model. Use Project & Data in MAS to sync the model.'
            if status['status']=='SAVED_SCENE_PENDING' else status['reason'] if status['status']=='RUN_HISTORY_CLEARED'
            else 'Saved assessment preview unavailable: '+str(status['reason']))
        return [[],[message],status]
    returned=_saved_display_module().render_projection(projection)
    source_guard()
    return returned


def _saved_display_module():
    name='_mas_material_bind_capture_r5_'+CODE_PINS['contracts']['sha256'][:16]+'.saved_display'
    module=sys.modules.get(name)
    expected=Path(__file__).absolute().parents[2]/'mas/unified_assessment_r1/host_lifecycle/saved_display.py'
    _need(isinstance(module,types.ModuleType) and Path(module.__file__).absolute()==expected,
        'ORIGINAL_RETAINED_SAVED_DISPLAY_MODULE_REQUIRED')
    return module


def _observe_saved_geometry(application, observer, guard, document_id, state):
    """Refresh the official display graph so its preview and Watch nodes receive one result."""
    from Autodesk.Revit.UI.Events import IdlingEventArgs
    from System import EventHandler
    from time import monotonic
    workspace = guard.workspace
    current = {'done': None, 'pending': None, 'retry_at': 0.0, 'ack': None}

    def notice():
        with observer.lock:
            progress = observer.latest_progress or {}
            publication = progress.get('publication') or {}
            return (observer.connected, observer.latest_history_revision,
                    publication.get('publication_sha256'), observer.observation_reconnects,
                    (observer.confirmed_capture_ref or {}).get('input_sha256'))

    def after_evaluation(sender, event):
        expected = current['pending']
        current['pending'] = None
        state['display_refresh_active'] = False
        if expected is None or expected != notice() or not event.EvaluationSucceeded:
            return
        read = state.get('display_read')
        if read is None:
            return
        connected, revision = expected[:2]
        if connected and (read[0] != revision or read[1] == 'SAVED_SCENE_UNAVAILABLE'):
            return
        if connected and revision and read[1] == 'RUN_HISTORY_CLEARED' and current['ack'] != (revision, expected[3]):
            # Inspect the evaluated Python OUT, including the geometry and Watch text.
            # The node caller catches exceptions and returns an error even on a completed graph.
            try:
                output = list(guard.node.GetValue(0, guard.model.EngineController).GetElements())
                if len(output) != 3 or not output[0].IsCollection or list(output[0].GetElements()):
                    return
                messages = [str(item.Data) for item in output[1].GetElements()]
                if messages != ['Run history cleared. Model snapshot retained.']:
                    return
            except Exception as error:
                if current.get('error') != str(error):
                    print('MAS cleared preview could not be verified: '+str(error))
                    current['error'] = str(error)
                return
            observer.queue_native_action_update(json.dumps({'kind':'display_history_ack','revision':revision}))
            current['ack'] = (revision, expected[3])
        current['done'] = expected

    def update(sender, event):
        expected = notice()
        if (current['pending'] is not None or expected == current['done']
                or monotonic() < current['retry_at'] or not workspace.RunSettings.RunEnabled):
            return
        active = application.ActiveUIDocument
        if (active is None or str(active.Document.ProjectInformation.UniqueId) != document_id
                or workspace.HasUnsavedChanges or guard.model.CurrentWorkspace != workspace):
            return
        current['retry_at'] = monotonic() + 2
        try:
            # Check the verified live file, nodes, edges, editable inputs and script before scheduling.
            if guard.observe() != guard.profile:
                return
            guard.original()
            state['display_read'] = None
            state['display_refresh_active'] = True
            current['pending'] = expected
            guard.node.MarkNodeAsModified(True)
            workspace.Run()
        except Exception as error:
            state['display_refresh_active'] = False
            current['pending'] = None
            current['retry_at'] = monotonic() + 5
            if current.get('error') != str(error):
                current['error'] = str(error)
                print('MAS saved graph refresh failed: '+str(error))

    idle = EventHandler[IdlingEventArgs](update)
    application.Idling += idle
    try:
        workspace.EvaluationCompleted += after_evaluation
    except BaseException:
        application.Idling -= idle
        raise
    def close():
        application.Idling -= idle
        workspace.EvaluationCompleted -= after_evaluation
    return close


def _open_persistent_client(*,request_json,source_guard):
    if request_json not in (None,'','{}'):
        raise ValueError('PERSISTENT_NATIVE_CLIENT_USES_EXPLICIT_NATIVE_ACTIONS')
    import clr
    clr.AddReference('RevitServices');clr.AddReference('DynamoRevitDS')
    from RevitServices.Persistence import DocumentManager
    from Dynamo.Applications import DynamoRevit
    from System import Action,Func,String
    from Autodesk.Revit.UI import UIApplication
    from Mas.ProjectClientLifecycle import PersistentNativeClient,NativeClientStartup
    application=DocumentManager.Instance.CurrentUIApplication
    workspace=DynamoRevit.RevitDynamoModel.CurrentWorkspace
    document=application.ActiveUIDocument.Document
    workspace_id,document_id=str(workspace.Guid),str(document.ProjectInformation.UniqueId)
    if NativeClientStartup.TryActivate(workspace_id,document_id,document):
        return [[],['Connecting to MAS; no analysis has started.'],{'status':'connecting','analysis_started':False}]
    if PersistentNativeClient.TryActivate(workspace_id,document_id,document):
        return _manual_saved_output(PersistentNativeClient.ReadSavedProjection(workspace_id,document_id),source_guard)
    session=SourceSession(source_guard)
    session.headless_native=True
    report=getattr(source_guard,'connection_log',lambda *args,**kwargs:None)
    transferred=False
    def release_pending():
        failures=[]
        connection=getattr(session,'project_connection',None)
        for close in ((connection.release,) if connection is not None else ()) + (
                lambda:session.modules['adapter'].close_session(session),session.close,source_guard.release_source):
            try:close()
            except BaseException as error:failures.append(error)
        if failures:raise BaseExceptionGroup('Native startup source release failed',failures)
    try:
        catalogue=json.loads(session.reader.read(CATALOGUE_PIN));lifecycle=json.loads(session.reader.read(LIFECYCLE_PIN))
        session.modules['canonical_identity'].validate_catalogue(catalogue)
        session.modules['adapter'].bind_registered_workspace(session,metadata=lifecycle,
            loaded_bootstrap=source_guard.loaded_bootstrap,wait_connected=False)
        _wake_desktop(session)
        observer=session.project_connection.connection
        # Manual evaluation can itself be running inside Revit Idling. Always
        # install display callbacks from the existing ExternalEvent, even when
        # the desktop handshake has already finished.
        closure_reported = False
        def connection_state():
            # Immutable status only: no Revit API, HTTP or wait on the UI timer.
            nonlocal closure_reported
            with observer.lock:
                state = {'connected':observer.connected,
                    'closed':observer.closed or observer.observer_done.is_set(),
                    'reason':observer.reason or ''}
            if state['closed'] and not closure_reported:
                closure_reported = True
                report('observer_closed', detail=state['reason'])
            return json.dumps(state,separators=(',',':'))
        def finish(app):
            try:
                _finish_persistent_client(session=session,source_guard=source_guard,application=app,
                    workspace_id=workspace_id,document_id=document_id)
            except Exception as error:
                report('deferred_connection', error)
                raise
        NativeClientStartup.Open(application,workspace_id,document_id,
            Func[String](connection_state),Action[UIApplication](finish),Action(release_pending))
        source_guard.persistent_source_owned=True
        transferred=True
        return [[],['Connecting the current Revit document to MAS desktop.'],
            {'status':'connecting','analysis_started':False,'model_writes':0}]
    except Exception as error:
        report('register_native_client', error)
        raise
    finally:
        if not transferred and getattr(session,'persistent_client',None) is None:release_pending()


def _facade_preview_rows(walls, document, api, catalogue, collector):
    """Label exact native elements for preview, preserving the capture selection."""
    rows=[]
    for wall in walls:
        element=document.GetElement(wall['unique_id'])
        component=None
        if (element is not None and str(element.UniqueId)==wall['unique_id']
                and int(element.Id.Value)==wall['element_id']
                and str(element.VersionGuid)==wall['version_guid']):
            component=collector.model_component(element,api,catalogue)
        rows.append(dict(wall,component_id=component))
    return rows


def _finish_persistent_client(*,session,source_guard,application,workspace_id,document_id):
    from System import Action,Func,String,Boolean
    from Autodesk.Revit.UI import UIApplication
    from Mas.ProjectClientLifecycle import PersistentNativeClient,NativeActionRequest,NativeActionOutcome
    document=application.ActiveUIDocument.Document
    _need(str(document.ProjectInformation.UniqueId)==document_id,'NATIVE_STARTUP_DOCUMENT_CHANGED')
    document_title=' '.join(str(document.Title).split())[:512]
    adapter=session.modules['adapter']
    view=session.lifecycle_session
    native_guard=view.guard
    owner=view.modules['application_endpoints'].current_owner_endpoint(view.deployment_profile)
    owner_transport=json.loads(session.reader.read(OWNER_TRANSPORT_PIN))
    directory=session.output_directory()
    descriptor=session.modules['material_library_transport'].descriptor(owner['base_url']+'/material-pipeline/library')
    scope=dict(descriptor['assessment_scope']);scope['native_document_unique_id']=document_id
    intake=session.modules['material_library_transport'].NativePackageIntake(
        endpoint=owner['base_url']+'/material-pipeline/library',scope=scope,directory=directory,replay=session.replay)
    state={'requests':{},'delegates':None,'preview':None}
    pending=[]
    if intake.pending:
        pending.append((str(intake.current['request_id']),'import_zip','selected_elements'))
    library=session.modules['material_library_transport'].NativeLibrarySelection(
        endpoint=owner['base_url']+'/material-pipeline/library',scope=scope,directory=directory,replay=session.replay)
    if library.pending:
        pending.append((str(library.current['command']['request_id']),'existing_library','selected_elements'))
    capture_locator=_capture_locator(directory,scope)
    analysis_key=hashlib.sha256(json.dumps({key:scope[key] for key in ('project_id','assessment_session_id','native_document_unique_id')},
        sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()
    analysis_locator=directory/('analysis-current-'+analysis_key+'.json')
    _migrate_native_window_locators(session, directory, scope, capture_locator, analysis_locator)
    _detach_previous_owner_requests(session, directory, capture_locator, analysis_locator, owner['base_url'])
    analysis_state=json.loads(analysis_locator.read_bytes()) if analysis_locator.exists() else None
    capture_state=json.loads(capture_locator.read_bytes()) if capture_locator.exists() else None
    if capture_state is not None and capture_state.get('status') != 'historical_unknown' and (capture_state.get('status')=='pending'
            or analysis_state is not None and analysis_state.get('status')=='pending'
            or _native_capture_release_pending(session,directory,capture_state,document_id)
            or _native_facade_release_pending(session,directory,capture_state,document_id)):
        refs={key:capture_state.get(key) for key in ('capture_ref','submission_ref')}
        _need(all(type(value) is dict for value in refs.values()),'ORIGINAL_NATIVE_CAPTURE_PREINTENT_REQUIRES_ORIGINAL_DIAGNOSTIC')
        raw,original=_capture_original_pair(session,directory,refs);packet=json.loads(raw)
        intent=original.get('analysis_intent') or {}
        _need(packet['assessment_scope']['native_document_unique_id']==document_id,
            'ORIGINAL_CAPTURE_DOCUMENT_SCOPE_REQUIRED_NO_NEW_CAPTURE')
        if packet.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0':
            _need(original.get('analysis_intent') is None,'FACADE_CAPTURE_MUST_NOT_START_ANALYSIS')
            action,original_scope='capture_facades','building_facades'
        else:
            _need(packet.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1') and (original.get('analysis_intent') is None or intent.get('path_id') in ('A','B')),
                'ORIGINAL_MODEL_ACTION_SCOPE_REQUIRED_NO_NEW_CAPTURE')
            action=('path_b' if intent.get('path_id')=='B' else 'path_a') if intent else 'capture_model'
            original_scope=packet['observation']['selection_scope']['kind']
        command_id=hashlib.sha256(json.dumps(refs,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()
        state['requests'][command_id]=refs
        if action=='capture_model':
            session.project_connection.connection.begin_model_capture(packet['request_id'])
        pending.append((command_id,action,original_scope))
    _need(len(pending)<=1,'MULTIPLE_ORIGINAL_NATIVE_OPERATIONS_REQUIRE_EXPLICIT_ORIGINAL_RECOVERY_SELECTION')
    session.nonblocking_native=True
    def read_projection():
        native_guard();session.replay()
        try:
            if not session.project_connection.connection.connected:
                raise ConnectionError('MAS connection is offline. Saved results are unavailable.')
            session.native_saved_inspection={'mode':'model','slot_id':None}
            result=adapter.read_saved_assessment(session,projection_only=True)
            projection=result[2] if type(result) is list and len(result)==3 else None
            _need(type(projection) is dict and (projection.get('schema_version')=='mas-native-saved-scene/1.0'
                or projection.get('status') in ('SAVED_SCENE_PENDING','RUN_HISTORY_CLEARED')),
                'SAVED_NATIVE_SCENE_NOT_YET_AVAILABLE')
        except Exception as error:
            projection={'status':'SAVED_SCENE_UNAVAILABLE','reason':str(error),'analysis_started':False,'model_writes':0}
        native_guard();session.replay()
        revision = (projection.get('assessment') or projection).get('display_history_revision')
        state['display_read'] = (revision, projection.get('status'))
        return json.dumps(projection,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    def close_sources():
        failures=[]
        close_display=state.pop('close_display',None)
        if close_display is not None:
            try:close_display()
            except BaseException as error:failures.append(error)
        for close in (session.project_connection.release,lambda:adapter.close_session(session),session.close,source_guard.release_source):
            try:close()
            except BaseException as error:failures.append(error)
        if failures:
            if len(failures)==1:raise failures[0]
            raise BaseExceptionGroup('Persistent native original source close failed',failures)
        session.persistent_client=None
        state['delegates']=None
    def continue_capture(request):
        command_id=str(request.CommandId)
        pending=state['requests'].get(command_id)
        if pending is None and str(request.Action) in ('path_a','path_b','capture_model') and capture_locator.exists():
            session.replay()
            stopped=_model_capture_not_submitted(json.loads(capture_locator.read_bytes()),scope,command_id+'.model.json')
            if stopped is not None:return stopped
        _need(type(pending) is dict and set(pending)=={'capture_ref','submission_ref'},
            'EXACT_ORIGINAL_NATIVE_ACTION_RECEIPTS_REQUIRED_NO_RECAPTURE')
        raw,_=_capture_original_pair(session,directory,pending)
        path='/assessment/building-facades/capture' if json.loads(raw).get('schema_version')=='mas-canonical-building-facade-native-capture/1.0' else owner_transport['canonical_capture_path']
        return _continue_capture(session,pending,owner_endpoint=owner['base_url']+path,
            replay=session.replay,directory=directory,output_name=str(request.CommandId)+'.continued.'+__import__('uuid').uuid4().hex+'.json')
    def observation_request_id(command_id):
        # Read the original retained identity once on the Host action, never on a network timer.
        if analysis_locator.exists():
            record=json.loads(analysis_locator.read_bytes())
            if record.get('status')=='pending':return record['request_id']
        refs=state['requests'].get(command_id)
        if refs is not None:
            raw,_=_capture_original_pair(session,directory,refs)
            return json.loads(raw)['request_id']
        return None
    producer=session.modules['capture_selection']
    transport=session.modules['material_library_transport']
    catalogue=json.loads(session.reader.read(CATALOGUE_PIN))
    lifecycle=json.loads(session.reader.read(LIFECYCLE_PIN))
    endpoint=owner['base_url']+'/material-pipeline/library'
    native_observer=session.project_connection.connection

    def publish_native_update(raw):
        update=json.loads(str(raw))
        if update.get('kind')=='availability' and document_title:
            update['document_title']=document_title
            raw=json.dumps(update,ensure_ascii=False)
        native_observer.queue_native_action_update(raw)

    def with_result(status,message,result=None):
        from System.Text.Json import JsonDocument
        value=NativeActionOutcome(status,str(message))
        if result is not None:
            document=JsonDocument.Parse(json.dumps(result,ensure_ascii=False,allow_nan=False))
            try:value.Result=document.RootElement.Clone()
            finally:document.Dispose()
        return value

    def read_preview(request, parameters):
        from urllib.error import URLError
        facade=str(request.Action)=='preview_facades'
        try:
            selected=transport.descriptor(endpoint)
        except (URLError, TimeoutError, ConnectionError) as error:
            state['preview']=None
            active=application.ActiveUIDocument
            if active is None or str(active.Document.ProjectInformation.UniqueId)!=document_id:
                raise ValueError('The active Revit document changed. Preview the scope again.') from error
            count=active.Selection.GetElementIds().Count
            return with_result('not_started',
                f'Revit selection: {count} elements. The MAS assessment service is unavailable. No snapshot was captured.')
        follow=parameters.get('follow_model')
        accepted_roots=None
        if follow is not None:
            accepted=selected.get('accepted_model') or {}
            _need(accepted.get('accepted_model_ref')==follow and follow['scope']['native_document_unique_id']==document_id,
                  'CHANGED_MODEL_OR_PROJECT_REQUIRES_CURRENT_CAPTURE')
            recipe=accepted.get('recapture_scope')
            _need(recipe is not None,'CONFIRM_MODEL_SCOPE_ONCE_TO_ENABLE_AUTOMATIC_SNAPSHOTS')
            parameters=dict(recipe)
            accepted_roots=parameters.pop('accepted_roots',None)
        identity={key:selected[key] for key in ('owner_pid','transport_instance_id')}
        if facade:
            import Autodesk.Revit.DB as api

            preview=producer.inspect_building_facade_selection(session,catalogue=catalogue,**parameters)
            selection=preview['selection']
            current_document=application.ActiveUIDocument.Document
            _need(str(current_document.ProjectInformation.UniqueId)==selection['document']['unique_id'],
                'NATIVE_PREVIEW_DOCUMENT_CHANGED')
            walls=_facade_preview_rows(selection['walls'],current_document,api,catalogue,
                session.modules['building_facade_capture'])
            inventory_source=selection.get('inventory_source','selection')
            summary={'walls':walls,'geometry_only_context':selection['geometry_only_context'],
                'inventory_source':inventory_source,'method':producer.FACADE_METHOD_STATEMENT,
                'independent_wall_available':inventory_source=='selection' and len(selection['walls'])==1,
                'facade_measurement_method_options':[{'id':session.modules['contracts'].GROSS_FACADE_METHOD,
                    'label':'Gross scaffold work envelope','includes_openings_and_edge_recesses':True},
                    {'id':session.modules['contracts'].LEVEL_FACADE_METHOD,
                     'label':'Scaffold work envelope using wall level constraints',
                     'includes_openings_and_edge_recesses':True}]}
        else:
            preview=producer.inspect_model_selection(session,catalogue=catalogue,**parameters,
                **({'accepted_roots':accepted_roots} if accepted_roots is not None else {}))
            if follow is not None:
                _need((selected.get('accepted_model') or {}).get('accepted_model_ref')==follow,
                      'CHANGED_MODEL_OR_PROJECT_REQUIRES_CURRENT_CAPTURE')
            assessed=producer.apply_floor_functions(preview,owner_scope=selected['assessment_scope'],
                catalogue=catalogue,accepted_model=selected.get('accepted_model'),function_choices={})
            selection=assessed['selection']
            summary={key:assessed[key] for key in ('assessment_unit_count','scientific_native_count',
                'background_count','object_count','category_counts')}
            summary.update({key:selection[key] for key in ('scope_kind','inventory_source','glazing_groups','selection_gaps')})
            summary['objects']=[]
            for row in selection['objects']:
                item={'unique_id':row['identity']['unique_id'],'display_name':row['display_name'],
                    'element_id':row['identity']['element_id'],'component_id':row['component_id']}
                if row.get('floor_function_type') is not None:
                    item.update(floor_function_options=[value for value in producer.FLOOR_FUNCTIONS
                        if value in catalogue['main_components']],
                        suggested_function=row.get('material_slot_function'),
                        selected_function=((row.get('floor_function') or {}).get('binding') or {}).get('component_id'))
                summary['objects'].append(item)
        state['preview']=(str(request.CommandId),int(request.NativeRevision),facade,selected,identity,preview,accepted_roots)
        summary.update(status=preview['status'],document={key:selection['document'][key] for key in ('unique_id','title')})
        if len(json.dumps(summary,ensure_ascii=False).encode('utf-8'))>480000:
            state['preview']=None
            return with_result('not_started','The native preview exceeds the supported display budget. Use a smaller explicit scope.')
        return with_result('completed','Native scope preview read. No model was captured.',summary)

    def prepare_capture(request, parameters, facade):
        retained=state['preview']
        _need(retained is not None and retained[:3]==(parameters['preview_command_id'],int(request.NativeRevision),facade),
            'NATIVE_ACTION_EXACT_CURRENT_PREVIEW_REQUIRED')
        _,_,_,shown,identity,preview,accepted_roots=retained
        selected=transport.descriptor(endpoint);owner_scope=selected['assessment_scope']
        _need(all(selected.get(key)==shown.get(key) for key in
            ('owner_pid','transport_instance_id','assessment_scope','accepted_model','saved_snapshot','building_quantity_publication',
             'building_facade_capture_scope_template')),'MODEL_SELECTION_CHANGED_REFRESH_PREVIEW')
        exact_scope=dict(owner_scope);exact_scope['native_document_unique_id']=document_id
        if facade:
            _facade_action_preflight(session,directory,exact_scope)
            packet=producer.prepare_building_facade_capture(session,selection=preview,owner_scope=exact_scope,
                scope_template=selected.get('building_facade_capture_scope_template'),catalogue=catalogue,
                confirmed_complete=parameters['confirmed_complete'],independent_selected_wall=parameters['independent_selected_wall'],
                facade_measurement_method=parameters.get('facade_measurement_method'))
        else:
            exact_scope=producer.model_scope(preview,exact_scope,catalogue)
            _capture_preflight(session,directory,exact_scope)
            choices={}
            by_id={row['identity']['unique_id']:row for row in preview['selection']['objects']}
            for uid,component in parameters['floor_functions'].items():
                _need(uid in by_id,'FLOOR_FUNCTION_OUTSIDE_DISPLAYED_PREVIEW')
                choices[uid]=producer.floor_function_choice(exact_scope,by_id[uid],component,catalogue)
            accepted=selected.get('accepted_model')
            predecessor=accepted or selected.get('saved_snapshot')
            reviewed=producer.apply_floor_functions(preview,owner_scope=exact_scope,catalogue=catalogue,
                accepted_model=accepted,function_choices=choices)
            intent={'schema_version':'mas-model-acceptance-intent/1.0',
                'predecessor_model_head_sha256':None if predecessor is None else predecessor['model_head_sha256']}
            packet=producer.prepare_model_capture(session,selection=reviewed,owner_scope=exact_scope,catalogue=catalogue,
                acceptance_intent=intent,confirmed_building=parameters['confirmed_building'],
                facade_publication=selected.get('building_quantity_publication'),accepted_model=accepted,function_choices=choices,
                **({'accepted_roots':accepted_roots} if accepted_roots is not None else {}))
        return packet,identity

    def dispatch(current_application,request,is_continuation):
        native_guard.verify_external_action(request)
        action=str(request.Action);command_id=str(request.CommandId)
        if action=='import_zip':
            _need(is_continuation and intake.current is not None
                and str(intake.current['request_id'])==command_id,'EXACT_LEGACY_IMPORT_CONTINUATION_REQUIRED')
            observed=intake.recover() if intake.pending else intake.status()
            return NativeActionOutcome('completed' if observed['outcome'] in ('registered','rejected') else 'unknown',
                'Original ZIP import '+observed['outcome']+'. Request: '+observed['request_id'])
        if action=='existing_library':
            _need(is_continuation and library.current is not None
                and str(library.current['command']['request_id'])==command_id,'EXACT_LEGACY_LIBRARY_CONTINUATION_REQUIRED')
            result=library.read()
            return NativeActionOutcome('completed' if result.get('release_acknowledged') is True else 'unknown',
                'Original library operation '+str(result.get('outcome'))+'.')
        facade=action=='capture_facades'
        if is_continuation:
            result=continue_capture(request)
        else:
            parameters=json.loads(str(request.Parameters))
            if action in ('preview_scope','preview_facades'):
                try:return read_preview(request,parameters)
                except Exception as error:return with_result('not_started',str(error))
            _need(action in ('capture_model','capture_facades'),'EXPLICIT_DESKTOP_NATIVE_ACTION_REQUIRED')
            try:packet,identity=prepare_capture(request,parameters,facade)
            except Exception as error:return with_result('not_started',str(error))
            if not facade:native_observer.begin_model_capture(packet['request_id'])
            filename=command_id+('.facades.json' if facade else '.model.json')
            capture_error=None
            try:
                result=_execute_native_action(session=session,
                    command={'action':'capture_building_facades' if facade else 'capture_model',
                             'request':{'packet':packet,'owner_identity':identity}},
                    catalogue=catalogue,lifecycle=lifecycle,source_admission_guard=session.replay,
                    adapter=adapter,view=view,retained_command=session.replay,directory=directory,
                    name=filename,submission_path=directory/(filename.removesuffix('.json')+'.submission.json'),
                    owner_base=owner['base_url'],owner_transport=owner_transport)
                if not facade:
                    packet_raw=session.reader.read(result[1]['submission']['capture_ref'])
                    result=_finish_selection_analysis(session,packet_raw,{},result)
            except BaseException as error:
                capture_error=error
                if capture_locator.exists():
                    stopped=_model_capture_not_submitted(json.loads(capture_locator.read_bytes()),scope,filename)
                    if stopped is not None:return with_result('not_started',stopped[1]['first_error']['reason'])

            finally:
                try:_remember_native_capture(session,directory,state['requests'],command_id,capture_kind='facades' if facade else 'model')
                except BaseException as receipt_error:
                    if capture_error is None:raise
                    capture_error.add_note('Original native receipt retention failed: '+str(receipt_error))
            state['preview']=None
            if capture_error is not None:
                outcome=with_result('unknown',str(capture_error))
                outcome.ObservationRequestId=observation_request_id(command_id)
                return outcome
        status,message=(_native_facade_result_state(session,directory,state['requests'].get(command_id),result)
            if facade else _native_result_state(result))
        body=result[1] if type(result) is list and len(result)>1 and type(result[1]) is dict else {}
        submitted=(body.get('submission') or {}).get('owner_response') or {}
        # An original commitment proof resolves capture, but the normal current
        # attachment/publication path owns the selected native model reference.
        applies=not facade and submitted.get('schema_version')!='mas-canonical-model-capture-committed-readback/1.0'
        if not facade and is_continuation and status=='completed' and body.get('capture_only_completed'):
            accepted=submitted.get('accepted_model_ref')
            if applies and accepted is not None:native_observer.record_model_capture(accepted,(body.get('submission') or {})['request_id'])
        outcome=with_result(status,message,{'accepted_model_ref':submitted.get('accepted_model_ref'),
            'request_id':(body.get('submission') or {}).get('request_id'),'analysis_started':False,
            'follow_up_pending':_capture_pending_phases(submitted),'applies_to_current_model':applies,
            **({'facade_quantity_saved':submitted.get('status')=='PREPARED'} if facade else {})}
            if status=='completed' and action in ('capture_model','capture_facades') else None)
        if status=='unknown':outcome.ObservationRequestId=observation_request_id(command_id)
        return outcome

    delegates=(Action(lambda:session.replay(custody_only=True)),Action(close_sources),
        Action(native_guard.refresh_manual_entry),Action(lambda:None if state.get('display_refresh_active') else _wake_desktop(session)),Func[String](read_projection),
        Action[String](publish_native_update),
        Func[UIApplication,NativeActionRequest,Boolean,NativeActionOutcome](dispatch))
    state['delegates']=delegates
    close_display=_observe_saved_geometry(application,native_observer,native_guard,document_id,state)
    try:
        client=PersistentNativeClient.Open(application,workspace_id,document_id,*delegates)
    except BaseException:
        close_display()
        raise
    source_guard.persistent_source_owned=True
    session.persistent_client=client
    state['close_display']=close_display
    if pending:
        command_id,action,original_scope=pending[0]
        client.RestoreOriginal(NativeActionRequest(workspace_id+':'+document_id,command_id,workspace_id,
            document_id,action,original_scope,0),'An original operation is pending. Its exact receipts remain retained.')
        observed=observation_request_id(command_id)
        if observed is not None:client.ObserveOriginalRequest(observed)
        client.ReadOriginalOnce()
    client.PublishState()
    if native_observer.latest_progress is not None:
        PersistentNativeClient.ObserveProgress(workspace_id,document_id,
            json.dumps(native_observer.latest_progress,separators=(',',':')))
