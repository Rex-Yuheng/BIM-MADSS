"""One modal, read-only result window; retain strict native mismatch details."""
import copy
import re

from .contracts import canonical, need, strict


def _native_diff(expected, current, limit=64):
    original, observed = copy.deepcopy(expected), copy.deepcopy(current)
    original.pop('observed_at_utc', None)
    observed.pop('observed_at_utc', None)
    rows, count = [], [0]
    def record(path, left, right, kind):
        count[0] += 1
        if len(rows) < limit:
            rows.append({'path': path or '/', 'expected': left, 'current': right, 'kind': kind})
    def walk(left, right, path):
        if canonical(left) == canonical(right):
            return
        if type(left) is dict and type(right) is dict:
            for key in sorted(set(left) | set(right)):
                child = path + '/' + key.replace('~', '~0').replace('/', '~1')
                if key not in left or key not in right:
                    record(child, left.get(key), right.get(key), 'member_presence_changed')
                else:
                    walk(left[key], right[key], child)
        elif type(left) is list and type(right) is list:
            if len(left) != len(right):
                record(path, len(left), len(right), 'array_length_changed')
            for index in range(max(len(left), len(right))):
                child = path + '/' + str(index)
                if index >= len(left) or index >= len(right):
                    record(child, left[index] if index < len(left) else None,
                        right[index] if index < len(right) else None, 'array_item_presence_changed')
                else:
                    walk(left[index], right[index], child)
        else:
            record(path, left, right, 'type_changed' if type(left) is not type(right) else 'value_changed')
    walk(original, observed, '')
    return {'difference_count': count[0], 'retained_difference_count': len(rows),
        'truncated': count[0] > len(rows), 'differences': rows}


HISTORICAL_SAVE_METADATA_PATHS = frozenset(
    "/" + snapshot + "/state/" + name
    for snapshot in ("state_before", "state_after")
    for name in ("document_number_of_saves", "document_version_guid"))


def _native_failure(reason, diagnostics):
    error = ValueError(reason)
    error.effects = {"read_only": True, "model_writes": 0, "Store_calls": 0,
        "ENV_calls": 0, "ECO_calls": 0, "capture_written": False,
        "native_guard_diagnostics": diagnostics}
    raise error


