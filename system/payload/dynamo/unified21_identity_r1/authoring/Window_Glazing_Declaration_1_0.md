# Optional glazing declaration for a user-authored Revit window

This route supplies **glazing-only** inputs for optional early-design exploration.
It does not describe a complete window, frame, opening width, thermal performance
or a whole-window thickness. Ordinary window capture works without this claim;
missing declarations remain local pending evidence.

The route reads an explicit user declaration stored in native, typed Revit shared
instance parameters. It is **not an independent geometry verification**. The
captured provenance says `user_declared_native_parameters_not_independently_verified`.
No source review, material Use, performance or engineering approval follows from it.

## Supported declaration

Use this version only for one standalone window instance with **one monolithic
pane of one exact glazing material product/version**. The pane has one declared
plane area and one uniform pane thickness. The selected catalogue must contain
the `window_glazing` slot, and the transferred native glazing material must retain
its exact portable product ID, record version and declared slot carrier.

This version does not support insulated glazing units with multiple panes or
cavities, laminates/mixed materials, multiple glazing products, nested/shared
window assemblies or a frame/glazing whole-product performance claim. Do not label
those systems `single_material_single_pane`. Their capture remains visible with
pending glazing evidence. A later supported declaration would need its own
composition, source and quantity semantics; do not add pane areas or thicknesses
to imitate a single pane.

## Set up the parameters using Revit

1. Keep your existing shared-parameter file. In Revit **Manage → Shared
   Parameters**, browse to the adjacent `MAS_Glazing_Shared_Parameters_1_0.txt`.
   This does not replace the parameters already bound in your project. Restore
   your preferred shared-parameter file after selecting these definitions.
2. In **Manage → Project Parameters → Add → Shared parameter**, select each of
   the six definitions below. Bind it to the **Windows** category as an
   **Instance** parameter. Keep the supplied data type and GUID. A same-name
   ordinary parameter or a newly created GUID is not equivalent. Existing family
   parameters can be used only when they have these same shared GUIDs, types and
   instance scope.
3. Transfer materials from your selected library through Revit's native tools and
   assign the actual glazing material in your window family/type as usual. MAS
   reads this inventory; it does not create materials or repair their identities.
4. On the selected window instance, fill the four text parameters with the exact
   values below. Copy the product ID and record version from the selected imported
   library record, not a similar material name. There must be exactly one native
   material matching that tuple and exactly one declared `window_glazing` material
   in the instance inventory. Other materials remain outside the expressly
   declared glazing-only scope; they are not reclassified as frame performance.
5. Enter the pane's plane area and uniform pane thickness in the two typed
   quantities. Use explicit units in Revit, for example `9 m²` or `6 mm`, to avoid
   dependence on current project display units. Supply your actual evidenced
   values. Do not use window opening/bounding-box/mesh area, total glass surface
   area across faces, frame width, pane count multipliers or volume/area division.
6. Use the normal MAS selected-elements capture. Capture reads the parameters by
   GUID in the current Revit API context and stores their native values, data
   types, owner/material identities and the API's SI conversions. Check that the
   optional inputs say `window_glazing_only` with your exact product/version,
   declared area and pane thickness. A capture or an ordinary read does not run
   optimization or analysis. Start a separate explicit optional run only after
   its source inputs and scope are available.

| Parameter | Type | Required value / meaning |
| --- | --- | --- |
| MAS_Glazing_Declaration | Text | `mas-native-window-glazing-declaration/1.0` |
| MAS_Glazing_Assembly | Text | `single_material_single_pane` |
| MAS_Glazing_Product_ID | Text | Exact transferred glazing product permanent ID |
| MAS_Glazing_Record_Version | Text | Exact material record version |
| MAS_Glazing_Plane_Area | Area | Actual evidenced single-pane plane area, positive |
| MAS_Glazing_Pane_Thickness | Length | Actual evidenced uniform pane thickness, positive |

The six fixed GUIDs and types are in the adjacent shared-parameter file. Capture
compares each GUID and `Definition.GetDataType()` with the selected Revit SDK's
Text, Area or Length specification. It converts Revit internal ft²/ft with
`UnitUtils.ConvertFromInternalUnits` to m²/m exactly once. The native declared
quantity grain is `window_glazing_single_pane_declared_native_parameter`.
It does not use `GetMaterialArea` as glazing plane area, nor derive m³ from the
declared area/thickness. The original material takeoff and native window width/
height remain separate provenance. Missing volume-dependent cost inputs stay gaps.

Missing, zero, wrong-type or wrong-GUID values, an unsupported declaration version,
an ambiguous/missing exact material/version/slot, another glazing product, a nested
assembly or a declared multipane/mixed system leaves this route pending. Fix the
actual input or use an appropriate supported scope; a name change is not a repair.

This software route targets the existing Revit 2026 file 26.5.0.55 / Dynamo
3.7.0.11777 host baseline and its original API-context/source checks. Shipping the
definitions does not prove that a particular model has these facts. Real native
capture and the selected source's scientific applicability remain separate evidence.
