"""New-version immutable preparation/jobs/results under the existing DB owner."""
from .path_a_assessment import canonical, digest, load, require, scope, sha, validate_predecessor


def _attach_closed_existing_no_ddl(owner):
    """Private original constructor attachment; no __init__, DDL or UPDATE."""
    import sys
    import types
    from .application import Store
    require(type(owner) is Store, "CLOSED_EXISTING_NAMESPACE_OWNER_CLASS")
    frame = sys._getframe(1)
    module = sys.modules.get("mas_installed_product.backend.application")
    require(type(module) is types.ModuleType and vars(module).get("Store") is Store and
            frame.f_code is Store._open_closed_existing_no_ddl.__code__ and
            frame.f_globals is vars(module) and type(frame.f_back) is types.FrameType and
            frame.f_back.f_code is Store.__init__.__code__ and
            frame.f_back.f_globals is vars(module),
            "CLOSED_EXISTING_NAMESPACE_FIXED_CONSTRUCTOR_CALLER")
    retained = vars(owner).get("_closed_existing_no_ddl_resources")
    require(type(retained) is tuple and len(retained) == 5 and
            retained[0] is owner._db and retained[1] is owner._mutex and
            retained[2] is owner._lock and retained[3] is owner._production_custody and
            owner._db is not None and owner._lock is not None and
            owner._owned_resource_closes[0]["resource"] is owner._db and
            owner._owned_resource_closes[1]["resource"] is owner._lock and
            owner._production_custody["initialization"] == "existing_only",
            "CLOSED_EXISTING_NAMESPACE_SAME_ORIGINAL_RESOURCES")
    with owner._mutex:
        previous = vars(owner).get("_path_a_namespace")
        if previous is not None:
            require(type(previous) is AssessmentStore and vars(previous).get("owner") is owner,
                    "CLOSED_EXISTING_NAMESPACE_ORIGINAL_ASSOCIATION")
            return previous
        # The authenticated Source class is attached to the acquired original
        # owner; this mechanical namespace object is not an accepted Root input.
        result = object.__new__(AssessmentStore)
        result.owner = owner
        owner._path_a_namespace = result
        return result



