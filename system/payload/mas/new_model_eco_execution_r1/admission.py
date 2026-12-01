"""A separately accepted ECO use on the existing genuine owners and custody.

This is one current-use extension, not a release, role registry or new Store.
Nothing shipped here supplies an active expected binding. Static common reading
and the accepted ENV multiwall policy do not themselves permit ECO execution.
"""
from contextlib import ExitStack
import copy
from pathlib import Path
from eco_service_profile import _workspace

from eco_service_intake_candidate.file_custody import HeldFiles, relative
from eco_service_owner_r7.authority import REGISTRATION, ROOT_THREAD, _pin
from new_model_multiwall_r1.admission import MultiWallAdmission
from new_model_multiwall_r1.archive import DATA_PREFIXES
from path_b_start_freeze_r1.inputs import (task_bound_project_input, validate_prepared_project_context,
    retained_project_context_refs)
from .inputs import (GEOMETRY_RULE, SERVICE_KEYS, canonical, document, need, pin)

PREFIX = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/'
PACKAGE = PREFIX + "mas/new_model_eco_execution_r1/"
EXPECTED = PACKAGE + "root_binding/current_design_eco_use_expected_binding.json"
PARAMETERS = DATA_PREFIXES["objects"]
ISSUER = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
ROUTE = {"module": "new_model_eco_execution_r1.owner", "export": "execute_current_design_eco",
         "owning_constructor": "_bind_on_original_owner"}
SCOPES = ["scaffolding", "whole_wall_demolition", "initial_installation", "maintenance_sensitivity"]
MAINTENANCE = {"method_profile_id": "PATH-B-MAINT-DE-BNB-KG300-0P1-50Y/1.0",
    "annual_fraction_lexeme": "0.001", "annual_rounding_decimals": 6,
    "event_years": list(range(1, 51)), "real_rate_lexeme": "0.03", "permitted_use": "maintenance_sensitivity_only",
    "included_in_core_objective": False}


# Compatibility grammar for the immutable signed policy/1.0 only. These are
# never project operands; new costs use the prepared two-phase context/2.0.
POLICY_V1_ACCESS = {"installation": True, "replacement": True, "demolition": False}
POLICY_V1_WEEKS = {"installation": 4, "replacement": 2, "demolition": 0}


def ref(value):
    need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"}, "CURRENT_DESIGN_ECO_EXACT_LOCAL_PIN_REQUIRED")
    relative(value["relative_path"])
    need(type(value["bytes"]) is int and value["bytes"] > 0 and type(value["sha256"]) is str and
         len(value["sha256"]) == 64 and all(c in "0123456789abcdef" for c in value["sha256"]), "CURRENT_DESIGN_ECO_EXACT_LOCAL_PIN_REQUIRED")
    return copy.deepcopy(value)


def _old_local_pin(authority, value):
    if "relative_path" in value:
        original = {"path": value["relative_path"], "bytes": value["bytes"], "sha256": value["sha256"]}
    else:
        original = value
    return {"relative_path": authority.resolve_pin(original), **{key: original[key] for key in ("bytes", "sha256")}}


def validate_policy_shape(policy):
    """Closed data grammar only; this function is never a qualification gate."""
    keys = {"schema_version", "policy_id", "issuer", "decision", "fixture_only", "current_binding", "route",
        "current_design_policy_ref", "service_registration_ref", "cost_template_ref", "project_context_ref", "common_base_binding",
        "permitted_scopes", "assessment_grain", "collection_aggregation", "geometry_rule", "phase_access_required",
        "phase_weeks", "initial_installed_member_ids", "demolition_member_ids", "maintenance", "parameter_prefix", "persistence"}
    need(type(policy) is dict and set(policy) in (keys, keys | {"project_input_binding"}) and policy["schema_version"] == "structure-mas-current-design-eco-use-policy/1.0" and
         policy["issuer"] == ISSUER and policy["decision"] == "accepted_bounded_repeat_use" and
         policy["fixture_only"] is False and type(policy["policy_id"]) is str and bool(policy["policy_id"]),
         "CURRENT_DESIGN_ECO_BOUNDED_ROOT_USE_REQUIRED")
    task_bound_project_input(policy)
    # In task-bound mode these phase values and the old file pin remain the
    # original policy baseline. They are not this task's project-input values.
    need(policy["route"] == ROUTE and policy["permitted_scopes"] == SCOPES and
         policy["assessment_grain"] == "one_selected_wall_scenario" and
         policy["collection_aggregation"] == "independent_wall_scenarios_not_additive" and
         policy["geometry_rule"] == GEOMETRY_RULE and policy["phase_access_required"] == POLICY_V1_ACCESS and
         all(type(v) is bool for v in policy["phase_access_required"].values()) and
         policy["phase_weeks"] == POLICY_V1_WEEKS and all(type(v) is int for v in policy["phase_weeks"].values()) and
         policy["maintenance"] == MAINTENANCE and policy["parameter_prefix"] == PARAMETERS,
         "CURRENT_DESIGN_ECO_METHOD_GRAIN_OR_PHASE_BOUNDARY_CHANGED")
    for key in ("current_design_policy_ref", "service_registration_ref", "cost_template_ref", "project_context_ref"):
        ref(policy[key])
    ids = policy["initial_installed_member_ids"]
    need(type(ids) is list and bool(ids) and len(ids) == len(set(ids)) and all(type(x) is str and bool(x) for x in ids),
         "CURRENT_DESIGN_ECO_EXACT_INSTALLED_MEMBER_ALLOWLIST_REQUIRED")
    from .inputs import ROLES
    demolition = policy["demolition_member_ids"]
    need(type(demolition) is dict and set(demolition) == set(ROLES) and all(type(value) is list and
         len(value) == len(set(value)) and all(type(x) is str and bool(x) for x in value) for value in demolition.values()),
         "CURRENT_DESIGN_ECO_EXACT_DEMOLITION_APPLICABILITY_REQUIRED")
    persistence = policy["persistence"]
    if persistence is not None:
        need(type(persistence) is dict and set(persistence) == {"allowed_operations", "original_store", "assessment_grain", "scientific_admission_created"} and
             persistence["allowed_operations"] == ["append_original_current_design_ECO_observation", "read_original_current_design_ECO_observation"] and
             persistence["assessment_grain"] == "each_independently_admitted_component_in_current_design_policy" and
             persistence["scientific_admission_created"] is False, "CURRENT_DESIGN_ECO_EXACT_STORE_OBSERVATION_USE_REQUIRED")


