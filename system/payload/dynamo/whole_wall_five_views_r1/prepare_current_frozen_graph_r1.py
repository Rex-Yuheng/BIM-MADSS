"""Prepare a new disabled Manual graph; never alter R4 or the live R13 graph.

The pure helpers accept exact current owner/capture inputs. Writing is explicit,
create-only and stays in a new display-artifact directory. Preparation supplies
neither Root selection nor Host validation nor a scientific qualification.
"""
from __future__ import annotations
import copy
import hashlib
import json
from pathlib import Path
import re
import types
import uuid

TEMPLATE_REF = {"relative_path": ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/whole_wall_five_views_r1/MAS_Actual_Frozen_Whole_Wall_And_Four_Slots_R4_UNVALIDATED.dyn",
    "bytes": 18584, "sha256": "cbcd3072bfa72557a085fdf4e83686d9f06cdd23a83742aae342ab3d5121056d"}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def make_config(*, freeze_read, capture, owner_read_ref, capture_ref, registered_dimension_refs, consumer_source_ref, consumer):
    """Represent supplied identities only. No original-owner permission is created."""
    if freeze_read.get("schema_version") == "mas-eight-agent-frozen-five-view-read/1.0-source":
        return make_eight_agent_config(owner_read=freeze_read, capture=capture, owner_read_ref=owner_read_ref,
            capture_ref=capture_ref, registered_dimension_refs=registered_dimension_refs,
            consumer_source_ref=consumer_source_ref, consumer=consumer)
    actual, observed = freeze_read["actual_inputs"], capture["observation"]
    config = {"schema_version": consumer.CONFIG_SCHEMA,
        "freeze_binding": {key: freeze_read[key] for key in ("freeze_id", "input_sha256", "saved_record_sha256")},
        "scope": {key: actual[key] for key in consumer.SCOPE_KEYS},
        "component_instance_id": observed["native_association"]["observed_component_scope_id"],
        "capture_snapshot_identity": copy.deepcopy(capture["snapshot_identity"]),
        "slot_library_identities": {row["role"]: copy.deepcopy(row["library_identity"]) for row in observed["slot_bindings"]},
        "numeric_projection_sha256": freeze_read.get("numeric_projection", {}).get("projection_sha256"),
        "sources": {**copy.deepcopy(consumer.FIXED_SOURCES), "freeze_read": copy.deepcopy(owner_read_ref),
            "capture": copy.deepcopy(capture_ref), "registered_dimensions": copy.deepcopy(registered_dimension_refs)},
        "consumer_source_pin": copy.deepcopy(consumer_source_ref)}
    consumer.validate_config(config)
    return config


def ds_string(value):
    # Original R4 DesignScript escaping and 16-character chunks.
    return " + ".join(json.dumps(value[i:i+16], ensure_ascii=False) for i in range(0, len(value), 16)) + ";"


def make_eight_agent_config(*, owner_read, capture, owner_read_ref, capture_ref, registered_dimension_refs,
                           consumer_source_ref, consumer):
    """Exact existing Owner projection only; not a new current-input factory."""
    reference = owner_read["freeze_ref"]
    config = {"schema_version": consumer.EIGHT_CONFIG_SCHEMA,
        "freeze_binding": {"freeze_id": reference["freeze_id"], "input_sha256": reference["sha256"],
            "saved_record_sha256": reference["record_sha256"]},
        "scope": copy.deepcopy(owner_read["scope"]), "component_instance_id": owner_read["instance_refs"][0]["instance_id"],
        "capture_snapshot_identity": copy.deepcopy(capture["snapshot_identity"]),
        "slot_library_identities": {row["role"]: copy.deepcopy(row["library_identity"]) for row in owner_read["slots"]},
        "owner_projection_sha256": owner_read["projection_sha256"],
        "sources": {**{k: copy.deepcopy(v) for k, v in consumer.FIXED_SOURCES.items() if k != "component_view_source"},
            "eight_agent_view_source": copy.deepcopy(consumer.EIGHT_OWNER_SOURCE), "freeze_read": copy.deepcopy(owner_read_ref),
            "capture": copy.deepcopy(capture_ref), "registered_dimensions": copy.deepcopy(registered_dimension_refs)},
        "consumer_source_pin": copy.deepcopy(consumer_source_ref)}
    consumer.validate_config(config)
    return config