class AssessmentStore:
    def __init__(self, owner):
        self.owner = owner
        with owner._mutex:
            require(not hasattr(owner, "_path_a_namespace"), "NAMESPACE_ALREADY_BOUND")
            with owner._transaction():
                owner._db.execute("CREATE TABLE IF NOT EXISTS path_a_v2_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, payload BLOB NOT NULL, sha TEXT NOT NULL, registry_sha TEXT NOT NULL)")
                owner._db.execute("CREATE TABLE IF NOT EXISTS path_a_v2_jobs (id TEXT PRIMARY KEY, preparation_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT, payload BLOB, sha TEXT)")
                owner._db.execute("CREATE TABLE IF NOT EXISTS path_a_v2_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job_id TEXT NOT NULL)")
                owner._db.execute("UPDATE path_a_v2_jobs SET state='INTERRUPTED' WHERE state='RUNNING'")
            owner._path_a_namespace = self

    def _terminal_without_result(self, job_id, expected_scope, input_sha, target):
        """Internal first-winner transition; no process termination or retry.

        Cancellation wins only if it commits before sealing. It does not prove
        an already-running callback has stopped; the callback's late result is
        rejected. Existing terminal states and sealed payloads are immutable.
        """
        require(target in ("CANCELLED", "FAILED", "INTERRUPTED"), "TERMINAL_STATE_REQUIRED")
        with self.owner._transaction():
            current = self.status(job_id, expected_scope, input_sha)
            require(current["state"] in ("RUNNING", "COMPLETED", "CANCELLED", "FAILED", "INTERRUPTED"),
                    "UNKNOWN_JOB_STATE")
            if current["state"] == "RUNNING":
                self.owner._db.execute("UPDATE path_a_v2_jobs SET state=? WHERE id=? AND state='RUNNING'",
                                       (target, job_id))
            return self.status(job_id, expected_scope, input_sha)

    def cancel(self, job_id, expected_scope, input_sha):
        return self._terminal_without_result(job_id, expected_scope, input_sha, "CANCELLED")

    def fail(self, job_id, expected_scope, input_sha):
        return self._terminal_without_result(job_id, expected_scope, input_sha, "FAILED")

    def interrupt(self, job_id, expected_scope, input_sha):
        return self._terminal_without_result(job_id, expected_scope, input_sha, "INTERRUPTED")

    def prepare(self, request, registry_sha):
        raw = canonical(request)
        rid = request["request_id"]
        with self.owner._transaction():
            previous = self.predecessor(request)
            validate_predecessor(request, previous)
            row = self.owner._db.execute("SELECT payload,registry_sha FROM path_a_v2_preparations WHERE id=?", (rid,)).fetchone()
            require(row is None or (row[0] == raw and row[1] == registry_sha), "IDEMPOTENCY_CONFLICT")
            if row is None:
                self.owner._db.execute("INSERT INTO path_a_v2_preparations VALUES (?,?,?,?,?)", (rid, canonical(scope(request)), raw, sha(raw), registry_sha))
        return {"preparation_id": rid, "input_sha256": sha(raw), "state": "PREPARED", "scope": scope(request)}

    def preparation(self, preparation_id, expected_scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT scope,payload,sha,registry_sha FROM path_a_v2_preparations WHERE id=?", (preparation_id,)).fetchone()
            require(row is not None, "PREPARATION_MISSING")
            require(row[0] == canonical(expected_scope) and row[2] == input_sha == sha(row[1]), "PREPARATION_BINDING")
            request = load(row[1])
            require(scope(request) == expected_scope, "PREPARATION_SCOPE")
            return request, row[3]

    def predecessor(self, request):
        if request["predecessor_result_id"] is None:
            return None
        return self.read_result(request["predecessor_result_id"], request["predecessor_result_sha256"], scope(request))

    def start(self, preparation_id, request_id, expected_scope, input_sha):
        operation = canonical({"preparation_id": preparation_id, "scope": expected_scope, "input_sha256": input_sha})
        with self.owner._transaction():
            self.preparation(preparation_id, expected_scope, input_sha)
            prior = self.owner._db.execute("SELECT request,job_id FROM path_a_v2_operations WHERE id=?", (request_id,)).fetchone()
            if prior is not None:
                require(prior[0] == operation, "IDEMPOTENCY_CONFLICT")
                return prior[1], False
            job_id = "VERIFY_SYNTHETIC_JOB_" + digest([preparation_id, expected_scope, input_sha])
            row = self.owner._db.execute("SELECT id FROM path_a_v2_jobs WHERE preparation_id=?", (preparation_id,)).fetchone()
            # Another Start id does not grant a rerun for the same preparation.
            execute = row is None
            if execute:
                self.owner._db.execute("INSERT INTO path_a_v2_jobs VALUES (?,?,'RUNNING',NULL,NULL,NULL)", (job_id, preparation_id))
            else:
                job_id = row[0]
            self.owner._db.execute("INSERT INTO path_a_v2_operations VALUES (?,?,?)", (request_id, operation, job_id))
        return job_id, execute

    def seal(self, job_id, result):
        raw, result_sha = canonical(result), digest(result)
        with self.owner._transaction():
            row = self.owner._db.execute("SELECT preparation_id,state,payload FROM path_a_v2_jobs WHERE id=?", (job_id,)).fetchone()
            require(row is not None, "JOB_MISSING")
            source, _ = self.preparation(row[0], result["scope"], result["input_sha256"])
            require(result["result_id"] == "VERIFY_SYNTHETIC_RESULT_" + job_id.removeprefix("VERIFY_SYNTHETIC_JOB_"), "RESULT_ID_BINDING")
            require(result["sealed"] is True and result["qualification"] == source["qualification"] and result["formal_consumption_allowed"] is False, "RESULT_CEILING")
            require(row[1] == "RUNNING" or (row[1] == "COMPLETED" and row[2] == raw), "IMMUTABLE_RESULT_CONFLICT")
            if row[1] == "RUNNING":
                self.owner._db.execute("UPDATE path_a_v2_jobs SET state='COMPLETED',result_id=?,payload=?,sha=? WHERE id=?", (result["result_id"], raw, result_sha, job_id))
        return self.read_result(result["result_id"], result_sha, result["scope"])

    def read_result(self, result_id, expected_hash, expected_scope):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT state,payload,sha,preparation_id FROM path_a_v2_jobs WHERE result_id=?", (result_id,)).fetchone()
            require(row is not None, "PREDECESSOR_MISSING")
            require(row[0] == "COMPLETED", "PREDECESSOR_UNSEALED")
            require(type(row[1]) is bytes and sha(row[1]) == row[2] == expected_hash, "PREDECESSOR_HASH")
            result = load(row[1])
            require(result["scope"] == expected_scope, "PREDECESSOR_SCOPE")
            require(result["result_id"] == result_id and result["sealed"] is True, "PREDECESSOR_UNSEALED")
            self.preparation(row[3], expected_scope, result["input_sha256"])
            require(result["report_view"]["rows"] == result["rows"] and result["report_view"]["scope"] == expected_scope, "REPORT_PARITY")
            require(result["report_view"]["slot_rows"] == result["slot_rows"], "REPORT_SLOT_PARITY")
            return {"result_id": result_id, "result_sha256": row[2], "result": result}

    def status(self, job_id, expected_scope, input_sha):
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT preparation_id,state,result_id,sha FROM path_a_v2_jobs WHERE id=?", (job_id,)).fetchone()
            require(row is not None, "JOB_MISSING")
            self.preparation(row[0], expected_scope, input_sha)
            result = None if row[1] != "COMPLETED" else self.read_result(row[2], row[3], expected_scope)
            return {"job_id": job_id, "preparation_id": row[0], "state": row[1], "scope": expected_scope, "input_sha256": input_sha, "sealed_result": result}

    def resolve_start(self, preparation_id, request_id, expected_scope, input_sha):
        operation = canonical({"preparation_id": preparation_id, "scope": expected_scope, "input_sha256": input_sha})
        with self.owner._mutex:
            row = self.owner._db.execute("SELECT request,job_id FROM path_a_v2_operations WHERE id=?", (request_id,)).fetchone()
            require(row is not None, "START_NOT_RECORDED")
            require(row[0] == operation, "IDEMPOTENCY_CONFLICT")
            return self.status(row[1], expected_scope, input_sha)
