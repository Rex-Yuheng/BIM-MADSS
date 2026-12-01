"""Single candidate validation source; identical owner-local distribution copies.

No filesystem reads, current adoption, calculation or runtime activation.
"""
import base64
import hashlib
import json

SELECTED_CANDIDATE = "state-sha256:83f64839d66389666adcdb1cf1eb9aef8cc8ca487116e6822300a89571d238cf"
EXPECTED_CANDIDATE_MEMBERS = {"component_mode_catalogue":["docs/framework/component_mode_catalog.json",2614,"db1c058ecf2f4ee3b6564e369e332866c12cddfa08863caea37beb1be85fcdfe"],"construction_mode_release_envelope_schema":["docs/framework/construction_mode_release_envelope_v1_0.schema.json",3295,"feec27f01a9d40b1146940947c399229e0b864a6d8c887911c0d80a746f36c79"],"material_mode_catalogue":["docs/framework/material_mode_catalog.json",5324,"b48c141ba3086917179ed96cef680ccb6e4c7062bcf34bc1a9e41350845656bc"],"mode_release_namespace_contract":["docs/framework/mode_release_namespace_contract.json",11696,"9711148ad4ce04230ea5edd5dbad6a8be15e76d0de3fba76e57fae6b5a5d4e36"],"mode_runtime_interface":["docs/framework/mode_runtime_contract.json",3124,"f999f41874cddf5f930494be9bfb819eb247c4c96c5574c9afa63dc6f4e7239d"],"path_runtime_interface":["docs/framework/path_runtime_contract.json",3343,"05598c4fa36efe496f45ad41ae258468cda577d9b49d582aead3bdd0e5433dfb"]}

def _object(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                       parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite_json")))
    if not isinstance(value, dict):
        raise ValueError("object_required")
    return value


def validate_candidate_bundle(raw, state_id):
    if state_id != SELECTED_CANDIDATE:
        raise ValueError("candidate_not_selected")
    bundle = _object(raw)
    if set(bundle) != {"candidate_state_id", "current_state_id", "members"} or bundle["candidate_state_id"] != state_id:
        raise ValueError("candidate_binding")
    if bundle["current_state_id"] != "state-sha256:9dcaae40c04817b5c9dc9f1fb7ee320f8fdfd8daca92074baef8a1a64853f448":
        raise ValueError("predecessor_binding")
    objects = {}
    for row in bundle["members"]:
        if set(row) != {"role", "path", "bytes", "sha256", "base64"}:
            raise ValueError("candidate_member_fields")
        role = row["role"]
        if role in objects or role not in EXPECTED_CANDIDATE_MEMBERS:
            raise ValueError("candidate_member_set")
        if [row["path"], row["bytes"], row["sha256"]] != EXPECTED_CANDIDATE_MEMBERS[role]:
            raise ValueError("candidate_member_identity")
        raw = base64.b64decode(row["base64"], validate=True)
        if base64.b64encode(raw).decode("ascii") != row["base64"] or len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("candidate_member_bytes")
        objects[role] = _object(raw)
    if set(objects) != set(EXPECTED_CANDIDATE_MEMBERS):
        raise ValueError("candidate_missing_member")
    material = objects["material_mode_catalogue"]
    component = objects["component_mode_catalogue"]
    slots = [r["slot_id"] for r in material["ordered_material_slots"]]
    options = [r["option_type_id"] for r in component["ordered_complete_options"]]
    if len(slots) != 20 or len(set(slots)) != 20 or len(options) != 6 or len(set(options)) != 6:
        raise ValueError("catalogue_cardinality")
    return objects
