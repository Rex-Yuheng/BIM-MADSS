"""Retained accepted LCC Source family -> fresh canonical native task inputs.

Original registered bytes remain unchanged. Their old selector is decoded only
in this retained-Source codec; new tasks and the kernel carry canonical identities.
"""
import copy
import hashlib
import json

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need
from .canonical_lcc_contracts import OWNER_CONTEXT, SCHEDULE, SERVICE_USE
from .canonical_lcc_preparation import prepare_events, native_line_binding, derive_service_scope, native_project_condition


def canonical_standard_profile(profile_id, profile_version):
    from standard_sensitivity_r1.profiles import resolve_standard_profile
    value = resolve_standard_profile(profile_id, profile_version)
    # Same accepted finite rates/B0/clock under the separately accepted monetary scope.
    for key in list(value):
        if key.startswith("regional_") or key == "human_regional_method_ref": value.pop(key)
    return value


def _ref(value):
    return {"record_id": value["relative_path"], "bytes": value["bytes"], "sha256": value["sha256"]}


def _token(kind, value):
    return "canonical-lcc-" + kind + ":" + digest(value)


def _pointer(value, pointer):
    for part in pointer.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        value = value[int(part)] if isinstance(value,list) else value[part]
    return value


def _legacy_record_reader(service):
    """Exact immutable registered-package Source/history lookup in the original Store."""
    service._serial()
    entry = service.package_source_entry
    entry._same_original_store()
    ports = [port for port in service.user_data_packages.ports.values() if
        port.journal.entry.owner is entry.owner and port.journal.entry.db is entry.db and
        port.journal.entry.project == entry.project]
    need(len(ports) == 1, "LCC_ORIGINAL_REGISTERED_SOURCE_PORT_NOT_UNIQUE")
    return ports[0].resolve_registered_record


def current_subject_join(prepared, owner_project, join):
    """Project/physical/Use boundary for retained scenario declarations, not admission."""
    from pathlib import PureWindowsPath
    native, scope = prepared["capture"]["observation"], prepared["scope"]
    expected = (join or {}).get("required_actual_subject_binding", {})
    reasons = []
    if not join or join.get("schema_version") != "structure-exact-render-scenario-subject-join-preparation/1.0":
        reasons.append("RETAINED_SCENARIO_SUBJECT_JOIN_NOT_SELECTED")
    if (owner_project.get("project_id") != scope["project_id"] or
            owner_project.get("scope",{}).get("component_id") != expected.get("source_required_literal_saved_component")):
        reasons.append("RETAINED_SCENARIO_ORIGINAL_PROJECT_COMPONENT_MISMATCH")
    if (native["document"]["unique_id"] != scope["native_document_unique_id"] or
            PureWindowsPath(native["document"].get("path", "")).name != expected.get("source_required_literal_project_document") or
            native["wall"]["unique_id"] != scope["component_instance_id"] or
            native["wall"]["unique_id"] != expected.get("source_required_literal_saved_instance")):
        reasons.append("RETAINED_SCENARIO_NATIVE_DOCUMENT_OR_INSTANCE_MISMATCH")
    selected = (join or {}).get("render_subject", {})
    render = [row for row in prepared["slots"] if row["slot_id"] == selected.get("canonical_slot_id") and
        all(row["binding"]["library_identity"].get(key) == value for key,value in selected.get("canonical_identity",{}).items())]
    insulation_identity = (join or {}).get("distinct_insulation_terminal_scope",{}).get("canonical_identity",{})
    insulation = [row for row in prepared["slots"] if row["slot_id"] == "external_wall_insulation" and insulation_identity and
        all(row["binding"]["library_identity"].get(key) == value for key,value in insulation_identity.items())]
    render_ok = len(render) == len(insulation) == 1
    if render_ok:
        finish, adjacent = render[0], insulation[0]
        render_ok = (all(row["binding"]["library_identity"]["option_version"] == row["binding"]["imported_record_ref"]["record_version"] for row in (finish,adjacent)) and
            abs(finish["binding"]["native_layer_index"] - adjacent["binding"]["native_layer_index"]) == 1 and
            float(finish["dimension_comparison"]["actual_native_width"]["lexeme"]) <= 0.025)
    if not render_ok: reasons.append("RETAINED_RENDER_EXACT_ID_VERSION_ADJACENCY_OR_THICKNESS_MISMATCH")
    return {"allowed":not reasons,"reason_codes":reasons,"render_token":render[0]["slot_id"] if render_ok else None,
        "insulation_token":insulation[0]["slot_id"] if len(insulation) == 1 else None}