def _historical_read_projection(observation):
    # This is a local read comparison only. Never replace a capture's original
    # payload/snapshot/semantic hashes or a current operation's full baseline.
    value = copy.deepcopy(observation)
    value.pop("observed_at_utc", None)
    for snapshot in ("state_before", "state_after"):
        state = value[snapshot]["state"]
        count, version = state["document_number_of_saves"], state["document_version_guid"]
        if type(count) is not int or count < 0 or type(version) is not str or re.fullmatch(
                r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", version) is None:
            raise ValueError("CLIENT_DOCUMENT_SAVE_METADATA_TYPED_VALUE_REQUIRED")
        state.pop("document_number_of_saves")
        state.pop("document_version_guid")
    return value


def _guard_read_observation(packet, observation, *, legacy_contracts, read_start, prior_current):
    expected = packet["observation"]
    expected_sha = packet["snapshot_identity"]["semantic_observation_sha256"]
    current_sha = legacy_contracts.semantic_observation_sha256(observation)
    diagnostics = {"expected_semantic_sha256": expected_sha, "current_semantic_sha256": current_sha,
        "timestamp_exclusion": ["observed_at_utc"], "historical_save_metadata_paths": sorted(HISTORICAL_SAVE_METADATA_PATHS),
        "comparison_fields_changed": None, "original_capture_hash_rewritten": False,
        **_native_diff(expected, observation)}
    if legacy_contracts.semantic_observation_sha256(expected) != expected_sha:
        _native_failure("CLIENT_ORIGINAL_CAPTURE_SEMANTIC_HASH_CHANGED", diagnostics)
    # Full current state, including all document save/version markers, must
    # remain identical from BEFORE GET through this complete fresh observation.
    if canonical(observation["state_before"]) != canonical(observation["state_after"]) or \
            canonical(read_start) != canonical(observation["state_before"]):
        diagnostics["same_operation_full_state_stable"] = False
        _native_failure("CLIENT_PARTIAL_NATIVE_STATE_CHANGED_DURING_READ_CLEAR_PREVIOUS_VIEWS", diagnostics)
    diagnostics["same_operation_full_state_stable"] = True
    if prior_current is not None and legacy_contracts.semantic_observation_sha256(prior_current) != current_sha:
        diagnostics["same_operation_complete_observation_stable"] = False
        diagnostics["same_operation_differences"] = _native_diff(prior_current, observation)
        _native_failure("CLIENT_PARTIAL_NATIVE_STATE_CHANGED_DURING_READ_CLEAR_PREVIOUS_VIEWS", diagnostics)
    diagnostics["same_operation_complete_observation_stable"] = True
    try:
        original_projection = _historical_read_projection(expected)
        current_projection = _historical_read_projection(observation)
    except (KeyError, TypeError, ValueError) as error:
        diagnostics["metadata_rejection"] = str(error)
        _native_failure("CLIENT_PARTIAL_NATIVE_STATE_CHANGED_CLEAR_PREVIOUS_VIEWS", diagnostics)
    relevant_equal = canonical(original_projection) == canonical(current_projection)
    diagnostics["comparison_fields_changed"] = not relevant_equal
    permitted = not diagnostics["truncated"] and relevant_equal and all(
        row["path"] in HISTORICAL_SAVE_METADATA_PATHS and row["kind"] == "value_changed"
        for row in diagnostics["differences"])
    # A lower save counter is not this supported forward-save case.
    permitted = permitted and all(
        observation[snapshot]["state"]["document_number_of_saves"] >= expected[snapshot]["state"]["document_number_of_saves"]
        for snapshot in ("state_before", "state_after"))
    if not permitted:
        _native_failure("CLIENT_PARTIAL_NATIVE_STATE_CHANGED_CLEAR_PREVIOUS_VIEWS", diagnostics)
    return {"schema_version": "mas-readonly-native-historical-save-comparison/1.0-observation",
        "status": "same_selected_wall_relevant_state_with_stable_current_read",
        "historical_save_metadata_only_changed": expected_sha != current_sha,
        "historical_capture_semantic_sha256": expected_sha, "current_raw_semantic_sha256": current_sha,
        "comparison_fields_changed": False, "accepted_historical_metadata_differences": diagnostics["differences"],
        "same_operation_full_state_stable": True, "same_operation_complete_observation_stable": True,
        "original_capture_or_owner_result_rewritten": False, "new_capture_or_scientific_admission_created": False}


def open_client(session):
    import clr
    clr.AddReference('System.Windows.Forms')
    clr.AddReference('System.Drawing')
    from System.Drawing import Point, Size
    from System.Windows.Forms import Button, Form, FormStartPosition, Label, TextBox

    host, transport, feedback = (session.modules[name] for name in ('host_adapter', 'bridge_client', 'feedback'))
    Backend = host.backend_factory(session.material_session.modules['host'], session.legacy_contracts)
    form = Form()
    form.Text = 'MAS | Read wall results · Partial views R5 · LPH 1–3'
    form.ClientSize = Size(1050, 660)
    form.StartPosition = FormStartPosition.CenterScreen
    state = {'results': [], 'accepted_packets': {}, 'last_failed_effects': None, 'last_failed_reason': None, 'closed': False, 'read_starts': {}, 'read_baselines': {}, 'native_guard_receipts': {}}
    project_connection, project_callbacks = None, None
    lifecycle_evidence = {}

    def control(kind, text, x, y, width, height):
        item = kind()
        item.Text, item.Location, item.Size = text, Point(x, y), Size(width, height)
        form.Controls.Add(item)
        return item

    target = control(Label, 'Current Revit selection is read only.', 15, 15, 1010, 55)
    control(Label, 'Saved Owner results. Mismatched or unknown material dimensions and the whole wall stay grey; valid material views remain visible.', 15, 80, 1010, 45)
    show_button = control(Button, 'This wall · Show result', 15, 135, 390, 34)
    collection_button = control(Button, 'Read saved walls (up to 3)', 425, 135, 400, 34)
    status = control(TextBox, '', 15, 190, 1010, 390)
    status.Multiline, status.ReadOnly = True, True
    close_button = control(Button, 'Close · Send preview to Dynamo', 625, 605, 400, 34)

    def set_status(text):
        status.Text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\r\n')

    def native_guard(packet):
        plan = packet['engineering_plan']
        observation = Backend(plan['target']).capture_observation(plan)
        observation['native_association'] = copy.deepcopy(packet['observation']['native_association'])
        uid = packet['observation']['wall']['unique_id']
        receipt = _guard_read_observation(packet, observation, legacy_contracts=session.legacy_contracts,
            read_start=state['read_starts'][uid], prior_current=state['read_baselines'].get(uid))
        if uid not in state['read_baselines']:
            state['read_baselines'][uid] = copy.deepcopy(observation)
        state['native_guard_receipts'][uid] = receipt

    def read_one(wall_uid, bundle):
        target = {'document_unique_id': before['document']['unique_id'], 'wall_unique_id': wall_uid}
        state['read_starts'][wall_uid] = Backend(target).inspect()
        state['read_baselines'].pop(wall_uid, None)
        state['native_guard_receipts'].pop(wall_uid, None)
        value = transport.select_wall_state(bundle['collection'], wall_uid)
        result = feedback.read_accepted(value, modules=session.feedback_modules,
            source_guard=session.replay, native_guard=native_guard)
        need(result['wall_unique_id'] == wall_uid, 'CLIENT_SELECTED_WALL_READ_MISMATCH')
        result['auxiliary_results'] = transport.auxiliary_for(bundle, result)
        result['visible_summary'] = transport.result_summary(result)
        return result, strict(value['capture_raw_utf8'].encode('utf-8'))

    def show_current():
        wall_uid = Backend().inspect()['wall']['unique_id']
        bundle = transport.read_result_bundle(wall_uid)
        result, packet = read_one(wall_uid, bundle)
        state.update(results=[result], accepted_packets={wall_uid: packet})
        set_status('Owner status: ' + result['status'] + ' | View: ' + result['presentation_status'] + '\n' + \
            result['visible_summary'] + '\nClose to send the existing views and results to Dynamo.')

    def show_collection():
        bundle = transport.read_result_bundle()
        walls = bundle['collection'].get('walls')
        need(type(walls) is list and 1 <= len(walls) <= 3, 'CLIENT_ACCEPTED_ONE_TO_THREE_WALL_COLLECTION_REQUIRED')
        results, packets = [], {}
        for wall in walls:
            result, packet = read_one(wall['wall_unique_id'], bundle)
            need(result['observed_component_scope_id'] == wall['observed_component_scope_id'],
                 'CLIENT_COLLECTION_WALL_ASSOCIATION_MISMATCH')
            results.append(result)
            packets[result['wall_unique_id']] = packet
        state.update(results=results, accepted_packets=packets)
        set_status('\n\n'.join(result['visible_summary'] for result in results))

    def run(action):
        def handler(sender, event):
            if state['closed']:
                return  # A queued event cannot read or refresh a closed Form.
            try:
                session.replay()
                need(project_connection is not None and project_connection.connected,
                     'CLIENT_PROJECT_CONNECTION_NOT_READY:' + str(getattr(project_connection, 'reason', None)))
                action()
            except Exception as error:
                state.update(results=[], accepted_packets={}, read_starts={}, read_baselines={}, native_guard_receipts={}, last_failed_effects=getattr(error, 'effects', None), last_failed_reason=str(error))
                set_status('Saved result read unconfirmed. Previous views cleared.')
            if not state['closed']:
                form.Refresh()
        return handler

    def closing(sender, event):
        state['closed'] = True
        show_button.Enabled = collection_button.Enabled = False
        if project_connection is not None:
            project_connection.release()

    def request_close(sender, event):
        closing(sender, event)
        form.Close()

    show_handler, collection_handler = run(show_current), run(show_collection)
    show_button.Click += show_handler
    collection_button.Click += collection_handler
    close_button.Click += request_close
    form.FormClosing += closing
    try:
        initial_backend = Backend()
        before = initial_backend.inspect()
        project_connection, project_callbacks = session.modules['project_lifecycle'].connect_existing_host(
            session, form, initial_backend.doc)
        target.Text = before['document']['title'] + '\nSelected wall · Read only'
        form.ShowDialog()
        state['closed'] = True
        session.replay()
        for result in state['results']:
            native_guard(state['accepted_packets'][result['wall_unique_id']])
        return {'status': 'client_closed', 'results': state['results'], 'capture_ref': None,
            'last_failed_effects': state['last_failed_effects'], 'last_failed_reason': state['last_failed_reason'], 'read_only_client': True,
            'native_guard_receipts': {uid: state['native_guard_receipts'][uid] for uid in state['accepted_packets']},
            'material_package_read_bridge_started': False, 'direct_Store_calls': 0,
            'project_client_lifecycle': lifecycle_evidence,
            'automatic_B_freeze': False, 'modal_forms_created': 1, 'ShowDialog_calls': 1}
    finally:
        state['closed'] = True
        show_button.Click -= show_handler
        collection_button.Click -= collection_handler
        close_button.Click -= request_close
        form.FormClosing -= closing
        try:
            form.Dispose()
        finally:
            try:
                if project_callbacks is not None:
                    project_callbacks.close()
            finally:
                if project_connection is not None:
                    lifecycle_evidence.update(project_connection.close())
