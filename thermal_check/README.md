# Thermal (U value) feature, V2.1 experimental

Module: Setup_opt/payload/mas/thermal_r1 (built-in lambda / Ug catalogue for the 22 sub-component
slots, U = 1/(Rsi + sum d/lambda + Rse) per DIN 4108-4 / DIN EN ISO 6946, GEG Anlage 7 and Anlage 1 limits).

Value policy: original value of the package first; otherwise a supplemented value taken at the
conservative (unfavourable) end of the published range (default scenario).
Optional value scenario 'favourable' (UI select "Supplemented values", optimization Maximum U, API key
value_scenario): supplemented values move to `favourable_value`; original values never change.

Tools (run from the repository root):
- build_catalogue.py <records.json> <materials_v2.json> <thermal_r1 dir>  rebuild catalogue.json for a new package
- merge_thermal_shared.py <V2.1 root>   additive, run-once merge into shared files (already applied)
- add_manifest_members.py <Setup_opt>   upsert thermal_r1 files into release_artifact_manifest.json; run BEFORE repin

Tests (17): cd Setup_opt\payload\mas ; python -B -m unittest thermal_r1.tests.test_thermal
Frontend rebuild: cd frontend_v30 ; python _build_v30.py ..\Setup_opt\payload\mas\new_model_display_r5\index.html
Repin: $env:BIM_MAS_SETUP='<setup folder>'; $env:BIM_MAS_REPIN_BASE='8a2e10e'; python _tools\repin.py
