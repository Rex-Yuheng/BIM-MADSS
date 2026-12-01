"""MAS byte adapter for the selected COL standalone1.3/reviews1.1 codec.

The codec checks structure and local facts. Only the separately selected
original Owner verifier supplies current issuer/nonrevocation/Source trust.
"""
from .batch_contract import PreparedPackage, PreparedRecord, _archive, canonical, document, need, sha
from .canonical_material_input_r1 import CanonicalMaterialInput

RECORDS = "mas-evidence-batch-records/1.3"
REVIEWS = "mas-evidence-batch-reviews/1.1"
LOCAL_SCOPE = "evidence/field_scope.json"


class StandalonePreparePackage:
    def __init__(self, *, validate_static):
        need(callable(validate_static), "MATERIAL_SELECTED_STANDALONE_CODEC_REQUIRED")
        self._validate = validate_static

    def __call__(self, raw, *, manifest, records, reviews, read_attachment):
        need(type(raw) is bytes and records.get("schema_version") == RECORDS
             and reviews.get("schema_version") == REVIEWS,
             "MATERIAL_EXACT_STANDALONE_WIRE_REQUIRED")
        files = _archive(raw)
        need(set(files) == {"manifest.json", "records.json", "reviews.json", LOCAL_SCOPE}
             and all(document(files[name]) == value for name, value in
                     (("manifest.json", manifest), ("records.json", records), ("reviews.json", reviews))),
             "MATERIAL_STANDALONE_ORIGINAL_DOCUMENT_BYTES_REQUIRED")
        # Reuse the already-decoded DTOs; the selected B codec does no MAS import.
        report = self._validate(manifest, records, reviews, read_attachment=read_attachment)
        need(type(report) is dict and set(report) == {"rule_version", "status", "known_missing", "limits"},
             "MATERIAL_STANDALONE_STATIC_REPORT_REQUIRED")
        members = []
        for meta in manifest["members"]:
            body = files[meta["path"]]
            need(type(meta["bytes"]) is int and len(body) == meta["bytes"] and sha(body) == meta["sha256"],
                 "MATERIAL_STANDALONE_LOCAL_MEMBER_CHANGED")
            members.append((canonical(meta), body))
        members = tuple(members)
        prepared = []
        for row, selected in zip(records["records"], manifest["records"]):
            reference = selected["record_ref"]
            prepared.append(PreparedRecord(
                identity=canonical({key: value for key, value in reference.items() if key != "sha256"}),
                raw=canonical(row), members=members, format=manifest["schema_version"]))
        return PreparedPackage(
            identity=canonical({key: manifest[key] for key in
                ("mode_id", "producer_domain", "package_id", "package_version")}),
            raw=raw, manifest_raw=files["manifest.json"], reviews_raw=files["reviews.json"],
            members=members, records=tuple(prepared), validation_raw=canonical(report), external_refs=())


def bind_standalone_input(*, validate_static, verify_carryforward, replay_current, read_field):
    """The owning factory supplies qualified ports, never package assertions."""
    return CanonicalMaterialInput(records_version=RECORDS,
        prepare_package=StandalonePreparePackage(validate_static=validate_static),
        verify_carryforward=verify_carryforward, replay_current=replay_current, read_field=read_field)
