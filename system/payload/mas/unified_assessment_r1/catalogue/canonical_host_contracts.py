"""R5 native storage primitives; external-wall constants are adapter-local."""
import hashlib
import json
import math

SCHEMA_GUID = "0ce0724a-f9c0-49c8-9593-349948735362"
SCHEMA_NAME = "MASMaterialLibraryBindingR1"
STORAGE_CONTRACT = "mas-revit-library-binding/1.0"
ORDER = ("EXTF", "INSL", "CORE", "INTF")
SLOTS = {"CORE": "external_wall_core_structure", "EXTF": "external_wall_exterior_finish",
         "INSL": "external_wall_insulation", "INTF": "external_wall_interior_finish"}
FUNCTIONS = {"EXTF": "Finish1", "INSL": "ThermalAirLayer", "CORE": "Structure", "INTF": "Finish2"}
GROSS_FACADE_METHOD = "gross_native_facade_work_envelope/1.0"
GROSS_FACADE_STATEMENT = (
    "Gross scaffold work envelope from native exterior face horizontal and vertical spans; "
    "openings and edge recesses are included."
)
LEVEL_FACADE_METHOD = "native_level_constrained_facade_work_envelope/1.0"
FACADE_METHOD_STATEMENTS = {
    GROSS_FACADE_METHOD: GROSS_FACADE_STATEMENT,
    LEVEL_FACADE_METHOD: (
        "Scaffold work envelope from native exterior face width and Revit wall base and top level constraints. "
        "Openings and edge recesses are included. The base constraint does not establish scaffold setup grade."
    ),
}


def facade_level_span(proof, visible):
    need(type(proof) is dict and set(proof) == {'base', 'top', 'location_z_internal_ft',
         'attached_at_base', 'attached_at_top', 'base_extension_internal_ft',
         'top_extension_internal_ft', 'profile_sketch_id'},
         'FACADE_LEVEL_EXACT_NATIVE_CONSTRAINT_PROOF_REQUIRED')

    def length(value):
        need(type(value) in (int, float) and math.isfinite(value), 'FACADE_LEVEL_FINITE_NATIVE_LENGTH_REQUIRED')
        return value

    def elevation(level):
        need(type(level) is dict and set(level) == {'element_id', 'unique_id', 'version_guid',
             'project_elevation_internal_ft', 'offset_internal_ft'}
             and type(level['element_id']) is int and level['element_id'] > 0
             and type(level['unique_id']) is str and bool(level['unique_id'])
             and type(level['version_guid']) is str and bool(level['version_guid']),
             'FACADE_LEVEL_EXACT_CONSTRAINT_LEVEL_REQUIRED')
        return length(level['project_elevation_internal_ft']) + length(level['offset_internal_ft'])

    base, top = elevation(proof['base']), elevation(proof['top'])
    location = proof['location_z_internal_ft']
    need(type(location) is list and len(location) == 2, 'FACADE_LEVEL_EXACT_LOCATION_CURVE_REQUIRED')
    need(proof['attached_at_base'] is False and proof['attached_at_top'] is False
         and length(proof['base_extension_internal_ft']) == length(proof['top_extension_internal_ft']) == 0
         and type(proof['profile_sketch_id']) is int and proof['profile_sketch_id'] == -1,
         'FACADE_LEVEL_ATTACHED_EXTENDED_OR_PROFILE_EDITED_WALL_UNSUPPORTED')
    lower, upper, noise = visible[4:7]
    need(math.isfinite(top - base) and top - base > noise
         and all(abs(length(z) - base) <= noise for z in location)
         and lower >= base - noise and upper <= top + noise,
         'FACADE_LEVEL_CONSTRAINT_AND_EXTERIOR_GEOMETRY_INCONSISTENT')
    return top - base, base, top


