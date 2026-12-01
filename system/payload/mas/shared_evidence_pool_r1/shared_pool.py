"""Installer-configured evidence SQLite; never the project result Store.

The existing upload Owner injects its guard and SharedResourceBroker. Import
commits are recoverable independently of project-Store binding. Compute opens
read-only connections and never receives the writer connection.
"""
import json
from pathlib import Path
import sqlite3
import base64
import threading

from .batch_contract import (MODES, PreparedPackage, canonical, digest, document, need,
                            member_path, record_ref, sha, text)
from .equivalence import prove_transport_equivalence

CONFIG = "mas-shared-evidence-pool-config/1.0"
DB_SCHEMA = "mas-shared-evidence-pool/2.1"
PREVIOUS_DB_SCHEMA = "mas-shared-evidence-pool/2.0"
_DDL = """
CREATE TABLE metadata(key TEXT PRIMARY KEY, value BLOB NOT NULL);
CREATE TABLE installer_bootstrap(operation_id TEXT PRIMARY KEY, receipt BLOB NOT NULL);
CREATE TABLE blobs(sha256 TEXT PRIMARY KEY, raw BLOB NOT NULL);
CREATE TABLE packages(identity BLOB PRIMARY KEY, archive_sha TEXT NOT NULL, manifest_sha TEXT NOT NULL,
 reviews_sha TEXT NOT NULL, validation_sha TEXT NOT NULL, mode_id TEXT NOT NULL);
CREATE TABLE records(identity BLOB PRIMARY KEY, content_sha TEXT NOT NULL, format TEXT NOT NULL,
 validation_sha TEXT NOT NULL, mode_id TEXT NOT NULL);
CREATE TABLE representations(identity BLOB NOT NULL, content_sha TEXT NOT NULL, format TEXT NOT NULL,
 validation_sha TEXT NOT NULL, PRIMARY KEY(identity,content_sha));
CREATE TABLE representation_equivalence(identity BLOB NOT NULL, legacy_sha TEXT NOT NULL, batch_sha TEXT NOT NULL,
 proof_sha TEXT NOT NULL, PRIMARY KEY(identity,legacy_sha,batch_sha));
CREATE TABLE record_members(identity BLOB NOT NULL, content_sha TEXT NOT NULL, member_sha TEXT NOT NULL, metadata BLOB NOT NULL,
 PRIMARY KEY(identity,content_sha,member_sha,metadata));
CREATE TABLE package_records(package_identity BLOB NOT NULL, record_identity BLOB NOT NULL, content_sha TEXT NOT NULL,
 member_record_id TEXT NOT NULL, PRIMARY KEY(package_identity,member_record_id));
CREATE TABLE package_members(package_identity BLOB NOT NULL, member_sha TEXT NOT NULL, metadata BLOB NOT NULL,
 PRIMARY KEY(package_identity,metadata));
CREATE TABLE operations(mode_id TEXT NOT NULL, request_id TEXT NOT NULL, request BLOB NOT NULL, response BLOB NOT NULL,
 PRIMARY KEY(mode_id,request_id));
CREATE TABLE validity(identity BLOB NOT NULL, revision INTEGER NOT NULL, status TEXT NOT NULL,
 reason TEXT NOT NULL, operation_id TEXT NOT NULL, PRIMARY KEY(identity,revision));
CREATE TABLE static_validations(identity BLOB NOT NULL, content_sha TEXT NOT NULL, rule_version TEXT NOT NULL, validation_sha TEXT NOT NULL,
 PRIMARY KEY(identity,content_sha,rule_version));
CREATE TABLE changes(revision INTEGER PRIMARY KEY AUTOINCREMENT, mode_id TEXT NOT NULL, operation_id TEXT NOT NULL);
"""


INDEX_DDL = """CREATE TABLE IF NOT EXISTS canonical_lookup(
 identity BLOB NOT NULL,content_sha TEXT NOT NULL,kind TEXT NOT NULL,slot TEXT NOT NULL,
 profile TEXT NOT NULL,use_id TEXT NOT NULL,facet TEXT NOT NULL,module TEXT NOT NULL,field_id TEXT NOT NULL,
 descriptor BLOB NOT NULL,PRIMARY KEY(identity,content_sha,kind,profile,use_id,facet,module,field_id,descriptor));"""


def _config(config):
    need(type(config) is dict and set(config) == {"schema_version", "pool_id", "data_root", "database_name"}
         and config["schema_version"] == CONFIG, "POOL_INSTALLER_CONFIG_REQUIRED")
    text(config["pool_id"])
    root = Path(config["data_root"])
    name = config["database_name"]
    need(root.is_absolute() and root.is_dir() and type(name) is str and name not in ("", ".", "..")
         and Path(name).name == name and not any(c in name for c in "\\/:"), "POOL_INSTALLER_EXISTING_ROOT_AND_FILENAME_REQUIRED")
    path = root.resolve() / name
    member_path(name)
    need(not path.is_symlink() and path.resolve().parent == root.resolve(), "POOL_DATABASE_PATH_ESCAPES_INSTALLER_ROOT")
    # The installer/native owner must retain root/file identity for the actual
    # deployment. This pure module does not replace that existing authority.
    return path, config["pool_id"]


def _identity(ref):
    record_ref(ref)
    return canonical({key: value for key, value in ref.items() if key != "sha256"})


def _read_blob(db, expected):
    row = db.execute("SELECT raw FROM blobs WHERE sha256=?", (digest(expected),)).fetchone()
    need(row is not None and type(row[0]) is bytes and sha(row[0]) == expected, "POOL_EXACT_STORED_BYTES_CHANGED")
    return row[0]


def _metadata(db, pool_id):
    rows = dict(db.execute("SELECT key,value FROM metadata"))
    need(rows in ({"schema_version": v.encode(), "pool_id": pool_id.encode("utf-8")} for v in (DB_SCHEMA,PREVIOUS_DB_SCHEMA)), "POOL_DATABASE_IDENTITY_OR_SCHEMA_CHANGED")


def _library_kind(db, manifest, archive_sha):
    version = manifest.get('schema_version')
    if version in ('mas-evidence-batch/1.1', 'mas-evidence-batch/1.2'):
        return 'materials'
    if version == 'mas-service-package/1.0':
        return manifest['package_kind']
    from .internal_removal_package_r1 import compatible
    if compatible(manifest):
        # A seed receipt is historical evidence. Only explicit upload can adopt it again.
        uploaded = db.execute("SELECT 1 FROM operations WHERE json_extract(request,'$.operation')='import' "
            "AND json_extract(request,'$.archive_sha256')=? "
            "AND json_extract(request,'$.original_request_metadata.command.schema_version') IN "
            "('mas-user-data-package-upload/1.1','mas-user-data-package-upload/1.2') LIMIT 1", (archive_sha,)).fetchone()
        return 'removal_disposal' if uploaded else None
    return None


