"""LCC on the genuine serial Owner, frozen Path B inputs and Original Store.

Import and HTTP GET never calculate or open a Store. A separately selected
Root use is mandatory; the old cost method and its qualification stay intact.
"""
from __future__ import annotations
import copy
from contextlib import contextmanager
from datetime import date
from decimal import Decimal, localcontext
import hashlib
from pathlib import Path
import re

from .admission import need
from .journal import canonical, digest
from .lcc_contracts_r1 import (ACTIONS,METHOD,TOOL,EXECUTE,STANDARD_EXECUTE,parse_command,bound_token,
    disposition,evidence_request,reason,request_id,unavailable_read)
from standard_sensitivity_r1.owner import StandardSensitivityOwnerMethods
from standard_sensitivity_r1.contracts import REGIONAL_METHOD, RELATIVE_METHOD
from standard_sensitivity_r1.regional import result_qualification, result_region_view
from standard_sensitivity_r1.relative import study_year_options

CAPABILITY="mas-lcc-original-owner-capability/1.0"


def _domain_ref(ref):
    return {"record_id":ref.get("record_id") or ref.get("relative_path") or ref.get("freeze_id"),
        "sha256":ref.get("sha256"),**({"bytes":ref["bytes"]} if "bytes" in ref else {})}


def _frozen_ref(command):
    value=command["freeze_ref"]
    return {"record_id":"original-path-b-freeze:"+value["freeze_id"],"sha256":value["sha256"]}


def _pointer(value,pointer):
    need(type(pointer) is str and (pointer=="" or pointer.startswith("/")),"LCC_EXACT_OWNER_SCOPE_POINTER_REQUIRED")
    for part in pointer.split("/")[1:] if pointer else []:
        part=part.replace("~1","/").replace("~0","~")
        value=value[int(part)] if type(value) is list and part.isdigit() else value[part]
    return value


