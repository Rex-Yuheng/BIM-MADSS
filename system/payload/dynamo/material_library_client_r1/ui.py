"""Ordinary local modal client, invoked explicitly from a Manual Dynamo Run.

Buttons run on this same Revit UI callback. Nothing imports WinForms or accesses
Revit until the enabled graph is run; no modeless worker performs Host calls.
"""
import copy
import hashlib
import os
from pathlib import Path
import uuid

from .contracts import (ORDER, NO_EFFECTS, SelectedWallController, actual_widths,
    canonical, digest, exact_pin, need, strict)


def open_client(session):
    import clr
    clr.AddReference("System.Windows.Forms")
    clr.AddReference("System.Drawing")
    from System.Drawing import Point, Size
    from System.Windows.Forms import (Button, ComboBox, ComboBoxStyle, DialogResult,
        Form, FormStartPosition, Label, MessageBox, MessageBoxButtons,
        MessageBoxDefaultButton, MessageBoxIcon, TextBox)

    core, host, transport, feedback = (session.modules[name] for name in
        ("contracts", "host_adapter", "bridge_client", "feedback"))
    Backend = host.backend_factory(session.material_session.modules["host"], session.legacy_contracts)
    output = session.output_directory()
    form = Form()
    form.Text = "MAS | ausgewählte Wand · Materialbibliothek · LPH 1–3"
    form.ClientSize = Size(1050, 750)
    form.StartPosition = FormStartPosition.CenterScreen
    state = {"descriptor": None, "catalog": None, "controller": None,
        "selection": None, "capture": None, "capture_raw": None, "capture_ref": None,
        "results": [], "accepted_packets": {}, "bridge": None, "previous": {}, "failed_effects": None,
        "pending_cycle": None, "open": False}
    controls, rows = {}, {}

    def control(kind, name, text, x, y, width, height):
        item = kind()
        item.Text, item.Location, item.Size = text, Point(x, y), Size(width, height)
        form.Controls.Add(item)
        controls[name] = item
        return item

    control(Label, "target", "Aktuelle Revit-Auswahl wird nur gelesen.", 15, 15, 1010, 48)
    control(Label, "package_label", "Freigegebenes material_mode-Paket (bewusst auswählen):", 15, 73, 550, 24)
    package = control(ComboBox, "package", "", 15, 100, 1010, 28)
    package.DropDownStyle = ComboBoxStyle.DropDownList
    control(Label, "design_note", "Außen → innen. Dicken sind Projektentwurf in m, keine Produktvorgabe. Materialname ist keine Bibliotheks-ID.", 15, 141, 1000, 30)
    for index, role in enumerate(ORDER):
        y = 180 + 42 * index
        control(Label, role + "label", role, 15, y + 3, 65, 26)
        combo = control(ComboBox, role + "material", "", 85, y, 710, 28)
        combo.DropDownStyle = ComboBoxStyle.DropDownList
        width = control(TextBox, role + "width", "", 810, y, 160, 28)
        rows[role] = {"combo": combo, "width": width, "members": []}
    operation = control(ComboBox, "operation", "", 15, 360, 1010, 28)
    operation.DropDownStyle = ComboBoxStyle.DropDownList
    operation.Items.Add("Vorhandene vier Schichten zuordnen · keine Geometrieänderung")
    operation.Items.Add("Materialauswahl/Dicken auf eigenen duplizierten Wandtyp anwenden")
    operation.SelectedIndex = 0
    preview_button = control(Button, "preview", "1 · Vorschau", 15, 404, 180, 32)
    apply_button = control(Button, "apply", "2 · Bewusst anwenden …", 210, 404, 235, 32)
    capture_button = control(Button, "capture", "3 · Nur lesen / erfassen", 460, 404, 235, 32)
    calculate_button = control(Button, "calculate", "4 · Pfad A berechnen", 710, 404, 315, 32)
    show_button = control(Button, "show", "Diese Wand · Ergebnis anzeigen", 15, 448, 300, 32)
    collection_button = control(Button, "collection", "Alle akzeptierten Wände (max. 3)", 330, 448, 350, 32)
    freeze_button = control(Button, "freeze", "B-Ausgang explizit sichern …", 695, 448, 330, 32)
    control(Label, "note", "Native Mengen, Schichten und vollständiges Mesh werden frisch gelesen. Berechnung/Speicherung entscheidet der normale Owner. Kein LLM / keine Optimierung.", 15, 490, 1010, 42)
    status = control(TextBox, "status", "", 15, 540, 1010, 145)
    status.Multiline, status.ReadOnly = True, True
    close_button = control(Button, "close", "Schließen · Vorschau an Dynamo ausgeben", 625, 700, 400, 32)
    for button in (preview_button, apply_button, capture_button, calculate_button, freeze_button):
        button.Enabled = False

    def log(value):
        status.Text = str(value)
        form.Refresh()

    def source_guard():
        session.replay()
        need(state["bridge"] is not None, "CLIENT_NORMAL_READ_BRIDGE_REQUIRED")
        state["bridge"].replay()

    def invalidate(sender=None, event=None):
        if state["controller"] is not None:
            state["controller"].invalidate()
        apply_button.Enabled = False
        if state.get("pending_cycle") is not None:
            state["pending_cycle"]["invalidated"] = True
            calculate_button.Enabled = False

    def selected_members():
        values = {}
        for role in ORDER:
            item = rows[role]
            index = int(item["combo"].SelectedIndex)
            need(0 <= index < len(item["members"]), "CLIENT_EXPLICIT_MEMBER_SELECTION_REQUIRED:" + role)
            values[role] = item["members"][index]["member_record_id"]
        return values

    def current_widths():
        return {role: str(rows[role]["width"].Text).strip() for role in ORDER}

    def run(action):
        def handler(sender, event):
            try:
                log("Bitte warten …")
                action()
            except Exception as error:
                state["failed_effects"] = getattr(error, "effects", None)
                state["results"] = []
                state["accepted_packets"] = {}
                freeze_button.Enabled = False
                invalidate()
                log("Nicht verfügbar: " + str(error) + ("\n" + str(state["failed_effects"]) if state["failed_effects"] else ""))
        return handler

    def display_target(before):
        controls["target"].Text = (str(before["document"]["title"]) + " | " + str(before["wall"]["name"]) +
            "\nDocument " + before["document"]["unique_id"] + " | Wall " + before["wall"]["unique_id"])

    def choose_package(sender, event):
        if package.SelectedIndex < 0:
            return
        try:
            state["catalog"] = state["bridge"].open(state["descriptor"])
            state["controller"] = SelectedWallController(legacy_contracts=session.legacy_contracts,
                backend_factory=Backend, catalog=state["catalog"], source_guard=source_guard)
            observation = Backend().current_selection(state["catalog"])
            state["selection"] = observation
            display_target(observation["before"])
            widths = actual_widths(observation["before"])
            for role in ORDER:
                item = rows[role]
                item["members"] = [row for row in state["catalog"]["rows"] if row["role"] == role]
                item["combo"].Items.Clear()
                for row in item["members"]:
                    identity = row["library_identity"]
                    item["combo"].Items.Add(identity["permanent_object_id"] + " | v" + identity["option_version"] + " | DB " + identity["database_version"])
                matched = observation["selections"].get(role)
                item["combo"].SelectedIndex = next((i for i, row in enumerate(item["members"]) if row["member_record_id"] == matched), -1)
                item["width"].Text = widths[role]
            for button in (preview_button, capture_button, calculate_button):
                button.Enabled = True
            invalidate()
            log("Paket ausdrücklich ausgewählt. Vorhandene permanente Materialbindungen wurden anhand ihrer Originaltuple und Quellenpins gelesen.\n" +
                "Ungebundene Schichten brauchen eine explizite Auswahl und Vorschau/Bestätigung.\n" + str(observation["materials"]))
        except Exception as error:
            log("Nicht verfügbar: " + str(error))

    def preview():
        mode = "bind_current_layers" if operation.SelectedIndex == 0 else "import_material_selection"
        result = state["controller"].preview(selected_members(), current_widths(), mode)
        apply_button.Enabled = True
        log("Nur Vorschau · keine Modelländerung.\n" +
            "Paket " + state["catalog"]["base_binding"]["package_id"] + " | " + state["catalog"]["base_identity_sha256"] +
            "\n" + str(selected_members()) + "\nDicken (m): " + str(current_widths()) +
            "\nPlan " + result["plan_sha256"] + "\nToken wird intern gehalten; die gesamte echte native Wand wird vor Anwenden erneut geprüft.")

    def apply():
        answer = MessageBox.Show("Die Vorschau auf die aktuell ausgewählte Wand anwenden?\n" +
            "Vorhandene permanente Material-IDs werden nicht überschrieben. Änderungen erfolgen in einer Transaktion.\n" +
            "Bei Material-/Dickenimport wird ein eigener Wandtyp dupliziert. RVT wird nicht automatisch gespeichert.",
            "MAS · explizite Modelländerung", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2)
        if answer != DialogResult.Yes:
            log("Nicht angewendet. Vorschau bleibt nur eine Vorschau.")
            return
        result = state["controller"].apply(confirmed=True)
        apply_button.Enabled = False
        log(result)

    def capture():
        controller = state["controller"]
        need(controller is not None, "CLIENT_EXPLICIT_ADMITTED_PACKAGE_REQUIRED")
        before = Backend().inspect()
        key = core.observed_scope_id(before["document"]["unique_id"], before["wall"]["unique_id"])
        previous = state["previous"].get(key)
        packet = controller.capture(selected_members(), previous_capture_ref=previous)
        packet["source_refs"] = core.unique_pins(packet["source_refs"] + session.source_refs())
        raw = canonical(packet) + b"\n"
        path = output / ("capture-" + uuid.uuid4().hex + ".json")
        session.replay()
        with path.open("xb") as stream:
            need(stream.write(raw) == len(raw), "CLIENT_CAPTURE_SHORT_WRITE")
            stream.flush()
            os.fsync(stream.fileno())
        reference = {"relative_path": path.relative_to(session.root).as_posix(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        session.reader.read(reference)  # exact original capture and native FD held
        state.update(capture=packet, capture_raw=raw, capture_ref=reference)
        log("Nur gelesen · kein Modell/Store/ENV/ECO-Schreibzugriff.\n" + str(reference) +
            "\nObserved " + key + "\nEigenständige Wand-/Slot-Identitäten und reale Mengen/Schichten/Mesh erfasst.")
        return packet, raw, reference

    def native_guard(packet):
        plan = packet["engineering_plan"]
        catalog = state["catalog"]
        need(catalog is not None and plan["content"].get("common_base_binding") == catalog["base_binding"]
             and plan["content"].get("common_base_identity_sha256") == catalog["base_identity_sha256"]
             and plan["content"].get("source_read_use") == core.CONSUMER_USE,
             "CLIENT_CAPTURE_OUTSIDE_EXPLICIT_ADMITTED_COMMON_PACKAGE")
        members = {row["member_record_id"]: row for row in catalog["rows"]}
        for material in plan["content"]["materials"]:
            identity = material["library_identity"]
            row = members.get(identity["permanent_object_id"])
            need(row is not None and row["role"] == material["role"] and
                 row["library_identity"] == identity and row["release_binding"] == material["release_binding"],
                 "CLIENT_CAPTURE_PERMANENT_TUPLE_OR_COMMON_SOURCE_VERSION_CHANGED")
        # A retained owner/capture target is used only for read-only recheck;
        # model writes always resolve the current UI selection again.
        backend = Backend(plan["target"])
        observation = backend.capture_observation(plan)
        observation["native_association"] = copy.deepcopy(packet["observation"]["native_association"])
        need(session.legacy_contracts.semantic_observation_sha256(observation) ==
             packet["snapshot_identity"]["semantic_observation_sha256"], "CLIENT_NATIVE_WALL_CHANGED_SINCE_CAPTURE")

    def calculate():
        need(state["open"] is True, "CLIENT_GUI_CLOSED_NO_RESUME")
        waiting = state.get("pending_cycle")
        if waiting is None:
            packet, raw, reference = capture()
            request_id = "selected-wall:" + uuid.uuid4().hex
            resume = None
        else:
            need(not waiting["invalidated"] and waiting["result"]["trace"]["execute_sent"] is False,
                 "CLIENT_PENDING_INTENT_CANNOT_EXECUTE_AGAIN_OR_AFTER_CHANGE")
            packet, raw, reference, request_id = (waiting[key] for key in ("packet", "raw", "reference", "request_id"))
            source_guard()
            selected = Backend().inspect()
            need(selected["document"]["unique_id"] == packet["observation"]["document"]["unique_id"]
                 and selected["wall"]["unique_id"] == packet["observation"]["wall"]["unique_id"],
                 "CLIENT_PENDING_SELECTED_WALL_CHANGED")
            native_guard(packet)
            resume = waiting["result"]
        result = feedback.calculate_current(raw, modules=session.feedback_modules, source_guard=source_guard,
            native_guard=lambda: native_guard(packet), request_id=request_id, resume=resume)
        result["source_capture_ref"] = reference
        state["results"] = [result]
        state["accepted_packets"] = {result["wall_unique_id"]: packet}
        if result.get("preparation") is not None:
            state["previous"][packet["observation"]["native_association"]["observed_component_scope_id"]] = reference
        freeze_button.Enabled = result.get("owner_pin") is not None and result.get("status") not in ("unavailable", "pending")
        if result.get("status") == "pending":
            state["pending_cycle"] = {"packet": packet, "raw": raw, "reference": reference,
                "request_id": request_id, "result": result, "invalidated": False}
            pending = result["pending"]
            calculate_button.Enabled = not pending["execute_sent"]
            calculate_button.Text = "4 · A wartet · Ergebnis lesen" if pending["execute_sent"] else "4 · Pfad A fortsetzen"
            continuation = ("A wurde einmal gesendet. Diese Wand · Ergebnis anzeigen liest nur das ursprüngliche Ergebnis; A nicht erneut senden."
                if pending["execute_sent"] else "A wurde noch nicht gesendet. Pfad A fortsetzen liest zuerst dieselbe Vorbereitung und sendet einmalig den ursprünglichen A-Auftrag. Diese Wand · Ergebnis anzeigen setzt die Berechnung nicht fort.")
            log("Pfad A: wartet\nPhase: " + pending["phase"] + "\nRequest: " + pending["request_id"] +
                "\nCapture: " + pending["capture_pin"]["sha256"] + "\nPreparation: " + str(pending["preparation_sha256"]) +
                "\n" + continuation + "\nKein erneutes Capture, kein Abbruch des Owner-Auftrags. Kein automatisches B.")
        elif result.get("owner_pin") is None and (waiting is not None or result["trace"]["execute_sent"]):
            # Uncertain execute responses and invalid resumes cannot become a
            # second A click. Closing the modal GUI discards this local intent.
            state["pending_cycle"] = {"packet": packet, "raw": raw, "reference": reference,
                "request_id": request_id, "result": result, "invalidated": True}
            calculate_button.Enabled = False
            log("Pfad A: " + str(result["status"]) + "\n" + str(result.get("reason", "")) +
                "\nDiese Wand · Ergebnis anzeigen liest nur. Dieser Auftrag wird nicht erneut gesendet.")
        else:
            state["pending_cycle"] = None
            calculate_button.Enabled = True
            calculate_button.Text = "4 · Pfad A berechnen"
            log("Pfad A: " + str(result["status"]) + "\n" + str(result.get("reason", "")) +
                "\nOwner effects: " + str((result.get("trace") or {}).get("owner_effects")) +
                "\nFenster schließen: derselbe akzeptierte Owner-Return wird in fünf Dynamo-Ansichten dargestellt. Kein automatisches B.")

    def show_current():
        wall_uid = Backend().inspect()["wall"]["unique_id"]
        value = transport.read_wall(wall_uid)
        result = feedback.read_accepted(value, modules=session.feedback_modules,
            source_guard=source_guard, native_guard=native_guard)
        need(result["wall_unique_id"] == wall_uid, "CLIENT_SELECTED_WALL_READ_MISMATCH")
        state["results"] = [result]
        state["accepted_packets"] = {wall_uid: strict(value["capture_raw_utf8"].encode("utf-8"))}
        if type(value.get("capture_pin")) is dict and "relative_path" in value["capture_pin"]:
            state["previous"][result["observed_component_scope_id"]] = exact_pin(value["capture_pin"])
        freeze_button.Enabled = result.get("owner_pin") is not None and result.get("status") != "unavailable"
        log("Derselbe akzeptierte Wand-Return gelesen; keine Neuberechnung. Fenster schließen für Dynamo-Vorschau.")

    def show_collection():
        collection = transport.read_collection()
        walls = collection.get("walls")
        need(type(walls) is list and 1 <= len(walls) <= 3, "CLIENT_ACCEPTED_ONE_TO_THREE_WALL_COLLECTION_REQUIRED")
        accepted, packets = [], {}
        for wall in walls:
            value = transport.read_wall(wall["wall_unique_id"])
            result = feedback.read_accepted(value, modules=session.feedback_modules,
                source_guard=source_guard, native_guard=native_guard)
            need(result["wall_unique_id"] == wall["wall_unique_id"] and
                 result["observed_component_scope_id"] == wall["observed_component_scope_id"], "CLIENT_COLLECTION_WALL_ASSOCIATION_MISMATCH")
            accepted.append(result)
            packets[result["wall_unique_id"]] = strict(value["capture_raw_utf8"].encode("utf-8"))
        state["results"] = accepted
        state["accepted_packets"] = packets
        log(str(len(accepted)) + " eigenständige akzeptierte Wand-Returns und ihre jeweiligen nativen Mengen/Schichten/Meshes gelesen.\nFenster schließen: je Wand fünf Ansichten; keine gemeinsame Geometrie, keine ENV/ECO-Neuberechnung.")

    def freeze():
        wall_uid = Backend().inspect()["wall"]["unique_id"]
        result = next((item for item in state["results"] if item["wall_unique_id"] == wall_uid), None)
        need(result is not None and result.get("owner_pin"), "CLIENT_SAME_SELECTED_ACCEPTED_RESULT_REQUIRED")
        answer = MessageBox.Show("Diesen unveränderten akzeptierten Wand-Return als B-Ausgang sichern?\n" +
            "Das ist ein eigener normaler Owner/Store-Befehl. Es startet keine Optimierung.",
            "MAS · explizit sichern", MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2)
        if answer != DialogResult.Yes:
            return
        source_guard()
        current = transport.read_wall(wall_uid)
        checked = feedback.read_accepted(current, modules=session.feedback_modules,
            source_guard=source_guard, native_guard=native_guard)
        need(checked["owner_pin"] == result["owner_pin"], "CLIENT_ACCEPTED_RESULT_CHANGED_BEFORE_FREEZE")
        saved = transport.freeze_result(wall_uid, result["owner_pin"]["sha256"],
            request_id="selected-wall-freeze:" + uuid.uuid4().hex)
        log(saved)

    for item in rows.values():
        item["combo"].SelectedIndexChanged += invalidate
        item["width"].TextChanged += invalidate
    operation.SelectedIndexChanged += invalidate
    package.SelectedIndexChanged += choose_package
    preview_button.Click += run(preview)
    apply_button.Click += run(apply)
    capture_button.Click += run(capture)
    calculate_button.Click += run(calculate)
    show_button.Click += run(show_current)
    collection_button.Click += run(show_collection)
    freeze_button.Click += run(freeze)
    close_button.Click += lambda sender, event: form.Close()
    try:
        before = Backend().inspect()
        display_target(before)
        state["bridge"] = transport.CommonReadBridge(session.root, session.code_pins["bridge_cli"], session.replay, output)
        session.read_bridge = state["bridge"]  # retain normal source handles through Dynamo rendering
        try:
            descriptor = state["bridge"].describe()
            state["descriptor"] = descriptor
            base = descriptor["base_binding"]
            package.Items.Add(base["package_id"] + " | v" + base["package_version"] + " | " + descriptor["base_identity_sha256"])
            package.SelectedIndex = -1  # explicit choice; never latest/default
            log("Paket verfügbar. Bitte bewusst auswählen. Vorschau/Bestätigung ändern kein wissenschaftliches Use/Admission.")
        except Exception as error:
            log("Paketlesen nicht verfügbar: " + str(error) + "\nKein alter Doppelpaket-/Mutable-Library-Fallback. Aktuelle Wand bleibt unverändert.")
        state["open"] = True
        form.ShowDialog()
        session.replay()
        for result in state["results"]:
            capture_packet = state["accepted_packets"].get(result["wall_unique_id"])
            need(capture_packet is not None, "CLIENT_EACH_RENDERED_WALL_CAPTURE_REQUIRED")
            native_guard(capture_packet)
        return {"status": "client_closed", "results": state["results"],
            "capture_ref": state["capture_ref"], "last_failed_effects": state["failed_effects"],
            "native_permanent_binding_schema_changed": False,
            "direct_Store_calls": 0, "automatic_B_freeze": False}
    finally:
        state["open"] = False
        form.Dispose()
