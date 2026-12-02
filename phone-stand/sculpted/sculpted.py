"""Sculpted elevated phone stand, dimensioned in millimeters.

X is left/right, Y goes away from the viewer, and Z is up. The cradle's
local origin is at the hinge, with local Z along the phone screen.
"""

from math import sqrt

from build123d import (
    Axis, Bezier, BuildLine, BuildSketch, Circle, Color, Cylinder, Line, Location,
    Plane, Polygon, RectangleRounded, RegularPolygon, chamfer, extrude, fillet,
    loft, make_face,
)
from cadpy.assembly import AssemblyHelper


BASE_WIDTH = 74.0
BASE_DEPTH = 78.0
BASE_HEIGHT = 7.0

PIVOT_Y = 34.0
PIVOT_Z = 103.0
PIVOT_RADIUS = 11.0
HALF_HINGE_WIDTH = 14.0
BORE_RADIUS = 2.8
NUT_FLATS = 8.35
NUT_POCKET_DEPTH = 4.9
HEAD_RADIUS = 5.05
HEAD_POCKET_DEPTH = 3.05
ASSEMBLY_ANGLE = 60.0
ANGLE_RANGE = (45.0, 75.0)

# Height, center X, center Y, width and depth of the rigid swept support.
STEM_SECTIONS = (
    (5.5, 0.0, 65.0, 37.0, 19.0),
    (12.0, 0.0, 65.0, 34.0, 18.0),
    (29.0, -1.0, 63.5, 27.0, 17.5),
    (51.0, -3.0, 56.5, 21.0, 17.0),
    (73.0, -5.0, 46.0, 17.0, 15.5),
    (92.0, -7.3, 37.7, 13.4, 15.0),
    (101.0, -7.3, 34.8, 13.4, 15.0),
)

CRADLE_WIDTH = 68.0
CRADLE_LOW = -62.0
CRADLE_HIGH = 41.0
CRADLE_BACK = -13.5
CRADLE_THICKNESS = 4.7
PHONE_REAR = CRADLE_BACK - CRADLE_THICKNESS
SEAT_HEIGHT = -42.0
SEAT_DEPTH = 14.5
LIP_HEIGHT = 4.5
LIP_DEPTH = 4.0
CABLE_GAP = 24.0
LEDGE_WIDTH = 19.0


def curved_profile(plane, *segments):
    """Make a face from straight segments and cubic Bézier curves in sketch coordinates."""
    with BuildSketch(plane) as profile:
        with BuildLine():
            for segment in segments:
                if len(segment) == 2:
                    Line(*segment)
                else:
                    Bezier(*segment)
        make_face()
    return profile.sketch


def symmetric_profile(plane, right_side, *, flat_bottom=False):
    mirrored = [tuple((-x, y) for x, y in reversed(segment)) for segment in reversed(right_side)]
    halves = [*right_side, *mirrored]
    if flat_bottom:
        halves.insert(len(right_side), (right_side[-1][-1], mirrored[0][0]))
    return curved_profile(plane, *halves)


def xy_rounded(z, x, y, width, depth, radius):
    sketch = RectangleRounded(width, depth, radius)
    return sketch.moved(Location((x, y, z)))


def pivot_barrel(x_center):
    return Cylinder(PIVOT_RADIUS, HALF_HINGE_WIDTH).rotate(Axis.Y, 90).moved(Location((x_center, 0, 0)))


def pivot_bore(start_x, depth, radius=BORE_RADIUS):
    # The peaked crown replaces a horizontal internal overhang in the print.
    plane = Plane.YZ.offset(start_x)
    with BuildSketch(plane) as opening:
        Circle(radius)
        tangent = radius / sqrt(2)
        Polygon((-tangent, tangent), (tangent, tangent), (0, 2 * tangent), align=None)
    return extrude(opening.sketch, amount=depth)


