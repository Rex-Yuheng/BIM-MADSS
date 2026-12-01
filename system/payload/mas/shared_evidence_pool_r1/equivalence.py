"""Mechanical legacy/batch identity comparison, never scientific admission.

Only exact original JSON payload equality is normalized. Embedded Source/Use,
review/signature and limit fields therefore stay unchanged. A batch that adds
review/relationship claims needs the existing scoped Owner validator; it is not
admitted here by a format flag or a new producer assertion.
"""
from .batch_contract import canonical, document, need, sha

LEGACY = "mas-user-data-package/1.0"
BATCH = "mas-evidence-batch/1.0"


def _pointer(value, pointer):
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if type(value) is list else value[part]
    return value


def _hashes(value):
    if type(value) is dict:
        return {item for key, item in value.items() if key in ("sha256", "reviewed_content_sha256") and type(item) is str} | \
               set().union(*(_hashes(item) for item in value.values()), set())
    if type(value) is list:
        return set().union(*(_hashes(item) for item in value), set())
    return set()


def validate_original_scope_annotations(*, row, mode, original_hashes, review_documents, read_evidence):
    scopes = []
    documents = {}
    def original(ref):
        need(callable(read_evidence), "POOL_EXACT_ORIGINAL_EQUIVALENCE_EVIDENCE_REQUIRED")
        if ref["sha256"] not in documents:
            raw = read_evidence(ref)
            need(len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "POOL_EQUIVALENCE_ORIGINAL_EVIDENCE_BYTES_CHANGED")
            documents[ref["sha256"]] = document(raw)
        return documents[ref["sha256"]]
    for reference in row["review_refs"]:
        candidates = {}
        for raw_review in review_documents:
            for review in document(raw_review).get("reviews", []):
                coverage = [item for item in review["coverage_map"] if item["record_id"] == row["record_id"]]
                if review["review_id"] == reference["review_id"] and review["original_receipt_ref"] == reference["original_receipt_ref"] and \
                        sha(canonical(coverage)) == reference["coverage_sha256"]:
                    candidates[canonical(coverage)] = coverage
        need(len(candidates) == 1, "POOL_EXACT_ORIGINAL_EQUIVALENCE_COVERAGE_REQUIRED")
        need(reference["original_receipt_ref"]["sha256"] in original_hashes,
             "POOL_EQUIVALENCE_CANNOT_ADD_A_NEW_SCIENTIFIC_REVIEW")
        receipt = original(reference["original_receipt_ref"])
        for coverage in next(iter(candidates.values())):
            subject = original(coverage["original_source_ref"])
            reviewed_hash = coverage["original_reviewed_content_sha256"]
            need(coverage["original_source_ref"]["sha256"] == reviewed_hash
                 and reviewed_hash in original_hashes
                 and receipt.get("reviewed_content_sha256") == reviewed_hash
                 and receipt.get("reviewed_subject_ref", {}).get("sha256") == reviewed_hash,
                 "POOL_ORIGINAL_REVIEWED_SUBJECT_HASH_NOT_WRAPPER_REQUIRED")
            try:
                scope = _pointer(receipt, coverage["original_scope_pointer"])
                source = _pointer(subject, coverage["original_source_pointer"])
                target = _pointer(row, coverage["record_data_pointer"])
            except (KeyError, IndexError, ValueError, TypeError):
                raise ValueError("POOL_EQUIVALENCE_ORIGINAL_SCOPE_POINTER_NOT_FOUND") from None
            bound = scope.get("binding", {})
            exact = bound.get("exact_scope_ValueRef", {})
            need(bound.get("reviewed_content_sha256") == reviewed_hash and
                 bound.get("mode_id") == mode and
                 exact.get("file", {}).get("sha256") == reviewed_hash and
                 exact.get("json_pointer") == coverage["original_scope_pointer"] and canonical(source) == canonical(target),
                 "POOL_EQUIVALENCE_REVIEWED_FIELD_OR_SCOPE_CHANGED")
            use = coverage["original_use_ref"]
            if use is not None:
                use_raw = read_evidence({"sha256": use["sha256"], "bytes": None})
                use_value = document(use_raw)
                need(sha(use_raw) == use["sha256"] and use_value.get("use_id") == use["record_id"] and
                     use_value.get("mode_id") == mode and
                     use_value.get("service_id") == row["data"].get("service_id") and
                     use_value.get("service_version") == row["data"].get("service_version") and
                     bound.get("prospective_service_Use_identity", {}).get("use_id") == use["record_id"],
                     "POOL_EQUIVALENCE_ORIGINAL_USE_IDENTITY_CHANGED")
            scopes.append({"original_receipt_ref": reference["original_receipt_ref"],
                           "original_reviewed_content_sha256": reviewed_hash,
                           "scope_pointer": coverage["original_scope_pointer"],
                           "source_pointer": coverage["original_source_pointer"],
                           "record_data_pointer": coverage["record_data_pointer"],
                           "original_use_ref": use,
                           "original_signature_sha256": sha(canonical(receipt.get("signature_event"))),
                           "original_scope_status": scope.get("status"),
                           "original_scope_limits_sha256": sha(canonical(scope.get("limits_ValueRefs")))})
    return scopes


def prove_transport_equivalence(*, existing, incoming, existing_members, incoming_members,
                                review_documents=(), read_evidence=None):
    need({existing["format"], incoming["format"]} == {LEGACY, BATCH},
         "POOL_RECORD_VERSION_CONTENT_CONFLICT")
    legacy, batch = (existing, incoming) if existing["format"] == LEGACY else (incoming, existing)
    members = existing_members if existing["format"] == LEGACY else incoming_members
    row = document(batch["raw"])
    need(not row["relations"], "POOL_SCOPED_RELATION_EQUIVALENCE_VALIDATOR_REQUIRED")
    matches = []
    for meta, raw in members:
        try:
            original = document(raw)
        except (ValueError, UnicodeError):
            continue
        if canonical(original) == canonical(row["data"]):
            matches.append((document(meta), raw))
    need(len(matches) == 1, "POOL_SAME_VERSION_DIVERGENT_SCIENTIFIC_PAYLOAD")
    member, raw = matches[0]
    mode = document(legacy["raw"])["record"]["mode_id"]
    original_hashes = _hashes(document(raw)) | _hashes(document(legacy["raw"]))
    scopes = validate_original_scope_annotations(row=row, mode=mode, original_hashes=original_hashes,
        review_documents=review_documents, read_evidence=read_evidence)
    # Exact bytes, original reviewed-content hashes and all nested source/Use/
    # signature/limits remain in the preserved original payload and old envelope.
    # Administrative attachments remain in already-imported blobs; reshipping
    # the entire old envelope is deliberately not required.
    return {"schema_version": "mas-proven-exact-source-representation-equivalence/1.0",
            "kind": "transport_representation_only", "scientific_admission_created": False,
            "legacy_wrapper_sha256": sha(legacy["raw"]), "batch_wrapper_sha256": sha(batch["raw"]),
            "original_payload_ref": {"sha256": member["sha256"], "bytes": member["bytes"]},
            "canonical_original_payload_sha256": sha(canonical(document(raw))),
            "original_evidence_member_refs": sorted(
                [{"sha256": document(meta)["sha256"], "bytes": document(meta)["bytes"]} for meta, _ in members],
                key=lambda item: (item["sha256"], item["bytes"])),
            "original_scoped_field_mappings": scopes,
            "field_Use_source_review_signature_limits": "all original payload fields are byte-canonically identical; no new wrapper approval or relation admitted"}
