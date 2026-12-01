"""Source-only material field selection; injected Owner pool port, no runtime admission."""
import copy
import json
import hashlib
import re

class MaterialReadError(ValueError):
    pass

def _need(condition, code):
    if not condition:
        raise MaterialReadError(code)

def _pointer(document, path):
    value = document
    for token in path.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        if type(value) is list:
            _need(re.fullmatch(r"0|[1-9][0-9]*",token), "MATERIAL_EXACT_ARRAY_INDEX_REQUIRED")
            value=value[int(token)]
        else:
            value=value[token]
    return value

def _kind(value):
    if value is None: return "null"
    if type(value) is bool: return "boolean"
    if type(value) is int: return "integer"
    if type(value) is float: return "number"
    if type(value) is str: return "string"
    if type(value) is list: return "array"
    return "object"

REF_KEYS = {"mode_id","producer_domain","source_schema_version","permanent_id","record_version","sha256"}
RULE = "col-material-static-normalized-record/1.0"

def _canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()

def _load(wrapper_ref, load_record):
    _need(type(wrapper_ref) is dict and set(wrapper_ref) == REF_KEYS,
          "MATERIAL_EXACT_SIX_KEY_WRAPPER_REQUIRED")
    _need(all(type(v) is str and v and v == v.strip() for v in wrapper_ref.values()),
          "MATERIAL_EXACT_REF_TEXT_REQUIRED")
    _need(wrapper_ref["mode_id"] == "material_mode" and
          wrapper_ref["producer_domain"] == "construction_options_library",
          "MATERIAL_MODE_AND_ORIGINAL_PRODUCER_REQUIRED_COMPONENT_DEFERRED")
    if re.match(r"^[MC]-",wrapper_ref["permanent_id"]):
        raise MaterialReadError("MATERIAL_LEGACY_CODE_REQUIRES_EXPLICIT_MIGRATION")
    _need(re.fullmatch(r"[A-Z][A-Z0-9]*(?:-[A-Z][A-Z0-9]*)*-[0-9]{3,}",wrapper_ref["permanent_id"]) and
          re.fullmatch(r"[0-9a-f]{64}",wrapper_ref["sha256"]), "MATERIAL_CANONICAL_REF_REQUIRED")
    _need(callable(load_record), "MATERIAL_OWNER_VALIDATED_POOL_PORT_REQUIRED")
    loaded = load_record(copy.deepcopy(wrapper_ref))
    _need(type(loaded) is dict and loaded.get("record_ref") == wrapper_ref and
          type(loaded.get("raw")) is bytes, "MATERIAL_POOL_RECORD_BINDING_CHANGED")
    raw = loaded["raw"]
    _need(hashlib.sha256(raw).hexdigest() == wrapper_ref["sha256"], "MATERIAL_WHOLE_ROW_HASH_CHANGED")
    def pairs(items):
        result = {}
        for k,v in items:
            _need(k not in result,"MATERIAL_DUPLICATE_JSON_KEY")
            result[k]=v
        return result
    try:
        row = json.loads(raw,object_pairs_hook=pairs,
                         parse_constant=lambda _: (_ for _ in ()).throw(MaterialReadError("MATERIAL_NONFINITE_JSON")))
        _need(_canonical(row) == raw and loaded.get("record") == row,
              "MATERIAL_CANONICAL_RAW_PARSED_RECORD_CONFLICT")
    except (UnicodeError,json.JSONDecodeError,TypeError):
        raise MaterialReadError("MATERIAL_VALID_CANONICAL_ROW_REQUIRED") from None
    _need(all(row.get(k) == wrapper_ref[k] for k in ("permanent_id","record_version","source_schema_version")),
          "MATERIAL_WRAPPER_SOURCE_IDENTITY_CHANGED")
    validation = loaded.get("validation")
    _need(type(validation) is dict and set(validation) == {"rule_version","status","known_missing","limits"} and
          validation["rule_version"] in (RULE,"col-material-static-normalized-record/1.1") and validation["status"] in ("valid","incomplete") and
          type(validation["known_missing"]) is list and type(validation["limits"]) is list and
          type(loaded.get("validation_ref")) is dict and bool(loaded["validation_ref"]),
          "MATERIAL_OWNER_RECORD_STATIC_BINDING_REQUIRED")
    return row, loaded

def read_field(wrapper_ref, *, source_profile_id, use_identity, field_pointer, load_record):
    row, loaded = _load(wrapper_ref, load_record)
    return _read_loaded_field(row, loaded, wrapper_ref, source_profile_id, use_identity, field_pointer)