def retained_condition_scope(join_state, join, service, line, kind, *, scaffold_geometry=None):
    if not join_state["allowed"]: return False
    ops = set(service["service_use"]["operations"])
    if ops <= {"scaffold_setup","scaffold_rental","scaffold_dismantling"}:
        return kind in ("initial_installation","replacement") and scaffold_geometry is not None
    if kind != "replacement" or line["object_tokens"] != [join_state["render_token"]]: return False
    original = service["retained_source_lineage"]["original_use_sha256"]
    return original in (join["render_subject"]["original_Use_ref"]["sha256"],
        join["render_replacement_installation_Use_ref"]["sha256"])


def current_initial_services(prepared, service, lineage):
    """Localize already accepted initial-purpose records, never issue a new Use."""
    from .canonical_preparation import number
    controller = service.__dict__.get("lifecycle_cost")
    records = getattr(controller, "initial_fact_records", {})
    selected, gaps = {}, []
    for slot in prepared["slots"]:
        cost, identity = slot["ECO"], slot["binding"]["library_identity"]
        if cost.get("status") != "prepared":
            continue
        current = slot.get("initial_service_projection") or {}
        if current.get("status") == "prepared":
            value = copy.deepcopy(current["resolved_service"])
            fact, source = value["price_fact"], cost["cost_input"]["source"]
            units = {"m²":"m2","m³":"m3"}
            if (fact["source_position"] != source["source_position"]
                    or units.get(fact["quantity_unit"],fact["quantity_unit"]) != source["quantity_unit"]
                    or number(fact["unit_net_price"]) != number(source["price_lexeme"])):
                gaps.append({"slot_id":slot["slot_id"],"reason":"LCC_CURRENT_INITIAL_PROJECTION_DIFFERS_FROM_PREPARED_MITTEL"})
                continue
            selected[_token("current-initial-service", {"slot":slot["slot_id"],"source":digest(value)})] = value
            continue
        if slot['binding'].get('release_binding',{}).get('schema_version') == 'mas-canonical-native-record-binding/1.1':
            gaps.extend({'slot_id':slot['slot_id'],'reason':reason} for reason in
                current.get('missing_fields') or ['LCC_CURRENT_INITIAL_PROJECTION_NOT_PREPARED'])
            continue
        target = identity["permanent_object_id"], identity["option_version"]
        rows = [(key, value) for key,value in records.items() if lineage.get((
            value["initial_installed_facts"]["member_record_id"], value["initial_installed_facts"]["version"])) == target]
        if len(rows) != 1:
            gaps.extend({"slot_id":slot["slot_id"],"reason":reason} for reason in
                current.get("missing_fields") or ["LCC_EXACT_ACCEPTED_INITIAL_FACT_NOT_UNIQUE"])
            continue
        token, _ = rows[0]
        original = controller._service(token)
        value = copy.deepcopy(original)
        fact, use = value["price_fact"], value["service_use"]
        source = cost["cost_input"]["source"]
        if (fact["source_position"] != source["source_position"]
                or fact["quantity_unit"] != source["quantity_unit"]
                or number(fact["unit_net_price"]) != number(source["price_lexeme"])):
            gaps.append({"slot_id":slot["slot_id"], "reason":"LCC_ACCEPTED_INITIAL_FACT_DIFFERS_FROM_CURRENT_CANONICAL_SOURCE"})
            continue
        need(use["allowed_event_kinds"] == ["initial_installation"] and use["operations"] == ["installation"]
            and use["allowed_purposes"] == ["main_lcc"], "LCC_INITIAL_PURPOSE_MUST_NOT_EXPAND")
        use.pop("mode_id", None)
        use["schema_version"] = SERVICE_USE
        for condition in use["subject_conditions"]:
            for item in condition.get("permanent_ids", []):
                mapped = lineage.get((item["id"], item["version"]))
                need(mapped == target, "LCC_INITIAL_EXACT_IDENTITY_LINEAGE_REQUIRED")
                item["id"], item["version"] = mapped
        value["retained_source_lineage"] = {"original_initial_projection_sha256":digest(original),
            "original_service_identity":{key:original["service_use"][key] for key in ("service_id","service_version","use_id","use_version")}}
        fact["service_id"] = use["service_id"] = identity["permanent_object_id"]
        use["use_id"] = "mas-existing-initial-purpose:" + identity["permanent_object_id"]
        value["initial_installed_facts"]["member_record_id"] = identity["permanent_object_id"]
        selected[_token("service", {"slot":slot["slot_id"], "source":digest(original)})] = value
    return selected, gaps


