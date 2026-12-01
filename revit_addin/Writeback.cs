// BIM-MAS Live Link: write one optimization candidate back to the Revit component it was searched for.
//
// MAS sends a plan derived from the saved search (mas-revit-writeback-plan/1.0): the component's
// UniqueId and, per sub-component (canonical slot), the native layer index, the material the search
// saw (expected) and the candidate's material (target), each named by permanent ID and record version.
// Materials are found by the MAS library payload they carry (mas-revit-library-binding/1.0), never by
// name. The original type is never changed: the component gets a duplicated type with the target
// materials, all in one transaction, and the type carries a write-back record (extensible storage).
// Layer widths are set to the candidate's thicknesses when the plan says thickness_mode "set" (2026-11-30);
// with "unchanged" they are not touched. The .rvt is not saved. Restore moves the component back and deletes
// the write-back type when nothing uses it any more.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text.Json;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.ExtensibleStorage;
using Autodesk.Revit.UI;

namespace BimMasLiveLink
{
    public sealed partial class App
    {
        private const string WritebackPlanSchema = "mas-revit-writeback-plan/1.0";
        private const string WritebackTypeRecordSchema = "mas-revit-writeback/1.0";
        private static readonly Guid WritebackSchemaGuid = new Guid("5d3c9a7e-2f41-4b8e-9c6d-8a1e0b7f4c23");

        /// <summary>Pipe entry for writeback_check / writeback_apply / writeback_restore.</summary>
        private object Writeback(string action, JsonElement root)
        {
            // The request document is disposed when Handle returns; a queued job keeps its own copy.
            var request = root.Clone();
            switch (action)
            {
                case "writeback_check":
                    if (!request.TryGetProperty("plan", out var checkPlan)) return new { status = "error", message = "plan required" };
                    return Wait(Enqueue("writeback check", app => WritebackCheck(app, checkPlan)), 60);
                case "writeback_apply":
                    if (!request.TryGetProperty("plan", out var applyPlan) || !request.TryGetProperty("plan_sha256", out var sha))
                        return new { status = "error", message = "plan and plan_sha256 required" };
                    var planSha = sha.GetString();
                    return Wait(Enqueue("writeback apply", app => WritebackApply(app, applyPlan, planSha)), 600);
                case "writeback_restore":
                    string Text(string key) => request.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
                    var (wid, uid, original, created) = (Text("writeback_id"), Text("component_instance_id"),
                                                         Text("original_type_unique_id"), Text("new_type_unique_id"));
                    if (new[] { wid, uid, original, created }.Any(string.IsNullOrEmpty))
                        return new { status = "error", message = "writeback_id, component_instance_id and both type ids required" };
                    return Wait(Enqueue("writeback restore", app => WritebackRestore(app, wid, uid, original, created)), 600);
                default:
                    return new { status = "error", message = "Unknown action: " + action };
            }
        }

        // ------------------------------------------------------------------ plan

        private sealed class PlanLayer
        {
            public int Index;
            public string Slot;
            public bool Change;
            public string ExpectedId, ExpectedVersion, ExpectedWidthMm;
            public string TargetId, TargetVersion, TargetWidthMm;
        }

        private sealed class Plan
        {
            public string WritebackId, RunId, CandidateKey, InstanceId, Category, Suffix, Scope, ThicknessMode;
            public bool Save;
            public List<PlanLayer> Layers = new List<PlanLayer>();
        }

