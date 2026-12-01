"""Original frozen-wall task operands; no prices, admission, writes or clock defaults."""
from copy import deepcopy
from fractions import Fraction
from pathlib import Path

from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme, digest, need
from lcc_service_cashflow_r1.contracts import CATEGORIES, RELATIVE_EVENT_SET


def normalized_operation_scope(*,price_raw,use_raw,decision,decision_ref,qualification_ref,workspace_root):
    """Exact Owner-authorized semantic projection; original records stay raw."""
    import hashlib,json
    need(decision.get("schema_version")=="col-exact-existing-three-scaffold-operation-normalization-owner-decision/1.0"
         and decision.get("status")=="ACTUAL_ORIGINAL_COL_ACCEPTED_EXACT_THREE_OPERATION_SEMANTIC_MAPPING_ORIGINAL_SOURCE_AND_USE_SCOPES_UNCHANGED"
         and decision.get("mode_id")=="material_mode" and decision.get("workflow_path")=="path_b"
         and decision.get("method_id")=="mas-lcc-service-cashflow/1.0", "LCC_EXACT_OWNER_OPERATION_DECISION_REQUIRED")
    fact,use=json.loads(price_raw),json.loads(use_raw)
    matches=[row for row in decision["mappings"] if all(row.get(key)==value for key,value in
        (("service_id",use["service_id"]),("service_version",use["service_version"]),
         ("use_id",use["use_id"]),("use_version",use["use_version"])))]
    need(len(matches)==1,"LCC_EXACT_OPERATION_MAPPING_IDENTITY_REQUIRED")
    row=matches[0]
    for body,name in ((price_raw,"original_price_fact_ref"),(use_raw,"original_qualified_Use_ref")):
        need(len(body)==row[name]["bytes"] and hashlib.sha256(body).hexdigest()==row[name]["sha256"],
             "LCC_OPERATION_MAPPING_ORIGINAL_BYTES_CHANGED")
    qualified=row["actual_existing_qualification_ref"]
    actual_path=Path(workspace_root)/qualification_ref["relative_path"]
    need(str(actual_path.absolute()).replace("\\","/").casefold()==str(qualified["path"]).replace("\\","/").casefold()
         and all(qualification_ref[key]==qualified[key] for key in ("bytes","sha256")),
         "LCC_OPERATION_MAPPING_QUALIFIED_PARENT_CHANGED")
    need(row["source_position"]==fact["source_position"]
         and row["original_source_operation_pointer"]=="/included_operations/0"
         and row["original_Use_operation_pointer"]=="/operations/0"
         and fact["included_operations"]==[row["source_operation"]]
         and use["operations"]==[row["accepted_Use_operation"]]
         and use["measurement_rule_ref"]==row["original_measurement_rule_ref"]
         and use["required_conditions"]==row["required_conditions"]
         and fact["excluded_operations"]==row["excluded_operations_preserved"]
         and fact["unknown_operations"]==row["unknown_operations_preserved"]
         and fact["billing"]==row["billing"] and fact["unit_net_price"]==row["original_unit_net_price"],
         "LCC_OPERATION_MAPPING_SCOPE_OR_MEASUREMENT_CHANGED")
    return {"state":"exact_owner_operation_normalization","operations":[row["accepted_Use_operation"]],
        "original_source_operations":deepcopy(fact["included_operations"]),
        "price_fact_raw_sha256":hashlib.sha256(price_raw).hexdigest(),"service_use_raw_sha256":hashlib.sha256(use_raw).hexdigest(),
        "price_fact_semantic_sha256":digest(fact),"service_use_semantic_sha256":digest(use),
        "decision_ref":deepcopy(decision_ref),"qualification_ref":deepcopy(qualification_ref)}


def native_quantity_candidate(task, tokens, source_unit):
    """Notation aliases only; a quantity candidate is not a qualified measurement."""
    unit={"m²":"m2","m³":"m3"}.get(source_unit,source_unit)
    values=[task["quantities"].get(token,{}).get(unit) for token in tokens]
    if unit not in ("m2","m3") or not values or any(value is None for value in values):return None
    return {"value":lexeme(sum((decimal(value["value"]) for value in values),Fraction(0))),"unit":source_unit}