class LifecycleCostOwner(StandardSensitivityOwnerMethods):
    def __init__(self,service):
        from .service import MaterialPipelineOwnerService
        need(type(service) is MaterialPipelineOwnerService,"LCC_GENUINE_ORIGINAL_PIPELINE_SERVICE_REQUIRED")
        self.service=service
        self.ports={};self.operations={};self.events={};self.results={};self.pending={}
        self.freezes={};self.objects={};self.schedule_options={};self.profiles={};self.services={}
        self.public_capabilities={};self.public_events={};self.public_results={}
        self.scope_caches={};self.active_scope=None
        self.operation_ports={}
        self.resolved_service_cache={};self.service_unavailable={}
        assessment=getattr(service.original,"original",None)
        self.assessment_service=assessment
        if assessment is not None:
            need(vars(assessment).get("_lcc_service_cashflow_owner") in (None,self),"LCC_ORIGINAL_ASSESSMENT_OWNER_ALREADY_BOUND")
            vars(assessment)["_lcc_service_cashflow_owner"]=self
        self.publish()

    def _cap_fields(self,authority):
        need(authority is not None,"LCC_CURRENT_ROOT_OWNER_USE_UNBOUND")
        cap=authority.policy.get("lcc_service_cashflow")
        need(type(cap) is dict and cap.get("schema_version")==CAPABILITY and cap.get("enabled") is True
             and cap.get("fixture_only") is self.service.fixture_only
             and cap.get("scope_binding")=="same_qualified_original_owner_session"
             and cap.get("method_id")==METHOD and cap.get("workflow_path")=="path_b"
             and type(cap.get("allowed_actions")) is list and set(cap["allowed_actions"])<=set(ACTIONS),
             "LCC_NEW_SCOPED_ROOT_USE_REQUIRED_OLD_COST_USE_IS_INSUFFICIENT")
        return cap

    def _cap(self):
        authority=self.service.pipeline_authority
        cap=self._cap_fields(authority)
        authority.replay()
        return cap

    def capability_ref(self):
        return copy.deepcopy(self.service.pipeline_authority.policy_ref)

    def _implementation_refs(self):
        """Use the qualified retained Code pins to distinguish corrected outcomes."""
        from lcc_service_cashflow_r1 import kernel
        from standard_sensitivity_r1 import relative,regional
        authority=self.service.pipeline_authority;root=authority.root.resolve();refs=[]
        for filename in (__file__,kernel.__file__,relative.__file__,regional.__file__):
            path=Path(filename).resolve()
            need(path.is_relative_to(root),"LCC_PRODUCT_SOURCE_ORIGIN_REQUIRED")
            target=path.relative_to(root).as_posix()
            rows=[row for row in authority.policy["source_files"] if row.get("relative_path")==target]
            raw=authority.sources.raw.get(target)
            need(len(rows)==1 and type(raw) is bytes and len(raw)==rows[0]["bytes"]
                 and hashlib.sha256(raw).hexdigest()==rows[0]["sha256"],"LCC_EXECUTING_SOURCE_NOT_ROOT_BOUND")
            refs.append(copy.deepcopy(rows[0]))
        return refs

    def _bound_data(self,ref):
        from .user_data_packages_r1 import document
        need(type(ref) is dict and set(ref)=={"relative_path","bytes","sha256"},"LCC_EXACT_BOUND_LOCAL_DATA_REF_REQUIRED")
        authority=self.service.pipeline_authority
        raw=authority.sources.raw.get(ref["relative_path"])
        need(type(raw) is bytes and len(raw)==ref["bytes"] and hashlib.sha256(raw).hexdigest()==ref["sha256"],
             "LCC_CURRENT_ROOT_DATA_NOT_RETAINED")
        return document(raw)

    def authorize(self,action,journal):
        self.service._serial()
        # Only capability shape follows the just-completed authority replay.
        # Journal, action and executing-Source guards below remain per call.
        cap=self._cap_fields(self.service.pipeline_authority)
        need(action in cap["allowed_actions"] and journal.authority is self.service.pipeline_authority,
             "LCC_EXACT_OWNER_ACTION_NOT_GRANTED")
        journal._guard()
        need(journal.entry.project["scope"]["mode_id"]=="material_mode"
             and journal.fixture_only is self.service.fixture_only,"LCC_ORIGINAL_MODE_OR_FIXTURE_SCOPE_CHANGED")
        if not self.service.fixture_only:
            root=journal.authority.root.resolve()
            for name in ("lcc_owner_r1.py","lcc_store_r1.py","lcc_contracts_r1.py"):
                path=Path(__file__).resolve().parent/name
                need(path.is_relative_to(root),"LCC_PRODUCT_SOURCE_ORIGIN_REQUIRED")
                relative=path.relative_to(root).as_posix()
                rows=[row for row in journal.authority.policy["source_files"] if row.get("relative_path")==relative]
                raw=journal.authority.sources.raw.get(relative)
                need(len(rows)==1 and type(raw) is bytes and len(raw)==rows[0]["bytes"]
                     and hashlib.sha256(raw).hexdigest()==rows[0]["sha256"],"LCC_EXECUTING_SOURCE_NOT_ROOT_BOUND")
        if action=="execute_lcc":
            self._method_use(cap)
        return cap

    def _method_use(self,cap):
        use=cap.get("method_use")
        need(type(use) is dict and use.get("method_id")==METHOD and use.get("workflow_path")=="path_b"
             and use.get("decision")=="accepted_new_service_cashflow_method"
             and type(use.get("qualification_ref")) is dict,"LCC_NEW_PATH_B_METHOD_USE_QUALIFICATION_REQUIRED")
        qualified=self._bound_data(use["qualification_ref"])
        need(qualified.get("method_id")==METHOD and qualified.get("workflow_path")=="path_b"
             and qualified.get("decision")=="accepted_new_service_cashflow_method",
             "LCC_OLD_QUALIFIED_SCOPE_CANNOT_GRANT_NEW_METHOD")
        return use

    def _activate_scope(self,journal):
        if self.active_scope==journal._scope:return
        scope=self.scope_caches.setdefault(journal._scope,{key:{} for key in ("events","results","operations","pending")})
        for key,value in scope.items():setattr(self,key,value)
        self.active_scope=journal._scope

    def _port(self):
        from .lcc_store_r1 import OriginalStoreLCCOperations
        packages=self.service.user_data_packages
        packages.refresh_bindings()
        value=packages.ports.get("material_mode")
        need(value is not None,"LCC_ORIGINAL_OWNER_SESSION_JOURNAL_UNBOUND")
        journal=value.journal
        self._activate_scope(journal)
        key=id(journal.entry)
        if key not in self.ports:self.ports[key]=OriginalStoreLCCOperations(controller=self,journal=journal)
        return self.ports[key]

    def _retain_operation(self,command,port):
        """Keep an in-flight operation's original entry across UI selection."""
        key=command["request_id"]
        old=self.operation_ports.get(key)
        need(old is None or old[0] is port and old[1]==command,
             "LCC_OPERATION_IDEMPOTENCY_CONFLICT")
        self.operation_ports[key]=(port,copy.deepcopy(command))

    def _port_for_restored_entry(self,entry):
        key=id(entry)
        if key not in self.ports:
            from .lcc_store_r1 import OriginalStoreLCCOperations
            journal=self.service.user_data_packages.journal_for_verified_session(entry,
                source_original_entry=self.service.package_source_entry)
            self.ports[key]=OriginalStoreLCCOperations(controller=self,journal=journal)
        return self.ports[key]

    @contextmanager
    def _recovery_scope(self,request,*,original_command=None,input_binding=None):
        """Select the original operation, never the current UI's session.

        Retained ports belong to this original Owner. Each read still performs
        its original journal/authority checks. Ambiguity is not a fallback to
        the currently selected wall, and this method never executes the kernel.
        """
        retained=self.operation_ports.get(request)
        if original_command is None and retained is not None:original_command=retained[1]
        if retained is None:
            # Explicit recovery may follow a restart before an old object is
            # selected again. These are already-restored original entries,
            # never a directory/Store scan or a new project constructor.
            original=getattr(getattr(self,'service',None),'original',None)
            wall_owner=getattr(original,'_wall_owner',None)
            for state in getattr(wall_owner,'_walls',{}).values():
                if state._entry.project['scope']['mode_id']=='material_mode':
                    self._port_for_restored_entry(state._entry)
        ports=([retained[0]] if retained is not None else list(self.ports.values()))
        if retained is not None and original_command is not None:
            need(retained[1]==original_command,"LCC_OPERATION_IDEMPOTENCY_CONFLICT")
        matches=[]
        for port in ports:
            record=port.read_operation(request,command=original_command)
            if record is None:
                record=port.read_operation(request,command=original_command,intent=True)
            if record is not None:
                if input_binding is not None:
                    need(record["record"]["input_binding"]==input_binding,
                         "LCC_RECOVERED_ORIGINAL_DISPATCH_OPERANDS_CONFLICT")
                matches.append((port,record))
        need(len(matches)<=1,"LCC_ORIGINAL_OPERATION_SCOPE_AMBIGUOUS")
        previous=self.active_scope
        previous_views={key:getattr(self,key) for key in ("events","results","operations","pending")}
        try:
            if matches:
                port,record=matches[0]
                self._activate_scope(port.journal)
                self._retain_operation(record["original_command"],port)
                yield port
            elif retained is not None:
                self._activate_scope(retained[0].journal)
                yield retained[0]
            else:
                yield None
        finally:
            self.active_scope=previous
            for key,value in previous_views.items():setattr(self,key,value)

    def _read_registered(self,locator):
        need(type(locator) is dict and set(locator)=={"package_id","package_version","member_record_id","member_sha256"},
             "LCC_EXACT_REGISTERED_RECORD_LOCATOR_REQUIRED")
        return self.service.user_data_packages.resolve_registered_record(mode_id="material_mode",**locator)

    def _initial_admission(self):
        from project_demo_context_r1.service import DemoContextOwnerService
        from new_model_eco_execution_r1.service import _MultiWallECOOwnerService
        from new_model_eco_execution_r1.admission import CurrentDesignECOAdmission
        current=self.assessment_service
        if type(current) is DemoContextOwnerService:current=current.original
        need(type(current) is _MultiWallECOOwnerService and type(current.eco_admission) is CurrentDesignECOAdmission,
             "LCC_EXISTING_INITIAL_ORIGINAL_ECO_ADMISSION_REQUIRED")
        admission=current.eco_admission
        need(admission.facts.get("release_admitted") is True,"LCC_EXISTING_INITIAL_FACTS_NOT_ADMITTED")
        return admission

    def _initial_catalogue(self,cap):
        self.initial_fact_records={}
        ref=cap.get("initial_installed_facts_join_ref")
        if ref is None:return
        from .lcc_frozen_inputs_r1 import project_existing_initial_fact
        from lcc_service_cashflow_r1.contracts import PRICE_FACT,SERVICE_USE,validate_record
        mapping=self._bound_data(ref)
        need(mapping.get("schema_version")=="structure-existing-initial-installation-purpose-lifecycle-join/1.0"
             and mapping.get("decision")=="ACCEPT_EXISTING_EXACT_FOUR_INITIAL_INSTALLATION_PURPOSE_AS_YEAR0_LIFECYCLE_LINE_WITH_ORIGINAL_GATES",
             "LCC_EXISTING_INITIAL_ROOT_MAPPING_REQUIRED")
        admission=self._initial_admission();admission.replay();authority=admission.current.authority;metadata=admission.facts
        members=mapping.get("members")
        need(type(members) is list and len(members)==4 and len({m["member_record_id"] for m in members})==4
             and {m["member_record_id"] for m in members}==set(metadata["by_member"])
             and set(metadata["by_member"])<=set(admission.policy["initial_installed_member_ids"]),
             "LCC_EXISTING_INITIAL_EXACT_FOUR_ADMITTED_MEMBERS_REQUIRED")
        refs=[_domain_ref(ref)]
        for key in ("existing_facts_binding_ref","existing_original_COL_acceptance_ref","existing_original_COL_nonrevocation_ref",
                    "existing_scoped_signature_ref","existing_policy_ref","existing_policy_nonrevocation_ref"):
            selected=mapping[key];name=selected["installed_relative_to_workspace"]
            body=authority.read(name,{k:selected[k] for k in ("bytes","sha256")})
            need(len(body)==selected["bytes"] and hashlib.sha256(body).hexdigest()==selected["sha256"],
                 "LCC_EXISTING_INITIAL_OWNING_PROOF_CHANGED:"+key)
            refs.append({"record_id":name,**{k:selected[k] for k in ("bytes","sha256")}})
        for member in members:
            selected=metadata["by_member"][member["member_record_id"]]
            record=selected["record"];body=metadata["raw_files"][selected["descriptor"]["path"]]
            original=member["existing_accepted_record_ref"]
            need(len(body)==original["bytes"] and hashlib.sha256(body).hexdigest()==original["sha256"],
                 "LCC_EXISTING_INITIAL_ORIGINAL_FACT_CHANGED")
            source={"record_id":original["installed_relative_to_workspace"],**{k:original[k] for k in ("bytes","sha256")}}
            value=project_existing_initial_fact(member=member,record=record,mapping_ref=_domain_ref(ref),source_ref=source,qualification_refs=refs)
            validate_record(value["price_fact"],PRICE_FACT);validate_record(value["service_use"],SERVICE_USE)
            price={"package_id":mapping["adapter_semantics"]["source_release_id"],
                "package_version":"sha256:"+hashlib.sha256(metadata["raw_files"][metadata["binding"]["control_paths"]["manifest"]]).hexdigest(),
                "member_record_id":member["member_record_id"],"member_sha256":original["sha256"]}
            row={"price_record":price,"qualified_use_ref":copy.deepcopy(ref),"initial_installed_facts":member["member_record_id"],
                "label":member["member_record_id"]+" initial installation (existing qualified facts)"}
            token=bound_token("service",row)
            need(token not in self.services,"LCC_DUPLICATE_SERVICE_BINDING")
            self.services[token]=row;self.initial_fact_records[token]=value

    def _initial_native_applicability(self,selected,resolved,*,native_rows,admission):
        from new_model_eco_execution_r1.owner import _match_installed_source_identity,_installed_native_applicability
        name=resolved["initial_installed_facts"]["member_record_id"]
        state=selected["state"];slots=[s for s in state.prepared["selected_slots"] if s["member_record_id"]==name]
        need(len(slots)==1,"LCC_EXISTING_INITIAL_FROZEN_MEMBER_REQUIRED")
        slot=slots[0];record=admission.facts["by_member"][name]["record"];native=native_rows[slot["role"]]
        _match_installed_source_identity(record,slot)
        proof=_installed_native_applicability(record,slot,native,admission.facts["admitted_member_pins"][slot["role"]],
            owner_inputs=admission.current.thickness_inputs_by_member.get(name),dimension_input=admission.current.dimension_inputs_by_member.get(name))
        need(proof["status"]=="applicable",proof["reason"] or "LCC_EXISTING_INITIAL_NATIVE_APPLICABILITY_MISSING")
        return proof

    def _service(self,token):
        from .user_data_packages_r1 import document
        from lcc_service_cashflow_r1.contracts import PRICE_FACT,SERVICE_USE,validate_record
        row=self.services.get(token)
        need(row is not None,"LCC_SERVICE_SELECTION_NOT_CURRENTLY_BOUND")
        port=self._port();self.authorize("read_lcc_result",port.journal)
        cache_key=(port.journal._scope,digest(row))
        if row.get("initial_installed_facts") is not None:
            self._initial_admission()
            value=copy.deepcopy(self.initial_fact_records[token])
            self.resolved_service_cache[cache_key]=copy.deepcopy(value)
            return value
        cached=self.resolved_service_cache.get(cache_key)
        if cached is not None:return copy.deepcopy(cached)
        price=self._read_registered(row["price_record"]);use=self._read_registered(row["service_use_record"])
        fact,app=document(price["raw"]),document(use["raw"])
        validate_record(fact,PRICE_FACT);validate_record(app,SERVICE_USE)
        need(price["record"]["source_schema_version"]==PRICE_FACT
             and price["record"]["permanent_id"]==fact["service_id"] and price["record"]["record_version"]==fact["service_version"]
             and use["record"]["source_schema_version"]==SERVICE_USE
             and use["record"]["permanent_id"]==app["use_id"] and use["record"]["record_version"]==app["use_version"],
             "LCC_REGISTERED_PERMANENT_ID_VERSION_AND_INNER_RECORD_MUST_MATCH")
        qualification=self._bound_data(row["qualified_use_ref"])
        identity={key:app[key] for key in ("service_id","service_version","use_id","use_version")}
        need(qualification.get("schema_version")=="mas-lcc-source-use-qualification/1.0"
             and qualification.get("decision")=="accepted_exact_service_use"
             and qualification.get("method_id")==METHOD and qualification.get("workflow_path")=="path_b"
             and qualification.get("mode_id")=="material_mode" and qualification.get("record_identity")==identity
             and fact["service_id"]==app["service_id"] and fact["service_version"]==app["service_version"]
             and qualification.get("price_fact_sha256")==hashlib.sha256(price["raw"]).hexdigest()
             and qualification.get("service_use_sha256")==hashlib.sha256(use["raw"]).hexdigest()
             and qualification.get("price_source_package")==price["source_package"]
             and qualification.get("service_use_source_package")==use["source_package"]
             and qualification.get("permitted_purposes")==app["allowed_purposes"],
             "LCC_NEW_SERVICE_USE_QUALIFICATION_MUST_MATCH_EXACT_RECORDS")
        owner=qualification.get("source_owner_binding")
        need(type(owner) is dict and set(owner)=={"acceptance_ref","decision_pointer","accepted_decision","accepted_scope_pointer","accepted_scope_sha256"},
             "LCC_ACTUAL_SOURCE_OWNER_ACCEPTED_USE_BINDING_REQUIRED")
        accepted=self._bound_data(owner["acceptance_ref"])
        scope=_pointer(accepted,owner["accepted_scope_pointer"])
        decision=_pointer(accepted,owner["decision_pointer"])
        need(type(decision) is str and decision==owner["accepted_decision"] and decision.casefold().startswith(("accepted","approved"))
             and type(scope) in (dict,list) and bool(scope) and digest(scope)==owner["accepted_scope_sha256"],
             "LCC_SOURCE_OWNER_ACCEPTED_SCOPE_OR_DECISION_CHANGED")
        release_refs,review_refs=qualification.get("release_refs"),qualification.get("review_refs")
        need(type(release_refs) is list and bool(release_refs) and type(review_refs) is list and bool(review_refs),
             "LCC_RELEASED_SOURCE_AND_SCOPED_REVIEW_REFS_REQUIRED")
        for ref in [*release_refs,*review_refs]:self._bound_data(ref)
        value={"price_fact":fact,"service_use":app,
            "qualification_refs":[_domain_ref(row["qualified_use_ref"]),_domain_ref(self.capability_ref()),
                _domain_ref(owner["acceptance_ref"]),*[_domain_ref(ref) for ref in [*release_refs,*review_refs]]],
            "registered_source_refs":[{"record_id":price["source_ref"]["record_id"],"sha256":hashlib.sha256(price["raw"]).hexdigest()},
                {"record_id":use["source_ref"]["record_id"],"sha256":hashlib.sha256(use["raw"]).hexdigest()}]}
        # Preserve the published preissue state; the later exact accepted Use
        # resolves administrative availability only. Project predicates follow.
        if (app["qualification_state"]=="unavailable"
                and qualification.get("actual_project_admission_is_separate") is True
                and qualification.get("all_source_Use_predicates_units_scopes_and_limits_remain_bound_by_exact_service_use_hash") is True
                and decision=="accepted_not_revoked"
                and scope=={"Use_identity":{"id":app["use_id"],"version":app["use_version"]},
                    "source_position":fact["source_position"]}):
            value["current_source_use_acceptance"]={"state":"exact_current_source_owner_accepted_conditional_use",
                "price_fact_semantic_sha256":digest(fact),"service_use_semantic_sha256":digest(app),
                "accepted_scope":copy.deepcopy(scope),"qualification_ref":_domain_ref(row["qualified_use_ref"]),
                "source_owner_acceptance_ref":_domain_ref(owner["acceptance_ref"])}
        if row.get("operation_normalization_ref") is not None:
            from .lcc_frozen_inputs_r1 import normalized_operation_scope
            local=row["operation_normalization_ref"]
            value["operation_normalization"]=normalized_operation_scope(price_raw=price["raw"],use_raw=use["raw"],
                decision=self._bound_data(local),decision_ref=_domain_ref(local),qualification_ref=row["qualified_use_ref"],
                workspace_root=self.service.pipeline_authority.root)
        self.resolved_service_cache[cache_key]=copy.deepcopy(value)
        return value

    def refresh_registered_services(self):
        """Explicit Owner-side source read, never HTTP GET or module import."""
        try:self._refresh_options()
        except (ValueError,KeyError,TypeError,OSError,RuntimeError):return
        self.service_unavailable={}
        for token in self.services:
            try:self._service(token)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError,ImportError) as error:self.service_unavailable[token]=reason(error)

    def _refresh_options(self):
        self.freezes={};self.objects={};self.schedule_options={};self.profiles={};self.services={}
        cap=self._cap();freeze_options=[]
        original=self.service.original
        for wall,view in getattr(original,"public_preparations",{}).items():
            command=view.get("command")
            if view.get("status")!="available" or type(command) is not dict:continue
            if command.get("workflow_path")!="path_b" or command.get("mode_id")!="material_mode":continue
            ft=bound_token("freeze",command["freeze_ref"])
            self.freezes[ft]={"wall":wall,"command":copy.deepcopy(command)}
            state=original._wall_owner._walls.get(wall)
            if state is None or state.prepared is None:continue
            if state.prepared.get("preparation_sha256")!=view.get("preparation_sha256"):continue
            self.freezes[ft]["state"]=state
            options=[]
            for slot in state.prepared.get("selected_slots",[]):
                identity=slot.get("library_identity") or {}
                key={"freeze_ref":command["freeze_ref"],"slot_instance_id":slot.get("slot_instance_id"),"identity":identity}
                if not key["slot_instance_id"]:continue
                ot=bound_token("object",key)
                subject={"object_id":key["slot_instance_id"],"mode_id":"material_mode","grain":"material_layer"}
                if identity.get("permanent_object_id"):subject["permanent_id"]=identity["permanent_object_id"]
                if identity.get("option_version"):subject["object_version"]=identity["option_version"]
                quantity=slot.get("project_quantity") or {}
                if quantity.get("thickness_m_lexeme") is not None:subject["thickness_m"]=quantity["thickness_m_lexeme"]
                self.objects[ot]={"freeze_token":ft,"subject":subject,"slot":copy.deepcopy(slot)}
                options.append({"label":slot.get("role") or "Frozen material layer","token":ot,"role":slot.get("role"),
                    "native_quantities":copy.deepcopy(quantity),"identity_status":"original_frozen_slot"})
            schedule=[]
            catalog=state.prepared.get("shared_replacement_schedule") or {}
            for row in catalog.get("rows",[]):
                if row.get("is_current_member") is not True:continue
                ots=[key for key,value in self.objects.items() if value["freeze_token"]==ft and
                     value["slot"].get("slot_instance_id")==row.get("slot_instance_id")]
                for event in row.get("schedule",{}).get("events",[]):
                    if type(event.get("year")) is not int or not 0<event["year"]<50:continue
                    st=bound_token("schedule",{"freeze_ref":command["freeze_ref"],"schedule_id":row["schedule"].get("schedule_id"),"event":event,"objects":ots})
                    self.schedule_options[st]={"freeze_token":ft,"event":copy.deepcopy(event),"objects":ots,"schedule_id":row["schedule"].get("schedule_id")}
                    schedule.append({"label":str(row.get("role") or "Material")+" replacement, year "+str(event["year"]),
                        "token":st,"event_kind":"replacement","occurrence_year":str(event["year"]),"object_tokens":ots})
            from .lcc_frozen_inputs_r1 import shared_workpacks
            grouped,_,_=shared_workpacks(freeze_ref=command["freeze_ref"],catalog=catalog,
                objects={key:value for key,value in self.objects.items() if value["freeze_token"]==ft},bound_token=bound_token)
            for row in grouped:
                self.schedule_options[row["token"]]={**copy.deepcopy(row),"freeze_token":ft}
                schedule.append({"label":"Shared replacement work, year "+str(row["event"]["year"]),
                    "token":row["token"],"event_kind":"replacement","occurrence_year":str(row["event"]["year"]),
                    "object_tokens":row["objects"]})
            # Coverage and system options require their own exact project/source
            # evidence. A frozen material area or L x estimated H is not enough.
            coverage=[copy.deepcopy(row) for row in cap.get("coverage_options",[]) if row.get("freeze_token")==ft]
            freeze_options.append({"label":"Saved Path B freeze — "+str(state.component_id),"token":ft,
                "objects":options,"schedule_events":schedule,"coverage_options":coverage})
        for row in cap.get("service_records",[]):
            token=bound_token("service",{key:row.get(key) for key in ("price_record","service_use_record","qualified_use_ref")})
            need(token not in self.services,"LCC_DUPLICATE_SERVICE_BINDING")
            self.services[token]=copy.deepcopy(row)
        self._initial_catalogue(cap)
        from lcc_service_cashflow_r1.contracts import validate_economic_profile
        for row in cap.get("economic_profiles",[]):
            profile=self._bound_data(row["profile_ref"]);validate_economic_profile(profile)
            qualified=self._bound_data(row["qualification_ref"])
            relative=profile.get("time_basis")=="relative_study_years"
            need(qualified.get("schema_version")=="mas-lcc-economic-profile-qualification/"+("2.0" if relative else "1.0")
                 and qualified.get("decision")==("accepted_exact_relative_nominal_profile" if relative else "accepted_exact_nominal_profile")
                 and qualified.get("method_id")==METHOD and qualified.get("workflow_path")=="path_b"
                 and qualified.get("profile_sha256")==row["profile_ref"]["sha256"],
                 "LCC_EXPLICIT_NEW_NOMINAL_PROFILE_QUALIFICATION_REQUIRED")
            token=bound_token("profile",{"profile_ref":row["profile_ref"],"qualification_ref":row["qualification_ref"]})
            self.profiles[token]={**copy.deepcopy(row),"profile":profile}
        return cap,freeze_options

    def _freeze(self,token):
        selected=self.freezes.get(token)
        need(selected is not None,"LCC_FROZEN_SELECTION_NOT_CURRENTLY_PUBLISHED")
        state=selected.get("state")
        need(state is not None,"LCC_ORIGINAL_CURRENT_FREEZE_PREPARATION_CHANGED")
        frozen=state._freeze_entry.read_freeze(freeze_id=selected["command"]["freeze_ref"]["freeze_id"])
        self.service.original.authority.verify_agent_run_command(selected["command"],frozen,self.service.original.authority.capability)
        need(frozen.get("accepted_saved_by_original_owner") is True,"LCC_ORIGINAL_SAVED_PATH_B_FREEZE_REQUIRED")
        inputs=frozen["actual_inputs"]
        from .lcc_frozen_inputs_r1 import frozen_slots_match
        need(inputs.get("preparation_sha256")==state.prepared.get("preparation_sha256")
             and frozen_slots_match(inputs,state.prepared.get("selected_slots")),"LCC_FROZEN_OBJECT_OPTIONS_CHANGED")
        return selected,frozen["actual_inputs"]

    @staticmethod
    def _same_entry(port,selected):
        need(port.journal.entry is selected["state"]._entry,"LCC_CROSS_PROJECT_OR_SESSION_STORE_REFUSED")

    def _saved_context_input(self,port):
        """Capture the genuine context readback without upgrading its purpose."""
        from project_demo_context_r1.owner_store import DemoContextEntry
        entry=getattr(self.service.original,"context_entry",None)
        if type(entry) is not DemoContextEntry:
            return {"status":"unavailable","reason":"LCC_SAVED_PROJECT_CONTEXT_UNAVAILABLE"}
        need(entry.db is port.journal.db and entry.mutex is port.journal.mutex
             and entry.owner is port.journal.owner,"LCC_CONTEXT_DIFFERENT_ORIGINAL_OWNER_OR_STORE_REFUSED")
        value=entry.restore()
        if value.get("original_store_persisted") is not True:
            return {"status":"unavailable","reason":"LCC_SAVED_PROJECT_CONTEXT_UNAVAILABLE"}
        need(value.get("fixture_only") is self.service.fixture_only
             and value.get("complete") is True,"LCC_ORIGINAL_CONTEXT_READBACK_REQUIRED")
        return {"status":"saved_original_owner_context","context_revision_id":value["context_revision_id"],
            "revision":copy.deepcopy(value["revision"]),"owner_store_identity":copy.deepcopy(value["owner_store_identity"]),
            "persistence_qualification_ref":copy.deepcopy(value["persistence_qualification_ref"]),
            "original_record_binding":entry.cached_saved_record_binding_diagnostic(),
            "lcc_application_qualification_granted":False}

    def _runtime_inputs_for_save(self,port,selected,event_set,cap,*,inputs=None,profile_token=None):
        """Admit per-round scope through the existing explicit event save."""
        if cap.get("primary_maintenance",{}).get("method_id")!=RELATIVE_METHOD:return None
        from .lcc_store_r1 import RUNTIME_INPUTS,RUNTIME_INPUTS_V2
        from standard_sensitivity_r1.relative import CLOCK,validate_relative_events
        validate_relative_events(event_set,user_input=True)
        method=self._primary_method(cap)
        command=selected["command"]
        need(command.get("mode_id")=="material_mode" and command.get("workflow_path")=="path_b",
             "LCC_RUNTIME_INPUTS_ACCEPTED_MATERIAL_PATH_B_FREEZE_REQUIRED")
        runtime={"schema_version":RUNTIME_INPUTS,"mode_id":"material_mode","workflow_path":"path_b",
            "owner_scope":copy.deepcopy(port.journal.entry.project["scope"]),
            "freeze_ref":copy.deepcopy(command["freeze_ref"]),"instance_refs":copy.deepcopy(command["instance_refs"]),
            "study_clock":copy.deepcopy(CLOCK),"method_id":RELATIVE_METHOD,
            "method_qualification_ref":copy.deepcopy(method["method_use_ref"]),
            "project_context":self._saved_context_input(port)}
        selector=cap.get("primary_maintenance",{}).get("monetary_scope")
        if selector is None:return runtime
        need(type(inputs) is dict,"LCC_ORIGINAL_FROZEN_PROJECT_INPUTS_REQUIRED")
        from .lcc_frozen_inputs_r1 import prepare_owner_project_join
        from standard_sensitivity_r1.regional import prepare_owner_source_price_scope
        frozen=inputs.get("demo_context") or {}
        need(runtime["project_context"].get("status")=="saved_original_owner_context"
             and runtime["project_context"].get("context_revision_id")==frozen.get("context_revision_id"),
             "LCC_FROZEN_AND_SAVED_CONTEXT_REVISION_MISMATCH")
        task=self._frozen_task_inputs(selected,inputs)
        ft=bound_token("freeze",command["freeze_ref"])
        objects={key:value for key,value in self.objects.items() if value["freeze_token"]==ft}
        resolved={}
        for event in event_set["events"]:
            for line in event["project_fields"]["services"]:
                token=line["service_token"]
                if token not in resolved:
                    try:resolved[token]=self._service(token)
                    except (ValueError,KeyError,TypeError,OSError,RuntimeError):resolved[token]=None
        join=prepare_owner_project_join(task=task,objects=objects,services=resolved,event_set=event_set,
            command=command,context_id=frozen["context_id"],bound_token=bound_token,method_selector=selector)
        policy_ref=cap.get("primary_maintenance",{}).get("project_accounting_policy_ref")
        if policy_ref is not None:
            human=self._bound_data(policy_ref)
            need(human.get("schema_version")=="col-direct-human-material-installation-scaffold-demo-accounting-policy/1.0"
                 and human.get("status")=="DIRECT_HUMAN_PROJECT_ACCOUNTING_DECISION_RECORDED_NOT_A_SOURCE_PRICE_REWRITE_OR_FIVE_USE_SIGNATURE"
                 and human.get("policy",{}).get("project_accounting_scaffold_inclusion")=="treated_as_excluded_by_explicit_human_demo_policy",
                 "LCC_EXPLICIT_HUMAN_DEMO_ACCOUNTING_POLICY_REQUIRED")
            join["project_evidence"]["project_accounting"]={"state":"excluded_by_explicit_human_demo_policy",
                "policy_ref":_domain_ref(policy_ref),"frozen_input_ref":_frozen_ref(command),
                "context_freeze_binding":copy.deepcopy(join["context_freeze_binding"]),
                "source_inclusion_facts_changed":False,"maintenance_basis_expanded":False}
            join["project_qualification"].update(data_sha256=digest(join["project_evidence"]),
                project_accounting_decision="accepted_exact_new_context_frozen_project_accounting_assumption",
                project_accounting_policy_ref=copy.deepcopy(policy_ref))
        if profile_token is not None:
            join["monetary_scope"]=prepare_owner_source_price_scope(selector=selector,method=self._bound_data(selector["method_ref"]),
                command=command,scope_object_tokens=sorted(objects),frozen_context=frozen,
                economic_profile=self.profiles[profile_token]["profile"],event_set=event_set,
                resolved_services=resolved,service_records=self.services)
        runtime.update(schema_version=RUNTIME_INPUTS_V2,project_join=join)
        return runtime

    def _runtime_scope_inputs(self,selected):
        ref=selected.get("_runtime_event_ref")
        if ref is None:return None
        port=self._port();self._same_entry(port,selected)
        return port.read_runtime_inputs(ref,command=selected["command"])

    def _event_objects(self,event_set,ft):
        for event in event_set["events"]:
            fields=event["project_fields"]
            need(bool(fields["object_tokens"]),"LCC_EXPLICIT_EVENT_OBJECT_SELECTION_REQUIRED")
            for ot in fields["object_tokens"]:
                need(ot in self.objects and self.objects[ot]["freeze_token"]==ft,"LCC_CROSS_FREEZE_OBJECT_REFUSED")
            for line in fields["services"]:
                need(line["service_token"] in self.services,"LCC_UNKNOWN_SERVICE_OPTION")
                need(set(line["object_tokens"])<=set(fields["object_tokens"]),"LCC_SERVICE_OBJECTS_OUTSIDE_EVENT")
            st=fields.get("schedule_event_token")
            if st is not None:need(st in self.schedule_options and self.schedule_options[st]["freeze_token"]==ft,
                "LCC_CROSS_FREEZE_SCHEDULE_REFUSED")

    def _ensure_restored(self,port):
        if self.active_scope not in getattr(self,"restored_scopes",set()):self.restore()

    def _selection(self,command,*,saved_binding=None):
        port=self._port();self.authorize("execute_lcc",port.journal);self._ensure_restored(port)
        cap,_=self._refresh_options();selected,inputs=self._freeze(command["freeze_token"])
        self._same_entry(port,selected)
        head=self.events.get(command["freeze_token"])
        if saved_binding is not None:
            ref=saved_binding["event_record_ref"]
            head=port.read_record(ref)
        need(head is not None,"LCC_PROJECT_EVENTS_MUST_BE_EXPLICITLY_SAVED")
        selected={**selected,"_runtime_event_ref":{"record_id":head["record_id"],"sha256":head["sha256"]},
            "_source_price_frozen_context":inputs.get("demo_context")}
        event=head["record"]["payload"]
        selected["_lcc_event_set_sha256"]=digest(event["event_set"])
        need(event["freeze_token"]==command["freeze_token"] and event["event_revision_token"]==command["event_revision_token"]
             and event.get("economic_profile_token")==command["economic_profile_token"],
             "LCC_EVENT_REVISION_AND_ADOPTED_PROFILE_MUST_MATCH_SAVED_INPUT")
        self._event_objects(event["event_set"],command["freeze_token"])
        profile=self.profiles.get(command["economic_profile_token"])
        need(profile is not None,"LCC_EXPLICIT_QUALIFIED_ECONOMIC_PROFILE_REQUIRED")
        chosen=sorted({line["service_token"] for item in event["event_set"]["events"] for line in item["project_fields"]["services"]})
        source_state={}
        for key in chosen:
            try:
                resolved=self._service(key)
                source_state[key]={"status":"resolved","qualification_refs":copy.deepcopy(resolved["qualification_refs"]),
                    "registered_source_refs":copy.deepcopy(resolved["registered_source_refs"])}
            except (ValueError,KeyError,TypeError,OSError,RuntimeError,ImportError) as error:
                source_state[key]={"status":"unavailable","reason":reason(error)}
        task=self._frozen_task_inputs(selected,inputs)
        task["project_accounting"]=next((copy.deepcopy(data["project_accounting"]) for data,_ in self._project_evidence(cap,selected)
            if data.get("schema_version")=="mas-lcc-frozen-project-accounting-assumption/1.0"),None)
        selected["_lcc_task_inputs"]=task
        binding={"freeze_token":command["freeze_token"],"freeze_ref":copy.deepcopy(selected["command"]["freeze_ref"]),
            "instance_refs":copy.deepcopy(selected["command"]["instance_refs"]),
            "event_revision_token":command["event_revision_token"],"economic_profile_token":command["economic_profile_token"],
            "economic_profile_ref":copy.deepcopy(profile["profile_ref"]),
            "economic_profile_qualification_ref":copy.deepcopy(profile["qualification_ref"]),
            "method_use":copy.deepcopy(self._method_use(cap)),
            "implementation_refs":self._implementation_refs(),
            "service_bindings":{key:copy.deepcopy(self.services[key]) for key in chosen},
            "resolved_source_state":source_state,
            "project_evidence_refs":copy.deepcopy(cap.get("project_evidence_refs",[])),
            "required_categories":copy.deepcopy(task["required_categories"]),"frozen_task_inputs":copy.deepcopy(task)}
        binding["primary_maintenance"]=self._primary_inputs(cap,selected,profile)["binding"]
        if saved_binding is not None:
            need(binding==saved_binding["input_binding"],"LCC_SAVED_DISPATCH_SOURCE_OR_OPERANDS_CHANGED_NO_REEXECUTION")
        return port,cap,selected,inputs,head,profile,binding

    def _project_evidence(self,cap,selected):
        """Only explicitly qualified exact frozen measurements, never an estimate upgrade."""
        result=[]
        for row in cap.get("project_evidence_refs",[]):
            need(type(row) is dict and set(row)=={"data_ref","qualification_ref"},"LCC_PROJECT_EVIDENCE_EXACT_REFS_REQUIRED")
            data=self._bound_data(row["data_ref"]);qualification=self._bound_data(row["qualification_ref"])
            if data.get("freeze_ref")!=selected["command"]["freeze_ref"]:continue
            accounting=data.get("schema_version")=="mas-lcc-frozen-project-accounting-assumption/1.0"
            declared=data.get("evidence_kind")=="declared_assumptions"
            costing=data.get("evidence_kind")=="reviewed_costing_scenario"
            need(data.get("schema_version") in ("mas-lcc-frozen-project-evidence/1.0","mas-lcc-frozen-project-accounting-assumption/1.0")
                 and data.get("instance_refs")==selected["command"]["instance_refs"]
                 and qualification.get("decision")==("accepted_exact_new_context_frozen_project_accounting_assumption" if accounting else
                      "accepted_exact_frozen_project_costing_scenario" if costing else
                     "accepted_exact_frozen_project_declared_assumptions" if declared else "accepted_exact_frozen_project_measurement")
                 and qualification.get("data_sha256")==row["data_ref"]["sha256"]
                 and qualification.get("freeze_ref")==data["freeze_ref"],"LCC_FROZEN_MEASUREMENT_QUALIFICATION_REQUIRED")
            if costing:
                # A selected trial monetary reference is not a native or
                # engineering observation. Match the exact saved event content.
                if selected.get("_lcc_event_set_sha256") is None:continue
                need(data.get("event_set_sha256")==qualification.get("event_set_sha256")==selected["_lcc_event_set_sha256"]
                     and data.get("mode_id")=="material_mode" and data.get("workflow_path")=="path_b"
                     and data.get("scenario_state")=="planned_experimental"
                     and data.get("engineering_suitability")=="unknown_not_certified"
                     and data.get("engineering_load_or_safety_claim") is False,
                     "LCC_EXACT_COSTING_SCENARIO_EVENT_AND_CLAIM_SCOPE_REQUIRED")
                nomination=self._bound_data(data["source_nomination_ref"])
                need(nomination.get("schema_version")=="col-existing-scaffold-trial-cost-scope-interpretation/1.0"
                     and nomination.get("minimum_outstanding_dependency",{}).get("current_three_conditions_declared_satisfied_by_this_receipt") is False
                     and data.get("source_condition_assumptions")==nomination["COL_source_reference_nomination"]["source_conditions_retained"]
                     and type(data.get("authorization_refs")) is list and bool(data["authorization_refs"]),
                     "LCC_RETAINED_TRIAL_SCENARIO_SOURCE_AND_AUTHORIZATION_REQUIRED")
                for ref in data["authorization_refs"]:self._bound_data(ref)
                need(all(proof.get("evidence_basis")=="reviewed_project_evidence" for proof in data.get("condition_bindings",[])),
                     "LCC_COSTING_SCENARIO_MUST_NOT_CLAIM_NATIVE_MEASUREMENT")
            if declared:
                frozen=selected.get("_source_price_frozen_context") or {}
                scope={"project_context_id":frozen.get("context_id"),"freeze_ref":selected["command"]["freeze_ref"],
                    "instance_refs":selected["command"]["instance_refs"]}
                need(type(scope["project_context_id"]) is str
                     and data.get("context_freeze_binding")==qualification.get("context_freeze_binding")==scope,
                     "LCC_DECLARED_ASSUMPTION_CONTEXT_FREEZE_BINDING_REQUIRED")
                need(type(data.get("declaration_refs")) is list and bool(data["declaration_refs"]),
                     "LCC_RETAINED_ASSUMPTION_PROVENANCE_REQUIRED")
                declarations={digest(ref):self._bound_data(ref) for ref in data["declaration_refs"]}
                for proof in data.get("condition_bindings",[]):
                    need(proof.get("evidence_basis")=="explicit_project_declaration"
                         and proof.get("declaration_ref") in data["declaration_refs"]
                         and type(proof.get("declaration_pointer")) is str,
                         "LCC_TYPED_DECLARED_ASSUMPTION_FIELD_REQUIRED")
                    actual=_pointer(declarations[digest(proof["declaration_ref"])],proof["declaration_pointer"])
                    need(actual==proof.get("actual") or actual==proof.get("actual",{}).get("value"),
                         "LCC_DECLARATION_FIELD_VALUE_CHANGED")
                for token,subject in data.get("object_subject_bindings",{}).items():
                    proofs=data.get("subject_field_provenance",{}).get(token,{})
                    for field in set(subject)-set(self.objects.get(token,{}).get("subject",{})):
                        proof=proofs.get(field,{})
                        need(proof.get("evidence_basis")=="explicit_project_declaration"
                             and proof.get("declaration_ref") in data["declaration_refs"]
                             and type(proof.get("declaration_pointer")) is str,
                             "LCC_TYPED_DECLARED_SUBJECT_FIELD_REQUIRED")
                        need(_pointer(declarations[digest(proof["declaration_ref"])],proof["declaration_pointer"])==subject[field],
                             "LCC_DECLARED_SUBJECT_VALUE_CHANGED")
            if accounting:
                frozen=selected.get("_source_price_frozen_context") or {}
                scope={"project_context_id":frozen.get("context_id",selected["state"].prepared["project_context_id"]),
                    "freeze_ref":selected["command"]["freeze_ref"],"instance_refs":selected["command"]["instance_refs"]}
                need(data.get("context_freeze_binding")==qualification.get("context_freeze_binding")==scope
                     and qualification.get("human_policy_ref")==data.get("human_policy_ref"),
                     "LCC_NEW_ACCOUNTING_CONTEXT_FREEZE_BINDING_REQUIRED")
                human=self._bound_data(data["human_policy_ref"])
                need(human.get("schema_version")=="col-direct-human-material-installation-scaffold-demo-accounting-policy/1.0"
                     and human.get("status")=="DIRECT_HUMAN_PROJECT_ACCOUNTING_DECISION_RECORDED_NOT_A_SOURCE_PRICE_REWRITE_OR_FIVE_USE_SIGNATURE"
                     and human.get("policy",{}).get("project_accounting_scaffold_inclusion")=="treated_as_excluded_by_explicit_human_demo_policy",
                     "LCC_EXPLICIT_HUMAN_DEMO_ACCOUNTING_POLICY_REQUIRED")
                data=copy.deepcopy(data)
                data["project_accounting"]={"state":"excluded_by_explicit_human_demo_policy",
                    "policy_ref":_domain_ref(data["human_policy_ref"]),"frozen_input_ref":_frozen_ref(selected["command"]),
                    "context_freeze_binding":scope,"qualification_refs":[_domain_ref(row["data_ref"]),_domain_ref(row["qualification_ref"])],
                    "source_inclusion_facts_changed":False,"maintenance_basis_expanded":False}
            result.append((data,[_domain_ref(row["data_ref"]),_domain_ref(row["qualification_ref"])]))
        runtime=self._runtime_scope_inputs(selected)
        if runtime is not None and runtime.get("project_join") is not None:
            join=runtime["project_join"]
            data=copy.deepcopy(join["project_evidence"])
            refs=[{**copy.deepcopy(runtime["record_ref"]),"bytes":runtime["record_bytes"]}]
            if data.get("project_accounting") is not None:data["project_accounting"]["qualification_refs"]=copy.deepcopy(refs)
            result.append((data,refs))
        need(sum(data.get("schema_version")=="mas-lcc-frozen-project-accounting-assumption/1.0" for data,_ in result)<=1,
             "LCC_AMBIGUOUS_PROJECT_ACCOUNTING_ASSUMPTION")
        return result

    def _frozen_task_inputs(self,selected,inputs):
        from .lcc_frozen_inputs_r1 import assemble_frozen_inputs
        from regional_project_context_r1 import current_scaffold_phase_weeks
        from new_model_eco_execution_r1.inputs import _scaffold_dimensions,document,pin
        state=selected["state"];prepared=state.prepared
        assembly_inputs=inputs
        if inputs.get("schema_version")=="mas-eight-agent-frozen-inputs/1.0":
            frozen_context=inputs.get("project_context") or {}
            need(frozen_context.get("status")=="ready"
                 and frozen_context.get("context_id")==prepared["project_context_id"]
                 and frozen_context.get("context")==prepared["project_context"],
                 "LCC_FROZEN_PROJECT_CONTEXT_CHANGED")
            need(inputs.get("preparation_sha256")==prepared["preparation_sha256"]
                 and inputs.get("snapshot")==prepared["snapshot_identity"]
                 and inputs.get("slots")==prepared["selected_slots"],
                 "LCC_FROZEN_CURRENT_PREPARATION_CHANGED")
            capture_pin=prepared["capture_pin"]
            # Adapt the exact frozen native lexical quantities, without conversion.
            assembly_inputs=copy.deepcopy(inputs)
            for slot in assembly_inputs["slots"]:
                quantity=slot.get("project_quantity") or {}
                slot["effective_parameters"]={key:{"si":{"unit":unit,"lexeme":quantity[field]}}
                    for key,unit,field in (("native_area","m2","area_m2_lexeme"),
                                          ("native_volume","m3","volume_m3_lexeme")) if field in quantity}
        else:
            need(prepared["project_context_id"]==inputs["project_context_id"],"LCC_FROZEN_PROJECT_CONTEXT_CHANGED")
            capture_pin=inputs["snapshot"]["capture_pin"]
        need(prepared["project_context_id"]=="project-context-sha256:"+digest(prepared["project_context"]),
             "LCC_FROZEN_PROJECT_CONTEXT_BYTES_CHANGED")
        context=prepared["project_context"]
        demo=inputs.get("demo_context")
        if type(demo) is dict and demo.get("schema_version")=="mas-project-context-demo-read/2.0":
            revision=demo.get("revision")
            need(demo.get("status") in ("saved","restored") and demo.get("original_store_persisted") is True
                 and demo.get("complete") is True and demo.get("new_cost_execution_eligible") is True
                 and demo.get("fixture_only") is self.service.fixture_only
                 and demo.get("accepted_saved_by_original_owner") is (not self.service.fixture_only)
                 and type(revision) is dict and revision.get("schema_version")=="mas-project-context-demo/2.0",
                 "LCC_ACCEPTED_FROZEN_TWO_PHASE_CONTEXT_REQUIRED")
            context=demo.get("context")
            need(type(context) is dict and revision.get("project_context")==context
                 and demo.get("context_id")=="project-context-demo-sha256:"+digest(context),
                 "LCC_FROZEN_COST_CONTEXT_IDENTITY_CHANGED")
            preimage={key:value for key,value in revision.items()
                if key not in ("project_context_revision_hash","project_context_revision_id")}
            revision_id="project-context:sha256:"+digest(preimage)
            need(demo.get("context_revision_id")==revision.get("project_context_revision_id")==revision_id
                 and revision.get("project_context_revision_hash")==revision_id.split(":")[-1],
                 "LCC_FROZEN_COST_CONTEXT_REVISION_CHANGED")
            store=demo.get("owner_store_identity") or {};scope=store.get("owner_scope") or {}
            project=state._entry.project
            original_store={"project_id":project["project_id"],"owner_scope":project["scope"],
                "project_scope_sha256":hashlib.sha256(state._entry.project_scope_raw).hexdigest(),
                **{key:project["store"][key] for key in ("database_path","device","inode")}}
            need(store==original_store,"LCC_FROZEN_COST_CONTEXT_STORE_CHANGED")
            identity=revision.get("identity") or {};expected=prepared["owner_scope"]
            need(all(scope.get(key)==expected[key] for key in ("mode_id","case_id","mode_session_id","component_id"))
                 and identity.get("mode")==expected["mode_id"] and identity.get("session_id")==expected["mode_session_id"]
                 and identity.get("project_id")==store.get("project_id"),
                 "LCC_FROZEN_COST_CONTEXT_OWNER_SCOPE_CHANGED")
        phase_weeks=current_scaffold_phase_weeks(context)
        capture=state.capture_raw
        need(type(capture) is bytes and pin(capture)==capture_pin,"LCC_FROZEN_CAPTURE_CHANGED")
        try:geometry=_scaffold_dimensions(document(capture))
        except (ValueError,KeyError,TypeError,ArithmeticError):geometry=None
        ft=bound_token("freeze",selected["command"]["freeze_ref"])
        return assemble_frozen_inputs(freeze_ref=selected["command"]["freeze_ref"],frozen_ref=_frozen_ref(selected["command"]),
            inputs=assembly_inputs,objects={key:value for key,value in self.objects.items() if value["freeze_token"]==ft},
            bound_token=bound_token,phase_weeks=phase_weeks,geometry=geometry)

    def prepare_frozen_events(self,*,freeze_token,economic_profile_token):
        """Prepare the existing save-events DTO, without saving or calculating."""
        from .lcc_frozen_inputs_r1 import prepare_events,project_subject_objects
        port=self._port();self.authorize("save_project_events",port.journal)
        self.refresh_registered_services();cap,_=self._refresh_options()
        selected,inputs=self._freeze(freeze_token);self._same_entry(port,selected)
        selected={**selected,"_source_price_frozen_context":inputs.get("demo_context")}
        need(economic_profile_token in self.profiles,"LCC_EXPLICIT_QUALIFIED_ECONOMIC_PROFILE_REQUIRED")
        task=selected.get("_lcc_task_inputs")
        if task is None:task=self._frozen_task_inputs(selected,inputs)
        evidence=self._project_evidence(cap,selected)
        if task.get("project_accounting") is None:
            task=copy.deepcopy(task)
            task["project_accounting"]=next((copy.deepcopy(data["project_accounting"]) for data,_ in evidence
                if data.get("schema_version")=="mas-lcc-frozen-project-accounting-assumption/1.0"),None)
        resolved={}
        for key in self.services:
            try:resolved[key]=self._service(key)
            except (ValueError,KeyError,TypeError,OSError,RuntimeError,ImportError):resolved[key]=None
        material_objects=project_subject_objects({key:value for key,value in self.objects.items()
            if value["freeze_token"]==freeze_token},evidence)
        result=prepare_events(task=task,objects=material_objects,services=resolved,bound_token=bound_token)
        result.update(freeze_token=freeze_token,economic_profile_token=economic_profile_token)
        return result

    def _operands(self,cap,selected,inputs,head,profile):
        from lcc_service_cashflow_r1.contracts import OWNER_CONTEXT,SCHEDULE,validate_record,validate_event_set
        frozen_ref=_frozen_ref(selected["command"]);ft=bound_token("freeze",selected["command"]["freeze_ref"])
        event_ref={"record_id":head["record_id"],"sha256":head["sha256"]}
        owned=copy.deepcopy(head["record"]["payload"]["event_set"])
        relative=profile["profile"].get("time_basis")=="relative_study_years"
        evidence=self._project_evidence(cap,selected)
        task=selected.get("_lcc_task_inputs")
        if task is None:task=self._frozen_task_inputs(selected,inputs)
        if task.get("project_accounting") is None:
            task=copy.deepcopy(task)
            task["project_accounting"]=next((copy.deepcopy(data["project_accounting"]) for data,_ in evidence
                if data.get("schema_version")=="mas-lcc-frozen-project-accounting-assumption/1.0"),None)
        evidence.append((task,[frozen_ref]))
        resolved={};qualifications={};initial_native=None;initial_admission=None
        for event in owned["events"]:
            for line in event["project_fields"]["services"]:
                key=line["service_token"]
                if key in resolved:continue
                try:
                    resolved[key]=self._service(key)
                    if resolved[key].get("initial_installed_facts") is not None:
                        from new_model_eco_execution_r1.inputs import _quantities,document
                        if initial_native is None:
                            initial_admission=self._initial_admission();initial_admission.replay()
                            initial_native=_quantities(document(selected["state"].capture_raw),selected["state"].prepared)
                        resolved[key]["initial_native_applicability"]=self._initial_native_applicability(selected,resolved[key],native_rows=initial_native,admission=initial_admission)
                    qualifications[key]=self._bound_data(self.services[key]["qualified_use_ref"])
                    if relative and resolved[key].get("initial_installed_facts") is None:
                        resolved[key]["relative_price_basis"]=copy.deepcopy(qualifications[key].get("relative_price_basis"))
                    if task.get("project_accounting") is not None:
                        resolved[key]["project_accounting"]=copy.deepcopy(task["project_accounting"])
                except (ValueError,OSError,RuntimeError,KeyError,TypeError):
                    # The kernel records this line as unavailable. A missing
                    # package/use does not become a zero or borrow an old use.
                    resolved[key]=None
        schedule_events=[]
        for row in self.schedule_options.values():
            if row["freeze_token"]!=ft:continue
            event_id=row["event"].get("event_id")
            if not event_id:continue
            previous=next((item for item in schedule_events if item["event_id"]==event_id),None)
            if previous is not None:
                need(previous["event_year"]==str(row["event"]["year"]),"LCC_ORIGINAL_SCHEDULE_EVENT_ID_CONFLICT")
                previous["object_tokens"]=sorted(set(previous["object_tokens"]+row["objects"]))
            else:schedule_events.append({"event_id":event_id,"event_year":str(row["event"]["year"]),
                "object_tokens":list(row["objects"]),"removed_batches":{},"installed_batches":{}})
        terminal={}
        for data,refs in evidence:
            for event in schedule_events:
                batches=data.get("schedule_batches",{}).get(event["event_id"],{})
                for kind in ("removed_batches","installed_batches"):
                    for key,value in batches.get(kind,{}).items():
                        need(key in event["object_tokens"],"LCC_SCHEDULE_BATCH_OUTSIDE_FROZEN_OBJECT")
                        need(key not in event[kind] or event[kind][key]==value,"LCC_CONFLICTING_ORIGINAL_BATCH_EVIDENCE")
                        event[kind][key]=value
            for key,value in data.get("terminal_batches",{}).items():
                need(key in self.objects and self.objects[key]["freeze_token"]==ft,"LCC_TERMINAL_BATCH_OUTSIDE_FREEZE")
                need(key not in terminal or terminal[key]==value,"LCC_CONFLICTING_TERMINAL_BATCH_EVIDENCE")
                terminal[key]=value
        schedule={"schema_version":SCHEDULE,"mode_id":"material_mode","study_period_years":50,
            "schedule_ref":{"record_id":"original-shared-replacement-schedule","sha256":digest(inputs["shared_replacement_schedule"])},
            "frozen_input_ref":frozen_ref,"events":schedule_events,"terminal_batches":terminal}
        context={"schema_version":OWNER_CONTEXT,"mode_id":"material_mode","workflow_path":"path_b",
            "assessment_id":"original-lcc-assessment:"+digest({"freeze_ref":selected["command"]["freeze_ref"],
                "event_revision_token":head["record"]["payload"]["event_revision_token"],"profile_ref":profile["profile_ref"]}),
            "frozen_input_ref":frozen_ref,"object_bindings":{key:copy.deepcopy(value["subject"])
                for key,value in self.objects.items() if value["freeze_token"]==ft},
            "required_categories":copy.deepcopy(task["required_categories"]),"fixture_only":self.service.fixture_only}
        for data,refs in evidence:
            for key,subject in data.get("object_subject_bindings",{}).items():
                original=context["object_bindings"].get(key)
                need(original is not None and subject.get("object_id")==original["object_id"]
                     and subject.get("mode_id")==original["mode_id"] and subject.get("grain")==original["grain"],
                     "LCC_QUALIFIED_SUBJECT_EVIDENCE_OUTSIDE_ORIGINAL_FROZEN_IDENTITY")
                for name,value in original.items():need(name not in subject or subject[name]==value,"LCC_PROJECT_EVIDENCE_CANNOT_REBIND_FROZEN_SUBJECT")
                context["object_bindings"][key]={**original,**copy.deepcopy(subject)}
        for event in owned["events"]:
            fields=event["project_fields"];year=None;schedule_id=None
            if fields["kind"]=="initial_installation":year="0"
            elif fields["kind"]=="terminal":year="50"
            elif fields["kind"]=="replacement":
                row=self.schedule_options.get(fields.get("schedule_event_token"))
                if row is not None and row["freeze_token"]==ft:
                    year=str(row["event"]["year"]);schedule_id=row["event"].get("event_id")
            elif relative:
                from standard_sensitivity_r1.relative import maintenance_year
                year=maintenance_year(fields["study_year"])
            else:
                # A maintenance calendar date alone does not establish the
                # assessment's start year. It needs an owned project binding.
                years=[data.get("occurrence_years",{}).get(fields["occurrence_date"]) for data,_ in evidence]
                years=[value for value in years if value is not None]
                if years:
                    need(all(value==years[0] for value in years),"LCC_CONFLICTING_MAINTENANCE_EVENT_YEAR")
                    year=years[0]
            if year is None:continue
            binding={"physical_event_id":"original-project-lcc-event:"+digest({"freeze_ref":selected["command"]["freeze_ref"],"event_id":event["event_id"]}),
                "event_year":year,"frozen_input_ref":frozen_ref,"source_refs":[frozen_ref,event_ref],
                "quantity_bindings":{},"coverage_bindings":{}}
            if schedule_id is not None:binding["shared_schedule_event_id"]=schedule_id
            if fields["kind"]=="terminal":binding["terminal_batch_bindings"]={key:terminal[key] for key in fields["object_tokens"] if key in terminal}
            for line in fields["services"]:
                service=resolved.get(line["service_token"])
                if service is None:continue
                use=service["service_use"];qual=qualifications[line["service_token"]]
                from .lcc_frozen_inputs_r1 import native_line_binding,derive_service_scope
                grouped=any(row.get("grain")=="service" and row.get("permanent_ids")
                    for row in use["subject_conditions"])
                if grouped or line.get("service_scope_token") is not None:
                    scope=derive_service_scope(task=task,objects={key:value for key,value in self.objects.items()
                        if value["freeze_token"]==ft},service=service,event_kind=fields["kind"],
                        event_id=event["event_id"],bound_token=bound_token)
                    need(scope is not None and line.get("service_scope_token") in (None,scope["service_scope_token"])
                         and set(scope["object_tokens"])==set(line["object_tokens"]),
                         "LCC_EXACT_DERIVED_SERVICE_SCOPE_REQUIRED")
                    line["service_scope_token"]=scope["service_scope_token"]
                    binding.setdefault("service_scope_bindings",{})[line["line_id"]]=scope
                native=native_line_binding(task,line=line,service=service,qualification=qual,
                    event_kind=fields["kind"],event_ref=event_ref,scaffolding=fields.get("scaffolding"))
                if native is not None:
                    if line["quantity"] is None:line["quantity"]=copy.deepcopy(native["quantity"])
                    binding["quantity_bindings"][line["line_id"]]=native["measurement"]
                    if native["coverage"]:binding["coverage_bindings"][line["line_id"]]=native["coverage"]
                conditions={}
                for condition in use.get("required_conditions",[]):
                    key=condition["condition_id"]
                    condition_conflict=False
                    actual=fields.get("condition_inputs",{}).get(line["line_id"],{}).get(key)
                    value={"state":"unknown","actual":None,"evidence_basis":None,"source_refs":[],
                        "reason":"LCC_REQUIRED_PROJECT_CONDITION_NOT_EVIDENCED"}
                    from .lcc_frozen_inputs_r1 import native_project_condition
                    measured=native_project_condition(task=task,objects=self.objects,line=line,use=use,condition=condition)
                    if measured is not None:value=measured
                    if (type(actual) is dict and actual.get("value") is not None
                            and "explicit_project_declaration" in condition["allowed_evidence_bases"]):
                        declared={"state":"known","actual":{name:copy.deepcopy(actual[name]) for name in ("value","unit")},
                            "evidence_basis":"explicit_project_declaration","source_refs":[event_ref]}
                        if measured is not None and measured["actual"]!=declared["actual"]:condition_conflict=True
                        else:value=declared
                    for data,refs in evidence:
                        for proof in data.get("condition_bindings",[]):
                            if (proof.get("use_id")==use["use_id"] and proof.get("use_version")==use["use_version"]
                                    and proof.get("event_id")==event["event_id"]
                                    and proof.get("condition_id")==key and set(proof.get("object_tokens",[]))==set(line["object_tokens"])):
                                basis=proof.get("evidence_basis")
                                actual=proof.get("actual")
                                if (basis not in (("reviewed_project_evidence",) if data.get("evidence_kind")=="reviewed_costing_scenario" else
                                              ("explicit_project_declaration",) if data.get("evidence_kind")=="declared_assumptions"
                                              else ("frozen_native_measurement","reviewed_project_evidence","explicit_project_declaration")
                                              if data.get("evidence_kind")=="original_owner_project_join"
                                              else ("frozen_native_measurement","reviewed_project_evidence"))
                                        or basis not in condition["allowed_evidence_bases"]
                                        or type(actual) is not dict or set(actual)!={"value","unit"}
                                        or type(actual["value"]) not in (str,bool)
                                        or actual["unit"] is not None and type(actual["unit"]) is not str):continue
                                native={"state":"known","actual":copy.deepcopy(proof["actual"]),"evidence_basis":basis,"source_refs":refs}
                                if data.get("evidence_kind")=="reviewed_costing_scenario":
                                    native["reason"]="PLANNED_EXPERIMENTAL_MONETARY_SCENARIO_ENGINEERING_SUITABILITY_UNKNOWN"
                                if value["state"]=="known" and value["actual"]!=native["actual"]:condition_conflict=True
                                value=native
                    if condition_conflict:
                        value={"state":"unknown","actual":None,"evidence_basis":None,"source_refs":[],
                            "reason":"LCC_USER_DECLARATION_AND_PROJECT_CONDITION_EVIDENCE_CONFLICT"}
                    conditions[key]=value
                if "required_conditions" in use:
                    binding.setdefault("condition_bindings",{})[line["line_id"]]={"use_id":use["use_id"],"use_version":use["use_version"],"conditions":conditions}
                quantity=line["quantity"]
                route=qual.get("project_input_binding",{})
                if (native is None and quantity is not None and route.get("quantity_policy")=="explicit_project_quantity"
                        and route.get("measurement_basis")=="explicit_project_approximation"
                        and "explicit_project_approximation" in use["allowed_quantity_bases"]):
                    binding["quantity_bindings"][line["line_id"]]={**copy.deepcopy(quantity),
                        "measurement_basis":"explicit_project_approximation","measurement_rule_ref":copy.deepcopy(use["measurement_rule_ref"]),
                        "source_refs":[event_ref,*service["qualification_refs"]]}
                    if route.get("whole_selected_objects") is True:
                        rows=[]
                        for scope in route.get("atomic_work_scopes",[]):
                            need(type(scope.get("scope_id")) is str and bool(scope["scope_id"])
                                 and type(scope.get("operations")) is list,"LCC_QUALIFIED_ATOMIC_WORK_SCOPE_REQUIRED")
                            operations=sorted(set(scope["operations"])&set(line["operations"]))
                            if operations:
                                rows.extend({"object_token":key,"scope_id":scope["scope_id"],"operations":operations,"fraction":"1"}
                                    for key in line["object_tokens"])
                        if rows:binding["coverage_bindings"][line["line_id"]]=rows
                quantity_conflict=False
                for data,refs in evidence:
                    for measured in data.get("measurements",[]):
                        if (measured.get("service_use_id")!=use["use_id"] or
                                measured.get("service_use_version")!=use["use_version"] or
                                measured.get("measurement_rule_ref")!=use["measurement_rule_ref"] or
                                measured.get("event_id")!=event["event_id"] or
                                set(measured.get("object_tokens",[]))!=set(line["object_tokens"])):continue
                        if (measured.get("measurement_basis") not in ("source_native_measured","source_native_converted","explicit_project_approximation")
                                or measured["measurement_basis"] not in use["allowed_quantity_bases"]):continue
                        if quantity is None and type(measured.get("quantity")) is dict:
                            quantity=line["quantity"]=copy.deepcopy(measured["quantity"])
                        if quantity is None or measured.get("quantity")!=quantity:
                            quantity_conflict=True;continue
                        measurement={**copy.deepcopy(quantity),"measurement_basis":measured["measurement_basis"],
                            "measurement_rule_ref":copy.deepcopy(measured["measurement_rule_ref"]),"source_refs":refs}
                        if measured.get("conversion") is not None:measurement["conversion"]=copy.deepcopy(measured["conversion"])
                        existing=binding["quantity_bindings"].get(line["line_id"])
                        if (existing is not None and existing.get("measurement_basis")!="explicit_project_approximation"
                                and existing!=measurement):quantity_conflict=True
                        binding["quantity_bindings"][line["line_id"]]=measurement
                        if measured.get("coverage") is not None:binding["coverage_bindings"][line["line_id"]]=copy.deepcopy(measured["coverage"])
                    for timing in data.get("cashflow_time_bindings",[]):
                        if timing.get("payment_date")==line.get("payment_date",fields["payment_date"]) and timing.get("price_fact_sha256")==self.services[line["service_token"]]["price_record"]["member_sha256"]:
                            binding.setdefault("cashflow_time_bindings",{})[line["line_id"]]={
                                "tau_years":timing["tau_years"],"t_years":timing["t_years"],"source_refs":refs}
                if quantity_conflict:
                    binding["quantity_bindings"].pop(line["line_id"],None)
                    binding["coverage_bindings"].pop(line["line_id"],None)
            scaffold=fields.get("scaffolding")
            if type(scaffold) is dict:
                if (task["geometry"] is not None and all(key in scaffold for key in
                        ("setup_token","work_zone","system_token","load_class","coverage_geometry_token"))
                        and ("width_m" in scaffold or "width_class_literal" in scaffold)):
                    need(scaffold["coverage_geometry_token"]=="frozen-facade:"+digest(task["geometry"]),
                         "LCC_SCAFFOLD_FROZEN_GEOMETRY_CHANGED")
                    binding["scaffold_evidence"]={**{key:copy.deepcopy(scaffold[key]) for key in
                        ("setup_token","work_zone","system_token","load_class","width_m","width_class_literal","coverage_geometry_token") if key in scaffold},
                        "source_refs":[frozen_ref,event_ref]}
                for data,refs in evidence:
                    for measured in data.get("scaffold_evidence",[]):
                        if (measured.get("coverage_geometry_token")==scaffold.get("coverage_geometry_token")
                                and measured.get("work_zone")==scaffold.get("work_zone")
                                and measured.get("system_token")==scaffold.get("system_token")
                                and set(measured.get("served_object_tokens",[]))==set(fields["object_tokens"])):
                            proof={key:copy.deepcopy(scaffold[key]) for key in ("setup_token","work_zone","system_token","load_class","width_m","width_class_literal","coverage_geometry_token") if key in scaffold}
                            proof["source_refs"]=refs
                            for key in ("allocation_partition","weight_basis_refs","access_not_required_refs"):
                                if key in measured:proof[key]=copy.deepcopy(measured[key])
                            need(all(measured.get(key,scaffold.get(key))==scaffold.get(key) for key in
                                ("setup_token","work_zone","system_token","load_class","width_m","width_class_literal","coverage_geometry_token")),
                                "LCC_CONFLICTING_SCAFFOLD_EVENT_EVIDENCE")
                            previous=binding.get("scaffold_evidence")
                            need(previous is None or {key:value for key,value in previous.items() if key!="source_refs"}==
                                 {key:value for key,value in proof.items() if key!="source_refs"},"LCC_CONFLICTING_SCAFFOLD_EVENT_EVIDENCE")
                            proof["source_refs"]=copy.deepcopy((previous or {}).get("source_refs",[]))
                            for value in refs:
                                if value not in proof["source_refs"]:proof["source_refs"].append(copy.deepcopy(value))
                            binding["scaffold_evidence"]=proof
            event["owner_binding"]=binding
        validate_record(context,OWNER_CONTEXT);validate_record(schedule,SCHEDULE);validate_event_set(owned)
        return {"owner_context":context,"economic_profile":copy.deepcopy(profile["profile"]),"event_set":owned,
            "resolved_services":resolved,"shared_schedule":schedule}

    def calculate(self,command,*,saved_binding=None):
        command=parse_command(command,"calculate")
        if command["schema_version"]==STANDARD_EXECUTE:
            return self._calculate_standard(command)
        port=self._port()
        self.authorize("execute_lcc",port.journal)
        self._retain_operation(command,port)
        replay=port.read_operation(command["request_id"],command=command)
        if replay is not None:return self._remember_saved(command,replay)
        intent=port.read_operation(command["request_id"],command=command,intent=True)
        if intent is not None or command["request_id"] in self.pending:
            return disposition(command,status="unknown",code="LCC_ORIGINAL_EXECUTION_INTENT_EXISTS_RECOVER_DO_NOT_RECOMPUTE")
        port,cap,selected,inputs,head,profile,binding=self._selection(command,saved_binding=saved_binding)
        original_request=port.unsettled_for_binding(binding)
        if original_request is not None:
            return disposition(command,status="unknown",code="LCC_MATCHING_ORIGINAL_OPERATION_UNSETTLED_RECOVER_ORIGINAL",
                original_request_id=original_request,recovery_request_id=original_request)
        operands=self._operands(cap,selected,inputs,head,profile)
        primary=self._primary_inputs(cap,selected,profile)
        self._validate_regional_operands(operands,primary)
        source_requests=[evidence_request("LCC.service_use",state["reason"],service_token=token)
            for token,state in binding["resolved_source_state"].items() if state["status"]=="unavailable"
            and any(line["service_token"]==token and line["purpose"]=="main_lcc"
                for event in head["record"]["payload"]["event_set"]["events"] for line in event["project_fields"]["services"])]
        reusable=next((value for value in self.results.values() if value["record"]["input_binding"]==binding),None)
        self.pending[command["request_id"]]={"command":copy.deepcopy(command),"action":"calculate","input_binding":binding}
        try:
            claimed=self.service.shared_broker.writer_call(port.persist,command=command,record_type="intent",
                input_binding=binding,payload={"status":"original_owner_execution_intent","input_sha256":digest(operands)})
            if claimed.get("idempotent_replay"):
                return disposition(command,status="unknown",code="LCC_ORIGINAL_EXECUTION_INTENT_EXISTS_RECOVER_DO_NOT_RECOMPUTE")
            if reusable is None:
                try:
                    result=self._evaluate_primary(operands,primary)
                    payload={"freeze_token":command["freeze_token"],"event_revision_token":command["event_revision_token"],
                        "economic_profile_token":command["economic_profile_token"],"result":result,"source_resolution_requests":source_requests}
                    record_type="result"
                except (ValueError,KeyError,TypeError,ArithmeticError) as error:
                    payload={"freeze_token":command["freeze_token"],"event_revision_token":command["event_revision_token"],
                        "economic_profile_token":command["economic_profile_token"],"reason":reason(error)}
                    record_type="failure"
            else:payload=copy.deepcopy(reusable["record"]["payload"]);record_type="result"
            saved=self.service.shared_broker.writer_call(port.persist,command=command,record_type=record_type,
                input_binding=binding,payload=payload)
            return self._remember_saved(command,saved)
        except (ValueError,OSError,RuntimeError) as error:
            value=disposition(command,status="unknown",code=reason(error),no_operation=False)
            self.operations[command["request_id"]]=value;return value

    @staticmethod
    def _missing(result):
        summary=result["cost_summary"]
        missing=list(summary["total"].get("missing_inputs",[]))
        for flow in result.get("cashflows",[]):
            if flow.get("purpose")=="main_lcc":missing.extend(flow.get("missing_inputs",[]))
        qualified=result_qualification(result)
        if not qualified["eligible_for_scoped_lcc"]:missing.append(qualified["reason"])
        return [evidence_request("LCC.cost_inputs",value) for value in sorted(set(missing))]

    def _result_view(self,saved):
        record=saved["record"];payload=record["payload"];result=payload["result"];binding=record["input_binding"]
        return {"schema_version":"mas-lcc-owning-result-view/1.0","method_id":result.get("method_id",METHOD),
            "freeze_ref":copy.deepcopy(binding["freeze_ref"]),"instance_refs":copy.deepcopy(binding["instance_refs"]),
            "frozen_input_ref":copy.deepcopy(result["frozen_input_ref"]),
            "freeze_token":payload["freeze_token"],"event_revision_token":payload["event_revision_token"],
            "economic_profile_token":payload["economic_profile_token"],"result_id":saved["record_id"],"result_sha256":saved["sha256"],
            "kernel_result_ref":{"result_id":result["result_id"],"sha256":result["result_sha256"]},
            "implementation_refs":copy.deepcopy(binding.get("implementation_refs")),
            "monetary_scope":copy.deepcopy(result.get("monetary_scope")),
            "arithmetic_recipe":copy.deepcopy(result.get("arithmetic_recipe")),
            "original_store_persisted":True,"cost_summary":copy.deepcopy(result["cost_summary"]),
            "cashflows":copy.deepcopy(result.get("cashflows",[])),
            "economic_profile":copy.deepcopy(result["economic_profile"]),"sensitivity_summary":copy.deepcopy(result["sensitivity_summary"]),
            "primary_maintenance":copy.deepcopy(result.get("primary_maintenance")),
            "regionalization":result_region_view(result),"final_lcc_qualification":result_qualification(result),
            "standard_sensitivity":copy.deepcopy(payload.get("standard_sensitivity")),
            "missing_requirements":[*self._missing(result),*copy.deepcopy(payload.get("source_resolution_requests",[]))],"fixture_only":self.service.fixture_only}

    def _agent_outcome(self,value,*,saved_binding=None):
        result_id=value.get("result_id");saved=self.results.get(result_id)
        persisted=value.get("original_store_persisted") is True
        refs=[];missing=[];complete=False;budget_eligible=False
        if saved is not None and persisted:
            view=self._result_view(saved)
            refs=[{"kind":"original_owner_lcc_service_cashflow","mode_id":"material_mode","role_id":"economic_assessment",
                "result_id":result_id,"sha256":saved["sha256"],"payload_sha256":digest(view),"payload":view}]
            missing=view["missing_requirements"]
            complete=not missing and view["final_lcc_qualification"]["eligible_for_scoped_lcc"] is True
            budget_eligible=view["final_lcc_qualification"]["eligible_for_budget_and_objective"] is True
        elif persisted:missing=[evidence_request("LCC.event_set",value.get("reason") or "LCC_ORIGINAL_OWNER_REJECTED_CONFLICTING_EVENT_INPUT")]
        settled=persisted and value["status"] in ("completed","rejected")
        return {"result_status":"available" if complete else "partial" if refs else "unavailable",
            "result_refs":refs,"accepted_result_refs":copy.deepcopy(refs if complete else []),"whole_result_refs":[],
            "missing_fields":missing,"operation_outcome":"settled" if settled else "unknown",
            "owner_receipt":copy.deepcopy(value),"saved_native_binding":copy.deepcopy(saved_binding),
            "persistence":{"status":"confirmed_original_store_readback" if persisted else "unconfirmed","Store_written":persisted,
                "original_store_persisted":persisted,"result_id":result_id,"result_sha256":value.get("result_sha256")},
            "eligibility":{"status":"eligible" if complete else "unknown","scopes":[{"scope_name":"new_Path_B_service_cashflow_method",
                "status":"eligible" if complete else "unknown","method_id":METHOD,"complete_main_lcc":complete,
                "eligible_for_budget_and_objective":budget_eligible}]},
            "side_effects":{"original_Owner_called":True,"Store_written":persisted,"ENV_called":False,"LLM_calls":0},
            "reason":value.get("reason") or ("LCC_TYPED_INPUT_REQUESTS_REMAIN" if missing else None)}

    def observe_agent(self,command,base):
        """Original Path B role observation; a read never executes the kernel."""
        ft=bound_token("freeze",command["freeze_ref"]);missing=[];binding=None
        try:
            port=self._port();self._ensure_restored(port);self._refresh_options()
            need(command["workflow_path"]=="path_b" and command["mode_id"]=="material_mode","LCC_NEW_METHOD_IS_PATH_B_ONLY")
            event=self.events.get(ft)
            need(event is not None,"LCC_EXPLICIT_PROJECT_EVENT_INPUT_REQUIRED")
            payload=event["record"]["payload"];profile=payload.get("economic_profile_token")
            need(profile is not None,"LCC_EXPLICIT_ECONOMIC_PROFILE_SELECTION_REQUIRED")
            selected={"schema_version":EXECUTE,"request_id":"lcc-observation","freeze_token":ft,
                "event_revision_token":payload["event_revision_token"],"economic_profile_token":profile}
            _,_,frozen,_,_,_,binding=self._selection(selected)
            need(frozen["command"]["freeze_ref"]==command["freeze_ref"] and frozen["command"]["instance_refs"]==command["instance_refs"],
                 "LCC_AGENT_FROZEN_IDENTITY_MISMATCH")
        except (ValueError,KeyError,TypeError,OSError,RuntimeError,ImportError) as error:
            missing=[evidence_request("LCC.project_events_and_profile",reason(error))]
        item={"inputs":{"instance_refs":copy.deepcopy(command["instance_refs"]),"lcc_selection":copy.deepcopy(binding),
                "method_id":METHOD,"Path_A_initial_cost_unchanged":True},
            "input_refs":([] if binding is None else [{"kind":"original_saved_LCC_input_binding","sha256":digest(binding),"payload":copy.deepcopy(binding)}]),
            "result_refs":[],"accepted_result_refs":[],"whole_result_refs":[],"result_status":"unavailable",
            "missing_fields":missing,"required":True,"tool_inputs_ready":binding is not None,
            "fingerprint_dependencies":{},"eligibility":{"status":"unknown","scopes":[]}}
        if binding is not None:
            value=next((saved for saved in self.results.values() if saved["record"]["input_binding"]==binding),None)
            if value is not None:
                view=self._result_view(value);result=value["record"]["payload"]["result"]
                operation=disposition({"freeze_token":ft},status="completed",persisted=True,
                    result_id=value["record_id"],result_sha256=value["sha256"])
                item.update(self._agent_outcome(operation))
                # A read has not issued another write or calculation.
                item["side_effects"]={"read_only":True,"original_Owner_called":False,"Store_written":False,"ENV_called":False,"LLM_calls":0}
        return item

    def bind_agent(self,command,dispatch):
        selected=dispatch["inputs"].get("lcc_selection")
        need(type(selected) is dict,"LCC_AGENT_EVENT_AND_PROFILE_SELECTION_REQUIRED")
        original={"schema_version":EXECUTE,"request_id":request_id(dispatch["operation_id"]),
            **{key:selected[key] for key in ("freeze_token","event_revision_token","economic_profile_token")}}
        _,_,frozen,_,event,_,binding=self._selection(original)
        need(selected==binding and frozen["command"]["freeze_ref"]==command["freeze_ref"]
             and frozen["command"]["instance_refs"]==command["instance_refs"],"LCC_AGENT_OBSERVATION_CHANGED_BEFORE_ORIGINAL_INTENT")
        return {"schema_version":"mas-lcc-original-path-b-dispatch-binding/1.0","command":original,
            "agent_command":copy.deepcopy(command),"input_binding":binding,
            "event_record_ref":{"record_id":event["record_id"],"sha256":event["sha256"]}}

    @staticmethod
    def _saved_agent(saved,command,operation_id):
        need(type(saved) is dict and set(saved)=={"schema_version","command","agent_command","input_binding","event_record_ref"}
             and saved["schema_version"]=="mas-lcc-original-path-b-dispatch-binding/1.0"
             and saved["agent_command"]==command and saved["command"]["request_id"]==operation_id,
             "LCC_ORIGINAL_SAVED_AGENT_DISPATCH_BINDING_REQUIRED")
        original=parse_command(saved["command"],"calculate")
        need(original["freeze_token"]==bound_token("freeze",command["freeze_ref"])
             and saved["input_binding"]["freeze_ref"]==command["freeze_ref"]
             and saved["input_binding"]["instance_refs"]==command["instance_refs"],"LCC_SAVED_AGENT_DISPATCH_CROSS_FREEZE_REFUSED")
        return original

    def invoke_agent(self,saved,command,operation_id):
        original=self._saved_agent(saved,command,operation_id)
        value=self.calculate(original,saved_binding=saved)
        return self._agent_outcome(value,saved_binding=saved)

    def recover_agent(self,saved,command,operation_id):
        original=self._saved_agent(saved,command,operation_id)
        # Restart may not yet have selected this old wall in the UI. Borrow its
        # existing original entry and qualification, without making it current.
        wall=command['instance_refs'][0]['instance_id']
        state=self.service.original._wall_owner._walls.get(wall)
        need(state is not None,'LCC_ORIGINAL_OPERATION_INSTANCE_NOT_RESTORED')
        port=self._port_for_restored_entry(state._entry)
        retained=self.operation_ports.get(operation_id)
        need(retained is None or retained[0].journal.entry is state._entry,
             'LCC_ORIGINAL_OPERATION_INSTANCE_CONFLICT')
        if retained is None:self._retain_operation(original,port)
        with self._recovery_scope(operation_id,original_command=original,input_binding=saved["input_binding"]) as port:
            value=self._recover_on_port(operation_id,port)
            outcome=self._agent_outcome(value,saved_binding=saved)
        return {"status":"completed" if outcome["operation_outcome"]=="settled" else "unknown",
            "operation_id":operation_id,"operation_outcome":outcome["operation_outcome"],"result":outcome,
            "recovery_method":"permitted_original_owner_exact_LCC_operation_read"}

    def save_events(self,command):
        command=parse_command(command,"events");port=self._port()
        self.authorize("save_project_events",port.journal)
        self._retain_operation(command,port)
        replay=port.read_operation(command["request_id"],command=command)
        if replay is not None:return self._remember_saved(command,replay)
        from .lcc_contracts_r1 import SAVE
        need(command["schema_version"]==SAVE,"LCC_LEGACY_CALENDAR_EVENTS_RETAINED_READ_ONLY_USE_RELATIVE_SUCCESSOR")
        self._ensure_restored(port);self.refresh_registered_services();cap,_=self._refresh_options();selected,inputs=self._freeze(command["freeze_token"])
        self._same_entry(port,selected)
        self._event_objects(command["event_set"],command["freeze_token"])
        profile=command["economic_profile_token"]
        need(profile is None or profile in self.profiles,"LCC_SELECTED_PROFILE_IS_NOT_ROOT_QUALIFIED")
        event_set=copy.deepcopy(command["event_set"])
        runtime=self._runtime_inputs_for_save(port,selected,event_set,cap,inputs=inputs,profile_token=profile)
        revision=bound_token("revision",{"freeze_ref":selected["command"]["freeze_ref"],"event_set":event_set,
            **({"runtime_inputs":runtime} if runtime is not None else {})})
        old=self.events.get(command["freeze_token"])
        payload=(copy.deepcopy(old["record"]["payload"]) if old is not None and old["record"]["payload"]["event_revision_token"]==revision
            and old["record"]["payload"].get("economic_profile_token")==profile else
            {"freeze_token":command["freeze_token"],"event_revision_token":revision,"event_set":copy.deepcopy(event_set),
             "economic_profile_token":profile,"previous_event_revision_token":command["expected_revision_token"]})
        self.pending[command["request_id"]]={"command":copy.deepcopy(command),"action":"events","attempted":False}
        try:
            self.pending[command["request_id"]]["attempted"]=True
            saved=self.service.shared_broker.writer_call(port.persist,command=command,record_type="events",
                input_binding={"freeze_token":command["freeze_token"],"freeze_ref":selected["command"]["freeze_ref"],
                    **({"runtime_inputs":runtime} if runtime is not None else {})},
                payload=payload,expected_revision=command["expected_revision_token"])
            return self._remember_saved(command,saved)
        except (ValueError,OSError,RuntimeError) as error:
            value=disposition(command,status="unknown",code=reason(error),no_operation=False)
            self.operations[command["request_id"]]=value;return value

    def _remember_saved(self,command,saved):
        record=saved["record"];payload=record["payload"]
        if record["record_type"]=="events":self.events[payload["freeze_token"]]=copy.deepcopy(saved)
        elif record["record_type"]=="result":self.results[saved["record_id"]]=copy.deepcopy(saved)
        self.pending.pop(command["request_id"],None)
        value=disposition(command,status="saved" if record["record_type"]=="events" else "rejected" if record["record_type"]=="failure" else "completed",persisted=True,
            original_command_sha256=digest(command),
            code=payload.get("reason"),
            event_revision_token=payload.get("event_revision_token"),economic_profile_token=payload.get("economic_profile_token"),
            record_id=saved["record_id"],record_sha256=saved["sha256"],idempotent_replay=saved.get("idempotent_replay",False))
        if record["record_type"]=="result":
            value.update(result_id=saved["record_id"],result_sha256=saved["sha256"],
                cost_summary=copy.deepcopy(payload["result"]["cost_summary"]),economic_profile=copy.deepcopy(payload["result"]["economic_profile"]),
                sensitivity_summary=copy.deepcopy(payload["result"]["sensitivity_summary"]),
                missing_requirements=[*self._missing(payload["result"]),*copy.deepcopy(payload.get("source_resolution_requests",[]))])
            value["primary_maintenance"]=copy.deepcopy(payload["result"].get("primary_maintenance"))
            value["regionalization"]=result_region_view(payload["result"])
            value["final_lcc_qualification"]=result_qualification(payload["result"])
            value["standard_sensitivity"]=copy.deepcopy(payload.get("standard_sensitivity"))
            value["freeze_token"]=payload["freeze_token"]
        self.operations[command["request_id"]]=value
        self.publish();return copy.deepcopy(value)

    def recover(self,command):
        command=parse_command(command,"recover")
        with self._recovery_scope(command["request_id"]) as port:
            value=self._recover_on_port(command["request_id"],port)
        self.publish()
        return value

    def _recover_on_port(self,request,port):
        saved=port.read_operation(request) if port is not None else None
        if saved is not None:return self._remember_saved(saved["original_command"],saved)
        pending=self.pending.get(request) if port is not None else None
        prior=self.operations.get(request,{}) if port is not None else {}
        value=disposition({"request_id":request,"freeze_token":(pending or {}).get("command",{}).get("freeze_token") or prior.get("freeze_token")},
            status="unknown",code="LCC_ORIGINAL_OPERATION_NOT_CONFIRMED_DO_NOT_RECOMPUTE",no_operation=False)
        original=(pending or {}).get("command",{})
        if original.get("schema_version")==STANDARD_EXECUTE:
            value.update(freeze_token=pending["input_binding"].get("freeze_token"),
                standard_sensitivity=self._standard_identity(original))
        return value

    def restore(self):
        try:
            port=self._port()
            if self.active_scope in getattr(self,"restored_scopes",set()):return
            self.events.clear();self.results.clear()
            for value in port.records("events"):
                payload=value["record"]["payload"];ft=payload["freeze_token"]
                previous=self.events.get(ft)
                need(payload.get("previous_event_revision_token")==(
                    previous["record"]["payload"]["event_revision_token"] if previous else None),"LCC_EVENT_HISTORY_CHAIN_CHANGED")
                self.events[ft]=value
            for value in port.records("result"):self.results[value["record_id"]]=value
            self._restore_standard_operations(port)
            self.restored_scopes=getattr(self,"restored_scopes",set())|{self.active_scope}
            self.refresh_registered_services()
        except (ValueError,OSError,RuntimeError) as error:
            self.restore_reason=reason(error)
        self.publish()

    def publish(self):
        requirements=[];freezes=[];cap={};implementation=None
        try:
            cap,freezes=self._refresh_options()
            implementation=self._implementation_refs()
        except (ValueError,OSError,RuntimeError,ImportError,KeyError,TypeError) as error:requirements=[reason(error)]
        services=[]
        for token,row in self.services.items():
            # Labels and advertised units are current Root metadata. They do
            # not qualify a record; execution resolves and verifies both bytes.
            verified=self.resolved_service_cache.get((self.active_scope,digest(row)))
            use=verified["service_use"] if verified else {};fact=verified["price_fact"] if verified else {}
            services.append({"token":token,"label":row.get("label") or "Service record",
                "native_unit":fact.get("native_unit"),"quantity_unit":fact.get("quantity_unit"),
                "operations":copy.deepcopy(use.get("operations",[])),"permitted_uses":copy.deepcopy(use.get("allowed_purposes",[])),
                "required_conditions":[{**copy.deepcopy(condition),"label":condition.get("label") or condition["condition_id"]}
                    for condition in use.get("required_conditions",[])],
                "billing_quantity_role":row.get("billing_quantity_role"),"qualification_status":("qualified_existing_initial_purpose" if verified.get("initial_installed_facts") is not None else "qualified_exact_registered_use") if verified else "unavailable",
                "quantity_basis":row.get("quantity_basis"),"project_scope_declaration":row.get("project_scope_declaration"),
                "selectable":verified is not None,"missing_requirements":[] if verified else [self.service_unavailable.get(token,"LCC_EXACT_RELEASED_SOURCE_OR_NEW_QUALIFIED_USE_UNAVAILABLE")]})
        profiles=[{"token":token,"label":row.get("label") or row["profile"]["profile_id"],"method_id":METHOD,
            **{key:copy.deepcopy(row["profile"].get(key)) for key in ("annual_growth_rate","annual_discount_rate","rate_basis",
                "time_basis","origin","study_period_years","assessment_scope","valuation_date","valuation_study_year")}}
            for token,row in self.profiles.items() if row["profile"].get("time_basis")=="relative_study_years"]
        operations=[copy.deepcopy(value) for value in self.operations.values()][-100:]
        method_ready=False
        try:
            self._method_use(cap)
            method_ready=self._primary_method(cap)["method_id"]==RELATIVE_METHOD
        except (ValueError,KeyError,TypeError,RuntimeError):pass
        self.public_capabilities={"schema_version":"mas-lcc-owner-capabilities/1.0","status":"available" if not requirements else "unavailable",
            "freeze_options":freezes,"service_options":services,"profile_options":profiles,
            "study_year_options":study_year_options(),
            "object_options":[{"freeze_token":f["token"],**o} for f in freezes for o in f["objects"]],
            "schedule_event_options":[{"freeze_token":f["token"],**e} for f in freezes for e in f["schedule_events"]],
            "scaffold_system_options":copy.deepcopy(cap.get("scaffold_system_options",[])),
            "save_available":not requirements and "save_project_events" in cap.get("allowed_actions",[]),
            "calculate_available":not requirements and bool(profiles) and method_ready and "execute_lcc" in cap.get("allowed_actions",[]),
            "missing_requirements":requirements,"read_only":True,"read_starts_calculation":False,"scientific_ready":False,
            "standard_sensitivity":self._standard_capabilities(cap)}
        event_sets=[{**copy.deepcopy(value["record"]["payload"]),"selection_status":"current_for_freeze",
            "original_store_persisted":True} for value in self.events.values()]
        self.public_events={"schema_version":"mas-lcc-project-events-read/1.0","status":"available" if not requirements else "unavailable",
            "event_sets":event_sets[-100:],"operations":operations,"missing_requirements":requirements,"read_only":True}
        results=[]
        for key,value in self.results.items():
            payload=value["record"]["payload"];head=self.events.get(payload["freeze_token"])
            current=(payload["freeze_token"] in self.freezes and self.freezes[payload["freeze_token"]].get("state") is not None and head is not None and
                implementation is not None and value["record"]["input_binding"].get("implementation_refs")==implementation and
                head["record"]["payload"]["event_revision_token"]==payload["event_revision_token"] and
                head["record"]["payload"].get("economic_profile_token")==payload["economic_profile_token"] and payload["economic_profile_token"] in self.profiles)
            results.append({**self._result_view(value),"method":{"method_id":payload["result"].get("method_id",METHOD)},
                "selection_status":"current_for_selection" if current else "historical"})
        self.public_results={"schema_version":"mas-lcc-results-read/1.0","status":"available" if not requirements else "unavailable",
            "results":results[-100:],"missing_requirements":requirements,"read_only":True}