def facade_work_envelope(normal, loops):
    """Derive the two spans from the exact native exterior boundary."""
    def point(value):
        need(type(value) is list and len(value) == 3
             and all(type(x) in (int, float) and math.isfinite(x) for x in value),
             'FACADE_ENVELOPE_FINITE_NATIVE_POINT_REQUIRED')
        return value

    nx, ny, nz = point(normal)
    norm = math.hypot(nx, ny)
    need(abs(norm - 1) <= 8 * math.ulp(1.0) and abs(nz) <= 8 * math.ulp(1.0),
         'FACADE_ENVELOPE_VERTICAL_PLANAR_FACE_REQUIRED')
    need(type(loops) is list and 0 < len(loops) <= 128 and
         all(type(loop) is list and len(loop) >= 3 for loop in loops)
         and sum(map(len, loops)) <= 2048, 'FACADE_ENVELOPE_BOUNDED_NATIVE_BOUNDARIES_REQUIRED')
    basis = (-ny / norm, nx / norm)
    need(all(type(edge) is list and len(edge) == 2 for loop in loops for edge in loop),
         'FACADE_ENVELOPE_EXACT_LINE_ENDPOINTS_REQUIRED')
    endpoints = [point(p) for loop in loops for edge in loop for p in edge]
    noise = 8 * max(math.ulp(abs(x)) for p in endpoints for x in p)
    origin = endpoints[0]

    def project(p):
        x, y = p[0] - origin[0], p[1] - origin[1]
        need(abs(x * nx + y * ny) <= noise, 'FACADE_ENVELOPE_NONCOPLANAR_EDGE')
        return x * basis[0] + y * basis[1], p[2]

    polygons = []
    for loop in loops:
        need(all(math.dist(a, b) > noise and math.dist(b, loop[(i + 1) % len(loop)][0]) <= noise
                 for i, (a, b) in enumerate(loop)), 'FACADE_ENVELOPE_NATIVE_LOOP_OPEN_OR_DEGENERATE')
        vertices = [project(p) for edge in loop for p in edge]
        us, zs = zip(*vertices)
        corners = vertices[::2]
        signed = math.fsum(a[0] * b[1] - a[1] * b[0]
                           for a, b in zip(corners, corners[1:] + corners[:1]))
        need(abs(signed) > noise * max(max(us) - min(us), max(zs) - min(zs)),
             'FACADE_ENVELOPE_NATIVE_LOOP_DEGENERATE')
        polygons.append((min(us), max(us), min(zs), max(zs), signed, corners))

    candidates = []
    for i, (left, right, low, high, signed, _) in enumerate(polygons):
        if all(j == i or (left + noise < lo and hi < right - noise and low + noise < zlo
                         and zhi < high - noise and (signed > 0) != (other_sign > 0))
               for j, (lo, hi, zlo, zhi, other_sign, _) in enumerate(polygons)):
            candidates.append(i)
    need(len(candidates) == 1, 'FACADE_ENVELOPE_ONE_UNAMBIGUOUS_NATIVE_OUTER_LOOP_REQUIRED')
    outer = candidates[0]
    left, right, low, high, _, boundary = polygons[outer]

    def edges(corners):
        return list(zip(corners, corners[1:] + corners[:1]))

    def intersects(first, second):
        (a, b), (c, d) = first, second
        if any(max(a[k], b[k]) + noise < min(c[k], d[k])
               or max(c[k], d[k]) + noise < min(a[k], b[k]) for k in (0, 1)):
            return False

        def side(p, q, r):
            determinant = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
            return 0 if abs(determinant) <= noise * math.dist(p, q) else 1 if determinant > 0 else -1

        return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0

    def contains(boundary_edges, point):
        u, z = point
        return sum((a[1] > z) != (b[1] > z) and
                   u < a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1])
                   for a, b in boundary_edges) % 2 == 1

    boundary_edges = edges(boundary)
    ring_edges = [edges(row[-1]) for row in polygons]
    for ring in ring_edges:
        for index, (a, b) in enumerate(ring):
            _, c = ring[(index + 1) % len(ring)]
            first = (b[0] - a[0], b[1] - a[1])
            second = (c[0] - b[0], c[1] - b[1])
            cross = first[0] * second[1] - first[1] * second[0]
            need(abs(cross) > noise * max(math.hypot(*first), math.hypot(*second))
                 or math.fsum(a * b for a, b in zip(first, second)) >= 0,
                 'FACADE_ENVELOPE_NATIVE_LOOP_BACKTRACKS')
        need(not any(intersects(first, second) for i, first in enumerate(ring)
                     for j, second in enumerate(ring) if i + 1 < j and (i != 0 or j != len(ring) - 1)),
             'FACADE_ENVELOPE_NATIVE_LOOP_SELF_INTERSECTS')
    holes = [ring for i, ring in enumerate(ring_edges) if i != outer]
    for i, hole in enumerate(holes):
        need(contains(boundary_edges, hole[0][0]) and
             not any(intersects(a, b) for a in boundary_edges for b in hole)
             and all(not contains(other, hole[0][0]) and not contains(hole, other[0][0])
                     and not any(intersects(a, b) for a in hole for b in other) for other in holes[:i]),
             'FACADE_ENVELOPE_NATIVE_OPENINGS_NOT_DISTINCT_INTERIOR_LOOPS')
    length, height = right - left, high - low
    need(math.isfinite(length) and math.isfinite(height) and length > noise and height > noise,
         'FACADE_ENVELOPE_POSITIVE_NATIVE_SPANS_REQUIRED')
    start = (origin[0] + left * basis[0], origin[1] + left * basis[1], low)
    return (length, height, start, basis, low, high, noise), outer


def facade_spans_overlap(one, two):
    length, _, origin, basis, low, high, noise = one
    other_length, _, point, direction, other_low, other_high, other_noise = two
    epsilon = max(noise, other_noise)
    alignment = basis[0] * direction[0] + basis[1] * direction[1]
    dx, dy = point[0] - origin[0], point[1] - origin[1]
    if abs(abs(alignment) - 1) > 8 * math.ulp(1.0) or abs(dx * -basis[1] + dy * basis[0]) > epsilon:
        return False
    start = dx * basis[0] + dy * basis[1]
    end = start + other_length * alignment
    return (min(length, max(start, end)) - max(0, min(start, end)) > epsilon
            and min(high, other_high) - max(low, other_low) > epsilon)


class BindingError(ValueError):
    def __init__(self, reason, *, effects=None):
        super().__init__(reason)
        self.reason, self.effects = reason, effects


def need(value, reason):
    if not value:
        raise BindingError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def slot_instance_id(document_uid, wall_uid, layer_id, role):
    return "revit-slot-sha256:" + digest({"document_unique_id": document_uid, "wall_unique_id": wall_uid,
                                        "native_layer_id": layer_id, "canonical_slot_id": SLOTS[role]})
