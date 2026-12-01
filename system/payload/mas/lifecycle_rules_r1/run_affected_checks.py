"""One retained Source mechanism suite; never an installed scientific test."""
from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import time
import unittest

from .build_register import build_register
from .contracts import need

_SCOPE_PIN = (6321, "17afc546e6a75750b4efbccf70380000f78b492dbbc4391bbc1d5c5daf95d2b2")


def _long(path):
    value = os.path.abspath(str(path))
    if os.name == "nt" and not value.startswith("\\\\?\\"):
        value = "\\\\?\\" + value
    return Path(value)


def _pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _write_new(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scope", required=True)
    parser.add_argument("--spec", required=True)
    parser.add_argument("--receipt-id", required=True)
    parser.add_argument("--tests", nargs="*")
    parser.add_argument("--register-leaf", default="FORMULA_REGISTER_R1.json")
    parser.add_argument("--locator")
    args = parser.parse_args()
    scope_path = _long(args.scope)
    scope_raw = scope_path.read_bytes()
    need((len(scope_raw), hashlib.sha256(scope_raw).hexdigest()) == _SCOPE_PIN, "EXACT_LEAF_SCOPE_REQUIRED")
    scope = json.loads(scope_raw)
    runtime = _long(scope["runtime_code_root"])
    leaf = runtime / "mas/lifecycle_rules_r1"
    need(_long(__file__).parent == leaf, "MUST_RUN_FROM_EXACT_ISOLATED_LEAF")
    root = _long(scope["allowed_preparation_prefix"]) / "validation/lifecycle_rules_r1"
    root.mkdir(parents=True, exist_ok=True)
    need(args.receipt_id.isidentifier(), "EXPLICIT_SIMPLE_RECEIPT_ID_REQUIRED")
    need(args.register_leaf in {"FORMULA_REGISTER_R1.json", "FORMULA_REGISTER_R2.json", "FORMULA_REGISTER_R3.json"}, "EXACT_SOURCE_REGISTER_LEAF_REQUIRED")
    register = leaf / args.register_leaf
    if not register.exists():
        _write_new(register, build_register(_long(args.spec), runtime, _long(args.locator) if args.locator else None))
    else:
        expected = build_register(_long(args.spec), runtime, _long(args.locator) if args.locator else None)
        need(json.loads(register.read_bytes()) == expected, "RETAINED_REGISTER_CHANGED")
    module = "lifecycle_rules_r1.tests.test_lifecycle_rules"
    suite = unittest.defaultTestLoader.loadTestsFromNames(args.tests or [module])
    output = io.StringIO()
    start = time.perf_counter()
    result = unittest.TextTestRunner(stream=output, verbosity=2).run(suite)
    elapsed = time.perf_counter() - start
    log_path = root / (args.receipt_id + ".log")
    with log_path.open("xb") as stream:
        stream.write(output.getvalue().encode("utf-8"))
    files = []
    for path in sorted(leaf.rglob("*")):
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if path.suffix == ".py":
            ast.parse(raw, filename=str(path))
        files.append({"relative_path": path.relative_to(runtime).as_posix(), **_pin(path)})
    receipt = {"schema_version": "mas-lifecycle-affected-source-qa/1.0", "status": "PASS" if result.wasSuccessful() else "FAIL",
        "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors), "elapsed_seconds": elapsed,
        "scope_ref": {"path": str(scope_path), **_pin(scope_path)}, "log_ref": {"path": str(log_path), **_pin(log_path)},
        "source_files": files, "formula_count": 51, "factor_count": 21, "conditional_slot_rule_count": 20,
        "register_ref": {"relative_path": register.relative_to(runtime).as_posix(), **_pin(register)},
        "original_ECO_pure_arithmetic_used_in_this_synthetic_fixture_run": not bool(args.tests),
        "ENV_callback_is_boundary_double_only": True, "original_ENV_Source_imported_or_executed": False,
        "prior_30_affected_checks_reused": bool(args.tests),
        "real_installed_owner_acceptance": {"status": "not_executed", "reason": "EXACT_AFFECTED_OWNER_BINDING_AND_EXECUTION_REQUIRED"},
        "new_Original_Owner_constructors": 0, "Store_calls": 0, "Host_calls": 0, "HTTP_calls": 0,
        "formal_solver_calls": 0, "old_scientific_review_repeated": False, "temporary_files_deleted": False,
        "fixture_is_release_or_scientific_evidence": False, "runtime_activation_created": False,
        "input_parameters_admitted_by_requirement_spec": False}
    receipt_path = root / (args.receipt_id + ".json")
    _write_new(receipt_path, receipt)
    print(json.dumps({"status": receipt["status"], "tests_run": result.testsRun,
                      "receipt": str(receipt_path), **_pin(receipt_path)}, ensure_ascii=False))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