def read_fields(wrapper_ref, *, requests, load_record):
    """Validate one immutable record per batch; every field retains its Use checks."""
    row, loaded = _load(wrapper_ref, load_record)
    return [copy.deepcopy(_read_loaded_field(row, loaded, wrapper_ref, **request)) for request in requests]


def _read_loaded_field(row, loaded, wrapper_ref, source_profile_id, use_identity, field_pointer):
    if loaded["validation"]["rule_version"]=="col-material-static-normalized-record/1.1":
        return _read_normal3(row,loaded,wrapper_ref,source_profile_id,use_identity,field_pointer)
    technical = row["data"]["technical_evidence"]
    profiles = [(i,p) for i,p in enumerate(technical["profiles"]) if p["source_profile_id"] == source_profile_id]
    uses = [(i,u) for i,u in enumerate(technical["selected_Uses"]) if u["use_id"] == use_identity["use_id"]]
    _need(len(profiles) == len(uses) == 1, "MATERIAL_EXACT_PROFILE_AND_USE_REQUIRED")
    profile_index, profile = profiles[0]
    use_index, use = uses[0]
    if row["data"].get("schema_version") == "col-canonical-local-material-data/1.0":
        identity = row["data"].get("library_object_identity")
        _need(type(identity) is dict and set(identity) == {"authority_namespace_id","option_version","permanent_object_id"} and
              all(type(v) is str and v and v == v.strip() for v in identity.values()) and
              identity["permanent_object_id"] == wrapper_ref["permanent_id"] and
              identity["option_version"] == wrapper_ref["record_version"] and
              type(row["data"].get("database_version")) is str and bool(row["data"]["database_version"]),
              "MATERIAL_CANONICAL_LOCAL_ROOT_IDENTITY_REQUIRED")
        _need(type(use_identity) is dict and set(use_identity) == {"use_id","canonical_slot_id","object_identity"} and
              use_identity["object_identity"] == identity and
              all(use.get(k) == use_identity[k] for k in ("use_id","canonical_slot_id")) and
              use.get("source_profile_id") == source_profile_id,
              "MATERIAL_EXACT_USE_IDENTITY_AND_PROFILE_REQUIRED")
        for selected in (profile, use):
            nested = selected.get("object_identity")
            _need(nested is None or (type(nested) is dict and nested == identity),
                  "MATERIAL_PROFILE_USE_OBJECT_SCOPE_CHANGED")
    else:
        _need(type(use_identity) is dict and set(use_identity) == {"use_id","canonical_slot_id","object_identity"} and
              all(use.get(k) == v for k,v in use_identity.items()) and
              use.get("source_profile_id") == source_profile_id, "MATERIAL_EXACT_USE_IDENTITY_AND_PROFILE_REQUIRED")
        identity = use.get("object_identity")
        _need(type(identity) is dict and set(identity) == {"authority_namespace_id","option_version","permanent_object_id"} and
              identity.get("permanent_object_id") == wrapper_ref["permanent_id"] and
              identity.get("option_version") == wrapper_ref["record_version"] and
              profile.get("object_identity") == identity, "MATERIAL_PROFILE_USE_OBJECT_SCOPE_CHANGED")
    _need(type(field_pointer) is str and field_pointer.startswith("/") and
          not re.search(r"~(?![01])",field_pointer), "MATERIAL_EXACT_JSON_POINTER_REQUIRED")
    profile_root = "/data/technical_evidence/profiles/" + str(profile_index)
    use_root = "/data/technical_evidence/selected_Uses/" + str(use_index)
    common = ("/data/library_object_identity","/data/technical_evidence/material_core",
              "/data/technical_evidence/physical_grain","/data/technical_evidence/preserved_limits")
    allowed = (profile_root,use_root,*common)
    _need(any(field_pointer == p or field_pointer.startswith(p+"/") for p in allowed),
          "MATERIAL_FIELD_OUTSIDE_SELECTED_PROFILE_USE_OR_COMMON_PROVENANCE")
    view_kind = ("profile_source_field" if field_pointer == profile_root or field_pointer.startswith(profile_root+"/") else
                 "Use_source_field" if field_pointer == use_root or field_pointer.startswith(use_root+"/") else "common_provenance")
    reason = None
    try:
        value = _pointer(row, field_pointer)
        if value is None:
            reason = "SOURCE_EXPLICIT_NULL"
    except (KeyError, IndexError, TypeError):
        value = None
        reason = "SOURCE_FIELD_NOT_SUPPLIED"
    return {"schema_version":"col-material-static-field-view/1.0-source-candidate",
            "record_ref":copy.deepcopy(wrapper_ref),
            "binding":{"source_profile_id":source_profile_id,"use_identity":copy.deepcopy(use_identity),"field_pointer":field_pointer},
            "value":value,"source_json_type":_kind(value),"availability":"unavailable" if reason else "present",
            "reason":reason,
            "view_kind":view_kind,"reader_asserts_signed_field":False,
            "scope_limits":{"profile":profile.get("limits"),"Use":use.get("limits"),"technical":technical.get("preserved_limits")},
            "source_refs":row["source_refs"],"review_refs":row["review_refs"],
            "limits":row["limits"],"known_missing":row["known_missing"],
            "validation":copy.deepcopy(loaded["validation"]),"validation_ref":copy.deepcopy(loaded["validation_ref"]),
            "scientific_ready":False,"numeric_project_readiness":False,"Store_grant_created":False}


