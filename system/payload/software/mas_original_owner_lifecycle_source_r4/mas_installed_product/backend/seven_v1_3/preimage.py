"""Pure reference algorithm, prepared only; not executed or runtime-qualified."""
import copy
import hashlib
import json

REVIEW = "reviews/source_acceptance.json"
PRIMARY = ["members/M-EW-INTF-001.json", "members/M-EW-CORE-001.json", "members/M-EW-CORE-002.json", "members/M-EW-INSL-001.json", "members/M-EW-INSL-003.json", "members/M-EW-INSL-004.json", "members/M-EW-EXTF-001.json"]
OTHER = ["registration/objects.json", "reviews/path_a_scope_decision.json", "reviews/review_workbook.xlsx"]
ALGORITHM = "col-seven-manifest-review-preimage/1.3-r1"


def reject(message):
    raise ValueError(message)


def parse_strict(raw):
    if raw.startswith(b"\xef\xbb\xbf"):
        reject("BOM")

    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                reject("DUPLICATE_KEY")
            result[key] = value
        return result

    def integer(value):
        if value == "-0":
            reject("NEGATIVE_ZERO")
        result = int(value)
        if not -(2**53 - 1) <= result <= 2**53 - 1:
            reject("INTEGER_RANGE")
        return result

    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=pairs,
                      parse_int=integer, parse_float=lambda _: reject("FLOAT_FORBIDDEN"),
                      parse_constant=lambda _: reject("NONFINITE_FORBIDDEN"))


def canonical(value):
    def check(v):
        if v is None or type(v) is bool:
            return
        if type(v) is int:
            if not -(2**53 - 1) <= v <= 2**53 - 1:
                reject("INTEGER_RANGE")
        elif type(v) is str:
            if any(0xD800 <= ord(c) <= 0xDFFF for c in v):
                reject("SURROGATE")
        elif type(v) is list:
            for child in v:
                check(child)
        elif type(v) is dict:
            for key, child in v.items():
                if type(key) is not str:
                    reject("KEY_TYPE")
                check(key)
                check(child)
        else:
            reject("TYPE_OR_FLOAT")
    check(value)
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def member_preimage(member):
    # All other fields remain, including exact specification, source/evidence pins,
    # scientific scope, release/path identity, producer source commit and limits.
    projected = copy.deepcopy(member)
    del projected["source_review_references"]
    return {"algorithm": "col-seven-material-review-content/1.3-r1", "member": projected}


def manifest_preimage(manifest, index, members, support_bytes):
    """Inputs must first pass the selected closed schemas + graph constraints.

    This is a projection builder, not an authority/admission validator. Before
    issuance REVIEW may be absent; every other dependency must be frozen. At
    consumption rebuild from actual payloads, then check all final hashes too.
    """
    if set(members) != set(PRIMARY) or set(support_bytes) != set(OTHER):
        reject("CLOSED_ELEVEN_PAYLOAD_GRAPH")
    descriptors = {d["path"]: d for d in index["members"]}
    if len(descriptors) != 11 or set(descriptors) != set(PRIMARY + OTHER + [REVIEW]):
        reject("DUPLICATE_OR_EXTRA_PAYLOAD")
    m = copy.deepcopy(manifest)
    for key in ("owner_review_reference", "index_identity", "member_set_sha256"):
        del m[key]
    # Revocation is issued after review against this content preimage. Preserve
    # owner, current-check policy and exact lookup locator/schema/pointer, but
    # exclude only downstream projection byte length/hash. Independent consumer
    # adoption authenticates its final descriptor, epoch and freshness.
    revocation_descriptor = m["revocation_reference"]["lookup_reference"]["descriptor"]
    del revocation_descriptor["bytes"]
    del revocation_descriptor["sha256"]
    i = copy.deepcopy(index)
    i["members"] = []
    for path in sorted(descriptors):
        d = copy.deepcopy(descriptors[path])
        if path in PRIMARY or path == REVIEW:
            del d["bytes"]
            del d["sha256"]
        else:
            raw = support_bytes[path]
            if d["bytes"] != len(raw) or d["sha256"] != sha(raw):
                reject("SUPPORT_PIN")
        if path in PRIMARY:
            d["reviewed_content_sha256"] = sha(canonical(member_preimage(members[path])))
        i["members"].append(d)
    i["object_paths"] = sorted(i["object_paths"])
    i["objects"] = sorted(i["objects"], key=lambda o: o["record_path"])
    for obj in i["objects"]:
        # The source-review document is downstream. Bind exact location/schema,
        # but not its final bytes/hash. Other references keep their full pins.
        for reference in obj["review_pointers"]:
            descriptor = reference["descriptor"]
            if descriptor["path"] != REVIEW:
                reject("REVIEW_POINTER_TARGET")
            del descriptor["bytes"]
            del descriptor["sha256"]
    return {"algorithm": ALGORITHM, "manifest": m,
            "index_locator": {"path": manifest["index_identity"]["path"],
                              "schema_version": manifest["index_identity"]["schema_version"]},
            "index": i}


def reviewed_manifest_preimage_sha256(manifest, index, members, support_bytes):
    return sha(canonical(manifest_preimage(manifest, index, members, support_bytes)))
