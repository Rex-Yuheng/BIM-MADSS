"""Existing Host window's project-use connection and native release callbacks.

Only local connection work runs in the worker. Native event handlers release
that connection; they never calculate, recover a Store, or write to Revit.
"""
from __future__ import annotations

import json
import threading
from .contracts import need
from .project_client_connection import (ProjectClientConnection, read_expected_client_binding,
                                        expected_binding_from_instance)


class InstalledClientReader:
    """The original native reader, with explicit local artifact path mapping."""
    def __init__(self, original, layout, runtime_relative, *, metadata):
        self.original, self.layout, self.runtime_relative = original, layout, runtime_relative
        self.metadata = frozenset(metadata)
        self._host_capture_refs = {}

    def __getattr__(self, name):
        return getattr(self.original, name)

    @property
    def held(self):
        # Keep logical Source references in capture provenance. The generated
        # release manifest is separate installation metadata, not Source Code.
        reverse = {self.runtime_relative + '/' + ref['relative_path']: name
                   for name, ref in self.layout.local_refs.items()}
        result = {}
        for name, row in self.original.held.items():
            if name in self.metadata or self._host_capture_refs.get(name) == row[0]:
                continue
            logical = reverse.get(name, name)
            result[logical] = ({**row[0], 'relative_path': logical}, *row[1:])
        return result

    def read(self, reference):
        need(type(reference) is dict and set(reference) == {'relative_path', 'bytes', 'sha256'},
             'CLIENT_INSTALLED_EXACT_REFERENCE_REQUIRED')
        local = self.layout.local_ref(reference['relative_path'])
        need(all(reference[key] == local[key] for key in ('bytes', 'sha256')),
             'CLIENT_INSTALLED_REFERENCE_PIN_CHANGED')
        return self.original.read({**local, 'relative_path': self.runtime_relative + '/' + local['relative_path']})

    def read_host_capture(self, reference, *, provider_ref):
        """Read R13's exact native capture through the original retained reader.

        The fixed selected software provider remains an artifact dependency.
        Its operation output is business evidence with its own native handle
        and byte pin; it is never added to the software provenance view.
        """
        import re
        provider = self.runtime_relative + '/dynamo/user_selected_wall_r13/bootstrap.py'
        need(type(provider_ref) is dict and set(provider_ref) == {'relative_path', 'bytes', 'sha256'}
             and provider_ref['relative_path'] == provider and provider in self.layout.selected_names,
             'CLIENT_HOST_CAPTURE_FIXED_PROVIDER_REQUIRED')
        self.read(provider_ref)
        need(type(reference) is dict and set(reference) == {'relative_path', 'bytes', 'sha256'},
             'CLIENT_HOST_CAPTURE_EXACT_REFERENCE_REQUIRED')
        name = reference['relative_path']
        prefix = self.runtime_relative + '/dynamo/user_selected_wall_r13/outputs/'
        need(type(name) is str and name.startswith(prefix)
             and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*\.json', name[len(prefix):])
             and '..' not in name[len(prefix):], 'CLIENT_HOST_CAPTURE_OUTPUT_NAMESPACE_REQUIRED')
        raw = self.original.read(reference)
        self._host_capture_refs[name] = dict(reference)
        return raw


def installed_artifact_reader(session):
    """Install one finite map after current Code selection; never fall back."""
    from types import SimpleNamespace
    context, original = session.build_context, session.reader
    source = context.provenance()['build_identity']
    runtime_relative = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1'
    instance, profile = session.modules['installation_instance'].read_instance_and_profile(
        session.runtime_root, expected_source_identity=source)
    pin = instance['release_artifact']['manifest']
    manifest_name = runtime_relative + '/' + pin['relative_path']
    manifest_raw = original.read({**pin, 'relative_path': manifest_name})
    artifact = session.modules['installed_release_artifact']
    selected = SimpleNamespace(source_identity=source, context_identity=context.selection['context_identity'],
        refs=context.selection['refs'],
        root_members=context.selection['projection']['members'],
        require_ref=context.require_selected_ref)
    layout = artifact.validate_release_artifact(artifact.document(manifest_raw),
        runtime_relative=runtime_relative, selected_view=selected,
        read_exact=lambda ref: original.read({**ref, 'relative_path': runtime_relative + '/' + ref['relative_path']}))
    need(layout.artifact_id == instance['release_artifact']['artifact_id'], 'CLIENT_INSTALLED_RELEASE_ARTIFACT_MISMATCH')
    session.expected_project_binding = expected_binding_from_instance(instance, profile, source,
        store_continuity=session.modules['store_continuity'], runtime_state=session.modules['runtime_state'])
    session.installation_instance = instance
    session.deployment_profile = profile
    return InstalledClientReader(original, layout, runtime_relative, metadata=(manifest_name,))


