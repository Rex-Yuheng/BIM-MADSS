# BIM-MADSS sample data and format guide

The installer in this release is an empty shell. It contains the complete program but no source data: no SIRADOS cost or technical records, no ÖKOBAUDAT extracts, no thermal-conductivity catalogue and no building model from the thesis. To try the system, import the synthetic samples below. To use it on real projects, convert your own data into the same formats.

**All values in the samples are invented.** Identifiers, prices, environmental factors and texts were generated or scaled and do not describe any real product, price list or building. Field names such as `source.name` or `price_context.rate_basis` keep the wording of the format, not real source data. Do not use the samples for design decisions.

## Contents

The files are in `BIM-MADSS_Samples.zip`, attached to the GitHub release `thesis-2026-12-01`.

| File | Package kind | Format |
|---|---|---|
| `SYNTHETIC_Materials_User_Format.zip` | Material options (176 records, the four external-wall slots) | `mas-evidence-batch/1.2` (user format) |
| `SYNTHETIC_Scaffolding_Example.zip` | Scaffolding kits (2 kits) | `mas-portable-reference-package/1.0` |
| `SYNTHETIC_Removal_Disposal_Example.zip` | Removal and disposal rules (83 rules plus vocabulary) | `bim-mas-removal-rules/1.0` |
| `SYNTHETIC_Materials_Library.rvt` | Revit 2026 project with the 176 materials, each bound to its material record | Revit material with MAS library binding |
| `SYNTHETIC_Wall_Model.rvt` | The same materials plus one layered external wall type and four walls (12 × 8 m, 3 m high) | Revit 2026 project |
| `material-library-format.md` | Full reference of the material package format | |
| `tools/rvt_spec_from_package.py`, `tools/create_rvt_sample.ps1` | Build the two Revit files from any material package | |

## Run the samples

1. Install BIM-MADSS with `Setup MAS.cmd` from the installer zip. Close Revit and register the add-in with `revit_addin\Install-RevitAddin.ps1`.
2. Open `SYNTHETIC_Wall_Model.rvt` in Revit 2026. In Dynamo, open the installed MAS graph and run it once. The MAS client opens and connects to the model.
3. Step 1 (Data packages): load the three sample zips, one per package kind (Materials, Removal and disposal, Scaffolding). The status reads "3 of 3 loaded".
4. Step 2 (Economic scenario): keep the defaults or enter your own rates.
5. Step 3 (Facades and scaffolding): read the facades, confirm the preview and choose kit `LK4-W09` or `LK3-W06`.
6. Step 4 (Model): read the model, confirm the preview and lock it. Then start a Full assessment, and optionally a search for alternative assemblies for one external wall. The sample library has only a few material options with complete data, so the search finds few usable combinations and pauses early. The search itself and the Pareto front work the same as with a full library.

The thermal check needs the thermal-conductivity catalogue, which is empty in the public build. U-values are therefore reported as unavailable and the U-value search constraint cannot be switched on. `thermal_check/_tools/build_catalogue.py` builds the catalogue from your own material package.

## Converting your own data

General rules for all three packages:

* JSON files are UTF-8 and sit at the root of the zip, without a containing folder.
* A package is identified by `package_id` and `package_version`. Once a version is imported, the same identifier with different bytes is refused (`POOL_PACKAGE_VERSION_CONTENT_CONFLICT`). Raise `package_version` for every change, even a rebuild of identical content with new file dates.
* A record is identified by its id and version. A changed record needs a new record version. Otherwise the import is refused with `POOL_CANONICAL_VERSION_CONTENT_CONFLICT`.
* Keep missing values missing. Do not fill gaps with zero, averages or values of another product. The system reports such items as unavailable and keeps the rest of the result.

### Material options

Use the user format described in `material-library-format.md`. In short:

* `manifest.json` (`mas-evidence-batch/1.2`) declares `package_id`, `package_version`, `producer_domain: "user_provided"`, `purpose: "source_data_transport_only"`, the exact member files with their SHA-256 hashes and the list of records.
* `records.json` (`mas-evidence-batch-records/1.4`) holds one record per material option: `record_id`, `permanent_id`, `record_version`, `category` and `data`. Under `data`, `material_identity` names the namespace, permanent id and database version, `profile` carries the physical, environmental (`ENV_candidate`), installed-cost (`complete_installed_service`) and social (`source_SOC`) facts, and each entry of `Uses` names the functional slot (`canonical_slot_id`) and the service life.
* `reviews.json` (`mas-evidence-batch-reviews/1.2`) binds every record and field to the hash of its content. Hashes use canonical JSON: sorted keys, compact separators, non-ASCII characters kept.
* Supporting documents go to `attachments/<sha256>`.

