"""Canonical-only single-material candidate codec. No issuance, trust or numeric permission."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile
from io import BytesIO

FAMILY = "col-material-static-normalized-record/1.0"
RECORDS = "mas-evidence-batch-records/1.3"
REVIEWS = "mas-evidence-batch-reviews/1.1"
LEGACY = re.compile(r"(?<![A-Za-z0-9_])(?:M|C)-[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]+(?![A-Za-z0-9_])")
LOCAL_PATH = re.compile(r"(?<![A-Za-z0-9_])(?:[A-Za-z]:[\\/]|\\\\|file://)", re.I)

def need(ok, code):
    if not ok:
        raise ValueError("STANDALONE_" + code)

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def document(raw):
    def pairs(items):
        value = {}
        for key, child in items:
            need(key not in value, "DUPLICATE_JSON_KEY")
            value[key] = child
        return value
    def invalid(value):
        raise ValueError("STANDALONE_FINITE_JSON_REQUIRED")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    need(type(value) is dict, "OBJECT_REQUIRED")
    canonical(value)
    return value

def closed(value, keys, code):
    need(type(value) is dict and set(value) == set(keys), code)

def safe_path(value):
    need(type(value) is str and 0 < len(value) <= 512 and "\\" not in value and ":" not in value
         and not value.startswith("/") and all(part not in ("", ".", "..") for part in value.split("/"))
         and str(PurePosixPath(value)) == value, "LOCAL_MEMBER_PATH_REQUIRED")
    return value

def pointer(value, path):
    need(type(path) is str and (path == "" or path.startswith("/")) and not re.search(r"~(?![01])", path),
         "JSON_POINTER_REQUIRED")
    for key in path[1:].split("/") if path else []:
        key = key.replace("~1", "/").replace("~0", "~")
        if type(value) is list:
            need(bool(re.fullmatch(r"0|[1-9][0-9]*", key)), "POINTER_INDEX_REQUIRED")
            key = int(key)
        try:
            value = value[key]
        except (KeyError, IndexError, TypeError):
            raise ValueError("STANDALONE_POINTER_NOT_FOUND") from None
    return value

def clean_strings(value):
    text = canonical(value).decode("utf-8")
    need(not LEGACY.search(text), "LEGACY_PERMANENT_CODE_REFUSED")
    need(not LOCAL_PATH.search(text), "ABSOLUTE_HISTORY_PATH_REFUSED")
    need("col-current-material-source-payload-unissued-draft" not in text, "DRAFT_BODY_REFUSED")

def record_ref(row, manifest):
    return {"mode_id": manifest["mode_id"], "producer_domain": manifest["producer_domain"],
            **{key: row[key] for key in ("source_schema_version", "permanent_id", "record_version")},
            "sha256": sha(canonical(row))}

def content_binding(row, manifest, scope_ref):
    return {"record_ref": record_ref(row, manifest), "data_sha256": sha(canonical(row["data"])),
            "local_evidence": row["source_refs"], "scope_sha256": scope_ref["sha256"]}


def validate_operative_pointers(data):
    """Only declared operative locators are runtime pointers; official href/xpath stay source descriptions."""
    known = {"operative_selected_member_pointer", "local_selected_profile_data_pointer",
             "local_selected_use_data_pointer"}
    technical = data["technical_evidence"]
    found = []
    def walk(value, path):
        if type(value) is dict:
            for key, child in value.items():
                if key in known:
                    need(len(path) >= 3 and path[0] == "technical_evidence"
                         and path[1] in ("profiles", "selected_Uses") and type(path[2]) is int,
                         "OPERATIVE_POINTER_OWNER_CONTEXT_REQUIRED")
                    kind, index = path[1], path[2]
                    owner = technical[kind][index]
                    need(key != "local_selected_profile_data_pointer" or kind == "profiles",
                         "OPERATIVE_PROFILE_POINTER_CONTEXT_CONFLICT")
                    need(key != "local_selected_use_data_pointer" or kind == "selected_Uses",
                         "OPERATIVE_USE_POINTER_CONTEXT_CONFLICT")
                    expected = "/technical_evidence/" + kind + "/" + str(index)
                    need(child == expected and pointer(data, child) is owner,
                         "OPERATIVE_POINTER_LOCAL_OWNER_BINDING_CONFLICT")
                    found.append({"container_path": list(path), "key": key, "data_pointer": child})
                else:
                    walk(child, path + (key,))
        elif type(value) is list:
            for index, child in enumerate(value):
                walk(child, path + (index,))
    walk(data, ())
    return found

def validate_static(manifest, records, reviews, *, read_attachment):
    closed(manifest, ("schema_version", "package_id", "package_version", "mode_id", "producer_domain",
                      "purpose", "members", "records"), "CLOSED_MANIFEST_REQUIRED")
    need(manifest["schema_version"] == "mas-evidence-batch/1.0" and manifest["mode_id"] == "material_mode"
         and manifest["producer_domain"] == "construction_options_library"
         and manifest["purpose"] == "source_data_transport_only", "FIXED_MATERIAL_TRANSPORT_REQUIRED")
    closed(records, ("schema_version", "records"), "CLOSED_RECORDS_REQUIRED")
    need(records["schema_version"] == RECORDS and type(records["records"]) is list
         and len(records["records"]) == 1, "ONE_CANONICAL_MATERIAL_REQUIRED")
    closed(reviews, ("schema_version", "reviews"), "CLOSED_REVIEWS_REQUIRED")
    need(reviews["schema_version"] == REVIEWS and type(reviews["reviews"]) is list
         and len(reviews["reviews"]) == 1, "ONE_CURRENT_REVIEW_REQUIRED")
    row = records["records"][0]
    closed(row, ("record_id", "permanent_id", "record_version", "source_schema_version", "category", "data",
                 "relations", "review_refs", "source_refs", "known_missing", "limits"), "CLOSED_ROW_REQUIRED")
    need(row["source_schema_version"] == FAMILY and row["category"] == "common_fact"
         and row["record_id"] == row["permanent_id"] and row["relations"] == [], "CANONICAL_MATERIAL_ROW_REQUIRED")
    need(type(row["permanent_id"]) is str and bool(re.fullmatch(r"[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-[0-9]{3,}", row["permanent_id"]))
         and not row["permanent_id"].startswith(("M-", "C-")), "NEW_PERMANENT_CODE_REQUIRED")
    data = row["data"]
    closed(data, ("schema_version", "library_object_identity", "database_version", "canonical_slot_id", "name_de",
                  "common_material", "technical_evidence", "unknowns_and_not_yet_verified"), "CLOSED_LOCAL_DATA_REQUIRED")
    need(data["schema_version"] == "col-canonical-local-material-data/1.0", "CURRENT_LOCAL_DATA_REQUIRED")
    identity = data["library_object_identity"]
    closed(identity, ("authority_namespace_id", "permanent_object_id", "option_version"), "CLOSED_PHYSICAL_IDENTITY_REQUIRED")
    need(identity["permanent_object_id"] == row["permanent_id"] and identity["option_version"] == row["record_version"],
         "PHYSICAL_IDENTITY_REF_CONFLICT")
    material = {"authority_namespace_id": identity["authority_namespace_id"], "permanent_object_id": row["permanent_id"],
                "database_version": data["database_version"]}
    technical = data["technical_evidence"]
    closed(technical, ("profiles", "selected_Uses"), "CLOSED_PROFILE_USE_CONTAINER_REQUIRED")
    profiles, uses = technical["profiles"], technical["selected_Uses"]
    need(type(profiles) is list and profiles and type(uses) is list and uses, "PROFILE_USE_REQUIRED")
    profile_ids, use_ids = set(), set()
    for profile in profiles:
        keys = ("source_fact_key", "original_name_de", "physical_profile", "bounded_ENV",
                "complete_installed_service", "limits", "source_profile_id")
        if "source_SOC" in profile:
            keys += ("source_SOC",)
            closed(profile["source_SOC"], ("complete_project_SOC_or_assembly_result_created",
                   "reviewed_source_performance_fields"), "CLOSED_SOURCE_SOC_REQUIRED")
            need(profile["source_SOC"]["complete_project_SOC_or_assembly_result_created"] is False and
                 type(profile["source_SOC"]["reviewed_source_performance_fields"]) is list,
                 "NONAGGREGATED_SOURCE_SOC_FIELDS_REQUIRED")
        closed(profile, keys, "CLOSED_PROFILE_REQUIRED")
        pid = profile["source_profile_id"]
        need(type(pid) is str and pid.startswith(row["permanent_id"] + ":profile:") and pid not in profile_ids,
             "LOCAL_PROFILE_ID_REQUIRED")
        profile_ids.add(pid)
        need(all(type(profile[key]) is dict for key in ("physical_profile", "bounded_ENV", "complete_installed_service")),
             "LOCAL_FIELD_OBJECT_REQUIRED")
    for use in uses:
        need(type(use) is dict and use.get("source_profile_id") in profile_ids and type(use.get("use_id")) is str
             and use["use_id"].startswith(row["permanent_id"] + ":use:") and use["use_id"] not in use_ids,
             "LOCAL_USE_PROFILE_BINDING_REQUIRED")
        slots = [use[k] for k in ("canonical_slot_id", "slot_id") if k in use]
        need(bool(slots) and all(type(s) is str and s.strip() and s == slots[0] for s in slots),
             "USE_SLOT_REQUIRED")
        use_ids.add(use["use_id"])
    validate_operative_pointers(data)
    refs = row["source_refs"]
    need(type(refs) is list and len(refs) == 1, "ONE_LOCAL_SCOPE_EVIDENCE_REQUIRED")
    scope_ref = refs[0]
    closed(scope_ref, ("path", "bytes", "sha256"), "LOCAL_EVIDENCE_REF_REQUIRED")
    safe_path(scope_ref["path"])
    need(scope_ref["path"] == "evidence/field_scope.json", "LOCAL_SCOPE_PATH_REQUIRED")
    member_map = {}
    for item in manifest["members"]:
        closed(item, ("path", "bytes", "sha256", "media_type"), "CLOSED_MEMBER_REQUIRED")
        name = safe_path(item["path"])
        need(name not in member_map, "DUPLICATE_MEMBER")
        member_map[name] = item
    need(set(member_map) == {"records.json", "reviews.json", scope_ref["path"]}, "EXACT_LOCAL_MEMBER_SET_REQUIRED")
    for name, value in (("records.json", records), ("reviews.json", reviews)):
        raw = canonical(value); item = member_map[name]
        need(len(raw) == item["bytes"] and sha(raw) == item["sha256"], "DOCUMENT_HASH_CONFLICT")
    item = member_map[scope_ref["path"]]
    need(all(item[k] == scope_ref[k] for k in ("path", "bytes", "sha256")), "SCOPE_MEMBER_REF_CONFLICT")
    raw = read_attachment({"sha256": scope_ref["sha256"], "bytes": scope_ref["bytes"]})
    need(type(raw) is bytes and len(raw) == scope_ref["bytes"] and sha(raw) == scope_ref["sha256"], "LOCAL_EVIDENCE_HASH_CONFLICT")
    scope = document(raw)
    closed(scope, ("schema_version", "material_identity", "data_sha256", "fields", "claim_scope", "evidence_kind"),
           "CLOSED_SCOPE_EVIDENCE_REQUIRED")
    need(scope["schema_version"] == "col-canonical-local-field-scope/1.0" and scope["material_identity"] == material
         and scope["data_sha256"] == sha(canonical(data)), "SCOPE_MATERIAL_DATA_HASH_CONFLICT")
    need(type(scope["fields"]) is list and scope["fields"], "EXACT_FIELD_SCOPE_REQUIRED")
    field_ids = set()
    for field in scope["fields"]:
        closed(field, ("field_id", "facet", "data_pointer", "value_sha256", "source_profile_id", "permitted_use_ids"),
               "CLOSED_FIELD_SCOPE_REQUIRED")
        need(field["field_id"] not in field_ids and field["source_profile_id"] in profile_ids
             and set(field["permitted_use_ids"]) <= use_ids and field["permitted_use_ids"], "FIELD_PROFILE_USE_SCOPE_CONFLICT")
        field_ids.add(field["field_id"])
        selected_uses = [u for u in uses if u["use_id"] in field["permitted_use_ids"]]
        need(len(selected_uses) == len(field["permitted_use_ids"])
             and all(u["source_profile_id"] == field["source_profile_id"] for u in selected_uses),
             "FIELD_PROFILE_USE_SCOPE_CONFLICT")
        profile_index = next(i for i, p in enumerate(profiles) if p["source_profile_id"] == field["source_profile_id"])
        profile_fields = {"physical": "physical_profile", "environment": "bounded_ENV",
                          "initial_cost": "complete_installed_service", "social": "source_SOC"}
        if field["facet"] in profile_fields:
            expected_paths = {"/technical_evidence/profiles/" + str(profile_index) + "/" + profile_fields[field["facet"]]}
        else:
            need(field["facet"] == "service_life", "FIELD_FACET_REQUIRED")
            expected_paths = {"/technical_evidence/selected_Uses/" + str(i) + "/service_life"
                              for i, u in enumerate(uses) if u["use_id"] in field["permitted_use_ids"]}
            need(all(sha(canonical(u.get("service_life"))) == field["value_sha256"] for u in selected_uses),
                 "SERVICE_LIFE_PERMITTED_USE_VALUE_CONFLICT")
        need(field["data_pointer"] in expected_paths, "FIELD_FACET_PROFILE_POINTER_CONFLICT")
        value = pointer(data, field["data_pointer"])
        need(sha(canonical(value)) == field["value_sha256"], "FIELD_VALUE_HASH_CONFLICT")
    ref = record_ref(row, manifest)
    need(manifest["records"] == [{"record_id": row["record_id"], "json_pointer": "/records/0", "record_ref": ref}],
         "RECORD_DESCRIPTOR_HASH_CONFLICT")
    review = reviews["reviews"][0]
    closed(review, ("review_id", "type", "material_identity", "record_ref", "data_sha256", "content_set_digest",
                    "scope_ref", "status", "owner_mechanical_equivalence_acceptance", "limits"), "CLOSED_REVIEW_REQUIRED")
    need(review["type"] == "owner_mechanical_equivalence_acceptance" and review["material_identity"] == material
         and review["record_ref"] == ref and review["data_sha256"] == sha(canonical(data))
         and review["scope_ref"] == scope_ref
         and review["content_set_digest"] == sha(canonical(content_binding(row, manifest, scope_ref))), "CURRENT_CONTENT_BINDING_CONFLICT")
    need(row["review_refs"] == [{"review_id": review["review_id"], "scope_sha256": scope_ref["sha256"]}], "LOCAL_REVIEW_REF_CONFLICT")
    receipt = review["owner_mechanical_equivalence_acceptance"]
    if receipt is None:
        need(review["status"] == "pending_owner_acceptance", "MISSING_OWNER_RECEIPT_CANNOT_BE_ACCEPTED")
        state, missing = "incomplete", ["genuine_current_owner_mechanical_equivalence_acceptance"]
    else:
        closed(receipt, ("schema_version", "acceptance_id", "accepted", "status", "organized_at_utc", "issuer",
                         "material_identity", "record_ref", "data_sha256", "content_set_digest", "scope_ref",
                         "covered_field_ids", "covered_profile_ids", "covered_use_ids", "acceptance_basis", "limits"),
               "CLOSED_CURRENT_OWNER_RECEIPT_REQUIRED")
        closed(receipt["issuer"], ("owner_domain", "control_thread_id", "authority_kind"), "CLOSED_OWNER_ISSUER_REQUIRED")
        expected_issuer = {"owner_domain": "construction_options_library",
                           "control_thread_id": "01a1231f-2046-70f0-8823-3af028f9d133",
                           "authority_kind": "original_material_source_owner_mechanical_carryforward"}
        expected_basis = {"historical_review_verified_by_original_owner": True,
                          "mechanical_equivalence_verified": True,
                          "original_human_signature_reused_without_new_signature": True,
                          "new_human_signature_created": False,
                          "scientific_fact_change_approved_by_this_receipt": False,
                          "numeric_project_permission_created": False}
        closed(receipt["acceptance_basis"], expected_basis, "CLOSED_ACCEPTANCE_BASIS_REQUIRED")
        need(receipt["accepted"] is True and receipt["status"] == "accepted" and review["status"] == "accepted",
             "OWNER_POSITIVE_ACCEPTANCE_REQUIRED")
        need(receipt["issuer"] == expected_issuer
             and all(receipt["acceptance_basis"][k] is v for k, v in expected_basis.items()),
             "OWNER_ISSUER_OR_BASIS_CONFLICT")
        for key in ("acceptance_id", "organized_at_utc"):
            need(type(receipt[key]) is str and bool(receipt[key].strip()), "OWNER_EVENT_VALUE_REQUIRED")
        need(receipt["schema_version"] == "col-owner-mechanical-equivalence-acceptance/1.0"
             and receipt["material_identity"] == material and receipt["record_ref"] == ref
             and receipt["data_sha256"] == review["data_sha256"]
             and receipt["content_set_digest"] == review["content_set_digest"]
             and receipt["scope_ref"] == scope_ref, "OWNER_RECEIPT_CONTENT_SCOPE_CONFLICT")
        for key, expected in (("covered_field_ids", field_ids), ("covered_profile_ids", profile_ids),
                              ("covered_use_ids", use_ids)):
            need(type(receipt[key]) is list and len(receipt[key]) == len(expected)
                 and set(receipt[key]) == expected, "OWNER_RECEIPT_CONTENT_SCOPE_CONFLICT")
        state, missing = "valid", []
    for value in (manifest, records, reviews, scope):
        clean_strings(value)
    return {"rule_version": FAMILY, "status": state, "known_missing": missing,
            "limits": [{"local_structural_and_fact_scope_closed": True, "owner_authority_verified_by_codec": False,
                        "requires_genuine_verify_carryforward_before_normal_import": True, "numeric_project_permission": False,
                        "Source_issuance_permission": False}]}

def decode_files(files):
    need(type(files) is dict and set(files) == {"manifest.json", "records.json", "reviews.json", "evidence/field_scope.json"},
         "EXACT_STANDALONE_FILE_SET_REQUIRED")
    for name, raw in files.items():
        safe_path(name); need(type(raw) is bytes, "MEMBER_BYTES_REQUIRED")
    manifest, records, reviews = (document(files[name]) for name in ("manifest.json", "records.json", "reviews.json"))
    def read_attachment(ref):
        member = next((m for m in manifest["members"] if m["sha256"] == ref["sha256"] and m["bytes"] == ref["bytes"]), None)
        need(member is not None and member["path"] == "evidence/field_scope.json", "LOCAL_ATTACHMENT_NOT_DECLARED")
        return files[member["path"]]
    result = validate_static(manifest, records, reviews, read_attachment=read_attachment)
    return {"manifest": manifest, "records": records, "reviews": reviews, "members": files, "validation": result}

def decode_package(raw):
    need(type(raw) is bytes, "ARCHIVE_BYTES_REQUIRED")
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        infos = archive.infolist()
        need(len(infos) == 4 and len({i.filename for i in infos}) == 4 and sum(i.file_size for i in infos) <= 256 * 1024 * 1024,
             "ARCHIVE_MEMBER_LIMIT_OR_DUPLICATE")
        files = {}
        for item in infos:
            name = safe_path(item.filename)
            need(stat.S_IFMT(item.external_attr >> 16) != stat.S_IFLNK and not item.is_dir(), "ARCHIVE_LINK_OR_DIRECTORY_REFUSED")
            files[name] = archive.read(item)
    return decode_files(files)

def disk(path):
    path = os.path.normpath(os.path.abspath(str(path)))
    return Path(path if path.startswith(chr(92)*2+'?'+chr(92)) or os.name != 'nt' else chr(92)*2+'?'+chr(92)+path)

def load_directory(root):
    root = disk(root)
    need(all(not p.is_symlink() and not p.is_junction() for p in (root, *root.parents)),
         "LOCAL_ROOT_OR_ANCESTOR_ALIAS_REFUSED")
    need(root.is_dir(), "LOCAL_DIRECTORY_REQUIRED")
    root = root.resolve()
    files = {}
    for name in ("manifest.json", "records.json", "reviews.json", "evidence/field_scope.json"):
        target = root.joinpath(*PurePosixPath(name).parts)
        need(not target.is_symlink() and not target.is_junction()
             and all(not p.is_symlink() and not p.is_junction() for p in target.parents if p != root.parent),
             "LOCAL_SYMLINK_REFUSED")
        need(root in target.resolve().parents, "LOCAL_PATH_ESCAPE")
        files[name] = target.read_bytes()
    return decode_files(files)

def build_candidate(fixture, output):
    closed(fixture, ("manifest", "records", "reviews", "local_members"), "CLOSED_BUILD_FIXTURE_REQUIRED")
    files = {name: value.encode("utf-8") for name, value in fixture["local_members"].items()}
    files["manifest.json"] = canonical(fixture["manifest"])
    files["records.json"] = canonical(fixture["records"])
    files["reviews.json"] = canonical(fixture["reviews"])
    decoded = decode_files(files)
    root = disk(output)
    need(not root.exists(), "CREATE_ONLY_OUTPUT_EXISTS")
    root.mkdir(parents=True)
    for name, raw in files.items():
        path = root.joinpath(*PurePosixPath(name).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    return decoded["validation"]



def finalize_review_files(files, receipt):
    """Pure packaging only. Original Main must separately verify actual Owner/Source trust."""
    decoded = decode_files(files)
    need(decoded["reviews"]["reviews"][0]["owner_mechanical_equivalence_acceptance"] is None,
         "UNSIGNED_CANDIDATE_REQUIRED")
    manifest = document(files["manifest.json"])
    reviews = document(files["reviews.json"])
    reviews["reviews"][0]["owner_mechanical_equivalence_acceptance"] = receipt
    reviews["reviews"][0]["status"] = "accepted"
    updated = dict(files)
    updated["reviews.json"] = canonical(reviews)
    for member in manifest["members"]:
        if member["path"] == "reviews.json":
            member["bytes"], member["sha256"] = len(updated["reviews.json"]), sha(updated["reviews.json"])
    updated["manifest.json"] = canonical(manifest)
    decode_files(updated)
    need(updated["records.json"] == files["records.json"]
         and updated["evidence/field_scope.json"] == files["evidence/field_scope.json"], "CANDIDATE_DATA_CHANGE_REFUSED")
    return updated
