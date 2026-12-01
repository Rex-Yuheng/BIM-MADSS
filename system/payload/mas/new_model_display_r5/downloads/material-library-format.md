# MAS Material Library ZIP: transport and usable source inputs

First transfer **Materials** from the paired **Revit_Materials.rvt** using Revit's native **Transfer Project Standards**, assign layers in **Edit Type > Structure** and design the model. Open the installed **MAS Assessment** Dynamo graph in Manual mode and choose **Run** once to open the MAS client. In its **Material library**, choose **Import ZIP** for the paired **Materials.zip**, or **Use existing library**, then choose the intended release. A Web upload is not required.

MAS supplies the current project/session and retains the import request. Ordinary user-provided packages need no account, signature file, publisher enrollment or software edit. They remain `user_provided / not_independently_verified`; import does not create independent review, scientific eligibility or certification. Explicitly update **Path A** after model/material edits, or start **Path B** analysis to open Web reporting. Valid same-input GWP is reused; opening or refreshing a report does not calculate.

Start with the bundled [synthetic material example](synthetic-material-example.zip) for the envelope, identity, profile, Use and field-scope structure. Its invented, incomplete scientific facts are not a calculation-ready template. Replace identities and facts with your own exact sourced content.

## Three different readiness states

1. **Import readiness:** valid structure, membership, hashes, identities, versions, units and reference closure. Partial records may import successfully.
2. **Calculation readiness:** the selected profile/Use supplies supported source inputs, and the actual BIM quantities/specification, source applicability, saved method/scenario and required events are bound. The import summary separately reports **ENV source inputs**, **Initial installation service inputs** and **SOC source facts**. It is not permission to calculate every claim.
3. **Reference-range readiness:** the selected functional slot's imported ENV UUID set has exact versions and comparable supported 50-year factors/coverage. A usable actual material can still have an unavailable comparison range.

Missing, ambiguous, unsupported, not applicable and known zero are different. Preserve typed gaps; do not fill them with averages, proxies, guessed conversions or zero. Geometry and independent supported results remain usable.

## ZIP and identity

Place UTF-8 JSON at the ZIP root, without a containing folder:

| File | `schema_version` |
| --- | --- |
| `manifest.json` | `mas-evidence-batch/1.2` |
| `records.json` | `mas-evidence-batch-records/1.4` |
| `reviews.json` | `mas-evidence-batch-reviews/1.2` |

Necessary attachments use `attachments/<lowercase-sha256>` and exact byte counts/hashes. Deduplicate identical original bytes. No executable code, absolute paths or `../` paths. Limits:64 MiB uploaded ZIP,256 MiB expanded.

The manifest declares `package_id`, `package_version`, `producer_domain:"user_provided"`, `purpose:"source_data_transport_only"`, exact `members` and `records`. Records declare `record_id`, `permanent_id`, `record_version`, `source_schema_version:"mas-user-material-normalized-record/1.0"`, `category`, `data`, `source_refs`, `review_refs`, `limits`, `known_missing`.

Use stable declared identities: `authority_namespace_id`, `permanent_object_id`, `database_version`; profile and Use IDs must agree throughout. Do not copy another producer's identity. Package, database, physical specification, record, ENV dataset and method versions are separate. Changed record content needs a new record version/hash; a new package version alone cannot overwrite an old record. Preserve unchanged records exactly.

## Active fact paths and coverage

The existing normalized shapes are:

| Purpose | Direct shape under `data` | Grouped shape under `data` |
| --- | --- | --- |
| Identity | `material_identity`, `Source` | `library_object_identity`, `database_version` |
| Profile | `profile` | `technical_evidence.profiles[i]` |
| Applications | `Uses[j]` | `technical_evidence.selected_Uses[j]` |
| Physical facts | `profile.physical` | `…profiles[i].physical_profile` |
| ENV facts | `profile.ENV_candidate` | `…profiles[i].bounded_ENV` |
| Initial installed service | `profile.complete_installed_service` | `…profiles[i].complete_installed_service` |
| SOC facts | `profile.source_SOC` | `…profiles[i].source_SOC` |
| Lifetime | `Uses[j].service_life` | `…selected_Uses[j].service_life` |

