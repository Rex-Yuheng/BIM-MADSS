"""Public LCC commands. Tokens select original Owner bindings, never paths."""
from __future__ import annotations
import copy
import re

from .admission import need
from .journal import canonical, digest

PREFIX = "/material-pipeline/lifecycle-cost"
LEGACY_SAVE = "mas-lcc-project-events-save/1.1"
SAVE = "mas-lcc-project-events-save/2.0"
EXECUTE = "mas-lcc-execute/1.0"
STANDARD_EXECUTE = "mas-standard-sensitivity-execute/1.0"
RECOVER = "mas-lcc-operation-recover/1.0"
TOOL = "execute_lcc_service_cashflow"
METHOD = "mas-lcc-service-cashflow/1.0"
ACTIONS = ("save_project_events", "read_project_events", "execute_lcc", "read_lcc_result", "recover_lcc_operation")


def request_id(value):
    need(type(value) is str and re.fullmatch(r"[A-Za-z0-9_:-]{1,200}", value)
         and value not in ("capabilities", "events", "calculate", "recover", "results", "operations"),
         "LCC_REQUEST_ID_REQUIRED")
    return value


def token(value, kind):
    need(type(value) is str and re.fullmatch("lcc-"+kind+r":[a-f0-9]{64}", value),
         "LCC_BOUND_"+kind.upper()+"_TOKEN_REQUIRED")
    return value


def bound_token(kind, value):
    return "lcc-"+kind+":"+digest(value)


def parse_command(value, action):
    from production_owner_bridge_r1.core import document
    if type(value) is bytes:
        value=document(value)
    if action=="calculate" and type(value) is dict and value.get("schema_version")==STANDARD_EXECUTE:
        keys={"schema_version","request_id","scenario_id","scenario_version","baseline_result_id","baseline_result_sha256"}
        need(set(value)==keys,"STANDARD_SENSITIVITY_ID_VERSION_AND_BASELINE_ONLY_NO_NUMERIC_INPUT")
        request_id(value["request_id"])
        from standard_sensitivity_r1.profiles import resolve_standard_profile
        resolve_standard_profile(value["scenario_id"],value["scenario_version"])
        need(type(value["baseline_result_id"]) is str and
             re.fullmatch(r"mas-lcc-record:sha256:[a-f0-9]{64}",value["baseline_result_id"]) and
             type(value["baseline_result_sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}",value["baseline_result_sha256"]),
             "STANDARD_SENSITIVITY_EXACT_ORIGINAL_SAVED_BASELINE_REQUIRED")
        canonical(value)
        return copy.deepcopy(value)
    keys={"schema_version", "request_id"}
    schema={"events":SAVE,"calculate":EXECUTE,"recover":RECOVER}.get(action)
    need(schema is not None and type(value) is dict,"LCC_CLOSED_ACTION_REQUIRED")
    if action=="events":keys|={"freeze_token","expected_revision_token","event_set","economic_profile_token"}
    elif action=="calculate":keys|={"freeze_token","event_revision_token","economic_profile_token"}
    need(set(value)==keys and (value["schema_version"]==schema or action=="events" and value["schema_version"]==LEGACY_SAVE),"LCC_CLOSED_COMMAND_REQUIRED")
    request_id(value["request_id"])
    if action!="recover":token(value["freeze_token"],"freeze")
    if action=="events":
        if value["expected_revision_token"] is not None:token(value["expected_revision_token"],"revision")
        if value["economic_profile_token"] is not None:token(value["economic_profile_token"],"profile")
        from lcc_service_cashflow_r1.contracts import validate_user_event_set
        validate_user_event_set(value["event_set"])
        from lcc_service_cashflow_r1.contracts import EVENT_SET, RELATIVE_EVENT_SET
        need(value["event_set"]["schema_version"] == (RELATIVE_EVENT_SET if value["schema_version"] == SAVE else EVENT_SET),
             "LCC_COMMAND_AND_EVENT_CLOCK_SCHEMA_MUST_MATCH")
        if value["schema_version"] == SAVE:
            from standard_sensitivity_r1.relative import validate_relative_events
            validate_relative_events(value["event_set"], user_input=True)
    elif action=="calculate":
        token(value["event_revision_token"],"revision");token(value["economic_profile_token"],"profile")
    canonical(value)
    return copy.deepcopy(value)


def reason(error):
    value=str(error)
    return value if re.fullmatch(r"[A-Z0-9_:.-]{1,200}",value) else "LCC_ORIGINAL_OWNER_INPUT_OR_SOURCE_UNAVAILABLE"


def disposition(command=None, *, status, code=None, no_operation=False, persisted=False, **facts):
    command=command if type(command) is dict else {}
    return {"schema_version":"mas-lcc-owner-operation/1.0","status":status,
        "request_id":command.get("request_id"),"freeze_token":command.get("freeze_token"),
        "no_operation":bool(no_operation),"original_store_persisted":bool(persisted),
        "recovery_available":not no_operation and status in ("pending","unknown"),
        "retry_authorized":False,"reason":code,
        "operation_outcome":"unknown" if status in ("pending","unknown") else "settled",
        "read_starts_calculation":False,"scientific_ready":False,**copy.deepcopy(facts)}


def evidence_request(field, code, *, scope="lcc_project", **facts):
    return {"type":"EvidenceRequest","field":field,"reason":code,"affected_scope":scope,
        "required_role":"economic_assessment",**copy.deepcopy(facts)}


def unavailable_read(kind, code):
    """Closed, empty read shapes also apply before a Root use is bound."""
    common={"status":"unavailable","missing_requirements":[code],"read_only":True,
            "read_starts_calculation":False,"scientific_ready":False}
    if kind=="capabilities":
        from standard_sensitivity_r1.profiles import list_standard_profiles
        scenarios=list_standard_profiles()["profiles"]
        return {"schema_version":"mas-lcc-owner-capabilities/1.0",**common,
            "freeze_options":[],"profile_options":[],"service_options":[],"object_options":[],
            "schedule_event_options":[],"scaffold_system_options":[],"save_available":False,
            "calculate_available":False,"standard_sensitivity":{"status":"unavailable","execution_available":False,
                "reason":code,"missing_requirements":[code],"baseline_options":[],
                "profiles":[{**row,"scenario_id":row["profile_id"],"scenario_version":row["profile_version"],
                    "available":False,"missing_requirements":[code]} for row in scenarios],
                "selection_starts_calculation":False,"advanced_numeric_override":False}}
    if kind=="events":return {"schema_version":"mas-lcc-project-events-read/1.0",**common,"event_sets":[],"operations":[]}
    return {"schema_version":"mas-lcc-results-read/1.0",**common,"results":[]}
