"""Source-only batch transport; validation never grants a scientific Use.

The original upload controller supplies its parsed command and static validator.
Old signed ZIPs use from_legacy after the original parser, without rewriting bytes.
"""
from dataclasses import dataclass
import hashlib
from io import BytesIO
import json
import re
import stat
import unicodedata
import zipfile

SCHEMA = "mas-evidence-batch/1.0"
RECORDS = "mas-evidence-batch-records/1.0"
HISTORY_RECORDS = "mas-evidence-batch-records/1.1"
MATERIAL_RECORDS = "mas-evidence-batch-records/1.2"
MATERIAL_RULE = "col-material-static-normalized-record/1.0"
REVIEWS = "mas-evidence-batch-reviews/1.0"
MODES = ("material_mode", "component_mode")
CATEGORIES = ("common_fact", "ENV", "ECO_service", "ECO_parameter", "SOC", "source", "Use")
REF_KEYS = {"mode_id", "producer_domain", "source_schema_version", "permanent_id", "record_version", "sha256"}


def need(condition, code):
    if not condition:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "POOL_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def invalid(_):
        raise ValueError("POOL_FINITE_JSON_REQUIRED")
    value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=pairs, parse_constant=invalid)
    canonical(value)
    need(type(value) is dict, "POOL_JSON_OBJECT_REQUIRED")
    return value


def text(value):
    need(type(value) is str and 0 < len(value) <= 512 and value == value.strip()
         and all(ord(c) >= 32 for c in value), "POOL_EXACT_TEXT_REQUIRED")
    return value


def digest(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "POOL_EXACT_SHA256_REQUIRED")
    return value


def member_path(value):
    text(value)
    need(not value.startswith("/") and "\\" not in value and ":" not in value
         and unicodedata.normalize("NFC", value) == value
         and all(part not in ("", ".", "..") and not part.endswith((" ", "."))
                 and not re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part, re.I)
                 for part in value.split("/")), "POOL_UNSAFE_MEMBER_PATH")
    return value


def record_ref(value):
    need(type(value) is dict and set(value) == REF_KEYS and value["mode_id"] in MODES,
         "POOL_EXACT_MODE_SEPARATED_RECORD_REF_REQUIRED")
    for key in REF_KEYS - {"sha256"}:
        text(value[key])
    digest(value["sha256"])
    return value


@dataclass(frozen=True)
class PreparedRecord:
    # Every retained field is immutable bytes/tuple, not a caller-owned dict.
    identity: bytes
    raw: bytes
    members: tuple
    format: str
    validation_raw: bytes | None = None
    representation_proof_raw: bytes | None = None


@dataclass(frozen=True)
class PreparedPackage:
    identity: bytes
    raw: bytes
    manifest_raw: bytes
    reviews_raw: bytes
    members: tuple
    records: tuple
    validation_raw: bytes
    external_refs: tuple
    index_rows: tuple = ()


def _validation(validate_static, manifest, records, reviews, members):
    need(callable(validate_static), "POOL_ORIGINAL_IMPORT_STATIC_VALIDATOR_REQUIRED")
    closure = {document(meta)["sha256"]: raw for meta, raw in members}
    def read_attachment(ref):
        need(type(ref) is dict and set(ref) == {"sha256", "bytes"} and type(ref["bytes"]) is int
             and ref["sha256"] in closure and len(closure[ref["sha256"]]) == ref["bytes"],
             "POOL_EXACT_VALIDATED_ATTACHMENT_CLOSURE_REQUIRED")
        return closure[ref["sha256"]]
    report = validate_static(document(canonical(manifest)), document(canonical(records)), document(canonical(reviews)),
                             read_attachment=read_attachment)
    need(type(report) is dict and set(report) == {"rule_version", "status", "known_missing", "limits"}
         and report["status"] in ("valid", "incomplete") and type(report["known_missing"]) is list
         and type(report["limits"]) is list, "POOL_EXACT_STATIC_VALIDATION_CONCLUSION_REQUIRED")
    text(report["rule_version"])
    return canonical(report)