def derive_service_scope(*,task,objects,service,event_kind,event_id,bound_token):
    """One distinct terminal service over exact physical members and final cohorts."""
    use=service["service_use"]
    groups=[row for row in use["subject_conditions"] if row.get("grain")=="service"]
    if (event_kind!="terminal" or event_kind not in use["allowed_event_kinds"]
            or set(use["operations"])!={"demolition","disposal"} or len(groups)!=1):return None
    required=groups[0].get("permanent_ids",[])
    identities=[(row.get("id"),row.get("version")) for row in required]
    if not identities or len(set(identities))!=len(identities):return None
    tokens=[]
    for identity in identities:
        rows=[token for token,value in objects.items() if (value["subject"].get("permanent_id"),
            value["subject"].get("object_version"))==identity]
        if len(rows)!=1:return None
        tokens+=rows
    tokens=sorted(tokens)
    if any(token not in task["terminal_batches"] for token in tokens):return None
    quantity=native_quantity_candidate(task,tokens,service["price_fact"]["quantity_unit"])
    if quantity is None:return None
    members=[{"id":key,"version":version} for key,version in sorted(identities)]
    batches={token:task["terminal_batches"][token] for token in tokens}
    scope=bound_token("service-scope",{"freeze_ref":task["freeze_ref"],"event_id":event_id,
        "use_id":use["use_id"],"use_version":use["use_version"],"members":members,
        "physical_members":tokens,"terminal_batches":batches,"quantity":quantity})
    return {"service_scope_token":scope,"subject":{"object_id":scope,"mode_id":"material_mode",
        "grain":"service","member_refs":members},"object_tokens":tokens,"terminal_batch_bindings":batches,
        "frozen_input_ref":deepcopy(task["frozen_input_ref"]),"source_refs":[deepcopy(task["frozen_input_ref"])]}


def project_subject_objects(objects,evidence):
    """Retained qualified fields enrich a copy; immutable material identities stay exact."""
    result=deepcopy(objects)
    for data,_ in evidence:
        for token,subject in data.get("object_subject_bindings",{}).items():
            need(token in result,"LCC_PROJECT_SUBJECT_OUTSIDE_FREEZE")
            original=result[token]["subject"]
            need(all(subject.get(key)==original[key] for key in ("object_id","mode_id","grain"))
                 and all(key not in subject or value==subject[key] for key,value in original.items()),
                 "LCC_PROJECT_EVIDENCE_CANNOT_REBIND_FROZEN_SUBJECT")
            result[token]["subject"]={**original,**deepcopy(subject)}
    return result


def native_project_condition(*,task,objects,line,use,condition):
    """Resolve only a declared native thickness predicate; coats/patches/method stay unknown."""
    if condition["condition_id"]!=use["use_id"]+".source_maximum_plaster_thickness":return None
    limits=[row["maximum_thickness_m"] for row in use["subject_conditions"] if row.get("maximum_thickness_m") is not None]
    measured=[objects[token]["subject"].get("thickness_m") for token in line["object_tokens"]]
    if len(set(limits))!=1 or not measured or any(value is None for value in measured):return None
    if "frozen_native_measurement" not in condition["allowed_evidence_bases"]:return None
    return {"state":"known","actual":{"value":all(decimal(value)<=decimal(limits[0]) for value in measured),"unit":None},
        "evidence_basis":"frozen_native_measurement","source_refs":[deepcopy(task["frozen_input_ref"])]}


def frozen_slots_match(inputs,selected):
    rows=inputs.get("slots")
    if rows==selected:return True
    if (inputs.get("schema_version")!="mas-current-design-explicit-b-inputs/0.1-source"
            or type(rows) is not list or type(selected) is not list or len(rows)!=len(selected)):return False
    additions={"original_current_result_reference","effective_parameters","selected_package"}
    for row,original in zip(rows,selected):
        if (type(row) is not dict or type(original) is not dict or set(row)!=set(original)|additions
                or any(row[key]!=value for key,value in original.items())
                or type(row["original_current_result_reference"]) is not dict
                or type(row["effective_parameters"]) is not dict
                or set(row["effective_parameters"])!={"native_area","native_volume","native_layer_width"}
                or type(row["selected_package"]) is not list):return False
    return True