class PoolReader:
    @classmethod
    def metadata(cls, config):
        """Original metadata/creator reads have no assessment Mode."""
        return cls(config, mode_id=None)

    def __init__(self, config, *, mode_id):
        need(mode_id is None or mode_id in MODES, "POOL_EXPLICIT_MODE_REQUIRED")
        path, self.pool_id = _config(config)
        self.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, isolation_level=None)
        try:
            self.db.execute("PRAGMA query_only=ON")
            _metadata(self.db, self.pool_id)
        except BaseException:
            self.db.close()
            raise
        self.mode_id = mode_id

    def close(self):
        self.db.close()

    def _record(self, ref):
        identity = _identity(ref)
        builtin_metadata = (self.mode_id is None and ref.get('source_schema_version') in (
            'mas-scaffold-study-kit/1.0','mas-lcc-service-price-fact/1.0','mas-lcc-service-use/1.1')
            and ref.get('producer_domain') == 'construction_options_library' and ref.get('mode_id') == 'material_mode')
        uploaded_service = (self.mode_id is None and ref.get('source_schema_version') in (
            'mas-scaffold-kit/1.1', 'mas-removal-disposal-service/1.0') and ref.get('mode_id') == 'material_mode')
        need(ref["mode_id"] == self.mode_id or builtin_metadata or uploaded_service, "POOL_CROSS_MODE_READ_REFUSED")
        row = self.db.execute("SELECT p.content_sha,p.format,p.validation_sha FROM representations p JOIN records r "
                              "ON r.identity=p.identity WHERE p.identity=? AND p.content_sha=? AND r.mode_id=?",
                              (identity, ref["sha256"], ref["mode_id"])).fetchone()
        need(row is not None and row[0] == ref["sha256"], "POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED")
        return identity, row

    def get_record(self, ref, *, rule_version=None, include_provenance=True):
        identity, row = self._record(ref)
        raw = _read_blob(self.db, row[0])
        validation_sha = row[2]
        if rule_version is not None:
            text(rule_version)
            selected = self.db.execute("SELECT validation_sha FROM static_validations WHERE identity=? AND content_sha=? AND rule_version=?",
                                       (identity, ref["sha256"], rule_version)).fetchone()
            need(selected is not None, "POOL_SELECTED_VALIDATION_RULE_NOT_EVALUATED")
            validation_sha = selected[0]
        validation = _read_blob(self.db, validation_sha)
        packages = self.db.execute("SELECT p.identity,p.archive_sha,p.reviews_sha FROM packages p JOIN package_records r "
                                  "ON p.identity=r.package_identity WHERE r.record_identity=? AND r.content_sha=? ORDER BY p.identity",
                                  (identity, ref["sha256"])).fetchall() if include_provenance else []
        return {"record_ref": document(canonical(ref)), "raw": raw, "record": document(raw), "format": row[1],
                "validation": document(validation), "validation_ref": {"sha256": validation_sha, "bytes": len(validation)},
                "members": [document(meta) for (meta,) in self.db.execute(
                    "SELECT metadata FROM record_members WHERE identity=? AND content_sha=? ORDER BY metadata", (identity, ref["sha256"]))],
                "packages": [{"identity": document(package), "archive_sha256": archive,
                              "reviews_raw": _read_blob(self.db, review)} for package, archive, review in packages],
                "equivalence_proofs": [_read_blob(self.db, proof) for (proof,) in self.db.execute(
                    "SELECT proof_sha FROM representation_equivalence WHERE identity=? AND (legacy_sha=? OR batch_sha=?)",
                    (identity, ref["sha256"], ref["sha256"]))],
                "scientific_ready": False, "runtime_admission_created": False}

    def accepted_packages(self):
        rows=self.db.execute('SELECT identity,manifest_sha,archive_sha FROM packages WHERE mode_id=? ORDER BY identity',(self.mode_id,)).fetchall()
        result=[]
        for raw_identity,manifest_sha,archive_sha in rows:
            identity=document(raw_identity);manifest=document(_read_blob(self.db,manifest_sha))
            if manifest.get('schema_version') not in ('mas-evidence-batch/1.1','mas-evidence-batch/1.2'):continue
            refs=[dict(mode_id=self.mode_id,**d['record_ref']) for d in manifest['records']]
            states=[self.get_validity(ref) for ref in refs]
            maturity=({'evidence_maturity':'user_provided','formal_review_status':'not_independently_verified'}
                      if manifest['schema_version']=='mas-evidence-batch/1.2' else {})
            result.append(dict(package_ref={k:identity[k] for k in ('producer_domain','package_id','package_version')},
                label=identity['package_id']+' '+identity['package_version'],archive_sha256=archive_sha,
                manifest_sha256=manifest_sha,record_count=len(refs),source_import_status='committed',
                validity='active' if all(v['status']=='active' for v in states) else 'contains_inactive_records',
                scientific_admission_created=False,**maturity))
        return result

    def package_evidence(self, package):
        """Exact original import documents for an explicitly selected package."""
        need(type(package) is dict and set(package)=={'producer_domain','package_id','package_version'},
             'POOL_EXPLICIT_RELEASE_LOOKUP_REQUIRED')
        for value in package.values():text(value)
        row=self.db.execute('SELECT archive_sha,manifest_sha,reviews_sha FROM packages WHERE identity=? AND mode_id=?',
            (canonical(dict(mode_id=self.mode_id,**package)),self.mode_id)).fetchone()
        need(row is not None,'POOL_EXACT_PACKAGE_NOT_FOUND')
        manifest_raw=_read_blob(self.db,row[1]);reviews_raw=_read_blob(self.db,row[2])
        return dict(package_ref=document(canonical(package)),archive_sha256=row[0],
            manifest=document(manifest_raw),reviews=document(reviews_raw),
            manifest_ref=dict(bytes=len(manifest_raw),sha256=row[1]),
            reviews_ref=dict(bytes=len(reviews_raw),sha256=row[2]))

    def lookup(self, ref=None, *, package=None, kind=None, slot=None, source_profile_id=None, use_id=None, facet=None, module=None, limit=1024):
        need(type(limit) is int and 0<limit<=4096,'POOL_LOOKUP_LIMIT_REQUIRED')
        need(ref is not None or package is not None,'POOL_EXACT_LOOKUP_SCOPE_REQUIRED')
        exists=self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='canonical_lookup'").fetchone()
        need(exists is not None,'POOL_NORMAL3_LOOKUP_INDEX_NOT_IMPORTED')
        clauses=[];args=[]
        if ref is not None:
            self._record(ref);clauses.extend(('x.identity=?','x.content_sha=?'));args.extend((_identity(ref),ref['sha256']))
        if package is not None:
            need(type(package) is dict and set(package)=={'producer_domain','package_id','package_version'},'POOL_EXPLICIT_RELEASE_LOOKUP_REQUIRED')
            identity=canonical(dict(mode_id=self.mode_id,**package))
            clauses.append('EXISTS(SELECT 1 FROM package_records p WHERE p.package_identity=? AND p.record_identity=x.identity AND p.content_sha=x.content_sha)');args.append(identity)
        for column,value in [('kind',kind),('slot',slot),('profile',source_profile_id),('use_id',use_id),('facet',facet),('module',module)]:
            if value is not None:text(value);clauses.append('x.'+column+'=?');args.append(value)
        rows=self.db.execute('SELECT x.descriptor FROM canonical_lookup x WHERE '+' AND '.join(clauses)+' ORDER BY x.identity,x.profile,x.use_id,x.facet,x.module,x.field_id LIMIT ?',(*args,limit+1)).fetchall()
        need(len(rows)<=limit,'POOL_LOOKUP_RESULT_LIMIT_EXCEEDED')
        return [document(row[0]) for row in rows]

    def get_member(self, ref, member_sha256):
        identity, _ = self._record(ref)
        digest(member_sha256)
        need(self.db.execute("SELECT 1 FROM record_members WHERE identity=? AND content_sha=? AND member_sha=?",
                             (identity, ref["sha256"], member_sha256)).fetchone() is not None, "POOL_EXACT_RECORD_MEMBER_NOT_FOUND")
        return _read_blob(self.db, member_sha256)

    def get_attachment(self, sha256):
        digest(sha256)
        need(self.db.execute("SELECT 1 FROM package_members m JOIN packages p ON p.identity=m.package_identity "
                             "WHERE m.member_sha=? AND p.mode_id=? LIMIT 1", (sha256, self.mode_id)).fetchone() is not None,
             "POOL_ATTACHMENT_NOT_ACCESSIBLE_IN_MODE")
        return _read_blob(self.db, sha256)

    def get_package_attachment(self, *, producer_domain, package_id, package_version, member_sha256):
        identity = {"mode_id": self.mode_id, "producer_domain": producer_domain,
                    "package_id": package_id, "package_version": package_version}
        for value in identity.values():
            text(value)
        digest(member_sha256)
        need(self.db.execute("SELECT 1 FROM package_members WHERE package_identity=? AND member_sha=?",
                             (canonical(identity), member_sha256)).fetchone() is not None,
             "POOL_EXACT_PACKAGE_ATTACHMENT_NOT_FOUND")
        return _read_blob(self.db, member_sha256)

    def get_validity(self, ref):
        # Deliberately read on every use; adapter caches may not cache this.
        identity, _ = self._record(ref)
        row = self.db.execute("SELECT revision,status,reason FROM validity WHERE identity=? ORDER BY revision DESC LIMIT 1",
                              (identity,)).fetchone()
        need(row is not None, "POOL_CURRENT_VALIDITY_REQUIRED")
        return {"record_ref": document(canonical(ref)), "revision": row[0], "status": row[1], "reason": row[2],
                "scientific_use_admission": False}

    def recover_import(self, request_id):
        text(request_id)
        row = self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND request_id=?", (self.mode_id, request_id)).fetchone()
        need(row is None or document(row[0])["operation"] == "import", "POOL_OPERATION_IS_NOT_AN_IMPORT")
        return None if row is None else document(row[1])

    def recover_installer_bootstrap(self, operation_id):
        text(operation_id)
        need(self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='installer_bootstrap'").fetchone() is not None,
             "POOL_ORIGINAL_BOOTSTRAP_RECEIPT_SCHEMA_UNAVAILABLE")
        row = self.db.execute("SELECT receipt FROM installer_bootstrap WHERE operation_id=?", (operation_id,)).fetchone()
        return None if row is None else document(row[0])

    def get_revision(self):
        return self.db.execute("SELECT COALESCE(MAX(revision),0) FROM changes WHERE mode_id=?", (self.mode_id,)).fetchone()[0]

    def resolve_registered_record(self, *, producer_domain, package_id, package_version, member_record_id, member_sha256):
        # Original exact locator, now a join: no original_raw, ZIP or directory.
        identity = canonical({"mode_id": self.mode_id, "producer_domain": producer_domain,
                              "package_id": package_id, "package_version": package_version})
        row = self.db.execute("SELECT r.identity,p.content_sha FROM package_records p JOIN records r "
                              "ON r.identity=p.record_identity WHERE p.package_identity=? AND p.member_record_id=?",
                              (identity, member_record_id)).fetchone()
        need(row is not None, "POOL_EXACT_REGISTERED_RECORD_NOT_FOUND")
        ref = {**document(row[0]), "sha256": row[1]}
        value = self.get_record(ref)
        package = self.db.execute("SELECT manifest_sha,archive_sha FROM packages WHERE identity=?", (identity,)).fetchone()
        manifest = document(_read_blob(self.db, package[0]))
        if value["format"] == "mas-user-data-package/1.0":
            descriptor = value["record"]["record"]
            source_package = manifest["source_package"]
            logical_record_id = "mas-user-data-package:sha256:" + sha(canonical({"mode_id": self.mode_id,
                                 "package_id": package_id, "package_version": package_version}))
        else:
            body = value["record"]
            descriptor = {"record_id": body["record_id"], "mode_id": self.mode_id,
                          **{key: body[key] for key in ("permanent_id", "record_version", "source_schema_version")}}
            source_package = {"producer_domain": producer_domain, "schema_version": manifest["schema_version"],
                              "id": package_id, "version": package_version}
            logical_record_id = "mas-shared-evidence-representation:sha256:" + ref["sha256"]
        members = [document(meta) for (meta,) in self.db.execute(
            "SELECT metadata FROM package_members WHERE package_identity=? AND member_sha=?", (identity, member_sha256))]
        need(len(members) <= 1 and (value["format"] != "mas-user-data-package/1.0" or len(members) == 1),
             "POOL_EXACT_REGISTERED_MEMBER_METADATA_AMBIGUOUS_OR_MISSING")
        return {"record_ref": ref, "raw": self.get_member(ref, member_sha256), "record": descriptor,
                "source_package": source_package, "source_ref": {"owning_store": "shared_evidence_pool",
                    "record_id": logical_record_id, "record_id_role": "preserved_transport_logical_identity_not_project_record_claim",
                    "package_identity": document(identity), "archive_sha256": package[1],
                    "member_record_id": member_record_id, "member": members[0] if members else None,
                    "member_role": "exact_declared_archive_member" if members else "exact_previously_imported_pool_reference"},
                "scientific_ready": False, "runtime_admission_created": False}

    def registered_record_ref(self, *, producer_domain, package_id, package_version, member_record_id, member_sha256):
        identity = canonical({"mode_id": self.mode_id, "producer_domain": producer_domain,
                              "package_id": package_id, "package_version": package_version})
        row = self.db.execute("SELECT record_identity,content_sha FROM package_records WHERE package_identity=? AND member_record_id=?",
                              (identity, member_record_id)).fetchone()
        if row is None:
            return None
        digest(member_sha256)
        need(self.db.execute("SELECT 1 FROM record_members WHERE identity=? AND content_sha=? AND member_sha=?",
                             (row[0], row[1], member_sha256)).fetchone() is not None, "POOL_EXACT_RECORD_MEMBER_NOT_FOUND")
        return {**document(row[0]), "sha256": row[1]}

    def source_record_ref(self, *, producer_domain, source_schema_version, permanent_id, record_version, member_sha256):
        """Exact identity/member-link join; locating a ref never loads its bytes."""
        identity = {"mode_id": self.mode_id, "producer_domain": producer_domain,
                    "source_schema_version": source_schema_version, "permanent_id": permanent_id,
                    "record_version": record_version}
        for value in identity.values():
            text(value)
        digest(member_sha256)
        key = canonical(identity)
        rows = self.db.execute("SELECT DISTINCT p.content_sha,p.format FROM representations p JOIN records r ON r.identity=p.identity "
                               "JOIN record_members m ON m.identity=p.identity AND m.content_sha=p.content_sha "
                               "WHERE r.identity=? AND r.mode_id=? AND m.member_sha=?",
                               (key, self.mode_id, member_sha256)).fetchall()
        need(bool(rows), "POOL_EXACT_SOURCE_IDENTITY_MEMBER_NOT_FOUND")
        if len(rows) == 1:
            selected = rows[0][0]
        else:
            legacy = [row[0] for row in rows if row[1] == "mas-user-data-package/1.0"]
            need(len(legacy) == 1 and all(row[0] == legacy[0] or self.db.execute(
                "SELECT 1 FROM representation_equivalence WHERE identity=? AND legacy_sha=? AND batch_sha=?",
                (key, legacy[0], row[0])).fetchone() is not None for row in rows), "POOL_EXACT_REPRESENTATION_SELECTION_AMBIGUOUS")
            selected = legacy[0]  # Explicit original-payload role, after proven equivalence; never chronology.
        return {**identity, "sha256": selected}

    def resolve_source_member(self, **selection):
        ref = self.source_record_ref(**selection)
        value = self.get_record(ref)
        return {**value, "raw": self.get_member(ref, selection["member_sha256"]),
                "member_sha256": selection["member_sha256"]}


    def _selected_service_package(self, release_ref, package_kind, *, historical=False):
        """Resolve the selected package once; no search of other package facts."""
        from .uploaded_service_package_r1 import SCHEMA, RULE, KINDS
        need(package_kind in KINDS and type(release_ref) is dict and set(release_ref) == {
            'producer_domain', 'package_id', 'package_version', 'archive_sha256', 'manifest_sha256'},
            'POOL_EXACT_SELECTED_SERVICE_PACKAGE_REQUIRED')
        for key in ('producer_domain', 'package_id', 'package_version'):
            text(release_ref[key])
        identity = canonical(dict(mode_id='material_mode', **{key: release_ref[key]
            for key in ('producer_domain', 'package_id', 'package_version')}))
        row = self.db.execute('SELECT archive_sha,manifest_sha FROM packages WHERE identity=?', (identity,)).fetchone()
        need(row == (release_ref['archive_sha256'], release_ref['manifest_sha256']),
             'POOL_EXACT_LIBRARY_RELEASE_NOT_FOUND_OR_CHANGED')
        manifest = document(_read_blob(self.db, row[1]))
        need(_library_kind(self.db, manifest, row[0]) == package_kind,
             'POOL_SELECTED_SERVICE_PACKAGE_KIND_MISMATCH')
        legacy = manifest.get('schema_version') != SCHEMA
        if legacy:
            from .internal_removal_package_r1 import RULE as validation_rule, FAMILIES
        else:
            validation_rule, FAMILIES = RULE, (KINDS[package_kind],)
        status = self.db.execute("SELECT response FROM operations WHERE mode_id='material_mode' "
            "AND json_extract(request,'$.operation')='library_availability' "
            "AND json_extract(request,'$.package_identity')=? ORDER BY rowid DESC LIMIT 1",
            (identity.decode('utf-8'),)).fetchone()
        need(type(historical) is bool, 'POOL_HISTORICAL_READ_CONTEXT_REQUIRED')
        need(historical or status is None or document(status[0])['library_status'] == 'available', 'POOL_SELECTED_PACKAGE_RETIRED')
        return identity, legacy, validation_rule, FAMILIES

    def service_package_validation(self, release_ref, *, package_kind):
        identity, _, _, families = self._selected_service_package(release_ref, package_kind)
        result, gaps = [], []
        for raw_ref, content_sha in self.db.execute('SELECT record_identity,content_sha FROM package_records '
                                                  'WHERE package_identity=? ORDER BY record_identity', (identity,)):
            ref = dict(document(raw_ref), sha256=content_sha)
            need(ref['source_schema_version'] in families, 'POOL_SERVICE_MEMBER_SCHEMA_CONFLICT')
            public = {key:value for key,value in ref.items() if key != 'mode_id'}
            validity = self.get_validity(ref)
            if validity['status'] != 'active':
                gaps.append(dict(record_ref=public, reason='POOL_SELECTED_SERVICE_MEMBER_REVOKED', validity=validity))
            else:
                result.append(public)
        return dict(record_refs=result, gaps=gaps)

    def selected_service_refs(self, release_ref, *, package_kind):
        return self.service_package_validation(release_ref, package_kind=package_kind)['record_refs']

    def _service_record(self, ref, legacy, validation_rule, families):
        need(ref['source_schema_version'] in families, 'POOL_SERVICE_MEMBER_SCHEMA_CONFLICT')
        validity = self.get_validity(ref)
        need(validity['status'] == 'active', 'POOL_SELECTED_SERVICE_MEMBER_REVOKED')
        loaded = self.get_record(ref, rule_version=validation_rule, include_provenance=False)
        need(self.get_validity(ref) == validity, 'POOL_SERVICE_VALIDITY_CHANGED_DURING_READ')
        extra = {}
        if not legacy and ref['source_schema_version'] == 'mas-removal-disposal-service/1.0':
            data = loaded['record']['data']
            refs = data['source'].get('evidence_refs', [])
            typed_scopes = {(row['use_id'], row['use_version']) for row in
                            data.get('condition_rules', {}).get('uses', []) if 'scope' in row}
            needs_legacy_scope = any((use['use_id'], use['use_version']) not in typed_scopes for use in data['uses'])
            if (needs_legacy_scope and data['uses'] and len(refs) == 1
                    and refs[0]['record_id'] == 'SIRADOS:' + data['source']['original_id']):
                raw = self.get_member(ref, refs[0]['sha256'])
                evidence = document(raw) if raw.lstrip().startswith(b'{') else {}
                early = evidence.get('early_estimate') if evidence.get('schema_version') == 'mas-removal-source-work-scope/1.0' else None
                rules = early.get('role_material_rules') if isinstance(early, dict) else None
                if isinstance(rules, dict) and rules and evidence.get('position') == data['source']['original_id']:
                    extra['role_material_rules'] = rules
                if early is not None and evidence.get('position') == data['source']['original_id']:
                    review = evidence.get('conditional_method_review') or {}
                    if isinstance(review, dict) and isinstance(review.get('condition_evidence'), dict):
                        extra['source_condition_text'] = review['condition_evidence']
        return dict(record_ref={key:value for key,value in ref.items() if key != 'mode_id'},
                    data=loaded['record'] if legacy else loaded['record']['data'],
                    validation_rule=validation_rule, validation_ref=loaded['validation_ref'],
                    **({'legacy_service_record': True, 'members': loaded['members']} if legacy else extra))

    def get_selected_service_record(self, release_ref, *, package_kind, record_ref, historical=False):
        identity, legacy, rule, families = self._selected_service_package(release_ref, package_kind, historical=historical)
        ref = dict(record_ref, mode_id='material_mode')
        key = _identity(ref)
        need(self.db.execute('SELECT 1 FROM package_records WHERE package_identity=? AND record_identity=? AND content_sha=?',
             (identity, key, ref['sha256'])).fetchone() is not None, 'POOL_SERVICE_NOT_IN_SELECTED_PACKAGE')
        return self._service_record(ref, legacy, rule, families)

    def selected_service_records(self, release_ref, *, package_kind, include_gaps=False):
        """Batch preparation reads each exact selected member once."""
        need(type(include_gaps) is bool, 'POOL_SERVICE_GAP_VIEW_BOOLEAN_REQUIRED')
        identity, legacy, rule, families = self._selected_service_package(release_ref, package_kind)
        result, gaps = [], []
        for raw_ref, content_sha in self.db.execute('SELECT record_identity,content_sha FROM package_records '
                'WHERE package_identity=? ORDER BY record_identity', (identity,)):
            ref = dict(document(raw_ref), sha256=content_sha)
            validity = self.get_validity(ref)
            if validity['status'] == 'active':
                result.append(self._service_record(ref, legacy, rule, families))
            else:
                gaps.append(dict(record_ref={key:value for key,value in ref.items() if key != 'mode_id'},
                    reason='POOL_SELECTED_SERVICE_MEMBER_REVOKED', validity=validity))
        return dict(records=result, gaps=gaps) if include_gaps else result

    def builtin_service_refs(self, archive_sha256):
        """Exact original built-in import outcome; no package/library traversal."""
        digest(archive_sha256)
        row = self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND request_id=?",
            ('material_mode', 'installation-builtin:' + archive_sha256)).fetchone()
        if row is None:
            return []
        request, receipt = document(row[0]), document(row[1])
        need(request['operation'] == 'import' and request['archive_sha256'] == archive_sha256
             and receipt['archive_sha256'] == archive_sha256 and receipt['pool_id'] == self.pool_id,
             'BUILTIN_SERVICE_EXACT_IMPORT_RECEIPT_CHANGED')
        from .internal_removal_package_r1 import FAMILIES
        refs = receipt['record_refs']
        need(type(refs) is list and 0 < len(refs) <= 256, 'BUILTIN_SERVICE_RECORD_BUDGET_REQUIRED')
        for ref in refs:
            need(ref['producer_domain'] == 'construction_options_library'
                 and ref['source_schema_version'] in FAMILIES, 'BUILTIN_SERVICE_RECORD_FAMILY_CHANGED')
        return refs

    def builtin_scaffold_refs(self, *, limit=128):
        from .builtin_scaffold_data import SCHEMA
        need(type(limit) is int and 0 < limit <= 128, 'POOL_BUILTIN_SCAFFOLD_LIMIT_REQUIRED')
        rows = self.db.execute("SELECT r.identity,r.content_sha FROM records r JOIN static_validations v "
            "ON v.identity=r.identity AND v.content_sha=r.content_sha JOIN validity s ON s.identity=r.identity "
            "WHERE r.mode_id=? AND v.rule_version=? AND s.status='active' ORDER BY r.identity LIMIT ?",
            ('material_mode' if self.mode_id is None else self.mode_id, SCHEMA, limit + 1)).fetchall()
        need(len(rows) <= limit, 'POOL_BUILTIN_SCAFFOLD_RESULT_LIMIT_EXCEEDED')
        return [{**document(identity), 'sha256': content} for identity, content in rows]