        private static Plan ReadPlan(JsonElement value)
        {
            string S(JsonElement e, string key) => e.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;
            if (S(value, "schema_version") != WritebackPlanSchema) throw new InvalidOperationException("Write-back plan schema required.");
            var plan = new Plan
            {
                WritebackId = S(value, "writeback_id"), RunId = S(value, "run_id"), CandidateKey = S(value, "candidate_key"),
                InstanceId = S(value, "component_instance_id"), Category = S(value, "component_category"),
                Suffix = S(value, "new_type_suffix"), Scope = S(value, "scope"), ThicknessMode = S(value, "thickness_mode"),
                Save = value.TryGetProperty("save", out var save) && save.ValueKind == JsonValueKind.True
            };
            // One instance, never save; layer thickness either unchanged or set to the candidate (Rex 2026-11-30).
            if (plan.Scope != "instance" || (plan.ThicknessMode != "unchanged" && plan.ThicknessMode != "set") || plan.Save)
                throw new InvalidOperationException("Only instance write-back without saving is supported.");
            if (new[] { plan.WritebackId, plan.InstanceId, plan.Suffix }.Any(string.IsNullOrEmpty))
                throw new InvalidOperationException("Write-back plan incomplete.");
            foreach (var row in value.GetProperty("layers").EnumerateArray())
            {
                var expected = row.GetProperty("expected");
                var target = row.GetProperty("target");
                plan.Layers.Add(new PlanLayer
                {
                    Index = row.GetProperty("native_layer_index").GetInt32(), Slot = S(row, "canonical_slot_id"),
                    Change = row.GetProperty("change").GetBoolean(),
                    ExpectedId = S(expected, "permanent_id"), ExpectedVersion = S(expected, "record_version"), ExpectedWidthMm = S(expected, "width_mm"),
                    TargetId = S(target, "permanent_id"), TargetVersion = S(target, "record_version"), TargetWidthMm = S(target, "width_mm")
                });
            }
            if (plan.Layers.Count == 0 || plan.Layers.Select(l => l.Index).Distinct().Count() != plan.Layers.Count)
                throw new InvalidOperationException("Write-back plan layers invalid.");
            return plan;
        }

        // ------------------------------------------------------------------ library materials

        private sealed class LibraryMaterial
        {
            public Material Material;
            public string PermanentId, RecordVersion, Slot;
        }

        /// <summary>Every material that carries a MAS library payload, with its permanent ID, record version and slot.</summary>
        private static List<LibraryMaterial> LibraryMaterials(Document document)
        {
            var read = PayloadStorage().GetMethod("ReadPayload");
            var rows = new List<LibraryMaterial>();
            foreach (var material in new FilteredElementCollector(document).OfClass(typeof(Material)).Cast<Material>())
            {
                var raw = read.Invoke(null, new object[] { material })?.ToString();
                if (string.IsNullOrEmpty(raw)) continue;
                try
                {
                    using var payload = JsonDocument.Parse(raw);
                    var p = payload.RootElement;
                    if (!p.TryGetProperty("schema_version", out var schema) || schema.GetString() != "mas-revit-library-binding/1.0") continue;
                    if (!p.TryGetProperty("material_record_ref", out var reference)) continue;
                    rows.Add(new LibraryMaterial
                    {
                        Material = material,
                        PermanentId = reference.TryGetProperty("permanent_id", out var id) ? id.GetString() : null,
                        RecordVersion = reference.TryGetProperty("record_version", out var version) ? version.GetString() : null,
                        Slot = p.TryGetProperty("canonical_slot_id", out var slot) ? slot.GetString() : null
                    });
                }
                catch (JsonException)
                {
                    // A material with an unreadable payload is simply not a library material.
                }
            }
            return rows;
        }

        private static List<LibraryMaterial> Matches(List<LibraryMaterial> library, string permanentId, string version, string slot) =>
            library.Where(m => m.PermanentId == permanentId && m.RecordVersion == version && (m.Slot == null || m.Slot == slot)).ToList();

        // ------------------------------------------------------------------ thickness

        /// <summary>The MAS rule: binary64 conversion noise only (2 ULP of the expected metres), no design tolerance.</summary>
        private static bool SameWidth(double currentFeet, string expectedMm)
        {
            if (string.IsNullOrEmpty(expectedMm)) return false;
            if (!decimal.TryParse(expectedMm, NumberStyles.Float, CultureInfo.InvariantCulture, out var mm)) return false;
            var expected = (double)(mm / 1000m);
            var current = UnitUtils.ConvertFromInternalUnits(currentFeet, UnitTypeId.Meters);
            var noise = 2 * (Math.BitIncrement(expected) - expected);
            return double.IsFinite(current) && expected - noise <= current && current <= expected + noise;
        }

        private static string Millimetres(double feet) =>
            (UnitUtils.ConvertFromInternalUnits(feet, UnitTypeId.Meters) * 1000).ToString("R", CultureInfo.InvariantCulture);

        // ------------------------------------------------------------------ write-back record on the type

        private static Schema WritebackSchema()
        {
            var schema = Schema.Lookup(WritebackSchemaGuid);
            if (schema != null) return schema;
            var builder = new SchemaBuilder(WritebackSchemaGuid);
            builder.SetSchemaName("BimMasOptimizationWriteback");
            builder.SetDocumentation("BIM-MAS optimization write-back record (" + WritebackTypeRecordSchema + ").");
            builder.SetReadAccessLevel(AccessLevel.Public);
            builder.SetWriteAccessLevel(AccessLevel.Public);
            builder.AddSimpleField("payload", typeof(string));
            return builder.Finish();
        }