def nut_pocket():
    start_x = -HALF_HINGE_WIDTH - 0.1
    with BuildSketch(Plane.YZ.offset(start_x)) as pocket:
        RegularPolygon(NUT_FLATS / sqrt(3), 6, rotation=90)
    return extrude(pocket.sketch, amount=NUT_POCKET_DEPTH + 0.1)


def head_pocket():
    start_x = HALF_HINGE_WIDTH - HEAD_POCKET_DEPTH
    return pivot_bore(start_x, HEAD_POCKET_DEPTH + 0.1, HEAD_RADIUS)


def make_base():
    half_width = BASE_WIDTH / 2
    outline = symmetric_profile(Plane.XY, (
        ((0, 0), (24, 0), (half_width, 15), (half_width, 39)),
        ((half_width, 39), (half_width, 66), (27, BASE_DEPTH), (0, BASE_DEPTH)),
    ))
    frame = extrude(outline, amount=BASE_HEIGHT)
    top = [e for e in frame.edges() if abs(e.center().Z - BASE_HEIGHT) < 1e-7]
    frame = fillet(top, radius=1.25)
    bottom = [e for e in frame.edges() if abs(e.center().Z) < 1e-7]
    frame = chamfer(bottom, length=0.6)
    opening = symmetric_profile(Plane.XY.offset(-1), (
        ((0, 9), (17, 9), (26, 21), (26, 32)),
        ((26, 32), (26, 47), (15, 56), (0, 56)),
    ))
    frame = frame.cut(extrude(opening, amount=BASE_HEIGHT + 2))

    stem = loft([xy_rounded(z, x, y, w, d, 4) for z, x, y, w, d in STEM_SECTIONS])
    hinge_origin = Location((0, PIVOT_Y, PIVOT_Z))
    bearing = pivot_barrel(-HALF_HINGE_WIDTH / 2).moved(hinge_origin)
    bore = pivot_bore(-HALF_HINGE_WIDTH - 0.1, HALF_HINGE_WIDTH + 0.2).moved(hinge_origin)
    # Keep the root and bearing solid. The narrow eye follows the arm's centerline.
    eye = curved_profile(
        Plane.YZ.offset(-24),
        ((63.5, 26), (66, 31), (63.5, 41), (61.3, 47)),
        ((61.3, 47), (59, 55), (50, 71), (47.1, 74)),
        ((47.1, 74), (46.9, 70.5), (49.9, 61), (53.4, 53)),
        ((53.4, 53), (57.1, 44), (61.7, 32), (63.5, 26)),
    )
    base = frame.fuse(stem, bearing).cut(
        bore, nut_pocket().moved(hinge_origin), extrude(eye, amount=48)
    ).clean()
    base.label = "Pebble base with swept open support arm"
    return base


def rear_web():
    # The diagonal lower web grows out from the plate as the cradle prints upright.
    plane = Plane((HALF_HINGE_WIDTH, 0, 0), (0, -1, 0), (-1, 0, 0))
    with BuildSketch(plane) as section:
        Polygon(
            (-(CRADLE_BACK - 0.9), -26.5), (-4.0, -12.0), (2.0, -7.0),
            (3.0, 5.0), (1.0, 8.0), (-(CRADLE_BACK - 0.9), -9.3),
            align=None,
        )
    return extrude(section.sketch, amount=HALF_HINGE_WIDTH)


def make_ledges():
    inner = -PHONE_REAR + SEAT_DEPTH
    tip = inner + LIP_DEPTH
    top = SEAT_HEIGHT + LIP_HEIGHT
    plane = Plane((CABLE_GAP / 2 + LEDGE_WIDTH, 0, 0), (0, -1, 0), (-1, 0, 0))
    root = -PHONE_REAR - 1.0
    section = curved_profile(
        plane,
        ((root, CRADLE_LOW + 0.5), (root + 7.5, CRADLE_LOW + 9),
         (tip, SEAT_HEIGHT - 9), (tip, SEAT_HEIGHT - 1.5)),
        ((tip, SEAT_HEIGHT - 1.5), (tip, top - 1.6)),
        ((tip, top - 1.6), (tip, top - 0.65), (tip - 0.65, top), (tip - 1.6, top)),
        ((tip - 1.6, top), (inner + 1.15, top)),
        ((inner + 1.15, top), (inner + 0.48, top), (inner, top - 0.48), (inner, top - 1.15)),
        ((inner, top - 1.15), (inner, SEAT_HEIGHT)),
        ((inner, SEAT_HEIGHT), (root, SEAT_HEIGHT)),
        ((root, SEAT_HEIGHT), (root, CRADLE_LOW + 0.5)),
    )
    right = extrude(section, amount=LEDGE_WIDTH)
    return right, right.mirror(Plane.YZ)