def build_graph(*, graph_template_raw, config, consumer_source_path, artifact_id, consumer):
    """Pure graph authoring. Original Python loader, nodes and connectors survive."""
    consumer.validate_config(config)
    need(type(artifact_id) is str and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", artifact_id), "CURRENT_GRAPH_EXPLICIT_ARTIFACT_ID_REQUIRED")
    need(type(consumer_source_path) is str and consumer_source_path.replace("\\", "/").endswith("/" + consumer.SOURCE_RELATIVE),
         "CURRENT_GRAPH_FIXED_CONSUMER_ORIGIN")
    need(len(graph_template_raw) == TEMPLATE_REF["bytes"] and digest(graph_template_raw) == TEMPLATE_REF["sha256"],
         "CURRENT_GRAPH_ORIGINAL_TEMPLATE_PIN_REQUIRED")
    graph = json.loads(graph_template_raw)
    graph["Uuid"] = str(uuid.uuid5(uuid.NAMESPACE_URL, "mas-current-capture-five-views:" + digest(canonical(config)) + ":" + artifact_id))
    graph["Name"] = "MAS_Current_Capture_Five_Views_" + artifact_id + "_UNVALIDATED"
    graph["Description"] = ("Explicit original-owner saved Path B freeze plus current R13 wall/capture. "
        "Complete solid and four representative exterior copies; original owner V/L/H only. "
        "Dimension/identity mismatch masks that slot and whole wall; no partial sum. "
        "Manual, disabled, Source candidate; no native validation or new qualification.")
    graph["Nodes"][0]["Code"] = "false;"
    graph["Nodes"][1]["Code"] = ds_string(consumer_source_path)
    graph["Nodes"][2]["Code"] = ds_string(config["consumer_source_pin"]["sha256"])
    graph["Nodes"][3]["Code"] = ds_string(canonical(config).decode("utf-8"))
    graph["View"]["Dynamo"]["RunType"] = "Manual"
    graph["View"]["Dynamo"]["HasRunWithoutCrash"] = False
    return graph


def prepare_current_frozen_graph(*, config, artifact_id):
    """Run only after exact current files are present in the selected runtime.

    The Root supplies/qualifies the Source and current packet. This function
    reads those explicit pins and authors new artifacts; it never fetches a
    packet, calls the Owner, captures Revit or sets a graph's enabled input.
    """
    source = Path(__file__).absolute()
    expected = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/dynamo/whole_wall_five_views_r1/prepare_current_frozen_graph_r1.py"
    parts = tuple(expected.split("/"))
    need(tuple(source.parts[-len(parts):]) == parts, "CURRENT_GRAPH_FIXED_GENERATOR_ORIGIN")
    workspace = source.parents[len(parts)-1]
    ref = config.get("consumer_source_pin") if type(config) is dict else None
    need(type(ref) is dict and ref.get("relative_path") == expected.rsplit("/", 1)[0] + "/current_capture_five_views_r1.py",
         "CURRENT_GRAPH_CONSUMER_PENDING")
    consumer_path = workspace / ref["relative_path"]
    # Bootstrap guard is the unchanged original retained-FD function in the
    # selected consumer. The generator itself must be selected/held by caller.
    from contextlib import ExitStack
    import os, stat
    for path in (consumer_path, *consumer_path.parents):
        info = os.lstat(path)
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0),
             "CURRENT_GRAPH_SOURCE_REPARSE_REFUSED")
    before = os.lstat(consumer_path)
    sig = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "CURRENT_GRAPH_SOURCE_SINGLE_LINK_REQUIRED")
    with consumer_path.open("rb") as source_handle, ExitStack() as held:
        first, raw = os.fstat(source_handle.fileno()), source_handle.read()
        need(sig(first) == sig(before) and len(raw) == ref["bytes"] and digest(raw) == ref["sha256"], "CURRENT_GRAPH_CONSUMER_SOURCE_PIN")
        consumer = types.ModuleType("mas_current_frozen_graph_consumer")
        consumer.__file__ = str(consumer_path)
        exec(compile(raw, str(consumer_path), "exec"), consumer.__dict__)
        template_raw = held.enter_context(consumer.retained(workspace / TEMPLATE_REF["relative_path"], TEMPLATE_REF))
        graph = build_graph(graph_template_raw=template_raw, config=config, consumer_source_path=str(consumer_path),
            artifact_id=artifact_id, consumer=consumer)
        with consumer.retained_plan(config) as (packet, layout):
            preparation = {"schema_version": "mas-current-capture-frozen-five-views-preparation/1.0-source",
                "status": "SOURCE_ARTIFACT_PREPARATION_NATIVE_UNVALIDATED", "freeze_binding": copy.deepcopy(config["freeze_binding"]),
                "capture_ref": copy.deepcopy(config["sources"]["capture"]), "scope": copy.deepcopy(config["scope"]),
                "component_instance_id": config["component_instance_id"], "native_run": False, "Root_selection_created": False,
                "panels": [{key: copy.deepcopy(row.get(key)) for key in ("role", "status", "V", "L", "H", "color", "reasons", "geometry_pin", "geometry_pointer")}
                    for row in packet["panels"]], "layout": copy.deepcopy(layout), "partial_sum_performed": False,
                "graph_enabled": False, "graph_run_type": "Manual", "Host_called": False, "Store_called": False,
                "Owner_called": False, "ENV_called": False, "LLM_called": False, "model_writes": 0, "RVT_saved": False}
            current_handle, current_path = os.fstat(source_handle.fileno()), os.lstat(consumer_path)
            need(sig(first) == sig(current_handle) == sig(current_path) and first.st_ctime_ns == current_handle.st_ctime_ns
                 and before.st_ctime_ns == current_path.st_ctime_ns, "CURRENT_GRAPH_RETAINED_CONSUMER_CHANGED")
            # Independent namespace, never old R4 or the current live R13 graph.
            output = source.parent / "current_capture_artifacts_r1" / artifact_id
            output.parent.mkdir(exist_ok=True)
            for path in (output.parent, *output.parent.parents):
                info = os.lstat(path)
                need(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0),
                     "CURRENT_GRAPH_OUTPUT_REPARSE_REFUSED")
            output.mkdir(exist_ok=False)
            files = {"config.json": canonical(config) + b"\n", graph["Name"] + ".dyn": json.dumps(graph, ensure_ascii=False, indent=2).encode("utf-8") + b"\n",
                "SOURCE_PREPARATION.json": canonical(preparation) + b"\n"}
            refs = []
            for name, body in files.items():
                path = output / name
                with path.open("xb") as stream:
                    need(stream.write(body) == len(body), "CURRENT_GRAPH_SHORT_WRITE")
                refs.append({"relative_path": path.relative_to(workspace).as_posix(), "bytes": len(body), "sha256": digest(body)})
            return {"preparation": preparation, "artifact_refs": refs}