        private static JsonElement? TypeRecord(Element type)
        {
            if (type == null) return null;
            var entity = type.GetEntity(WritebackSchema());
            if (entity == null || !entity.IsValid()) return null;
            var raw = entity.Get<string>("payload");
            if (string.IsNullOrEmpty(raw)) return null;
            try { using var json = JsonDocument.Parse(raw); return json.RootElement.Clone(); }
            catch (JsonException) { return null; }
        }

        private static string RecordText(JsonElement? record, string key) =>
            record.HasValue && record.Value.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : null;

        // ------------------------------------------------------------------ inspection

        private sealed class Inspection
        {
            public string State;                     // ready | applied | model_changed | not_layered | in_group
            public List<object> Problems = new List<object>();
            public List<object> Layers = new List<object>();
            public Dictionary<int, Material> Targets = new Dictionary<int, Material>();
            public HostObjAttributes Type;
            public JsonElement? Record;
        }

        private static Inspection Inspect(Document document, Element element, Plan plan)
        {
            var result = new Inspection();
            void Problem(int? index, string code, string message) => result.Problems.Add(new { native_layer_index = index, code, message });
            result.Type = document.GetElement(element.GetTypeId()) as HostObjAttributes;
            var structure = result.Type?.GetCompoundStructure();
            if (structure == null || structure.LayerCount == 0)
            {
                result.State = "not_layered";
                Problem(null, "NOT_LAYERED", "This component has no layer structure in Revit.");
                return result;
            }
            result.Record = TypeRecord(result.Type);
            var library = LibraryMaterials(document);
            bool expectedAll = true, targetAll = true;
            foreach (var layer in plan.Layers)
            {
                if (layer.Index < 0 || layer.Index >= structure.LayerCount)
                {
                    expectedAll = targetAll = false;
                    Problem(layer.Index, "LAYER_MISSING", $"Layer {layer.Index + 1} does not exist in the Revit type {result.Type.Name}.");
                    continue;
                }
                var materialId = structure.GetMaterialId(layer.Index);
                var current = library.FirstOrDefault(m => m.Material.Id == materialId);
                var width = structure.GetLayerWidth(layer.Index);
                var widthKept = SameWidth(width, layer.ExpectedWidthMm);
                var widthTarget = plan.ThicknessMode == "set" ? SameWidth(width, layer.TargetWidthMm) : widthKept;
                bool isExpected = current != null && current.PermanentId == layer.ExpectedId && current.RecordVersion == layer.ExpectedVersion;
                bool isTarget = current != null && current.PermanentId == layer.TargetId && current.RecordVersion == layer.TargetVersion;
                expectedAll &= isExpected && widthKept;
                targetAll &= isTarget && widthTarget;
                if (!widthKept)
                    Problem(layer.Index, "WIDTH_CHANGED", $"Layer {layer.Index + 1} is {Millimetres(width)} mm in Revit and {layer.ExpectedWidthMm} mm in the search.");
                if (layer.Change)
                {
                    var matches = Matches(library, layer.TargetId, layer.TargetVersion, layer.Slot);
                    if (matches.Count == 1) result.Targets[layer.Index] = matches[0].Material;
                    else Problem(layer.Index, matches.Count == 0 ? "TARGET_MISSING" : "TARGET_AMBIGUOUS", matches.Count == 0
                        ? $"{layer.TargetId} (record {layer.TargetVersion}) is not in this project's MAS material library."
                        : $"{layer.TargetId} (record {layer.TargetVersion}) matches {matches.Count} materials in this project.");
                }
                result.Layers.Add(new
                {
                    native_layer_index = layer.Index, canonical_slot_id = layer.Slot, change = layer.Change,
                    current = new { material_name = (document.GetElement(materialId) as Material)?.Name, permanent_id = current?.PermanentId,
                                    record_version = current?.RecordVersion, width_mm = Millimetres(width) },
                    is_expected = isExpected, is_target = isTarget, width_kept = widthKept, width_target = widthTarget, target_width_mm = layer.TargetWidthMm,
                    target_material_name = result.Targets.TryGetValue(layer.Index, out var target) ? target.Name : null
                });
            }
            var applied = RecordText(result.Record, "writeback_id") == plan.WritebackId;
            if (applied && targetAll) { result.State = "applied"; result.Problems.Clear(); return result; }
            // A grouped element cannot get another type on its own (Revit refuses ChangeTypeId inside a group).
            if (element.GroupId != null && element.GroupId != ElementId.InvalidElementId)
            {
                Problem(null, "IN_GROUP", "The component is in a group in Revit.");
                result.State = "in_group";
                return result;
            }
            if (expectedAll && result.Problems.Count == 0) { result.State = "ready"; return result; }
            if (!expectedAll)
                foreach (var layer in plan.Layers.Where(l => l.Index >= 0 && l.Index < structure.LayerCount))
                {
                    var current = library.FirstOrDefault(m => m.Material.Id == structure.GetMaterialId(layer.Index));
                    if (current == null || current.PermanentId != layer.ExpectedId || current.RecordVersion != layer.ExpectedVersion)
                        Problem(layer.Index, "MATERIAL_CHANGED", $"Layer {layer.Index + 1} is {(current == null ? "not a MAS library material" : current.PermanentId + " (record " + current.RecordVersion + ")")} in Revit and {layer.ExpectedId} (record {layer.ExpectedVersion}) in the search.");
                }
            result.State = "model_changed";
            return result;
        }