def make_cradle():
    rear = Plane.XZ.offset(-CRADLE_BACK)
    half_width = CRADLE_WIDTH / 2
    outline = symmetric_profile(rear, (
        ((0, CRADLE_HIGH), (17, CRADLE_HIGH), (26, 35), (29.5, 12)),
        ((29.5, 12), (32, -8), (half_width, -32), (half_width, -47)),
        ((half_width, -47), (half_width, -57.5), (29, CRADLE_LOW), (22, CRADLE_LOW)),
    ), flat_bottom=True)
    plate = extrude(outline, amount=CRADLE_THICKNESS)

    # Taper both windows toward the top so they close progressively during printing.
    through = Plane.XZ.offset(-CRADLE_BACK - 1)
    petal = curved_profile(
        through,
        ((-18, -10), (-9, -12), (11, -12), (19, -9)),
        ((19, -9), (24, -7), (24, 0), (20, 8)),
        ((20, 8), (16, 16), (8, 25), (3, 30)),
        ((3, 30), (1.5, 31.5), (-0.5, 32.5), (-2.2, 31)),
        ((-2.2, 31), (-8, 26), (-17, 16), (-21, 7)),
        ((-21, 7), (-24, -1), (-23, -8), (-18, -10)),
    )
    cable_window = symmetric_profile(through, (
        ((0, -54.5), (9, -54.5), (14.5, -51), (14.5, -44.5)),
        ((14.5, -44.5), (14.5, -39), (5, -32), (0, -32)),
    ))
    cut_length = CRADLE_THICKNESS + 2
    plate = plate.cut(extrude(petal, amount=cut_length), extrude(cable_window, amount=cut_length))

    # Follow the outer arch at the low end of each ledge so its foot has no
    # unsupported side tip. Above the seat the full ledge span still fits.
    ledge_envelope = extrude(outline, amount=CRADLE_THICKNESS + SEAT_DEPTH + LIP_DEPTH + 1)
    ledges = [ledge & ledge_envelope for ledge in make_ledges()]
    barrel = pivot_barrel(HALF_HINGE_WIDTH / 2)
    cradle = plate.fuse(rear_web(), barrel, *ledges)
    cradle = cradle.cut(pivot_bore(-0.1, HALF_HINGE_WIDTH + 0.2), head_pocket()).clean()
    cradle.label = "Arched cradle with petal window and curled ledges"
    return cradle


def cradle_for_print():
    return make_cradle().moved(Location((0, -PHONE_REAR, -CRADLE_LOW)))


def cradle_frame(angle):
    return Location((0, PIVOT_Y, PIVOT_Z), (angle - 90, 0, 0))


def stand_at(angle):
    assembly = AssemblyHelper(f"Sculpted elevated phone stand at {angle:g} degrees")
    base = assembly.add(make_base(), "Pebble base and swept arm", color=Color("#65746D"))
    cradle = assembly.add(make_cradle(), "Arched phone cradle", color=Color("#B4BCA4"))
    seat = assembly.rigid_frame(base, "fixed hinge face", cradle_frame(angle))
    bearing = assembly.rigid_frame(cradle, "moving hinge face", Location())
    assembly.connect(seat, bearing, label="Coaxial single-face friction joint")
    return assembly.build()


def gen_step():
    return stand_at(ASSEMBLY_ANGLE)
