"""Resolve installation facts separately from preselected immutable Source."""
from copy import deepcopy
from pathlib import Path
from .batch_contract import document, need, sha


def resolve_native_binding(*, binding, profile, config, root, native, broker, resources, installation=None):
    selected = binding["native"]
    if set(selected) != {"original_installer_bootstrap"}:
        return binding, None
    expected = selected["original_installer_bootstrap"]
    need(type(expected) is dict and set(expected) == {"operation_id", "effect_sha256", "config_sha256"},
         "CANONICAL_ORIGINAL_INSTALLER_OPERATION_SELECTION_REQUIRED")
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    actual_installation, actual_profile = installation_instance_and_profile()
    need((installation is None or installation == actual_installation) and
         actual_profile.get("shared_evidence_pool") == profile, "CANONICAL_CURRENT_INSTALLATION_PROFILE_MISMATCH")
    ref = actual_installation["configuration_refs"].get("shared_evidence_pool_bootstrap")
    need(type(ref) is dict and set(ref) == {"workspace_relative_path", "bytes", "sha256"},
         "CANONICAL_ACTUAL_INSTALLATION_BOOTSTRAP_RECEIPT_REQUIRED")
    relative = Path(ref["workspace_relative_path"])
    need(not relative.is_absolute() and ".." not in relative.parts, "CANONICAL_INSTALLER_RECEIPT_RELATIVE_PATH_REQUIRED")
    resources.enter_context(broker.file_lease())
    resources.enter_context(broker.raw_bytes(ref["bytes"]))
    held = native.HeldFile(Path(root) / relative, {"bytes": ref["bytes"], "sha256": ref["sha256"]}, create=False)
    resources.callback(held.close)
    raw = held.read_metadata(ref["bytes"])
    need(len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "CANONICAL_INSTALLATION_BOOTSTRAP_RECEIPT_CHANGED")
    result = document(raw)
    need((result.get("status") == "canonical_original_pool_imports_committed" or
          result.get("status") == "CREATED_EMPTY" and result.get("imported_records")==0 and result.get("import_receipts")==[]) and
         result.get("project_Store_opened") is False and type(result.get("import_receipts")) is list,
         "CANONICAL_ORIGINAL_INSTALLER_COMMITTED_POOL_RESULT_REQUIRED")
    receipt = result["creator"]
    need(receipt.get("schema_version") == "mas-original-installer-shared-evidence-bootstrap-receipt/1.0"
         and receipt.get("pool_id") == config["pool_id"]
         and all(receipt.get(key) == expected[key] for key in expected),
         "CANONICAL_INSTALLER_OPERATION_EFFECT_CONFIG_OR_POOL_MISMATCH")
    held.replay(hash_bytes=False)
    resolved = deepcopy(binding)
    resolved["native"] = deepcopy(receipt["native"])
    def replay():
        current_installation, current_profile = installation_instance_and_profile()
        need(current_installation == actual_installation and current_profile.get("shared_evidence_pool") == profile,
             "CANONICAL_INSTALLER_INSTANCE_OR_PROFILE_CHANGED")
        held.replay(hash_bytes=False)
    return resolved, replay
