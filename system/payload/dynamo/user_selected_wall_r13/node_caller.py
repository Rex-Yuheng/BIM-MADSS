# Fixed reusable user entry R13; immutable template topology and invocation-local GUID custody.
import hashlib,json,os,re,stat,types
from pathlib import Path
EXPECTED_ENTRY = {'relative_path': '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/bootstrap.py', 'bytes': 100959, 'sha256': 'c5da500c6d5dc8906c2872f6b665df0369e64bad6d399a2338aa0d2a17b31fd2'}
CALLER_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/node_caller.py'
GRAPH_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/user_selected_wall_r13/graph.dyn'
ENTRY_GUID = '773cd294-a612-4fc9-9943-9b2959a489de'
NODE_GUID = "f9ea680fb3a94489b33eaeeb3f499f29"
NONCE_NODE = "2fbb3edcd46244719d4163ddd37020c6"
GATE_NODE = "ce5712d17d474993921a21b77e25b0ea"
GRAPH_PROFILE_SHA256 = '99d4cfb4d07747df83e8da3e89e77121a86acaba7990dca7a995b9d65f0f6dc5'


def _capture_action_from_code(code):
    if re.fullmatch(r'\s*(true|false)\s*;\s*', code):
        return code.strip().rstrip(';').strip() == 'true'
    if re.fullmatch(r'\s*"INDEPENDENT_NEW_CAPTURE"\s*;\s*', code):
        return 'INDEPENDENT_NEW_CAPTURE'
    raise ValueError('USER_CAPTURE_EXPLICIT_ACTION_CODE_REQUIRED')


class _ManualEvaluationGuard:
    """Keep original custody while explicitly continuing in a later Manual Run."""
    def __init__(self, validate, action):
        self.validate = validate
        self.action = dict(action)
        self.settlement_only = False

    def __call__(self):
        if self.settlement_only:
            self.validate(self.action, settlement_only=True)
        else:
            self.validate(self.action)

    def resume_manual_action(self, execution_context):
        if self.settlement_only:
            raise ValueError('USER_CAPTURE_SETTLEMENT_CANNOT_RESUME_CAPTURE')
        action = execution_context.get("product_manual_action_identity")
        stable = ("process_id", "process_start_ticks", "workspace_runtime_hash")
        if (type(action) is not dict or any(action.get(key) != self.action[key] for key in stable)
                or type(action.get("evaluation_count")) is not int
                or action["evaluation_count"] < self.action["evaluation_count"]):
            raise ValueError("USER_CAPTURE_ORIGINAL_MANUAL_WORKSPACE_REQUIRED")
        # Validate the actual current counter, original handles, workspace and
        # unchanged live graph/inputs before advancing this transient guard.
        # The original claim and its recorded execution context remain immutable.
        self.validate(action)
        self.action = dict(action)


    def resume_settlement_action(self, execution_context):
        action = execution_context.get('product_manual_action_identity')
        stable = ('process_id', 'process_start_ticks', 'workspace_runtime_hash')
        if (execution_context.get('IN0_manual_gate') is not False or type(action) is not dict
                or any(action.get(key) != self.action[key] for key in stable)
                or type(action.get('evaluation_count')) is not int
                or action['evaluation_count'] < self.action['evaluation_count']):
            raise ValueError('USER_CAPTURE_EXPLICIT_FALSE_SAME_ORIGINAL_WORKSPACE_REQUIRED')
        self.validate(action, settlement_only=True)
        self.action = dict(action)
        self.settlement_only = True


def _settlement_inputs_match(current_codes, original_codes, current_dependency, original_dependency):
    return (set(current_codes) == set(original_codes) and GATE_NODE in current_codes
            and _capture_action_from_code(current_codes[GATE_NODE]) is False
            and all(current_codes[key] == original_codes[key] for key in original_codes if key != GATE_NODE)
            and current_dependency == original_dependency)


class _OriginalCallerSourceCustody:
    """Transfer the same three original streams only to their owned invocation."""
    def __init__(self, paths):
        self.paths,self.streams,self.claim=tuple(paths),(),None
        self.in_evaluation,self.closed=True,False

    def __enter__(self):
        opened=[]
        try:
            for path in self.paths:
                opened.append(path.open("rb"))
            self.streams=tuple(opened)
            return self
        except BaseException:
            for stream in reversed(opened):
                stream.close()
            raise

    def bind(self, claim):
        if self.claim is not None or claim.get("caller_source_custody") is not None:
            raise ValueError("USER_CAPTURE_ORIGINAL_CALLER_CUSTODY_ALREADY_OWNED")
        self.claim=claim
        claim["caller_source_custody"]=self

    def release_after_source_close(self):
        if self.in_evaluation:
            return
        errors=[]
        for stream in reversed(self.streams):
            try:
                stream.close()
            except Exception as error:
                errors.append(str(error))
        self.closed=all(stream.closed for stream in self.streams)
        if errors or not self.closed:
            raise ValueError("USER_CAPTURE_ORIGINAL_CALLER_CUSTODY_CLOSE_INCOMPLETE:"+";".join(errors))
        if self.claim is not None:
            self.claim["caller_source_closed"]=True
            self.claim["caller_source_custody"]=None

    def __exit__(self, *unused):
        self.in_evaluation=False
        if self.claim is None or self.claim.get("source_session") is None:
            self.release_after_source_close()
        return False