def shared_workpacks(*, freeze_ref, catalog, objects, bound_token):
    need(catalog.get("study_period_years") == 50
         and catalog.get("year_50_role") == "terminal_retirement_not_replacement",
         "LCC_FROZEN_SHARED_50_YEAR_CLOCK_REQUIRED")
    by_slot = {value["slot"]["slot_instance_id"]: token for token, value in objects.items()}
    need(len(by_slot) == len(objects), "LCC_DUPLICATE_FROZEN_SLOT")
    grouped, missing, complete = {}, [], set()
    for row in catalog["rows"]:
        if row.get("is_current_member") is not True:
            continue
        token = by_slot.get(row["slot_instance_id"])
        need(token is not None and row["member_record_id"] == objects[token]["slot"]["member_record_id"],
             "LCC_FROZEN_SCHEDULE_MEMBER_CHANGED")
        schedule = row["schedule"]
        if schedule.get("status") != "complete":
            missing.append("LCC_FROZEN_SCHEDULE_INCOMPLETE:" + token)
            continue
        complete.add(token)
        seen = set()
        for event in schedule["events"]:
            year = event["year"]
            need(type(year) is int and 0 < year < 50 and year not in seen,
                 "LCC_REPLACEMENT_MUST_BE_UNIQUE_INTERIOR_SHARED_YEAR")
            seen.add(year)
            need(type(event.get("event_id")) is str and event["event_id"], "LCC_ORIGINAL_SCHEDULE_EVENT_ID_REQUIRED")
            grouped.setdefault(year, []).append({"object_token": token, "original_event": deepcopy(event),
                                                 "schedule_id": schedule["schedule_id"]})
    missing += ["LCC_FROZEN_SCHEDULE_NOT_SELECTED:" + token for token in objects if token not in complete]
    result = []
    for year, rows in sorted(grouped.items()):
        event = {"event_id": "lcc-shared-workpack:" + digest({"freeze_ref": freeze_ref, "year": year, "rows": rows}),
                 "year": year}
        tokens = sorted(row["object_token"] for row in rows)
        result.append({"token": bound_token("schedule", {"freeze_ref": freeze_ref, "event": event, "objects": tokens}),
                       "event": event, "objects": tokens, "original_events": rows,
                       "schedule_id": "original-frozen-same-year-workpack"})
    return result, complete, sorted(set(missing))


def assemble_frozen_inputs(*, freeze_ref, frozen_ref, inputs, objects, bound_token, phase_weeks, geometry):
    """Bookkeeping and native quantities only; completeness never comes from services."""
    need(inputs.get("mode_id") == "material_mode" and inputs.get("path_id") == "Path_B",
         "LCC_EXACT_MATERIAL_PATH_B_FROZEN_INPUTS_REQUIRED")
    need(type(phase_weeks) is dict and set(phase_weeks) == {"installation", "replacement"}
         and all(type(value) is int and value >= 0 for value in phase_weeks.values()),
         "LCC_TWO_PHASE_SCAFFOLD_INPUTS_REQUIRED")
    groups, complete, missing = shared_workpacks(freeze_ref=freeze_ref,
        catalog=inputs["shared_replacement_schedule"], objects=objects, bound_token=bound_token)
    slots = {row["slot_instance_id"]: row for row in inputs["slots"]}
    need(len(slots) == len(inputs["slots"]) == len(objects), "LCC_FROZEN_OBJECT_VECTOR_CHANGED")
    quantities = {}
    for token, value in objects.items():
        slot = slots.get(value["slot"]["slot_instance_id"])
        need(slot is not None and slot["member_record_id"] == value["slot"]["member_record_id"],
             "LCC_FROZEN_QUANTITY_MEMBER_CHANGED")
        quantities[token] = {}
        for key, unit in (("native_area", "m2"), ("native_volume", "m3")):
            native = slot.get("effective_parameters", {}).get(key)
            if type(native) is not dict or type(native.get("si")) is not dict or native["si"].get("unit") != unit:
                missing.append("LCC_FROZEN_NATIVE_QUANTITY_MISSING:" + token + ":" + unit)
                continue
            amount = native["si"]["lexeme"]
            decimal(amount)
            quantities[token][unit] = {"value": amount, "unit": unit}
    current = {token: "lcc-frozen-batch:" + digest({"freeze_ref": freeze_ref, "object": token, "installed_year": 0})
               for token in objects}
    batches = {}
    for group in groups:
        removed = {token: current[token] for token in group["objects"]}
        installed = {token: "lcc-frozen-batch:" + digest({"freeze_ref": freeze_ref, "object": token,
            "installed_year": group["event"]["year"]}) for token in group["objects"]}
        value = {"removed_batches": removed, "installed_batches": installed}
        batches[group["event"]["event_id"]] = value
        for row in group["original_events"]:
            token = row["object_token"]
            original = {"removed_batches": {token: removed[token]}, "installed_batches": {token: installed[token]}}
            prior = batches.setdefault(row["original_event"]["event_id"], original)
            for kind in ("removed_batches", "installed_batches"):
                need(not set(prior[kind]) & set(original[kind]) or all(prior[kind][t] == original[kind][t]
                     for t in set(prior[kind]) & set(original[kind])), "LCC_FROZEN_BATCH_EVENT_CONFLICT")
                prior[kind].update(original[kind])
        current.update(installed)
    requirements = {category: {"state": "required", "source_refs": [deepcopy(frozen_ref)]} for category in CATEGORIES}
    return {"freeze_ref": deepcopy(freeze_ref), "frozen_input_ref": deepcopy(frozen_ref),
        "required_categories": requirements, "quantities": quantities, "workpacks": groups,
        "schedule_batches": batches, "terminal_batches": {token: current[token] for token in complete},
        "phase_weeks": deepcopy(phase_weeks), "geometry": deepcopy(geometry),
        "initial_access_inclusion": {"state": "unknown", "combined_amount": None,
            "reason": "unavailable_overlap_unknown", "source_refs": [deepcopy(frozen_ref)]},
        "frozen_scope": {"freeze_ref": deepcopy(freeze_ref), "scope_object_tokens": sorted(objects),
            "study_clock": {"time_basis": "relative_study_years", "origin": "initial_installation",
                "study_period_years": 50, "assessment_scope": "new_design"},
            "B0": None, "B0_state": "requires_original_qualified_year0_nonoverlapping_cashflows"},
        "missing_inputs": sorted(set(missing))}


