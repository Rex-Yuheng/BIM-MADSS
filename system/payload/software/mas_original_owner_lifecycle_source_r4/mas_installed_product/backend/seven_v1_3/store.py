"""Reviewed result namespace on the existing owner connection/lock only.

No SQLite connection, filesystem root, worker, deletion, or second Store owner.
Exact predecessor is supplied explicitly; idempotent Start never grants a rerun.
"""
from ...core.area_fixed_spec import canonical, digest, need
from ..assessment_receipt_chain import sha

from .preimage import parse_strict

def decode(raw):
    need(type(raw) is bytes, "SEVEN_STORED_BYTES_BOUND")
    return parse_strict(raw)

TABLES = ("selected_material_v13_preparations", "selected_material_v13_jobs", "selected_material_v13_operations")


def _attach_closed_existing_no_ddl(owner):
    """Private original constructor attachment; no __init__, DDL or UPDATE."""
    import sys
    import types
    from ..application import Store
    need(type(owner) is Store, "CLOSED_EXISTING_NAMESPACE_OWNER_CLASS")
    frame = sys._getframe(1)
    module = sys.modules.get("mas_installed_product.backend.application")
    need(type(module) is types.ModuleType and vars(module).get("Store") is Store and
            frame.f_code is Store._open_closed_existing_no_ddl.__code__ and
            frame.f_globals is vars(module) and type(frame.f_back) is types.FrameType and
            frame.f_back.f_code is Store.__init__.__code__ and
            frame.f_back.f_globals is vars(module),
            "CLOSED_EXISTING_NAMESPACE_FIXED_CONSTRUCTOR_CALLER")
    retained = vars(owner).get("_closed_existing_no_ddl_resources")
    need(type(retained) is tuple and len(retained) == 5 and
            retained[0] is owner._db and retained[1] is owner._mutex and
            retained[2] is owner._lock and retained[3] is owner._production_custody and
            owner._db is not None and owner._lock is not None and
            owner._owned_resource_closes[0]["resource"] is owner._db and
            owner._owned_resource_closes[1]["resource"] is owner._lock and
            owner._production_custody["initialization"] == "existing_only",
            "CLOSED_EXISTING_NAMESPACE_SAME_ORIGINAL_RESOURCES")
    if not retained[4][3]:
        return None
    with owner._mutex:
        previous = vars(owner).get("_selected_material_v13_namespace")
        if previous is not None:
            need(type(previous) is SevenMaterialStore and vars(previous).get("owner") is owner,
                    "CLOSED_EXISTING_NAMESPACE_ORIGINAL_ASSOCIATION")
            return previous
        # The authenticated Source class is attached to the acquired original
        # owner; this mechanical namespace object is not an accepted Root input.
        result = object.__new__(SevenMaterialStore)
        result.owner = owner
        owner._selected_material_v13_namespace = result
        return result