def native_host_expectation(document, workspace, ui_application, *, explicit_objects=None, connection_only=False):
    """Call only from the original Revit UI callback/Manual entry."""
    from Autodesk.Revit.DB import Document
    ui_document = ui_application.ActiveUIDocument
    need(workspace is not None and ui_document is not None and ui_document.Document.Equals(document),
         "CLIENT_PROJECT_CURRENT_NATIVE_DOCUMENT_REQUIRED")
    objects = ([] if connection_only else [document.GetElement(identifier) for identifier in ui_document.Selection.GetElementIds()]
               if explicit_objects is None else explicit_objects)
    need(type(objects) is list and len(objects) <= (16 if explicit_objects is None else 64) and all(item is not None for item in objects),
         "CLIENT_PROJECT_BOUNDED_NATIVE_SELECTION_REQUIRED")
    version = Document.GetDocumentVersion(document)
    try:
        version_guid = str(version.VersionGUID).lower()
    finally:
        version.Dispose()
    return {"workspace_guid": str(workspace.Guid).lower(), "native": {
        "document_unique_id": str(document.ProjectInformation.UniqueId),
        "document_version_guid": version_guid, "document_is_modified": bool(document.IsModified),
        "objects": sorted([{"unique_id": str(item.UniqueId), "version_guid": str(item.VersionGuid).lower()}
                           for item in objects], key=lambda row: row["unique_id"])}}


def _managed_native_lease(workspace_id, document_id, release, update, closed):
    # The already-loaded, source-qualified extension owns Revit subscriptions.
    # Constructing this lease only registers immutable callbacks with that host.
    from System import Action, String
    from Mas.ProjectClientLifecycle import WorkspaceNativeCallbacks
    delegates = (Action(release), Action[String](update), Action(closed))
    return WorkspaceNativeCallbacks.Register(workspace_id, document_id, *delegates), delegates