def native_line_binding(task, *, line, service, qualification, event_kind, event_ref, scaffolding):
    """Use exact native units once; source applicability remains the kernel's job."""
    use, fact = service["service_use"], service["price_fact"]
    unit = fact["quantity_unit"]
    native_unit={"m²":"m2","m³":"m3","m²Wo":"m2week"}.get(unit,unit)
    scaffold = set(line["operations"]) <= {"scaffold_setup", "scaffold_rental", "scaffold_dismantling",
                                          "scaffold_alteration", "scaffold_additional_service"}
    basis = "explicit_project_approximation" if scaffold else "source_native_measured"
    if basis not in use["allowed_quantity_bases"]:
        return None
    if scaffold:
        geometry = task["geometry"]
        if geometry is None:
            return None
        if native_unit == "m2":quantity = {"value": geometry["area_lexeme"], "unit": unit}
        elif (native_unit == "m2week" and fact["billing"]["kind"] == "once"
                and line["operations"] == ["scaffold_rental"] and type(scaffolding) is dict):
            quantity = {"value": lexeme(decimal(geometry["area_lexeme"]) * decimal(scaffolding["duration_weeks"])),
                        "unit": unit}
        else:return None
    else:
        native_unit={"m²":"m2","m³":"m3"}.get(unit,unit)
        values = [task["quantities"][token].get(native_unit) for token in line["object_tokens"]]
        if not values or any(value is None for value in values):
            return None
        quantity = {"value": lexeme(sum((decimal(value["value"]) for value in values), Fraction(0))), "unit": unit}
    # Physical full-object work scopes are MAS-owned and exist independently of
    # Source rows. The kernel still checks each exact Use, grain, condition,
    # operation and native measurement before accepting this coverage claim.
    coverage = [{"object_token": token, "scope_id": "lcc-frozen-work-scope:" + digest({
        "freeze": task["freeze_ref"], "object": token, "operation": operation}),
        "operations": [operation], "fraction": "1"}
        for token in line["object_tokens"] for operation in line["operations"]]
    return {"quantity": quantity, "measurement": {**quantity, "measurement_basis": basis,
        "measurement_rule_ref": deepcopy(use["measurement_rule_ref"]),
        "source_refs": [deepcopy(task["frozen_input_ref"]), deepcopy(event_ref)]}, "coverage": coverage}


