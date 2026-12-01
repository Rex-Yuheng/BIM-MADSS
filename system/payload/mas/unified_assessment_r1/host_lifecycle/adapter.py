"""Selected-graph adapter to the existing registered workspace client and Owner."""
import json
import sys
import types
import uuid
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from .native_guard import NativeGuard, need


def _module(view, name, reference, package=None):
    raw = view.reader.read(reference)
    module = types.ModuleType(view.namespace + "." + name)
    module.__file__ = str(view.material_session.resolve_path(reference))
    module.__package__ = package or view.namespace
    view.build_context.require_selected_ref(reference)
    view.build_context.register(module)
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    view.build_context.retain(name, module, reference, raw)
    return module


class LifecycleSession:
    def replay(self):
        self.material_session.replay()
        self.build_context.replay()


def _installed_build_context(original, owner):
    if owner.locations["legacy_existing_recovery"]:
        return original._ClientBuildContext(owner)

    class InstalledClientBuildContext(original._ClientBuildContext):
        """Retain the current installed Source context with the original custody."""
        def __init__(self, selected_owner):
            import copy
            import hashlib
            import os
            self.owner, self.stream, self.closed = selected_owner, None, False
            self.modules, self.witnesses, self.registered = {}, {}, {}
            try:
                self.api, shared_module, shared_raw = original._client_build_api(selected_owner.reader)
                self.registered[shared_module.__name__] = shared_module
                self.path = selected_owner.resolve_path(original.CURRENT_SELECTOR)
                self.signature = original.signature(original.plain_file(self.path))
                self.stream = self.path.open("rb")
                self.raw = self.stream.read()
                self.native = selected_owner.material_session.inputs_module._native(self.stream.fileno())
                need(self.signature == original.signature(os.fstat(self.stream.fileno())) == original.signature(self.path.lstat()),
                     "CLIENT_SELECTED_BUILD_SELECTOR_CHANGED_DURING_READ")
                self.selector_ref = {"relative_path": original.CURRENT_SELECTOR, "bytes": len(self.raw),
                                     "sha256": hashlib.sha256(self.raw).hexdigest()}
                installation = selected_owner.material_session.installation_module
                record, _profile = installation.read_instance_and_profile(selected_owner.runtime_root)
                manifest_ref = record["release_artifact"]["manifest"]
                manifest = installation._document(selected_owner.reader.read({**manifest_ref,
                    "relative_path": original.RUNTIME + "/" + manifest_ref["relative_path"]}))
                need(record["schema_version"] in installation.PORTABLE_SCHEMAS
                     and manifest["source_origin"] == record["source_origin"]
                     and manifest["artifact_id"] == record["release_artifact"]["artifact_id"],
                     "CLIENT_BUILD_INSTALLED_RELEASE_CONTEXT_CHANGED")
                self.selection = self.api["selected_client_build_from_selector"](self.raw,
                    selected_owner.reader.read, installation={
                        "installation_id": record["installation_id"], "source_origin": record["source_origin"],
                        "policy_ref": record["configuration_refs"]["runtime_profile"],
                        "delivered_refs": [{"relative_path": row["logical_relative_path"],
                            **{key: row[key] for key in ("bytes", "sha256")}} for row in manifest["members"]]})
                need(self.selection["refs"].get(original.SHARED_BUILD_PIN["relative_path"]) == original.SHARED_BUILD_PIN,
                     "CLIENT_SHARED_API_NOT_IN_SELECTED_BUILD")
                self.build_identity = copy.deepcopy(self.selection["build_identity"])
                self.namespace = "_mas_client_build_" + self.build_identity["members_sha256"][:16] + "_" + uuid.uuid4().hex
                self.retain("shared_build_api", shared_module, original.SHARED_BUILD_PIN, shared_raw)
                self.replay()
            except BaseException as first:
                try:
                    self.close(validate=False)
                except BaseException as cleanup:
                    raise BaseExceptionGroup("Original selected Source read and cleanup failed", [first, cleanup])
                raise

    return InstalledClientBuildContext(owner)


