"""Fixed-angle, one-piece elevated phone stand. Dimensions are millimeters.

X is lateral, Y increases away from the viewer, and Z points up.
The saddle's local Z axis follows the phone screen.
"""

from build123d import (
    Bezier, BuildLine, BuildSketch, Color, Line, Location, Plane, RectangleRounded,
    extrude, fillet, loft, make_face,
)


BASE_WIDTH = 74.0
BASE_DEPTH = 78.0
BASE_HEIGHT = 7.0
BASE_EDGE_RADIUS = 1.3
RIBBON_EDGE_RADIUS = 1.2
ROOT_FILLET_RADIUS = 2.1
ANGLE = 60.0
SADDLE_DATUM_Y = 46.0
SADDLE_DATUM_Z = 103.0
SADDLE_FRAME = Location((0, SADDLE_DATUM_Y, SADDLE_DATUM_Z), (ANGLE - 90, 0, 0))

BACKREST_REAR_Y = -13.5
BACKREST_THICKNESS = 5.0
PHONE_REAR_Y = BACKREST_REAR_Y - BACKREST_THICKNESS
BACKREST_LOW = -62.0
BACKREST_HIGH = 20.0
SEAT_Z = -42.0
SEAT_DEPTH = 15.0
CABLE_GAP = 22.0
LEDGE_WIDTH = 13.0
LIP_HEIGHT = 3.3
LIP_DEPTH = 3.1


def profile(plane, *segments):
    """Draw a closed contour from line segments and cubic Bezier curves."""
    with BuildSketch(plane) as sketch:
        with BuildLine():
            for segment in segments:
                if len(segment) == 2:
                    Line(*segment)
                else:
                    Bezier(*segment)
        make_face()
    return sketch.sketch


def reflect_path(segments):
    return tuple(tuple((-x, y) for x, y in reversed(segment)) for segment in reversed(segments))


def base():
    half = BASE_WIDTH / 2
    outside = (
        ((27, 0), (33, 0), (half, 11), (half, 23)),
        ((half, 23), (half, 42), (35, 54), (31, 63)),
        ((31, 63), (26, 74.25), (17, BASE_DEPTH), (0, BASE_DEPTH)),
    )
    inside = (
        ((0, 28), (10, 28), (16, 21), (17, 15)),
        ((17, 15), (18, 9), (19, 0), (27, 0)),
    )
    outline = profile(Plane.XY, *outside, *reflect_path(outside), *reflect_path(inside), *inside)
    plate = extrude(outline, amount=BASE_HEIGHT)
    top = [edge for edge in plate.edges() if abs(edge.center().Z - BASE_HEIGHT) < 1e-7]
    return fillet(top, radius=BASE_EDGE_RADIUS)


def arch():
    side = Plane.YZ.offset(-24)
    outer = profile(
        side,
        ((30.5, 5.4), (25.5, 18), (3.5, 43), (3.5, 56)),
        ((3.5, 56), (3.5, 64), (22, 97), (29, 105)),
        ((29, 105), (39, 114.5), (50, 103.5), (59, 89)),
        ((59, 89), (77, 60), (75.5, 21), (71.5, 5.4)),
        ((71.5, 5.4), (30.5, 5.4)),
    )
    opening = profile(
        side,
        ((46, 15), (31, 15), (29, 39), (23, 51.5)),
        ((23, 51.5), (16.3, 65), (24, 85), (32.5, 93)),
        ((32.5, 93), (39, 98), (45.5, 87.5), (51, 77.5)),
        ((51, 77.5), (58, 65), (65.5, 44), (63.5, 33.5)),
        ((63.5, 33.5), (61.5, 22.5), (56.5, 15), (46, 15)),
    )
    ribbon = extrude(outer, amount=48).cut(extrude(opening, amount=48))

    # Narrower toward the middle and wider where the arch meets the base and saddle.
    widths = ((4, 29), (19, 25), (43, 20), (62, 22), (86, 22.5), (113, 20))
    flanks = loft([
        RectangleRounded(width, 102, 4).moved(Location((0, BASE_DEPTH / 2, height)))
        for height, width in widths
    ])
    shaped = ribbon & flanks
    flank_edges = [
        edge for edge in shaped.edges()
        if edge.bounding_box().size.Z > 0.5
        and all(abs(vertex.center().X) > 6 for vertex in edge.vertices())
    ]
    return fillet(flank_edges, radius=RIBBON_EDGE_RADIUS)


def ledge():
    inner = -PHONE_REAR_Y + SEAT_DEPTH
    tip = inner + LIP_DEPTH
    top = SEAT_Z + LIP_HEIGHT
    root = -PHONE_REAR_Y - 1.0
    plane = Plane((CABLE_GAP / 2 + LEDGE_WIDTH, 0, 0), (0, -1, 0), (-1, 0, 0))
    shape = profile(
        plane,
        ((root, BACKREST_LOW + 0.5), (root + 7, BACKREST_LOW + 8),
         (tip, SEAT_Z - 8), (tip, SEAT_Z - 1.6)),
        ((tip, SEAT_Z - 1.6), (tip, top - 1.2)),
        ((tip, top - 1.2), (tip, top - 0.55), (tip - 0.55, top), (tip - 1.2, top)),
        ((tip - 1.2, top), (inner + 0.8, top)),
        ((inner + 0.8, top), (inner + 0.36, top), (inner, top - 0.36), (inner, top - 0.8)),
        ((inner, top - 0.8), (inner, SEAT_Z)),
        ((inner, SEAT_Z), (root, SEAT_Z)),
        ((root, SEAT_Z), (root, BACKREST_LOW + 0.5)),
    )
    return extrude(shape, amount=LEDGE_WIDTH)


def saddle():
    right_side = (
        ((0, BACKREST_HIGH), (10, BACKREST_HIGH), (15, 14), (17, 6)),
        ((17, 6), (20, -6), (24, -25), (25, -39)),
        ((25, -39), (26, -53), (20, BACKREST_LOW), (10, BACKREST_LOW)),
    )
    outline = profile(
        Plane.XZ.offset(-BACKREST_REAR_Y),
        *right_side,
        ((10, BACKREST_LOW), (-10, BACKREST_LOW)),
        *reflect_path(right_side),
    )
    plate = extrude(outline, amount=BACKREST_THICKNESS)
    envelope = extrude(outline, amount=BACKREST_THICKNESS + SEAT_DEPTH + LIP_DEPTH + 1.0)
    right_ledge = ledge() & envelope
    return plate.fuse(right_ledge, right_ledge.mirror(Plane.YZ)).moved(SADDLE_FRAME)


def gen_step():
    stand = base().fuse(arch(), saddle()).clean()
    root_edges = []
    for edge in stand.edges():
        bounds = edge.bounding_box()
        if (
            abs(edge.center().Z - BASE_HEIGHT) < 1e-6
            and bounds.size.Z < 1e-6
            and bounds.min.Y > 28 and bounds.max.Y < 75
            and max(abs(bounds.min.X), abs(bounds.max.X)) < 17
        ):
            root_edges.append(edge)
    stand = fillet(root_edges, radius=ROOT_FILLET_RADIUS)
    stand.label = "One-piece open arch phone stand at 60 degrees"
    stand.color = Color("#A7A69B")
    return stand