def _read_normal3(row,loaded,ref,pid,identity,path):
    data=row['data'];direct='material_identity' in data
    profiles=[data['profile']] if direct else data['technical_evidence']['profiles']
    uses=data['Uses'] if direct else data['technical_evidence']['selected_Uses']
    selected=[(i,p) for i,p in enumerate(profiles) if p['source_profile_id']==pid]
    _need(type(identity) is dict and 'use_id' in identity and set(identity)<={'use_id','canonical_slot_id','object_identity'},'MATERIAL_EXACT_USE_IDENTITY_REQUIRED')
    found=[(i,u) for i,u in enumerate(uses) if u['use_id']==identity['use_id']]
    _need(len(selected)==len(found)==1,'MATERIAL_EXACT_PROFILE_AND_USE_REQUIRED')
    pi,profile=selected[0];ui,use=found[0]
    _need(pid in use.get('profile_ids',[use['source_profile_id']] if 'source_profile_id' in use else []),'MATERIAL_EXACT_USE_IDENTITY_AND_PROFILE_REQUIRED')
    for key in set(identity)-{'use_id'}:
        actual=use.get(key)
        if key=='canonical_slot_id':
            from .normal3_library_r1 import declared_use_slot
            actual=declared_use_slot(use)
        if key=='object_identity':
            from .normal3_library_r1 import registered_identity
            registered=registered_identity(data)
            if type(identity[key]) is dict and set(identity[key])==set(registered):
                if actual is not None:
                    _need(all(actual.get(k)==registered[k] for k in ('authority_namespace_id','permanent_object_id'))
                          and ('database_version' not in actual or actual['database_version']==registered['database_version']),
                          'MATERIAL_EXACT_USE_IDENTITY_AND_PROFILE_REQUIRED')
                actual=registered
            elif actual is None and not direct:actual=data['library_object_identity']
        _need(actual==identity[key],'MATERIAL_EXACT_USE_IDENTITY_AND_PROFILE_REQUIRED')
    _need(type(path) is str and path.startswith('/data/') and not re.search(r'~(?![01])',path),'MATERIAL_EXACT_JSON_POINTER_REQUIRED')
    common=('/data/material_identity','/data/library_object_identity','/data/database_version','/data/name_de')
    fields=loaded.get('field_index',[])
    allowed=[('/data'+field['data_pointer']) for field in fields if field['source_profile_id']==pid and field['use_id']==identity['use_id']]
    _need(path in common or any(path==p or path.startswith(p+'/') for p in allowed),'MATERIAL_FIELD_OUTSIDE_SELECTED_PROFILE_USE_OR_COMMON_PROVENANCE')
    reason=None
    try:
        value=_pointer(row,path)
        if value is None:reason='SOURCE_EXPLICIT_NULL'
    except (KeyError,IndexError,TypeError):value=None;reason='SOURCE_FIELD_NOT_SUPPLIED'
    return dict(schema_version='col-material-static-field-view/1.1-source-candidate',record_ref=copy.deepcopy(ref),
        binding=dict(source_profile_id=pid,use_identity=copy.deepcopy(identity),field_pointer=path),value=value,
        source_json_type=_kind(value),availability='unavailable' if reason else 'present',reason=reason,
        view_kind='common_provenance' if path in common else 'profile_Use_scoped_source_field',
        scope_limits=dict(profile=profile.get('limits'),Use=use.get('limits')),source_refs=row.get('source_refs',[]),
        review_refs=row.get('review_refs',[]),limits=row.get('limits',[]),known_missing=row.get('known_missing',[]),
        validation=copy.deepcopy(loaded['validation']),validation_ref=copy.deepcopy(loaded['validation_ref']),
        scientific_ready=False,numeric_project_readiness=False,Store_grant_created=False)