class NativeCallbacks:
    def __init__(self, connection, *, document, application, dynamo_model, form=None, ui_application=None, persistent=False):
        self.connection, self.subscriptions = connection, []
        self.lock, self.detached = threading.RLock(), threading.Event()
        self.closed, self.close_error, self.first_error = False, None, None
        self.native_lease, self.managed_delegates = None, ()
        workspace = dynamo_model.CurrentWorkspace
        need(workspace is not None, "CLIENT_PROJECT_CURRENT_DYNAMO_WORKSPACE_REQUIRED")
        self.workspace_id = str(workspace.Guid)

        def workspace_releasing(value):
            if value is not None and str(value.Guid) == self.workspace_id:
                self.close()

        def window_disposed(*_):
            self.close()

        if persistent:
            from System import Action, String
            from Mas.ProjectClientLifecycle import WorkspaceNativeCallbacks
            self.managed_delegates = (Action(connection.release),Action[String](self._selection_changed),
                Action(self._managed_closed))
            self.native_lease = WorkspaceNativeCallbacks.RegisterDocument(self.workspace_id,document,*self.managed_delegates)
            return

        self.native_lease, self.managed_delegates = _managed_native_lease(self.workspace_id,
            str(document.ProjectInformation.UniqueId), self.close, self._selection_changed, self._managed_closed)
        try:
            self._subscribe(dynamo_model, "WorkspaceClearingStarted", workspace_releasing)
            self._subscribe(dynamo_model, "WorkspaceRemoveStarted", workspace_releasing)
            self._subscribe(workspace, "Disposed", window_disposed)
            self._subscribe(workspace, "NodesCleared", window_disposed)
            if form is not None:
                self._subscribe(form, "Disposed", window_disposed)
        except BaseException as error:
            self.first_error = self.first_error or error
            try:
                self.close()
            except BaseException as cleanup:
                self.close_error = cleanup
            raise

    def _selection_changed(self, raw):
        with self.lock:
            if not self.closed:
                value = json.loads(str(raw))
                if value.get('schema_version') == 'mas-native-document-change/1.0':
                    self.connection.queue_model_change(value)
                else:
                    self.connection.queue_host_expectation(value)

    def _managed_closed(self):
        with self.lock:
            if self.closed and not self.subscriptions and (self.native_lease is None or self.native_lease.Closed):
                self.managed_delegates = ()
                self.detached.set()

    def _subscribe(self, owner, name, handler):
        try:
            event = getattr(owner, name)
            event.__iadd__(handler)
            self.subscriptions.append({"event": event, "handler": handler, "detaching": False})
        except BaseException as error:
            self.first_error = self.first_error or error
            raise

    def _detach(self):
        for subscription in reversed(tuple(self.subscriptions)):
            if subscription["detaching"]:
                continue
            subscription["detaching"] = True
            try:
                subscription["event"].__isub__(subscription["handler"])
            except BaseException as error:
                self.close_error = error
                raise
            self.subscriptions.remove(subscription)
        self._managed_closed()

    def close(self, *, native_context=False):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            # Revit hooks remain owned by the managed extension. Unregister this
            # workspace lease without touching a Revit event. Its completion
            # callback waits for an already-active native dispatch to return.
            errors = []
            for action in (self.native_lease.Close if self.native_lease is not None else lambda: None,
                           self.connection.release, self._detach):
                try:
                    action()
                except BaseException as error:
                    errors.append(error)
            if errors:
                self.close_error = errors[0]
                raise errors[0]

    def wait_closed(self, timeout=None):
        return self.detached.wait(timeout)


def prepared_connection(session, *, host_expectation, on_progress=None, on_connection=None, on_native_action=None):
    session.replay()
    identity = session.build_context.provenance()["build_identity"]
    environment = session.modules["runtime_environment"]
    creator = session.modules["standalone_core"]
    workspace_root = session.root
    entry_relative = ".bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/mas_independent_web_context_assets_r1.py"
    entry_ref = session.build_context.selection["refs"].get(entry_relative)
    need(entry_ref is not None, "CLIENT_PROJECT_SELECTED_ORIGINAL_START_SOURCE_REQUIRED")
    session.reader.read(entry_ref)
    child_environment, _removed = environment.process_environment(installation=session.modules['installation_instance'])
    command = (str(environment.PYTHON), "-I", "-B", "-X", "utf8", str(session.resolve_path(entry_ref)), "start")
    need(environment.PYTHON.is_file(), "CLIENT_PROJECT_PRIVATE_RUNTIME_MISSING")

    def ensure_runtime(client_id):
        return creator.run_retained_command(command, cwd=workspace_root, env=child_environment,
            purpose="project_client_original_protected_start", operation_id="project-client-start:" + client_id,
            selected_build=identity, creator_context={"client_id": client_id, "client_kind": "dynamo",
                "start_route": "original_protected_standalone_entry"})

    control_root = session.locations["state_root"]
    expected = getattr(session, 'expected_project_binding', None)
    if expected is None:
        expected = read_expected_client_binding(session.runtime_root, identity)
    connection = ProjectClientConnection(source_identity=identity, expected_binding=expected,
        host_expectation=host_expectation, ensure_runtime=ensure_runtime,
        original_control=lambda: creator.control(control_root, observe_only=True, timeout=5),
        on_progress=on_progress, on_connection=on_connection, on_native_action=on_native_action)
    return connection