        /// <summary>The open project that holds the component: exactly one, else the one MAS is linked to.</summary>
        private (Document document, Element element, object refusal) WritebackFind(UIApplication app, string uniqueId)
        {
            var hits = app.Application.Documents.Cast<Document>()
                .Where(d => IsProject(d) && !d.IsLinked && d.GetElement(uniqueId) != null).ToList();
            if (hits.Count == 0) return (null, null, new { status = "not_found", process_id = Environment.ProcessId });
            if (hits.Count > 1)
            {
                var linked = hits.Where(IsConnected).ToList();
                if (linked.Count != 1)
                    return (null, null, new { status = "ambiguous", process_id = Environment.ProcessId, documents = hits.Select(d => d.Title).ToList() });
                hits = linked;
            }
            return (hits[0], hits[0].GetElement(uniqueId), null);
        }

        private object Describe(Document document, Element element, Inspection inspection, object extra = null) => new
        {
            status = "found", process_id = Environment.ProcessId, document = document.Title, path = document.PathName,
            connected = IsConnected(document), read_only = document.IsReadOnly,
            element = new { unique_id = element.UniqueId, category = element.Category?.Name, type_name = inspection.Type?.Name,
                            type_unique_id = inspection.Type?.UniqueId },
            state = inspection.State, problems = inspection.Problems, layers = inspection.Layers,
            applied = inspection.Record.HasValue ? new
            {
                writeback_id = RecordText(inspection.Record, "writeback_id"),
                candidate_key = RecordText(inspection.Record, "candidate_key"),
                original_type_unique_id = RecordText(inspection.Record, "original_type_unique_id")
            } : null,
            extra
        };

        private object WritebackCheck(UIApplication app, JsonElement planJson)
        {
            var plan = ReadPlan(planJson);
            var (document, element, refusal) = WritebackFind(app, plan.InstanceId);
            if (refusal != null) return refusal;
            return Describe(document, element, Inspect(document, element, plan));
        }

        // ------------------------------------------------------------------ apply

        /// <summary>Warnings are recorded and removed (no dialog); any error rolls the whole write-back back.</summary>
        private sealed class WritebackFailures : IFailuresPreprocessor
        {
            public readonly List<string> Warnings = new List<string>();
            public readonly List<string> Errors = new List<string>();

            public FailureProcessingResult PreprocessFailures(FailuresAccessor accessor)
            {
                foreach (var failure in accessor.GetFailureMessages())
                {
                    if (failure.GetSeverity() == FailureSeverity.Warning)
                    {
                        Warnings.Add(failure.GetDescriptionText());
                        accessor.DeleteWarning(failure);
                    }
                    else Errors.Add(failure.GetDescriptionText());
                }
                return Errors.Count > 0 ? FailureProcessingResult.ProceedWithRollBack : FailureProcessingResult.Continue;
            }
        }

        private static void UseFailures(Transaction transaction, WritebackFailures failures)
        {
            var options = transaction.GetFailureHandlingOptions();
            options.SetFailuresPreprocessor(failures);
            options.SetForcedModalHandling(false);
            options.SetClearAfterRollback(true);
            transaction.SetFailureHandlingOptions(options);
        }