The easiest start is to open the sample, keep its structure and replace identities and facts with your own. Each record needs at least a slot, a registered thickness where the slot has one, the GWP modules A1–A3 and C3 or C4 per native reference unit, an installed-service price per unit, and a service life.

### Scaffolding kits

`manifest.json`:

```json
{"package_id": "MY_Scaffolding", "package_kind": "scaffolding", "package_version": "1.0",
 "schema_version": "mas-portable-reference-package/1.0"}
```

`records.json` (`mas-portable-reference-records/1.0`) lists one record per kit, with `record_id` = `<kit_id>@<version>` and `data` in the schema `mas-scaffold-kit/1.1`:

* `kit_id`, `label`, `system` (`facade_scaffold`), `load_class`, `width_class`, `currency` (`EUR`), `net_basis` (`net`)
* `geometry_method: "sum_actual_facade_length_times_height"`: the scaffold area is the sum of length × height of the facades read from the model
* `applicable_phases`: `construction` and `replacement`
* `rates.setup` and `rates.dismantling` in `EUR/m2`, and `rates.rental` in `EUR/(m2*week)` with `period_weeks` and `included_weeks`. Each rate holds `amount_lexeme` (the price as text), `unit`, `included` and `excluded` work items, `pricing_condition` and `source` (`name`, `original_id`, `version_or_period`).
* `price_context`: `rate_basis` and `reference_period` of the prices

### Removal and disposal rules

`manifest.json`:

```json
{"package_id": "MY_Removal_Disposal", "package_kind": "removal_disposal", "package_version": "1.0",
 "schema_version": "bim-mas-removal-rules/1.0", "vocabulary": "mas-rule-vocabulary.json"}
```

* `rules.json` (`bim-mas-removal-rules/1.0`) holds the rules. Each rule (`bim-mas-removal-rule/1.0`) has an `id`, a `cost_code` (`C_D` removal only, `C_W` treatment and disposal only, `C_DW` both in one quote), `applicability` (element, layers, work scope), `dimensions` (material classes, system, thickness band, location, destination, unit), `scope` (component, primary and optional layers, quantity, events), `conditions`, an optional `mutual_exclusion_group` and the `price` (`mittel_eur`, `unit`, `price_period` and the source position).
* `mas-rule-vocabulary.json` defines the material classes and families, the cost codes and the fact rules that derive layer facts from the model. Copy it unchanged from the sample unless you add new material classes.

The rule matcher picks, per layer and event, the rule whose dimensions fit the material class and thickness of the layer. Layers without a matching rule stay unavailable for removal and disposal cost.

### Revit material library and model

MAS does not read material names. It reads a binding stored on each Revit material (extensible storage, schema `0ce0724a-f9c0-49c8-9593-349948735362`):

```json
{"canonical_slot_id": "external_wall_insulation", "kind": "material",
 "material_record_ref": {"permanent_id": "<permanent id>", "record_version": "<record version>"},
 "schema_guid": "0ce0724a-f9c0-49c8-9593-349948735362", "schema_version": "mas-revit-library-binding/1.0"}
```

To build the Revit files for your own material package:

```powershell
python samples\tools\rvt_spec_from_package.py MY_Materials.zip materials.json model.json MYLIB
```

Then open Revit 2026 with the BIM-MADSS add-in loaded (any project open) and run:

```powershell
pwsh samples\tools\create_rvt_sample.ps1 -Spec materials.json -Out C:\temp\MY_Materials_Library.rvt
```

```powershell
pwsh samples\tools\create_rvt_sample.ps1 -Spec model.json -Out C:\temp\MY_Wall_Model.rvt
```

In your own building model, bring the materials in with **Manage > Transfer Project Standards > Materials** from the library file and assign them to the layers in **Edit Type > Structure**. Layer thicknesses should equal the registered thickness of the material record. A layer whose thickness differs is reported as a mismatch and its values stay unavailable.