class PoolWriter:
    """Construct/call on the existing importer broker's original writer thread.

    authorize(action, pool_id) is the original Owner/installer identity guard,
    not a boolean in a data package. SQLite serializes each importer commit.
    """
    def __init__(self, config, *, shared_broker, authorize, create=False, native_created_empty=False):
        self.broker, self.authorize = shared_broker, authorize
        path, self.pool_id = _config(config)
        self._guard("open_shared_evidence_importer")
        need(type(create) is bool, "POOL_EXPLICIT_CREATE_BOOLEAN_REQUIRED")
        existed = path.exists()
        need(type(native_created_empty) is bool, "POOL_EXPLICIT_NATIVE_EMPTY_FLAG_REQUIRED")
        if native_created_empty:
            need(create and existed and path.stat().st_size == 0, "POOL_ORIGINAL_NATIVE_EMPTY_DATABASE_REQUIRED")
            self._guard("initialize_original_native_created_empty_schema")
        need(existed or create, "POOL_INSTALLER_DATABASE_NOT_CREATED")
        self.db = sqlite3.connect(path.as_uri() + ("?mode=rwc" if create else "?mode=rw"), uri=True, isolation_level=None)
        try:
            if existed and not native_created_empty:
                _metadata(self.db, self.pool_id)
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA journal_mode=WAL")
            if not existed or native_created_empty:
                # Atomic schema creation, no overwrite or migration of an old DB.
                self.db.executescript("BEGIN IMMEDIATE;" + _DDL)
                self.db.executemany("INSERT INTO metadata VALUES(?,?)", [("schema_version", DB_SCHEMA.encode()),
                                      ("pool_id", self.pool_id.encode("utf-8"))])
                self.db.commit()
            _metadata(self.db, self.pool_id)
        except BaseException:
            self.db.rollback()
            self.db.close()
            raise

    def library_inventory(self):
        """Small retained-package metadata projection; never parse material facts."""
        self._guard('read_shared_evidence')
        result = []
        for raw_identity, archive_sha, manifest_sha in self.db.execute(
                'SELECT identity,archive_sha,manifest_sha FROM packages ORDER BY identity'):
            manifest = document(_read_blob(self.db, manifest_sha))
            package_kind = _library_kind(self.db, manifest, archive_sha)
            if package_kind is None:
                continue
            identity = document(raw_identity)
            public = {key:identity[key] for key in ('producer_domain', 'package_id', 'package_version')}
            ref = dict(public, archive_sha256=archive_sha, manifest_sha256=manifest_sha)
            status = self._library_status(raw_identity, identity['mode_id'])
            removal_counts = {}
            if package_kind == 'removal_disposal':
                from .internal_removal_package_r1 import compatible, FAMILIES
                if compatible(manifest):
                    formats = [row.get('source_schema_version') for row in manifest['records']]
                    removal_counts = {'price_record_count': formats.count(FAMILIES[0]),
                                      'service_use_count': formats.count(FAMILIES[1])}
            result.append(dict(release_ref=ref, label=public['package_id'] + ' ' + public['package_version'],
                record_count=len(manifest['records']), status=status, package_kind=package_kind,
                **removal_counts,
                **self._library_presentation(raw_identity, identity['mode_id']),
                evidence_maturity='user_provided' if manifest['schema_version'] in ('mas-evidence-batch/1.2','mas-service-package/1.0') else 'retained_source_evidence'))
        return result

    def library_revision(self):
        self._guard('read_shared_evidence')
        return self.db.execute('SELECT COALESCE(MAX(revision),0) FROM changes').fetchone()[0]

    def library_presentation_revision(self):
        self._guard('read_shared_evidence')
        return self.db.execute("SELECT COALESCE(MAX(rowid),0) FROM operations WHERE "
            "json_extract(request,'$.operation')='library_presentation'").fetchone()[0]

    def recover_library_operation(self, command):
        self._guard('read_shared_evidence')
        from .canonical_material_collection_r1 import LEGACY_SOURCE_STORAGE_KEY
        row = self.db.execute('SELECT request,response FROM operations WHERE mode_id=? AND request_id=?',
            (LEGACY_SOURCE_STORAGE_KEY, 'library-' + command['request_id'])).fetchone()
        if row is None:
            return None
        need(document(row[0]).get('command') == command, 'POOL_ORIGINAL_OPERATION_IDEMPOTENCY_CONFLICT')
        return document(row[1])

    def retained_library_operations(self, project_id):
        self._guard('read_shared_evidence')
        rows = self.db.execute("SELECT request,response FROM operations WHERE "
            "json_extract(request,'$.operation') IN ('library_cache','library_availability') AND "
            "json_extract(request,'$.command.project_id')=? ORDER BY rowid", (project_id,)).fetchall()
        return [(document(request)['command'],document(response)) for request,response in rows]

    def _library_status(self, identity, mode):
        row = self.db.execute("SELECT response FROM operations WHERE mode_id=? "
            "AND json_extract(request,'$.operation')='library_availability' "
            "AND json_extract(request,'$.package_identity')=? ORDER BY rowid DESC LIMIT 1",
            (mode, identity.decode('utf-8'))).fetchone()
        return 'available' if row is None else document(row[0])['library_status']

    def _library_presentation(self, identity, mode):
        row = self.db.execute("SELECT response FROM operations WHERE mode_id=? "
            "AND json_extract(request,'$.operation')='library_presentation' "
            "AND json_extract(request,'$.package_identity')=? ORDER BY rowid DESC LIMIT 1",
            (mode, identity.decode('utf-8'))).fetchone()
        if row is None:
            return {}
        saved = document(row[0])
        return {'display_name': saved['display_name'], 'display_name_operation_ref': saved['pool_operation_ref']}

    def material_library_status(self, package):
        """Resolve a frozen material package identity without loading its records."""
        self._guard('read_shared_evidence')
        from .canonical_material_collection_r1 import LEGACY_SOURCE_STORAGE_KEY
        need(type(package) is dict and set(package)=={'producer_domain','package_id','package_version'},
             'POOL_EXPLICIT_RELEASE_LOOKUP_REQUIRED')
        for value in package.values():
            text(value)
        mode = LEGACY_SOURCE_STORAGE_KEY
        identity = canonical(dict(mode_id=mode, **package))
        row = self.db.execute('SELECT archive_sha,manifest_sha FROM packages WHERE identity=?', (identity,)).fetchone()
        need(row is not None and _library_kind(self.db, document(_read_blob(self.db, row[1])), row[0])=='materials',
             'POOL_EXACT_MATERIAL_LIBRARY_NOT_FOUND')
        status = self._library_status(identity, mode)
        need(status in ('available','retired'), 'POOL_MATERIAL_LIBRARY_STATUS_CHANGED')
        return dict(status=status, release_ref=dict(package,archive_sha256=row[0],manifest_sha256=row[1]))

    def library_package(self, release_ref):
        self._guard('read_shared_evidence')
        public = {key:release_ref[key] for key in ('producer_domain', 'package_id', 'package_version')}
        from .canonical_material_collection_r1 import LEGACY_SOURCE_STORAGE_KEY
        identity = canonical(dict(mode_id=LEGACY_SOURCE_STORAGE_KEY, **public))
        row = self.db.execute('SELECT archive_sha,manifest_sha FROM packages WHERE identity=?', (identity,)).fetchone()
        need(row == (release_ref['archive_sha256'], release_ref['manifest_sha256']),
             'POOL_EXACT_LIBRARY_RELEASE_NOT_FOUND_OR_CHANGED')
        refs = [dict({key:value for key,value in document(raw).items() if key != 'mode_id'}, sha256=content_sha)
                for raw, content_sha in self.db.execute(
                    'SELECT record_identity,content_sha FROM package_records WHERE package_identity=? ORDER BY record_identity', (identity,))]
        manifest = document(_read_blob(self.db, row[1]))
        package_kind = _library_kind(self.db, manifest, row[0])
        need(package_kind is not None, 'POOL_PACKAGE_NOT_AVAILABLE_FOR_CURRENT_ADOPTION')
        return dict(package_ref=public, record_refs=refs, identity=identity, package_kind=package_kind,
                    status=self._library_status(identity, LEGACY_SOURCE_STORAGE_KEY))

    def manage_library(self, command, catalogue, *, reference_check=None):
        """Atomic availability/cache action using the original pool operations ledger.

        Retirement changes new-project selection only. Existing references and
        immutable bytes remain readable. Derived indexes rebuild from retained
        records/reviews, including other packages sharing those exact records.
        """
        self._guard('change_shared_evidence_validity')
        package = self.library_package(command['release_ref'])
        identity = package['identity'];mode = document(identity)['mode_id']
        action = command['action']
        need(action in ('retire', 'restore', 'clear_cache', 'set_display_name'), 'POOL_LIBRARY_ACTION_REQUIRED')
        if action == 'set_display_name':
            import re
            category = {'materials': 'Materials', 'removal_disposal': 'Removal_Disposal', 'scaffolding': 'Scaffolding'}[package['package_kind']]
            try:
                need(command.get('schema_version') == 'mas-shared-library-command/1.3'
                     and type(command.get('display_name')) is str
                     and re.fullmatch('MAS_' + category + r'_V[A-Za-z0-9][A-Za-z0-9._-]{0,40}', command['display_name'])
                     and not command['display_name'].endswith('.zip'), 'POOL_TYPED_DISPLAY_NAME_REQUIRED')
            except ValueError as error:
                error.shared_pool_no_new_commit = True
                raise
        if action == 'retire':
            need(type(reference_check) is dict and reference_check.get('physical_removal_allowed') is False,
                 'POOL_LIBRARY_REFERENCE_CHECK_REQUIRED')
        request = canonical(dict(operation='library_presentation' if action == 'set_display_name' else
            'library_cache' if action == 'clear_cache' else 'library_availability',
            package_identity=identity.decode('utf-8'), command=command))
        operation_id = 'library-' + command['request_id']
        self.db.execute('BEGIN IMMEDIATE')
        commit_attempted = False
        try:
            prior = self.db.execute('SELECT request,response FROM operations WHERE mode_id=? AND request_id=?',
                (mode, operation_id)).fetchone()
            if prior:
                need(prior[0] == request, 'POOL_ORIGINAL_OPERATION_IDEMPOTENCY_CONFLICT')
                self.db.commit()
                return document(prior[1])
            response = dict(library_status=package['status'], immutable_data_removed=False,
                historical_references_retained=True, physical_removal_supported=False,
                pool_operation_ref=dict(pool_id=self.pool_id, request_id=operation_id,
                                        command_sha256=sha(canonical(command))))
            if reference_check is not None:
                response['reference_check'] = reference_check
            changed = True
            if action == 'set_display_name':
                response.update(display_name=command['display_name'], scientific_dependencies_changed=False)
                changed = False
            elif action == 'clear_cache':
                from .normal3_index_r1 import build_index
                from .user_material_package_r1 import MATURITY
                targets = set(self.db.execute('SELECT record_identity,content_sha FROM package_records WHERE package_identity=?',
                                              (identity,)).fetchall())
                related = set()
                for record_identity, content_sha in targets:
                    related.update(row[0] for row in self.db.execute(
                        'SELECT package_identity FROM package_records WHERE record_identity=? AND content_sha=?',
                        (record_identity, content_sha)))
                parsed, rebuilt, indexed_pairs = {}, set(), set()
                def load(content_sha):
                    if content_sha not in parsed:
                        parsed[content_sha] = document(_read_blob(self.db, content_sha))
                    return parsed[content_sha]
                for source_identity in related:
                    manifest_sha, reviews_sha = self.db.execute(
                        'SELECT manifest_sha,reviews_sha FROM packages WHERE identity=?', (source_identity,)).fetchone()
                    manifest = load(manifest_sha)
                    if manifest['schema_version'] in ('mas-service-package/1.0','mas-user-data-package/1.0'):
                        continue  # Service sources have no material reference-range index to rebuild.
                    need(manifest['schema_version'] in ('mas-evidence-batch/1.1', 'mas-evidence-batch/1.2'),
                         'POOL_LIBRARY_INDEX_SOURCE_FORMAT_UNSUPPORTED')
                    reviews = load(reviews_sha)['reviews']
                    selected = [(member, review) for member, review in zip(manifest['records'], reviews)
                                if (_identity(dict(mode_id=mode, **member['record_ref'])),member['record_ref']['sha256']) in targets and
                                (member['record_ref']['sha256'],sha(canonical(review))) not in indexed_pairs]
                    indexed_pairs.update((member['record_ref']['sha256'],sha(canonical(review))) for member,review in selected)
                    records = [load(member['record_ref']['sha256']) for member, _ in selected]
                    declared = manifest['schema_version'].endswith('/1.2')
                    for raw_index in build_index(records, [review for _,review in selected], catalogue, user_declared=declared):
                        if declared:
                            raw_index = canonical(dict(document(raw_index), **MATURITY))
                        rebuilt.add(raw_index)
                has_index = self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='canonical_lookup'").fetchone() is not None
                prior_index = {row[0] for record_identity, content_sha in targets for row in self.db.execute(
                    'SELECT descriptor FROM canonical_lookup WHERE identity=? AND content_sha=?',
                    (record_identity, content_sha))} if has_index else set()
                changed = prior_index != rebuilt
                for record_identity, content_sha in (targets if has_index else ()):
                    self.db.execute('DELETE FROM canonical_lookup WHERE identity=? AND content_sha=?',
                                    (record_identity, content_sha))
                for raw_index in sorted(rebuilt):
                    index = document(raw_index);ref = dict(mode_id=mode, **index['record_ref'])
                    need((_identity(ref),ref['sha256']) in targets, 'POOL_LIBRARY_REBUILT_INDEX_SCOPE_CHANGED')
                    self.db.execute('INSERT OR IGNORE INTO canonical_lookup VALUES(?,?,?,?,?,?,?,?,?,?)',
                        (_identity(ref),ref['sha256'],index['kind'],index['canonical_slot_id'],index['source_profile_id'],
                         index['use_id'],index['facet'],index['module'],index['field_id'],raw_index))
                response.update(rebuilt_lookup_rows=len(rebuilt), preserved_records=len(targets))
            else:
                response['library_status'] = 'retired' if action == 'retire' else 'available'
                response['new_adoption_allowed'] = action == 'restore'
            self.db.execute('INSERT INTO operations VALUES(?,?,?,?)', (mode,operation_id,request,canonical(response)))
            if changed:
                self.db.execute('INSERT INTO changes(mode_id,operation_id) VALUES(?,?)', (mode,operation_id))
            self._guard('commit_shared_evidence_validity')
            commit_attempted = True
            self.db.commit()
            return response
        except BaseException as error:
            self.db.rollback()
            if not commit_attempted:
                error.shared_pool_no_new_commit = True
            raise

    def _guard(self, action):
        need(getattr(self.broker, "_writer_thread", None) == threading.get_ident(), "POOL_EXISTING_IMPORTER_WRITER_REQUIRED")
        need(callable(self.authorize), "POOL_ORIGINAL_IMPORTER_OWNER_GUARD_REQUIRED")
        need(self.authorize(action, self.pool_id) is not False, "POOL_ORIGINAL_IMPORTER_OWNER_NOT_AUTHORIZED")

    def close(self):
        try:
            self._guard("close_shared_evidence_importer")
        finally:
            # A revoked binding still cannot orphan this retained connection.
            # Preserve the guard error while normally releasing owned SQLite.
            self.db.close()

    def record_installer_bootstrap(self, *, operation_id, effect_sha256, config_sha256, native_binding):
        self._guard("record_original_installer_bootstrap")
        text(operation_id); digest(effect_sha256); digest(config_sha256)
        need(type(native_binding) is dict and set(native_binding) == {
             "directory_object", "database_object", "importer_lock_object", "importer_lock_ref"},
             "POOL_ORIGINAL_BOOTSTRAP_NATIVE_BINDING_REQUIRED")
        receipt = {"schema_version": "mas-original-installer-shared-evidence-bootstrap-receipt/1.0",
                   "operation_id": operation_id, "pool_id": self.pool_id, "effect_sha256": effect_sha256,
                   "config_sha256": config_sha256, "native": native_binding}
        raw = canonical(receipt)
        self.db.execute("BEGIN IMMEDIATE")
        attempted = False
        try:
            prior = self.db.execute("SELECT receipt FROM installer_bootstrap WHERE operation_id=?", (operation_id,)).fetchone()
            need(prior is None or prior[0] == raw, "POOL_ORIGINAL_BOOTSTRAP_OPERATION_CONFLICT")
            if prior is None:
                self.db.execute("INSERT INTO installer_bootstrap VALUES(?,?)", (operation_id, raw))
            self._guard("commit_original_installer_bootstrap")
            attempted = True
            self.db.commit()
            return receipt
        except BaseException as error:
            self.db.rollback()
            if not attempted:
                error.shared_pool_no_new_commit = True
            raise

    def _put(self, raw):
        need(type(raw) is bytes, "POOL_IMMUTABLE_RAW_BYTES_REQUIRED")
        key = sha(raw)
        old = self.db.execute("SELECT raw FROM blobs WHERE sha256=?", (key,)).fetchone()
        need(old is None or old[0] == raw, "POOL_CONTENT_HASH_COLLISION_OR_CORRUPTION")
        if old is None:
            self.db.execute("INSERT INTO blobs VALUES(?,?)", (key, raw))
        return key

    def import_builtin_scaffold_dataset(self, request_id, raw, *, expected_sha256):
        """Same exclusive writer/transaction and durable import outcome as all data."""
        from .builtin_scaffold_data import prepare_dataset
        return self.import_package(request_id, prepare_dataset(raw, expected_sha256=expected_sha256))

    def import_package(self, request_id, package, *, original_request_sha256=None, original_request_metadata=None):
        self._guard("import_shared_evidence")
        text(request_id)
        need(type(package) is PreparedPackage, "POOL_VALIDATED_ORIGINAL_IMPORT_PACKAGE_REQUIRED")
        identity = document(package.identity)
        mode = identity["mode_id"]
        need(mode in MODES, "POOL_EXPLICIT_MODE_REQUIRED")
        if original_request_metadata is not None:
            need(original_request_sha256 is not None and type(original_request_metadata) is dict
                 and set(original_request_metadata)=={'command','owner_scope'},'POOL_ORIGINAL_NORMAL_INTAKE_METADATA_REQUIRED')
            command=original_request_metadata['command']
            need(type(command) is dict and ((set(command)=={'schema_version','request_id','project_id','assessment_session_id','filename'}
                 and command['schema_version']=='mas-user-data-package-upload/1.1') or
                 (set(command)=={'schema_version','request_id','filename','package_kind'}
                  and command['schema_version']=='mas-user-data-package-upload/1.2'
                  and command['package_kind'] in ('materials','removal_disposal','scaffolding')))
                 and command['request_id']==request_id
                 and (original_request_metadata['owner_scope'] is None if command['schema_version'].endswith('/1.2')
                      else type(original_request_metadata['owner_scope']) is dict),'POOL_ORIGINAL_NORMAL_INTAKE_COMMAND_REQUIRED')
            for value in command.values():text(value)
        request = canonical({"operation": "import", "package_identity": identity, "archive_sha256": sha(package.raw),
                             "validation_sha256": sha(package.validation_raw),
                             **({"original_request_sha256": digest(original_request_sha256)} if original_request_sha256 is not None else {}),
                             **({"original_request_metadata": original_request_metadata} if original_request_metadata is not None else {})})
        self.db.execute("BEGIN IMMEDIATE")
        commit_attempted = False
        try:
            prior = self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND request_id=?", (mode, request_id)).fetchone()
            if prior is not None:
                need(prior[0] == request, "POOL_ORIGINAL_OPERATION_IDEMPOTENCY_CONFLICT")
                self.db.commit()
                return document(prior[1])
            if package.index_rows:
                self.db.execute(INDEX_DDL)
                self.db.execute("CREATE INDEX IF NOT EXISTS canonical_lookup_slot_kind ON canonical_lookup(slot,kind,identity,content_sha)")
                self.db.execute("UPDATE metadata SET value=? WHERE key='schema_version' AND value!=?",(DB_SCHEMA.encode(),DB_SCHEMA.encode()))
            self.db.execute('CREATE INDEX IF NOT EXISTS package_records_exact_membership '
                            'ON package_records(package_identity,record_identity,content_sha)')
            self.db.execute("CREATE INDEX IF NOT EXISTS library_import_schema "
                "ON operations(mode_id,json_extract(CAST(request AS TEXT),'$.original_request_metadata.command.schema_version'))")
            archived = sha(package.raw)
            old = self.db.execute("SELECT archive_sha FROM packages WHERE identity=?", (package.identity,)).fetchone()
            need(old is None or old[0] == archived, "POOL_PACKAGE_VERSION_CONTENT_CONFLICT")
            for raw_ref in package.external_refs:
                ref = document(raw_ref)
                need(ref["mode_id"] == mode and self.db.execute("SELECT 1 FROM representations WHERE identity=? AND content_sha=?",
                     (_identity(ref), ref["sha256"])).fetchone() is not None, "POOL_EXACT_RELATION_TARGET_NOT_IMPORTED")
            refs = []
            changed = old is None
            if old is not None and original_request_metadata is not None:
                # An explicit first upload can make retained seed evidence a
                # user-managed library. Publish that inventory transition once.
                previous_upload = self.db.execute("SELECT 1 FROM operations WHERE mode_id=? "
                    "AND json_extract(CAST(request AS TEXT),'$.archive_sha256')=? "
                    "AND json_extract(CAST(request AS TEXT),'$.original_request_metadata.command.schema_version') "
                    "IN ('mas-user-data-package-upload/1.1','mas-user-data-package-upload/1.2') LIMIT 1",
                    (mode, archived)).fetchone()
                changed = previous_upload is None
            package_validation = document(package.validation_raw)
            incoming_evidence = {document(meta)["sha256"]: raw for meta, raw in package.members}
            loaded_evidence = {}
            def read_evidence(ref):
                key = digest(ref["sha256"])
                if key not in loaded_evidence:
                    if key not in incoming_evidence:
                        need(self.db.execute("SELECT 1 FROM package_members m JOIN packages p ON p.identity=m.package_identity "
                             "WHERE m.member_sha=? AND p.mode_id=? LIMIT 1", (key, mode)).fetchone() is not None,
                             "POOL_EQUIVALENCE_EVIDENCE_NOT_ADMITTED_IN_MODE")
                    loaded_evidence[key] = incoming_evidence[key] if key in incoming_evidence else _read_blob(self.db, key)
                raw = loaded_evidence[key]
                need((ref.get("bytes") is None or len(raw) == ref["bytes"]) and sha(raw) == key,
                     "POOL_EQUIVALENCE_ORIGINAL_EVIDENCE_BYTES_CHANGED")
                return raw
            for record in package.records:
                ref = {**document(record.identity), "sha256": sha(record.raw)}
                need(ref["mode_id"] == mode, "POOL_CROSS_MODE_IMPORT_REFUSED")
                old_record = self.db.execute("SELECT content_sha,format FROM records WHERE identity=?", (record.identity,)).fetchone()
                existing_representation = self.db.execute("SELECT format FROM representations WHERE identity=? AND content_sha=?",
                                                          (record.identity, ref["sha256"])).fetchone()
                qualified_bridge=None
                if record.representation_proof_raw is not None:
                    need(type(record.representation_proof_raw) is bytes,'POOL_IMMUTABLE_REPRESENTATION_PROOF_REQUIRED')
                    qualified_bridge=document(record.representation_proof_raw)
                    need(qualified_bridge.get('schema_version')=='mas-root-qualified-normal3-representation-equivalence/1.0'
                        and qualified_bridge['current_representation_subject']['record_ref']=={k:v for k,v in ref.items() if k!='mode_id'},
                        'POOL_QUALIFIED_CURRENT_REPRESENTATION_CHANGED')
                    original={**qualified_bridge['original_issued_subject']['record_ref'],'mode_id':mode}
                    if old_record is not None:
                        need(_identity(original)==record.identity and self.db.execute('SELECT 1 FROM representations WHERE identity=? AND content_sha=?',
                            (record.identity,original['sha256'])).fetchone() is not None,'POOL_QUALIFIED_ORIGINAL_REPRESENTATION_NOT_IMPORTED')
                need(old_record is None or record.format not in ('mas-evidence-batch/1.1','mas-evidence-batch/1.2','mas-internal-removal-service-package/1.0','mas-service-package/1.0') or old_record==(ref['sha256'],record.format)
                     or existing_representation is not None or qualified_bridge is not None,'POOL_CANONICAL_VERSION_CONTENT_CONFLICT')
                if qualified_bridge is not None:
                    self.db.execute('INSERT OR IGNORE INTO representation_equivalence VALUES(?,?,?,?)',
                        (record.identity,qualified_bridge['original_issued_subject']['record_ref']['sha256'],ref['sha256'],self._put(record.representation_proof_raw)))
                if old_record is not None and old_record != (ref["sha256"], record.format) and existing_representation is None and qualified_bridge is None:
                    old_members = tuple((meta, _read_blob(self.db, member_sha)) for meta, member_sha in self.db.execute(
                        "SELECT metadata,member_sha FROM record_members WHERE identity=? AND content_sha=?", (record.identity, old_record[0])))
                    review_documents = [package.reviews_raw]
                    review_documents.extend(_read_blob(self.db, row[0]) for row in self.db.execute(
                        "SELECT DISTINCT p.reviews_sha FROM packages p JOIN package_records r ON p.identity=r.package_identity "
                        "WHERE r.record_identity=? AND r.content_sha=?", (record.identity, old_record[0])))
                    proof = prove_transport_equivalence(existing={"raw": _read_blob(self.db, old_record[0]), "format": old_record[1]},
                        incoming={"raw": record.raw, "format": record.format}, existing_members=old_members, incoming_members=record.members,
                        review_documents=review_documents, read_evidence=read_evidence)
                    self.db.execute("INSERT OR IGNORE INTO representation_equivalence VALUES(?,?,?,?)",
                        (record.identity, proof["legacy_wrapper_sha256"], proof["batch_wrapper_sha256"], self._put(canonical(proof))))
                validation_raw=package.validation_raw if record.validation_raw is None else record.validation_raw
                validation=document(validation_raw)
                need(type(validation_raw) is bytes and set(validation)=={'rule_version','status','known_missing','limits'}
                     and validation['rule_version']==package_validation['rule_version'],
                     'POOL_EXACT_RECORD_VALIDATION_REQUIRED')
                if old_record is None:
                    self.db.execute("INSERT INTO records VALUES(?,?,?,?,?)", (record.identity, self._put(record.raw), record.format,
                                    self._put(validation_raw), mode))
                    self.db.execute("INSERT INTO validity VALUES(?,?,?,?,?)", (record.identity, 1, "active", "imported_source_only", request_id))
                self.db.execute("INSERT OR IGNORE INTO representations VALUES(?,?,?,?)", (record.identity, self._put(record.raw), record.format,
                                self._put(validation_raw)))
                current_validation = self.db.execute("SELECT validation_sha FROM static_validations WHERE identity=? AND content_sha=? AND rule_version=?",
                                                      (record.identity, ref["sha256"], validation["rule_version"])).fetchone()
                need(current_validation is None or current_validation[0] == sha(validation_raw),
                     "POOL_VALIDATION_RULE_VERSION_CONCLUSION_CONFLICT")
                if current_validation is None:
                    self.db.execute("INSERT INTO static_validations VALUES(?,?,?,?)", (record.identity, ref["sha256"], validation["rule_version"],
                                    self._put(validation_raw)))
                    changed = True
                for meta, raw in record.members:
                    member = document(meta)
                    need(len(raw) == member["bytes"] and sha(raw) == member["sha256"], "POOL_PREPARED_MEMBER_CHANGED")
                    self._put(raw)
                    self.db.execute("INSERT OR IGNORE INTO record_members VALUES(?,?,?,?)", (record.identity, ref["sha256"], member["sha256"], meta))
                row = document(record.raw)
                record_id = (document(record.identity)["permanent_id"] if record.format == "mas-internal-removal-service-package/1.0"
                    else row["record_id"] if record.format != "mas-user-data-package/1.0" else row["record"]["record_id"])
                self.db.execute("INSERT OR IGNORE INTO package_records VALUES(?,?,?,?)", (package.identity, record.identity, ref["sha256"], record_id))
                refs.append(ref)
            for meta, raw in package.members:
                member = document(meta)
                need(len(raw) == member["bytes"] and sha(raw) == member["sha256"], "POOL_PREPARED_MEMBER_CHANGED")
                self._put(raw)
                self.db.execute("INSERT OR IGNORE INTO package_members VALUES(?,?,?)", (package.identity, member["sha256"], meta))
            if old is None:
                self.db.execute("INSERT INTO packages VALUES(?,?,?,?,?,?)", (package.identity, self._put(package.raw),
                    self._put(package.manifest_raw), self._put(package.reviews_raw), self._put(package.validation_raw), mode))
            response = {"status": "imported_source_transport_not_use_admitted", "pool_id": self.pool_id,
                        "package_identity": identity, "archive_sha256": archived, "record_refs": refs,
                        "scientific_ready": False, "runtime_admission_created": False}
            if original_request_sha256 is not None:
                response["original_request_sha256"] = original_request_sha256
            self.db.execute("INSERT INTO operations VALUES(?,?,?,?)", (mode, request_id, request, canonical(response)))
            index_records={ (item.identity,sha(item.raw)) for item in package.records }
            for raw_index in package.index_rows:
                need(type(raw_index) is bytes,'POOL_IMMUTABLE_LOOKUP_INDEX_REQUIRED')
                index=document(raw_index);public=index['record_ref'];ref=dict(mode_id=mode,**public)
                need((_identity(ref),ref['sha256']) in index_records,
                     'POOL_LOOKUP_RECORD_BINDING_CHANGED')
                added = self.db.execute("INSERT OR IGNORE INTO canonical_lookup VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (_identity(ref),ref['sha256'],index['kind'],index['canonical_slot_id'],index['source_profile_id'],
                     index['use_id'],index['facet'],index['module'],index['field_id'],raw_index))
                changed = changed or added.rowcount > 0
            if changed:
                self.db.execute("INSERT INTO changes(mode_id,operation_id) VALUES(?,?)", (mode, request_id))
            self._guard("commit_shared_evidence_import")
            commit_attempted = True
            self.db.commit()
            return response
        except BaseException as error:
            self.db.rollback()
            if not commit_attempted:
                error.shared_pool_no_new_commit = True
            raise

    def recover_import(self, mode_id, request_id):
        self._guard("recover_shared_evidence_import")
        need(mode_id in MODES, "POOL_EXPLICIT_MODE_REQUIRED")
        text(request_id)
        row = self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND request_id=?", (mode_id, request_id)).fetchone()
        need(row is None or document(row[0])["operation"] == "import", "POOL_OPERATION_IS_NOT_AN_IMPORT")
        return None if row is None else document(row[1])

    def retained_import_metadata(self, mode_id, owner_scope):
        """Bounded original startup projection, not an import or periodic history scan."""
        self._guard('recover_shared_evidence_import')
        need(mode_id in MODES and type(owner_scope) is dict,'POOL_EXACT_ORIGINAL_IMPORT_OWNER_SCOPE_REQUIRED')
        rows=self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND json_extract(CAST(request AS TEXT),'$.original_request_metadata.owner_scope')=? ORDER BY rowid DESC LIMIT 128",
            (mode_id,canonical(owner_scope).decode('utf-8'))).fetchall()
        result=[]
        for request_raw,response_raw in rows:
            request,response=document(request_raw),document(response_raw)
            need(request['operation']=='import' and request['original_request_metadata']['owner_scope']==owner_scope,
                 'POOL_RETAINED_IMPORT_SCOPE_CHANGED')
            result.append({'metadata':request['original_request_metadata']['command'],'receipt':response})
        return result

    def recover_library_import_metadata(self, request_id):
        """Read the retained original pool operation without copying its ZIP into a response."""
        self._guard('recover_shared_evidence_import'); text(request_id)
        row = self.db.execute('SELECT request,response FROM operations WHERE mode_id=? AND request_id=?',
                              ('material_mode', request_id)).fetchone()
        if row is None:
            return None
        return self._library_import_metadata(request_id, document(row[0]), document(row[1]))

    def _library_import_metadata(self, request_id, request, receipt):
        metadata = request.get('original_request_metadata')
        need(request['operation'] == 'import' and type(metadata) is dict
             and metadata['owner_scope'] is None
             and metadata['command']['schema_version'] == 'mas-user-data-package-upload/1.2'
             and metadata['command']['request_id'] == request_id
             and receipt['original_request_sha256'] == request['original_request_sha256']
             and receipt['archive_sha256'] == request['archive_sha256']
             and receipt['package_identity'] == request['package_identity']
             and receipt['pool_id'] == self.pool_id, 'POOL_ORIGINAL_LIBRARY_IMPORT_SCOPE_CHANGED')
        return dict(command=metadata['command'], owner_scope=None, receipt=receipt,
                    original_request_sha256=request['original_request_sha256'])

    def recent_library_import_metadata(self, limit=32):
        """Bounded durable locators, never archives or per-record import results."""
        self._guard('recover_shared_evidence_import')
        need(type(limit) is int and 1 <= limit <= 128, 'POOL_BOUNDED_LIBRARY_OPERATION_READ_REQUIRED')
        rows = self.db.execute("SELECT request_id,request,response FROM operations WHERE mode_id=? "
            "AND json_extract(CAST(request AS TEXT),'$.original_request_metadata.command.schema_version')=? "
            "ORDER BY rowid DESC LIMIT ?", ('material_mode', 'mas-user-data-package-upload/1.2', limit)).fetchall()
        result = []
        for request_id, request_raw, receipt_raw in rows:
            entry = self._library_import_metadata(request_id, document(request_raw), document(receipt_raw))
            receipt = entry['receipt']
            entry['receipt'] = {key: value for key, value in receipt.items() if key != 'record_refs'}
            entry['receipt']['record_count'] = len(receipt.get('record_refs', ()))
            result.append(entry)
        return result

    def recover_import_command(self, mode_id, request_id):
        """Recover only a retained exact original command; the archive already has one pool blob."""
        self._guard('recover_shared_evidence_import')
        need(mode_id in MODES,'POOL_EXPLICIT_MODE_REQUIRED');text(request_id)
        row=self.db.execute('SELECT request,response FROM operations WHERE mode_id=? AND request_id=?',(mode_id,request_id)).fetchone()
        if row is None:return None
        request,response=document(row[0]),document(row[1])
        need(request['operation']=='import','POOL_OPERATION_IS_NOT_AN_IMPORT')
        metadata=request.get('original_request_metadata')
        if metadata is None:return None
        archive=_read_blob(self.db,request['archive_sha256'])
        command=dict(metadata['command'],package_base64=base64.b64encode(archive).decode('ascii'))
        need(command['request_id']==request_id and sha(canonical(command))==request['original_request_sha256']
             and response['original_request_sha256']==request['original_request_sha256'],
             'POOL_RETAINED_ORIGINAL_COMMAND_HASH_CHANGED')
        return {'command':command,'owner_scope':metadata['owner_scope']}

    def set_validity(self, ref, *, operation_id, expected_revision, status, reason):
        self._guard("change_shared_evidence_validity")
        record_ref(ref);text(operation_id);text(reason)
        need(status in ("active", "revoked") and type(expected_revision) is int and expected_revision >= 1,
             "POOL_EXACT_VALIDITY_TRANSITION_REQUIRED")
        identity = _identity(ref)
        request = canonical({"operation": "validity", "record_ref": ref, "expected_revision": expected_revision,
                             "status": status, "reason": reason})
        self.db.execute("BEGIN IMMEDIATE")
        try:
            prior = self.db.execute("SELECT request,response FROM operations WHERE mode_id=? AND request_id=?", (ref["mode_id"], operation_id)).fetchone()
            if prior:
                need(prior[0] == request, "POOL_ORIGINAL_OPERATION_IDEMPOTENCY_CONFLICT")
                self.db.commit();return document(prior[1])
            row = self.db.execute("SELECT content_sha FROM representations WHERE identity=? AND content_sha=?", (identity, ref["sha256"])).fetchone()
            need(row is not None and row[0] == ref["sha256"], "POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED")
            revision = self.db.execute("SELECT MAX(revision) FROM validity WHERE identity=?", (identity,)).fetchone()[0]
            need(revision == expected_revision, "POOL_VALIDITY_PREDECESSOR_CHANGED")
            response = {"record_ref": ref, "revision": revision + 1, "status": status, "reason": reason}
            self.db.execute("INSERT INTO validity VALUES(?,?,?,?,?)", (identity, revision + 1, status, reason, operation_id))
            self.db.execute("INSERT INTO operations VALUES(?,?,?,?)", (ref["mode_id"], operation_id, request, canonical(response)))
            self.db.execute("INSERT INTO changes(mode_id,operation_id) VALUES(?,?)", (ref["mode_id"], operation_id))
            self._guard("commit_shared_evidence_validity")
            self.db.commit();return response
        except BaseException:
            self.db.rollback();raise
