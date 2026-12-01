"""Explicit Manual, read-only result client. No material editing or execution."""
import copy

from .contracts import need, strict


def open_client(session):
    import clr
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import Button, Form, FormStartPosition, Label, TextBox

    host, transport, feedback = (session.modules[name] for name in ("host_adapter", "bridge_client", "feedback"))
    Backend = host.backend_factory(session.material_session.modules["host"], session.legacy_contracts)
    form = Form()
    form.Text = "MAS | Wand-Ergebnis lesen · Teilansichten R2 · LPH 1–3"
    form.ClientSize = Size(1050, 660)
    form.StartPosition = FormStartPosition.CenterScreen
    state = {"results": [], "accepted_packets": {}, "last_failed_effects": None}

    def control(kind, text, x, y, width, height):
        item = kind()
        item.Text, item.Location, item.Size = text, Point(x, y), Size(width, height)
        form.Controls.Add(item)
        return item

    target = control(Label, "Aktuelle Revit-Auswahl wird nur gelesen.", 15, 15, 1010, 55)
    control(Label, "Vorhandene Owner-Ergebnisse. Nicht verfügbare Dämmung und Wandgesamt bleiben grau; gültige Materialansichten bleiben sichtbar.", 15, 80, 1010, 45)
    show_button = control(Button, "Diese Wand · Ergebnis anzeigen", 15, 135, 390, 34)
    collection_button = control(Button, "Vorhandene Wände lesen (max. 3)", 425, 135, 400, 34)
    status = control(TextBox, "", 15, 190, 1010, 390)
    status.Multiline, status.ReadOnly = True, True
    close_button = control(Button, "Schließen · Vorschau an Dynamo ausgeben", 625, 605, 400, 34)

    def native_guard(packet):
        # The original owner's exact accepted input supplies the plan identity.
        # Reuse the original typed R5 native semantic recheck; no archive capture
        # or /capture command is created and no engineering package is imported.
        plan = packet["engineering_plan"]
        backend = Backend(plan["target"])
        observation = backend.capture_observation(plan)
        observation["native_association"] = copy.deepcopy(packet["observation"]["native_association"])
        need(session.legacy_contracts.semantic_observation_sha256(observation) ==
             packet["snapshot_identity"]["semantic_observation_sha256"],
             "CLIENT_PARTIAL_NATIVE_STATE_CHANGED_CLEAR_PREVIOUS_VIEWS")

    def read_one(wall_uid):
        value = transport.read_wall(wall_uid)
        result = feedback.read_accepted(value, modules=session.feedback_modules,
            source_guard=session.replay, native_guard=native_guard)
        need(result["wall_unique_id"] == wall_uid, "CLIENT_SELECTED_WALL_READ_MISMATCH")
        return result, strict(value["capture_raw_utf8"].encode("utf-8"))

    def show_current():
        selected = Backend().inspect()
        wall_uid = selected["wall"]["unique_id"]
        result, packet = read_one(wall_uid)
        state.update(results=[result], accepted_packets={wall_uid: packet})
        status.Text = "Owner-Status: " + result["status"] + " | Ansicht: " + result["presentation_status"] + "\n" + \
            session.feedback_modules["renderer"].summary(result) + "\nFenster schließen: fünf Ansichten an Dynamo."

    def show_collection():
        value = transport.read_collection()
        walls = value.get("walls")
        need(type(walls) is list and 1 <= len(walls) <= 3, "CLIENT_ACCEPTED_ONE_TO_THREE_WALL_COLLECTION_REQUIRED")
        results, packets = [], {}
        for wall in walls:
            result, packet = read_one(wall["wall_unique_id"])
            need(result["observed_component_scope_id"] == wall["observed_component_scope_id"],
                 "CLIENT_COLLECTION_WALL_ASSOCIATION_MISMATCH")
            results.append(result)
            packets[result["wall_unique_id"]] = packet
        state.update(results=results, accepted_packets=packets)
        status.Text = "\n\n".join(session.feedback_modules["renderer"].summary(result) for result in results)

    def run(action):
        def handler(sender, event):
            try:
                session.replay()
                action()
            except Exception as error:
                state.update(results=[], accepted_packets={}, last_failed_effects=getattr(error, "effects", None))
                status.Text = "Nicht verfügbar: " + str(error) + "\nVorherige Ansichten gelöscht."
            form.Refresh()
        return handler

    show_button.Click += run(show_current)
    collection_button.Click += run(show_collection)
    close_button.Click += lambda sender, event: form.Close()
    try:
        before = Backend().inspect()
        target.Text = before["document"]["title"] + "\nDocument " + before["document"]["unique_id"] + " | Wall " + before["wall"]["unique_id"]
        form.ShowDialog()
        session.replay()
        for result in state["results"]:
            native_guard(state["accepted_packets"][result["wall_unique_id"]])
        return {"status": "client_closed", "results": state["results"], "capture_ref": None,
            "last_failed_effects": state["last_failed_effects"], "read_only_client": True,
            "material_package_read_bridge_started": False, "direct_Store_calls": 0, "automatic_B_freeze": False}
    finally:
        form.Dispose()