Each Use names exact permitted profile IDs, object identity and the selected21-slot catalogue's `canonical_slot_id`. Material names/ID prefixes do not select applications. Supply typed physical specification, including registered thickness where applicable, separately from the actual BIM layer thickness; a real mismatch remains unavailable.

`reviews.json` binds `material_identity`, `record_ref`, `data_sha256`, `scope` and optional `claimed_reviews`. Field descriptors use `field_id`, `source_profile_id`, `permitted_use_ids`, `facet`, `data_pointer`, `value_sha256`. Facets are `physical`, `environment`, `initial_cost`, `social`, `service_life`. For example, a grouped ENV field points to `/technical_evidence/profiles/0/bounded_ENV` and names its exact profile/Uses. Source-view pointers add `/data` to that path.

Put facts in an explicitly declared active field. A fact in `reference_attachments_outside_all_review_field_roots` is not automatically an active input, even when it is the same product. Declare the exact own fact/provenance in the supported active shape and version real changes. MAS does not scan arbitrary attachments to fill gaps or borrow another product's method, factor or lifetime.

## ENV: exact own facts, then actual quantities

For the selected native-volume route, supply the exact dataset UUID **and version**, own method UUID **and version**, explicit GWP-total label and impact numerator unit `kg CO2 eq.`, native reference unit `m3`, reference amount1, source material/reference state and applicability. Equivalent kg CO₂-eq. spellings are accepted; grams or compound per-area units are not silently converted. A valid kg/area-native source can be imported but is unsupported by this selected m3 route. Never infer a method label/version from UUID or unit alone.

This abbreviated **accepted own-source declaration example** uses the actual EXTF010 R2 field shape. Its numbers and supplied-paste scope belong only to that source; do not use them for another product:

```json
{
  "current_Source_Owner_selected_bounded_preparation_binding": {
    "dataset_uuid": "5541250a-f8d8-4c67-9f24-47ab54686c30",
    "dataset_version": "20.26.070",
    "native_reference_unit": "m3",
    "native_reference_amount": "1",
    "own_declared_native_method_and_modules": {
      "method_uuid": "a7ea142a-9749-11ed-a8fc-0242ac120002",
      "method_version": "24.01.000",
      "method_labels": ["Globales Erwärmungspotenzial - total (GWP-total)"],
      "indicator_unit": "kg CO2 eq.",
      "module_records": [
        {"module": "A1-A3", "value_literal": "1236.76691106449"},
        {"module": "C4", "value_literal": "28.245337540142"}
      ]
    }
  }
}
```

Place this kind of own declaration within `bounded_ENV` (or `ENV_candidate`), with exact source/page/field pointers, original scenario and limits. Supported module rows carry `module` and `value_literal`; same-module alternatives need an explicit supported source selection. Keep LCIA-method and reference-flow UUIDs distinct from product-dataset UUIDs. The existing exact same-dataset `reference_exchange.original_declared_quantity_fields.meanAmount` route can supply an otherwise missing reference amount; it is not any production exchange or an inferred conversion.

The 50-year cumulative result requires A1-A3, MAS-derived B4 and at least one applicable C3/C4. If both C3 and C4 are distinct processes, explicitly declare `C_coverage:{"selected_C_modules":["C3","C4"],"process_relationship":"distinct"}`. Do not sum overlapping alternatives or invent a missing C module. MAS generates its own binding reference; producers do not fabricate `source_selection_ref`. D is separate and never offsets A–C; absent D does not block the main result.

Declare `Use.service_life` with source unit `a`/`years`, exact BBSR row/function/condition and provenance. Supported typed forms include `value_type:"exact", exact_years:45` or `value_type:"inclusive_lower_bound", minimum_years:50, lower_bound_inclusive:true`, with incompatible bounds null. These illustrate types, not universal lifetimes. ≥50 is not exact50; a lower bound below50 cannot determine replacement events. Conditional applicability remains conditional. **MAS derives the single shared ENV/ECO schedule and B4 for0<t<50; do not import a precomputed B4 total.**

