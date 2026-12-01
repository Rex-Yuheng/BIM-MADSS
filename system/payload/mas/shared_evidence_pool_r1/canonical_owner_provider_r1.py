"""Compare canonical material with independently selected original Owner bytes.

The read port returns retained, independently authenticated acceptance bytes for
the exact identity and wrapper ref. The replay port owns current issuer, NR,
qualification and custody checks. Neither port may derive trust from the ZIP.
Missing ports refuse; fixture ports are mechanism evidence only.
"""
from copy import deepcopy

from .batch_contract import canonical, document, need, sha
from .standalone_material_package_r1 import bind_standalone_input


class CanonicalOwnerProvider:
    def __init__(self, *, read_owner_acceptance, replay_current):
        need(callable(read_owner_acceptance) and callable(replay_current),
             "CANONICAL_OWNER_RESOURCE_PORTS_REQUIRED")
        self._read, self._replay = read_owner_acceptance, replay_current

    def replay_current(self):
        # CanonicalMaterialInput ignores a replay return value, so translate an
        # explicit negative to an exception; original raised errors propagate.
        need(self._replay() is not False, "CANONICAL_OWNER_CURRENT_RESOURCE_REFUSED")

    def verify_carryforward(self, *, manifest, records, reviews, read_attachment):
        need(records.get("schema_version") == "mas-evidence-batch-records/1.3"
             and reviews.get("schema_version") == "mas-evidence-batch-reviews/1.1"
             and len(records["records"]) == len(manifest["records"]) == len(reviews["reviews"]) == 1,
             "CANONICAL_OWNER_EXACT_WIRE_REQUIRED")
        row, selected, review = records["records"][0], manifest["records"][0], reviews["reviews"][0]
        identity, reference = review["material_identity"], selected["record_ref"]
        raw = self._read(material_identity=deepcopy(identity), record_ref=deepcopy(reference))
        need(type(raw) is bytes, "CANONICAL_OWNER_INDEPENDENT_ORIGIN_BYTES_REQUIRED")
        original = document(raw)
        need(original == review["owner_mechanical_equivalence_acceptance"],
             "CANONICAL_OWNER_ORIGIN_OBJECT_CHANGED")
        need(original.get("schema_version") == "col-owner-mechanical-equivalence-acceptance/1.0"
             and original.get("accepted") is True and original.get("status") == review["status"] == "accepted"
             and original["material_identity"] == identity and original["record_ref"] == reference
             and sha(canonical(row)) == reference["sha256"]
             and original["data_sha256"] == sha(canonical(row["data"])) == review["data_sha256"],
             "CANONICAL_OWNER_POSITIVE_EXACT_CONTENT_REQUIRED")
        scope_ref = original["scope_ref"]
        scope_raw = read_attachment({"bytes": scope_ref["bytes"], "sha256": scope_ref["sha256"]})
        need(type(scope_raw) is bytes and len(scope_raw) == scope_ref["bytes"]
             and sha(scope_raw) == scope_ref["sha256"] and review["scope_ref"] == scope_ref
             and row["source_refs"] == [scope_ref], "CANONICAL_OWNER_LOCAL_SCOPE_CHANGED")
        scope = document(scope_raw)
        need(scope["material_identity"] == identity and scope["data_sha256"] == original["data_sha256"]
             and original["content_set_digest"] == review["content_set_digest"] == sha(canonical({
                 "record_ref": reference, "data_sha256": original["data_sha256"],
                 "local_evidence": row["source_refs"], "scope_sha256": scope_ref["sha256"]})),
             "CANONICAL_OWNER_CONTENT_SET_CHANGED")
        technical = row["data"]["technical_evidence"]
        for key, values in (
            ("covered_field_ids", [field["field_id"] for field in scope["fields"]]),
            ("covered_profile_ids", [profile["source_profile_id"] for profile in technical["profiles"]]),
            ("covered_use_ids", [use["use_id"] for use in technical["selected_Uses"]]),
        ):
            actual = original[key]
            need(type(actual) is list and len(actual) == len(values) == len(set(values))
                 and set(actual) == set(values), "CANONICAL_OWNER_EXACT_COVERAGE_REQUIRED")
        # Normal None success preserves the existing verifier protocol. No
        # Source qualification, signature or numerical permission is issued.


def bind_owner_standalone_input(*, validate_static, read_field, read_owner_acceptance, replay_current):
    provider = CanonicalOwnerProvider(read_owner_acceptance=read_owner_acceptance,
                                      replay_current=replay_current)
    return bind_standalone_input(validate_static=validate_static, read_field=read_field,
        verify_carryforward=provider.verify_carryforward, replay_current=provider.replay_current)
