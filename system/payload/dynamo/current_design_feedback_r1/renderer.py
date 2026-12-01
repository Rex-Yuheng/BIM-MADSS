"""ProtoGeometry/DSCore renderer of five validated current-design views.

Offsets and scale strips are presentation only. Original native mesh and exact
owner V/L/H/ratio remain in DATA; four surfaces are representative copies.
"""
import copy
from fractions import Fraction
import math

from .contracts import GREY, PALETTE, ROLES, need


def build_scene(packet, colour_map):
    rows = packet["panels"]
    order=tuple(packet.get('role_order',ROLES))
    need(len(order)==len(ROLES) and set(order)==set(ROLES) and tuple(row["role"] for row in rows)==order,
         "FEEDBACK_SCENE_FIVE_PANELS_REQUIRED")
    points = [[float(value) for value in point] for row in rows for triangle in row["triangles"] for point in triangle["points_native_lexemes"]]
    need(points and all(math.isfinite(value) for point in points for value in point), "FEEDBACK_SCENE_CURRENT_GEOMETRY_REQUIRED")
    span = max(max(point[axis] for point in points) - min(point[axis] for point in points) for axis in range(3))
    need(span > 0, "FEEDBACK_SCENE_NONEMPTY_SPAN_REQUIRED")
    shape_rows, labels = [], []
    for index, row in enumerate(rows):
        shift = [span * 1.95, 0.0, span * 1.25] if index == 0 else [span * 1.3 * (index - 1), 0.0, 0.0]
        xyz = []
        for triangle in row["triangles"]:
            vertices = [[float(value) + shift[axis] for axis, value in enumerate(point)] for point in triangle["points_native_lexemes"]]
            xyz.extend(vertices)
            shape_rows.append({"kind": "surface", "purpose": "current_model_preview", "role": row["role"], "points": vertices, "color": row["color"], "alpha": 180})
        glyph = None
        if xyz:
            x, y, z = [min(point[axis] for point in xyz) for axis in range(3)]
            z -= span * 0.13
            height, width = span * 0.035, span
            available = row.get("status") == "eligible_complete"
            equal = available and Fraction(row["L"]) == Fraction(row["H"])
            if equal:
                shape_rows.append({"kind": "point", "purpose": "degenerate_range_center_point", "role": row["role"], "point": [x + width / 2, y, z + height / 2], "color": GREY, "alpha": 255})
                position = Fraction(1, 2)  # Glyph layout only; no normalized 50%.
                glyph = {"layout_anchor": "degenerate_point_center", "position_ratio": None, "normalization_defined": False}
            else:
                samples = [colour_map(value=str(i), low="0", high="16")["color"] for i in range(17)] if available else [GREY]
                for sample, color in enumerate(samples):
                    left, right = x + width * sample / len(samples), x + width * (sample + 1) / len(samples)
                    shape_rows.append({"kind": "surface", "purpose": "owner_range_scale", "role": row["role"],
                        "points": [[left, y, z], [right, y, z], [right, y, z + height], [left, y, z + height]], "color": color, "alpha": 255})
                ratio = row.get("marker", {}).get("position_ratio") if row.get("marker") else None
                position = Fraction(int(ratio["numerator"]), int(ratio["denominator"])) if available and ratio else None
                if position is not None:
                    need(0 <= position <= 1, "FEEDBACK_SCENE_MARKER_OUTSIDE_OWNER_RANGE")
                    glyph = {"position_ratio": copy.deepcopy(ratio), "normalization_defined": True}
            if available and position is not None:
                marker_x, size = x + width * float(position), span * 0.027
                shape_rows.append({"kind": "surface", "purpose": "solid_triangle_current_value_marker", "role": row["role"],
                    "points": [[marker_x, y, z + height], [marker_x - size, y, z + height + size * 1.6], [marker_x + size, y, z + height + size * 1.6]],
                    "color": GREY if equal else row["color"], "alpha": 255})
        labels.append({"role": row["role"], "V": row.get("V"), "L": row.get("L"), "H": row.get("H"),
            "value_lexeme": row.get("value_lexeme"), "color": row["color"], "marker": copy.deepcopy(row.get("marker")),
            "rendered_marker": glyph, "triangle_count": len(row["triangles"]), "preview_offset_native": shift,
            "geometry_scope": row.get("geometry", {}).get("scope"), "reasons": copy.deepcopy(row.get("reasons", []))})
    return {"shapes": shape_rows, "panels": labels, "span": span,
        "coordinate_scope": "native coordinates preserved in packet; explicit preview translation only",
        "slot_preview_scope": "four copies of this capture exterior surface; not four native layer solids"}


def summary(result):
    display = result["display"]
    lines = ["CURRENT DESIGN | complete wall + CORE / EXTF / INSL / INTF",
        "HOAI LPH 1-3 | selected-module GWP | kgCO2eq | 50 years",
        "Design: " + str(display.get("current_design_id")), "Snapshot: " + str(display["snapshot_id"])]
    for row in display["panels"]:
        value = row.get("value_lexeme")
        marker = row.get("marker") or {}
        explanation = "equal bounds: grey center point, no percentage" if marker.get("layout_anchor") == "degenerate_point_center" else "; ".join(row.get("reasons", []))
        lines.append(row["role"] + " | V=" + str(value) + " | L=" + str(row.get("L")) + " | H=" + str(row.get("H")) +
            " | " + row["color"] + " | " + explanation)
    lines += ["Current whole-wall native boundary; four exterior preview copies are not layer solids.",
        "This Manual cycle requests Path A only. No B freeze, model edit or RVT save.",
        "Exact owner marker ratios and original references remain in DATA."]
    if result.get("reason"):
        if result.get("status") == "pending":
            waiting = result["pending"]
            lines.append("Waiting: " + result["reason"] + " | phase=" + waiting["phase"] + " | request=" + waiting["request_id"])
            if waiting["execute_sent"]:
                lines.append("Read only: Diese Wand · Ergebnis anzeigen. Execute was sent once; never repost or cancel it.")
            else:
                lines.append("Execute was not sent. In the same open GUI use Pfad A fortsetzen; it reads the same capture/preparation before the one execute.")
        else:
            lines.append("Unavailable: " + result["reason"])
    return "\n".join(lines)


def render(result, colour_map):
    scene = build_scene(result["display"], colour_map)
    import clr
    clr.AddReference("ProtoGeometry")
    clr.AddReference("DSCoreNodes")
    clr.AddReference("GeometryColor")
    from System import Array
    from Autodesk.DesignScript.Geometry import Point, Surface
    from DSCore import Color
    from Modifiers import GeometryColor
    owned, preview = [], []
    def keep(value):
        owned.append(value)
        return value
    try:
        for item in scene["shapes"]:
            rgb = [int(item["color"][index:index + 2], 16) for index in (1, 3, 5)]
            if item["kind"] == "point":
                shape = keep(Point.ByCoordinates(*item["point"]))
            else:
                vertices = [keep(Point.ByCoordinates(*point)) for point in item["points"]]
                shape = keep(Surface.ByPerimeterPoints(Array[Point](vertices)))
            preview.append(keep(GeometryColor.ByGeometryColor(shape, keep(Color.ByARGB(item["alpha"], *rgb)))))
        return [preview, summary(result), {**result, "render": {key: value for key, value in scene.items() if key != "shapes"},
            "Dynamo_preview_created": True, "model_writes": 0, "RVT_saved": False}]
    except Exception:
        for item in reversed(owned):
            try:
                item.Dispose()
            except Exception:
                pass
        raise