def attach_existing(owner):
    with owner._mutex:
        if hasattr(owner, "_selected_material_v13_namespace"):
            return owner._selected_material_v13_namespace
        found = {r[0] for r in owner._db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN (?,?,?)", TABLES).fetchall()}
        if not found:
            return None
        need(found == set(TABLES), "REVIEWED_NAMESPACE_INCOMPLETE")
        result = SevenMaterialStore(owner, existing=True)
        owner._selected_material_v13_namespace = result
        return result


def namespace(owner):
    with owner._mutex:
        result = attach_existing(owner)
        if result is None:
            result = SevenMaterialStore(owner)
            owner._selected_material_v13_namespace = result
        return result


class SevenMaterialStore:
    def __init__(self, owner, *, existing=False):
        self.owner = owner
        with owner._transaction():
            if not existing:
                owner._db.execute("CREATE TABLE selected_material_v13_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, input_sha TEXT NOT NULL, payload BLOB NOT NULL, payload_sha TEXT NOT NULL)")
                owner._db.execute("CREATE TABLE selected_material_v13_jobs (id TEXT PRIMARY KEY, prep TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT UNIQUE, payload BLOB, sha TEXT)")
                owner._db.execute("CREATE TABLE selected_material_v13_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job TEXT NOT NULL)")
            # Exactly once per owner attachment, including process restart.
            owner._db.execute("UPDATE selected_material_v13_jobs SET state='INTERRUPTED' WHERE state='RUNNING'")

    def prepare(self, request_id, scope, input_sha, bundle):
        raw = canonical(bundle)
        with self.owner._transaction():
            previous = self.owner._db.execute("SELECT scope,input_sha,payload FROM selected_material_v13_preparations WHERE id=?", (request_id,)).fetchone()
            need(previous is None or previous == (canonical(scope), input_sha, raw), "REVIEWED_PREPARE_IDEMPOTENCY_CONFLICT")
            if previous is None:
                self.owner._db.execute("INSERT INTO selected_material_v13_preparations VALUES (?,?,?,?,?)",
                    (request_id, canonical(scope), input_sha, raw, sha(raw)))
        return {"preparation_id": request_id, "scope": scope, "input_sha256": input_sha, "state": "PREPARED"}

    def preparation(self, preparation_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT scope,input_sha,payload,payload_sha FROM selected_material_v13_preparations WHERE id=?", (preparation_id,)).fetchone()
            need(row is not None and row[0] == canonical(scope) and row[1] == input_sha, "REVIEWED_PREPARATION_SCOPE")
            need(type(row[2]) is bytes and sha(row[2]) == row[3], "REVIEWED_PREPARATION_INTEGRITY")
            return decode(row[2])

    def claim(self, preparation_id, operation_id, scope, input_sha):
        operation = canonical([preparation_id, scope, input_sha])
        with self.owner._transaction():
            self.preparation(preparation_id, scope, input_sha)
            old = self.owner._db.execute("SELECT request,job FROM selected_material_v13_operations WHERE id=?", (operation_id,)).fetchone()
            if old is not None:
                need(old[0] == operation, "REVIEWED_START_IDEMPOTENCY_CONFLICT")
                return old[1], False
            row = self.owner._db.execute("SELECT id FROM selected_material_v13_jobs WHERE prep=?", (preparation_id,)).fetchone()
            execute = row is None
            job = "SELECTED_V13_JOB_" + digest([preparation_id, scope, input_sha]) if execute else row[0]
            if execute:
                self.owner._db.execute("INSERT INTO selected_material_v13_jobs VALUES (?,?,'RUNNING',NULL,NULL,NULL)", (job, preparation_id))
            self.owner._db.execute("INSERT INTO selected_material_v13_operations VALUES (?,?,?)", (operation_id, operation, job))
        return job, execute

    def read_result(self, result_id, expected_sha, scope):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT state,payload,sha,prep FROM selected_material_v13_jobs WHERE result_id=?", (result_id,)).fetchone()
            need(row is not None and row[0] == "COMPLETED" and type(row[1]) is bytes and sha(row[1]) == row[2] == expected_sha,
                 "REVIEWED_PREVIOUS_RESULT_INTEGRITY")
            result = decode(row[1])
            need(result["scope"] == scope and result["result_id"] == result_id and result["sealed"] is True,
                 "REVIEWED_PREVIOUS_RESULT_SCOPE")
            self.preparation(row[3], scope, result["input_sha256"])
            need(result["facts"] == result["report_view"] == result["explanation_view"], "REVIEWED_RESULT_FACT_PARITY")
            return {"result": result, "result_sha256": expected_sha, "result_id": result_id}

    def status(self, job_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT prep,state,result_id,sha FROM selected_material_v13_jobs WHERE id=?", (job_id,)).fetchone()
            need(row is not None, "SELECTED_V13_JOB_MISSING")
            self.preparation(row[0], scope, input_sha)
            result = None if row[1] != "COMPLETED" else self.read_result(row[2], row[3], scope)
            return {"job_id": job_id, "preparation_id": row[0], "scope": scope, "input_sha256": input_sha,
                    "state": row[1], "sealed_result": result}

    def seal(self, job_id, scope, input_sha, result):
        raw = canonical(result)
        with self.owner._transaction():
            current = self.status(job_id, scope, input_sha)
            need(result["result_id"] == job_id + "_RESULT" and result["scope"] == scope and
                 result["input_sha256"] == input_sha and result["sealed"] is True and
                 result["formal_consumption_allowed"] is False and
                 result["facts"] == result["report_view"] == result["explanation_view"], "REVIEWED_RESULT_BINDING")
            need(current["state"] == "RUNNING" or
                 (current["state"] == "COMPLETED" and current["sealed_result"]["result_sha256"] == sha(raw)),
                 "REVIEWED_IMMUTABLE_RESULT_CONFLICT")
            if current["state"] == "RUNNING":
                self.owner._db.execute("UPDATE selected_material_v13_jobs SET state='COMPLETED',result_id=?,payload=?,sha=? WHERE id=?",
                    (result["result_id"], raw, sha(raw), job_id))
        return self.status(job_id, scope, input_sha)

    def terminal(self, job_id, scope, input_sha, state):
        need(state in ("FAILED", "INTERRUPTED"), "REVIEWED_TERMINAL_STATE")
        with self.owner._transaction():
            self.status(job_id, scope, input_sha)
            self.owner._db.execute("UPDATE selected_material_v13_jobs SET state=? WHERE id=? AND state='RUNNING'", (state, job_id))
        return self.status(job_id, scope, input_sha)

    def resolve_start(self, preparation_id, operation_id, scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT request,job FROM selected_material_v13_operations WHERE id=?", (operation_id,)).fetchone()
            need(row is not None and row[0] == canonical([preparation_id, scope, input_sha]), "REVIEWED_START_NOT_RECORDED_OR_CONFLICT")
            return self.status(row[1], scope, input_sha)