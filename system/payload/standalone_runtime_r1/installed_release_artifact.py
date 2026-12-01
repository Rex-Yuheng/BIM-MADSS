"""Exact installed artifact layout; provenance never selects a development path.

The installer publishes this immutable manifest and the InstallationInstance.
Existing native readers own handles, single-link checks and true EOF. This pure
grammar maps their logical original refs to declared files inside the product.
It grants no project, scientific, Store or process authority.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from types import MappingProxyType


MANIFEST_PATH = "standalone_r1/release_artifact_manifest.json"
INSTANCE_PATH = "standalone_r1/installation_instance.json"
SELECTOR_PATH = "mas/project_demo_context_r1/root_binding/current_context_expected_binding.json"


class ArtifactRefused(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise ArtifactRefused(reason)


def relative(value):
    reserved = {"CON", "PRN", "AUX", "NUL", *("COM" + str(i) for i in range(1, 10)),
        *("LPT" + str(i) for i in range(1, 10))}
    need(type(value) is str and bool(value) and "\\" not in value and ":" not in value and "\0" not in value
        and not value.startswith("/") and PurePosixPath(value).as_posix() == value
        and all(part not in ("", ".", "..") and part.rstrip(" .") == part
            and part.split(".", 1)[0].upper() not in reserved for part in value.split("/")),
        "ARTIFACT_CANONICAL_RELATIVE_MEMBER_REQUIRED")
    return value


def reference(value, *, allow_empty=False):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}, "ARTIFACT_EXACT_REF_REQUIRED")
    relative(value["relative_path"])
    need(type(value["bytes"]) is int and (value["bytes"] >= 0 if allow_empty else value["bytes"] > 0) and type(value["sha256"]) is str
        and re.fullmatch("[0-9a-f]{64}", value["sha256"]), "ARTIFACT_EXACT_BYTE_PIN_REQUIRED")
    return dict(value)


def document(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "ARTIFACT_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique,
        parse_constant=lambda value: need(False, "ARTIFACT_FINITE_JSON_REQUIRED"))


def read_pinned(ref, read_exact, *, allow_empty=False):
    ref = reference(ref, allow_empty=allow_empty)
    raw = read_exact(ref)
    need(type(raw) is bytes and len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
        "ARTIFACT_ORIGINAL_BYTE_PIN_CHANGED:" + ref["relative_path"])
    return raw


@dataclass(frozen=True)
class InstalledArtifactLayout:
    artifact_id: str
    source_origin: object
    selector_ref: object
    local_refs: object
    selected_names: frozenset

    def local_ref(self, logical_name):
        name = relative(logical_name)
        need(name in self.local_refs, "INSTALLED_ARTIFACT_DEPENDENCY_NOT_DELIVERED:" + name)
        return dict(self.local_refs[name])

    def physical_path(self, runtime_root, logical_name):
        return Path(runtime_root) / self.local_ref(logical_name)["relative_path"]

    def installed_ref(self, physical_relative):
        """Exact app-relative port; original logical FileRefs remain unchanged."""
        name = relative(physical_relative)
        matches = [dict(ref) for ref in self.local_refs.values() if ref["relative_path"] == name]
        need(len(matches) == 1, "INSTALLED_ARTIFACT_EXACT_PHYSICAL_MEMBER_REQUIRED:" + name)
        return matches[0]


def validate_release_artifact(manifest, *, runtime_relative, selected_view, read_exact=None, verify_members=False):
    """Validate one installed projection using the already selected build view.

    The install boundary passes verify_members=True and its same retained Native
    reader. Runtime checks the selector here and members through original leases
    at use; it does not pre-open a second full vector or retain another cache.
    """
    runtime_relative = relative(runtime_relative)
    need(type(manifest) is dict and set(manifest) == {"schema_version", "artifact_id", "source_origin", "selector_ref", "members"}
        and manifest["schema_version"] == "mas-release-artifact/1.0", "INSTALLED_RELEASE_ARTIFACT_SCHEMA_REQUIRED")
    need(type(manifest["artifact_id"]) is str and bool(manifest["artifact_id"].strip())
        and manifest["artifact_id"] == manifest["artifact_id"].strip(), "EXPLICIT_RELEASE_ARTIFACT_ID_REQUIRED")
    origin = dict(selected_view.source_identity)
    need(manifest["source_origin"] == origin and set(origin) == {"commit", "tree", "members_sha256"},
        "INSTALLED_ARTIFACT_SOURCE_ORIGIN_CHANGED")
    selector_ref = reference(manifest["selector_ref"])
    need(selector_ref["relative_path"] == SELECTOR_PATH, "INSTALLED_ARTIFACT_FIXED_SELECTOR_REQUIRED")
    rows = manifest["members"]
    need(type(rows) is list and bool(rows), "EXPLICIT_INSTALLED_ARTIFACT_MEMBERS_REQUIRED")
    local, logical_names, physical_names = {}, set(), set()
    for row in rows:
        need(type(row) is dict and set(row) == {"logical_relative_path", "relative_path", "bytes", "sha256"},
            "INSTALLED_ARTIFACT_MEMBER_SCHEMA_REQUIRED")
        logical = relative(row["logical_relative_path"])
        ref = reference({key: row[key] for key in ("relative_path", "bytes", "sha256")}, allow_empty=True)
        need(logical.casefold() not in logical_names and ref["relative_path"].casefold() not in physical_names,
            "INSTALLED_ARTIFACT_MEMBER_ALIAS_OR_DUPLICATE")
        logical_names.add(logical.casefold()); physical_names.add(ref["relative_path"].casefold())
        if logical.startswith(runtime_relative + "/"):
            private_relative = logical[len(runtime_relative) + 1:]
            public_graph = (selected_view.context_identity.get("scope_kind") == "installation_software"
                            and private_relative == "dynamo/unified21_identity_r1/graph.dyn"
                            and ref["relative_path"] == "dynamo/MAS Assessment.dyn")
            need(ref["relative_path"] == private_relative or public_graph, "INSTALLED_IMPORTED_CODE_PROTECTED_OBJECT_CHANGED")
        need(ref["relative_path"] not in {MANIFEST_PATH, INSTANCE_PATH}, "ARTIFACT_MUTABLE_SELECTION_RECORD_IS_NOT_A_MEMBER")
        local[logical] = MappingProxyType(ref)
    missing = sorted(set(selected_view.refs) - set(local))
    need(not missing, "INSTALLED_ARTIFACT_SELECTED_DEPENDENCIES_MISSING:" + ",".join(missing))
    for name, expected in selected_view.refs.items():
        need({key: local[name][key] for key in ("bytes", "sha256")} == {key: expected[key] for key in ("bytes", "sha256")},
            "INSTALLED_ARTIFACT_SELECTED_SOURCE_PIN_CHANGED:" + name)
    if read_exact is not None:
        selector = document(read_pinned(selector_ref, read_exact))
        need(type(selector) is dict and set(selector) == {"schema_version", "status", "policy_ref", "root_source"}
            and selector["schema_version"] == "mas-demo-context-expected-binding/1.0" and selector["status"] == "active",
            "INSTALLED_ARTIFACT_SELECTED_SELECTOR_REQUIRED")
        projection = {"commit": origin["commit"], "tree": origin["tree"],
            "members": [dict(row) for row in selected_view.root_members]}
        need(selector["root_source"] == projection, "INSTALLED_ARTIFACT_SELECTOR_PROJECTION_CHANGED")
        if selected_view.context_identity.get("scope_kind") != "installation_software":
            selected_view.require_ref(selector["policy_ref"])
    need(not verify_members or callable(read_exact), "INSTALL_ARTIFACT_MEMBER_READBACK_REQUIRES_ORIGINAL_READER")
    if verify_members:
        for ref in local.values():
            read_pinned(dict(ref), read_exact, allow_empty=True)
    return InstalledArtifactLayout(manifest["artifact_id"], MappingProxyType(origin), MappingProxyType(selector_ref),
        MappingProxyType(local), frozenset(selected_view.refs))