        private static bool SameLayers(HostObjAttributes type, Dictionary<int, ElementId> materials, Dictionary<int, double> widths, CompoundStructure reference)
        {
            var structure = type.GetCompoundStructure();
            if (structure == null || structure.LayerCount != reference.LayerCount) return false;
            for (var i = 0; i < structure.LayerCount; i++)
            {
                var wanted = materials.TryGetValue(i, out var id) ? id : reference.GetMaterialId(i);
                var wantedWidth = widths.TryGetValue(i, out var w) ? w : reference.GetLayerWidth(i);
                if (structure.GetMaterialId(i) != wanted || Math.Abs(structure.GetLayerWidth(i) - wantedWidth) > 1e-9
                    || structure.GetLayerFunction(i) != reference.GetLayerFunction(i)) return false;
            }
            return true;
        }

        private object WritebackApply(UIApplication app, JsonElement planJson, string planSha256)
        {
            var plan = ReadPlan(planJson);
            var (document, element, refusal) = WritebackFind(app, plan.InstanceId);
            if (refusal != null) return refusal;
            if (document.IsReadOnly) return new { status = "refused", code = "READ_ONLY", message = "The project is read-only in Revit." };
            var inspection = Inspect(document, element, plan);
            if (inspection.State == "applied") return Describe(document, element, inspection, new { already_applied = true });
            if (inspection.State != "ready")
                return new { status = "refused", code = "MODEL_NOT_AS_SEARCHED", message = "The component in Revit is not the build-up the search used.",
                             problems = inspection.Problems, layers = inspection.Layers };
            var source = inspection.Type;
            var sourceStructure = source.GetCompoundStructure();
            var materials = inspection.Targets.ToDictionary(pair => pair.Key, pair => pair.Value.Id);
            // Thickness mode "set": every layer whose candidate thickness differs from the model gets that width.
            var widths = new Dictionary<int, double>();
            if (plan.ThicknessMode == "set")
                foreach (var layer in plan.Layers)
                    if (!string.IsNullOrEmpty(layer.TargetWidthMm) && layer.Index < sourceStructure.LayerCount
                        && !SameWidth(sourceStructure.GetLayerWidth(layer.Index), layer.TargetWidthMm)
                        && decimal.TryParse(layer.TargetWidthMm, NumberStyles.Float, CultureInfo.InvariantCulture, out var mm))
                        widths[layer.Index] = UnitUtils.ConvertToInternalUnits((double)(mm / 1000m), UnitTypeId.Meters);
            var failures = new WritebackFailures();
            HostObjAttributes written = null;
            var reused = false;
            var changes = new List<object>();
            using (var transaction = new Transaction(document, "BIM-MAS: apply optimization candidate"))
            {
                UseFailures(transaction, failures);
                if (transaction.Start() != TransactionStatus.Started)
                    return new { status = "refused", code = "TRANSACTION_NOT_STARTED", message = "Revit could not start the change. Close open edit modes and try again." };
                try
                {
                    // A type from an earlier apply of this same candidate (same record, same layers) is reused.
                    var siblings = new FilteredElementCollector(document).OfClass(source.GetType()).Cast<HostObjAttributes>()
                        .Where(t => t.Category?.Id == source.Category?.Id).ToList();
                    var baseName = source.Name + plan.Suffix;
                    written = siblings.FirstOrDefault(t => RecordText(TypeRecord(t), "writeback_id") == plan.WritebackId
                                                          && SameLayers(t, materials, widths, sourceStructure));
                    reused = written != null;
                    if (written == null)
                    {
                        var name = baseName;
                        for (var n = 2; siblings.Any(t => t.Name == name); n++) name = $"{baseName} ({n})";
                        written = (HostObjAttributes)source.Duplicate(name);
                        var structure = written.GetCompoundStructure();
                        foreach (var (index, materialId) in materials)
                        {
                            var before = document.GetElement(structure.GetMaterialId(index)) as Material;
                            structure.SetMaterialId(index, materialId);
                            changes.Add(new { native_layer_index = index, before = before?.Name, after = (document.GetElement(materialId) as Material)?.Name });
                        }
                        foreach (var (index, feet) in widths)
                        {
                            changes.Add(new { native_layer_index = index, width_before_mm = Millimetres(structure.GetLayerWidth(index)), width_after_mm = Millimetres(feet) });
                            structure.SetLayerWidth(index, feet);
                        }
                        written.SetCompoundStructure(structure);
                        var record = new Entity(WritebackSchema());
                        record.Set("payload", JsonSerializer.Serialize(new
                        {
                            schema_version = WritebackTypeRecordSchema, writeback_id = plan.WritebackId, plan_sha256 = planSha256,
                            run_id = plan.RunId, candidate_key = plan.CandidateKey, component_category = plan.Category,
                            original_type_unique_id = source.UniqueId, original_type_name = source.Name,
                            written_at_utc = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ", CultureInfo.InvariantCulture),
                            thickness_mode = plan.ThicknessMode,
                            layers = plan.Layers.Where(l => l.Change || widths.ContainsKey(l.Index)).Select(l => new
                            {
                                native_layer_index = l.Index, canonical_slot_id = l.Slot,
                                from_material = new { permanent_id = l.ExpectedId, record_version = l.ExpectedVersion },
                                to_material = new { permanent_id = l.TargetId, record_version = l.TargetVersion },
                                width_mm = new { from = l.ExpectedWidthMm, to = l.TargetWidthMm }
                            })
                        }));
                        written.SetEntity(record);
                    }
                    element.ChangeTypeId(written.Id);
                }
                catch (Exception error)
                {
                    transaction.RollBack();
                    Log.Write("writeback apply failed: " + error);
                    return new { status = "refused", code = "REVIT_REFUSED", message = "Revit refused the change: " + error.Message };
                }
                var committed = transaction.Commit();
                if (committed != TransactionStatus.Committed)
                    return new { status = "rolled_back", code = "REVIT_ROLLED_BACK", message = "Revit rolled the change back.", errors = failures.Errors, warnings = failures.Warnings };
            }
            // Read back what Revit now holds.
            element = document.GetElement(plan.InstanceId);
            var after = Inspect(document, element, plan);
            Log.Write($"writeback {plan.WritebackId} applied in {document.Title}: {source.Name} -> {written.Name} ({after.State})");
            return new
            {
                status = after.State == "applied" ? "applied" : "applied_unconfirmed",
                document = document.Title, path = document.PathName, saved = false,
                instance_unique_id = element.UniqueId,
                original_type = new { unique_id = source.UniqueId, name = source.Name },
                new_type = new { unique_id = written.UniqueId, name = written.Name, reused },
                changes, warnings = failures.Warnings, read_back = Describe(document, element, after)
            };
        }