def prepare_events(*, task, objects, services, bound_token):
    """Return the existing relative event-set DTO for explicit save_events.

    Only unique qualified applicable choices are selected. Missing/ambiguous
    services remain reported; six requirements do not shrink to received rows.
    """
    from lcc_service_cashflow_r1.kernel import _subject_matches
    missing = list(task["missing_inputs"])+["LCC_MAINTENANCE_REQUIRES_QUALIFIED_FIXED_B0"]
    cases = [("initial_installation", 0, sorted(objects), None)]
    cases += [("replacement", row["event"]["year"], row["objects"], row["token"]) for row in task["workpacks"]]
    cases += [("terminal", 50, sorted(objects), None)]
    events = []
    for kind, year, tokens, schedule in cases:
        event_id = "lcc-frozen-project-event:" + digest({"freeze": task["freeze_ref"], "kind": kind, "year": year})
        fields = {"kind": kind, "occurrence_date": None, "payment_date": None, "study_year": None,
                  "object_tokens": tokens, "services": [], "scaffolding": None}
        if schedule is not None:
            fields["schedule_event_token"] = schedule
        operations = ["installation"] if kind == "initial_installation" else ["demolition", "disposal"] if kind == "terminal" else ["installation", "demolition", "disposal"]
        # Demolition and disposal stay one service line when the source is joint.
        assigned = set()
        grouped={}
        for service_token,service in services.items():
            if service is None or "main_lcc" not in service["service_use"]["allowed_purposes"]:continue
            scope=derive_service_scope(task=task,objects=objects,service=service,event_kind=kind,
                event_id=event_id,bound_token=bound_token)
            if scope is not None and set(scope["object_tokens"])<=set(tokens):
                grouped.setdefault(tuple(scope["object_tokens"]),[]).append((service_token,service,scope))
        for members,choices in grouped.items():
            if len(choices)!=1:
                missing.append("LCC_JOINT_SERVICE_AMBIGUOUS:"+event_id);continue
            service_token,service,scope=choices[0]
            ops=sorted(service["service_use"]["operations"])
            assigned.update((token,operation) for token in members for operation in ops)
            fields["services"].append({"line_id":event_id+":"+digest({"service":service_token,"members":members}),
                "service_token":service_token,"purpose":"main_lcc","operations":ops,"object_tokens":list(members),
                "quantity":native_quantity_candidate(task,members,service["price_fact"]["quantity_unit"]),
                "service_scope_token":scope["service_scope_token"]})
        for token in tokens:
            for wanted in operations:
                if (token, wanted) in assigned:
                    continue
                options = [(key, value) for key, value in services.items() if value is not None
                    and kind in value["service_use"]["allowed_event_kinds"]
                    and "main_lcc" in value["service_use"]["allowed_purposes"]
                    and wanted in value["service_use"]["operations"]
                    and all(_subject_matches(objects[token]["subject"], condition)
                            for condition in value["service_use"]["subject_conditions"])]
                if kind=="initial_installation":
                    mapped=[row for row in options if row[1].get("initial_installed_facts") is not None]
                    if mapped:options=mapped
                if len(options) != 1:
                    missing.append(("LCC_QUALIFIED_SERVICE_MISSING:" if not options else "LCC_QUALIFIED_SERVICE_AMBIGUOUS:") + kind + ":" + token + ":" + wanted)
                    continue
                key, value = options[0]
                ops = sorted(set(value["service_use"]["operations"]) & set(operations))
                if not set(ops) <= {"installation"} and not set(ops) <= {"demolition", "disposal"}:
                    missing.append("LCC_INDIVISIBLE_UNSUPPORTED_SERVICE_COMBINATION:" + key)
                    continue
                assigned.update((token, operation) for operation in ops)
                fields["services"].append({"line_id": event_id + ":" + digest({"service": key, "object": token}),
                    "service_token": key, "purpose": "main_lcc", "operations": ops,
                    "object_tokens": [token], "quantity": native_quantity_candidate(task,[token],value["price_fact"]["quantity_unit"])})
        # One joint service for several frozen objects is one native quantity,
        # never separate demolition and disposal charges or per-layer packages.
        merged = {}
        for line in fields["services"]:
            key = line["service_token"], tuple(line["operations"])
            if key in merged:
                merged[key]["object_tokens"] += line["object_tokens"]
            else:
                merged[key] = line
        fields["services"] = list(merged.values())
        if kind in ("initial_installation", "replacement"):
            phase = "installation" if kind == "initial_installation" else "replacement"
            choices = {}
            for operation in ("scaffold_setup", "scaffold_rental", "scaffold_dismantling"):
                rows = [(key, value) for key, value in services.items() if value is not None
                    and value["service_use"]["operations"] == [operation]
                    and kind in value["service_use"]["allowed_event_kinds"]
                    and "main_lcc" in value["service_use"]["allowed_purposes"]
                    and "explicit_project_approximation" in value["service_use"]["allowed_quantity_bases"]]
                if len(rows) == 1:
                    choices[operation] = rows[0]
            systems = []
            for _, value in choices.values():
                conditions = value["service_use"]["subject_conditions"]
                exact = [row for row in conditions if row.get("grain") == "service"
                    and len(row.get("system_tokens", [])) == len(row.get("load_classes", [])) == 1
                    and row.get("minimum_width_m") is not None
                    and row.get("minimum_width_m") == row.get("maximum_width_m")]
                if len(exact) == 1:
                    row = exact[0]
                    systems.append((row["system_tokens"][0], row["load_classes"][0], row["minimum_width_m"]))
            # Existing LK4/W09 rules declare a width class, not a numeric width.
            # These are selected Source-family attributes; required-condition
            # evidence remains separately qualified at the actual event join.
            literals=[]
            for _,value in choices.values():
                use=value["service_use"]
                loads=[row["load_classes"][0] for row in use["subject_conditions"]
                    if row.get("grain")=="service" and len(row.get("load_classes",[]))==1]
                widths=[row["expected"]["value"] for row in use.get("required_conditions",[])
                    if row["condition_id"].endswith(":width_class_literal")
                    and row.get("operator")=="equals" and row.get("expected",{}).get("unit") is None]
                if len(loads)==len(widths)==1:literals.append((loads[0],widths[0]))
            literal=(len(choices)==len(literals)==3 and len(set(literals))==1)
            if len(choices)==3 and task["geometry"] is not None and (literal or len(systems)==3 and len(set(systems))==1):
                if literal:
                    load,width_class=literals[0]
                    system=bound_token("scaffold-system",{"freeze_ref":task["freeze_ref"],
                        "family":[value["service_use"]["use_id"] for _,value in choices.values()],
                        "load_class":load,"width_class_literal":width_class})
                    width_fields={"width_class_literal":width_class}
                else:
                    system,load,width=systems[0];width_fields={"width_m":width}
                fields["scaffolding"] = {"access_required": True, "duration_weeks": str(task["phase_weeks"][phase]),
                    "setup_token": event_id + ":access", "work_zone": "frozen-wall:" + digest(task["freeze_ref"]),
                    "system_token": system, "load_class": load, **width_fields,
                    "coverage_geometry_token": "frozen-facade:" + digest(task["geometry"]),
                    "served_object_tokens": tokens, "sharing_basis": "one_package_per_same_project_event_year_not_per_slot",
                    "allocation": {"method": "unallocated", "rationale": "One physical wall work package; no invented per-layer allocation."}}
                for operation, (key, selected) in choices.items():
                    fact=selected["price_fact"]
                    amount=task["geometry"]["area_lexeme"]
                    if fact["quantity_unit"] in ("m2week","m²Wo") and fact["billing"]["kind"]=="once" and operation=="scaffold_rental":
                        amount=lexeme(decimal(amount)*Fraction(task["phase_weeks"][phase]))
                    fields["services"].append({"line_id": event_id + ":" + operation,
                        "service_token": key, "purpose": "main_lcc", "operations": [operation],
                        "object_tokens": tokens, "quantity": {"value": amount, "unit": fact["quantity_unit"]}})
            else:
                fields["scaffolding"] = {"access_required": True, "duration_weeks": str(task["phase_weeks"][phase])}
                missing.append("LCC_SCAFFOLD_EXACT_COMPATIBLE_SYSTEM_AND_COVERAGE_REQUIRED:" + event_id)
        events.append({"event_id": event_id, "project_fields": fields})
    return {"event_set": {"schema_version": RELATIVE_EVENT_SET,
        "time_basis":"relative_study_years","origin":"initial_installation","study_period_years":50,
        "assessment_scope":"new_design","events": events},
        "required_categories": deepcopy(task["required_categories"]), "frozen_scope": deepcopy(task["frozen_scope"]),
        "missing_inputs": sorted(set(missing)),
        "quantity_notation": [{"event_id":event["event_id"],"line_id":line["line_id"],
            "source_unit":line["quantity"]["unit"],"task_unit":{"m²":"m2","m³":"m3"}.get(line["quantity"]["unit"],line["quantity"]["unit"]),
            "native_quantity_lexeme":line["quantity"]["value"],"frozen_input_ref":deepcopy(task["frozen_input_ref"]),
            "measurement_qualification_created":False}
            for event in events for line in event["project_fields"]["services"] if line["quantity"] is not None],
        "calculation_started": False, "Store_called": False}


