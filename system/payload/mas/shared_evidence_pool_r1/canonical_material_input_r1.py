"""Selected canonical import ports; historical audit stays with its Owner."""
import re

from .batch_contract import (MATERIAL_RULE, PreparedPackage, PreparedRecord, canonical, document,
                            need, record_ref, sha)


class CanonicalMaterialInput:
    def __init__(self, *, records_version, prepare_package, verify_carryforward,
                 replay_current, read_field, manifest_schema="mas-evidence-batch/1.0", validation_rule=MATERIAL_RULE,
                 read_fields=None):
        need(type(records_version) is str and
             re.fullmatch(r"mas-evidence-batch-records/[0-9]+\.[0-9]+", records_version)
             and records_version not in {"mas-evidence-batch-records/1.0",
                 "mas-evidence-batch-records/1.1", "mas-evidence-batch-records/1.2"},
             "MATERIAL_DISTINCT_CANONICAL_RECORDS_VERSION_REQUIRED")
        need(all(callable(port) for port in (prepare_package, verify_carryforward, replay_current, read_field)),
             "MATERIAL_SELECTED_OWNER_CODE_PORTS_REQUIRED")
        self.manifest_schema,self.validation_rule=manifest_schema,validation_rule
        self.records_version = records_version
        self._prepare, self._verify = prepare_package, verify_carryforward
        self.replay_current, self.read_field = replay_current, read_field
        need(read_fields is None or callable(read_fields), "MATERIAL_BATCH_READER_PORT_REQUIRED")
        self.read_fields = read_fields

    def prepare(self, raw, *, manifest_raw, manifest, records, reviews, members):
        self.replay_current()
        need((manifest.get("mode_id") == "material_mode" if self.manifest_schema=="mas-evidence-batch/1.0" else
              manifest.get("schema_version")==self.manifest_schema and "mode_id" not in manifest)
             and manifest["producer_domain"] == "construction_options_library"
             and records.get("schema_version") == self.records_version,
             "MATERIAL_SELECTED_CANONICAL_NAMESPACE_REQUIRED")
        need("identity_migration" not in records,
             "MATERIAL_LEGACY_MAP_IS_AUDIT_ONLY")
        closure = {document(meta)["sha256"]: body for meta, body in members}
        by_path = {document(meta)["path"]: body for meta, body in members}

        def read_attachment(ref):
            need(type(ref) is dict and set(ref) == {"sha256", "bytes"}
                 and type(ref["bytes"]) is int and ref["sha256"] in closure,
                 "MATERIAL_LOCAL_CANONICAL_EVIDENCE_REQUIRED")
            body = closure[ref["sha256"]]
            need(len(body) == ref["bytes"] and sha(body) == ref["sha256"],
                 "MATERIAL_LOCAL_CANONICAL_EVIDENCE_CHANGED")
            return body

        normal3=self.manifest_schema=="mas-evidence-batch/1.1"
        files={"manifest.json":manifest_raw,**by_path}
        prepared = self._prepare(raw, manifest=manifest, records=records, reviews=reviews,
                                 read_attachment=read_attachment, **({"files":files} if normal3 else {}))
        need(type(prepared) is PreparedPackage and prepared.raw == raw
             and prepared.manifest_raw == manifest_raw and prepared.reviews_raw == by_path["reviews.json"]
             and prepared.members == members and not prepared.external_refs,
             "MATERIAL_EXACT_LOCAL_PREPARED_PACKAGE_REQUIRED")
        identity = {"mode_id":"material_mode",**{key: manifest[key] for key in ("producer_domain", "package_id", "package_version")}}
        need(prepared.identity == canonical(identity)
             and type(prepared.records) is tuple
             and len(prepared.records) == len(manifest["records"]) > 0,
             "MATERIAL_EXACT_CANONICAL_PACKAGE_IDENTITY_REQUIRED")
        seen = set()
        for index, (item, selected) in enumerate(zip(prepared.records, manifest["records"])):
            public=selected["record_ref"]
            ref = record_ref({"mode_id":"material_mode",**public} if normal3 else public)
            key = canonical(ref)
            need(type(item) is PreparedRecord and key not in seen,
                 "MATERIAL_UNIQUE_IMMUTABLE_RECORD_REQUIRED")
            seen.add(key)
            need(ref["mode_id"] == "material_mode"
                 and ref["producer_domain"] == "construction_options_library"
                 and ref["source_schema_version"] == self.validation_rule
                 and re.fullmatch(r"[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-[0-9]{3,}", ref["permanent_id"])
                 and not ref["permanent_id"].startswith(("M-", "C-")),
                 "MATERIAL_PUBLIC_CANONICAL_RECORD_REQUIRED")
            row = document(item.raw)
            need(item.identity == canonical({key: value for key, value in ref.items() if key != "sha256"})
                 and sha(item.raw) == ref["sha256"] and canonical(row) == item.raw
                 and row.get("record_id") == selected["record_id"]
                 and selected["json_pointer"] == "/records/" + str(index)
                 and row == records["records"][index] and item.format == manifest["schema_version"]
                 and row.get("category") == "common_fact"
                 and all(row.get(key) == ref[key] for key in
                         ("permanent_id", "record_version", "source_schema_version"))
                 and all(member in members for member in item.members),
                 "MATERIAL_CANONICAL_RECORD_OR_LOCAL_MEMBERS_CHANGED")
        report = document(prepared.validation_raw)
        need(set(report) == {"rule_version", "status", "known_missing", "limits"}
             and report["rule_version"] == self.validation_rule and report["status"] in ("valid", "incomplete")
             and type(report["known_missing"]) is list and type(report["limits"]) is list,
             "MATERIAL_SELECTED_CANONICAL_STATIC_RULE_REQUIRED")
        # The genuine issuer/NR/Source verifier is Owner-selected code, not a
        # package boolean or a new signature fabricated by this adapter.
        verdict = self._verify(manifest=manifest, records=records, reviews=reviews,
                               read_attachment=read_attachment, **({"raw":raw} if normal3 else {}))
        need(verdict is not False, "MATERIAL_OWNER_CARRYFORWARD_REFUSED")
        self.replay_current()
        return prepared
