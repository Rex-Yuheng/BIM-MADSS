"""Unified assessment boundary. Historical conversion is a separate operation."""
import re

COUNTS = {"foundation": 4, "external_wall": 4, "internal_wall": 3,
          "floor": 5, "roof": 4, "window": 1}
RETIRED_SLOTS = {"foundation_flooring", "foundation_waterproofing_protection"}
LEGACY_ROOF_SLOT = "roof_weatherproofing_covering"
ROOF_SLOTS = {"roof_waterproofing": "RF-WPRF", "roof_surface": "RF-SURF"}
REMOVED_FIELDS = {"mode_id", "mode_session_id", "regional_factor", "regional_multiplier",
                  "regional_coefficient", "regional_dataset_id", "regional_eligibility",
                  "replacement_time_index"}


def validate_catalogue(catalogue):
    if catalogue.get("schema_version") != "mas-unified-assessment-catalogue/1.0":
        raise ValueError("UNIFIED_CATALOGUE_SCHEMA")
    slots = catalogue.get("material_slots", [])
    count = len(slots)
    if (catalogue.get("main_components") != list(COUNTS) or count not in (21, 22)
            or catalogue.get("material_slot_count", count) != count):
        raise ValueError("EXACT_SIX_COMPONENT_CATALOGUE_REQUIRED")
    by_id = {row["slot_id"]: row for row in slots}
    if len(by_id) != count or RETIRED_SLOTS.intersection(by_id):
        raise ValueError("UNIQUE_CURRENT_SLOT_IDENTITIES_REQUIRED")
    expected = {**COUNTS, "roof": 5} if count == 22 else COUNTS
    if {c: sum(r["main_component_id"] == c for r in slots) for c in expected} != expected:
        raise ValueError("EXACT_CATALOGUE_COMPONENT_COUNTS")
    optional = {row["slot_id"] for row in slots if row.get("optional") is True}
    if count == 22:
        if (LEGACY_ROOF_SLOT in by_id or optional != {"roof_surface"} or
                any(by_id.get(slot, {}).get("main_component_id") != "roof"
                    or by_id[slot]["permanent_id_prefix"] != prefix for slot, prefix in ROOF_SLOTS.items())):
            raise ValueError("ROOF_WATERPROOFING_AND_OPTIONAL_SURFACE_REQUIRED")
    elif optional or ROOF_SLOTS.keys() & by_id.keys():
        raise ValueError("PREDECESSOR_ROOF_SLOT_INVENTORY_CHANGED")
    for slot, label in (("floor_screed", "Floor Screed"), ("floor_covering", "Floor Covering")):
        if not any(r["slot_id"] == slot and r["display_name"] == label and
                   r["main_component_id"] == "foundation" for r in slots):
            raise ValueError("FOUNDATION_SCREED_COVERING_DISTINCT_IDENTITIES_REQUIRED")
    validate_active_payload(catalogue)


def validate_identity(identity, slot_id, catalogue):
    expected = {"authority_namespace_id", "permanent_object_id", "database_version"}
    if type(identity) is not dict or set(identity) - {"option_version"} != expected or any(
            type(identity[k]) is not str or not identity[k] for k in expected):
        raise ValueError("CANONICAL_IDENTITY_FIELDS_REQUIRED")
    if "option_version" in identity and (type(identity["option_version"]) is not str or not identity["option_version"]):
        raise ValueError("EXACT_OPTION_VERSION_REQUIRED")
    rows = [r for r in catalogue["material_slots"] if r["slot_id"] == slot_id]
    if len(rows) != 1 or not re.fullmatch(re.escape(rows[0]["permanent_id_prefix"]) + r"-[0-9]{3,}",
                                        identity["permanent_object_id"]):
        raise ValueError("CANONICAL_ID_OR_EXACT_SLOT_MISMATCH_USE_EXPLICIT_MIGRATION")
    number = identity["permanent_object_id"].rsplit("-", 1)[1]
    if int(number) <= 0 or f"{int(number):03d}" != number:
        raise ValueError("CANONICAL_ORDINAL_REQUIRED")
    return identity


def validate_active_payload(value):
    """Apply to new task inputs, never to retained signed bytes or frozen history."""
    if type(value) is dict:
        if REMOVED_FIELDS.intersection(value):
            raise ValueError("REMOVED_MODE_OR_REGIONAL_INPUT")
        for key, item in value.items():
            validate_active_payload(key)
            validate_active_payload(item)
    elif type(value) is list:
        for item in value:
            validate_active_payload(item)
    elif type(value) is str and re.search(r"\b[MC]-[A-Z]{2}-[A-Z]{3,5}-[0-9]{3,}\b", value):
        raise ValueError("LEGACY_ID_REQUIRES_EXPLICIT_MIGRATION")


def validate_registered_application(binding, catalogue):
    """Registered identity and declared application are separate normal3 facts.

    This checks the DTO. Original pool lookup still proves the exact profile,
    covered physical facts and Use before a native effect.
    """
    identity=binding['library_identity'];release=binding['release_binding'];ref=binding['imported_record_ref'];use=binding['qualified_Use_ref']
    if any(type(v) is not dict for v in (identity,release,ref,use)) or type(identity.get('permanent_object_id')) is not str:
        raise ValueError('REGISTERED_EXACT_PROFILE_RECORD_APPLICATION_USE_REQUIRED')
    user_record = (ref.get('producer_domain'), ref.get('source_schema_version')) == (
        'user_provided', 'mas-user-material-normalized-record/1.0')
    if user_record:
        # Public user packages declare application through exact indexed Uses.
        # Their identifiers are not a COL numbering-prefix inference.
        if any(type(identity.get(key)) is not str or not identity[key] for key in (
                'authority_namespace_id', 'permanent_object_id', 'database_version')):
            raise ValueError('CANONICAL_IDENTITY_FIELDS_REQUIRED')
        validate_active_payload(identity)
    else:
        registry=[s for s in catalogue['material_slots'] if re.fullmatch(re.escape(s['permanent_id_prefix'])+r'-[0-9]{3,}',identity.get('permanent_object_id',''))]
        if len(registry)!=1:raise ValueError('REGISTERED_CURRENT_CATALOGUE_ID_REQUIRED')
        validate_identity(identity,registry[0]['slot_id'],catalogue)
    if set(identity)!={'authority_namespace_id','permanent_object_id','database_version'}:
        raise ValueError('CANONICAL_NATIVE_SOURCE_PROFILE_PHYSICAL_USE_BINDING_CHANGED')
    if (set(release)!={'schema_version','record_ref','source_profile_id','physical_specification_key'}
            or release['schema_version']!='mas-canonical-native-record-binding/1.1'
            or set(ref)!={'producer_domain','source_schema_version','permanent_id','record_version','sha256'}
            or release['record_ref']!=ref or ref['permanent_id']!=identity['permanent_object_id']
            or release['source_profile_id']!=binding['source_profile_id']
            or type(release['physical_specification_key']) is not str or not re.fullmatch('sha256:[0-9a-f]{64}',release['physical_specification_key'])
            or set(use)!={'use_id','canonical_slot_id','object_identity'} or not use['use_id']
            or use['canonical_slot_id']!=binding['canonical_slot_id'] or use['object_identity']!=identity
            or use['canonical_slot_id'] not in {row['slot_id'] for row in catalogue['material_slots']}):
        raise ValueError('REGISTERED_EXACT_PROFILE_RECORD_APPLICATION_USE_REQUIRED')
    return identity