def connect_existing_host(session, form, document):
    import clr
    clr.AddReference("RevitServices")
    clr.AddReference("DynamoRevitDS")
    from RevitServices.Persistence import DocumentManager
    from Dynamo.Applications import DynamoRevit
    model = DynamoRevit.RevitDynamoModel
    need(model is not None, "CLIENT_PROJECT_EXISTING_DYNAMO_MODEL_REQUIRED")
    ui = DocumentManager.Instance.CurrentUIApplication
    connection = prepared_connection(session, host_expectation=native_host_expectation(document, model.CurrentWorkspace, ui))
    callbacks = NativeCallbacks(connection, document=document,
        application=ui.Application, dynamo_model=model, form=form, ui_application=ui)
    try:
        connection.start()
        return connection, callbacks
    except BaseException:
        callbacks.close(native_context=True)
        raise


def _workspace_sources(session, inputs):
    """Own the existing installed reader independently of the Manual capture."""
    if session.locations['legacy_existing_recovery']:
        return inputs.RetainedEvidence(session.root)
    need(type(session.reader) is InstalledClientReader, 'CLIENT_WORKSPACE_INSTALLED_READER_REQUIRED')
    installation = session.modules['installation_instance']
    record = session.installation_instance
    manifest_ref = record['release_artifact']['manifest']
    manifest_raw = session.reader.original.read({**manifest_ref,
        'relative_path': session.reader.runtime_relative + '/' + manifest_ref['relative_path']})
    reader = installation.installed_evidence_reader(inputs.RetainedEvidence, record,
        session.deployment_profile, session.runtime_root, installation._document(manifest_raw))
    try:
        need(reader.app_reader.read(manifest_ref) == manifest_raw, 'CLIENT_WORKSPACE_MANIFEST_CHANGED')
        profile_raw = reader.app_reader.read(record['configuration_refs']['deployment'])
        need(installation._document(profile_raw) == session.deployment_profile, 'CLIENT_WORKSPACE_PROFILE_CHANGED')
        record_raw = installation._read_exact(session.runtime_root / installation.RECORD_RELATIVE)
        need(installation._document(record_raw) == record, 'CLIENT_WORKSPACE_INSTANCE_CHANGED')
        reader.app_reader.read({'relative_path': installation.RECORD_RELATIVE,
            'bytes': len(record_raw), 'sha256': installation.hashlib.sha256(record_raw).hexdigest()})
        return reader
    except BaseException:
        reader.close()
        raise


