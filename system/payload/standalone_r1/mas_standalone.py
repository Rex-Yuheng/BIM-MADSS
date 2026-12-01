"""Fixed standalone CLI: prepare / start / status / stop. No model or Codex API.

Legacy startup retains its accepted persistence profile. The current service
factory explicitly supplies the current project admission and exact installed
profile. Both use the original lifecycle and normal-close handoff.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from standalone_core import (Refused, Service, Supervisor, WindowsInventory, backed_write,
    canonical, control, digest, document, hidden_flags, launch, loopback_json,
    need, no_reparse, normal_path, serve)


HERE = Path(__file__).resolve().parent
RUNTIME = HERE.parent
MAS = RUNTIME / "mas"
WORKSPACE = None  # Bound from the original installer record before product input reads.
STATE = HERE / "runtime"
PYTHON = RUNTIME / "python_runtime/Scripts/python.exe"
CONTROL_PORT = 44939
OWNER_MODULE = "path_b_start_freeze_r1.runner_registered_current_use_r1"
FUTURE_OWNER_MODULE = "path_b_start_freeze_r1.runner_persistence_r1"
CONFIG = HERE / "deployment.json"
TEMPLATE = HERE / "deployment.template.json"
SERVICE_PORTS = {"owner": (44909, 44929), "api": (44919,), "web": (43808,)}


def client_service_endpoints():
    """The original service declaration, also consumed by installed clients."""
    return {name: {"host": "127.0.0.1", "port": SERVICE_PORTS[name][0],
                   "base_url": "http://127.0.0.1:" + str(SERVICE_PORTS[name][0])}
            for name in ("api", "web")}


def fixed_config():
    global WORKSPACE, STATE
    source = CONFIG if CONFIG.is_file() else TEMPLATE
    raw = source.read_bytes()
    config = document(raw)
    current = config["schema_version"] == "mas-standalone-fixed-deployment/1.1"
    portable = config["schema_version"] == "mas-standalone-fixed-deployment/1.2"
    need(config["schema_version"] in ("mas-standalone-fixed-deployment/1.0", "mas-standalone-fixed-deployment/1.1", "mas-standalone-fixed-deployment/1.2")
         and config["fixture_only"] is False, "FIXED_NONFIXTURE_DEPLOYMENT_REQUIRED")
    binding = config["owner_cold_start_binding"]
    if portable:
        need(type(binding) is dict and set(binding) == {"schema_version", "lifecycle_profile_ref", "ordinary_runtime_profile_ref",
             "initialization_receipt_locator", "active_project_locator"}
             and binding["schema_version"] == "mas-owner-cold-start-binding/1.2"
             and binding["initialization_receipt_locator"] == "installation/initialized.json"
             and binding["active_project_locator"] == "installation/active-project.json",
             "EXACT_INSTALLED_LIFECYCLE_OWNER_BINDING_REQUIRED")
        for name in ("lifecycle_profile_ref", "ordinary_runtime_profile_ref"):
            ref = binding[name]
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and type(ref["relative_path"]) is str and ref["relative_path"]
                 and not Path(ref["relative_path"]).is_absolute() and ".." not in Path(ref["relative_path"]).parts
                 and type(ref["bytes"]) is int and ref["bytes"] > 0
                 and type(ref["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", ref["sha256"]),
                 "EXACT_INSTALLED_LIFECYCLE_RECEIPT_REFERENCE_REQUIRED:" + name)
    elif current:
        need(type(binding) is dict and set(binding) == {"schema_version", "admission_id", "consumer_source_commit",
             "owner_module", "restart_policy", "initial_prior_owner_constructors", "persistence_version"}
             and binding["schema_version"] == "mas-standalone-root-persistence-profile/1.1"
             and binding["persistence_version"] == "current798_r1"
             and binding["admission_id"] == "ROOT-ECO-RESULT-PERSISTENCE-R5-20261011-R1"
             and type(binding["consumer_source_commit"]) is str and re.fullmatch(r"[a-f0-9]{40}", binding["consumer_source_commit"])
             and binding["owner_module"] == FUTURE_OWNER_MODULE
             and binding["restart_policy"] == "same_original_store_normal_close_existing_only"
             and type(binding["initial_prior_owner_constructors"]) is int and binding["initial_prior_owner_constructors"] == 9,
             "EXACT_VERSIONED_ROOT_PROFILE_REQUIRED")
    else:
        need(binding is None or (type(binding) is dict and binding.get("schema_version") ==
             "mas-standalone-root-persistence-profile/1.0"), "EXACT_LEGACY_ROOT_PROFILE_REQUIRED")
    if source == TEMPLATE:
        need(config["owner_cold_start_binding"] is None, "SOURCE_TEMPLATE_CANNOT_ACTIVATE_OWNER")
    if source == CONFIG:
        from installation_instance import read_instance_and_profile, resolve_installation_layout
        record, profile = read_instance_and_profile(RUNTIME)
        need(profile == config, "FIXED_DEPLOYMENT_CHANGED_DURING_INSTALLATION_READ")
        locations = resolve_installation_layout(record, profile, RUNTIME)
        if portable:
            need(binding["lifecycle_profile_ref"] == record["configuration_refs"]["lifecycle_profile"],
                 "LIFECYCLE_PROFILE_MUST_MATCH_INDEPENDENT_INSTALLER_SELECTION")
            need(binding["ordinary_runtime_profile_ref"] == record["configuration_refs"]["runtime_profile"],
                 "ORDINARY_RUNTIME_PROFILE_MUST_MATCH_INDEPENDENT_INSTALLER_SELECTION")
            config["_installation_id"] = record["installation_id"]
        WORKSPACE, STATE = locations["data_root"], locations["state_root"]
    else:
        WORKSPACE = None
    config["_profile_origin"] = "Root_installed_profile" if source == CONFIG else "unbound_Source_template"
    config["_profile_raw"] = raw
    return config


def validate_root_profile_rows(config, raw, receipt, delivery):
    """Pure structural/pin check after the fixed owning admission validated Root."""
    binding = config["owner_cold_start_binding"]
    current = config.get("schema_version") in ("mas-standalone-fixed-deployment/1.1", "mas-standalone-fixed-deployment/1.2")
    fields = {"schema_version", "admission_id", "consumer_source_commit",
        "owner_module", "restart_policy", "initial_prior_owner_constructors"}
    need(type(binding) is dict and set(binding) == fields | ({"persistence_version"} if current else set()),
         "EXACT_ROOT_OWNER_PROFILE_BINDING_REQUIRED")
    need(binding["schema_version"] == ("mas-standalone-root-persistence-profile/1.1" if current else
                                      "mas-standalone-root-persistence-profile/1.0")
         and (not current or binding["persistence_version"] == "current798_r1")
         and binding["admission_id"] == receipt["admission_id"]
         and binding["consumer_source_commit"] == receipt["consumer"]["source"]["commit"]
         and binding["owner_module"] == FUTURE_OWNER_MODULE
         and binding["restart_policy"] == "same_original_store_normal_close_existing_only"
         and type(binding["initial_prior_owner_constructors"]) is int
         and binding["initial_prior_owner_constructors"] == 9, "ROOT_OWNER_PROFILE_SCOPE_OR_COUNTER_MISMATCH")
    installed = CONFIG.relative_to(WORKSPACE).as_posix()
    copies = [r for r in delivery["copy_vector"] if r["installed_relative_to_workspace"] == installed]
    originals = [r for r in delivery["root_source"]["members"] if r["installed_relative_to_workspace"] == installed]
    need(len(copies) == len(originals) == 1 and copies[0] == originals[0]
         and copies[0]["bytes"] == len(raw) and copies[0]["sha256"] == digest(raw),
         "DEPLOYMENT_PROFILE_NOT_EXACT_ACCEPTED_ROOT_COPY_MEMBER")
    observed = receipt["observation"]
    need(config["freeze"]["freeze_id"] == observed["freeze_id"]
         and config["freeze"]["saved_record_sha256"] == observed["saved_freeze_record_sha256"]
         and config["project_context"]["context_id"] == observed["project_context_id"],
         "ROOT_OWNER_PROFILE_FREEZE_OR_CONTEXT_MISMATCH")
    owner = receipt["owner_store_identity"]
    expected = config["original_store"]
    need(normal_path(owner["database_path"]) == normal_path(WORKSPACE / expected["relative_path"])
         and owner["device"] == expected["device"] and owner["inode"] == expected["inode"]
         and owner["owner_scope"] == expected["scope"] and owner["project_id"] == expected["project_id"],
         "ROOT_OWNER_PROFILE_ORIGINAL_STORE_MISMATCH")


def bind_root_profile(config):
    if config.get("schema_version") == "mas-standalone-fixed-deployment/1.2":
        from normal_entry_pool_bridge_r1 import bind_installed_project_runtime
        return bind_installed_project_runtime()
    if config["owner_cold_start_binding"] is None:
        return None
    sys.path.insert(0, str(MAS)) if str(MAS) not in sys.path else None
    from eco_result_persistence_r1.admission import PersistenceAdmission, DELIVERY
    admission = PersistenceAdmission()
    try:
        admission.load()
        admission.preflight_original_observation()
        raw = admission.authority.read(CONFIG.relative_to(WORKSPACE).as_posix())
        need(raw == config["_profile_raw"], "ROOT_PROFILE_CHANGED_DURING_ADMISSION")
        delivery = document(admission.authority.read(getattr(admission, "delivery_path", DELIVERY)))
        validate_root_profile_rows(config, raw, admission.receipt, delivery)
        admission.authority.assert_source_refs([{ "path": r["relative_path"], "bytes": r["bytes"],
            "sha256": r["sha256"] } for r in config["source_pins"]])
        admission.replay()
        config["_root_profile_sha256"] = digest(raw)
        return admission
    except BaseException:
        admission.close()
        raise


def read_pin(pin):
    relative = pin["relative_path"]
    need(type(relative) is str and "\\" not in relative and not Path(relative).is_absolute()
         and ".." not in Path(relative).parts, "WORKSPACE_RELATIVE_EXACT_PIN_REQUIRED")
    path = no_reparse(WORKSPACE / relative)
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        need(before.st_nlink == 1, "SINGLE_LINK_SOURCE_REQUIRED:" + relative)
        raw = stream.read()
        after = os.fstat(stream.fileno())
    signature = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_nlink)
    need(signature(before) == signature(after) == signature(path.stat()), "SOURCE_CHANGED_DURING_READ:" + relative)
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "EXACT_PIN_MISMATCH:" + relative)
    return raw


def check_store_physical(config, *, read_header=True):
    """Read-only file identity inspection, with no SQLite connection or recovery."""
    expected = config["original_store"]
    path = no_reparse(WORKSPACE / expected["relative_path"])
    need(path.is_file(), "ORIGINAL_STORE_MISSING_CREATION_OR_REPLACEMENT_FORBIDDEN")
    current = path.stat()
    need(current.st_nlink == 1 and (current.st_dev, current.st_ino) ==
         (expected["device"], expected["inode"]), "ORIGINAL_STORE_PHYSICAL_IDENTITY_MISMATCH")
    if read_header:
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            header = stream.read(100)
            after = os.fstat(stream.fileno())
        need((before.st_dev, before.st_ino) == (after.st_dev, after.st_ino) ==
             (current.st_dev, current.st_ino), "ORIGINAL_STORE_CHANGED_DURING_PHYSICAL_INSPECTION")
        need(header.startswith(b"SQLite format 3\0") and len(header) == 100,
             "ORIGINAL_SQLITE_HEADER_REQUIRED")
    sidecars = {}
    for suffix in ("-journal", "-wal", "-shm"):
        member = no_reparse(path.with_name(path.name + suffix))
        sidecars[suffix] = {"present": member.exists(),
            "bytes": member.stat().st_size if member.exists() else None}
    return {"database_path": str(path), "device": current.st_dev, "inode": current.st_ino,
            "bytes": current.st_size, "sidecars": sidecars,
            "SQLite_connected": False, "Store_constructed": False, "store_created": False}


def check_freeze(value, config):
    expected = config["freeze"]
    need(value.get("schema_version") == "mas-path-b-actual-input-freeze-read/1.0"
         and value.get("status") == "actual_inputs_frozen" and value.get("fixture_only") is False,
         "EXACT_ORIGINAL_OWNER_FREEZE_REQUIRED")
    need(all(value.get(k) == expected[k] for k in ("freeze_id", "input_sha256", "saved_record_sha256")),
         "CURRENT_FREEZE_IDENTITY_MISMATCH")
    raw = value["original_saved_raw_utf8"].encode("utf-8")
    need(digest(raw) == expected["saved_record_sha256"] and
         document(raw)["actual_inputs"] == value["actual_inputs"] and
         digest(canonical(value["actual_inputs"])) == expected["input_sha256"],
         "SAVED_FREEZE_OR_INPUT_ORIGINAL_BYTES_MISMATCH")
    accepted = value["owner_acceptance"]
    need(accepted.get("accepted_saved_by_original_owner") is True and accepted.get("fixture_only") is False
         and accepted.get("owner_scope") == config["original_store"]["scope"],
         "CURRENT_FREEZE_ORIGINAL_OWNER_SCOPE_MISMATCH")
    need(value.get("numeric_projection", {}).get("projection_sha256") == expected["projection_sha256"],
         "REGISTERED_NUMERIC_PROJECTION_MISMATCH")
    return True


def owner_health(config):
    live = loopback_json(44909, "/status.json")
    need(live.get("schema_version") == "mas-owner-live-status/1.0"
         and live.get("state") == "observed" and live.get("diagnostic_only") is True
         and live.get("request_triggers_owner_read") is False
         and live.get("scientific_execution") is False
         and live.get("formal_search_enabled") is False, "OWNER_LIVE_STATUS_CONTRACT_MISMATCH")
    observed = live["observation"]["owner_read"]
    effects = observed["effects"]
    need(effects.get("original_owner_active") is True and effects.get("Store_constructor_calls") == 1
         and effects.get("current_freeze_id") == config["freeze"]["freeze_id"]
         and type(effects.get("prior_observed_Store_constructors")) is int
         and effects["prior_observed_Store_constructors"] >= config["constructor_history"]["prior_observed"],
         "ORIGINAL_OWNER_LIFECYCLE_IDENTITY_OR_COUNTER_MISMATCH")
    need(observed.get("scope_source_sha256") == config["original_store"]["scope_source_pin"]["sha256"]
         and observed.get("scientific_execution_qualification_created") is False,
         "ORIGINAL_OWNER_SOURCE_SCOPE_MISMATCH")
    return check_freeze(loopback_json(44929, "/current-freeze.json"), config)


def api_health(config):
    context = loopback_json(44919, "/api/project-context")
    need(context.get("context_id") == config["project_context"]["context_id"]
         and context.get("context") == config["project_context"]["context"]
         and context.get("scope") == "project_inputs_not_scientific_result_rebinding",
         "PROJECT_API_CONTEXT_IDENTITY_MISMATCH")
    return check_freeze(loopback_json(44919, "/api/path-b/current-freeze"), config)


def web_health(config):
    status = loopback_json(43808, "/runtime-status.json")
    need(status.get("schema_version") == "mas-local-display-runtime/1.0" and status.get("state") == "ready"
         and all(status.get(k) is False for k in ("ENV_executed", "Store_written", "Host_called", "Start_B_started")),
         "WEB_READ_ONLY_DISPLAY_CONTRACT_MISMATCH")
    return check_freeze(loopback_json(43808, "/path-b-current-freeze.json"), config)


def dependency_check(*, development_tools=True):
    need(PYTHON.is_file(), "FIXED_PROJECT_PYTHON_MISSING")
    node = shutil.which("node.exe") if os.name == "nt" else shutil.which("node")
    need(node is not None and Path(node).is_file(), "NODE_EXECUTABLE_MISSING")
    if development_tools:
        need(shutil.which("git") is not None, "REGISTERED_SOURCE_GIT_REPLAY_DEPENDENCY_MISSING")
    result = subprocess.run([str(PYTHON), "-B", "-X", "utf8", "-c",
        "import sys,importlib.util,json; names=['fastapi','uvicorn','pydantic','multipart','jsonschema']; "
        "print(json.dumps({'python':sys.executable,'base_python':sys._base_executable,"
        "'missing':[n for n in names if importlib.util.find_spec(n) is None]}))"],
        capture_output=True, timeout=15, creationflags=hidden_flags())
    need(result.returncode == 0, "PROJECT_PYTHON_DEPENDENCY_PROBE_FAILED:" +
         result.stderr.decode("utf-8")[-800:])
    info = document(result.stdout)
    need(not info["missing"], "REQUIRED_PYTHON_DEPENDENCIES_MISSING:" + ",".join(info["missing"]))
    result = subprocess.run([node, "--version"], capture_output=True, timeout=10, creationflags=hidden_flags())
    need(result.returncode == 0, "NODE_RUNTIME_UNAVAILABLE")
    info.update(node=node, node_version=result.stdout.decode().strip())
    return info


def source_preflight(config):
    """Existing runner's no --run mode: full retained Source/input validation only."""
    module = FUTURE_OWNER_MODULE if config["owner_cold_start_binding"] is not None else OWNER_MODULE
    result = subprocess.run([str(PYTHON), "-B", "-X", "utf8", "-m", module], cwd=MAS,
        capture_output=True, timeout=45, creationflags=hidden_flags(),
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"})
    need(result.returncode == 0, "ORIGINAL_OWNER_SOURCE_PREFLIGHT_REFUSED:" +
         result.stderr.decode("utf-8", errors="replace")[-1000:])
    rows = [document(line) for line in result.stdout.splitlines() if line.strip().startswith(b"{")]
    observed = next((r for r in rows if r.get("operation") == "registered_current_use_preflight"), None)
    need(observed is not None and observed.get("status") == "prepared_not_executed"
         and observed.get("input_sha256") == config["freeze"]["input_sha256"]
         and observed.get("Store_constructor_calls") == 0 and observed.get("Start_B_started") is False
         and observed.get("ENV_calls") == 0, "ZERO_STORE_EXACT_FREEZE_SOURCE_PREFLIGHT_REQUIRED")
    return {"operation": observed["operation"], "input_sha256": observed["input_sha256"],
            "Store_constructor_calls": 0, "ENV_calls": 0, "Start_B_started": False}


def preflight(config, observations, *, full_source=True, admission=None, lifecycle=None):
    result = {"ready": False, "checks": {}, "blocking_reasons": [],
        "owner_cold_start": {"status": "unavailable", "reason": "EXACT_ROOT_PERSISTENCE_AND_NORMAL_CLOSE_HANDOFF_NOT_BOUND",
            "future_module": FUTURE_OWNER_MODULE, "constructor_floor_observed": 9,
            "historical_constructor_count_reset": False}}
    checks = result["checks"]
    jobs = {
        "fixed_sources": lambda: [len(read_pin(pin)) for pin in config["source_pins"]],
        "root_registration": lambda: document(read_pin(config["root_registration_pin"]))["registration_id"],
        "original_scope": lambda: document(read_pin(config["original_store"]["scope_source_pin"]))["local_project_scope"],
        "constructor_history": lambda: document(read_pin(config["constructor_history"]["transition_pin"]))["actual_owner_started"],
        "original_store_physical_identity": lambda: check_store_physical(config),
        "dependencies": dependency_check,
    }
    if full_source:
        jobs["original_source_and_freeze_preflight"] = lambda: source_preflight(config)
    for name, job in jobs.items():
        try:
            value = job()
            if name == "constructor_history":
                need(value["prior_observed_Store_constructors"] == 8 and
                     value["Store_constructor_calls_this_process"] == 1 and
                     value["observed_Store_constructors_including_this_process"] == 9,
                     "ORIGINAL_CONSTRUCTOR_HISTORY_MISMATCH")
            if name == "original_scope":
                need(normal_path(value["store"]["database_path"]) == normal_path(
                     WORKSPACE / config["original_store"]["relative_path"]), "SCOPE_ORIGINAL_STORE_PATH_MISMATCH")
            checks[name] = {"status": "passed", "observation": value}
        except (OSError, ValueError, KeyError, Refused, subprocess.SubprocessError) as error:
            checks[name] = {"status": "unavailable", "reason": str(error)}
            result["blocking_reasons"].append(str(error))
    try:
        context = document((RUNTIME / "business_state_r1/project-context.json").read_bytes())
        need(context["context_id"] == config["project_context"]["context_id"]
             and context["context"] == config["project_context"]["context"], "LOCAL_PROJECT_CONTEXT_CHANGED")
        checks["project_context"] = {"status": "passed", "context_id": context["context_id"]}
    except (OSError, ValueError, KeyError, Refused) as error:
        result["blocking_reasons"].append(str(error))
    for name, observation in observations.items():
        if observation["state"] not in ("healthy", "missing"):
            result["blocking_reasons"].append("SERVICE_OBSERVATION_UNSAFE:" + name + ":" + observation["state"])
    if admission is not None:
        try:
            admission.replay()
            result["owner_cold_start"] = {"status": "Root_profile_bound_requires_normal_close",
                "root_profile_sha256": config["_root_profile_sha256"], "admission_pin": admission.admission_pin,
                "owner_module": FUTURE_OWNER_MODULE, "constructor_count_reset": False}
            if observations["owner"]["state"] == "missing":
                prior = lifecycle.next_prior()
                result["owner_cold_start"].update(status="qualified_for_serial_original_owner_start", prior_observed=prior,
                                                 constructor_calls_next_process="not_observed_yet")
        except (OSError, ValueError, KeyError, Refused) as error:
            result["blocking_reasons"].append(str(error))
    elif observations["owner"]["state"] != "healthy":
        result["blocking_reasons"].append("EXACT_ROOT_PERSISTENCE_AND_NORMAL_CLOSE_HANDOFF_NOT_BOUND")
    result["ready"] = not result["blocking_reasons"]
    return result


class _BorrowedCurrentAdmission:
    """The current service layer owns this already-loaded admission's close."""
    def __init__(self, current):
        self.current = current

    def replay(self):
        return self.current.replay()

    def close(self):
        pass


def current_config(current_admission):
    """Use the exact installed profile and current qualified original project.

    Legacy profile fields remain immutable provenance. They do not select the
    current task, freeze, source build, result, or constructor count.
    """
    global WORKSPACE, STATE
    from copy import deepcopy
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    instance, installed = installation_instance_and_profile()
    from installation_instance import resolve_installation_layout
    locations = resolve_installation_layout(instance, installed, RUNTIME)
    WORKSPACE, STATE = locations["data_root"], locations["state_root"]
    config = deepcopy(installed)
    if instance.get("schema_version") in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"):
        from normal_entry_pool_bridge_r1 import (bind_installed_project_runtime, read_installed_lifecycle_profile,
                                                 replay_installation_source)
        from standalone_r1.installation_initializer import InstallationRuntimeAdmission
        if current_admission is None:
            admission = bind_installed_project_runtime()
        else:
            admission = current_admission
            need(type(admission) is InstallationRuntimeAdmission and admission.library_only is False
                 and admission.record == instance and admission.config == installed and admission.layout == locations
                 and admission.profile_ref == instance["configuration_refs"]["lifecycle_profile"]
                 and admission.read_exact is read_installed_lifecycle_profile
                 and admission.source_check is replay_installation_source,
                 "CURRENT_PORTABLE_GENUINE_LIFECYCLE_ADMISSION_REQUIRED")
            admission.replay()
        project = admission.original_project_scope
        config["original_store"] = {"relative_path": admission.database_path.relative_to(WORKSPACE).as_posix(),
            "project_id": project["project_id"], "scope": deepcopy(project["scope"]),
            "device": project["store"]["device"], "inode": project["store"]["inode"]}
        config["_store_continuity"] = admission.store_continuity
        config["_sqlite_state"] = admission.sqlite_state
        config["_root_profile_sha256"] = instance["configuration_refs"]["deployment"]["sha256"]
        config["_installation_id"] = instance["installation_id"]
        config["_profile_origin"] = "original_installer_parameterized_current_project"
        return config, admission, instance
    need(current_admission is not None, "CURRENT_PROJECT_ADMISSION_REQUIRED")
    current_admission.replay()
    expected = config["original_store"]
    project = current_admission.policy["original_store"]
    need(config.get("schema_version") in ("mas-standalone-fixed-deployment/1.0", "mas-standalone-fixed-deployment/1.1")
         and config.get("fixture_only") is False and expected["project_id"] == project["project_id"]
         and expected["scope"] == project["scope"]
         and expected["scope"]["mode_id"] in ("material_mode", "component_mode")
         and normal_path(WORKSPACE / expected["relative_path"]) == normal_path(project["store"]["database_path"])
         and all(expected[key] == project["store"][key] for key in ("device", "inode")),
         "CURRENT_PROFILE_QUALIFIED_ORIGINAL_PROJECT_MISMATCH")
    config["_root_profile_sha256"] = instance["configuration_refs"]["deployment"]["sha256"]
    config["_profile_origin"] = "original_installer_exact_profile_current_project"
    return config, _BorrowedCurrentAdmission(current_admission), instance


def current_prior(lifecycle):
    # Current startup resumes the original lifecycle. It cannot reconstruct a
    # missing ledger from the historical nine-constructor/freeze bootstrap.
    if lifecycle.config.get("schema_version") == "mas-standalone-fixed-deployment/1.2":
        return lifecycle.read_constructor_count()  # Original genesis/count only; before_spawn admits the Store.
    need(lifecycle.path.is_file() and lifecycle.started_path.is_file(),
         "CURRENT_ORIGINAL_LIFECYCLE_MISSING_NO_INITIAL_HANDOFF_OR_COUNTER_RESET")
    return lifecycle.next_prior()


def current_preflight(config, observations, *, admission, lifecycle):
    result = {"ready": False, "checks": {}, "blocking_reasons": [],
              "owner_cold_start": {"status": "unavailable", "constructor_count_reset": False}}
    jobs = {"current_project_admission": admission.replay,
            "original_store_physical_identity": lambda: check_store_physical(config),
            "dependencies": lambda: dependency_check(development_tools=False)}
    for name, job in jobs.items():
        try:
            value = job()
            result["checks"][name] = {"status": "passed", "observation": value}
        except (OSError, ValueError, KeyError, Refused, subprocess.SubprocessError) as error:
            result["checks"][name] = {"status": "unavailable", "reason": str(error)}
            result["blocking_reasons"].append(str(error))
    for name, observation in observations.items():
        if observation["state"] not in ("healthy", "missing"):
            result["blocking_reasons"].append("SERVICE_OBSERVATION_UNSAFE:" + name + ":" + observation["state"])
    try:
        result["owner_cold_start"].update(status="current_project_bound_existing_lifecycle_only",
            root_profile_sha256=config["_root_profile_sha256"], historical_task_input_required=False)
        if observations["owner"]["state"] == "missing":
            result["owner_cold_start"].update(status="qualified_for_serial_original_owner_start",
                prior_observed=current_prior(lifecycle), constructor_calls_next_process="not_observed_yet")
    except (OSError, ValueError, KeyError, Refused) as error:
        result["blocking_reasons"].append(str(error))
    result["ready"] = not result["blocking_reasons"]
    return result


def production_supervisor(*, full_source=True, startup_profile="legacy_persistence", current_admission=None):
    need(startup_profile in ("legacy_persistence", "current"), "EXPLICIT_STARTUP_PROFILE_REQUIRED")
    current = startup_profile == "current"
    if current:
        config, admission, installation = current_config(current_admission)
    else:
        config = fixed_config()
        admission = bind_root_profile(config)
    from owner_lifecycle import OwnerLifecycle
    lifecycle = OwnerLifecycle(root=STATE, workspace=WORKSPACE, config=config,
                               process_absent=WindowsInventory().process_absent)
    try:
        dependencies = dependency_check(development_tools=not current)
    except BaseException:
        if admission is not None and admission is not current_admission:
            admission.close()
        raise
    python_paths = {normal_path(PYTHON), normal_path(dependencies["base_python"])}
    def python_identity(proc):
        return normal_path(proc["executable"]) in python_paths
    def owner_identity(proc):
        return python_identity(proc) and bool(re.search(r"(?:^|\s)-m\s+(?:" + re.escape(OWNER_MODULE) + "|" +
            re.escape(FUTURE_OWNER_MODULE) + r")(?:\s|$)",
            proc["command_line"])) and "--run" in proc["command_line"] and "--watch" in proc["command_line"]
    api_path = normal_path(HERE / "api_launcher.py")
    def api_identity(proc):
        command = proc["command_line"].replace("\\", "/").lower()
        return python_identity(proc) and ("project_context_api.py" in command or api_path.replace("\\", "/").lower() in command)
    def node_identity(proc):
        return normal_path(proc["executable"]) == normal_path(dependencies["node"]) and any(
            entry in proc["command_line"] for entry in ("runtime-server.mjs", "display_server.mjs"))
    def owner_command():
        admission.replay()
        return (str(PYTHON), "-B", "-X", "utf8", "-m", FUTURE_OWNER_MODULE, "--run", "--watch",
                "--interval", "30", "--prior-owner-constructors",
                str(current_prior(lifecycle) if current else lifecycle.next_prior()))
    def service_health(name):
        if not current:
            return {"owner": owner_health, "api": api_health, "web": web_health}[name](config)
        from eco_start_wait_r1 import owner_health as current_owner_health, current_client_health
        if name == "owner":
            return current_owner_health(loopback_json, None, profile="current", original_store=config["original_store"])
        return current_client_health(loopback_json, service=name, original_store=config["original_store"],
            source_identity=installation["source_origin"], installation_id=installation["installation_id"],
            supervisor_session_id=supervisor.session, fixture_only=supervisor.fixture_only)
    from standalone_core import installed_diagnostic_files
    diagnostics = installed_diagnostic_files(STATE) if config.get("schema_version") == "mas-standalone-fixed-deployment/1.2" else None
    services = [
        Service("owner", SERVICE_PORTS["owner"], owner_command if admission is not None else None,
                MAS, "stop-normal-owner", owner_identity, lambda: service_health("owner"),
                lifecycle.before_spawn if admission else None, lifecycle.on_spawn if admission else None,
                lifecycle.on_line if admission else None, lifecycle.after_stop if admission else None, diagnostics=diagnostics),
        Service("api", SERVICE_PORTS["api"], (str(PYTHON), "-B", "-X", "utf8", str(HERE / "api_launcher.py")),
                MAS, "stop-project-context-api", api_identity, lambda: service_health("api"), diagnostics=diagnostics),
        Service("web", SERVICE_PORTS["web"], (dependencies["node"], str(HERE / "display_server.mjs"),
                "--port", str(SERVICE_PORTS["web"][0]), "--mas-status-port", str(SERVICE_PORTS["owner"][0])), RUNTIME,
                "stop-read-only-display", node_identity, lambda: service_health("web"), diagnostics=diagnostics),
    ]
    supervisor = Supervisor(root=STATE, services=services,
        preflight=lambda observations: current_preflight(config, observations, admission=admission, lifecycle=lifecycle)
            if current else preflight(config, observations, full_source=full_source,
                                      admission=admission, lifecycle=lifecycle))
    supervisor.admission, supervisor.lifecycle, supervisor.config = admission, lifecycle, config
    if config.get("schema_version") == "mas-standalone-fixed-deployment/1.2":
        # Historical readers retain their selected serve/identity protocol.
        supervisor.bind_original_lifetime = lambda lock: (
            lifecycle.bind_original_lifetime(lock, runtime_root=RUNTIME)
            if not (getattr(lifecycle._load, "__self__", None) is lifecycle
                    and getattr(lifecycle._load, "__func__", None) is OwnerLifecycle._load) else
            # The same supervisor verifies Store bytes before the Owner spawn.
            lifecycle.ensure_restart_safe(lifetime_lock=lock, runtime_root=RUNTIME, verify_store=False))
    return supervisor


def verify_completed_stop_records(state, control_record, ledger, *, installation_id):
    """Validate original close records already held by the caller."""
    import standalone_core as core
    from owner_lifecycle import closed_attempt_evidence, normal_close

    session = state.get("session_id")
    need(state.get("schema_version") == control_record.get("schema_version") == core.SCHEMA
         and state.get("fixture_only") is control_record.get("fixture_only") is False
         and type(session) is str and re.fullmatch(r"[a-f0-9]{32}", session)
         and session == control_record.get("session_id")
         and type(state.get("supervisor_pid")) is int and state["supervisor_pid"] > 0
         and state["supervisor_pid"] == control_record.get("pid")
         and control_record.get("port") == CONTROL_PORT
         and state.get("operation") in ("stopped", "last_project_client_idle_closed", "late_original_stop_completed")
         and not state.get("attached"), "COMPLETED_STOP_ORIGINAL_SESSION_REQUIRED")
    children, stops = state.get("managed_children"), state.get("stop_observations")
    need(type(children) is dict and set(children) == {"owner", "api", "web"}
         and type(stops) is list and len(stops) == 3
         and {row.get("service") for row in stops} == set(children), "COMPLETED_STOP_THREE_ORIGINAL_CHILDREN_REQUIRED")
    build = children["owner"]["process_creation"]["selected_build"]
    need(type(build) is dict and set(build) == {"commit", "tree", "members_sha256"}
         and all(type(build[k]) is str and re.fullmatch(r"[a-f0-9]{40}" if k != "members_sha256" else r"[a-f0-9]{64}", build[k]) for k in build), "COMPLETED_STOP_RECORDED_BUILD_REQUIRED")
    for row in stops:
        name = row["service"]
        child = children[name]
        creation = child["process_creation"]
        need(type(row.get("exit_code")) is int and type(row.get("forced")) is bool
             and row.get("status") == ("closed" if row["exit_code"] == 0 else "closed_with_error")
             and row.get("lifecycle_error") is None and child.get("lifecycle_error") is None
             and row.get("exit_code") == child.get("exit_code") and child.get("stop_requested") is True
             and row.get("process_creation") == creation and row.get("listener_process") == child.get("listener_process")
             and row.get("pid") == child.get("pid") == creation.get("pid")
             and row.get("ownership") == child.get("ownership") == "supervisor_spawned_retained_Popen"
             and creation.get("schema_version") == "mas-retained-process-creation/1.0"
             and creation.get("ownership") == "original_creator_retained_Popen_and_streams"
             and creation.get("creator_pid") == state["supervisor_pid"]
             and creation.get("creator_context", {}).get("supervisor_session_id") == session
             and creation.get("selected_build") == build and Path(creation.get("cwd", "")) in (RUNTIME, MAS)
             and (name == "web" or row.get("exit_code") == 0 and row.get("forced") is False), "COMPLETED_STOP_ORIGINAL_CHILD_CLOSE_REQUIRED:" + name)
    need(ledger.get("installation_id") == installation_id and ledger.get("attempts"), "COMPLETED_STOP_INSTALLATION_LEDGER_REQUIRED")
    owner = children["owner"]
    attempt = ledger["attempts"][-1]
    need(attempt.get("closed_verified") is True and attempt.get("launcher_pid") == owner["launcher_pid"]
         and attempt.get("creator_context") == owner["process_creation"]["creator_context"]
         and attempt.get("stdout_path") == owner["stdout"], "COMPLETED_STOP_ORIGINAL_OWNER_CLOSE_REQUIRED")
    proof = closed_attempt_evidence(attempt, installation_id=ledger["installation_id"])
    normal_close(proof['events'])
    return {"closed_build": build,
            "closure_quality": "original_close_with_errors"
            if any(row.get("forced") or row["exit_code"] != 0 for row in stops) else "original_normal_close"}


def completed_stop_observation():
    """Read the same completed original close; never send another Stop."""
    import standalone_core as core
    from owner_lifecycle import file_pin
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile, load_installed_recovery_helper
    from installation_instance import resolve_installation_layout
    instance, profile = installation_instance_and_profile()
    layout = resolve_installation_layout(instance, profile, RUNTIME)
    need(instance.get("schema_version") in ("mas-installation-instance/1.2", "mas-installation-instance/1.3")
         and no_reparse(STATE) == no_reparse(layout["state_root"]), "COMPLETED_STOP_CURRENT_INSTALLATION_REQUIRED")
    need(no_reparse(STATE / "supervisor.lock").is_file()
         and (STATE / "supervisor.lock").stat().st_size > 0, "COMPLETED_STOP_EXISTING_LIFETIME_REQUIRED")
    lock = core.LifetimeLock(STATE)
    need(lock.acquire(), "COMPLETED_STOP_ORIGINAL_LIFETIME_STILL_HELD")
    try:
        pins = {}
        values = {}
        for name in ("state.json", "control.json", "owner-lifecycle.json"):
            pins[name], raw = file_pin(STATE / name)
            values[name] = (raw, document(raw))
        state, control_record, ledger = (values[name][1] for name in values)
        proof = verify_completed_stop_records(state, control_record, ledger, installation_id=instance["installation_id"])
        recovery = load_installed_recovery_helper()
        metadata = recovery.generic_restart_metadata(values["owner-lifecycle.json"][0], values["state.json"][0], core=core)
        absence = recovery.fresh_generic_restart_absence(core, RUNTIME, metadata["original_processes"], _lifetime=lock)
        need(all(file_pin(STATE / name)[0] == pin for name, pin in pins.items()), "COMPLETED_STOP_METADATA_CHANGED_DURING_OBSERVATION")
        return {**state, "stop_completed": True, "read_only_completed_stop": True,
            **proof, "current_source": instance["source_origin"],
            "historical_closed_build": proof["closed_build"] != instance["source_origin"],
            "fresh_absence": absence, "effects": {"services_started": 0, "stop_commands_sent": 0,
                "external_processes_stopped": 0, "Store_opened": False, "business_outcome_inferred": False}}
    finally:
        lock.close()


def observe_stop_session(record):
    """Read the same retained controller session after a lost Stop response."""
    state = document((STATE / "state.json").read_bytes())
    need(state.get("session_id") == record["session_id"] and state.get("supervisor_pid") == record["pid"],
         "STOP_OBSERVATION_ORIGINAL_SESSION_CHANGED")
    if state.get("operation") == "normal_close_blocked":
        return {**state, "stop_completed": False, "stop_status": "close_blocked",
                "retry_authorized": False}
    if state.get("operation") in ("stopped", "last_project_client_idle_closed", "late_original_stop_completed"):
        try:
            return completed_stop_observation()
        except Refused as error:
            if str(error) != "COMPLETED_STOP_ORIGINAL_LIFETIME_STILL_HELD":
                raise
    phase = ("close_verification_pending" if state.get("operation") in (
        "normal_close_in_progress", "stopped", "last_project_client_idle_closed", "late_original_stop_completed")
        else "submission_outcome_unknown")
    return {"session_id": record["session_id"], "supervisor_pid": record["pid"],
            "operation": state.get("operation"), "stop_status": phase, "stop_completed": False,
            "status_query": "stop-status", "retry_authorized": False}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "start", "status", "stop", "stop-status",
                                           "prepare-owner-handoff", "_serve"))
    parser.add_argument("--stop-session")
    args = parser.parse_args(argv)
    try:
        if args.command == "_serve":
            supervisor = production_supervisor()
            try:
                return serve(supervisor, CONTROL_PORT)
            finally:
                if supervisor.admission is not None:
                    supervisor.admission.close()
        if args.command == "start":
            value = launch(STATE, [str(PYTHON), "-B", "-X", "utf8", str(Path(__file__)), "_serve"])
        elif args.command == "stop":
            record = document((STATE / "control.json").read_bytes())
            try:
                from standalone_core import _control_record
                value = _control_record(record, stop=True)
            except (OSError, ValueError, Refused):
                value = observe_stop_session(record)
        elif args.command == "stop-status":
            record = document((STATE / "control.json").read_bytes())
            need(args.stop_session == record["session_id"], "STOP_OBSERVATION_ORIGINAL_SESSION_CHANGED")
            value = observe_stop_session(record)
        elif args.command == "status":
            try:
                value = control(STATE, timeout=20)
            except (OSError, ValueError, Refused) as error:
                supervisor = production_supervisor(full_source=False)
                value = supervisor.status()
                value["operation"] = "read_only_external_observation_no_controller"
                value["control_observation"] = {"status": "unknown", "reason": str(error)}
                value["owner_cold_start"] = {"status": "Root_profile_bound_requires_normal_close"
                    if supervisor.admission is not None else "unavailable",
                    "reason": None if supervisor.admission is not None else
                        "EXACT_ROOT_PERSISTENCE_AND_NORMAL_CLOSE_HANDOFF_NOT_BOUND"}
                if supervisor.admission is not None:
                    supervisor.admission.close()
        elif args.command == "prepare-owner-handoff":
            supervisor = production_supervisor()
            try:
                need(supervisor.admission is not None, "EXACT_ROOT_PERSISTENCE_PROFILE_NOT_BOUND")
                need(supervisor.scan()["owner"]["state"] == "missing",
                     "NORMAL_CLOSE_HANDOFF_REQUIRES_NATIVE_OWNER_LISTENER_ABSENCE")
                value = supervisor.lifecycle.initial_handoff(write=True)
            finally:
                if supervisor.admission is not None:
                    supervisor.admission.close()
        else:
            supervisor = production_supervisor()
            observations = supervisor.scan()
            value = {"schema_version": "mas-standalone-preparation/1.0", "fixture_only": False,
                     "services": observations, **supervisor.preflight(observations),
                     "effects": {"services_started": 0, "Store_constructors": 0,
                                 "Store_writes": 0, "ENV_calls": 0, "Host_calls": 0}}
            backed_write(HERE / "prepared.json", canonical(value))
            if supervisor.admission is not None:
                supervisor.admission.close()
        print(canonical(value).decode("utf-8"))
        healthy = all(row["state"] == "healthy" for row in value.get("services", {}).values())
        success = (args.command != "prepare" or value.get("ready")) and value.get("stop_completed", True)
        success = success and value.get("start_completed", True) and (args.command not in ("start", "status") or
            healthy and value.get("operation") != "normal_close_blocked")
        return 0 if success else 2
    except (OSError, ValueError, KeyError, Refused, subprocess.SubprocessError) as error:
        print(canonical({"status": "unavailable", "reason": str(error),
            "services_force_killed": 0, "external_processes_stopped": 0}).decode("utf-8"))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
