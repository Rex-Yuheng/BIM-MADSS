"""Read-only exact historical COL mapping; no native migration planner."""
import hashlib
import json


def exact_history_target(identity, history_raw, expected_sha256):
    if hashlib.sha256(history_raw).hexdigest() != expected_sha256:
        raise ValueError("COL_HISTORY_PIN_MISMATCH")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("DUPLICATE_COL_HISTORY_JSON_KEY")
            result[key] = value
        return result
    history = json.loads(history_raw, object_pairs_hook=pairs,
                         parse_constant=lambda _: (_ for _ in ()).throw(ValueError("NONFINITE_COL_HISTORY")))
    rows = [r for r in history["identifier_aliases"] if r["old"] == identity]
    if len(rows) != 1:
        raise ValueError("EXACT_COL_HISTORY_TUPLE_REQUIRED")
    target = rows[0]["canonical"]
    if any(target[k] != identity[k] for k in identity if k != "permanent_object_id"):
        raise ValueError("COL_HISTORY_TUPLE_SCOPE_CHANGED")
    return {k: v for k, v in target.items() if k != "mode_id"}
