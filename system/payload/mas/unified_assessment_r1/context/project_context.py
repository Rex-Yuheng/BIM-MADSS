"""Unified project input revisions on the original Owner's existing Store.

Scaffold weeks are explicit project scenario inputs. Scientific
results retain their frozen contexts when a new input revision is saved.
"""
import copy
import hashlib
import json
import re
import os
from pathlib import Path
import threading

SCHEMA = "mas-project-context/9.0"
SAVE_SCHEMA = "mas-project-context-save/9.0"
SOURCE_SCHEMA = "mas-project-context/8.0"
SOURCE_SAVE_SCHEMA = "mas-project-context-save/8.0"
RECIPE_SCHEMA = "mas-project-context/7.0"
RECIPE_SAVE_SCHEMA = "mas-project-context-save/7.0"
EVENT_SCHEMA = "mas-project-context/6.0"
EVENT_SAVE_SCHEMA = "mas-project-context-save/6.0"
SCAFFOLD_SCHEMA = "mas-project-context/5.0"
SCAFFOLD_SAVE_SCHEMA = "mas-project-context-save/5.0"
PREVIOUS_SCHEMA = "mas-project-context/4.0"
PREVIOUS_SAVE_SCHEMA = "mas-project-context-save/4.0"
LEGACY_SCHEMA = "mas-project-context/3.0"
LEGACY_SAVE_SCHEMA = "mas-project-context-save/3.0"
KIND = "unified_project_context_revision"
STATE = "IMMUTABLE_PROJECT_INPUT"
OPERATION = "unified_project_context_save"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "PROJECT_CONTEXT_DUPLICATE_FIELD")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs)
    canonical(value)
    return value


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_context(value, *, legacy=False, previous=False, scaffold_only=False, event_only=False, recipe_only=False, source_only=False):
    fields = {"scaffold_installation_weeks", "scaffold_replacement_weeks"}
    expected = fields | ({"location_id"} if legacy else set() if previous else {"selected_scaffold_kit_ref"} | (set() if scaffold_only else {"lifecycle_event_scope"}))
    if not any((legacy,previous,scaffold_only,event_only)):
        expected.add("reference_recipe_estimate")
    if not any((legacy,previous,scaffold_only,event_only,recipe_only)):
        expected.add("source_preparation_choices")
    current = not any((legacy,previous,scaffold_only,event_only,recipe_only,source_only))
    if current:
        expected.add('scaffold_replacement_events')
    need(type(value) is dict and set(value) == expected,
         "PROJECT_CONTEXT_FIELDS_REQUIRED")
    if current:
        from ..scaffold_events import validate_events
        validate_events(value['scaffold_replacement_events'])
    if not any((legacy,previous,scaffold_only,event_only)):
        need(type(value["reference_recipe_estimate"]) is bool,"EXPLICIT_RECIPE_ESTIMATE_BOOLEAN_REQUIRED")
    if not any((legacy,previous,scaffold_only,event_only,recipe_only)):
        from ..project_source_choices import validate_choices
        validate_choices(value['source_preparation_choices'])
    if legacy:
        need(type(value["location_id"]) is str and bool(value["location_id"]),
             "PROJECT_CONTEXT_LEGACY_LOCATION_ID_REQUIRED")
    for key in fields:
        need(type(value[key]) is int and value[key] >= 0, "SCAFFOLD_WEEKS_NONNEGATIVE_INTEGER_REQUIRED")
    if not legacy and not previous:
        ref = value["selected_scaffold_kit_ref"]
        need(ref is None or type(ref) is dict and set(ref) == {"producer_domain", "source_schema_version",
             "permanent_id", "record_version", "sha256"} and all(type(ref[key]) is str and ref[key]
             for key in ref) and re.fullmatch(r"[0-9a-f]{64}", ref["sha256"]), "SCAFFOLD_EXACT_PUBLIC_KIT_REFERENCE_REQUIRED")
    if not legacy and not previous and not scaffold_only:
        from ..lifecycle_event_scope import validate
        validate(value["lifecycle_event_scope"])
    return copy.deepcopy(value)


