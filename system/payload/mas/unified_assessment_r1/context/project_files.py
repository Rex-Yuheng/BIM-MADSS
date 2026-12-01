"""Explicit PDF/IFC intake in the existing project asset store.

Uploaded documents are source material, never executable instructions or
automatically admitted scientific input. No assessment cycle runs here.
"""
import asyncio
import copy
import hashlib
import json
from pathlib import Path

from fastapi import File, HTTPException, Request, UploadFile

from .context_api import request_context

MAX_FILE_BYTES = 128 * 1024 * 1024
SCHEMA = "mas-project-files/1.0"


def scope(context):
    if not context.get("original_store_persisted") or not context.get("revision_id"):
        raise HTTPException(409, "SAVE_PROJECT_CONTEXT_BEFORE_UPLOAD")
    return {key: context[key] for key in ("project_id", "assessment_session_id")}


def current_files(runtime, context):
    identity = scope(context)
    return [row for row in runtime.state.get("files", [])
            if row.get("project_scope") == identity]


def check_content(name, raw):
    suffix = Path(name).suffix.lower()
    if suffix not in (".pdf", ".ifc"):
        raise HTTPException(415, "ONLY_PDF_AND_IFC_SUPPORTED")
    if not raw or len(raw) > MAX_FILE_BYTES:
        raise HTTPException(413, "EMPTY_OR_OVERSIZED_PROJECT_FILE")
    if (suffix == ".pdf" and not raw.lstrip().startswith(b"%PDF-")) or (
            suffix == ".ifc" and b"ISO-10303-21;" not in raw[:1024]):
        raise HTTPException(422, "FILE_CONTENT_DOES_NOT_MATCH_FORMAT")
    return suffix


def parse_file(path, raw, suffix):
    if suffix == ".pdf":
        import pymupdf
        with pymupdf.open(stream=raw, filetype="pdf") as document:
            return {"page_count": len(document),
                    "text_characters": sum(len(page.get_text()) for page in document)}
    from standard_capabilities import read_ifc_material_snapshot
    return read_ifc_material_snapshot(path=path)


def store_file(runtime, context, *, name, raw, parse=parse_file):
    """Caller holds the existing runtime lock; duplicates do not parse again."""
    identity = scope(context)
    suffix = check_content(name, raw)
    digest = hashlib.sha256(raw).hexdigest()
    file_id = digest + suffix
    existing = next((row for row in current_files(runtime, context)
                     if row["file_id"] == file_id), None)
    if existing is not None:
        return existing, False
    folder = runtime.root / "files"
    folder.mkdir(exist_ok=True)
    path = folder / file_id
    if path.exists():
        if path.read_bytes() != raw:
            raise HTTPException(409, "IMMUTABLE_UPLOAD_CONTENT_CONFLICT")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    try:
        analysis = parse(path, raw, suffix)
        status = "parsed"
    except Exception as error:
        status = "unavailable"
        analysis = {"reason": "DOCUMENT_PARSER_FAILED", "exception_type": type(error).__name__}
    record = {"file_id": file_id, "filename": Path(name).name, "kind": suffix[1:],
        "bytes": len(raw), "sha256": digest, "status": status, "analysis": analysis,
        "project_scope": identity, "context_revision_id": context["revision_id"],
        "document_role": "material_variant_model" if suffix == ".ifc" else "project_document",
        "used_as_project_assessment_input": False,
        "comparison": {"status": "not_started", "reason": "EXPLICIT_BASELINE_AND_IDENTITY_BINDING_REQUIRED"}}
    previous = runtime.state
    runtime.state = copy.deepcopy(previous)
    runtime.state.setdefault("files", []).append(record)
    try:
        runtime.persist()
        saved = json.loads(runtime.state_path.read_bytes())
        if saved != runtime.state:
            raise ValueError("PROJECT_ASSET_INPUT_READBACK_CHANGED")
        runtime.state = saved
    except BaseException as primary:
        # A completed atomic replacement remains visible even if its caller
        # lost the response. A failed write must not publish an in-memory row.
        try:
            runtime.state = json.loads(runtime.state_path.read_bytes()) if runtime.state_path.exists() else previous
        except BaseException as recovery:
            runtime.state = previous
            raise primary from recovery
        raise
    return record, True


def install_routes(app):
    runtime = app.state.project_runtime

    async def context_for(request):
        if request.query_params:
            raise HTTPException(422, "PROJECT_FILES_CLOSED_QUERY_REQUIRED")
        status, context = await asyncio.to_thread(request_context)
        if status != 200:
            raise HTTPException(status, context.get("reason", "PROJECT_CONTEXT_UNAVAILABLE"))
        scope(context)
        return context

    @app.get("/api/project-data/files")
    async def read(request: Request):
        context = await context_for(request)
        async with runtime.lock:
            files = current_files(runtime, context)
        return {"schema_version": SCHEMA, "files": files, "assessment_started": False}

    @app.post("/api/project-data/files")
    async def upload(request: Request, files: list[UploadFile] = File(...)):
        context = await context_for(request)
        if len(files) != 1:
            raise HTTPException(422, "UPLOAD_ONE_DOCUMENT_PER_REQUEST")
        uploaded = files[0]
        chunks, count = [], 0
        while chunk := await uploaded.read(1024 * 1024):
            count += len(chunk)
            if count > MAX_FILE_BYTES:
                raise HTTPException(413, "PROJECT_FILE_EXCEEDS_128_MIB")
            chunks.append(chunk)
        raw = b"".join(chunks)
        async with runtime.lock:
            record, added = await asyncio.to_thread(store_file, runtime, context,
                name=uploaded.filename or "", raw=raw)
        return {"schema_version": SCHEMA, "files": [record], "reused": not added,
            "assessment_started": False, "message": "Document stored. Scientific applicability has not been adopted."}

    app.openapi_schema = None
    return app