def _dispatch_registered_invocation(module, guard, nonce, manual_gate, output_directory, custody):
    if manual_gate is False:
        claim=module._bridge_claim(nonce,guard.execution_context,for_settlement=True)
        view=module._bridge_claim_view(claim) if claim is not None else {}
        returned=module.recover_user_capture_bridge(nonce=nonce,execution_context=guard.execution_context,
            request_id=view.get("original_request_id"),settle=True)
        return (claim if claim is not None and claim["phase"] in
                ("ENTERED","WAITING_FOR_READ_BRIDGE","WAITING_FOR_SOURCE_CLOSE","WAITING_FOR_OWNER_PUBLICATION") else None),returned
    invocation,receipt=module._claim_user_invocation(nonce=nonce,execution_context=guard.execution_context,
        output_directory=output_directory)
    if invocation is None:
        if receipt.get("same_original_bridge_recovery_available") is True:
            claim=module._bridge_claim(nonce,guard.execution_context)
            returned=module.recover_user_capture_bridge(nonce=nonce,execution_context=guard.execution_context,
                request_id=receipt.get("original_request_id"),continue_capture=True)
            return claim,returned
        return None,["DUPLICATE_EVALUATION_SUPPRESSED",receipt]
    custody.bind(invocation)
    guard.entry_invocation=invocation
    return invocation,module.run_user_capture(nonce=nonce,source_guard=guard)



def _dispatch_product_registered_invocation(module, guard, first_nonce, manual_gate, output_directory, custody):
    original = module._product_original_live_nonce(guard.execution_context, output_directory,
        for_settlement=manual_gate is False)
    if original is not None or manual_gate is False:
        return _dispatch_registered_invocation(module, guard,
            original if original is not None else first_nonce, manual_gate, output_directory, custody)
    invocation, receipt = module._claim_product_user_invocation(first_nonce=first_nonce,
        execution_context=guard.execution_context, output_directory=output_directory, source_guard=guard)
    if invocation is None:
        return None, [str(receipt.get('status', 'DUPLICATE_EVALUATION_SUPPRESSED')), receipt]
    custody.bind(invocation)
    guard.entry_invocation = invocation
    return invocation, module.run_user_capture(nonce=invocation['record']['identity']['nonce'], source_guard=guard)


def dispatch_independent_product_registered_invocation(module, guard, first_nonce, output_directory, custody):
    """Separate explicit native entry; ordinary Manual Run never selects this."""
    original = module._product_original_live_nonce(guard.execution_context, output_directory, for_settlement=False)
    if original is not None:
        # Same explicit action and frozen inputs continue only the original
        # retained invocation/reservation; never allocate another claim.
        return _dispatch_registered_invocation(module, guard, original, True, output_directory, custody)
    invocation, receipt = module.claim_independent_product_user_invocation(first_nonce=first_nonce,
        execution_context=guard.execution_context, output_directory=output_directory, source_guard=guard)
    custody.bind(invocation)
    guard.entry_invocation = invocation
    return invocation, module.run_user_capture(nonce=invocation['record']['identity']['nonce'], source_guard=guard)


if len(IN)<2 or not (type(IN[0]) is bool or (type(IN[0]) is str and IN[0] == 'INDEPENDENT_NEW_CAPTURE')) or type(IN[1]) is not int or IN[1]<0:
    OUT=[[],"NOT_STARTED | Choose true (normal), false (settle), or the exact string INDEPENDENT_NEW_CAPTURE; supply a nonnegative integer sequence",{"status":"NOT_STARTED"}]
