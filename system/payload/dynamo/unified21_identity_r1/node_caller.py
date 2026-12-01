EXPECTED_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/unified21_identity_r1/bootstrap.py'
GRAPH_RELATIVE = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/unified21_identity_r1/graph.dyn'
BOOTSTRAP_HASH_INPUT_NODE = 'b66c1d32698a443a9ab3101f48950db1'
# Explicit engineering operation. Source and local issued inputs stay held.
import hashlib, json, os, stat, types
from pathlib import Path
import traceback
import uuid

def connection_failure(error):
    """Keep the CLR invocation chain and the Python frames without frame locals."""
    result, pending, seen = [], [error], set()
    while pending and len(result) < 12:
        exc = pending.pop()
        if exc is None or id(exc) in seen:
            continue
        seen.add(id(exc))
        clr_type = getattr(exc, 'GetType', None)
        frames = traceback.extract_tb(getattr(exc, '__traceback__', None), limit=-12)
        result.append({
            'type': str(clr_type().FullName) if callable(clr_type) else type(exc).__name__,
            'message': str(getattr(exc, 'Message', None) or exc)[:2048],
            'python_frames': [[frame.filename, frame.lineno, frame.name] for frame in frames],
            'managed_stack': str(getattr(exc, 'StackTrace', None) or '')[:8192],
        })
        pending.extend([getattr(exc, '__cause__', None) or getattr(exc, '__context__', None),
                        getattr(exc, 'InnerException', None)])
    return result

def connection_log(stage, error=None, detail=None):
    """Record before OUT conversion. Diagnostic I/O must not change the operation."""
    try:
        record = {'run': diagnostic_id, 'pid': os.getpid(), 'stage': stage}
        if error is not None:
            record['exceptions'] = connection_failure(error)
        if detail is not None:
            record['detail'] = str(detail)[:2048]
        message = json.dumps(record, ensure_ascii=True, separators=(',', ':'))
        try:
            from Dynamo.Applications import DynamoRevit
            DynamoRevit.RevitDynamoModel.Logger.Log('MAS connection ' + message)
        except Exception:
            if error is not None or detail is not None:
                import tempfile
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', prefix='MAS-Dynamo-connection-',
                                                 suffix='.json', delete=False) as log:
                    log.write(message)
    except Exception:
        pass

EXPECTED_SHA = '045c76646df7803a8c16c7ab0e4e8734b060020d8fd4bf5924592025f37c3041'
EXPECTED_BYTES = 137165
operation = "model_tools" if IN[0] is True else "not_started" if IN[0] is False else str(IN[0])
if operation == "not_started":
    OUT = [[], ["NOT_STARTED | select an operation and use Manual Run"], {"status": "NOT_STARTED"}]
else:
    operation_result = None
    diagnostic_id = uuid.uuid4().hex
    stage = 'graph_entry'
    try:
        connection_log(stage)
        if str(IN[2]) != EXPECTED_SHA:
            raise ValueError("FIXED_BOOTSTRAP_SHA_REQUIRED")
        import clr
        clr.AddReference("DynamoRevitDS")
        from Dynamo.Applications import DynamoRevit
        workspace = DynamoRevit.RevitDynamoModel.CurrentWorkspace
        graph_path = Path(str(workspace.FileName))
        if not graph_path.is_absolute():
            raise ValueError("INSTALLED_GRAPH_ABSOLUTE_PATH_REQUIRED")
        if graph_path.name == "MAS Assessment.dyn" and graph_path.parent.name == "dynamo":
            runtime_root = graph_path.parent.parent
        elif graph_path.name == "graph.dyn" and graph_path.parent.name == "unified21_identity_r1" and graph_path.parent.parent.name == "dynamo":
            runtime_root = graph_path.parent.parent.parent
        else:
            raise ValueError("SELECTED_PUBLIC_OR_EXISTING_GRAPH_PATH_REQUIRED")
        stage = 'verify_bootstrap'
        path = runtime_root / "dynamo/unified21_identity_r1/bootstrap.py"
        if str(IN[1]) != "installed" and Path(str(IN[1])) != path:
            raise ValueError("INSTALLED_GRAPH_BOOTSTRAP_LOCATION_MISMATCH")
        for part in (path, *path.parents):
            value = part.lstat()
            if part.is_symlink() or getattr(value, "st_file_attributes", 0) & 0x400:
                raise ValueError("SOURCE_REPARSE_REFUSED")
        signature = lambda s: (s.st_dev, s.st_ino, s.st_nlink, s.st_size, s.st_mtime_ns)
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("SOURCE_SINGLE_HARDLINK_REQUIRED")
        held=path.open("rb")
        guard=None
        try:
            source = held.read()
            if len(source) != EXPECTED_BYTES or hashlib.sha256(source).hexdigest() != EXPECTED_SHA:
                raise ValueError("BOOTSTRAP_ORIGINAL_BYTES_SHA_MISMATCH")
            def guard(_held=held,_before=before,_path=path,_signature=signature):
                if _signature(_before) != _signature(os.fstat(_held.fileno())) or _signature(_before) != _signature(_path.lstat()):
                    raise ValueError("RETAINED_BOOTSTRAP_PATH_OR_FILE_CHANGED")
            guard.source_fd = held.fileno()
            guard.source_ref = {"relative_path": EXPECTED_RELATIVE, "bytes": len(source), "sha256": EXPECTED_SHA}
            guard.runtime_root = runtime_root
            guard.release_source=held.close
            guard()
            module = types.ModuleType("mas_new_project_material_entry_r5")
            module.__file__ = str(path)
            exec(compile(source, str(path), "exec"), module.__dict__)
            guard.loaded_bootstrap = module
            stage = 'open_connection'
            guard.connection_log = connection_log
            OUT = module.run(operation=operation, request_json=str(IN[3]), source_guard=guard)
            operation_result = OUT[2] if len(OUT) == 3 else OUT[1]
            guard()
            connection_log('return_to_dynamo')
        finally:
            if guard is None or not getattr(guard,'persistent_source_owned',False):held.close()
    except Exception as error:
        connection_log(stage, error)
        OUT = [[], ["ENTRY unavailable: " + str(error)], {"status": "unavailable", "reason": str(error),
            "traceback": traceback.format_exc(), "native_error_effects": getattr(error, "effects", None), "operation_returned_before_source_failure": operation_result, "model_changes_committed": operation_result.get("model_changes_committed", "unknown_if_operation_started") if isinstance(operation_result, dict) else "unknown_if_operation_started", "old_capture_reused": False}]