def shared_replacement_events(schedule):
    workpacks = {}
    for event in schedule:
        workpacks.setdefault(event["event_year"], []).append(event)
    merged = []
    for year, members in sorted(workpacks.items(), key=lambda item:int(item[0])):
        tokens = [token for member in members for token in member["object_tokens"]]
        need(len(tokens) == len(set(tokens)), "LCC_SAME_OBJECT_REPLACED_TWICE_AT_ONE_EVENT_YEAR")
        merged.append({"event_id":_token("shared-replacement",members), "event_year":year,
            "object_tokens":sorted(tokens),
            "removed_batches":{token:batch for member in members for token,batch in member["removed_batches"].items()},
            "installed_batches":{token:batch for member in members for token,batch in member["installed_batches"].items()}})
    return merged


def adopted_project_accounting(prepared, service, frozen_ref):
    """Read an explicit original task adoption; absence is not a default."""
    ref = prepared["scenario"].get("project_accounting_adoption_ref")
    if ref is None:
        return None
    need(ref["scope"] == prepared["scope"], "LCC_PROJECT_ACCOUNTING_ADOPTION_SCOPE_CHANGED")
    value = service.package_source_entry.namespace.preparation(ref["preparation_id"],ref["scope"],ref["input_sha256"])
    need(digest(value) == ref["input_sha256"] and value.get("schema_version") == "mas-project-scaffold-accounting-task-adoption/1.0"
        and value.get("scope") == prepared["scope"] and value.get("adoption") == "adopted_by_original_project_owner",
         "LCC_ORIGINAL_PROJECT_ACCOUNTING_TASK_ADOPTION_REQUIRED")
    raw = value["original_receipt_raw_utf8"].encode("utf-8")
    source = value["original_receipt_ref"]
    need(len(raw) == source["bytes"] and hashlib.sha256(raw).hexdigest() == source["sha256"],
         "LCC_ORIGINAL_HUMAN_ACCOUNTING_RECEIPT_BYTES_CHANGED")
    receipt = json.loads(raw)
    need(receipt.get("schema_version") == "col-existing-direct-human-scaffold-cost-scenario-assumption-carryforward/1.0"
        and receipt.get("representation_only") is True
        and receipt.get("actual_authority_origin",{}).get("new_human_review_signature") is False
        and receipt.get("scenario_assumption",{}).get("installation_service_scaffold_coverage_for_this_demo_cost_scenario")
            == "excluded_by_direct_human_project_assumption", "LCC_EXACT_EXISTING_HUMAN_ACCOUNTING_SCENARIO_REQUIRED")
    source_id = source.get("record_id") or source.get("relative_path") or source.get("path")
    need(type(source_id) is str and bool(source_id), "LCC_ORIGINAL_HUMAN_ACCOUNTING_RECEIPT_REFERENCE_REQUIRED")
    return {"state":"excluded_by_explicit_human_demo_policy", "policy_ref":{"record_id":source_id,"bytes":source["bytes"],"sha256":source["sha256"]},
        "qualification_refs":[{"record_id":ref["preparation_id"],"sha256":ref["input_sha256"]}],
        "original_project_adoption_ref":copy.deepcopy(ref),"frozen_input_ref":copy.deepcopy(frozen_ref),
        "source_inclusion_facts_changed":False,"maintenance_basis_expanded":False}