def command(value, *, allow_legacy=False):
    need(type(value) is dict and set(value) == {
        "schema_version", "request_id", "expected_revision_id", "context"} and
        value["schema_version"] in ((SAVE_SCHEMA, SOURCE_SAVE_SCHEMA, RECIPE_SAVE_SCHEMA, EVENT_SAVE_SCHEMA, SCAFFOLD_SAVE_SCHEMA, PREVIOUS_SAVE_SCHEMA, LEGACY_SAVE_SCHEMA) if allow_legacy else (SAVE_SCHEMA,)), "PROJECT_CONTEXT_CLOSED_COMMAND_REQUIRED")
    need(type(value["request_id"]) is str and
         re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value["request_id"]), "PROJECT_CONTEXT_REQUEST_ID_REQUIRED")
    expected = value["expected_revision_id"]
    need(expected is None or type(expected) is str and
         re.fullmatch(r"project-context:sha256:[0-9a-f]{64}", expected), "PROJECT_CONTEXT_PREDECESSOR_REQUIRED")
    return {**copy.deepcopy(value), "context": validate_context(value["context"], legacy=value["schema_version"] == LEGACY_SAVE_SCHEMA,
        previous=value["schema_version"] == PREVIOUS_SAVE_SCHEMA, scaffold_only=value["schema_version"] == SCAFFOLD_SAVE_SCHEMA, event_only=value["schema_version"] == EVENT_SAVE_SCHEMA,
        recipe_only=value['schema_version'] == RECIPE_SAVE_SCHEMA, source_only=value['schema_version'] == SOURCE_SAVE_SCHEMA)}


def prepare_revision(*, project_id, assessment_session_id, cmd, scaffold_kit_release_ref=None):
    """Consume the command already normalized at the owning boundary."""
    need(all(type(item) is str and item for item in (project_id, assessment_session_id)),
         "PROJECT_AND_ASSESSMENT_SESSION_REQUIRED")
    value = {"schema_version": SCHEMA, "project_id": project_id,
        "assessment_session_id": assessment_session_id, "context": cmd["context"],
        "previous_revision_id": cmd["expected_revision_id"]}
    if scaffold_kit_release_ref is not None:
        value['scaffold_kit_release_ref'] = copy.deepcopy(scaffold_kit_release_ref)
    sha = digest(value)
    return {**value, "revision_id": "project-context:sha256:" + sha, "revision_sha256": sha}