class WorkspaceConnection:
    """One workspace connection; reuse the existing native Source reader type."""
    def __init__(self, session, *, state, key, model, application, document, ui_application):
        self.state, self.key, self.identity = state, key, session.build_context.provenance()["build_identity"]
        self.document_id = str(document.ProjectInformation.UniqueId)
        self.document = document
        self.closed, self.close_evidence, self.callbacks = False, None, None
        self.lock = threading.RLock()
        inputs = session.material_session.inputs_module
        self.sources = _workspace_sources(session, inputs)
        try:
            names = ("contracts", "installation_instance", "process_identity", "project_clients", "standalone_core", "runtime_environment", "project_client_connection", "project_lifecycle")
            references = [session.guard.source_ref, session.guard.caller_ref,
                session.build_context.witnesses["original_inputs"]["source_ref"],
                *[session.code_pins[name] for name in names],
                session.build_context.selection["refs"][".bounded/mas_product_integrated_closure_r1/product_runtime_r1/standalone_runtime_r1/mas_independent_web_context_assets_r1.py"]]
            for reference in references:
                session.build_context.require_selected_ref(reference)
                self.sources.read(reference)
            self.sources.replay()
            ui = ui_application
            # Resolve native identifiers once in the authorized host context. The
            # observer thread only posts to the existing WPF dispatcher.
            from Mas.ProjectClientLifecycle import PersistentNativeClient
            workspace_id = str(session.guard.workspace.Guid)
            document_id = self.document_id
            headless = getattr(session.material_session,'headless_native',False)
            self.connection = prepared_connection(session, host_expectation=native_host_expectation(document, session.guard.workspace, ui,
                connection_only=headless),
                on_native_action=(lambda command: PersistentNativeClient.Submit(workspace_id,document_id,
                    json.dumps(command,separators=(',', ':')))) if headless else None,
                on_progress=lambda notice: PersistentNativeClient.ObserveProgress(workspace_id, document_id,
                    json.dumps(notice, separators=(',', ':'))),
                on_connection=lambda state, reason: PersistentNativeClient.ObserveConnection(workspace_id,
                    document_id, state, reason or ''))
            # The prepared launcher captures immutable values, not the closed
            # capture session. Its original child independently owns its gate.
            self.callbacks = NativeCallbacks(self, document=document, application=application, dynamo_model=model,
                                             ui_application=ui, persistent=headless)
            self.connection.start()
        except BaseException:
            if self.callbacks is not None:
                self.callbacks.close(native_context=True)
            self.sources.close()
            raise

    def queue_host_expectation(self, expectation):
        return self.connection.queue_host_expectation(expectation)

    def queue_model_change(self, value):
        return self.connection.queue_model_change(value)

    def release(self):
        """Native callbacks only detach subscriptions and wake owned sockets."""
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.connection.release()
            callbacks, self.callbacks = self.callbacks, None

            def finish():
                try:
                    self.close_evidence = self.connection.close()
                    if not self.close_evidence["connection_closed"]:
                        self.close_evidence = self.connection.wait_closed()
                finally:
                    if callbacks is not None:
                        callbacks.wait_closed()
                    try:
                        self.sources.replay()
                    finally:
                        self.sources.close()
                        with self.state.lock:
                            if self.state.project_clients.get(self.key) is self:
                                self.state.project_clients.pop(self.key)

            try:
                if callbacks is not None:
                    callbacks.close()
            finally:
                self.cleanup = threading.Thread(target=finish, name="MAS workspace connection release", daemon=True)
                self.cleanup.start()

    def view(self):
        return {"status": "closed" if self.closed else "connected" if self.connection.connected else "connecting_or_unavailable",
                "client_id": self.connection.client_id, "reason": self.connection.reason,
                "workspace_connection_reused": True, "connect_starts_analysis": False,
                "direct_Store_calls": 0, "source_handle_scope": "workspace_lifecycle_Code_only"}


def connect_registered_workspace(session, state):
    """Called by R13 only after its existing Manual guard and Source load."""
    import clr
    clr.AddReference("RevitServices")
    clr.AddReference("DynamoRevitDS")
    from RevitServices.Persistence import DocumentManager
    from Dynamo.Applications import DynamoRevit
    model = DynamoRevit.RevitDynamoModel
    need(model is not None, "CLIENT_PROJECT_EXISTING_DYNAMO_MODEL_REQUIRED")
    action = session.guard.execution_context["product_manual_action_identity"]
    key = tuple(action[name] for name in ("process_id", "process_start_ticks", "workspace_runtime_hash"))
    identity = session.build_context.provenance()["build_identity"]
    manager = DocumentManager.Instance
    document = manager.CurrentDBDocument
    ui_document = manager.CurrentUIApplication.ActiveUIDocument
    need(document is not None and ui_document is not None and ui_document.Document.Equals(document),
         "CLIENT_PROJECT_CURRENT_NATIVE_DOCUMENT_REQUIRED")
    document_id = str(document.ProjectInformation.UniqueId)
    if getattr(session.material_session,'headless_native',False):key += (document_id,)
    expected = getattr(session, 'expected_project_binding', None)
    if expected is None:
        expected = read_expected_client_binding(session.runtime_root, identity)
    with state.lock:
        if not hasattr(state, "project_clients"):
            state.project_clients = {}
        previous = state.project_clients.get(key)
        if (previous is not None and not previous.closed and previous.identity == identity
                and previous.document_id == document_id and previous.connection.expected_binding == expected
                and previous.document.Equals(document)
                and previous.connection.thread.is_alive()):
            return previous
        if previous is not None:
            previous.release()
        connection = WorkspaceConnection(session, state=state, key=key, model=model,
            application=manager.CurrentUIApplication.Application, document=document,
            ui_application=manager.CurrentUIApplication)
        state.project_clients[key] = connection
        return connection