BIM must supply genuinely bound actual quantities for the same source product/state. A cured/rendered layer volume does not automatically equal supplied-paste product volume. No general area/mass/density/thickness back-conversion is authorized. Source factor availability alone does not bind actual project life, terminal C scenario or applicability.

## ECO: initial service is not full LCC

Inside the active `complete_installed_service`, a supported source branch uses **one** of `amount_eur`, `Mittel`, `C_whole_original_Mittel_EUR_m2`, plus `native_unit`/`unit`, EUR, explicit installed-service purpose/coverage and `effective_price_context.tax_basis` (`NET`, `net` or `net_excluding_MwSt`). Keep the exact source price context in `price_date`, `price_date_lexeme` or `effective_price_context.price_database_version`.

Accepted R2 example: `Mittel:26.2`, `EP:24.35`, `unit:"EUR/m2"`, `price_date:"07/26"`, own complete installed-service group and declared net context. MAS selected26.2; EP and material/labour/equipment traces are not added or substituted. Preserve exact scope, exclusions/unknowns, source position and Use. Do not assert human tax verification from a null source event.

If `reviewed_cost_fields` is present, its existing labelled branch takes priority: `Selected installed-service Mittel`, `VAT basis`, `Source price context` and exact original unit display. Do not leave contradictory active branches. New user-provided records can use the direct source branch; the word “reviewed” is not a new independent-review grant.

Actual billing quantity, installation event, permitted Use, specification and saved economic scenario are external requirements. Initial q×Mittel readiness does not mean complete six-category50-year LCC. Replacement/maintenance/removal/disposal, shared scaffolding, event coverage and deduplication need their own original evidence. Missing full LCC stays Unknown with supported independent items; no fabricated allocation or duplicated shared charge.

## SOC and reference ranges

Declare exact source SOC facts in a qualified `source_SOC` field. An explicit `source_SOC` child of a covered physical facet is also read through the original field scope. Preserve original standard, value/lexeme, source pointers, applicability, unreviewed/placeholder flags and limits. A material fire class is not assembly fire resistance. Source-fact presence is not a SOC score, activated constraint, full SOC assessment or compliance.

Reference ranges use actually imported product ENV UUIDs for each functional slot, not all sales profiles or method UUIDs. Duplicate products/thicknesses do not create new UUID members. Products with no ENV UUID stay outside that set; a known UUID with unresolved version, factors or50-year comparability remains a visible blocking member. Complete comparable method/modules/life/native basis and actual layer specification are needed; import or actual-value readiness alone cannot promise a range. Explicit RC multi-source recipes require their supported route, not a forced single UUID.

## Hashes, evidence and recovery

Member hashes use original file bytes. Record refs hash the canonical whole record; `data_sha256` hashes canonical `data`; field hashes use the exact pointed value. Canonical JSON is UTF-8, sorted keys, compact separators, non-ASCII preserved and finite numbers with MAS/Python-compatible spelling. Update manifest and reference closure after edits.

Retain required reproducible numeric facts, units, identity/version, operative conditions and field/page pointers. An exact ÖKOBAUDAT/EPD URL can replace long explanatory prose, not those facts. Keep original source evidence deduplicated; normal calculation does not fetch web pages or reopen ZIPs. Claimed reviews never create independent verification.

Import findings identify record/reference, code and pointer. Fix only affected facts/versions and explicitly submit the corrected package. If outcome is Unknown, use **Read import status** or **Recover original import** for the retained request; do not retry a new upload blindly. Shared-pool commit and project binding are separate. After registration, choose the release and assess the model. Registration does not edit Revit. MAS reads the transferred materials' structured permanent ID and record version, not material names or file paths; it does not create, update or backfill materials.
