// BIM-MAS Live Link: build the SYNTHETIC sample project of the public release (materials with a MAS library
// binding and, optionally, four walls of one layered type). Only used to make example files.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;

namespace BimMasLiveLink
{
    public sealed partial class App
    {
        internal static class SampleBuilder
        {
            public static object Create(UIApplication app, string specPath, string outPath)
            {
                if (string.IsNullOrWhiteSpace(outPath)) return new { status = "error", message = "out path required" };
                using var spec = JsonDocument.Parse(File.ReadAllText(specPath));
                var root = spec.RootElement;
                var template = app.Application.DefaultProjectTemplate;
                var document = string.IsNullOrEmpty(template) || !File.Exists(template)
                    ? app.Application.NewProjectDocument(UnitSystem.Metric)
                    : app.Application.NewProjectDocument(template);
                var write = PayloadStorage().GetMethod("WritePayload");
                var made = new Dictionary<string, ElementId>();
                int walls = 0;
                using (var t = new Transaction(document, "BIM-MADSS synthetic sample"))
                {
                    t.Start();
                    foreach (var m in root.GetProperty("materials").EnumerateArray())
                    {
                        var name = m.GetProperty("name").GetString();
                        var id = Material.Create(document, name);
                        var material = (Material)document.GetElement(id);
                        material.Color = new Color(200, 200, 200);
                        write.Invoke(null, new object[] { material, m.GetProperty("payload").GetString() });
                        made[name] = id;
                    }
                    if (root.TryGetProperty("wall_type", out var wt))
                    {
                        var basic = new FilteredElementCollector(document).OfClass(typeof(WallType)).Cast<WallType>()
                            .First(w => w.Kind == WallKind.Basic);
                        var type = (WallType)basic.Duplicate(wt.GetProperty("name").GetString());
                        var layers = new List<CompoundStructureLayer>();
                        foreach (var l in wt.GetProperty("layers").EnumerateArray())
                        {
                            var function = (MaterialFunctionAssignment)Enum.Parse(typeof(MaterialFunctionAssignment), l.GetProperty("function").GetString());
                            var width = UnitUtils.ConvertToInternalUnits(l.GetProperty("width_mm").GetDouble(), UnitTypeId.Millimeters);
                            layers.Add(new CompoundStructureLayer(width, function, made[l.GetProperty("material").GetString()]));
                        }
                        var structure = CompoundStructure.CreateSimpleCompoundStructure(layers);
                        structure.StructuralMaterialIndex = 2;
                        type.SetCompoundStructure(structure);
                        type.get_Parameter(BuiltInParameter.FUNCTION_PARAM)?.Set(1); // Exterior
                        var level = new FilteredElementCollector(document).OfClass(typeof(Level)).Cast<Level>().OrderBy(v => v.Elevation).First();
                        var r = root.GetProperty("rectangle");
                        double M(string key) => UnitUtils.ConvertToInternalUnits(r.GetProperty(key).GetDouble(), UnitTypeId.Meters);
                        var (a, b, h) = (M("length_m"), M("width_m"), M("height_m"));
                        var corners = new[] { new XYZ(0, 0, 0), new XYZ(a, 0, 0), new XYZ(a, b, 0), new XYZ(0, b, 0) };
                        for (var i = 0; i < 4; i++)
                        {
                            var wall = Wall.Create(document, Line.CreateBound(corners[i], corners[(i + 1) % 4]), type.Id, level.Id, h, 0, false, true);
                            wall.get_Parameter(BuiltInParameter.WALL_STRUCTURAL_USAGE_PARAM)?.Set(1); // Bearing
                            walls++;
                        }
                    }
                    t.Commit();
                }
                var options = new SaveAsOptions { OverwriteExistingFile = true };
                document.SaveAs(outPath, options);
                document.Close(false);
                return new { status = "created", path = outPath, materials = made.Count, walls };
            }
        }
    }
}
