# Insulating glazing: native declaration 1.1

Use this declaration for one exact transferred insulating-glass product in a native
window or a native curtain panel. It describes glazing only, not the frame or the
complete window. MAS reads the declared instance parameters; it does not independently
measure them or create materials. The existing single-pane declaration 1.0 is unchanged.

1. Keep your existing shared-parameter file. Select the adjacent
   `MAS_Glazing_Shared_Parameters_1_1.txt` in Revit's shared-parameter dialog.
2. Bind its definitions as **instance** parameters to the relevant Windows, Doors or
   Curtain Panels categories. Keep the exact GUIDs and native data types. Restore your
   preferred shared-parameter file afterward.
3. Use Revit's native tools to assign the transferred product to the actual glazing.
   Its permanent ID, record version and `window_glazing` slot must match the selected
   MAS library. MAS does not infer this relationship from the material name.
4. Fill the parameters below from the actual designed assembly. The example numbers
   illustrate the input format only; they do not provide quantities for your project.
5. Run the normal selected-elements capture/analysis. Missing, conflicting or stale
   inputs remain local diagnostics. Viewing or editing these parameters does not
   start analysis or optimization.

| Parameter | Revit type | Value |
|---|---|---|
| MAS_Glazing_Declaration | Text | `mas-native-window-glazing-declaration/1.1` |
| MAS_Glazing_Assembly | Text | `insulating_glass_unit` |
| MAS_Glazing_Product_ID | Text | Exact transferred permanent ID |
| MAS_Glazing_Record_Version | Text | Exact material version, without reformatting |
| MAS_Glazing_Plane_Area | Area | Net finished glazing plane area, counted once |
| MAS_Glazing_Glass_Material_Thickness | Length | Sum of solid glass pane thicknesses |
| MAS_Glazing_Assembly_Thickness | Length | Total glazing thickness including cavities |
| MAS_Glazing_Build_Up_mm | Text | Ordered pane/cavity array in millimetres, e.g. `[6,12,6]` |

Use explicit Revit units, such as `12 mm` and `3 m²`. A double unit has three array
entries; a triple unit has five. Every entry must be positive. The array sum must
match assembly thickness, and its glass entries must match glass-material thickness.
MAS checks the declared sequence against the selected product specification; equal
total thickness alone does not prove that two assemblies match.

Area is neither the opening area nor both glass faces added together. Do not multiply
it by the pane count. Cavity-inclusive thickness is never converted into solid glass
volume. A source-native area input uses the net area once. Source quantities on other
routes need their own qualified basis; the declaration does not supply density or mass.

Door-category objects qualify only when the native API proves that they belong to a
curtain wall's panel set and they carry this explicit declaration. Ordinary doors,
frames, mullions, nested assemblies and multiple glazing products are not promoted
to glazing by their names. Their geometry remains visible with a diagnostic.

Optimization uses each candidate's registered assembly specification and the frozen
glazing reference area. Candidate quantities are design estimates, not new Revit
observations. Changing total thickness bounds requires an explicit new search.