def prepare_owner_project_join(*,task,objects,services,event_set,command,context_id,bound_token,method_selector):
    """Original Owner's per-event input preparation, persisted by save_events.

    The caller owns the detached event set. No price or cashflow is calculated;
    no Source qualification, missing condition or old result is manufactured.
    """
    templates=prepare_events(task=task,objects=objects,services=services,bound_token=bound_token)["event_set"]["events"]
    measurements,conditions,subjects,provenance,scaffolds=[],[],{},[],[]
    for index,event in enumerate(event_set["events"]):
        fields=event["project_fields"];kind=fields["kind"]
        compatible=[row["project_fields"] for row in templates if row["project_fields"]["kind"]==kind
            and row["project_fields"].get("schedule_event_token")==fields.get("schedule_event_token")]
        selected={line["service_token"] for line in fields["services"]}
        if kind in ("initial_installation","replacement") and len(compatible)==1:
            template=compatible[0]
            access={line["service_token"] for line in template["services"]
                if set(line["operations"])<={"scaffold_setup","scaffold_rental","scaffold_dismantling"}}
            if len(access)==3 and access<=selected and template["scaffolding"].get("system_token"):
                expected=deepcopy(template["scaffolding"]);expected["setup_token"]=event["event_id"]+":access"
                actual=fields.get("scaffolding") or {}
                for key,value in expected.items():
                    need(key not in actual or actual[key]==value,"LCC_SAVED_SCAFFOLD_INPUT_CHANGED:"+key)
                fields["scaffolding"]={**expected,**actual}
        if kind=="terminal":need(fields["scaffolding"] is None,"LCC_TERMINAL_SCAFFOLD_NOT_SUPPORTED")
        for line_index,line in enumerate(fields["services"]):
            service=services.get(line["service_token"])
            if service is None:continue
            use,fact=service["service_use"],service["price_fact"]
            if kind not in use["allowed_event_kinds"]:continue
            grouped=any(row.get("grain")=="service" and row.get("permanent_ids") for row in use["subject_conditions"])
            if grouped:
                scope=derive_service_scope(task=task,objects=objects,service=service,event_kind=kind,
                    event_id=event["event_id"],bound_token=bound_token)
                if scope is not None and set(scope["object_tokens"])==set(line["object_tokens"]):
                    need(line.get("service_scope_token") in (None,scope["service_scope_token"]),
                         "LCC_EXACT_DERIVED_SERVICE_SCOPE_REQUIRED")
                    line["service_scope_token"]=scope["service_scope_token"]
            access=set(line["operations"])<={"scaffold_setup","scaffold_rental","scaffold_dismantling"}
            quantity=native_quantity_candidate(task,line["object_tokens"],fact["quantity_unit"])
            basis="source_native_measured"
            if access:
                measured=native_line_binding(task,line=line,service=service,qualification={},event_kind=kind,
                    event_ref=task["frozen_input_ref"],scaffolding=fields.get("scaffolding"))
                quantity=None if measured is None else measured["quantity"];basis="explicit_project_approximation"
            elif basis not in use["allowed_quantity_bases"]:basis="explicit_project_approximation"
            if quantity is not None and basis in use["allowed_quantity_bases"]:
                if line["quantity"] is None:line["quantity"]=deepcopy(quantity)
                measurements.append({"service_use_id":use["use_id"],"service_use_version":use["use_version"],
                    "measurement_rule_ref":deepcopy(use["measurement_rule_ref"]),"event_id":event["event_id"],
                    "object_tokens":deepcopy(line["object_tokens"]),"measurement_basis":basis,"quantity":quantity,
                    "coverage":[{"object_token":token,"scope_id":"lcc-frozen-work-scope:"+digest({
                        "freeze":task["freeze_ref"],"object":token,"operation":operation}),
                        "operations":[operation],"fraction":"1"} for token in line["object_tokens"] for operation in line["operations"]]})
            for requirement in use.get("required_conditions",[]):
                key=requirement["condition_id"]
                declared=fields.get("condition_inputs",{}).get(line["line_id"],{}).get(key)
                if (type(declared) is not dict or declared.get("value") is None
                        or "explicit_project_declaration" not in requirement["allowed_evidence_bases"]):continue
                pointer="/events/"+str(index)+"/project_fields/condition_inputs/"+line["line_id"].replace("~","~0").replace("/","~1")+"/"+key.replace("~","~0").replace("/","~1")
                conditions.append({"use_id":use["use_id"],"use_version":use["use_version"],"event_id":event["event_id"],
                    "condition_id":key,"object_tokens":deepcopy(line["object_tokens"]),
                    "evidence_basis":"explicit_project_declaration","actual":{k:deepcopy(declared[k]) for k in ("value","unit")}})
                provenance.append({"event_id":event["event_id"],"condition_id":key,"event_input_pointer":pointer,
                    "evidence_basis":"explicit_project_declaration"})
                if key==use["use_id"]+".source_work_scope_two_coats_including_Spritzbewurf" and declared["value"] is True:
                    for token in line["object_tokens"]:
                        subjects[token]={**deepcopy(objects[token]["subject"]),"layer_count":2,"spray_coat":True}
        scaffold=fields.get("scaffolding")
        if kind in ("initial_installation","replacement") and type(scaffold) is dict and scaffold.get("system_token"):
            scaffolds.append({"event_id":event["event_id"],**deepcopy(scaffold)})
    data={"schema_version":"mas-lcc-frozen-project-evidence/1.0","evidence_kind":"original_owner_project_join",
        "freeze_ref":deepcopy(command["freeze_ref"]),
        "instance_refs":deepcopy(command["instance_refs"]),"context_freeze_binding":{"project_context_id":context_id,
            "freeze_ref":deepcopy(command["freeze_ref"]),"instance_refs":deepcopy(command["instance_refs"])},
        "measurements":measurements,"condition_bindings":conditions,"object_subject_bindings":subjects,
        "declared_field_provenance":provenance,"scaffold_evidence":scaffolds}
    qualification={"decision":"accepted_exact_frozen_project_measurement","data_sha256":digest(data),
        "freeze_ref":deepcopy(command["freeze_ref"]),"context_freeze_binding":deepcopy(data["context_freeze_binding"]),
        "issuer":"original_MAS_project_owner","static_method_selector":deepcopy(method_selector),
        "event_set_sha256":digest(event_set)}
    return {"schema_version":"mas-lcc-owner-project-join/1.0","context_freeze_binding":deepcopy(data["context_freeze_binding"]),
        "event_set_sha256":digest(event_set),"project_evidence":data,"project_qualification":qualification,"monetary_scope":None}


