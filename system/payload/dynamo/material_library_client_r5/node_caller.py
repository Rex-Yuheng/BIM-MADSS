# Manual GET-only R5 result client. IN[1] identifies one UI invocation; it never authorizes execution.
import hashlib, os, stat, types
from pathlib import Path
EXPECTED_SHA = 'f5f4ca2c353431517860595afab562bb85ac0d00a9989e62dffa370b847034ce'
EXPECTED_BYTES = 33381
EXPECTED_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/bootstrap.py'
EXPECTED_GRAPH = 'MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn'
if IN[0] is not True:
    OUT = [[], "NOT_STARTED | Manual / enable explicitly", {"status":"NOT_STARTED"}]
else:
    operation_result = None
    try:
        import clr
        clr.AddReference("DynamoRevitDS")
        from Dynamo.Applications import DynamoRevit
        from System import Object
        model = DynamoRevit.RevitDynamoModel
        if model is None or model.CurrentWorkspace is None:
            raise ValueError("CLIENT_CURRENT_DYNAMO_WORKSPACE_REQUIRED")
        graph = Path(str(model.CurrentWorkspace.FileName))
        if not graph.is_absolute():
            raise ValueError("CLIENT_OPEN_INSTALLED_NAMED_GRAPH_REQUIRED")
        root = graph.parents[5]
        allowed_graphs = ('.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/material_library_client_r5/MAS_Selected_Wall_Result_Client_R5_UNVALIDATED.dyn',)
        if graph.relative_to(root).as_posix() not in allowed_graphs:
            raise ValueError("CLIENT_OPEN_INSTALLED_NAMED_GRAPH_REQUIRED")
        path = root / EXPECTED_RELATIVE
        caller_path = path.with_name("node_caller.py")
        workspace = model.CurrentWorkspace
        actual_nodes = [node for node in workspace.Nodes if str(node.GUID).replace("-", "").lower() == "1a68b58dfc3f44ee926b1d6ed56a784c"]
        if len(actual_nodes) != 1 or str(actual_nodes[0].EngineName) != "CPython3":
            raise ValueError("CLIENT_ACTUAL_CPYTHON_NODE_REQUIRED")
        actual_node = actual_nodes[0]
        if path.relative_to(root).as_posix() != EXPECTED_RELATIVE:
            raise ValueError("CLIENT_FIXED_INSTALLED_SOURCE_LOCATION_REQUIRED")
        for part in (path, *path.parents):
            s = part.lstat()
            if part.is_symlink() or getattr(s,"st_file_attributes",0) & 0x400:
                raise ValueError("CLIENT_SOURCE_REPARSE_REFUSED")
        for candidate in (caller_path, graph):
            for part in (candidate, *candidate.parents):
                state = part.lstat()
                if part.is_symlink() or getattr(state, "st_file_attributes", 0) & 0x400:
                    raise ValueError("CLIENT_SOURCE_REPARSE_REFUSED")
            state = candidate.lstat()
            if not stat.S_ISREG(state.st_mode) or state.st_nlink != 1:
                raise ValueError("CLIENT_SOURCE_SINGLE_HARDLINK_REQUIRED")
        before = path.lstat()
        caller_before, graph_before = caller_path.lstat(), graph.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("CLIENT_SOURCE_SINGLE_HARDLINK_REQUIRED")
        signature = lambda s:(s.st_dev,s.st_ino,s.st_nlink,s.st_size,s.st_mtime_ns)
        with path.open("rb") as held, caller_path.open("rb") as caller_held, graph.open("rb") as graph_held:
            raw, caller_raw, graph_raw = held.read(), caller_held.read(), graph_held.read()
            if str(actual_node.Script).encode("utf-8") != caller_raw:
                raise ValueError("CLIENT_ACTUAL_NODE_CODE_DIFFERS_FROM_RETAINED_CALLER")
            if len(raw)!=EXPECTED_BYTES or hashlib.sha256(raw).hexdigest()!=EXPECTED_SHA:
                raise ValueError("CLIENT_FIXED_BOOTSTRAP_BYTES_SHA_REQUIRED")
            def guard():
                for candidate, stream, recorded in ((path, held, before), (caller_path, caller_held, caller_before), (graph, graph_held, graph_before)):
                    if signature(recorded) != signature(os.fstat(stream.fileno())) or signature(recorded) != signature(candidate.lstat()):
                        raise ValueError("CLIENT_GRAPH_RETAINED_BOOTSTRAP_CHANGED")
                if not Object.ReferenceEquals(model.CurrentWorkspace, workspace) or str(actual_node.Script).encode("utf-8") != caller_raw:
                    raise ValueError("CLIENT_ACTUAL_NODE_OR_WORKSPACE_CHANGED")
            guard.source_fd = held.fileno()
            guard.source_ref = {"relative_path":EXPECTED_RELATIVE,"bytes":EXPECTED_BYTES,"sha256":EXPECTED_SHA}
            module = types.ModuleType("mas_selected_wall_read_client_entry_r5")
            module.__file__ = str(path)
            exec(compile(raw,str(path),"exec", dont_inherit=True),module.__dict__)
            guard.loaded_bootstrap = module
            guard.caller_ref = {"relative_path":caller_path.relative_to(root).as_posix(), "bytes":len(caller_raw), "sha256":hashlib.sha256(caller_raw).hexdigest()}
            guard.graph_ref = {"relative_path":graph.relative_to(root).as_posix(), "bytes":len(graph_raw), "sha256":hashlib.sha256(graph_raw).hexdigest()}
            OUT = module.in_dynamo(enabled=True,source_guard=guard,invocation={"graph_relative":graph.relative_to(root).as_posix(),"node_id":'1a68b58dfc3f44ee926b1d6ed56a784c',"nonce":IN[1]})
            operation_result = OUT[2]
            guard()
    except Exception as error:
        import traceback
        OUT = [[],"Selected-wall entry unavailable: "+str(error),{"status":"unavailable","reason":str(error),
            "traceback":traceback.format_exc(),"clear_previous_heatmap":True,
            "operation_returned_before_source_failure":operation_result}]
