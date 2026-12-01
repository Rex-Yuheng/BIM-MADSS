"""Post-seal Root data authoring, never runtime activation or Store execution.

The finite consumer projection is sealed first. This tool then produces only
deployment.prepared.json; the original Root must publish those exact bytes in
its clean source/copy vector at the fixed deployment.json path. The production
CLI accepts no projection, profile path, owner module or counter override.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import re

from standalone_core import backed_write, canonical, digest, document, need
from mas_standalone import CONFIG, FUTURE_OWNER_MODULE, HERE, MAS, TEMPLATE, WORKSPACE, read_pin


def required_source_paths():
    files = [HERE / name for name in (
        "standalone_core.py", "mas_standalone.py", "owner_lifecycle.py", "api_launcher.py",
        "prepare_deployment_profile.py", "deployment.template.json", "mas.ps1", "display_server.mjs",
        "web_overlay/business-panel.mjs", "web_overlay/business-panel.css")]
    files += [MAS / "path_b_start_freeze_r1/runner_persistence_r1.py",
              MAS / "eco_persistence_api_r1.py", MAS / "eco_result_persistence_r1/admission.py"]
    return {path.relative_to(WORKSPACE).as_posix() for path in files}


def build_profile_candidate(projection, *, persistence_version=None):
    """Validate an explicit finite Source projection; return uninstalled data."""
    need(type(projection) is dict and set(projection) == {"commit", "tree", "members"}
         and all(type(projection[key]) is str and re.fullmatch(r"[0-9a-f]{40}", projection[key])
                 for key in ("commit", "tree")), "EXACT_SEALED_CONSUMER_PROJECTION_REQUIRED")
    config = document(TEMPLATE.read_bytes())
    need(config["schema_version"] == "mas-standalone-fixed-deployment/1.0" and config["fixture_only"] is False
         and config["owner_cold_start_binding"] is None, "UNBOUND_SOURCE_TEMPLATE_REQUIRED")
    paths, pins = set(), []
    need(type(projection["members"]) is list and bool(projection["members"]), "FINITE_CONSUMER_MEMBERS_REQUIRED")
    for member in projection["members"]:
        need(type(member) is dict and set(member) == {"source_path", "installed_relative_to_workspace",
             "git_blob", "bytes", "sha256"}, "EXACT_CONSUMER_MEMBER_REQUIRED")
        name = member["installed_relative_to_workspace"]
        need(name.casefold() not in paths and name != CONFIG.relative_to(WORKSPACE).as_posix(),
             "DUPLICATE_OR_SELF_REFERENCING_PROFILE_SOURCE")
        paths.add(name.casefold())
        pin = {"relative_path": name, "bytes": member["bytes"], "sha256": member["sha256"]}
        raw = read_pin(pin)
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()
        need(blob == member["git_blob"], "CONSUMER_SOURCE_GIT_BLOB_MISMATCH")
        pins.append(pin)
    need({path.casefold() for path in required_source_paths()}.issubset(paths),
         "STANDALONE_EXECUTABLE_SOURCE_NOT_IN_SEALED_CONSUMER")
    config["source_pins"] = sorted(pins, key=lambda row: row["relative_path"])
    need(persistence_version in (None, "current798_r1"), "EXACT_PERSISTENCE_VERSION_REQUIRED")
    if persistence_version is not None:
        config["schema_version"] = "mas-standalone-fixed-deployment/1.1"
    config["owner_cold_start_binding"] = {
        "schema_version": "mas-standalone-root-persistence-profile/1.0",
        "admission_id": "ROOT-ECO-RESULT-PERSISTENCE-R5-20261011-R1",
        "consumer_source_commit": projection["commit"], "owner_module": FUTURE_OWNER_MODULE,
        "restart_policy": "same_original_store_normal_close_existing_only",
        "initial_prior_owner_constructors": 9}
    if persistence_version is not None:
        config["owner_cold_start_binding"].update(
            schema_version="mas-standalone-root-persistence-profile/1.1", persistence_version=persistence_version)
    return canonical(config)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--consumer-source-projection", required=True,
        help="Explicit already-sealed finite projection; ordinary Source authoring only.")
    parser.add_argument("--persistence-version", choices=("current798_r1",))
    args = parser.parse_args(argv)
    projection_path = Path(args.consumer_source_projection)
    raw = build_profile_candidate(document(projection_path.read_bytes()), persistence_version=args.persistence_version)
    destination = HERE / "deployment.prepared.json"
    backed_write(destination, raw)
    receipt = {"schema_version": "mas-standalone-root-profile-preparation/1.0-source",
        "fixture_only": False, "runtime_activation": False, "Store_constructed": False,
        "consumer_commit": document(raw)["owner_cold_start_binding"]["consumer_source_commit"],
        "prepared_pin": {"relative_path": destination.relative_to(WORKSPACE).as_posix(),
                         "bytes": len(raw), "sha256": digest(raw)},
        "fixed_root_delivery_target": CONFIG.relative_to(WORKSPACE).as_posix(),
        "required_next_step": "original_Root_clean_source_and_exact_accepted_delivery_copy_member"}
    backed_write(HERE / "deployment.prepared.receipt.json", canonical(receipt))
    print(canonical(receipt).decode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