def bind_registered_workspace(session, *, metadata, loaded_bootstrap, wait_connected=True):
    """Reuse the actual R13 Source context, R5 client and native close callbacks."""
    need(not hasattr(session, "lifecycle_session"), "UNIFIED_HOST_SESSION_ALREADY_BOUND")
    guard = NativeGuard(session, metadata, loaded_bootstrap)
    view = LifecycleSession()
    view.root, view.material_session, view.reader, view.guard = session.root, session, session.reader, guard
    view.runtime_root, view.locations = session.runtime_root, session.locations
    view.resolve_path = session.resolve_path
    view.namespace = "_mas_unified_registered_host_" + uuid.uuid4().hex
    view.modules, view.code_pins = {}, {row["name"]: row["source_ref"] for row in metadata["module_sources"]}
    session.source_guard = guard
    connection, owns_connection = None, False
    try:
        original_ref = metadata["original_r13_bootstrap"]
        raw = view.reader.read(original_ref)
        original = types.ModuleType(view.namespace + ".original_r13")
        original.__file__ = str(session.resolve_path(original_ref))
        exec(compile(raw, original.__file__, "exec"), original.__dict__)
        view.build_context = _installed_build_context(original, view)
        context = view.build_context
        context.require_selected_ref(original_ref)
        context.retain("original_r13", original, original_ref, raw)
        package = types.ModuleType(view.namespace)
        package.__path__ = []
        context.register(package)
        context.require_selected_ref(guard.source_ref)
        context.retain("selected_bootstrap", loaded_bootstrap, guard.source_ref, view.reader.read(guard.source_ref))
        for name, module in session.modules.items():
            ref = loaded_bootstrap.CODE_PINS[name]
            context.require_selected_ref(ref)
            context.retain("capture_" + name, module, ref, view.reader.read(ref))
        context.require_selected_ref(loaded_bootstrap.INPUTS_PIN)
        context.retain("original_inputs", session.inputs_module, loaded_bootstrap.INPUTS_PIN,
                       view.reader.read(loaded_bootstrap.INPUTS_PIN))
        context.require_selected_ref(guard.caller_ref)
        context.require_selected_ref(guard.graph_ref)
        view.reader.read(guard.caller_ref)
        view.reader.read(guard.graph_ref)
        for row in metadata["module_sources"]:
            view.modules[row["name"]] = _module(view, row["name"], row["source_ref"])
        lifecycle = view.modules["project_lifecycle"]
        view.reader = lifecycle.installed_artifact_reader(view)
        view.replay()
        session.manual_refresh = original._install_product_manual_refresh(model=guard.model,
            workspace=guard.workspace, node=guard.node, source_guard=guard)
        state = original._invocation_state()
        with state.lock:
            previous = tuple(getattr(state, "project_clients", {}).values())
            connection = lifecycle.connect_registered_workspace(view, state)
            owns_connection = all(connection is not item for item in previous)
        session.project_connection = connection
        if wait_connected:
            connection.connection.wait_connected()
        view.replay()
        result = connection.view()
        session.lifecycle_session, session.lifecycle_original = view, original
        return result
    except BaseException as first:
        failures=[]
        try:
            if connection is not None and owns_connection:
                connection.release()
        except BaseException as cleanup:
            failures.append(cleanup)
        try:
            if hasattr(view,"build_context"):
                view.build_context.close(validate=False)
        except BaseException as cleanup:
            failures.append(cleanup)
        session.source_guard=guard.original
        try:
            guard.close()
        except BaseException as cleanup:
            failures.append(cleanup)
        if failures:
            raise BaseExceptionGroup("Original Host binding and Source cleanup failed",[first,*failures])
        raise


