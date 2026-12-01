"""Root-bound current collectors and retained original capture provenance.

This private seam is called only after MultiWallAdmission's genuine Authority,
accepted delivery, current nonrevocation and finite runtime have been held.
Validating a value here is not an admission. No alias is executed, imported or
used to qualify a new capture. Archive/preparation/scientific policy identity
and the original Store accepted-result read path remain unchanged.
"""
from __future__ import annotations

import copy
import hashlib
import re

from eco_service_intake_candidate.file_custody import relative
from .inputs import PREFIX, document, need, pin


SCHEMA = "structure-mas-current-capture-source-binding/1.2"
COLLECTOR_FAMILY = 'manual-revit-edit-current-wall-capture-and-owner-a/12.0'
CURRENT_COLLECTOR_PATHS = frozenset(['.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r1/owner_content.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r2/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/bootstrap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/host.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/BUILD_R5.json', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/MAS.Revit2026.NativePayloadStorage.R5.dll', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/PayloadString.cs', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/build_helper.ps1', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_client.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r2/applicability_projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/applicability_projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/feedback_contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_display_ranges.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_ranges_r1/builder.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_dimension_identity_r1.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/path_b_start_freeze_r1/inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/thickness_applicability.py', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/bootstrap.py', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/cycle.py', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/feedback.py', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native49_client_transport_delta_r1/user_entry_r13/node_caller.py', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r3/READ_SOURCE_LOCK_R3.json', '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r3/bridge_cli.py'])
# Two exact qualified layouts; never a union or a path-prefix fallback.
PRODUCT_COLLECTOR_PATHS = frozenset(['.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r1/owner_content.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r2/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/bootstrap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/host.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/BUILD_R5.json', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/MAS.Revit2026.NativePayloadStorage.R5.dll', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/PayloadString.cs', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/build_helper.ps1', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_client.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r2/applicability_projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/applicability_projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r4/feedback_contracts.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/READ_SOURCE_LOCK_R3.json', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_read_bridge_r3/bridge_cli.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/bootstrap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/cycle.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/feedback.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/node_caller.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_display_ranges.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/env_candidate_ranges_r1/builder.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/material_dimension_identity_r1.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/path_b_start_freeze_r1/inputs.py', '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/thickness_applicability.py'])
RETAINED_CAPTURE_EXECUTE_AUTHORIZATION = {'collector_family': 'manual-revit-edit-current-wall-capture-and-owner-a/10.0', 'capture_pin': {'bytes': 183338, 'sha256': 'facb693144c2114a8405d81b5ba2cdd746db03c30ee205548d87ef4bfb93d060'}, 'preparation_sha256': '6ff8fb86e4125c4d4ca984da9763f83c3d269a1469468946c307d8a343d5ce1c', 'capture_source_refs': [{'bytes': 16644, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/contracts.py', 'sha256': '08b3f09e549ac665c114ffc8fb91716ccae19ca976c9878ab583ba4327a301a2'}, {'bytes': 9405, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/cycle.py', 'sha256': '249f2ecd5e6f7f718103a894df68ac5d6a412c4dc8374ba2424d2bc3e1e7cd65'}, {'bytes': 7610, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/current_design_feedback_r1/renderer.py', 'sha256': '9f447c8f9bf3e57df90fd575312c8f903e3b0d249c13bb6c44acfc189b25e11e'}, {'bytes': 5430, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r1/owner_content.py', 'sha256': '9f27f5df95677a65d5604b21a2ae7635f6c2cb86c064fefb6d1eb0e002dc5e2e'}, {'bytes': 14124, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r2/contracts.py', 'sha256': '4b3cbe3deb058325e9759a85a43020911eff49002ef4d6307e41e7351affee0a'}, {'bytes': 14125, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/bootstrap.py', 'sha256': '9cdb67b8e84fc97730a37509599f65c4821e22b558edb3eeec6732c881a0fbe4'}, {'bytes': 28169, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/host.py', 'sha256': 'efa840434997d6eafc76ea9c665786d390d9c1d8978a42c8c73fdad5056c579e'}, {'bytes': 3917, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/BUILD_R5.json', 'sha256': '31880eb8651d70db45e3363aad7e7495044828759a25ef48d96eaa428898993e'}, {'bytes': 3072, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/MAS.Revit2026.NativePayloadStorage.R5.dll', 'sha256': '03c95762c7ce2a55b263cd97a85ecac1ccdde0774fbbd21628c19e3a4519d918'}, {'bytes': 1135, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/PayloadString.cs', 'sha256': '528c39200219123c621d1ac3bcc5e6240ac18fa6e0edd7f0357167b53f6e79d5'}, {'bytes': 10133, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r5/native/build_helper.ps1', 'sha256': '867b1644bfda9ba4f56937b5e41b53324c0810c15f30c1099fb91306e9137e31'}, {'bytes': 6941, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/bridge_client.py', 'sha256': '4bbb105c5a329cd19cf6c74dc32c1465b6f81277e3b6984610972b4bfffd2ca5'}, {'bytes': 19106, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/contracts.py', 'sha256': '831f0a7e897e132197e23e0a57182ba24eb2462e0e1addd9f35179022d15ab34'}, {'bytes': 5996, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/feedback.py', 'sha256': '7b3ca1909d7cb1eee1c6cc42cac82840ff88da95d34c37bf44d0095ffa01caf8'}, {'bytes': 10949, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r1/host_adapter.py', 'sha256': '372b6ea75f07d86187cf8f306769d56bf10c15eaa5066907456480e73ea58550'}, {'bytes': 8344, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/component_heatmap.py', 'sha256': '6f22096e678d647c0f9745df13425ccc545192610818fafbfc25bf7544eb3c57'}, {'bytes': 12162, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/new_model_display_r1/projection.py', 'sha256': '53c9d21b7377b087c2403b7dc24d40c2995d30637ece699c3d5aa0f875fad1a9'}, {'bytes': 28226, 'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/mas/path_b_start_freeze_r1/inputs.py', 'sha256': '83fcbc373303afb41c92e303fa6e61a897f2c4307b19eadc286b97ca90bbb9a2'}, {'bytes': 27727, 'relative_path': '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/user_entry_r10/bootstrap.py', 'sha256': '4952bc8a4cd02ab18ffc4303c0c1129420ac970ab3a94d6c1e3208dcc5cb2412'}, {'bytes': 13052, 'relative_path': '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r2/READ_SOURCE_LOCK_R2.json', 'sha256': '6a2acfe2c9ee76688f72be0cdd513c278f2909b9c5757d869592951c7cddac66'}, {'bytes': 10116, 'relative_path': '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/source/material_library_read_bridge_r2/bridge_cli.py', 'sha256': '764d6956872babffb400f97d90979e2a7c2812e25813248f275709493ddcc07b'}, {'bytes': 33119, 'relative_path': '.bounded/mas_seven_agent_production_bridge_20261012_r1/native_edit_bridge_delta_r1/user_entry_r10/node_caller.py', 'sha256': 'af2bd13c65bdd7216dcacf264975d528a27847e3de2071dd8dd042a902dd2cd5'}], 'permitted_use': ['current_design_execute'], 'new_capture_allowed': False, 'scientific_admission_created': False}
HISTORY_PREFIX = PREFIX + "mas/new_model_multiwall_r1/root_binding/capture_source_history/"
ORIGINAL_PROJECTION_REF = {
    "relative_path": PREFIX + "eco_execution_r7/new_model_candidate_r1/SEALED_NEW_MODEL_COMMON_SOURCE_R10.json",
    "bytes": 215497, "sha256": "390324b8fb0ddbd913ca4e05df2099b080fc30a97e22679b8bbcd6eae7544dfc"}
ORIGINAL_COMMIT = "c4cbc6d01f93413694baa173951824c9b0f52242"
ORIGINAL_TREE = "8bc4067fc7d0fe6bf96ec534125d563707ee842b"
PERMITTED_USE = {"current": ["new_capture", "current_design_execute"],
                 "historical": ["read_original_accepted_publication"]}
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_GIT = re.compile(r"[0-9a-f]{40}\Z")
_FIELDS = {"collector_family", "schema_version", "issuer", "current_binding", "fixture_only", "scientific_admission_created",
           "assessment_policy_ref", "runtime_vector_ref", "current_capture_source_refs",
           "historical_only_original_capture_source_refs", "historical_source_aliases", "permitted_use",
           "retained_capture_execute_authorization"}


def _ref(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"},
         "CAPTURE_BINDING_CLOSED_EXACT_REF_REQUIRED")
    name = relative(value["relative_path"]).as_posix()
    need(name == value["relative_path"] and type(value["bytes"]) is int and value["bytes"] > 0
         and type(value["sha256"]) is str and _HEX.fullmatch(value["sha256"]),
         "CAPTURE_BINDING_EXACT_REF_INVALID")
    return value


def _key(value):
    value = _ref(value)
    return value["relative_path"], value["bytes"], value["sha256"]


def _refs(values):
    need(type(values) is list and bool(values), "CAPTURE_BINDING_FINITE_REFS_REQUIRED")
    result = {_ref(value)["relative_path"]: value for value in values}
    need(len(result) == len(values), "CAPTURE_BINDING_DUPLICATE_CANONICAL_REF")
    return result


def _validate_binding(value, *, issuer, current_binding, assessment_policy_ref,
                      runtime_vector_ref, original_refs):
    """Closed Source validation only; the caller still owns authority custody."""
    need(type(value) is dict and set(value) == _FIELDS, "CAPTURE_BINDING_CLOSED_RECORD_REQUIRED")
    need(value["schema_version"] == SCHEMA and value["issuer"] == issuer
         and value["current_binding"] == current_binding and value["fixture_only"] is False
         and value["scientific_admission_created"] is False, "CAPTURE_BINDING_ROOT_SCOPE_REQUIRED")
    need(_key(value["assessment_policy_ref"]) == _key(assessment_policy_ref)
         and _key(value["runtime_vector_ref"]) == _key(runtime_vector_ref),
         "CAPTURE_BINDING_CURRENT_POLICY_OR_RUNTIME_JOIN")
    need(value["permitted_use"] == PERMITTED_USE, "CAPTURE_BINDING_OPERATION_BOUNDARY_CHANGED")
    need(value["retained_capture_execute_authorization"] == RETAINED_CAPTURE_EXECUTE_AUTHORIZATION,
         "CAPTURE_BINDING_SOLE_NATIVE48_RETAINED_EXECUTION_SCOPE_CHANGED")
    original = _refs(original_refs)
    historical = _refs(value["historical_only_original_capture_source_refs"])
    current = _refs(value["current_capture_source_refs"])
    need(value["historical_only_original_capture_source_refs"] == original_refs,
         "CAPTURE_BINDING_ORIGINAL_HISTORY_CHANGED")
    need(value["collector_family"] == COLLECTOR_FAMILY and set(current) in (CURRENT_COLLECTOR_PATHS, PRODUCT_COLLECTOR_PATHS),
         "CAPTURE_BINDING_MANUAL_COLLECTOR_FAMILY_OR_PATH_SET_CHANGED")
    # The genuine Root delivery/nonrevocation/runtime join additionally binds
    # every current byte tuple. Original retired collectors need exact aliases.
    changed = {name for name in original if name not in current or current[name] != historical[name]}
    aliases = value["historical_source_aliases"]
    need(type(aliases) is list and len(aliases) == len(changed), "CAPTURE_BINDING_ALIAS_COVERAGE_REQUIRED")
    seen, retained = set(), set()
    for alias in aliases:
        need(type(alias) is dict and set(alias) == {"canonical_ref", "retained_ref", "source_origin"},
             "CAPTURE_BINDING_CLOSED_ALIAS_REQUIRED")
        canonical, target = _ref(alias["canonical_ref"]), _ref(alias["retained_ref"])
        name = canonical["relative_path"]
        need(name in changed and name not in seen and canonical == original[name],
             "CAPTURE_BINDING_ALIAS_NOT_ACTUALLY_REPLACED")
        need(target["relative_path"].startswith(HISTORY_PREFIX)
             and target["relative_path"] not in retained and target["relative_path"] not in current
             and {k: target[k] for k in ("bytes", "sha256")} == {k: canonical[k] for k in ("bytes", "sha256")},
             "CAPTURE_BINDING_HISTORICAL_ALIAS_SCOPE_OR_BYTES")
        origin = alias["source_origin"]
        need(type(origin) is dict and set(origin) == {"projection_ref", "commit", "tree", "source_path", "git_blob"}
             and origin["projection_ref"] == ORIGINAL_PROJECTION_REF and origin["commit"] == ORIGINAL_COMMIT
             and origin["tree"] == ORIGINAL_TREE and type(origin["git_blob"]) is str
             and _GIT.fullmatch(origin["git_blob"]), "CAPTURE_BINDING_ORIGINAL_SOURCE_ORIGIN_REQUIRED")
        relative(origin["source_path"])
        seen.add(name)
        retained.add(target["relative_path"])
    need(seen == changed, "CAPTURE_BINDING_ALIAS_COVERAGE_REQUIRED")
    return value


def _load_capture_source_binding(admission, *, source_projection, nonrevocation, runtime_vector):
    """Private normal load; qualification is the enclosing fixed owner load."""
    ref = admission.delivery.get("capture_source_binding_ref")
    need(ref is not None, "CURRENT_DESIGN_CAPTURE_SOURCE_BINDING_NOT_BOUND")
    _ref(ref)
    source_rows = {row["installed_relative_to_workspace"]: row for row in source_projection["members"]}
    def root_member(expected):
        row = source_rows.get(_ref(expected)["relative_path"])
        need(row is not None and {k: row[k] for k in ("bytes", "sha256")} ==
             {k: expected[k] for k in ("bytes", "sha256")}, "CAPTURE_BINDING_OUTSIDE_ACCEPTED_ROOT_SOURCE")
        return row
    root_member(ref)
    need(nonrevocation.get("capture_source_binding_ref") == ref, "CAPTURE_BINDING_CURRENT_NONREVOCATION_JOIN")
    value = _validate_binding(document(admission.read(ref)), issuer=admission.policy["issuer"],
        current_binding=admission.policy["current_binding"], assessment_policy_ref=admission.delivery["policy_ref"],
        runtime_vector_ref=admission.delivery["runtime_vector_ref"], original_refs=admission.policy["capture_source_refs"])
    runtime_keys = {_key(item) for item in runtime_vector["files"]}
    for item in value["current_capture_source_refs"]:
        need(_key(item) in runtime_keys, "CAPTURE_BINDING_CURRENT_COLLECTOR_OUTSIDE_RUNTIME")
        admission.read(item)
    validated_aliases = {}
    for alias in value["historical_source_aliases"]:
        original, target, origin = alias["canonical_ref"], alias["retained_ref"], alias["source_origin"]
        root_member(origin["projection_ref"])
        target_row = root_member(target)
        projection = document(admission.read(origin["projection_ref"]))
        need(projection.get("schema_version") == "mas-exact-eco-consumer-source-projection/1.0"
             and projection.get("commit") == origin["commit"] and projection.get("tree") == origin["tree"],
             "CAPTURE_BINDING_ORIGINAL_PROJECTION_JOIN")
        expected_row = {"source_path": origin["source_path"], "installed_relative_to_workspace": original["relative_path"],
            "git_blob": origin["git_blob"], "bytes": original["bytes"], "sha256": original["sha256"]}
        need(projection.get("members", []).count(expected_row) == 1
             and target_row["git_blob"] == origin["git_blob"], "CAPTURE_BINDING_ORIGINAL_BLOB_MEMBERSHIP_JOIN")
        projected_alias = {**expected_row, "installed_relative_to_workspace": target["relative_path"]}
        admission.authority._projection({"commit": origin["commit"], "tree": origin["tree"], "members": [projected_alias]})
        raw = admission.read(target)
        need(pin(raw) == {k: original[k] for k in ("bytes", "sha256")} and
             hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest() == origin["git_blob"],
             "CAPTURE_BINDING_RETAINED_ORIGINAL_BYTES_DRIFT")
        validated_aliases[_key(original)] = target
    # This exact original authorization may retain replaced bytes through an
    # alias only after every alias has passed its original origin/blob replay.
    # Current collectors and the authorization's own tuple list stay unchanged.
    for item in value["retained_capture_execute_authorization"]["capture_source_refs"]:
        row = source_rows.get(item["relative_path"])
        expected = item
        if row is None or {k: row[k] for k in ("bytes", "sha256")} != {k: item[k] for k in ("bytes", "sha256")}:
            expected = validated_aliases.get(_key(item), item)
        root_member(expected)
        admission.read(expected)
    return copy.deepcopy(value), copy.deepcopy(ref)


def _assert_current_capture_sources(capture, binding, *, capture_pin=None, preparation_sha256=None):
    """New captures require only actual current code; no historical fallback."""
    need(type(binding) is dict and binding.get("schema_version") == SCHEMA,
         "CURRENT_DESIGN_CAPTURE_SOURCE_BINDING_NOT_BOUND")
    refs = capture.get("source_refs")
    need(type(refs) is list, "CURRENT_DESIGN_CAPTURE_SOURCE_REFS_REQUIRED")
    current = _refs(binding["current_capture_source_refs"])
    authorization = binding.get("retained_capture_execute_authorization")
    if (authorization == RETAINED_CAPTURE_EXECUTE_AUTHORIZATION
            and capture_pin == authorization["capture_pin"]
            and preparation_sha256 == authorization["preparation_sha256"]):
        # The caller supplies pin(actual raw capture), not a reconstructed DTO.
        # Exact old Source tuples remain Root-held. All owning input, native,
        # project, scientific, predecessor and Store gates still execute.
        current = _refs(authorization["capture_source_refs"])
    for expected in current.values():
        same_path = [item for item in refs if type(item) is dict and item.get("relative_path") == expected["relative_path"]]
        need(len(same_path) == 1 and {k: same_path[0].get(k) for k in ("relative_path", "bytes", "sha256")} == expected,
             "CURRENT_DESIGN_CURRENT_COLLECTOR_SOURCE_NOT_BOUND")
    historical = {(alias["canonical_ref"]["bytes"], alias["canonical_ref"]["sha256"])
                  for alias in binding["historical_source_aliases"]}
    for item in refs:
        if type(item) is dict:
            need((item.get("bytes"), item.get("sha256")) not in historical
                 and not str(item.get("relative_path", "")).startswith(HISTORY_PREFIX),
                 "CURRENT_DESIGN_HISTORICAL_ALIAS_IS_NOT_CURRENT_CAPTURE")