class CurrentDesignECOAdmission:
    """Preflight/load/replay/close; only retained original evidence qualifies."""
    def __init__(self):
        self.stack, self.held, self.raw = ExitStack(), [], {}
        self.current = self.delivery = self.policy = self.template = self.facts = None
        self.business_reads = None
        self.service_reads = None
        self.input_refs = {}

    def read(self, value):
        value = ref(value)
        name = value["relative_path"]
        if name not in self.raw:
            if self.input_refs.get(name) == value:
                path = _workspace() / relative(name)
                held = self.stack.enter_context(HeldFiles(path.parent, [path.name]))
                raw = held.raw[path.name]
            else:
                held = self.stack.enter_context(HeldFiles(_workspace(), [name]))
                raw = held.raw[name]
            self.held.append(held)
            self.raw[name] = raw
        need(pin(self.raw[name]) == {key: value[key] for key in ("bytes", "sha256")}, "CURRENT_DESIGN_ECO_RETAINED_SOURCE_DRIFT:" + name)
        return self.raw[name]

    def load(self):
        need(self.policy is None, "CURRENT_DESIGN_ECO_ADMISSION_ALREADY_LOADED")
        need((_workspace() / EXPECTED).is_file(), "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
        held = self.stack.enter_context(HeldFiles(_workspace(), [EXPECTED]))
        self.held.append(held)
        expected = document(held.raw[EXPECTED])
        need(set(expected) == {"schema_version", "status", "root_commit", "root_tree", "delivery_ref"} and
             expected["schema_version"] == "mas-accepted-parameterized-root-delivery/0.1-source" and
             expected["status"] == "accepted_independent_native_source", "CURRENT_DESIGN_ECO_INDEPENDENT_NATIVE_INTAKE_REQUIRED")
        delivery = document(self.read(expected["delivery_ref"]))
        from new_model_execution_candidate_r1.admission import G28
        need(set(delivery) == {"schema_version", "issuer", "current_binding", "root_source", "policy_ref", "nonrevocation_ref", "runtime_vector_ref"} and
             delivery["schema_version"] == "structure-mas-current-design-eco-use-delivery/1.0" and
             delivery["issuer"] == ISSUER and delivery["current_binding"] == G28,
             "CURRENT_DESIGN_ECO_ORIGINAL_ROOT_DELIVERY_REQUIRED")
        source = delivery["root_source"]
        need(source["commit"] == expected["root_commit"] and source["tree"] == expected["root_tree"], "CURRENT_DESIGN_ECO_ACCEPTED_COMMIT_TREE_JOIN")
        # Same genuine authority as the already accepted multiwall and R5 cost
        # owners. Expected JSON or an issuer-looking field alone is insufficient.
        self.current = MultiWallAdmission()
        self.current.load()
        self.current.authority._projection(source)
        originals = {(row["installed_relative_to_workspace"], row["bytes"], row["sha256"]) for row in source["members"]}
        for key in ("policy_ref", "nonrevocation_ref", "runtime_vector_ref"):
            value = ref(delivery[key])
            need((value["relative_path"], value["bytes"], value["sha256"]) in originals, "CURRENT_DESIGN_ECO_AUTHORITY_OUTSIDE_CLEAN_SOURCE:" + key)
        policy = document(self.read(delivery["policy_ref"]))
        validate_policy_shape(policy)
        need(policy["current_binding"] == G28 and policy["current_design_policy_ref"] == self.current.delivery["policy_ref"] and
             task_bound_project_input(policy) == task_bound_project_input(self.current.policy) and
             policy["project_context_ref"] == self.current.policy["project_context_ref"] and
             policy["common_base_binding"] == self.current.policy["common_base_binding"], "CURRENT_DESIGN_ECO_CURRENT_POLICY_CONTEXT_OR_BASE_JOIN")
        need(policy["persistence"] is None or policy["persistence"]["original_store"] == self.current.policy["original_store"],
             "CURRENT_DESIGN_ECO_ORIGINAL_STORE_SCOPE_CHANGED")
        authority = self.current.authority
        registration = {"relative_path": REGISTRATION, **_pin(authority.read(REGISTRATION))}
        template_ref = _old_local_pin(authority, authority.registration["project_scope"]["C0_source_binding_ref"])
        need(policy["service_registration_ref"] == registration and policy["cost_template_ref"] == template_ref,
             "CURRENT_DESIGN_ECO_ORIGINAL_SERVICE_OR_FACTS_TEMPLATE_CHANGED")
        # These operands are selected by the qualified owning policy, rather
        # than by software membership or a caller-selected file extension.
        for value in [template_ref, *retained_project_context_refs(policy)]:
            value = ref(value)
            self.input_refs[value["relative_path"]] = value
        self.read(registration)
        self.template = document(self.read(template_ref))
        need(set(self.template["project_cost_inputs"]["service_bindings"]) == set(SERVICE_KEYS), "CURRENT_DESIGN_ECO_ORIGINAL_FIVE_SERVICE_TEMPLATE_REQUIRED")
        from eco_service_owner_r7.cost_facts import _require_qualified_inline_facts
        from .business_reads import InstalledFactsReadPort, ServiceReadPort
        self.business_reads = InstalledFactsReadPort(authority, self.template)
        self.facts = _require_qualified_inline_facts(self.business_reads, self.template)
        self.service_reads = ServiceReadPort(authority)
        need(set(policy["initial_installed_member_ids"]) <= set(self.facts["by_member"]), "CURRENT_DESIGN_ECO_INSTALLED_MEMBER_NOT_IN_ADMITTED_FACTS")
        allowed = set(self.current.policy["allowed_member_record_ids"])
        need(all(set(value) <= allowed for value in policy["demolition_member_ids"].values()), "CURRENT_DESIGN_ECO_DEMOLITION_MEMBER_OUTSIDE_COMMON_BASE")
        need(authority.registration["project_scope"]["discount"] ==
             {"permitted_use": MAINTENANCE["permitted_use"], "real_rate_lexeme": MAINTENANCE["real_rate_lexeme"]},
             "CURRENT_DESIGN_ECO_ORIGINAL_SIGNED_RATE_CHANGED")
        nr = document(self.read(delivery["nonrevocation_ref"]))
        need(set(nr) == {"schema_version", "issuer", "status", "policy_ref", "current_binding"} and
             nr["schema_version"] == "structure-mas-current-design-eco-use-nonrevocation/1.0" and
             nr["issuer"] == ISSUER and nr["status"] == "active_nonrevoked" and
             nr["policy_ref"] == delivery["policy_ref"] and nr["current_binding"] == G28,
             "CURRENT_DESIGN_ECO_CURRENT_NONREVOCATION_REQUIRED")
        vector = document(self.read(delivery["runtime_vector_ref"]))
        need(vector.get("fixture_only") is False and type(vector.get("files")) is list and bool(vector["files"]), "CURRENT_DESIGN_ECO_FINITE_SOURCE_REQUIRED")
        names = set()
        for value in vector["files"]:
            self.read(value)
            names.add(value["relative_path"])
        need({PACKAGE + name for name in ("__init__.py", "admission.py", "inputs.py", "owner.py", "maintenance.py", "owner_store.py", "service.py", "transport.py", "runner.py")} <= names,
             "CURRENT_DESIGN_ECO_EXECUTABLE_SOURCE_INCOMPLETE")
        self.policy, self.delivery = policy, delivery
        self.replay()
        return self

    def replay(self):
        need(self.policy is not None and self.current is not None, "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
        self.current.replay()
        for held in self.held:
            held.replay()

    def receipt(self):
        self.replay()
        return {"status": "accepted_bounded_repeat_use", "policy_ref": copy.deepcopy(self.delivery["policy_ref"]),
            "nonrevocation_ref": copy.deepcopy(self.delivery["nonrevocation_ref"]), "current_design_policy_ref": copy.deepcopy(self.policy["current_design_policy_ref"]),
            "parameter_prefix": PARAMETERS, "scientific_ready": False, "Store_called": False,
            "ENV_called": False, "ECO_called": False, "Host_called": False}

    def close(self):
        self.stack.close()
        if self.current is not None:
            self.current.close()
