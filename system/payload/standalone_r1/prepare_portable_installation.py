"""Generate explicit original-installer policy from its retained local facts.

This is configuration preparation, not an installer, registry or Store writer.
The caller retains/replays both original native directory objects until commit.
"""
from copy import deepcopy
from pathlib import Path

from installation_instance import NATIVE_KEYS, RECORD_RELATIVE, prepare_root_layout, need, _pin, _source_identity, _logical_root


def prepare_instance_policy(*, operation_id, app_directory, data_directory, source_origin,
                            release_artifact, configuration_refs, before):
    need(type(operation_id) is str and operation_id, "ORIGINAL_INSTALLATION_OPERATION_REQUIRED")
    for held in (app_directory, data_directory):
        held.replay()
        need(type(held.native_identity) is dict and all(key in held.native_identity for key in NATIVE_KEYS),
             "ORIGINAL_HELD_NATIVE_DIRECTORY_REQUIRED")
    _source_identity(source_origin)
    layout = prepare_root_layout(app_root=app_directory.path, shared_data_root=data_directory.path,
        app_identity={key: app_directory.native_identity[key] for key in NATIVE_KEYS},
        shared_data_identity={key: data_directory.native_identity[key] for key in NATIVE_KEYS})
    if before is not None:
        need(type(before) is dict and set(before) == {"bytes", "sha256", "native_identity"},
             "ORIGINAL_INSTALLATION_PREIMAGE_REQUIRED")
        _pin({key: before[key] for key in ("bytes", "sha256")})
    return {"schema_version": "mas-installation-instance-policy/1.1", "authorized": True,
        "operation_id": operation_id, "target_relative_to_runtime": RECORD_RELATIVE,
        "before": deepcopy(before), "deployment_root": deepcopy(layout["app_root"]), "root_layout": layout,
        "source_origin": deepcopy(source_origin), "release_artifact": deepcopy(release_artifact),
        "configuration_refs": deepcopy(configuration_refs)}


def portable_artifact_members(selected_members, *, qualified_package_roots=()):
    """Derive physical bundle locators while preserving all original logical refs."""
    prefix = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/"
    output, physical = [], set()
    for member in selected_members:
        row = deepcopy(member)
        logical = row["logical_relative_path"]
        if logical.startswith(prefix):
            relative = logical[len(prefix):]
            if relative == "dynamo/unified21_identity_r1/graph.dyn":
                relative = "dynamo/MAS Assessment.dyn"
        else:
            matches = [package for package in qualified_package_roots
                       if logical.startswith(package["logical_root"].rstrip("/") + "/")]
            need(len(matches) == 1, "PORTABLE_QUALIFIED_SOFTWARE_PACKAGE_ROOT_REQUIRED")
            package = matches[0]
            relative = package["physical_root"].rstrip("/") + "/" + logical[len(package["logical_root"].rstrip("/")) + 1:]
        need(not Path(relative).is_absolute() and ".." not in Path(relative).parts
             and relative.casefold() not in physical, "PORTABLE_PHYSICAL_MEMBER_CONFLICT")
        row["relative_path"] = relative
        physical.add(relative.casefold())
        output.append(row)
    return output


def runtime_configuration_documents(app_root):
    """Original installer generates local paths; no runtime is created here."""
    app = _logical_root(app_root)
    base = app / "standalone_runtime_r1/python.3.13.5/tools"
    content = ("home = " + str(base) + "\ninclude-system-site-packages = false\nversion = 3.13.5\n"
               "executable = " + str(base / "python.exe") + "\n")
    return {"standalone_runtime_r1/venv/pyvenv.cfg": content.encode("utf-8")}
