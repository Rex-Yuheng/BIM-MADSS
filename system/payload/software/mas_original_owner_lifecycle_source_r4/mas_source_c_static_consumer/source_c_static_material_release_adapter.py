"""SourceC static integrity adapter: six input slots, actual five-argument Root ABI.

The adjacent formal schema is read by the original verifier itself. Both local
schema files remain under the selector's original share-read-only handles.
No admission/current/Reader/Store/scientific capability is produced.
"""
from __future__ import annotations

from types import MappingProxyType
from .source_c_static_material_source_profile_selection import (
    SourceCStaticProfile, SourceCStaticRefusal, reference_state, require,
    SCHEMA_PINS, EXPECTED_FIELDS,
)

NO_GRANTS = {
    "release_admitted": False, "scientific_ready": False,
    "calculation_consumption_allowed": False, "owner_qualification_created": False,
    "reader_qualification_created": False, "current_pointer_changed": False,
    "human_review_authenticated_here": False, "Host_called": False,
    "Store_called": False, "key_or_signature_created": False,
}
LOCAL_MUTABLE_STATE_NAMES = ("_FAILURES",)
_FAILURES = {}


def source_c_static_verification_failure(original_error):
    # Identity-only lookup: no unknown error getters, equality or hashing.
    row = _FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    return {"first": row[0], "secondary": row[1]}


def _inventory(value, code):
    require(type(value) in (dict, MappingProxyType), code)
    require(all(type(key) is str and type(raw) is bytes for key, raw in value.items()), code)


def _schemas(selection, schemas):
    _inventory(schemas, "EXACT_LOCAL_SCHEMA_RAW_MAP_REQUIRED")
    require(set(schemas) == {row[0] for row in SCHEMA_PINS},
            "CLOSED_TWO_LOCAL_SCHEMAS_REQUIRED")
    original = SourceCStaticProfile.schemas.fget(selection)
    require(all(schemas[path] is original[path] for path, _, _ in SCHEMA_PINS),
            "ORIGINAL_LOCAL_SCHEMA_RAW_OBJECT_REQUIRED")


def verify_source_c_static_package(*, selection, files, envelope_path,
        registration_path, expected, external_evidence, schemas):
    """Keep original objects; delegate only the actual SourceC signature.

    Missing independent context limits this verification request only.
    SourceC does not accept a schemas= keyword. This adapter's schemas input
    authenticates the fixed adjacent local files before and in finally after
    the original Root Path.read_bytes() operation, without patching its globals.
    """
    require(type(selection) is SourceCStaticProfile, "EXACT_SOURCE_C_SELECTION_REQUIRED")
    first, secondary, result, inputs, retained = None, [], None, None, None
    try:
        SourceCStaticProfile.assert_retained(selection)
        _schemas(selection, schemas)
        if expected is None:
            result = {"schema_version": "mas-source-c-static-verification/0.1-source-proposed",
                "status": "unavailable", "code": "INDEPENDENT_OWNER_EXPECTED_CONTEXT_NOT_DELIVERED",
                "verification_scope": "integrity_and_declared_bindings_only", **NO_GRANTS}
        else:
            SourceCStaticProfile.assert_expected(selection, expected)
            _inventory(files, "ORIGINAL_FORMAL_BYTE_INVENTORY_REQUIRED")
            _inventory(external_evidence, "ORIGINAL_EXTERNAL_BYTE_INVENTORY_REQUIRED")
            require(type(envelope_path) is str and bool(envelope_path) and
                    type(registration_path) is str and bool(registration_path),
                    "PRIMITIVE_ORIGINAL_PACKAGE_PATHS_REQUIRED")
            inputs = (files, envelope_path, registration_path, expected,
                      external_evidence, schemas)
            retained = (tuple(reference_state(item) for item in (files, envelope_path, registration_path,
                        external_evidence, schemas)),
                        tuple((name, reference_state(object.__getattribute__(expected, name)))
                              for name in EXPECTED_FIELDS))
            verifier = SourceCStaticProfile.verifier.fget(selection)
            original = verifier.verify_package(
                files, envelope_path=envelope_path, registration_path=registration_path,
                expected=expected, external_evidence=external_evidence)
            result = {"schema_version": "mas-source-c-static-verification/0.1-source-proposed",
                "status": "available", "verification_scope": "integrity_and_declared_bindings_only",
                "source_family": "mas-local-root-source-c-static/0.1-source-proposed",
                "original_verification": original,
                "retained_original_inputs": inputs,
                "adjacent_local_schema_read_by_original_verifier": True,
                "schemas_parameter_forwarded_to_Root": False, **NO_GRANTS}
    except BaseException as original:
        first = original
    finally:
        # Original Root first cause always precedes post-call Source/raw/input
        # failures. No replacement error hides that exact original object.
        try:
            SourceCStaticProfile.assert_retained(selection)
            _schemas(selection, schemas)
            if expected is not None:
                SourceCStaticProfile.assert_expected(selection, expected)
            if inputs is not None:
                current = (tuple(reference_state(item) for item in (files, envelope_path, registration_path,
                           external_evidence, schemas)),
                           tuple((name, reference_state(object.__getattribute__(expected, name)))
                                 for name in EXPECTED_FIELDS))
                require(current == retained, "ORIGINAL_STATIC_INPUT_REFERENCE_OR_VALUE_DRIFT")
        except BaseException as after:
            if first is None:
                first = after
            elif after is not first:
                secondary.append(after)
    if first is not None:
        _FAILURES[id(first)] = (first, tuple(secondary))
        raise first
    return result


__all__ = ["verify_source_c_static_package", "source_c_static_verification_failure"]