def prepare_family(*, prepared, service, selection, read_selected, registered_reader=None):
    pool_ref = prepared["scenario"].get("lifecycle_pool_task_input_ref")
    if pool_ref is not None:
        from .canonical_pool_lcc import load_pool_task_input
        return load_pool_task_input(service.canonical_assessment,prepared,pool_ref)
    if getattr(service,"_shared_evidence_pool_selected",False):
        prepared.setdefault("lifecycle_cost_preparation_gaps",[]).append("LCC_ORIGINAL_POOL_TASK_SOURCES_NOT_BOUND")
        return None
    if selection is None: return None
    authority = service.pipeline_authority
    authority.canonical_permission("read_assessment", service.package_source_entry.project)
    descriptor = json.loads(read_selected(selection["descriptor_ref"]))
    mapping = json.loads(read_selected(selection["reference_map_ref"]))
    entries = mapping["entries"]
    join = json.loads(read_selected(selection["subject_join_ref"])) if selection.get("subject_join_ref") else None
    join_state = current_subject_join(prepared, service.package_source_entry.project, join)
    def read(original):
        rows = [row for row in entries if row["original_ref"] == original]
        need(len(rows) == 1, "LCC_FAMILY_EXACT_LOCAL_SOURCE_REFERENCE_NOT_MAPPED")
        return read_selected(rows[0]["local_ref"])
    cap = descriptor["exact_original_capability"]
    need(cap["enabled"] is True and cap["fixture_only"] is False and
         descriptor["new_Source_or_current_admission_created"] is False, "LCC_EXISTING_ACCEPTED_FAMILY_REQUIRED")
    method = cap["primary_maintenance"]
    monetary = method["monetary_scope"]
    scope_method = json.loads(read(monetary["method_ref"]))
    need(monetary["method_id"] == "mas-lcc-relative-source-price-as-published-reporting/1.0" and
         scope_method.get("decision") == "accepted_static_source_price_reporting_without_additional_regional_adjustment", "LCC_ACCEPTED_NO_ADDITIONAL_REGION_MONETARY_SCOPE_REQUIRED")
    lineage, lineage_gaps = {}, []
    from .catalogue.migration_plan import exact_history_target
    for slot in prepared["slots"]:
        choices = [row for row in authority.policy.get("canonical_C_coverage_carryforward", []) if row["imported_record_ref"] == slot["binding"]["imported_record_ref"]]
        if len(choices) != 1:
            lineage_gaps.append({"slot_id":slot["slot_id"],"reason":"LCC_CURRENT_FORMAL_OLD_NEW_LINEAGE_NOT_UNIQUE"})
            continue
        selected = choices[0]
        history = read_selected(selected["identity_history_ref"])
        need(exact_history_target(selected["legacy_identity"], history, selected["identity_history_ref"]["sha256"]) == selected["canonical_identity"],
             "LCC_FORMAL_IDENTITY_LINEAGE_CHANGED")
        ident = slot["binding"]["library_identity"]
        lineage[(selected["legacy_identity"]["permanent_object_id"], ident["option_version"])] = (ident["permanent_object_id"],ident["option_version"])
    reader = registered_reader or _legacy_record_reader(service)
    services, source_refs, source_gaps = {}, [], lineage_gaps
    for described in descriptor["qualified_service_Use_descriptors"]:
        row = described["original_row"]
        try:
            price, use_record = reader(**row["price_record"]), reader(**row["service_use_record"])
            raw_fact, raw_use = json.loads(price["raw"]), json.loads(use_record["raw"])
            from lcc_service_cashflow_r1.contracts import validate_record, PRICE_FACT, SERVICE_USE as HISTORY_USE
            validate_record(raw_fact,PRICE_FACT);validate_record(raw_use,HISTORY_USE)
            qualified = json.loads(read(row["qualified_use_ref"]))
            need(qualified["record_identity"] == {key: raw_use[key] for key in ("service_id","service_version","use_id","use_version")} and
                qualified["price_fact_sha256"] == hashlib.sha256(price["raw"]).hexdigest() and
                qualified["service_use_sha256"] == hashlib.sha256(use_record["raw"]).hexdigest() and
                qualified["price_source_package"] == price["source_package"] and qualified["service_use_source_package"] == use_record["source_package"],
                "LCC_RETAINED_QUALIFIED_SOURCE_IDENTITY_OR_BYTES_CHANGED")
            owner = qualified["source_owner_binding"]
            acceptance = json.loads(read(owner["acceptance_ref"]))
            need(_pointer(acceptance,owner["decision_pointer"]) == owner["accepted_decision"] and
                digest(_pointer(acceptance,owner["accepted_scope_pointer"])) == owner["accepted_scope_sha256"], "LCC_RETAINED_SOURCE_OWNER_ACCEPTANCE_CHANGED")
            for ref in [*qualified["release_refs"],*qualified["review_refs"],qualified["nonrevocation_ref"]]: read(ref)
            use = copy.deepcopy(raw_use)
            use.pop("mode_id")
            use["schema_version"] = SERVICE_USE
            for condition in use["subject_conditions"]:
                for ident in condition.get("permanent_ids", []):
                    pair = (ident["id"],ident["version"])
                    if pair not in lineage:
                        # Exact other material/service Uses remain Source facts, not current candidates.
                        raise ValueError("LCC_SERVICE_USE_NOT_FOR_CURRENT_FORMALLY_MAPPED_OBJECT")
                    ident["id"],ident["version"] = lineage[pair]
            refs = [_ref(row["qualified_use_ref"]),_ref(owner["acceptance_ref"]), *[_ref(ref) for ref in [*qualified["release_refs"],*qualified["review_refs"]]]]
            value = {"price_fact":raw_fact,"service_use":use,"qualification_refs":refs,
                "registered_source_refs":[{"record_id":price["source_ref"]["record_id"],"sha256":hashlib.sha256(price["raw"]).hexdigest()},
                    {"record_id":use_record["source_ref"]["record_id"],"sha256":hashlib.sha256(use_record["raw"]).hexdigest()}],
                "relative_price_basis":copy.deepcopy(qualified["relative_price_basis"]),
                "retained_source_lineage":{"price_record":row["price_record"],"service_use_record":row["service_use_record"],
                    "original_use_sha256":hashlib.sha256(use_record["raw"]).hexdigest(),"canonical_use_sha256":digest(use)}}
            if raw_use["qualification_state"] == "unavailable":
                scope = _pointer(acceptance,owner["accepted_scope_pointer"])
                need(owner["accepted_decision"] == "accepted_not_revoked" and scope == {"Use_identity":{"id":raw_use["use_id"],"version":raw_use["use_version"]},"source_position":raw_fact["source_position"]},
                    "LCC_UNAVAILABLE_SOURCE_USE_HAS_NO_EXACT_LATER_ACCEPTANCE")
                value["current_source_use_acceptance"] = {"state":"exact_current_source_owner_accepted_conditional_use",
                    "price_fact_semantic_sha256":digest(raw_fact),"service_use_semantic_sha256":digest(use),"accepted_scope":scope,
                    "qualification_ref":_ref(row["qualified_use_ref"]),"source_owner_acceptance_ref":_ref(owner["acceptance_ref"])}
            if row.get("operation_normalization_ref"):
                from material_pipeline_integration_r1.lcc_frozen_inputs_r1 import normalized_operation_scope
                normal = normalized_operation_scope(price_raw=price["raw"],use_raw=use_record["raw"],
                    decision=json.loads(read(row["operation_normalization_ref"])),decision_ref=_ref(row["operation_normalization_ref"]),
                    qualification_ref=row["qualified_use_ref"],workspace_root=authority.root)
                normal["service_use_semantic_sha256"] = digest(use)
                value["operation_normalization"] = normal
            services[_token("service",row)] = value
            source_refs.extend([row["qualified_use_ref"],owner["acceptance_ref"],qualified["nonrevocation_ref"]])
        except (ValueError,KeyError,TypeError,OSError,RuntimeError) as error:
            source_gaps.append({"source_position":described["source_position"],"reason":str(error)})
    # Existing canonical initial prices must enter the original ledger before
    # fixed-B0 maintenance, not only appear as a later diagnostic subtotal.
    initial, initial_gaps = current_initial_services(prepared, service, lineage)
    services.update(initial)
    source_gaps.extend(initial_gaps)
    # Actual source predicates are evaluated against the fresh exact physical scope.
    dep = {"scope":prepared["scope"],"quantities":[row["native_quantity"] for row in prepared["slots"]]}
    raw = canonical(dep)
    frozen = {"record_id":"canonical-lcc-native:"+digest(dep),"bytes":len(raw),"sha256":digest(dep)}
    objects, quantities, schedule, terminal = {}, {}, [], {}
    for slot in prepared["slots"]:
        ident = slot["binding"]["library_identity"]
        token = slot["slot_id"]
        objects[token] = {"subject":{"object_id":slot["binding"]["current_slot_instance_id"],"grain":"material_layer",
            "permanent_id":ident["permanent_object_id"],"object_version":ident["option_version"],
            "thickness_m":slot["dimension_comparison"]["actual_native_width"]["lexeme"]}}
        quantities[token] = {unit:{"value":slot["native_quantity"][kind]["si"]["lexeme"],"unit":unit} for unit,kind in (("m2","area"),("m3","volume"))}
        current_schedule = slot["ENV_input"]["replacement_schedule"]
        for event in current_schedule.get("events") or []:
            schedule.append({"event_id":event["event_id"],"event_year":str(event["year"]),"object_tokens":[token],
                "removed_batches":{token:event["retired_cohort_id"]},"installed_batches":{token:event["replacement_cohort_id"]}})
        terminal[token] = current_schedule.get("final_cohort_id")
    schedule = shared_replacement_events(schedule)
    # Retained subject attributes/conditions are reused only through exact formal identity lineage.
    evidence = [json.loads(read(row["data_ref"])) for row in cap.get("project_evidence_refs", [])]
    for data in (evidence if join_state["allowed"] else []):
        for subject in data.get("object_subject_bindings", {}).values():
            mapped = lineage.get((subject.get("permanent_id"),subject.get("object_version")))
            for item in objects.values():
                target = item["subject"]
                if item is objects.get(join_state["render_token"]) and mapped == (target["permanent_id"],target["object_version"]):
                    target.update({key:copy.deepcopy(value) for key,value in subject.items() if key not in ("object_id","mode_id","permanent_id","object_version","grain","thickness_m")})
    # This is the original approved facade L*H billing route, separate from BE area.
    from new_model_eco_execution_r1.inputs import _scaffold_dimensions
    try:
        geometry = _scaffold_dimensions(prepared["capture"]) if join_state["allowed"] else None
    except (ValueError,KeyError,TypeError,ArithmeticError):
        geometry = None
    if join_state["allowed"]:
        objects[join_state["render_token"]]["subject"].update(layer_count=2, spray_coat=True)
    context = prepared["project_context"]["context"]
    task = {"freeze_ref":prepared["scope"],"frozen_input_ref":frozen,"quantities":quantities,"geometry":geometry,
        "terminal_batches":terminal,"phase_weeks":{"installation":context["scaffold_installation_weeks"],"replacement":context["scaffold_replacement_weeks"]},
        "required_categories":{name:{"state":"required","source_refs":[frozen]} for name in
            ("initial_installation","replacement_installation","maintenance","scaffolding","demolition","disposal")},
        "frozen_scope":{"scope_object_tokens":sorted(objects)},"missing_inputs":[],"workpacks":[
            {"event":{"year":int(row["event_year"]),"event_id":row["event_id"]},"objects":row["object_tokens"],"token":row["event_id"]} for row in schedule]}
    if not schedule and all(row["ENV_input"]["replacement_schedule"].get("status") == "complete" for row in prepared["slots"]):
        task["required_categories"]["replacement_installation"]["state"] = "not_required"
    if join_state["allowed"]:
        # The retained accepted join already names these exact conditional Uses.
        # Other historical Uses for a similar material/price are not ambiguity.
        task["selected_service_uses"] = [
            {"event_kind":"replacement", "object_token":join_state["render_token"],
                "operations":["demolition","disposal"], "original_use_ref":copy.deepcopy(join["render_subject"]["original_Use_ref"])},
            {"event_kind":"replacement", "object_token":join_state["render_token"],
                "operations":["installation"], "original_use_ref":copy.deepcopy(join["render_replacement_installation_Use_ref"])},
            {"event_kind":"terminal", "object_token":join_state["insulation_token"],
                "operations":["demolition","disposal"], "original_use_ref":copy.deepcopy(join["distinct_insulation_terminal_scope"]["use_ref"])}]
    accounting = adopted_project_accounting(prepared,service,frozen)
    accounting_ref = method.get("project_accounting_policy_ref")
    if accounting is None and accounting_ref:
        human = json.loads(read(accounting_ref))
        need(human.get("schema_version") == "col-direct-human-material-installation-scaffold-demo-accounting-policy/1.0" and
            human.get("policy",{}).get("project_accounting_scaffold_inclusion") == "treated_as_excluded_by_explicit_human_demo_policy",
            "LCC_EXACT_EXISTING_ACCOUNTING_POLICY_REQUIRED")
        accounting = {"state":"excluded_by_explicit_human_demo_policy","policy_ref":_ref(accounting_ref),
            "qualification_refs":[_ref(selection["descriptor_ref"])],"frozen_input_ref":frozen,
            "source_inclusion_facts_changed":False,"maintenance_basis_expanded":False}
    if accounting is not None:
        for value in services.values(): value["project_accounting"] = copy.deepcopy(accounting)
    output = prepare_events(task=task,objects=objects,services=services,bound_token=_token)
    for event in output["event_set"]["events"]:
        fields = event["project_fields"]
        kind = fields["kind"]
        year = "0" if kind == "initial_installation" else "50" if kind == "terminal" else str(next(row["event"]["year"] for row in task["workpacks"] if row["token"] == fields["schedule_event_token"]))
        binding = {"physical_event_id":event["event_id"],"event_year":year,"frozen_input_ref":frozen,"source_refs":[frozen],
            "quantity_bindings":{},"coverage_bindings":{},"condition_bindings":{}}
        if kind == "replacement": binding["shared_schedule_event_id"] = fields["schedule_event_token"]
        if kind == "terminal": binding["terminal_batch_bindings"] = terminal
        for line in fields["services"]:
            service_value = services[line["service_token"]]
            use = service_value["service_use"]
            scope = derive_service_scope(task=task,objects=objects,service=service_value,event_kind=kind,event_id=event["event_id"],bound_token=_token)
            if scope: binding.setdefault("service_scope_bindings",{})[line["line_id"]] = scope
            native = native_line_binding(task,line=line,service=service_value,qualification={},event_kind=kind,event_ref=frozen,scaffolding=fields["scaffolding"])
            if native:
                binding["quantity_bindings"][line["line_id"]] = native["measurement"]
                binding["coverage_bindings"][line["line_id"]] = native["coverage"]
            conditions = {}
            for condition in use.get("required_conditions",[]):
                result = native_project_condition(task=task,objects=objects,line=line,use=use,condition=condition)
                if result is None:
                    permitted = retained_condition_scope(join_state, join, service_value, line, kind, scaffold_geometry=geometry)
                    choices = [row for data in evidence for row in data.get("condition_bindings",[]) if permitted and
                        row.get("use_id") == use["use_id"] and row.get("use_version") == use["use_version"] and row.get("condition_id") == condition["condition_id"]]
                    if permitted:
                        choices.extend(row for row in (join or {}).get("declared_condition_bindings",[]) if
                            row["use_id"] == use["use_id"] and row["use_version"] == use["use_version"] and row["condition_id"] == condition["condition_id"])
                    values = {digest(row["actual"]):row for row in choices if row.get("evidence_basis") in condition["allowed_evidence_bases"]}
                    if len(values) == 1:
                        row = next(iter(values.values()))
                        result = {"state":"known","actual":row["actual"],"evidence_basis":row["evidence_basis"],
                            "source_refs":[_ref(selection["descriptor_ref"])],"reason":"RETAINED_EXPLICIT_MONETARY_SCENARIO_ENGINEERING_SUITABILITY_UNKNOWN"}
                conditions[condition["condition_id"]] = result or {"state":"unknown","actual":None,"evidence_basis":None,"source_refs":[],"reason":"LCC_CURRENT_CONDITION_NOT_BOUND"}
            binding["condition_bindings"][line["line_id"]] = {"use_id":use["use_id"],"use_version":use["use_version"],"conditions":conditions}
        scaffold = fields["scaffolding"]
        if scaffold and scaffold.get("system_token"):
            binding["scaffold_evidence"] = {**{key:copy.deepcopy(scaffold[key]) for key in ("setup_token","work_zone","system_token","load_class","width_m","width_class_literal","coverage_geometry_token") if key in scaffold},"source_refs":[frozen]}
        event["owner_binding"] = binding
    profile_row = cap["economic_profiles"][0]
    profile = json.loads(read(profile_row["profile_ref"]))
    standard = method["main_standard_profile"]
    primary_profile = canonical_standard_profile(standard["scenario_id"],standard["scenario_version"])
    return {"assessment_scope":copy.deepcopy(prepared["scope"]),"input_ref":selection["descriptor_ref"],"qualification_ref":selection["descriptor_ref"],
        "source_records":[],"source_gaps":source_gaps,"source_refs":source_refs,"slot_attribution":{},
        "held_source_refs":[selection["reference_map_ref"],*([selection["subject_join_ref"]] if selection.get("subject_join_ref") else []),*[row["local_ref"] for row in entries]],
        "preparation_gaps":[gap for gap in output["missing_inputs"] if gap != "LCC_MAINTENANCE_REQUIRES_QUALIFIED_FIXED_B0"]+join_state["reason_codes"],
        "retained_scenario_subject_join":join_state,
        "scenario_assumptions":({"scope":copy.deepcopy(prepared["scope"]),
            "source_ref":copy.deepcopy(selection["subject_join_ref"]),
            "basis":copy.deepcopy(join["human_scenario_basis"]),
            "conditions":copy.deepcopy(join["declared_condition_bindings"]),
            "site_observation_created":False} if join_state["allowed"] else None),
        "project_accounting":accounting,
        "operands":{"owner_context":{"schema_version":OWNER_CONTEXT,"workflow_path":"path_b","assessment_id":_token("assessment",prepared["scope"]),
            "frozen_input_ref":frozen,"object_bindings":{key:row["subject"] for key,row in objects.items()},"required_categories":task["required_categories"],"fixture_only":False},
            "economic_profile":profile,"event_set":output["event_set"],"resolved_services":services,
            "shared_schedule":{"schema_version":SCHEDULE,"study_period_years":50,"frozen_input_ref":frozen,"schedule_ref":frozen,"events":schedule,"terminal_batches":terminal}},
        "maintenance":{"derive_fixed_B0":True,"scope_object_tokens":sorted(objects),"profile":primary_profile,"evidence_refs":[_ref(method["method_use_ref"])]}}
