"""Elevated phone stand, dimensioned in millimeters.

X is left/right, Y goes away from the viewer, and Z is up. The cradle's
local origin is at the hinge, with local Z along the phone screen.
"""

from math import sqrt

from build123d import (
    Align, Axis, BuildSketch, Circle, Color, Cylinder, Location, Plane, Polygon,
    RectangleRounded, RegularPolygon, chamfer, extrude, fillet, loft,
)
from cadpy.assembly import AssemblyHelper


BASE_WIDTH = 74.0
BASE_DEPTH = 78.0
BASE_HEIGHT = 7.0
BASE_WINDOW_WIDTH = 53.0
BASE_WINDOW_DEPTH = 45.0
BASE_WINDOW_CENTER = 33.0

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
    (29.0, -1.0, 62.5, 27.0, 17.0),
    (51.0, -3.0, 55.0, 21.0, 16.0),
    (73.0, -5.0, 45.5, 17.0, 15.0),
    (92.0, -7.3, 37.7, 13.4, 15.0),
    (101.0, -7.3, 34.8, 13.4, 15.0),
)

CRADLE_WIDTH = 68.0
CRADLE_LOW = -62.0
CRADLE_HIGH = 42.0
CRADLE_BACK = -13.5
CRADLE_THICKNESS = 4.7
PHONE_REAR = CRADLE_BACK - CRADLE_THICKNESS
SEAT_HEIGHT = -42.0
SEAT_DEPTH = 14.5
LIP_HEIGHT = 4.5
CABLE_GAP = 24.0
LEDGE_WIDTH = 19.0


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
    frame = extrude(xy_rounded(0, 0, BASE_DEPTH / 2, BASE_WIDTH, BASE_DEPTH, 10), amount=BASE_HEIGHT)
    top = [e for e in frame.edges() if abs(e.center().Z - BASE_HEIGHT) < 1e-7]
    frame = fillet(top, radius=1.25)
    bottom = [e for e in frame.edges() if abs(e.center().Z) < 1e-7]
    frame = chamfer(bottom, length=0.6)
    opening = xy_rounded(-1, 0, BASE_WINDOW_CENTER, BASE_WINDOW_WIDTH, BASE_WINDOW_DEPTH, 8)
    frame = frame.cut(extrude(opening, amount=BASE_HEIGHT + 2))

    stem = loft([xy_rounded(z, x, y, w, d, 4) for z, x, y, w, d in STEM_SECTIONS])
    hinge_origin = Location((0, PIVOT_Y, PIVOT_Z))
    bearing = pivot_barrel(-HALF_HINGE_WIDTH / 2).moved(hinge_origin)
    bore = pivot_bore(-HALF_HINGE_WIDTH - 0.1, HALF_HINGE_WIDTH + 0.2).moved(hinge_origin)
    base = frame.fuse(stem, bearing).cut(bore, nut_pocket().moved(hinge_origin)).clean()
    base.label = "Open frame base and elevated support arm"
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
    tip = inner + 4.0
    top = SEAT_HEIGHT + LIP_HEIGHT
    plane = Plane((CABLE_GAP / 2 + LEDGE_WIDTH, 0, 0), (0, -1, 0), (-1, 0, 0))
    with BuildSketch(plane) as section:
        Polygon(
            (-PHONE_REAR - 1.0, CRADLE_LOW + 0.5),
            (tip - 1.4, SEAT_HEIGHT - 4.0),
            (tip, SEAT_HEIGHT - 1.5),
            (tip, top - 1.0),
            (tip - 1.0, top),
            (inner + 0.8, top),
            (inner, top - 0.8),
            (inner, SEAT_HEIGHT),
            (-PHONE_REAR - 1.0, SEAT_HEIGHT),
            align=None,
        )
    right = extrude(section.sketch, amount=LEDGE_WIDTH)
    return right, right.mirror(Plane.YZ)


def make_cradle():
    rear = Plane.XZ.offset(-CRADLE_BACK)
    height = CRADLE_HIGH - CRADLE_LOW
    with BuildSketch(rear) as outline:
        RectangleRounded(CRADLE_WIDTH, height, 7, align=(Align.CENTER, Align.CENTER))
    plate = extrude(outline.sketch, amount=CRADLE_THICKNESS).moved(Location((0, 0, (CRADLE_LOW + CRADLE_HIGH) / 2)))

    # The tapered crowns let the horizontally spanning openings close gradually.
    through = Plane.XZ.offset(-CRADLE_BACK - 1)
    with BuildSketch(through) as openings:
        Polygon((-22, -9), (22, -9), (23, 8), (7, 32), (-7, 32), (-23, 8), align=None)
        Polygon((-15, -53), (15, -53), (16, -45), (9, -33), (-9, -33), (-16, -45), align=None)
    plate = plate.cut(extrude(openings.sketch, amount=CRADLE_THICKNESS + 2))

    barrel = pivot_barrel(HALF_HINGE_WIDTH / 2)
    cradle = plate.fuse(rear_web(), barrel, *make_ledges())
    cradle = cradle.cut(pivot_bore(-0.1, HALF_HINGE_WIDTH + 0.2), head_pocket()).clean()
    cradle.label = "Open cradle with split elevated ledge"
    return cradle


def cradle_for_print():
    return make_cradle().moved(Location((0, -PHONE_REAR, -CRADLE_LOW)))


def cradle_frame(angle):
    return Location((0, PIVOT_Y, PIVOT_Z), (angle - 90, 0, 0))


def stand_at(angle):
    assembly = AssemblyHelper(f"Elevated phone stand at {angle:g} degrees")
    base = assembly.add(make_base(), "Open base and stem", color=Color("#656F67"))
    cradle = assembly.add(make_cradle(), "Open phone cradle", color=Color("#A1AC9F"))
    seat = assembly.rigid_frame(base, "fixed hinge face", cradle_frame(angle))
    bearing = assembly.rigid_frame(cradle, "moving hinge face", Location())
    assembly.connect(seat, bearing, label="Coaxial single-face friction joint")
    return assembly.build()


def gen_step():
    return stand_at(ASSEMBLY_ANGLE)