def native_expectation(session, target=None):
    view = session.lifecycle_session
    view.replay()
    guard = view.guard
    document = guard.manager.CurrentDBDocument
    explicit = None
    if target is not None:
        from Autodesk.Revit.DB import Element, Wall, RoofBase, Floor, Level, BuiltInCategory
        allowed = ({"document_unique_id", "wall_unique_id"}, {"document_unique_id", "wall_unique_ids"},
                   {"document_unique_id", "wall_unique_id", "optional_wall_unique_ids"},
                   {"document_unique_id", "wall_unique_id", "optional_wall_unique_ids", "optional_level_unique_ids"},
                   {"document_unique_id", "wall_unique_ids", "context_unique_ids"},
                   {"document_unique_id", "wall_unique_ids", "level_unique_ids"},
                   {"document_unique_id", "wall_unique_ids", "context_unique_ids", "level_unique_ids"},
                   {"document_unique_id", "element_unique_ids"})
        need(type(target) is dict and set(target) in allowed, "UNIFIED_HOST_EXACT_CURRENT_DOCUMENT_REQUIRED")
        model_inventory = "element_unique_ids" in target
        primary = target["element_unique_ids"] if model_inventory else target.get("wall_unique_ids", [target.get("wall_unique_id")])
        optional = target.get("optional_wall_unique_ids", [])
        required_levels = target.get("level_unique_ids", [])
        levels = required_levels + target.get("optional_level_unique_ids", [])
        contexts = target.get("context_unique_ids", [])
        identifiers = primary + optional + contexts + levels
        need(type(primary) is list and type(optional) is list and type(contexts) is list and type(levels) is list
             and 0 < len(identifiers) <= 64 and
             all(type(value) is str and value for value in identifiers) and len(set(identifiers)) == len(identifiers),
             "UNIFIED_HOST_EXACT_BOUNDED_WALL_INVENTORY_REQUIRED")
        explicit = []
        for identifier in identifiers:
            wall = document.GetElement(identifier)
            available = wall is not None and str(wall.UniqueId) == identifier and wall.Document.Equals(document) and (
                isinstance(wall, Element) if model_inventory else isinstance(wall, Level) if identifier in levels
                else isinstance(wall, Wall) if identifier not in contexts
                else isinstance(wall, RoofBase) or
                (isinstance(wall, Floor) and int(wall.Category.Id.Value)==int(BuiltInCategory.OST_StructuralFoundation)))
            if identifier in primary or identifier in contexts or identifier in required_levels:
                need(available, "UNIFIED_HOST_ACTUAL_TARGET_OBJECT_REQUIRED")
            if available:
                explicit.append(wall)
    result = view.modules["project_lifecycle"].native_host_expectation(document, guard.workspace,
        guard.manager.CurrentUIApplication, **({"explicit_objects": explicit} if explicit is not None else {}))
    if target is not None:
        need(result["native"]["document_unique_id"] == target["document_unique_id"],
             "UNIFIED_HOST_EXACT_CURRENT_DOCUMENT_REQUIRED")
    view.replay()
    return result


def bind_canonical_host(session, *, scope, owner_endpoint, target=None):
    """Read the actual current Owner receipt; no analysis, Store save or new client."""
    return _bind_canonical_expectation(session,scope=scope,owner_endpoint=owner_endpoint,
        expectation=native_expectation(session,target))