def _archive(raw):
    # Same bounded envelope as the existing original upload importer.
    need(type(raw) is bytes and 0 < len(raw) <= 64 * 1024 * 1024, "POOL_ARCHIVE_SIZE_LIMIT")
    result = {}
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(0 < len(entries) <= 4097, "POOL_ARCHIVE_MEMBER_LIMIT")
        total, folded = 0, set()
        for entry in entries:
            name = member_path(entry.filename)
            need(name.casefold() not in folded and not entry.is_dir() and not stat.S_ISLNK(entry.external_attr >> 16)
                 and not entry.flag_bits & 1 and entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                 "POOL_EXACT_REGULAR_UNENCRYPTED_MEMBER_REQUIRED")
            folded.add(name.casefold())
            total += entry.file_size
            need(0 <= entry.file_size and total <= 256 * 1024 * 1024, "POOL_EXPANDED_SIZE_LIMIT")
            result[name] = archive.read(entry)
    return result


def parse_batch(raw, *, mode_id, validate_static, read_existing_attachment=None, records_context="normal", canonical_material=None, user_material=None):
    need(mode_id in MODES, "POOL_EXPLICIT_MODE_REQUIRED")
    files = _archive(raw)
    from .portable_library_package import SCHEMA as PORTABLE, RULES_SCHEMA, prepare as prepare_portable
    from .uploaded_service_package_r1 import compatible as service_package, prepare as prepare_uploaded_service
    from .internal_removal_package_r1 import compatible, prepare as prepare_service
    need('manifest.json' in files, 'POOL_BATCH_MANIFEST_REQUIRED')
    manifest = document(files['manifest.json'])
    if manifest.get('schema_version') in (PORTABLE, RULES_SCHEMA):
        need(records_context == 'normal' and mode_id == 'material_mode', 'PORTABLE_NORMAL_IMPORT_REQUIRED')
        return prepare_portable(raw, files, manifest, user_material=user_material)
    if service_package(manifest):
        need(records_context == 'normal' and mode_id == 'material_mode', 'SERVICE_NORMAL_IMPORT_REQUIRED')
        return prepare_uploaded_service(raw, files=files, read_existing_attachment=read_existing_attachment)
    if compatible(manifest):
        need(records_context == 'normal' and mode_id == 'material_mode', 'SERVICE_NORMAL_IMPORT_REQUIRED')
        return prepare_service(raw, files=files)
    need({"manifest.json", "records.json", "reviews.json"} <= set(files), "POOL_THREE_BATCH_DOCUMENTS_REQUIRED")
    records, reviews = (document(files[name]) for name in ("records.json", "reviews.json"))
    if manifest.get('schema_version') == 'mas-evidence-batch/1.2':
        from .user_material_package_r1 import UserMaterialInput
        need(records_context=='normal' and mode_id=='material_mode' and type(user_material) is UserMaterialInput,
             'POOL_ORIGINAL_USER_MATERIAL_INPUT_REQUIRED')
        return user_material.prepare(raw,files=files,documents=(manifest,records,reviews))
    if manifest.get('schema_version') == 'mas-evidence-batch/1.1':
        from .canonical_material_input_r1 import CanonicalMaterialInput
        need(records_context=='normal' and type(canonical_material) is CanonicalMaterialInput
             and canonical_material.manifest_schema=='mas-evidence-batch/1.1','POOL_SELECTED_NORMAL3_INPUT_REQUIRED')
        need('mode_id' not in manifest and mode_id=='material_mode','POOL_NORMAL3_NO_PUBLIC_MODE_REQUIRED')
        need(set(files)=={'manifest.json','records.json','reviews.json'},'POOL_NORMAL3_THREE_FILES_REQUIRED')
        members=tuple((canonical(meta),files[meta['path']]) for meta in manifest['members'])
        return canonical_material.prepare(raw,manifest_raw=files['manifest.json'],manifest=manifest,
            records=records,reviews=reviews,members=members)
    need(set(manifest) == {"schema_version", "package_id", "package_version", "mode_id", "producer_domain",
         "purpose", "members", "records"} and manifest["schema_version"] == SCHEMA
         and manifest["mode_id"] == mode_id and manifest["purpose"] == "source_data_transport_only",
         "POOL_CLOSED_BATCH_MANIFEST_REQUIRED")
    for key in ("package_id", "package_version", "producer_domain"):
        text(manifest[key])
    records_version = records.get("schema_version")
    canonical_selected = False
    if canonical_material is not None:
        from .canonical_material_input_r1 import CanonicalMaterialInput
        need(type(canonical_material) is CanonicalMaterialInput, "POOL_SELECTED_CANONICAL_INPUT_REQUIRED")
        canonical_selected = records_version == canonical_material.records_version
    inventory = manifest["members"]
    need(type(inventory) is list and 0 < len(inventory) <= 4096, "POOL_EXACT_MEMBER_INVENTORY_REQUIRED")
    declared, members = set(), []
    attachment_hashes = set()
    for item in inventory:
        need(type(item) is dict and set(item) == {"path", "bytes", "sha256", "media_type"}, "POOL_CLOSED_MEMBER_REQUIRED")
        name = member_path(item["path"])
        need(name != "manifest.json" and name not in declared and name in files
             and type(item["bytes"]) is int and item["bytes"] >= 0 and len(files[name]) == item["bytes"]
             and sha(files[name]) == digest(item["sha256"]), "POOL_MEMBER_BYTES_OR_SET_CONFLICT")
        text(item["media_type"])
        if name not in ("records.json", "reviews.json"):
            if canonical_selected and records_version == "mas-evidence-batch-records/1.3":
                need(name == "evidence/field_scope.json", "POOL_STANDALONE_LOCAL_SCOPE_PATH_REQUIRED")
            else:
                need(name == "attachments/" + item["sha256"], "POOL_CONTENT_ADDRESSED_ATTACHMENT_PATH_REQUIRED")
                need(item["sha256"] not in attachment_hashes, "POOL_DUPLICATE_SOURCE_ATTACHMENT")
                attachment_hashes.add(item["sha256"])
        declared.add(name)
        members.append((canonical(item), files[name]))
    need(declared | {"manifest.json"} == set(files), "POOL_UNDECLARED_MEMBER")
    external_members = {}
    def source_bytes(ref, missing_code="POOL_EXACT_SOURCE_BYTES_REQUIRED"):
        need(type(ref) is dict and set(ref) == {"sha256", "bytes"} and type(ref["bytes"]) is int and ref["bytes"] >= 0,
             missing_code)
        key = digest(ref["sha256"])
        if key in attachment_hashes:
            raw = files["attachments/" + key]
        else:
            need(callable(read_existing_attachment), missing_code)
            if key not in external_members:
                raw = read_existing_attachment(dict(ref))
                need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == key,
                     "POOL_EXISTING_ATTACHMENT_EXACT_BYTES_CONFLICT")
                meta = {"path": "attachments/" + key, "bytes": len(raw), "sha256": key,
                        "media_type": "application/octet-stream", "storage_origin": "already_imported_pool"}
                external_members[key] = (canonical(meta), raw)
            raw = external_members[key][1]
        need(len(raw) == ref["bytes"], missing_code)
        return raw
    if canonical_selected:
        need(records_context == "normal", "POOL_CANONICAL_NORMAL_CONTEXT_REQUIRED")
        return canonical_material.prepare(raw, manifest_raw=files["manifest.json"], manifest=manifest,
            records=records, reviews=reviews, members=tuple(members))
    if records_version == RECORDS:
        need(set(records) == {"schema_version", "records"} and records["schema_version"] == RECORDS
             and type(records["records"]) is list and bool(records["records"]), "POOL_CLOSED_RECORDS_DOCUMENT_REQUIRED")
    else:
        need(records_version in (HISTORY_RECORDS, MATERIAL_RECORDS), "POOL_CLOSED_RECORDS_DOCUMENT_REQUIRED")
        need(records_context in ("normal", "conversion_history"), "POOL_EXPLICIT_RECORDS_CONTEXT_REQUIRED")
        need(records_version != HISTORY_RECORDS or records_context == "conversion_history",
             "POOL_RECORDS11_EXPLICIT_HISTORY_CONVERSION_REQUIRED")
        need(mode_id == "material_mode", "POOL_NORMALIZED_MATERIAL_MODE_REQUIRED")
        need(set(records) == {"schema_version", "records", "identity_migration"}
             and type(records["identity_migration"]) is dict
             and type(records["records"]) is list and bool(records["records"]), "POOL_CLOSED_RECORDS_DOCUMENT_REQUIRED")
    need(set(reviews) == {"schema_version", "reviews"} and reviews["schema_version"] == REVIEWS
         and type(reviews["reviews"]) is list, "POOL_CLOSED_REVIEWS_DOCUMENT_REQUIRED")
    review_ids = set()
    for review in reviews["reviews"]:
        need(type(review) is dict and set(review) == {"review_id", "original_receipt_ref", "covered_record_refs", "coverage_map", "status", "limits"},
             "POOL_CLOSED_ORIGINAL_REVIEW_REFERENCE_REQUIRED")
        text(review["review_id"])
        need(review["review_id"] not in review_ids and review["status"] in
             ("accepted", "restricted", "unapproved", "unknown", "not_applicable")
             and type(review["limits"]) is list and type(review["covered_record_refs"]) is list,
             "POOL_REVIEW_STATUS_AND_EXACT_COVERAGE_REQUIRED")
        receipt = review["original_receipt_ref"]
        source_bytes(receipt, "POOL_ORIGINAL_SIGNED_RECEIPT_BYTES_REQUIRED")
        for ref in review["covered_record_refs"]:
            record_ref(ref)
        need(type(review["coverage_map"]) is list, "POOL_EXACT_ORIGINAL_REVIEW_SCOPE_MAPPING_REQUIRED")
        for coverage in review["coverage_map"]:
            need(type(coverage) is dict and set(coverage) == {"record_id", "original_reviewed_content_sha256",
                 "original_scope_pointer", "original_source_ref", "original_source_pointer", "record_data_pointer", "original_use_ref"},
                 "POOL_CLOSED_ORIGINAL_REVIEW_COVERAGE_REQUIRED")
            text(coverage["record_id"]);digest(coverage["original_reviewed_content_sha256"])
            for key in ("original_scope_pointer", "original_source_pointer", "record_data_pointer"):
                pointer = coverage[key]
                need(type(pointer) is str and (pointer == "" or pointer.startswith("/"))
                     and not re.search(r"~(?![01])", pointer), "POOL_EXACT_ORIGINAL_JSON_POINTER_REQUIRED")
            need(coverage["record_data_pointer"] == "/data" or coverage["record_data_pointer"].startswith("/data/"),
                 "POOL_REVIEW_MUST_MAP_SCIENTIFIC_DATA_FIELD")
            original = coverage["original_source_ref"]
            source_bytes(original, "POOL_ORIGINAL_REVIEWED_SOURCE_BYTES_REQUIRED")
            use = coverage["original_use_ref"]
            need(use is None or type(use) is dict and set(use) == {"record_id", "sha256"}, "POOL_EXACT_ORIGINAL_USE_REF_REQUIRED")
            if use is not None:
                text(use["record_id"]);digest(use["sha256"])
        review_ids.add(review["review_id"])
    prepared, refs, ids, identities = [], {}, set(), set()
    for row in records["records"]:
        need(type(row) is dict and set(row) == {"record_id", "permanent_id", "record_version", "source_schema_version",
             "category", "data", "relations", "review_refs", "source_refs", "known_missing", "limits"}
             and row["category"] in CATEGORIES and type(row["data"]) is dict and type(row["relations"]) is list
             and type(row["review_refs"]) is list
             and type(row["source_refs"]) is list and type(row["known_missing"]) is list and type(row["limits"]) is list,
             "POOL_CLOSED_TYPED_RECORD_REQUIRED")
        for key in ("record_id", "permanent_id", "record_version", "source_schema_version"):
            text(row[key])
        identity = {"mode_id": mode_id, "producer_domain": manifest["producer_domain"],
                    **{key: row[key] for key in ("source_schema_version", "permanent_id", "record_version")}}
        need(row["record_id"] not in ids and canonical(identity) not in identities, "POOL_DUPLICATE_RECORD_IDENTITY")
        ids.add(row["record_id"]); identities.add(canonical(identity))
        body = canonical(row)
        ref = {**identity, "sha256": sha(body)}
        refs[row["record_id"]] = ref
        attachments = []
        for source in row["source_refs"]:
            source_bytes(source)
            attachments.append(source["sha256"])
        referenced_reviews = set()
        for reference in row["review_refs"]:
            need(type(reference) is dict and set(reference) == {"review_id", "original_receipt_ref", "coverage_sha256"}
                 and type(reference["review_id"]) is str and reference["review_id"] in review_ids
                 and reference["review_id"] not in referenced_reviews, "POOL_EXACT_ORIGINAL_REVIEW_REF_REQUIRED")
            review = next(item for item in reviews["reviews"] if item["review_id"] == reference["review_id"])
            need(reference["original_receipt_ref"] == review["original_receipt_ref"], "POOL_SIGNED_REVIEW_HASH_CONFLICT")
            coverage = [item for item in review["coverage_map"] if item["record_id"] == row["record_id"]]
            need(bool(coverage) and sha(canonical(coverage)) == digest(reference["coverage_sha256"]),
                 "POOL_EXACT_REVIEWED_FIELD_SCOPE_HASH_REQUIRED")
            for item in coverage:
                value = row
                try:
                    for part in item["record_data_pointer"].split("/")[1:]:
                        part = part.replace("~1", "/").replace("~0", "~")
                        value = value[int(part)] if type(value) is list else value[part]
                except (KeyError, IndexError, ValueError, TypeError):
                    raise ValueError("POOL_REVIEW_TARGET_DATA_FIELD_NOT_FOUND") from None
                attachments.append(item["original_source_ref"]["sha256"])
            referenced_reviews.add(reference["review_id"])
            attachments.append(review["original_receipt_ref"]["sha256"])
        selected = tuple(item for item in (*members, *external_members.values()) if document(item[0])["sha256"] in attachments)
        prepared.append(PreparedRecord(canonical(identity), body, selected, SCHEMA))
    expected = [{"record_id": row["record_id"], "json_pointer": "/records/" + str(i), "record_ref": refs[row["record_id"]]}
                for i, row in enumerate(records["records"])]
    need(manifest["records"] == expected, "POOL_EXACT_RECORD_POINTER_AND_HASH_INVENTORY_REQUIRED")
    local = {canonical(ref) for ref in refs.values()}
    external = set()
    for row in records["records"]:
        for relation in row["relations"]:
            need(type(relation) is dict and set(relation) == {"kind", "record_ref"}, "POOL_TYPED_RELATION_REQUIRED")
            text(relation["kind"])
            ref = record_ref(relation["record_ref"])
            need(ref["mode_id"] == mode_id, "POOL_CROSS_MODE_RELATION_REFUSED")
            if canonical(ref) not in local:
                external.add(canonical(ref))
    for review in reviews["reviews"]:
        need(all(canonical(ref) in local for ref in review["covered_record_refs"]), "POOL_REVIEW_SCOPE_NOT_EXACT_BATCH_RECORD")
        need(all(item["record_id"] in ids for item in review["coverage_map"]), "POOL_REVIEW_SCOPE_TARGET_RECORD_NOT_FOUND")
    for row in records["records"]:
        for reference in row["review_refs"]:
            covered = next(review["covered_record_refs"] for review in reviews["reviews"] if review["review_id"] == reference["review_id"])
            need(refs[row["record_id"]] in covered, "POOL_REVIEW_REFERENCE_DOES_NOT_COVER_RECORD")
    report = _validation(validate_static, manifest, records, reviews, (*members, *external_members.values()))
    if records_version != RECORDS:
        # The Owner injects the selected family validator; no sibling loader or alias.
        need(document(report)["rule_version"] == MATERIAL_RULE, "POOL_SELECTED_MATERIAL_STATIC_VALIDATOR_REQUIRED")
    identity = canonical({key: manifest[key] for key in ("mode_id", "producer_domain", "package_id", "package_version")})
    return PreparedPackage(identity, raw, files["manifest.json"], files["reviews.json"], tuple(members), tuple(prepared), report, tuple(sorted(external)))


