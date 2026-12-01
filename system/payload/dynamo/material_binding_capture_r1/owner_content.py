"""Fixed existing local issued members for engineering material import only.

The COL Return supplies exact locators. It is not itself a release. Every
referenced issued manifest/member/profile is retained and checked separately;
no raw dossier, sibling workspace, cost amount, or calculation is read here.
Human authorization covers the new-project engineering operation. Scientific
admission and method/use permission remain with their existing owning seams.
"""
import copy
import json
from pathlib import PurePosixPath

from .contracts import CONTENT_CONTRACT, exact_pin, need, validate_content

SOURCE_BINDING_PIN = {
    "relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_binding_capture_r1/LOCAL_FORMAL_CONTENT_BINDING_R1.json",
    "bytes": 12334, "sha256": "e603c46dbf0f5d5a8c683ed0126e6b675b8606420eb3ea318e7312d2b1a12bbf"}


def _json(raw):
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, "DUPLICATE_SOURCE_JSON_KEY")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda value: (_ for _ in ()).throw(ValueError("NONFINITE_SOURCE_JSON")))


def _child(manifest_pin, artifact):
    name = artifact["path"]
    probe = {"relative_path": name, "bytes": artifact["bytes"], "sha256": artifact["sha256"]}
    exact_pin(probe)
    probe["relative_path"] = (PurePosixPath(manifest_pin["relative_path"]).parent / name).as_posix()
    return exact_pin(probe)


def _validate_member(row, manifest, member, profile):
    release = row["release_binding"]
    identity = row["library_identity"]
    need(manifest.get("schema_version") == "construction-static-material-release-manifest/1.0"
         and manifest.get("formal_release_issued") is True
         and manifest.get("publication_state") == "construction_owner_reviewed_immutable_static_release"
         and manifest.get("mode_id") == identity["mode_id"] == "material_mode", "EXISTING_ISSUED_MATERIAL_MODE_RELEASE_REQUIRED")
    for key in ("release_id", "producer_domain", "producer_commit"):
        need(manifest.get(key) == release[key], "FORMAL_RELEASE_OR_PRODUCER_MISMATCH")
    need(manifest.get("database_version") == identity["database_version"], "FORMAL_DATABASE_VERSION_MISMATCH")
    need(member.get("schema_version") == "construction-static-material-member/1.0"
         and member.get("publication_state") == "construction_owner_reviewed_static_release_member"
         and member.get("mode_id") == "material_mode" and member.get("release_id") == release["release_id"]
         and member.get("canonical_slot_id") == row["canonical_slot_id"], "EXACT_ISSUED_MEMBER_OR_SLOT_REQUIRED")
    expected = {key: identity[key] for key in ("authority_namespace_id", "permanent_object_id", "option_version")}
    need(member.get("object_identity") == expected, "MEMBER_PERMANENT_IDENTITY_OR_VERSION_MISMATCH")
    need(member.get("runtime_source_dossier_dereference_allowed") is False
         and member.get("scientific_use_allowed") is False
         and manifest.get("calculation_consumption_allowed") is False, "STATIC_ENGINEERING_SOURCE_BOUNDARY_CHANGED")
    source = profile.get("identity", {})
    need(source.get("mode") == "material_mode" and source.get("namespace") == identity["authority_namespace_id"]
         and source.get("permanent_id") == identity["permanent_object_id"]
         and source.get("database_version") == identity["database_version"], "PROFILE_PERMANENT_IDENTITY_MISMATCH")
    need(any(_child(release["manifest"], artifact) == release["member"] for artifact in manifest["artifacts"]), "MEMBER_NOT_IN_EXACT_MANIFEST")


def load_content(reader):
    """No caller path, bool, raw price or owner override is accepted."""
    binding = _json(reader.read(SOURCE_BINDING_PIN))
    need(binding.get("schema_version") == "mas-revit-existing-formal-source-aliases/1.0-source"
         and binding.get("representation_only") is True
         and binding.get("not_a_new_COL_release_or_scientific_admission") is True, "ENGINEERING_SOURCE_ALIAS_CONTRACT")
    content = validate_content(binding["content"])
    all_refs = {pin["relative_path"]: copy.deepcopy(pin) for pin in content["source_refs"]}
    # Return is retained as locator provenance, not substituted for the files.
    reader.read(exact_pin(binding["owner_input_return_ref"]))
    for row in content["materials"]:
        release = row["release_binding"]
        manifest = _json(reader.read(release["manifest"]))
        member = _json(reader.read(release["member"]))
        profile = _json(reader.read(release["source_profile"]))
        _validate_member(row, manifest, member, profile)
        paths = set()
        # Finite declared bundle only; neither a directory scan nor recursive
        # dereference of external evidence/old whole-record review subjects.
        for artifact in manifest["artifacts"]:
            child = _child(release["manifest"], artifact)
            need(child["relative_path"] not in paths, "MANIFEST_ARTIFACT_DUPLICATE")
            paths.add(child["relative_path"])
            reader.read(child)
            all_refs[child["relative_path"]] = copy.deepcopy(child)
    reader.replay()
    result = copy.deepcopy(content)
    all_refs[SOURCE_BINDING_PIN["relative_path"]] = copy.deepcopy(SOURCE_BINDING_PIN)
    result["source_refs"] = list(all_refs.values())
    return result