def _bind_canonical_expectation(session, *, scope, owner_endpoint, expectation):
    view = session.lifecycle_session
    view.replay()
    actual = view.modules["application_endpoints"].current_owner_endpoint(view.deployment_profile)
    need(owner_endpoint == actual["base_url"] + "/assessment/host-binding",
         "UNIFIED_HOST_ORIGINAL_SERIAL_ENDPOINT_REQUIRED")
    original = session.project_connection.connection
    expected = original.expected_binding
    need(scope.get("project_id") == expected["project_id"] and type(scope.get("assessment_session_id")) is str
         and scope["assessment_session_id"], "UNIFIED_HOST_CURRENT_ASSESSMENT_SCOPE_REQUIRED")
    binding = {key: expected[key] for key in ("installation_id", "source_origin", "project_id")}
    binding["assessment_session_id"] = scope["assessment_session_id"]
    body = json.dumps({"binding": binding, "host_expectation": expectation}, sort_keys=True,
                      separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    need(len(body) <= 16384, "UNIFIED_HOST_BINDING_COMMAND_BOUNDED")
    original.update_host_expectation(expectation)
    with urlopen(Request(owner_endpoint, data=body, method="POST", headers={"Content-Type": "application/json"}), timeout=45) as response:
        raw = response.read(65537)
    need(len(raw) <= 65536, "UNIFIED_HOST_BINDING_RESPONSE_BOUNDED")
    receipt = json.loads(raw.decode("utf-8"))
    old = original.receipt["host_binding"]
    need(receipt.get("schema_version") == "mas-canonical-host-project-binding/1.0"
         and receipt.get("binding") == binding and receipt.get("host_expectation") == expectation
         and receipt.get("status") in ("native_bound", "project_connected_native_unbound")
         and receipt.get("owner_pid") == old["owner_pid"]
         and receipt.get("transport_instance_id") == old["transport_instance_id"]
         and receipt.get("scientific_input_accepted_by_connection") is False,
         "UNIFIED_HOST_CURRENT_ORIGINAL_OWNER_RECEIPT_REQUIRED")
    view.replay()
    session.canonical_host_binding = receipt
    return receipt


def model_native_expectations(session, target):
    """Read a displayed model scope through bounded original native calls."""
    need(set(target)=={'document_unique_id','element_unique_ids'},'EXACT_MODEL_HOST_TARGET_REQUIRED')
    identifiers=target['element_unique_ids']
    need(type(identifiers) is list and bool(identifiers) and len(set(identifiers))==len(identifiers),
        'EXACT_MODEL_HOST_INVENTORY_REQUIRED')
    parts=[native_expectation(session,{**target,'element_unique_ids':identifiers[start:start+64]})
        for start in range(0,len(identifiers),64)]
    return session.modules['capture_selection'].merge_native_expectations(parts)


def bind_model_host(session, *, scope, owner_endpoint, expectation):
    selection=session.modules['capture_selection']
    original=session.project_connection.connection
    expected=original.expected_binding
    binding={key:expected[key] for key in ('installation_id','source_origin','project_id')}
    binding['assessment_session_id']=scope['assessment_session_id']
    original.wait_connected()
    parts=selection.partition_host_expectation(binding,expectation,project_client_tokens=original.tokens())
    receipts=[_bind_canonical_expectation(session,scope=scope,owner_endpoint=owner_endpoint,expectation=part)
        for part in parts]
    result=selection.merge_model_host_receipts(receipts)
    session.canonical_host_binding=result
    return result


def close_session(session):
    """Release invocation handles only; original workspace callbacks own its client."""
    view = getattr(session, "lifecycle_session", None)
    if view is None:
        return
    failures=[]
    context=view.build_context
    original_owner=context.owner
    try:
        # Only this original close/replay receives a custody-only owner view.
        # The live session guard remains action-validating and cannot grant work.
        context.owner=types.SimpleNamespace(guard=view.guard.validate_custody,
            reader=original_owner.reader,material_session=original_owner.material_session)
        context.close()
    except BaseException as error:
        failures.append(error)
    finally:
        context.owner=original_owner
    session.source_guard=view.guard.original
    try:
        view.guard.close()
    except BaseException as error:
        failures.append(error)
    session.lifecycle_session=None
    if len(failures)==1:
        raise failures[0]
    if failures:
        raise BaseExceptionGroup("Host invocation Source close failed",failures)


def select_saved_assessment(session, *, descriptor=None, native_document_id=None):
    view = session.lifecycle_session
    view.replay()
    endpoint = view.modules['application_endpoints'].current_owner_endpoint(view.deployment_profile)['base_url']
    if descriptor is None:
        descriptor = session.modules['material_library_transport'].descriptor(endpoint + '/material-pipeline/library')
    locator = descriptor.get('saved_snapshot')
    if locator is None or type(locator) is dict and 'scientific_input_ref' in locator:
        return False
    need(type(locator) is dict and set(locator) == {'accepted_model_ref', 'model_head_sha256'},
         'SAVED_DISPLAY_EXACT_ACCEPTED_MODEL_SCOPE_REQUIRED')
    scope = locator['accepted_model_ref']['scope']
    expected = session.project_connection.connection.expected_binding
    need(all(scope.get(key) == expected[key] for key in ('project_id', 'assessment_session_id')),
         'SAVED_DISPLAY_EXACT_ACCEPTED_MODEL_SCOPE_REQUIRED')
    if native_document_id is None:
        native_document_id = native_expectation(session)['native']['document_unique_id']
    if scope['native_document_unique_id'] != native_document_id:
        return False
    # This is a read, retained by the original Owner queue. A long restore may
    # return pending before the selected projection is ready. Keep its identity
    # in this native session so continuation cannot enqueue the same read again.
    command = getattr(session, '_saved_snapshot_selection_command', None)
    if command is None or command['saved_snapshot'] != locator:
        command = {'schema_version': 'mas-select-saved-assessment-snapshot/1.0',
                   'saved_snapshot': json.loads(json.dumps(locator)),
                   'read_request_id': uuid.uuid4().hex}
        session._saved_snapshot_selection_command = command
    with urlopen(Request(endpoint + '/project-data/context/save', method='POST',
            data=json.dumps(command).encode('utf-8'),
            headers={'Content-Type': 'application/json'}), timeout=50) as response:
        raw = response.read(65537)
        need(len(raw) <= 65536 and response.headers.get_content_type() == 'application/json',
             'SAVED_DISPLAY_SELECTION_BOUNDED_JSON_REQUIRED')
        result = json.loads(raw)
    need(result.get('read_request_id') == command['read_request_id'],
         'SAVED_DISPLAY_SELECTION_RESPONSE_MISMATCH')
    if result.get('status') == 'pending':
        need(result.get('schema_version') == 'mas-project-context/9.0'
             and result.get('reason') == 'ORIGINAL_OPERATION_CONTINUES_READ_BEFORE_RETRY'
             and type(result.get('read_sequence')) is int and result['read_sequence'] > 0,
             'SAVED_DISPLAY_SELECTION_PENDING_RESPONSE_INVALID')
        view.replay()
        # The persistent native client can attach and show SAVED_SCENE_PENDING.
        # Original progress/publication updates supply the scene when ready.
        return False
    need(result.get('status') == 'saved_snapshot_selected' and result.get('saved_snapshot') == locator
         and result.get('read_starts_calculation') is False, 'SAVED_DISPLAY_SELECTION_NOT_READY')
    view.replay()
    return True


def read_saved_assessment(session, *, projection_only=False):
    from .saved_display import read_saved_assessment as read
    return read(session, projection_only=projection_only)


def analyze_current_model(session, *, path_id='A', required_model_ref=None, observe_only=False):
    """Use the Owner's exact action; retain unknown work instead of resubmitting."""
    import hashlib
    import os
    view=session.lifecycle_session;view.replay()
    base=view.modules['application_endpoints'].current_owner_endpoint(view.deployment_profile)['base_url']
    descriptor=session.modules['material_library_transport'].descriptor(base+'/material-pipeline/library')
    model=descriptor.get('accepted_model')
    need(type(model) is dict,'CAPTURE_MODEL_BEFORE_ANALYZE')
    scope=model['scope'];binding=session.project_connection.connection.expected_binding
    document=view.guard.manager.CurrentDBDocument
    need(scope['project_id']==binding['project_id'] and scope['assessment_session_id']==binding['assessment_session_id']
         and scope['native_document_unique_id']==str(document.ProjectInformation.UniqueId),
         'ANALYZE_CURRENT_ACCEPTED_MODEL_SCOPE_REQUIRED')
    need(path_id in ('A','B'),'EXPLICIT_ANALYSIS_PATH_REQUIRED')
    need(required_model_ref is None or model['accepted_model_ref']==required_model_ref,'CAPTURED_MODEL_IS_NOT_CURRENT_ANALYSIS_SCOPE')
    need(type(observe_only) is bool,'EXPLICIT_ANALYSIS_OBSERVATION_MODE_REQUIRED')
    canonical=lambda value:json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    directory=session.output_directory()
    key=hashlib.sha256(canonical({key:scope[key] for key in ('project_id','assessment_session_id','native_document_unique_id')})).hexdigest()
    locator=directory/('analysis-current-'+key+'.json')
    if observe_only:
        if not locator.exists():
            return ['ANALYSIS_NOT_STARTED',{'analysis_accepted_model_ref':model['accepted_model_ref'],
                'analysis_path_id':'Path_'+path_id,'analysis_request_id':None,'analysis_resubmitted':False,
                'reason':'NO_RETAINED_ANALYSIS_REQUEST','model_writes':0}]
        retained_locator=json.loads(locator.read_bytes());pin=retained_locator['command_sha256']
        need(type(pin) is str and len(pin)==64 and all(c in '0123456789abcdef' for c in pin),
             'ORIGINAL_MODEL_ANALYZE_LOCATOR_HASH_REQUIRED')
        body=json.loads((directory/('analysis-'+pin+'.submission.json')).read_bytes())['command']
        need(hashlib.sha256(canonical(body)+b'\n').hexdigest()==pin
             and body.get('path_id')=='Path_'+path_id
             and all((body.get('accepted_model_ref') or {}).get('scope',{}).get(key)==scope[key]
                     for key in ('project_id','assessment_session_id','native_document_unique_id')),
             'ORIGINAL_MODEL_ANALYZE_INTENT_CHANGED')
    else:
        action=model.get('actions',{}).get('analyze_path_b' if path_id=='B' else 'analyze')
        need(type(action) is dict and action.get('enabled') is True and action.get('method')=='POST'
             and action.get('endpoint')=='/api/assessment/analyze' and type(action.get('body')) is dict,
             'OWNER_PUBLISHED_MODEL_ANALYZE_ACTION_REQUIRED')
        body=action['body'];need(body.get('accepted_model_ref')==model['accepted_model_ref'],
                                'OWNER_PUBLISHED_ACCEPTED_MODEL_REFERENCE_CHANGED')
    owner={key:descriptor[key] for key in ('owner_pid','transport_instance_id')}
    connected=session.project_connection.connection.receipt['host_binding']
    need(all(owner[key]==connected[key] for key in owner),'ANALYZE_ORIGINAL_OWNER_IDENTITY_REQUIRED')
    command=canonical(body)+b'\n';command_sha=hashlib.sha256(command).hexdigest()
    client=session.modules['canonical_capture_transport'];endpoint=base+'/assessment/analyze'
    expected=client.prepare_analysis_outcome(command,owner_endpoint=endpoint,owner_identity=owner)
    def read_ref(reference):
        return session.reader.read(reference)
    def emit(path,value):
        raw=canonical(value)+b'\n'
        with path.open('xb') as stream:
            need(stream.write(raw)==len(raw),'NATIVE_ANALYSIS_RECEIPT_SHORT_WRITE');stream.flush();os.fsync(stream.fileno())
        reference={'relative_path':path.relative_to(session.root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
        need(read_ref(reference)==raw,'NATIVE_ANALYSIS_RECEIPT_READBACK_REQUIRED')
        return reference
    def checkpoint(value):
        raw=canonical(value)+b'\n';session.modules['standalone_core'].backed_write(locator,raw)
        need(locator.read_bytes()==raw,'NATIVE_ANALYSIS_LOCATOR_READBACK_REQUIRED')
    current=json.loads(locator.read_bytes()) if locator.exists() else None
    continued_original=False
    if not observe_only and current is not None and current.get('status')=='pending' and current['command_sha256']!=command_sha:
        old_sha=current['command_sha256']
        need(type(old_sha) is str and len(old_sha)==64 and all(c in '0123456789abcdef' for c in old_sha),
             'ORIGINAL_MODEL_ANALYZE_LOCATOR_HASH_REQUIRED')
        original=json.loads((directory/('analysis-'+old_sha+'.submission.json')).read_bytes())
        old_body=original['command'];old_command=canonical(old_body)+b'\n'
        need(hashlib.sha256(old_command).hexdigest()==old_sha,'ORIGINAL_MODEL_ANALYZE_INTENT_CHANGED')
        # A failed task and an unacknowledged transport release are separate facts.
        # Re-read the exact failure proof before an explicit, distinct Owner action.
        prior_outcome=(json.loads(read_ref(current['response_ref'])) if current.get('response_ref') else original['outcome'])
        old_owner=original['owner_identity'];old_endpoint=original['owner_endpoint']
        recovery=({'recovery_owner_identity':owner,'recovery_owner_endpoint':endpoint} if old_owner!=owner else {})
        observed=client.continue_analysis(old_command,owner_endpoint=old_endpoint,owner_identity=old_owner,
            outcome=prior_outcome,replay=view.replay,**recovery)
        proof=(observed if client.analysis_failed(observed,old_command) else
               prior_outcome if client.analysis_failed(prior_outcome,old_command) else None)
        successor_ready=False
        if proof is not None:
            read_current=session.modules['standalone_core'].loopback_json
            port=urlsplit(base).port
            from .saved_display import _read, SAVED_PUBLICATION_MAX_BYTES
            publication=json.loads(_read(base+'/assessment/display.json',SAVED_PUBLICATION_MAX_BYTES))
            prior=(publication or {}).get('model_analysis') or {}
            idle=read_current(port,'/project-lifecycle/idle-safety',timeout=5)
            successor_ready=(prior.get('state')=='FAILED' and
                all(prior.get(key)==old_body.get(key) for key in
                    ('request_id','path_id','accepted_model_ref','input_context_sha256')) and
                prior.get('original_command_sha256')==hashlib.sha256(canonical(old_body)).hexdigest() and
                type(idle) is dict and all(idle.get(key)==owner[key] for key in owner) and
                idle.get('readiness')=='known' and idle.get('quiesced') is False and
                all(type(idle.get(key)) is int and idle[key]==0 for key in ('active_tasks','queued_tasks','pending_saves')))
        if successor_ready:
            emit(directory/('analysis-'+old_sha+'.'+uuid.uuid4().hex+'.response.json'),observed)
            # Preserve the original locator, including any unknown release receipt.
            historical=directory/(locator.stem+'.historical.'+hashlib.sha256(canonical(current)+b'\n').hexdigest()+'.json')
            if historical.exists():need(historical.read_bytes()==canonical(current)+b'\n','ORIGINAL_MODEL_ANALYZE_HISTORY_CHANGED')
            else:emit(historical,current)
            current=None
        else:
            body=old_body;command=old_command;command_sha=old_sha
            continued_original=True
    intent=directory/('analysis-'+command_sha+'.submission.json')
    original=json.loads(intent.read_bytes()) if intent.exists() else None
    if original is not None:
        need(original['command']==body,'ORIGINAL_MODEL_ANALYZE_INTENT_CHANGED')
        original_owner=original['owner_identity'];original_endpoint=original['owner_endpoint']
    else:
        original_owner,original_endpoint=owner,endpoint
    recovery=({'recovery_owner_identity':owner,'recovery_owner_endpoint':endpoint} if original_owner!=owner else {})
    retained=None;previous_outcome=None
    if current is not None and current['command_sha256']==command_sha and current.get('response_ref'):
        candidate=json.loads(read_ref(current['response_ref']));previous_outcome=candidate
        if (client.analysis_saved(candidate,command) or client.analysis_not_started(candidate,command)
                or client.analysis_failed(candidate,command) or client.analysis_release_only(candidate,command)):
            retained=candidate
    if retained is not None:
        outcome=retained;response_ref=current['response_ref']
    else:
        if original is not None:
            outcome=client.continue_analysis(command,owner_endpoint=original_endpoint,owner_identity=original_owner,
                outcome=previous_outcome if previous_outcome is not None else original['outcome'],replay=view.replay,**recovery)
        else:
            need(not observe_only,'ORIGINAL_ANALYSIS_TARGET_REQUIRED_NO_NEW_SUBMISSION')
            emit(intent,{'command':body,'owner_identity':owner,'owner_endpoint':endpoint,'outcome':expected})
            checkpoint({'status':'pending','command_sha256':command_sha,'request_id':body['request_id']})
            outcome=client.submit_analysis(command,owner_endpoint=endpoint,owner_identity=owner,replay=view.replay)
        response_ref=emit(directory/('analysis-'+command_sha+'.'+uuid.uuid4().hex+'.response.json'),outcome)
    saved=client.analysis_saved(outcome,command)
    not_started=client.analysis_not_started(outcome,command)
    failed=client.analysis_failed(outcome,command)
    release_only=client.analysis_release_only(outcome,command)
    state={'status':'terminal_saved' if saved else 'terminal_not_started' if not_started else 'pending','command_sha256':command_sha,
           'request_id':body['request_id'],'response_ref':response_ref}
    checkpoint(state)
    if not client.analysis_wait_finished(outcome,command) and not getattr(session,'nonblocking_native',False):
        held=outcome
        # Only HTTP runs on the progress thread; native/Source guards stay on UI.
        def read_original():
            return client.continue_analysis(command,owner_endpoint=original_endpoint,owner_identity=original_owner,
                outcome=held,replay=lambda:None,**recovery)
        outcome=session.modules['capture_selection_ui'].wait_for_original_analysis(read_original,
            guard=view.replay,is_terminal=lambda value:client.analysis_wait_finished(value,command),initial_outcome=outcome)
        response_ref=emit(directory/('analysis-'+command_sha+'.'+uuid.uuid4().hex+'.response.json'),outcome)
        saved=client.analysis_saved(outcome,command)
        not_started=client.analysis_not_started(outcome,command)
        failed=client.analysis_failed(outcome,command)
        release_only=client.analysis_release_only(outcome,command)
        state={'status':'terminal_saved' if saved else 'terminal_not_started' if not_started else 'pending','command_sha256':command_sha,
               'request_id':body['request_id'],'response_ref':response_ref}
        checkpoint(state)
    release=None;release_acknowledged=False
    if saved or not_started or failed or release_only:
        if retained is not None and current.get('release_ref'):
            release=json.loads(read_ref(current['release_ref']))
            release_acknowledged=(release.get('http_status')==200 and
                release.get('owner_response')=={'status':'released','request_id':body['request_id']})
            if release_acknowledged:state['release_ref']=current['release_ref']
        if not release_acknowledged:
            release=client.continue_analysis(command,owner_endpoint=original_endpoint,owner_identity=original_owner,
                outcome=outcome,replay=view.replay,release=True,**recovery)
            state['release_ref']=emit(directory/('analysis-'+command_sha+'.'+uuid.uuid4().hex+'.release.json'),release)
            release_acknowledged=(release.get('http_status')==200 and
                release.get('owner_response')=={'status':'released','request_id':body['request_id']})
        if failed:state['status']='terminal_failed' if release_acknowledged else 'pending'
        if release_only:state['status']='terminal_released_partial' if release_acknowledged else 'pending'
        checkpoint(state)
    view.replay()
    return ['ANALYSIS_SAVED' if saved else 'ANALYSIS_NOT_STARTED' if not_started else 'ANALYSIS_FAILED' if failed else 'ANALYSIS_RELEASED_PARTIAL' if release_only and release_acknowledged else 'ANALYSIS_RESPONSE_UNSETTLED' if client.analysis_wait_finished(outcome,command) else 'ANALYSIS_OUTCOME_PENDING',
            {'submission':outcome,'response_ref':response_ref,'release':release,
             'retained_response_consumed':retained is not None,'continued_original_operation':continued_original,
             'release_acknowledged':release_acknowledged,'analysis_failed':failed,
             **({'release_only_reconciliation': True} if release_only else {}),
             'analysis_request_id':body['request_id'],'analysis_accepted_model_ref':body.get('accepted_model_ref'),
             'analysis_path_id':body.get('path_id'),'qualified_performance_inferred':False,'analysis_resubmitted':False,'model_writes':0}]