        // ------------------------------------------------------------------ restore

        private object WritebackRestore(UIApplication app, string writebackId, string uniqueId, string originalTypeId, string newTypeId)
        {
            var (document, element, refusal) = WritebackFind(app, uniqueId);
            if (refusal != null) return refusal;
            var original = document.GetElement(originalTypeId) as ElementType;
            var created = document.GetElement(newTypeId) as ElementType;
            if (original == null)
                return new { status = "refused", code = "ORIGINAL_TYPE_MISSING", message = "The type the component had before no longer exists." };
            if (element.GetTypeId() == original.Id)
                return new { status = "restored", already = true, document = document.Title, type = original.Name, type_deleted = created == null };
            if (created == null || element.GetTypeId() != created.Id || RecordText(TypeRecord(created), "writeback_id") != writebackId)
                return new { status = "refused", code = "TYPE_CHANGED_SINCE", message = "The component no longer has the write-back type. It was changed in Revit after the write-back." };
            var failures = new WritebackFailures();
            var deleted = false;
            using (var transaction = new Transaction(document, "BIM-MAS: restore before write-back"))
            {
                UseFailures(transaction, failures);
                if (transaction.Start() != TransactionStatus.Started)
                    return new { status = "refused", code = "TRANSACTION_NOT_STARTED", message = "Revit could not start the change. Close open edit modes and try again." };
                try
                {
                    element.ChangeTypeId(original.Id);
                    var stillUsed = new FilteredElementCollector(document).WhereElementIsNotElementType()
                        .Any(e => e.GetTypeId() == created.Id);
                    if (!stillUsed) { document.Delete(created.Id); deleted = true; }
                }
                catch (Exception error)
                {
                    transaction.RollBack();
                    Log.Write("writeback restore failed: " + error);
                    return new { status = "refused", code = "REVIT_REFUSED", message = "Revit refused the change: " + error.Message };
                }
                if (transaction.Commit() != TransactionStatus.Committed)
                    return new { status = "rolled_back", code = "REVIT_ROLLED_BACK", message = "Revit rolled the change back.", errors = failures.Errors };
            }
            Log.Write($"writeback {writebackId} restored in {document.Title}: back to {original.Name}, type deleted {deleted}");
            return new { status = "restored", document = document.Title, type = original.Name, type_deleted = deleted, warnings = failures.Warnings };
        }
    }
}
