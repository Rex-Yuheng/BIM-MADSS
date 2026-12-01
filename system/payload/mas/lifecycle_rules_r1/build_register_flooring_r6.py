"""Create-only R6 Flooring rule successor over the exact frozen R5 register.

Original 51 formula rows, 19 other rules and inherited Source traces stay
literal history. This utility selects no runtime route or material permission.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath

from .contracts import need, references
from .flooring_r03 import R03_RULE_REF

PREVIOUS_REGISTER_REF = {"path": "FORMULA_REGISTER_R5.json", "bytes": 451581,
    "sha256": "62259725993acbf0135e9e7a2e4a750675e5510fea7a0772ab8e467991c161cf"}
TRANSITION_REF = {"path": "docs/framework/slot_semantic_migrations/flooring_20261015_r1/FLOORING_TRANSITION_CONTRACT_R2.json",
    "bytes": 6453, "sha256": "f10341545d1c1917ae846805febd63e4a1be7e5be82bb8b856ac918cb15462fe"}
CATALOGUE_REF = {"path": "docs/framework/material_mode_catalog.json", "bytes": 6928,
    "sha256": "d4eb9af1dbfd9ca6427f799b51fe2ffdf7d60a28b5f52969deee26d3afc13a1b"}
DESIGN_SLOT_SCHEMA_REF = {"path": "docs/framework/material_design_slot.schema.json", "bytes": 5054,
    "sha256": "0fa3ae76e19cd2a4ab8c1ee368213517aba6325ded8c7ee5c3390d30e8923ebd"}
SOURCE_COMMIT = "810c7ae646551e80b961a32a656af1be831f255a"
SOURCE_TREE = "88aee9251d4406ded7f0c2201a7c916ffd612346"
RETAINED_SOURCE_REFS = (R03_RULE_REF, CATALOGUE_REF, DESIGN_SLOT_SCHEMA_REF, TRANSITION_REF)


def _document(raw, ref):
    need(type(raw) is bytes and len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
         "EXACT_FLOORING_REGISTER_INPUT_PIN_REQUIRED:" + ref.get("path", ref.get("relative_path")))
    return json.loads(raw)


def _runtime_ref(ref, path):
    need(type(ref) is dict and set(ref) == {"path", "bytes", "sha256"}
         and ref["path"] == path, "EXACT_FLOORING_RUNTIME_SOURCE_REF_REQUIRED")
    references((ref,))
    name = PurePosixPath(ref["path"])
    need(not name.is_absolute() and ".." not in name.parts and "\\" not in str(name) and ":" not in str(name),
         "PORTABLE_FLOORING_SOURCE_REF_REQUIRED")
    return copy.deepcopy(ref)


def build_flooring_register(*, previous_register_raw, r03_rule_raw, transition_raw, catalogue_raw,
                            r03_implementation_ref, current_ui_formatter_ref):
    previous = _document(previous_register_raw, PREVIOUS_REGISTER_REF)
    rule = _document(r03_rule_raw, R03_RULE_REF)
    transition = _document(transition_raw, TRANSITION_REF)
    catalogue = _document(catalogue_raw, CATALOGUE_REF)
    need(transition["R03_rule"] == R03_RULE_REF and transition["catalogue"] == CATALOGUE_REF
         and transition["design_slot_schema"] == DESIGN_SLOT_SCHEMA_REF,
         "ROOT_FLOORING_TRANSITION_REF_CLOSURE_CHANGED")
    need(rule["rule_id"] == "R03" and rule["canonical_slot"] == "foundation_flooring"
         and rule["enabled_by_slot_name_alone"] is False
         and transition["current_role"] == "foundation_flooring"
         and transition["retired_non_equivalent_role"] == "foundation_waterproofing_protection",
         "ROOT_FLOORING_ROLE_MUST_NOT_ALIAS_RETIRED_WPR")
    slots = [row["slot_id"] for row in catalogue["ordered_material_slots"]]
    need(len(slots) == 20 and slots == transition["ordered_slots"] and slots[2] == "foundation_flooring",
         "EXACT_ROOT_FLOORING_ORDERED20_REQUIRED")
    need(previous["formula_count"] == 51 and len(previous["formula_register"]) == 51
         and previous["slot_rule_count"] == 20 and len(previous["conditional_slot_rules"]) == 20
         and previous["conditional_slot_rules"][2]["rule_id"] == "R03"
         and previous["conditional_slot_rules"][2]["canonical_slot"] == "foundation_waterproofing_protection",
         "EXACT_HISTORICAL_R5_R03_BASE_REQUIRED")
    implementation = _runtime_ref(r03_implementation_ref, "mas/lifecycle_rules_r1/flooring_r03.py")
    own_source = _native(Path(__file__).with_name("flooring_r03.py")).read_bytes()
    need((len(own_source), hashlib.sha256(own_source).hexdigest()) == (implementation["bytes"], implementation["sha256"]),
         "ACTUAL_FLOORING_IMPLEMENTATION_SOURCE_PIN_CHANGED")
    formatter = _runtime_ref(current_ui_formatter_ref, "mas/new_model_display_r3/project-assessment-view.mjs")
    result = copy.deepcopy(previous)
    result["conditional_slot_rules"][2] = copy.deepcopy(rule)
    result["source_revision"] = "R6_FLOORING_RULE_SUCCESSOR"
    result["previous_formula_register_ref"] = copy.deepcopy(PREVIOUS_REGISTER_REF)
    result["flooring_semantic_successor"] = {"rule_ref": copy.deepcopy(R03_RULE_REF),
        "catalogue_ref": copy.deepcopy(CATALOGUE_REF), "design_slot_schema_ref": copy.deepcopy(DESIGN_SLOT_SCHEMA_REF),
        "transition_contract_ref": copy.deepcopy(TRANSITION_REF), "source_commit": SOURCE_COMMIT, "source_tree": SOURCE_TREE}
    result["flooring_source_provenance"] = {"r03_implementation_ref": implementation,
        "current_ui_formatter_ref": formatter,
        "inherited_trace_scope": "previous_formula_register_only_not_current_source_custody",
        "formula51_reused_not_revalidated": True}
    need(result["schema_version"] == previous["schema_version"]
         and result["formula_register"] == previous["formula_register"]
         and all(result["conditional_slot_rules"][i] == previous["conditional_slot_rules"][i]
                 for i in range(20) if i != 2), "FLOORING_SUCCESSOR_CHANGED_UNRELATED_FORMULA_OR_RULE")
    return result


def _native(path):
    value = os.path.abspath(path)
    if os.name == "nt" and not value.startswith("\\\\?\\"):
        value = "\\\\?\\UNC\\" + value[2:] if value.startswith("\\\\") else "\\\\?\\" + value
    return Path(value)


def read_retained_source(ref):
    """Read one explicit noncurrent Root Source copy; not runtime adoption."""
    need(ref in RETAINED_SOURCE_REFS, "FLOORING_SOURCE_REF_OUTSIDE_EXACT_PORTABLE_SET")
    raw = _native(Path(__file__).parent / "flooring_source_r233_r1" / ref["path"]).read_bytes()
    _document(raw, ref)
    return raw


def write_flooring_register(output, result):
    """Caller owns the authoring destination; never replace an old register."""
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    with _native(output).open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-register", required=True)
    parser.add_argument("--r03-rule", required=True)
    parser.add_argument("--transition", required=True)
    parser.add_argument("--catalogue", required=True)
    parser.add_argument("--r03-implementation", required=True)
    parser.add_argument("--current-ui-formatter", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    impl_raw = _native(args.r03_implementation).read_bytes()
    formatter_raw = _native(args.current_ui_formatter).read_bytes()
    result = build_flooring_register(previous_register_raw=_native(args.previous_register).read_bytes(),
        r03_rule_raw=_native(args.r03_rule).read_bytes(), transition_raw=_native(args.transition).read_bytes(),
        catalogue_raw=_native(args.catalogue).read_bytes(),
        r03_implementation_ref={"path": "mas/lifecycle_rules_r1/flooring_r03.py", "bytes": len(impl_raw),
                                "sha256": hashlib.sha256(impl_raw).hexdigest()},
        current_ui_formatter_ref={"path": "mas/new_model_display_r3/project-assessment-view.mjs", "bytes": len(formatter_raw),
                                  "sha256": hashlib.sha256(formatter_raw).hexdigest()})
    return write_flooring_register(args.output, result)


if __name__ == "__main__":
    main()