def from_legacy(package, *, validate_static):
    """Adapt the original parse_package result; preserve ZIP, receipts and IDs."""
    manifest = package.manifest
    need(manifest.get("schema_version") == "mas-user-data-package/1.0", "POOL_ORIGINAL_PARSED_LEGACY_PACKAGE_REQUIRED")
    # parse_package has already checked this finite archive; extraction happens
    # once during import. No subsequent record lookup needs the ZIP or old root.
    with zipfile.ZipFile(BytesIO(package.raw)) as archive:
        members = tuple((canonical(item), archive.read(item["path"])) for item in package.inventory)
    by_path = {document(meta)["path"]: (meta, raw) for meta, raw in members}
    records = []
    for row in manifest["records"]:
        selected = tuple(by_path[path] for path in row["member_paths"])
        identity = {"mode_id": manifest["mode_id"], "producer_domain": manifest["source_package"]["producer_domain"],
                    **{key: row[key] for key in ("source_schema_version", "permanent_id", "record_version")}}
        body = canonical({"record": row, "members": [document(meta) for meta, _ in selected]})
        records.append(PreparedRecord(canonical(identity), body, selected, "mas-user-data-package/1.0"))
    report = _validation(validate_static, manifest, {"records": manifest["records"]},
                         {"reviews": [], "original_signed_members_preserved": True}, members)
    identity = canonical({"mode_id": manifest["mode_id"], "producer_domain": manifest["source_package"]["producer_domain"],
                          "package_id": manifest["package_id"], "package_version": manifest["package_version"]})
    return PreparedPackage(identity, package.raw, package.manifest_raw, canonical({"original_signed_members_preserved": True}),
                           members, tuple(records), report, ())
