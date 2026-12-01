"""Actual typed R13 Host checks over the selected unified graph's identities."""
import hashlib
import json
import os
from pathlib import Path
import stat


def need(value, reason):
    if not value:
        raise ValueError(reason)


def signature(value):
    return value.st_dev, value.st_ino, value.st_nlink, value.st_size, value.st_mtime_ns


def native_types():
    global clr, Object, Convert, PythonNode, CodeBlockNodeModel, NodeModel, PortModel, PortType, HomeWorkspaceModel, RunSettings, RunType, ConnectorModel
    import clr
    clr.AddReference("DynamoRevitDS")
    clr.AddReference("PythonNodeModels")
    from System import Object, Convert
    from PythonNodeModels import PythonNode
    from Dynamo.Graph.Nodes import CodeBlockNodeModel, NodeModel, PortModel, PortType
    from Dynamo.Graph.Connectors import ConnectorModel
    from Dynamo.Graph.Workspaces import HomeWorkspaceModel
    from Dynamo.Models import RunSettings, RunType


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

def product_manual_action_identity(actual):
            # Typed public workspace/process state. The current Manual or
            # registered ExternalEvent context supplies action authority.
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


class NativeGuard:
    def _retained_process_identity(self):
        from System.Diagnostics import Process
        from System.Runtime.CompilerServices import RuntimeHelpers
        process=Process.GetCurrentProcess()
        try:
            return {'process_id':int(process.Id),'process_start_ticks':int(process.StartTime.ToUniversalTime().Ticks),
                'workspace_runtime_hash':int(RuntimeHelpers.GetHashCode(self.workspace))}
        finally:
            process.Dispose()

    def current_host_action_identity(self):
        """Only the exact managed ExternalEvent extends the registered Manual entry."""
        from Mas.ProjectClientLifecycle import PersistentNativeClient, NativeClientStartup
        request=PersistentNativeClient.CurrentAction
        document=self.manager.CurrentDBDocument
        if request is None and not (document is not None and NativeClientStartup.IsCurrent(str(self.workspace.Guid),
                str(document.ProjectInformation.UniqueId))):
            current=product_manual_action_identity(self.workspace)
            need(current==self.manual_action and current['process_id']==os.getpid(),
                 'UNIFIED_HOST_ACTUAL_MANUAL_ACTION_CHANGED')
            return {'api_context':'dynamo_manual','manual_action_identity':dict(current)}
        current=self._retained_process_identity()
        need(all(current[key]==self.manual_action[key] for key in current) and current['process_id']==os.getpid(),
             'REGISTERED_EXTERNAL_ACTION_HOST_IDENTITY_REFUSED')
        if request is None:
            return {'api_context':'registered_revit_startup_event','manual_action_identity':dict(self.manual_action)}
        PersistentNativeClient.AssertCurrentAction(request)
        need(document is not None and str(request.WorkspaceId).lower()==str(self.workspace.Guid).lower() and
             str(request.DocumentId)==str(document.ProjectInformation.UniqueId) and
             str(request.ClientId)==str(request.WorkspaceId)+':'+str(request.DocumentId),
             'EXTERNAL_EVENT_EXACT_REGISTERED_WORKSPACE_AND_DOCUMENT_REQUIRED')
        facade=('preview_facades','capture_facades','facade_scope')
        need(bool(str(request.CommandId)) and str(request.Action) in
             ('preview_scope','capture_model',*facade,'import_zip','existing_library','path_a','path_b','read_saved') and
             (str(request.Scope)=='building_facades' if str(request.Action) in facade else
              str(request.Scope) in ('selected_elements','entire_building')),
             'EXPLICIT_REGISTERED_EXTERNAL_ACTION_REQUIRED')
        return {'api_context':'registered_revit_external_event', **current,
            'workspace_id':str(request.WorkspaceId),'document_id':str(request.DocumentId),
            'client_id':str(request.ClientId),'command_id':str(request.CommandId),
            'action':str(request.Action),'scope':str(request.Scope),'native_revision':int(request.NativeRevision)}

    def refresh_manual_entry(self):
        """Observe an actual advancing Manual Run; retain the same Source and original work."""
        from Mas.ProjectClientLifecycle import PersistentNativeClient
        need(PersistentNativeClient.CurrentAction is None,'MANUAL_REFRESH_IS_NOT_AN_EXTERNAL_ACTION')
        self.original()
        current=product_manual_action_identity(self.workspace)
        need(all(current[key]==self.manual_action[key] for key in
            ('process_id','process_start_ticks','workspace_runtime_hash'))
            and current['evaluation_count']>=self.manual_action['evaluation_count'],
            'REGISTERED_MANUAL_IDENTITY_FORGERY_OR_ROLLBACK_REFUSED')
        need(self.observe()==self.profile,'UNIFIED_HOST_LIVE_STRUCTURE_CHANGED_DURING_ENTRY')
        self.manual_action=current
        self.execution_context['product_manual_action_identity']=dict(current)
        self()

    def verify_external_action(self, request):
        from Mas.ProjectClientLifecycle import PersistentNativeClient
        PersistentNativeClient.AssertCurrentAction(request)
        need(str(request.WorkspaceId).lower() == str(self.workspace.Guid).lower()
             and str(request.DocumentId) == str(self.manager.CurrentDBDocument.ProjectInformation.UniqueId),
             'EXTERNAL_EVENT_EXACT_REGISTERED_WORKSPACE_AND_DOCUMENT_REQUIRED')
        self()

    def __init__(self, session, metadata, loaded_bootstrap):
        native_types()
        import clr
        clr.AddReference("RevitServices")
        from RevitServices.Persistence import DocumentManager
        from Dynamo.Applications import DynamoRevit
        self.original, self.session, self.metadata = session.source_guard, session, metadata
        self.root, self.streams, self.native_handles, self.closed = session.root, [], {}, False
        self.model = DynamoRevit.RevitDynamoModel
        self.manager = DocumentManager.Instance
        self.workspace = self.model.CurrentWorkspace if self.model is not None else None
        need(isinstance(self.workspace, HomeWorkspaceModel), "UNIFIED_HOST_TYPED_HOME_WORKSPACE_REQUIRED")
        expected = metadata["graph"]
        self.graph_path, self.caller_path = session.resolve_path(expected["relative_path"]), session.resolve_path(expected["caller_relative_path"])
        need(Path(str(self.workspace.FileName)).resolve() == self.graph_path.resolve(), "UNIFIED_HOST_SELECTED_GRAPH_PATH_REQUIRED")
        need(str(self.workspace.Guid).lower() == expected["workspace_guid"].lower() and canonical_run_type(self.workspace) == "Manual",
             "UNIFIED_HOST_SELECTED_MANUAL_WORKSPACE_REQUIRED")
        try:
            for path in (self.caller_path, self.graph_path):
                for part in (path, *path.parents):
                    value = part.lstat()
                    need(not part.is_symlink() and not getattr(value, "st_file_attributes", 0) & 0x400, "UNIFIED_HOST_SOURCE_REPARSE_REFUSED")
                before = path.lstat()
                need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "UNIFIED_HOST_SOURCE_SINGLE_FILE_REQUIRED")
                stream = path.open("rb")
                self.streams.append((path, stream, signature(before)))
                self.native_handles[str(path)] = session.inputs_module._native(stream.fileno())
            self.caller_raw, self.graph_artifact_raw = [stream.read() for _, stream, _ in self.streams]
            def pairs(rows):
                value = {}
                for key, entry in rows:
                    need(key not in value, "UNIFIED_HOST_DUPLICATE_GRAPH_FIELD")
                    value[key] = entry
                return value
            self.graph = json.loads(self.graph_artifact_raw.decode("utf-8"), object_pairs_hook=pairs)
            need(self.graph["Uuid"].lower() == expected["workspace_guid"].lower() and self.graph["View"]["Dynamo"]["RunType"] == "Manual", "UNIFIED_HOST_DISK_GRAPH_IDENTITY_REQUIRED")
            self.node = next((node for node in self.workspace.Nodes if str(node.GUID).replace("-", "").lower() == expected["python_node_guid"].replace("-", "").lower()), None)
            need(isinstance(self.node, PythonNode) and str(self.node.EngineName) == "CPython3", "UNIFIED_HOST_ACTUAL_PYTHON_NODE_REQUIRED")
            need(str(self.node.Script).encode("utf-8") == self.caller_raw, "UNIFIED_HOST_EXECUTED_NODE_DIFFERS_FROM_RETAINED_CALLER")
            disk_node = next(row for row in self.graph["Nodes"] if row["Id"] == expected["python_node_guid"])
            need(disk_node["Code"].encode("utf-8") == self.caller_raw, "UNIFIED_HOST_DISK_NODE_DIFFERS_FROM_RETAINED_CALLER")
            self.source_fd = self.original.source_fd
            self.source_ref = dict(getattr(self.original, "source_ref", {}))
            need(set(self.source_ref) == {"relative_path", "bytes", "sha256"}
                 and session.resolve_path(self.source_ref) == Path(loaded_bootstrap.__file__)
                 and self.source_ref["bytes"] == os.fstat(self.source_fd).st_size,
                 "UNIFIED_HOST_HELD_BOOTSTRAP_SOURCE_REF_REQUIRED")
            session.reader.read(self.source_ref)
            self.caller_source_fd = self.streams[0][1].fileno()
            self.graph_artifact_fd = self.streams[1][1].fileno()
            self.caller_ref = {"relative_path": expected["caller_relative_path"], "bytes": len(self.caller_raw), "sha256": hashlib.sha256(self.caller_raw).hexdigest()}
            self.graph_ref = {"relative_path": expected["relative_path"], "bytes": len(self.graph_artifact_raw), "sha256": hashlib.sha256(self.graph_artifact_raw).hexdigest()}
            self.loaded_bootstrap = loaded_bootstrap
            self.manual_action = product_manual_action_identity(self.workspace)
            self.profile = self.observe()
            self.execution_context = {"workspace_guid": str(self.workspace.Guid), "python_node_guid": str(self.node.GUID),
                "product_manual_action_identity": self.manual_action, "active_workspace_disk_artifact_ref": self.graph_ref,
                "actual_node_code_utf8": self.caller_raw.decode("utf-8"), "executed_in_memory_node_code_ref": self.caller_ref,
                "actual_live_fixed_structure_profile": self.profile, "actual_typed_CLR_enum_reads": {"RunType": read_workspace_run_type(self.workspace)},
                "caller_saved_graph": False, "caller_saved_RVT": False}
            self()
        except BaseException:
            self.close()
            raise

    def observe(self):
        expected = self.metadata["graph"]
        current = self.model.CurrentWorkspace
        need(Object.ReferenceEquals(current, self.workspace) and str(current.Guid).lower() == expected["workspace_guid"].lower() and canonical_run_type(current) == "Manual", "UNIFIED_HOST_CURRENT_WORKSPACE_CHANGED")
        need(Path(str(current.FileName)).resolve() == self.graph_path.resolve(), "UNIFIED_HOST_CURRENT_GRAPH_PATH_CHANGED")
        disk_nodes = {row["Id"]: row for row in self.graph["Nodes"]}
        nodes = list(current.Nodes)
        need(len(nodes) == len(disk_nodes), "UNIFIED_HOST_NODE_INVENTORY_CHANGED")
        live, port_owners, ports, snapshots = {}, {}, {}, []
        editable = set(expected["editable_input_node_guids"])
        # Selection preview nodes (three-way link) change with every Revit selection; their
        # code is not part of the fixed profile, their identity, type, ports and wiring are.
        preview = set(expected.get("selection_preview_node_guids", []))
        for node in nodes:
            identity = str(node.GUID).replace("-", "").lower()
            need(identity in disk_nodes and identity not in live and isinstance(node, NodeModel), "UNIFIED_HOST_NODE_IDENTITY_CHANGED")
            definition = disk_nodes[identity]
            need(str(node.GetType().FullName) == definition["ConcreteType"].split(",")[0], "UNIFIED_HOST_NODE_CLR_TYPE_CHANGED")
            row = {"node_id": identity, "type": str(node.GetType().AssemblyQualifiedName), "inputs": [], "outputs": []}
            if isinstance(node, PythonNode):
                need(identity == expected["python_node_guid"] and str(node.EngineName) == "CPython3" and str(node.Script).encode("utf-8") == self.caller_raw, "UNIFIED_HOST_CURRENT_EXECUTED_PYTHON_CHANGED")
            elif isinstance(node, CodeBlockNodeModel):
                if identity not in preview:
                    row["code"] = str(node.Code)
                if identity not in editable:
                    need(str(node.Code) == definition["Code"], "UNIFIED_HOST_FIXED_CODEBLOCK_CHANGED")
            elif str(node.GetType().FullName) == "CoreNodeModels.Input.BoolSelector":
                prop = node.GetType().GetProperty("Value")
                getter = None if prop is None else prop.GetGetMethod()
                need(prop is not None and str(prop.PropertyType.FullName) == "System.Boolean"
                     and getter is not None and getter.IsPublic and not getter.IsStatic,
                     "UNIFIED_HOST_BOOLEAN_INPUT_TYPED_VALUE_REQUIRED")
                row["value"] = bool(prop.GetValue(node))
                if identity not in editable:
                    need(row["value"] == definition["InputValue"], "UNIFIED_HOST_FIXED_BOOLEAN_CHANGED")
            for field, direction in (("inputs", "Input"), ("outputs", "Output")):
                values = list(node.InPorts if field == "inputs" else node.OutPorts)
                serialized = definition["Inputs" if field == "inputs" else "Outputs"]
                need(len(values) == len(serialized), "UNIFIED_HOST_PORT_COUNT_CHANGED")
                for index, port in enumerate(values):
                    identity_port = str(port.GUID).replace("-", "").lower()
                    need(isinstance(port, PortModel) and Object.ReferenceEquals(port.Owner, node) and int(port.Index) == index and read_port_type(port)["canonical_name"] == direction and identity_port not in ports, "UNIFIED_HOST_PORT_TYPED_OWNERSHIP_CHANGED")
                    if identity not in editable:
                        need(identity_port == serialized[index]["Id"], "UNIFIED_HOST_FIXED_PORT_IDENTITY_CHANGED")
                    row[field].append(identity_port)
                    port_owners[identity_port], ports[identity_port] = (identity, direction, index), port
            live[identity] = node
            snapshots.append(row)
        disk_ports = {p["Id"]: (row["Id"], direction, index) for row in self.graph["Nodes"] for field, direction in (("Inputs", "Input"), ("Outputs", "Output")) for index, p in enumerate(row.get(field, []))}
        expected_edges = sorted((disk_ports[row["Start"]], disk_ports[row["End"]]) for row in self.graph["Connectors"])
        actual_edges, connectors, memberships = [], {}, {key: set() for key in ports}
        for connector in current.Connectors:
            identity = str(connector.GUID).replace("-", "").lower()
            need(isinstance(connector, ConnectorModel) and identity not in connectors, "UNIFIED_HOST_CONNECTOR_TYPED_IDENTITY_CHANGED")
            start, end = str(connector.Start.GUID).replace("-", "").lower(), str(connector.End.GUID).replace("-", "").lower()
            need(start in ports and end in ports and Object.ReferenceEquals(connector.Start, ports[start]) and Object.ReferenceEquals(connector.End, ports[end]), "UNIFIED_HOST_CONNECTOR_ACTUAL_PORT_CHANGED")
            need(port_owners[start][1] == "Output" and port_owners[end][1] == "Input", "UNIFIED_HOST_CONNECTOR_DIRECTION_CHANGED")
            actual_edges.append((port_owners[start], port_owners[end]))
            memberships[start].add(identity);memberships[end].add(identity);connectors[identity] = connector
        need(sorted(actual_edges) == expected_edges, "UNIFIED_HOST_CONNECTOR_SEMANTICS_CHANGED")
        for identity, port in ports.items():
            attached = list(port.Connectors)
            need({str(row.GUID).replace("-", "").lower() for row in attached} == memberships[identity] and len(attached) == len(memberships[identity]) and all(Object.ReferenceEquals(row, connectors[str(row.GUID).replace("-", "").lower()]) for row in attached), "UNIFIED_HOST_PORT_CONNECTOR_MEMBERSHIP_CHANGED")
        return {"nodes": sorted(snapshots, key=lambda row: row["node_id"]), "connectors": sorted((key, str(value.Start.GUID), str(value.End.GUID)) for key, value in connectors.items())}

    def validate_custody(self):
        """Source/process/retained-object integrity only; grants no API action."""
        need(not self.closed, "UNIFIED_HOST_GUARD_CLOSED")
        self.original()
        for path, stream, before in self.streams:
            need(signature(os.fstat(stream.fileno())) == signature(path.lstat()) == before
                 and self.session.inputs_module._native(stream.fileno()) == self.native_handles[str(path)], "UNIFIED_HOST_RETAINED_CALLER_OR_GRAPH_CHANGED")
        current=self._retained_process_identity()
        need(all(current[key]==self.manual_action[key] for key in current) and current['process_id']==os.getpid(),
             'UNIFIED_HOST_CUSTODY_PROCESS_OR_WORKSPACE_CHANGED')

    def __call__(self):
        self.validate_custody()
        action=self.current_host_action_identity()
        # An active retained graph must still match its registered structure.
        # A managed document action has independent API authority after the graph closes.
        if action['api_context']=='dynamo_manual' or Object.ReferenceEquals(self.model.CurrentWorkspace,self.workspace):
            need(self.observe() == self.profile, "UNIFIED_HOST_LIVE_STRUCTURE_CHANGED_DURING_ENTRY")
        need(self.current_host_action_identity()==action,'UNIFIED_HOST_CURRENT_ACTION_CHANGED_DURING_VALIDATION')
        self.execution_context['current_host_action_identity']=action

    def close(self):
        for _, stream, _ in reversed(self.streams):
            stream.close()
        self.closed = True