class ProjectContextEntry:
    """Borrow one already-qualified original entry; never open a connection."""
    def __init__(self, *, original_entry, admission, assessment_session_id, validate_scaffold_kit=None, validate_event_scope=None, validate_source_choices=None, validate_scaffold_events=None):
        original_entry._same_owner()
        need(type(assessment_session_id) is str and assessment_session_id,
             "ASSESSMENT_SESSION_REQUIRED")
        self.original = original_entry
        self.admission = admission
        self.session_id = assessment_session_id
        self.validate_scaffold_kit = validate_scaffold_kit
        self.validate_event_scope = validate_event_scope
        self.validate_source_choices = validate_source_choices
        self.validate_scaffold_events = validate_scaffold_events
        self.last_save_outcome = None
        self._permission("read_project_context")

    def _permission(self, operation):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self.original._same_owner()
            self.admission.permission(operation, self.original.project,
                                      assessment_session_id=self.session_id)

    def _matches_store_identity(self, saved):
        current = self.original._identity()
        if saved == current:
            return True
        installed = getattr(self.admission, "_installed_runtime", None)
        if installed is None or installed.legacy_append_request_reader is None:
            return False
        lifecycle, choice = installed.lifecycle, installed.legacy_append_request_reader
        continuity = lifecycle.store_continuity
        if continuity is None:
            return False
        if lifecycle.original_project_scope != self.original.project:
            return False
        from standalone_r1.standalone_core import canonical as original_scope_bytes
        for native in installed.historical_project_stores():
            scope = {**lifecycle.project["local_project_scope"], "store": native}
            scope_sha256 = hashlib.sha256(original_scope_bytes(scope)).hexdigest()
            if canonical(saved) == canonical({**current, **native, "project_scope_sha256": scope_sha256}):
                break
        else:
            return False
        accepted = lifecycle.verify_store_successor_for_reader(
            self.original.owner, format=choice["format"], continuity_ref=choice["continuity_ref"])
        need(accepted == {"store_id": choice["successor_store_id"], "native_database": continuity["after"],
                          "continuity_ref": choice["continuity_ref"]}
             and choice["native_database"] == continuity["after"],
             "PROJECT_CONTEXT_SAVED_IDENTITY_OR_CONTENT_CHANGED")
        installed._read(choice["continuity_ref"])
        return True

    def _record(self, row):
        if row is None:
            return None
        raw, state = row
        need(type(raw) is bytes and state == STATE, "PROJECT_CONTEXT_RECORD_INTEGRITY")
        value = json.loads(raw)
        revision = value["revision"]
        unsigned = {k: v for k, v in revision.items() if k not in ("revision_id", "revision_sha256")}
        need(revision["schema_version"] in (SCHEMA, SOURCE_SCHEMA, RECIPE_SCHEMA, EVENT_SCHEMA, SCAFFOLD_SCHEMA, PREVIOUS_SCHEMA, LEGACY_SCHEMA) and
             revision["project_id"] == self.original.project["project_id"] and
             revision["assessment_session_id"] == self.session_id and
             digest(unsigned) == revision["revision_sha256"] and
             revision["revision_id"] == "project-context:sha256:" + revision["revision_sha256"] and
             self._matches_store_identity(value["owner_store_identity"]),
             "PROJECT_CONTEXT_SAVED_IDENTITY_OR_CONTENT_CHANGED")
        return value

    def _view(self, record, *, wrote=False, replay=False):
        revision = record["revision"] if record else None
        return {"schema_version": SCHEMA, "status": "saved" if record else "not_configured",
            "project_id": self.original.project["project_id"], "assessment_session_id": self.session_id,
            "revision_id": revision["revision_id"] if revision else None,
            "last_request_id": record["request_id"] if record else None,
            "last_command_sha256": digest({"schema_version": {LEGACY_SCHEMA: LEGACY_SAVE_SCHEMA, PREVIOUS_SCHEMA: PREVIOUS_SAVE_SCHEMA, SCAFFOLD_SCHEMA: SCAFFOLD_SAVE_SCHEMA, EVENT_SCHEMA: EVENT_SAVE_SCHEMA, RECIPE_SCHEMA: RECIPE_SAVE_SCHEMA, SOURCE_SCHEMA: SOURCE_SAVE_SCHEMA, SCHEMA: SAVE_SCHEMA}[revision["schema_version"]], "request_id": record["request_id"],
                "expected_revision_id": revision["previous_revision_id"], "context": revision["context"]}) if record else None,
            "context": {**{key: revision["context"][key] for key in ("scaffold_installation_weeks", "scaffold_replacement_weeks")},
                "selected_scaffold_kit_ref": copy.deepcopy(revision["context"].get("selected_scaffold_kit_ref")),
                "lifecycle_event_scope": copy.deepcopy(revision["context"].get("lifecycle_event_scope")),
                "reference_recipe_estimate": revision["context"].get("reference_recipe_estimate",False),
                "source_preparation_choices": copy.deepcopy(revision['context'].get('source_preparation_choices',[])),
                "scaffold_replacement_events": copy.deepcopy(revision['context'].get('scaffold_replacement_events'))} if revision else None,
            "revision_schema_version": revision["schema_version"] if revision else None,
            "scaffold_kit_release_ref": copy.deepcopy(revision.get('scaffold_kit_release_ref')) if revision else None,
            "scaffold_week_defaults": {"installation": 4, "replacement": 2},
            "historical_revision_projection": bool(revision and revision["schema_version"] != SCHEMA),
            "original_store_persisted": record is not None, "idempotent_replay": replay,
            "effects": {"Store_written": wrote, "new_Store_constructors": 0,
                "ENV_called": False, "ECO_called": False, "Host_called": False,
                "LLM_called": False, "Start_B_started": False}}

    def _latest(self):
        return self._record(self.original.db.execute(
            "SELECT payload,state FROM records WHERE scope=? AND kind=? ORDER BY rowid DESC LIMIT 1",
            (self.original.scope, KIND + ":" + self.session_id)).fetchone())

    def restore(self):
        self._permission("read_project_context")
        with self.original.mutex:
            record = self._latest()
            self._permission("read_project_context")
        return self._view(record)

    def read_revision(self, revision_id):
        self._permission('read_project_context')
        with self.original.mutex:
            record = self._record(self.original.db.execute(
                'SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (self.original.scope, KIND + ':' + self.session_id, revision_id)).fetchone())
            self._permission('read_project_context')
        need(record is not None and record['revision']['revision_id']==revision_id, 'PROJECT_CONTEXT_ORIGINAL_REVISION_REQUIRED')
        return self._view(record)

    def _publish_provenance(self, prefix, schema, publication, scope_reason, readback_reason):
        self._permission("append_project_context")
        scope = {"project_id": self.original.project["project_id"], "assessment_session_id": self.session_id}
        need(type(publication) is dict and publication.get("schema_version") == schema
             and all(publication.get("scope", {}).get(key) == value for key, value in scope.items()),
             scope_reason)
        key = prefix + digest(publication)
        namespace = self.original.entry.namespace
        with self.original.mutex:
            self.original._same_owner()
            namespace.prepare(key, scope, digest(publication), publication)
            saved = namespace.preparation(key, scope, digest(publication))
            need(saved == publication, readback_reason)
            self._permission("read_project_context")
        return copy.deepcopy(saved)

    def _read_provenance(self, prefix):
        self._permission("read_project_context")
        scope = {"project_id": self.original.project["project_id"], "assessment_session_id": self.session_id}
        with self.original.mutex:
            self.original._same_owner()
            value = self.original.entry.namespace.latest_context_preparation(scope, prefix)
            self._permission("read_project_context")
        return value

    def publish_building_quantity(self, publication):
        return self._publish_provenance("project-building-quantity:", "mas-building-quantity-publication/1.0", publication, "PROJECT_BUILDING_QUANTITY_ORIGINAL_SCOPE_REQUIRED", "PROJECT_BUILDING_QUANTITY_ORIGINAL_READBACK_CHANGED")

    def building_quantity_publication(self):
        return self._read_provenance("project-building-quantity:")

    def publish_assessment_scenario(self, publication):
        return self._publish_provenance("project-assessment-scenario:", "mas-project-assessment-scenario-adoption-view/1.0", publication, "PROJECT_ASSESSMENT_SCENARIO_ORIGINAL_SCOPE_REQUIRED", "PROJECT_ASSESSMENT_SCENARIO_ORIGINAL_READBACK_CHANGED")

    def assessment_scenario(self):
        return self._read_provenance("project-assessment-scenario:")

    def reconcile_command(self, submitted):
        """Observe one exact existing operation on the original serial Owner."""
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self._permission("read_project_context")
            cmd = command(submitted, allow_legacy=True)
            raw = canonical(cmd)
            outcome = {"schema_version": "mas-project-context-save-outcome/1.0",
                "project_id": self.original.project["project_id"],
                "assessment_session_id": self.session_id,
                "request_id": cmd["request_id"], "command_sha256": digest(cmd),
                "status": "unknown", "original_store_persisted": None,
                "revision_id": None, "reason": "PROJECT_CONTEXT_ORIGINAL_OPERATION_NOT_FOUND",
                "read_only_reconciliation": True, "effects": {"Store_written": False}}
            owner = self.original
            with owner.mutex:
                old = owner.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                    (owner.scope, OPERATION + ":" + self.session_id, cmd["request_id"])).fetchone()
                if old is not None:
                    if old[0] != raw:
                        outcome["reason"] = "PROJECT_CONTEXT_REQUEST_CONTENT_CONFLICT"
                    else:
                        link = document(old[1])
                        need(type(link) is dict and set(link) == {"revision_id"},
                             "PROJECT_CONTEXT_ORIGINAL_OPERATION_LINK_CHANGED")
                        record = self._record(owner.db.execute(
                            "SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                            (owner.scope, KIND + ":" + self.session_id, link["revision_id"])).fetchone())
                        if record is None:
                            outcome["reason"] = "PROJECT_CONTEXT_OPERATION_RECORD_MISSING"
                        else:
                            view = self._view(record)
                            need(view["last_request_id"] == cmd["request_id"]
                                 and view["last_command_sha256"] == digest(cmd)
                                 and view["revision_id"] == link["revision_id"],
                                 "PROJECT_CONTEXT_ORIGINAL_OPERATION_BINDING_CHANGED")
                            outcome.update(status="saved", original_store_persisted=True,
                                           revision_id=view["revision_id"], reason=None)
                self._permission("read_project_context")
            self.last_save_outcome = copy.deepcopy(outcome)
            return outcome

    def save(self, submitted):
        # One observation, scoped to this original entry and this Owner lifetime.
        progress = {"phase": "unknown"}
        outcome = {"schema_version": "mas-project-context-save-outcome/1.0",
            "project_id": self.original.project["project_id"],
            "assessment_session_id": self.session_id,
            "request_id": submitted.get("request_id") if type(submitted) is dict else None,
            "command_sha256": digest(submitted), "status": "unknown",
            "original_store_persisted": None, "revision_id": None, "reason": None}
        self.last_save_outcome = outcome
        try:
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            with protected_admission_replay():
                value = self._save(submitted, progress)
        except Exception as error:
            outcome["reason"] = str(error)
            rejected = progress["phase"] == "prewrite"
            if progress["phase"] == "transaction":
                records = self.original.owner._ordinary_transaction_errors
                new = records[progress["transaction_index"]:]
                rejected = (len(new) == 1 and new[0]["db"] is progress["db"]
                    and new[0]["first_error"] is error and new[0]["rollback_returned"] is True)
            if rejected:
                outcome.update(status="not_saved", original_store_persisted=False)
            raise
        outcome.update(status="saved", original_store_persisted=True,
                       revision_id=value["revision_id"])
        return value

    def _save(self, submitted, progress):
        self._permission("append_project_context")
        progress["phase"] = "prewrite"
        cmd = command(submitted, allow_legacy=True)
        progress["phase"] = "unknown"
        raw = canonical(cmd)
        owner = self.original
        operation = OPERATION + ":" + self.session_id
        kind = KIND + ":" + self.session_id
        with owner.mutex:
            old = owner.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                (owner.scope, operation, cmd["request_id"])).fetchone()
            if old is not None:
                if old[0] != raw:
                    progress["phase"] = "prewrite"
                need(old[0] == raw, "PROJECT_CONTEXT_REQUEST_CONTENT_CONFLICT")
                progress["phase"] = "stored_operation"
                link = json.loads(old[1])
                record = self._record(owner.db.execute(
                    "SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                    (owner.scope, kind, link["revision_id"])).fetchone())
                need(record is not None, "PROJECT_CONTEXT_OPERATION_RECORD_MISSING")
                return self._view(record, replay=True)
            if cmd["schema_version"] != SAVE_SCHEMA:
                raise ValueError("LEGACY_PROJECT_CONTEXT_ORIGINAL_OPERATION_NOT_FOUND_NO_REPLAY")
            progress["phase"] = "prewrite"
            kit = cmd["context"]["selected_scaffold_kit_ref"]
            kit_release = None
            if kit is not None:
                need(callable(self.validate_scaffold_kit), "ORIGINAL_SCAFFOLD_KIT_POOL_VALIDATOR_REQUIRED")
                kit_release = self.validate_scaffold_kit(kit)['release_ref']
            extent = cmd["context"]["lifecycle_event_scope"]
            if extent is not None:
                need(callable(self.validate_event_scope), "LCC_PROJECT_EVENT_SCOPE_ORIGINAL_VALIDATOR_REQUIRED")
                self.validate_event_scope(extent)
            choices = cmd['context']['source_preparation_choices']
            if choices:
                need(callable(self.validate_source_choices),'PROJECT_SOURCE_ORIGINAL_VALIDATOR_REQUIRED')
                self.validate_source_choices(choices)
            events = cmd['context']['scaffold_replacement_events']
            if events:
                need(callable(self.validate_scaffold_events), 'PROJECT_SCAFFOLD_EVENTS_ORIGINAL_VALIDATOR_REQUIRED')
                self.validate_scaffold_events(events)
            previous = self._latest()
            previous_id = previous["revision"]["revision_id"] if previous else None
            need(previous_id == cmd["expected_revision_id"], "PROJECT_CONTEXT_PREDECESSOR_CHANGED")
            revision = prepare_revision(project_id=owner.project["project_id"],
                assessment_session_id=self.session_id, cmd=cmd, scaffold_kit_release_ref=kit_release)
            record = {"revision": revision, "request_id": cmd["request_id"],
                "owner_store_identity": owner._identity()}
            record_raw = canonical(record)
            # The original entry guard requires no active transaction. Capture its
            # checked resource lease immediately before this original transaction.
            owner._same_owner()
            original_entry, store, view = owner.entry, owner.owner, owner.freeze
            entry_class, entry_guard = type(original_entry), type(original_entry)._same_original_store
            db, mutex, lock = owner.db, owner.mutex, owner.lock
            project, scope_raw = copy.deepcopy(owner.project), owner.project_scope_raw
            thread = threading.get_ident()
            path = Path(project["store"]["database_path"])
            lock_before = os.fstat(lock.fileno())

            def transaction_permission():
                # Call-local lease: never accept an unrelated active transaction.
                from normal_entry_pool_bridge_r1 import protected_admission_replay
                with protected_admission_replay():
                    need(threading.get_ident() == thread and self.original is owner
                         and owner.entry is original_entry and owner.owner is store
                         and owner.freeze is view and view.entry is original_entry and view.owner is store
                         and type(original_entry) is entry_class and entry_class._same_original_store is entry_guard
                         and owner.db is db is store._db is original_entry.db
                         and owner.mutex is mutex is store._mutex is original_entry.mutex
                         and owner.lock is lock is store._lock is original_entry.lock
                         and not lock.closed and not store._close_consumed and db.in_transaction and store.path == path
                         and owner.project == original_entry.project == project
                         and owner.project_scope_raw == original_entry.project_scope_raw == scope_raw,
                         "PROJECT_CONTEXT_ORIGINAL_TRANSACTION_RESOURCES_CHANGED")
                    need(not any(item.is_symlink() or item.is_junction() for item in (path, *path.parents)),
                         "PROJECT_CONTEXT_ORIGINAL_TRANSACTION_REPARSE")
                    observed, held = path.stat(), os.fstat(lock.fileno())
                    need(observed.st_nlink == held.st_nlink == 1
                         and (observed.st_dev, observed.st_ino) == (project["store"]["device"], project["store"]["inode"])
                         and (held.st_dev, held.st_ino) == (lock_before.st_dev, lock_before.st_ino),
                         "PROJECT_CONTEXT_ORIGINAL_TRANSACTION_NATIVE_CHANGED")
                    self.admission.permission("append_project_context", project,
                                              assessment_session_id=self.session_id)

            progress.update(phase="transaction", db=db,
                            transaction_index=len(store._ordinary_transaction_errors))
            with store._transaction():
                transaction_permission()
                db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                    (owner.scope, kind, revision["revision_id"], record_raw, STATE))
                db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (owner.scope, operation, cmd["request_id"], raw, canonical({"revision_id": revision["revision_id"]})))
                transaction_permission()
            progress["phase"] = "committed"
            self._permission("read_project_context")
            saved = self._record(owner.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                (owner.scope, kind, revision["revision_id"])).fetchone())
            need(canonical(saved) == record_raw, "PROJECT_CONTEXT_ORIGINAL_STORE_READBACK_CHANGED")
            return self._view(saved, wrote=True)