def project_existing_initial_fact(*,member,record,mapping_ref,source_ref,qualification_refs):
    """MAS ledger projection of an existing initial purpose, never a COL Use issuance."""
    facts=record["facts"];identity=record["object_identity"];name=member["member_record_id"]
    need(record.get("member_record_id")==name and identity.get("permanent_object_id")==name
         and identity.get("option_version")==member["version"] and digest(facts)==member["facts_sha256"]
         and record.get("facts_sha256")==member["facts_sha256"] and record.get("canonical_slot_id")==member["canonical_slot_id"]
         and facts.get("source_position")==member["source_position"] and record.get("source_field_pointers")==member["source_field_pointers"]
         and facts.get("permitted_use")==member["original_permitted_use"]==["functional_trial_initial_installation","initial_installed_C0_basis_for_existing_maintenance_sensitivity"]
         and member.get("ledger_mapping",{}).get("event_kind")=="initial_installation"
         and member["ledger_mapping"].get("event_year")==0 and member["ledger_mapping"].get("operations")==["installation"]
         and facts.get("native_unit")=="m2" and facts.get("amount_field")=="Mittel"
         and facts.get("amount_origin")=="original_full_installed_service_Mittel_no_EP_reconstruction"
         and facts.get("currency")=="EUR" and facts.get("tax_basis")=="net_excluding_MwSt",
         "LCC_EXISTING_INITIAL_FACT_PURPOSE_OR_IDENTITY_CHANGED")
    refs=[deepcopy(source_ref),deepcopy(mapping_ref)]
    fact={"schema_version":"mas-lcc-service-price-fact/1.0","service_id":name,"service_version":member["version"],
        "source_position":facts["source_position"],"source_amount_field":"Mittel","net_basis":"net","currency":"EUR",
        "native_unit":"m2","quantity_unit":"m2","unit_net_price":facts["amount_lexeme"],"price_base_date":None,
        "price_region":None,"price_period_literal":str(facts["price_date_or_year"]),"price_base_period":None,
        "price_date_state":"source_literal_only","source_scope_notes":[*facts["included_scopes"],*facts["excluded_scopes"],
            *facts.get("unknown_scopes",[]),*facts.get("original_source_scope_limits",[])],
        "source_observation_or_review_state":"released_source","review_binding_refs":deepcopy(qualification_refs),
        "price_basis":"unknown","price_kind":"unit_service_price","billing":{"kind":"once","source_refs":refs},
        "included_operations":["installation"],"excluded_operations":[],"unknown_operations":["scaffold_setup","scaffold_rental","scaffold_dismantling"],
        "source_refs":refs}
    use={"schema_version":"mas-lcc-service-use/1.1","use_id":"mas-existing-initial-purpose:"+name,
        "use_version":"1.0.0","service_id":name,"service_version":member["version"],"mode_id":"material_mode",
        "allowed_event_kinds":["initial_installation"],"allowed_purposes":["main_lcc"],"operations":["installation"],
        "subject_conditions":[{"grain":"material_layer","permanent_ids":[{"id":name,"version":member["version"]}]}],
        "required_conditions":[],"measurement_rule_ref":deepcopy(mapping_ref),"allowed_quantity_bases":["source_native_measured"],
        "qualification_state":"qualified_for_declared_use","missing_inputs":[],"source_refs":refs}
    return {"price_fact":fact,"service_use":use,"qualification_refs":deepcopy(qualification_refs),
        "registered_source_refs":[deepcopy(source_ref)],"relative_price_basis":{"time_basis":"relative_study_years","origin":"initial_installation",
            "treatment":"original_quote_as_research_year0_reference","comparability_decision":"accepted_for_declared_same_scope_research_use",
            "source_price_date":None,"source_price_period":None,"source_price_period_literal":fact["price_period_literal"],
            "source_price_date_state":fact["price_date_state"]},
        "initial_installed_facts":{"schema_version":"mas-existing-initial-facts-lifecycle-projection/1.0",
            "source_family":"material_mode_installed_service_cost_facts","member_record_id":name,"version":member["version"],
            "mapping_ref":deepcopy(mapping_ref),"original_permitted_use":deepcopy(member["original_permitted_use"]),
            "source_included_scopes":deepcopy(facts["included_scopes"]),"source_excluded_scopes":deepcopy(facts["excluded_scopes"]),
            "source_unknown_scopes":deepcopy(facts.get("unknown_scopes",[])),"new_COL_Use_created":False}}