else:
    operation_result,invocation,module,retained_streams=None,None,None,()
    workspace_diagnostics={"schema_version":"mas-native-workspace-first-failure/1.0-observation",
        "expected":{"registered_workspace_guid":ENTRY_GUID,"Manual_RunType_string":"Manual","original_graph_relative_path":GRAPH_RELATIVE,"python_node_guid":NODE_GUID},
        "initial":None,"latest_guard":None,"enum_representation_adapter_changed":True,"semantic_identity_or_Manual_policy_changed":False}
    try:
        import clr
        clr.AddReference("DynamoRevitDS")
        from Dynamo.Applications import DynamoRevit
        clr.AddReference("PythonNodeModels")
        from PythonNodeModels import PythonNode
        from Dynamo.Graph.Nodes import CodeBlockNodeModel,NodeModel,PortModel,PortType
        from Dynamo.Graph.Connectors import ConnectorModel
        from System import Object,Convert
        from Dynamo.Graph.Workspaces import HomeWorkspaceModel
        from Dynamo.Models import RunSettings,RunType
        def typed_public_property(parent, owner_class, property_name, expected_class):
            if not isinstance(parent, owner_class):
                raise ValueError("USER_CAPTURE_ENUM_TYPED_PARENT_REQUIRED:"+property_name)
            owner_type,expected_type=clr.GetClrType(owner_class),clr.GetClrType(expected_class)
            prop=owner_type.GetProperty(property_name)
            if prop is None or prop.DeclaringType!=owner_type or prop.PropertyType!=expected_type:
                raise ValueError("USER_CAPTURE_ENUM_PUBLIC_PROPERTY_TYPE_CHANGED:"+property_name)
            getter=prop.GetGetMethod()
            if getter is None or not getter.IsPublic or getter.IsStatic or getter.ReturnType!=expected_type or len(list(prop.GetIndexParameters()))!=0:
                raise ValueError("USER_CAPTURE_ENUM_PUBLIC_GETTER_REQUIRED:"+property_name)
            return prop,expected_type


        def canonical_enum_property(parent, owner_class, property_name, enum_class, enum_name, literals):
            prop,enum_type=typed_public_property(parent,owner_class,property_name,enum_class)
            assembly=enum_type.Assembly.GetName()
            if str(enum_type.FullName)!=enum_name or not enum_type.IsEnum or str(enum_type.GetEnumUnderlyingType().FullName)!="System.Int32" or str(assembly.Name)!="DynamoCore" or str(assembly.Version)!="3.7.0.11777":
                raise ValueError("USER_CAPTURE_ENUM_DECLARED_CLR_TYPE_CHANGED:"+property_name)
            declared={str(field.Name):int(Convert.ToInt32(field.GetRawConstantValue())) for field in enum_type.GetFields()
                if field.IsPublic and field.IsStatic and field.IsLiteral}
            if declared!=literals:
                raise ValueError("USER_CAPTURE_ENUM_PUBLIC_LITERAL_DEFINITION_CHANGED:"+property_name)
            raw=prop.GetValue(parent)
            if type(raw) is int:
                integer=raw
                value_clr=None
            elif isinstance(raw,enum_class):
                integer=int(Convert.ToInt32(raw))
                value_clr=str(enum_type.AssemblyQualifiedName)
            else:
                raise ValueError("USER_CAPTURE_ENUM_RAW_REPRESENTATION_REQUIRED:"+property_name)
            names={number:name for name,number in declared.items()}
            if integer not in names:
                raise ValueError("USER_CAPTURE_ENUM_RAW_VALUE_NOT_DECLARED:"+property_name)
            return {"schema_version":"mas-typed-public-clr-enum-read/1.0-observation",
                "parent_CLR":str(parent.GetType().AssemblyQualifiedName),"declared_parent_CLR":str(clr.GetClrType(owner_class).AssemblyQualifiedName),
                "public_property":property_name,"declared_enum_CLR":str(enum_type.AssemblyQualifiedName),"underlying_CLR":"System.Int32",
                "public_literal_values":dict(declared),"raw_python_type":type(raw).__name__,"raw_python_module":type(raw).__module__,
                "raw_value":raw if type(raw) is int else str(raw),"raw_string":str(raw),"raw_integer":integer,
                "raw_value_CLR":value_clr,"canonical_name":names[integer],"GetType_or_ToString_called_on_unboxed_value":False}


        def read_workspace_run_type(actual):
            prop,settings_type=typed_public_property(actual,HomeWorkspaceModel,"RunSettings",RunSettings)
            settings=prop.GetValue(actual)
            result=canonical_enum_property(settings,RunSettings,"RunType",RunType,"Dynamo.Models.RunType",{"Manual":0,"Automatic":1,"Periodic":2})
            result["owning_workspace_CLR"]=str(actual.GetType().AssemblyQualifiedName)
            result["RunSettings_property"]={"declaring_CLR":str(prop.DeclaringType.AssemblyQualifiedName),
                "declared_return_CLR":str(settings_type.AssemblyQualifiedName),"getter_public":True}
            return result


        def canonical_run_type(actual):
            return read_workspace_run_type(actual)["canonical_name"]


        def read_port_type(port):
            return canonical_enum_property(port,PortModel,"PortType",PortType,"Dynamo.Graph.Nodes.PortType",{"Input":0,"Output":1})

        def observe_workspace(actual,entry_workspace):
            # Diagnostics never admit a workspace, choose another workspace, or
            # mask the original first failure. A failed read stays unavailable.
            result={}
            def field(name,read):
                try:
                    result[name]={"status":"observed","value":read()}
                except Exception as diagnostic_error:
                    result[name]={"status":"unavailable","reason":str(diagnostic_error)}
            field("is_null",lambda:actual is None)
            if actual is None:
                return result
            field("workspace_CLR",lambda:str(actual.GetType().AssemblyQualifiedName))
            field("workspace_Guid_CLR",lambda:str(actual.Guid.GetType().AssemblyQualifiedName))
            field("workspace_Guid_string_used_by_existing_predicate",lambda:str(actual.Guid))
            field("workspace_Guid_D",lambda:str(actual.Guid.ToString("D")))
            field("workspace_FileName",lambda:str(actual.FileName))
            field("is_HomeWorkspaceModel",lambda:isinstance(actual,HomeWorkspaceModel))
            field("same_instance_as_entry_workspace",lambda:bool(Object.ReferenceEquals(actual,entry_workspace)))
            field("same_instance_as_current_workspace_property",lambda:bool(Object.ReferenceEquals(actual,model.CurrentWorkspace)))
            field("registered_Guid_condition_passed",lambda:str(actual.Guid).replace("-","").lower()==ENTRY_GUID.replace("-",""))
            if isinstance(actual,HomeWorkspaceModel):
                field("RunSettings_CLR",lambda:str(actual.RunSettings.GetType().AssemblyQualifiedName))
                field("RunType_typed_public_property_read",lambda:read_workspace_run_type(actual))
                field("RunType_canonical_name",lambda:canonical_run_type(actual))
                field("Manual_condition_passed",lambda:canonical_run_type(actual)=="Manual")
            else:
                result["RunSettings"]={"status":"unavailable","reason":"ACTUAL_WORKSPACE_IS_NOT_TYPED_HomeWorkspaceModel"}
            def node_snapshot():
                actual_nodes=list(actual.Nodes)
                matches=[n for n in actual_nodes if str(n.GUID).replace("-","").lower()==NODE_GUID]
                rows=[]
                for matched in matches:
                    row={"guid":str(matched.GUID),"CLR":str(matched.GetType().AssemblyQualifiedName),
                        "membership_in_this_current_workspace_snapshot":sum(bool(Object.ReferenceEquals(matched,n)) for n in actual_nodes),
                        "is_typed_PythonNode":isinstance(matched,PythonNode)}
                    if isinstance(matched,PythonNode):
                        row["EngineName"]=str(matched.EngineName)
                        row["ports"]=[]
                        for port in list(matched.InPorts)+list(matched.OutPorts):
                            enum_read=read_port_type(port)
                            row["ports"].append({"actual_guid":str(port.GUID),"direction":enum_read["canonical_name"],"index":int(port.Index),
                                "PortType_typed_public_property_read":enum_read,"CLR":str(port.GetType().AssemblyQualifiedName),
                                "owner_is_this_matched_node":bool(Object.ReferenceEquals(port.Owner,matched))})
                    rows.append(row)
                return {"node_count":len(actual_nodes),"expected_node_match_count":len(matches),"expected_node_matches":rows,
                    "other_workspaces_searched":False,"Script_or_full_structure_qualification_from_this_diagnostic":False}
            field("current_workspace_expected_node_snapshot",node_snapshot)
            return result
        model=DynamoRevit.RevitDynamoModel
        if model is None or model.CurrentWorkspace is None:
            raise ValueError("USER_CAPTURE_CURRENT_DYNAMO_WORKSPACE_REQUIRED")
        workspace=model.CurrentWorkspace
        workspace_diagnostics["initial"]=observe_workspace(workspace,workspace)
        if str(workspace.Guid).replace("-","").lower()!=ENTRY_GUID.replace("-","") or canonical_run_type(workspace)!="Manual":
            raise ValueError("USER_CAPTURE_REGISTERED_MANUAL_WORKSPACE_REQUIRED")
        graph=Path(str(workspace.FileName))
        if not graph.is_absolute():
            raise ValueError("USER_CAPTURE_INSTALLED_GRAPH_PATH_REQUIRED")
        root=graph.parents[len(Path(GRAPH_RELATIVE).parts)-1]
        if graph.relative_to(root).as_posix()!=GRAPH_RELATIVE:
            raise ValueError("USER_CAPTURE_REGISTERED_GRAPH_PATH_REQUIRED")
        matches=[n for n in workspace.Nodes if str(n.GUID).replace("-","").lower()==NODE_GUID]
        if len(matches)!=1:
            raise ValueError("USER_CAPTURE_CURRENT_PYTHON_NODE_REQUIRED")
        node=matches[0]
        if not isinstance(node,PythonNode) or str(node.EngineName)!="CPython3":
            raise ValueError("USER_CAPTURE_ACTUAL_CPYTHON3_PYTHON_NODE_REQUIRED")
        def nonce_dependency(python_node):
            ports=list(python_node.InPorts)
            if len(ports)!=2:
                raise ValueError("USER_CAPTURE_TWO_INPUT_PORTS_REQUIRED")
            connectors=list(ports[1].Connectors)
            if len(connectors)!=1:
                raise ValueError("USER_CAPTURE_ONE_CONNECTED_IN1_REQUIRED")
            connector=connectors[0]
            upstream=connector.Start.Owner
            if not isinstance(upstream,CodeBlockNodeModel):
                raise ValueError("USER_CAPTURE_REGISTERED_CODEBLOCK_NONCE_NODE_REQUIRED")
            code=str(upstream.Code)
            if str(upstream.GUID).replace("-","").lower()!=NONCE_NODE or re.fullmatch(r"\s*[0-9]+\s*;\s*",code) is None or int(code.strip().rstrip(";").strip())!=IN[1]:
                raise ValueError("USER_CAPTURE_REGISTERED_INTEGER_INPUT_NODE_REQUIRED")
            return {"input_index":1,"input_value":IN[1],"python_value_type":type(IN[1]).__name__,"input_port_name":str(ports[1].Name),
                "connector_guid":str(connector.GUID),"upstream_node_guid":str(upstream.GUID),"upstream_code_utf8":code,
                "upstream_code_utf8_bytes":len(code.encode("utf-8")),"upstream_code_utf8_sha256":hashlib.sha256(code.encode("utf-8")).hexdigest()}
        def pending_manual_action_identity(actual):
            # Called only from the registered Manual evaluation path. The
            # public count and Host identity survive interpreter resets.
            from System.Diagnostics import Process
            from System.Runtime.CompilerServices import RuntimeHelpers
            owner_type=clr.GetClrType(HomeWorkspaceModel)
            assembly=owner_type.Assembly.GetName()
            if not isinstance(actual,HomeWorkspaceModel) or str(assembly.Name)!="DynamoCore" or str(assembly.Version)!="3.7.0.11777":
                raise ValueError("USER_CAPTURE_MANUAL_ACTION_TYPED_WORKSPACE_REQUIRED")
            values={}
            for name,expected in (("EvaluationCount","System.Int64"),):
                prop=owner_type.GetProperty(name)
                getter=None if prop is None else prop.GetGetMethod()
                if prop is None or prop.DeclaringType!=owner_type or str(prop.PropertyType.FullName)!=expected or getter is None or not getter.IsPublic or getter.IsStatic or len(list(prop.GetIndexParameters()))!=0:
                    raise ValueError("USER_CAPTURE_MANUAL_ACTION_PUBLIC_PROPERTY_REQUIRED:"+name)
                values[name]=prop.GetValue(actual)
            process=Process.GetCurrentProcess()
            try:
                return {"process_id":int(process.Id),"process_start_ticks":int(process.StartTime.ToUniversalTime().Ticks),
                    "workspace_runtime_hash":int(RuntimeHelpers.GetHashCode(actual)),"evaluation_count":int(values["EvaluationCount"])}
            finally:
                process.Dispose()
        dependency=nonce_dependency(node)
        def product_manual_action_identity(actual):
            # Called only from the registered Manual evaluation path. The
            # public count and Host identity survive interpreter resets.
            from System.Diagnostics import Process
            from System.Runtime.CompilerServices import RuntimeHelpers
            owner_type=clr.GetClrType(HomeWorkspaceModel)
            assembly=owner_type.Assembly.GetName()
            if not isinstance(actual,HomeWorkspaceModel) or str(assembly.Name)!="DynamoCore" or str(assembly.Version)!="3.7.0.11777":
                raise ValueError("USER_CAPTURE_MANUAL_ACTION_TYPED_WORKSPACE_REQUIRED")
            values={}
            for name,expected in (("EvaluationCount","System.Int64"),):
                prop=owner_type.GetProperty(name)
                getter=None if prop is None else prop.GetGetMethod()
                if prop is None or prop.DeclaringType!=owner_type or str(prop.PropertyType.FullName)!=expected or getter is None or not getter.IsPublic or getter.IsStatic or len(list(prop.GetIndexParameters()))!=0:
                    raise ValueError("USER_CAPTURE_MANUAL_ACTION_PUBLIC_PROPERTY_REQUIRED:"+name)
                values[name]=prop.GetValue(actual)
            process=Process.GetCurrentProcess()
            try:
                return {"process_id":int(process.Id),"process_start_ticks":int(process.StartTime.ToUniversalTime().Ticks),
                    "workspace_runtime_hash":int(RuntimeHelpers.GetHashCode(actual)),"evaluation_count":int(values["EvaluationCount"])}
            finally:
                process.Dispose()
        manual_action=product_manual_action_identity(workspace)
        path,caller_path=root/EXPECTED_ENTRY["relative_path"],root/CALLER_RELATIVE
        signature=lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns)
        for candidate in (path,caller_path,graph):
            for part in (candidate,*candidate.parents):
                state=part.lstat()
                if part.is_symlink() or getattr(state,"st_file_attributes",0)&0x400:
                    raise ValueError("USER_CAPTURE_SOURCE_REPARSE_REFUSED")
            state=candidate.lstat()
            if not stat.S_ISREG(state.st_mode) or state.st_nlink!=1:
                raise ValueError("USER_CAPTURE_SOURCE_SINGLE_HARDLINK_REQUIRED")
        before,caller_before,graph_before=path.lstat(),caller_path.lstat(),graph.lstat()
        with _OriginalCallerSourceCustody((path,caller_path,graph)) as caller_custody:
            retained_streams=caller_custody.streams
            held,caller_held,graph_held=retained_streams
            raw,caller_raw,graph_raw=held.read(),caller_held.read(),graph_held.read()
            if len(raw)!=EXPECTED_ENTRY["bytes"] or hashlib.sha256(raw).hexdigest()!=EXPECTED_ENTRY["sha256"]:
                raise ValueError("USER_CAPTURE_FIXED_BOOTSTRAP_BYTES_SHA_REQUIRED")
            actual_code_raw=str(node.Script).encode("utf-8")
            if actual_code_raw!=caller_raw:
                raise ValueError("USER_CAPTURE_ACTUAL_IN_MEMORY_CODE_DIFFERS_FROM_HELD_CALLER")
            def pairs(rows):
                result={}
                for key,value in rows:
                    if key in result:
                        raise ValueError("USER_CAPTURE_DUPLICATE_GRAPH_FIELD")
                    result[key]=value
                return result
            disk=json.loads(graph_raw,object_pairs_hook=pairs)
            disk_nodes={n["Id"]:n for n in disk["Nodes"]}
            if disk_nodes[NODE_GUID]["Code"].encode("utf-8")!=caller_raw:
                raise ValueError("USER_CAPTURE_DISK_PYTHON_CODE_DIFFERS_FROM_HELD_CALLER")
            _capture_action_from_code(disk_nodes[GATE_NODE]['Code'])
            if re.fullmatch(r"\s*[0-9]+\s*;\s*",disk_nodes[NONCE_NODE]["Code"]) is None:
                raise ValueError("USER_CAPTURE_DISK_INPUT_VALUES_ONLY_REQUIRED")
            def fixed_semantic_structure(profile):
                """Fixed graph semantics; actual GUID custody remains in the full profile.

                CodeBlock input edits regenerate ports/connectors. Their current GUIDs must
                still be unique and resolve to one exact owner/direction/index endpoint.
                Template-to-live comparison uses these endpoints for the two editable
                inputs. Each invocation still freezes and guards its full live GUID profile
                and CLR object ownership; the installed template is never rewritten.
                """
                nodes, port_endpoints, node_ids = [], {}, set()
                for original in profile["nodes"]:
                    identity = original["Id"]
                    if re.fullmatch(r"[0-9a-f]{32}", identity) is None or identity in node_ids:
                        raise ValueError("USER_CAPTURE_FIXED_DUPLICATE_OR_INVALID_NODE_GUID")
                    node_ids.add(identity)
                    row = {key: original[key] for key in ("Id", ("Concrete" + "Type"), "Engine", "code") if key in original}
                    for key, direction in (("inputs", "Input"), ("outputs", "Output")):
                        values = original[key]
                        row[key] = list(range(len(values)))
                        for index, port_id in enumerate(values):
                            if re.fullmatch(r"[0-9a-f]{32}", port_id) is None or port_id in port_endpoints:
                                raise ValueError("USER_CAPTURE_FIXED_DUPLICATE_OR_INVALID_PORT_GUID")
                            port_endpoints[port_id] = (identity, direction, index)
                    nodes.append(row)
                connectors, connector_ids, edges = [], set(), set()
                for original in profile["connectors"]:
                    identity = original["Id"]
                    if re.fullmatch(r"[0-9a-f]{32}", identity) is None or identity in connector_ids:
                        raise ValueError("USER_CAPTURE_FIXED_DUPLICATE_OR_INVALID_CONNECTOR_GUID")
                    connector_ids.add(identity)
                    if original["Start"] not in port_endpoints or original["End"] not in port_endpoints:
                        raise ValueError("USER_CAPTURE_FIXED_CONNECTOR_ENDPOINT_NOT_IN_GRAPH")
                    start, end = port_endpoints[original["Start"]], port_endpoints[original["End"]]
                    if start[1] != "Output" or end[1] != "Input":
                        raise ValueError("USER_CAPTURE_FIXED_CONNECTOR_DIRECTION_CHANGED")
                    edge = (start, end)
                    if edge in edges:
                        raise ValueError("USER_CAPTURE_FIXED_DUPLICATE_SEMANTIC_EDGE")
                    edges.add(edge)
                    connectors.append({"Start": list(start), "End": list(end)})
                return {"uuid": profile["uuid"], "run_type": profile["run_type"],
                        "nodes": sorted(nodes, key=lambda row: row["Id"]),
                        "connectors": sorted(connectors, key=lambda row: (row["Start"], row["End"]))}

            disk_profile={"uuid":disk["Uuid"],"run_type":disk["View"]["Dynamo"]["RunType"],
                "nodes":sorted([{k:n[k] for k in ("Id",("Concrete" + "Type"),"Engine") if k in n}|
                    {"inputs":[p["Id"] for p in n.get("Inputs",[])],"outputs":[p["Id"] for p in n.get("Outputs",[])],
                     "code":("HELD_CALLER" if n["Id"]==NODE_GUID else "USER_CAPTURE_ACTION" if n["Id"]==GATE_NODE else "USER_NONNEGATIVE_INTEGER" if n["Id"]==NONCE_NODE else n.get("Code"))}
                    for n in disk["Nodes"]],key=lambda n:n["Id"]),
                "connectors":sorted([{k:c[k] for k in ("Id","Start","End")} for c in disk["Connectors"]],key=lambda c:c["Id"])}
            semantic_profile=fixed_semantic_structure(disk_profile)
            observed_semantic_sha256=hashlib.sha256(json.dumps(semantic_profile,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")).hexdigest()
            workspace_diagnostics["fixed_disk_structure"]={"signature_kind":"fixed_node_type_code_and_port_endpoint_semantics/1.0",
                "expected_sha256":GRAPH_PROFILE_SHA256,"observed_sha256":observed_semantic_sha256,
                "actual_GUID_profile_sha256":hashlib.sha256(json.dumps(disk_profile,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode("utf-8")).hexdigest()}
            if observed_semantic_sha256!=GRAPH_PROFILE_SHA256:
                raise ValueError("USER_CAPTURE_FIXED_GRAPH_STRUCTURE_CHANGED")
            def guid(value):
                return str(value).replace("-","").lower()
            def live_fixed_structure(current, *, settlement_only=False):
                # Read the actual complete workspace each time, including every port
                # and both workspace/port connector inventories. UI is not authority.
                live_nodes=list(current.Nodes)
                identities=[guid(n.GUID) for n in live_nodes]
                if len(set(identities))!=len(identities):
                    raise ValueError("USER_CAPTURE_LIVE_DUPLICATE_NODE_GUID")
                if set(identities)!=set(disk_nodes):
                    raise ValueError("USER_CAPTURE_CURRENT_WORKSPACE_NODE_SET_CHANGED")
                actual_nodes=dict(zip(identities,live_nodes))
                node_rows,port_objects,port_owners,input_codes,actual_types=[],{},{},{},{}
                port_enum_reads={}
                for identity in sorted(actual_nodes):
                    actual,expected=actual_nodes[identity],disk_nodes[identity]
                    if not isinstance(actual,NodeModel):
                        raise ValueError("USER_CAPTURE_LIVE_NODE_MODEL_TYPE_REQUIRED:"+identity)
                    runtime_type=actual.GetType()
                    concrete=str(runtime_type.FullName)+", "+str(runtime_type.Assembly.GetName().Name)
                    if concrete!=expected[("Concrete" + "Type")]:
                        raise ValueError("USER_CAPTURE_LIVE_NODE_TYPE_CHANGED:"+identity)
                    actual_types[identity]=str(runtime_type.AssemblyQualifiedName)
                    row={"Id":identity,("Concrete" + "Type"):concrete}
                    if identity==NODE_GUID:
                        if not isinstance(actual,PythonNode) or str(actual.EngineName)!="CPython3":
                            raise ValueError("USER_CAPTURE_ACTUAL_CPYTHON3_PYTHON_NODE_REQUIRED")
                        if str(actual.Script).encode("utf-8")!=caller_raw:
                            raise ValueError("USER_CAPTURE_CURRENT_NODE_CODE_CHANGED")
                        row["Engine"],row["code"]=str(actual.EngineName),"HELD_CALLER"
                    elif isinstance(actual,CodeBlockNodeModel):
                        code=str(actual.Code)
                        if identity==GATE_NODE:
                            actual_action = _capture_action_from_code(code)
                            expected_action = False if settlement_only else IN[0]
                            if type(actual_action) is not type(expected_action) or actual_action != expected_action:
                                raise ValueError("USER_CAPTURE_LIVE_BOOLEAN_INPUT_CHANGED")
                            row["code"]="USER_CAPTURE_ACTION"
                            input_codes[identity]=code
                        elif identity==NONCE_NODE:
                            if re.fullmatch(r"\s*[0-9]+\s*;\s*",code) is None or int(code.strip().rstrip(";").strip())!=IN[1]:
                                raise ValueError("USER_CAPTURE_REGISTERED_INTEGER_INPUT_NODE_REQUIRED")
                            row["code"]="USER_NONNEGATIVE_INTEGER"
                            input_codes[identity]=code
                        else:
                            if code!=expected.get("Code"):
                                raise ValueError("USER_CAPTURE_LIVE_NONINPUT_CODE_CHANGED:"+identity)
                            row["code"]=code
                    else:
                        row["code"]=None
                    for collection,key,direction in ((actual.InPorts,"inputs","Input"),(actual.OutPorts,"outputs","Output")):
                        ports=list(collection)
                        expected_ports=[p["Id"] for p in expected.get("Inputs" if direction=="Input" else "Outputs",[])]
                        actual_ports=[guid(p.GUID) for p in ports]
                        editable_output=identity in (GATE_NODE,NONCE_NODE) and direction=="Output"
                        if len(actual_ports)!=len(expected_ports) or (not editable_output and actual_ports!=expected_ports):
                            raise ValueError("USER_CAPTURE_LIVE_PORT_IDS_CHANGED:"+identity+":"+direction)
                        row[key]=actual_ports
                        for index,port in enumerate(ports):
                            port_id=guid(port.GUID)
                            if not isinstance(port,PortModel) or str(port.GetType().FullName)!="Dynamo.Graph.Nodes.PortModel":
                                raise ValueError("USER_CAPTURE_LIVE_PORT_MODEL_TYPE_REQUIRED:"+port_id)
                            if port_id in port_objects:
                                raise ValueError("USER_CAPTURE_LIVE_DUPLICATE_PORT_GUID:"+port_id)
                            if not Object.ReferenceEquals(port.Owner,actual):
                                raise ValueError("USER_CAPTURE_LIVE_PORT_OWNER_CHANGED:"+port_id)
                            enum_read=read_port_type(port)
                            if enum_read["canonical_name"]!=direction or int(port.Index)!=index:
                                raise ValueError("USER_CAPTURE_LIVE_PORT_DIRECTION_OR_INDEX_CHANGED:"+port_id)
                            port_objects[port_id],port_owners[port_id]=port,(identity,direction,index)
                            port_enum_reads[port_id]=enum_read
                    node_rows.append(row)
                connectors=list(current.Connectors)
                connector_ids=[guid(c.GUID) for c in connectors]
                expected_connectors={c["Id"]:c for c in disk["Connectors"]}
                if len(set(connector_ids))!=len(connector_ids):
                    raise ValueError("USER_CAPTURE_LIVE_DUPLICATE_CONNECTOR_GUID")
                if len(connector_ids)!=len(expected_connectors):
                    raise ValueError("USER_CAPTURE_LIVE_CONNECTOR_SET_CHANGED")
                connector_objects=dict(zip(connector_ids,connectors))
                connector_rows,port_membership=[],{key:set() for key in port_objects}
                for identity in sorted(connector_objects):
                    actual=connector_objects[identity]
                    if not isinstance(actual,ConnectorModel) or str(actual.GetType().FullName)!="Dynamo.Graph.Connectors.ConnectorModel":
                        raise ValueError("USER_CAPTURE_LIVE_CONNECTOR_MODEL_TYPE_REQUIRED:"+identity)
                    start,end=guid(actual.Start.GUID),guid(actual.End.GUID)
                    if start not in port_objects or end not in port_objects or not Object.ReferenceEquals(actual.Start,port_objects[start]) or not Object.ReferenceEquals(actual.End,port_objects[end]):
                        raise ValueError("USER_CAPTURE_LIVE_CONNECTOR_PORT_IDENTITY_CHANGED:"+identity)
                    if port_owners[start][0] not in (GATE_NODE,NONCE_NODE):
                        expected=expected_connectors.get(identity)
                        if expected is None or start!=expected["Start"] or end!=expected["End"]:
                            raise ValueError("USER_CAPTURE_LIVE_CONNECTOR_ENDPOINTS_CHANGED:"+identity)
                    if port_owners[start][1]!="Output" or port_owners[end][1]!="Input":
                        raise ValueError("USER_CAPTURE_LIVE_CONNECTOR_DIRECTION_CHANGED:"+identity)
                    port_membership[start].add(identity)
                    port_membership[end].add(identity)
                    connector_rows.append({"Id":identity,"Start":start,"End":end})
                for port_id in sorted(port_objects):
                    attached=list(port_objects[port_id].Connectors)
                    attached_ids=[guid(c.GUID) for c in attached]
                    if len(set(attached_ids))!=len(attached_ids) or set(attached_ids)!=port_membership[port_id]:
                        raise ValueError("USER_CAPTURE_LIVE_PORT_CONNECTOR_MEMBERSHIP_CHANGED:"+port_id)
                    if any(not Object.ReferenceEquals(c,connector_objects[guid(c.GUID)]) for c in attached):
                        raise ValueError("USER_CAPTURE_LIVE_PORT_CONNECTOR_IDENTITY_CHANGED:"+port_id)
                run_type_read=read_workspace_run_type(current)
                profile={"uuid":str(current.Guid),"run_type":run_type_read["canonical_name"],"nodes":node_rows,"connectors":connector_rows}
                if fixed_semantic_structure(profile)!=semantic_profile:
                    raise ValueError("USER_CAPTURE_LIVE_FIXED_STRUCTURE_PROFILE_CHANGED")
                return profile,input_codes,actual_nodes,actual_types,{"RunType":run_type_read,"PortType_by_actual_port_guid":port_enum_reads}
            live_profile,live_input_codes,live_nodes,live_types,live_enum_reads=live_fixed_structure(workspace)
            graph_ref={"relative_path":GRAPH_RELATIVE,"bytes":len(graph_raw),"sha256":hashlib.sha256(graph_raw).hexdigest()}
            caller_ref={"relative_path":CALLER_RELATIVE,"bytes":len(caller_raw),"sha256":hashlib.sha256(caller_raw).hexdigest()}
            def guard(action, *, settlement_only=False):
                for candidate,stream,recorded in ((path,held,before),(caller_path,caller_held,caller_before),(graph,graph_held,graph_before)):
                    if signature(recorded)!=signature(os.fstat(stream.fileno())) or signature(recorded)!=signature(candidate.lstat()):
                        raise ValueError("USER_CAPTURE_RETAINED_SOURCE_OR_DISK_ARTIFACT_CHANGED")
                current=model.CurrentWorkspace
                if product_manual_action_identity(current)!=action:
                    raise ValueError("USER_CAPTURE_MANUAL_EVALUATION_IDENTITY_CHANGED")
                if not Object.ReferenceEquals(current,workspace):
                    raise ValueError("USER_CAPTURE_CURRENT_WORKSPACE_INSTANCE_CHANGED")
                workspace_diagnostics["latest_guard"]=observe_workspace(current,workspace)
                if current is None or str(current.Guid).replace("-","").lower()!=ENTRY_GUID.replace("-","") or str(current.FileName)!=str(graph) or canonical_run_type(current)!="Manual":
                    raise ValueError("USER_CAPTURE_ACTIVE_WORKSPACE_CHANGED")
                current_profile,current_input_codes,current_nodes,current_types,current_enum_reads=live_fixed_structure(current, settlement_only=settlement_only)
                workspace_diagnostics["latest_guard_enum_reads"]=current_enum_reads
                if current_types!=live_types or (not settlement_only and current_profile!=live_profile):
                    raise ValueError("USER_CAPTURE_LIVE_FIXED_STRUCTURE_CHANGED_DURING_INVOCATION")
                current_dependency = nonce_dependency(current_nodes[NODE_GUID])
                if settlement_only:
                    # live_fixed_structure still verifies all fixed semantics,
                    # noninput GUIDs/types and original object ownership. Only
                    # editable action output GUIDs may change for false control.
                    if not _settlement_inputs_match(current_input_codes, live_input_codes, current_dependency, dependency):
                        raise ValueError('USER_CAPTURE_SETTLEMENT_ONLY_FALSE_INPUT_CHANGE_REQUIRED')
                elif current_input_codes!=live_input_codes:
                    raise ValueError("USER_CAPTURE_LIVE_INPUT_CODE_CHANGED_DURING_INVOCATION")
                if current_dependency!=dependency:
                    raise ValueError("USER_CAPTURE_IN1_DEPENDENCY_CHANGED")
            guard = _ManualEvaluationGuard(guard, manual_action)
            guard.source_fd,guard.source_ref=held.fileno(),EXPECTED_ENTRY
            guard.caller_source_fd,guard.caller_ref=caller_held.fileno(),caller_ref
            guard.graph_ref=graph_ref
            guard.graph_artifact_fd,guard.graph_artifact_raw=graph_held.fileno(),graph_raw
            guard.execution_context={"entry_workspace_observation":workspace_diagnostics["initial"],"active_workspace_disk_artifact_ref":graph_ref,"workspace_guid":str(workspace.Guid),"python_node_guid":str(node.GUID),
                "executed_in_memory_node_code_ref":caller_ref,"actual_node_code_utf8":actual_code_raw.decode("utf-8"),"raw_code_terminal_LF_preserved":True,
                "actual_python_script_api":{"runtime_type":str(node.GetType().FullName),"assembly_qualified_type":str(node.GetType().AssemblyQualifiedName),"engine_name":str(node.EngineName),"property":"Script","serialized_field":"Code","script_raw_pin":{"bytes":len(actual_code_raw),"sha256":hashlib.sha256(actual_code_raw).hexdigest()}},
                "product_manual_action_identity":manual_action,"IN0_manual_gate":IN[0],"IN1_dependency":dependency,"disk_input_values_may_differ_from_live_inputs":True,
                "actual_live_fixed_structure_profile":live_profile,"actual_live_node_assembly_qualified_types":live_types,
                "actual_live_input_code_utf8":live_input_codes,"actual_typed_CLR_enum_reads":live_enum_reads,"live_structure_replayed_before_claim_and_each_guard":True,
                "actual_live_structure_counts":{"nodes":len(live_profile["nodes"]),"connectors":len(live_profile["connectors"]),"ports":sum(len(n["inputs"])+len(n["outputs"]) for n in live_profile["nodes"])},
                "fixed_graph_structure_sha256":GRAPH_PROFILE_SHA256,"fixed_graph_structure_signature_kind":"fixed_node_type_code_and_port_endpoint_semantics/1.0",
                "fixed_semantic_structure_profile":semantic_profile,"actual_disk_GUID_structure_profile":disk_profile,
                "input_edit_requires_normal_graph_save_before_Run_if_GUIDs_regenerated":False,
                "actual_disk_live_GUIDs_must_match":False,
                "noninput_port_and_connector_GUIDs_must_match":True,
                "live_GUID_profile_frozen_for_this_invocation":True,
                "caller_saved_graph":False,"caller_saved_RVT":False}
            guard()
            module=types.ModuleType("mas_reusable_user_capture_entry_r12")
            module.__file__=str(path)
            exec(compile(raw,str(path),"exec", dont_inherit=True),module.__dict__)
            guard.loaded_bootstrap=module
            guard.execution_context["executed_bootstrap_source_ref"]=dict(EXPECTED_ENTRY)
            guard.execution_context["product_manual_refresh"]=module._install_product_manual_refresh(
                model=model,workspace=workspace,node=node,source_guard=guard)
            guard()
            if type(IN[0]) is str and IN[0] == 'INDEPENDENT_NEW_CAPTURE':
                invocation,returned=dispatch_independent_product_registered_invocation(module,guard,IN[1],
                    path.parent/"outputs",caller_custody)
            else:
                invocation,returned=_dispatch_product_registered_invocation(module,guard,IN[1],IN[0],
                    path.parent/"outputs",caller_custody)
            operation_result=returned[1]
            guard()
            OUT=[[],returned[0],returned[1]]
    except Exception as error:
        import traceback
        OUT=[[],"User capture unavailable: "+str(error),{"status":"unavailable","reason":str(error),"first_rejection_diagnostic":str(error),"workspace_diagnostics":workspace_diagnostics,"traceback":traceback.format_exc(),
            "operation_returned_before_source_failure":operation_result,"clear_previous_heatmap":True,"automatic_retry":False}]
    if invocation is not None:
        try:
            OUT[2]["entry_invocation_completion"]=module._finish_invocation(invocation,OUT[2],
                caller_retained_streams_closed=bool(retained_streams) and all(s.closed for s in retained_streams))
        except Exception as error:
            OUT=[[],"User capture completion unavailable: "+str(error),{"status":"unavailable","reason":"USER_CAPTURE_COMPLETION_FAILED:"+str(error),
                "first_rejection_diagnostic":OUT[2].get("first_rejection_diagnostic",OUT[2].get("reason")),"operation_returned_before_completion_failure":OUT[2],"automatic_retry":False}]
