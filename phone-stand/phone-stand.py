"""Two-piece, four-position phone stand. All dimensions are in millimeters.

Base coordinates: X is centered left/right, Y increases toward the rear,
and the desk is Z=0. The cradle origin sits at the root of its tongue,
with local +Z along the backrest and local -Y toward the phone.
"""

from build123d import (
    Align,
    Axis,
    Box,
    BuildSketch,
    Color,
    Compound,
    Location,
    Plane,
    Polygon,
    RectangleRounded,
    chamfer,
    extrude,
    fillet,
)
from cadpy.assembly import AssemblyHelper


BASE_WIDTH = 83.0
BASE_DEPTH = 105.0
BASE_HEIGHT = 13.0
BASE_CORNER_RADIUS = 9.0
BASE_RIM_RADIUS = 1.2
BASE_BOTTOM_BEVEL = 0.6

BACKREST_WIDTH = 74.0
BACKREST_HEIGHT = 80.0
BACKREST_THICKNESS = 5.0
BACKREST_CORNER_RADIUS = 7.0
TONGUE_WIDTH = 53.0
TONGUE_LENGTH = 11.7
TONGUE_LEAD_IN = 1.0
SLOT_WIDTH_CLEARANCE = 0.6
SLOT_THICKNESS_CLEARANCE = 0.5
SHOULDER_HEIGHT = BASE_HEIGHT + 1.9
ANGLE_SLOTS = {45: 18.0, 55: 32.0, 65: 46.0, 75: 60.0}
ASSEMBLY_ANGLE = 65

LEDGE_TOP = 14.5
LEDGE_CLEAR_DEPTH = 14.5
LEDGE_WIDTH = 22.0
CABLE_GAP = 24.0
LIP_RAMP_DEPTH = 4.8
LIP_NOSE_DEPTH = 2.0
LIP_HEIGHT = 4.5


def slot_frame(angle):
    """The slot frame coincides with the tongue frame at full insertion."""
    return Location((0, ANGLE_SLOTS[angle], SHOULDER_HEIGHT), (angle - 90, 0, 0))


def slot_cutter(angle):
    mouth_extension = 6.0
    cavity = Box(
        TONGUE_WIDTH + SLOT_WIDTH_CLEARANCE,
        BACKREST_THICKNESS + SLOT_THICKNESS_CLEARANCE,
        TONGUE_LENGTH + mouth_extension,
        align=(Align.CENTER, Align.CENTER, Align.MIN),
    ).moved(Location((0, 0, -TONGUE_LENGTH)))
    return cavity.moved(slot_frame(angle))


def make_base():
    footprint = RectangleRounded(BASE_WIDTH, BASE_DEPTH, BASE_CORNER_RADIUS)
    blank = extrude(footprint, amount=BASE_HEIGHT).moved(Location((0, BASE_DEPTH / 2, 0)))
    top_rim = [edge for edge in blank.edges() if abs(edge.center().Z - BASE_HEIGHT) < 1e-7]
    blank = fillet(top_rim, radius=BASE_RIM_RADIUS)
    bottom_rim = [edge for edge in blank.edges() if abs(edge.center().Z) < 1e-7]
    blank = chamfer(bottom_rim, length=BASE_BOTTOM_BEVEL)
    base = blank.cut(*(slot_cutter(angle) for angle in ANGLE_SLOTS))
    base.label = "Base with four angled sockets"
    return base


def make_cradle():
    back_half = BACKREST_THICKNESS / 2
    back_face = Plane.XZ.offset(-back_half)
    with BuildSketch(back_face) as panel_profile:
        RectangleRounded(
            BACKREST_WIDTH,
            BACKREST_HEIGHT,
            BACKREST_CORNER_RADIUS,
            align=(Align.CENTER, Align.MIN),
        )
    panel = extrude(panel_profile.sketch, amount=BACKREST_THICKNESS)

    half_width = TONGUE_WIDTH / 2
    with BuildSketch(back_face) as tongue_profile:
        Polygon(
            (-half_width, 1), (half_width, 1),
            (half_width, -TONGUE_LENGTH + TONGUE_LEAD_IN),
            (half_width - TONGUE_LEAD_IN, -TONGUE_LENGTH),
            (-half_width + TONGUE_LEAD_IN, -TONGUE_LENGTH),
            (-half_width, -TONGUE_LENGTH + TONGUE_LEAD_IN),
            align=None,
        )
    tongue = extrude(tongue_profile.sketch, amount=BACKREST_THICKNESS)

    lip_inner = back_half + LEDGE_CLEAR_DEPTH
    lip_crest = lip_inner + LIP_RAMP_DEPTH
    lip_outer = lip_crest + LIP_NOSE_DEPTH
    lip_top = LEDGE_TOP + LIP_HEIGHT
    # Local sketch X is frontward depth and sketch Y is height on the backrest.
    # The 45-degree-or-shallower inner ramp prints with the rear face down.
    ledge_plane = Plane((CABLE_GAP / 2 + LEDGE_WIDTH, 0, 0), (0, -1, 0), (-1, 0, 0))
    with BuildSketch(ledge_plane) as ledge_profile:
        Polygon(
            (back_half - 0.7, LEDGE_TOP - 7.4),
            (lip_outer - 2.0, LEDGE_TOP - 4.7),
            (lip_outer, LEDGE_TOP - 2.6),
            (lip_outer, lip_top - 1.1),
            (lip_crest + 1.0, lip_top),
            (lip_crest, lip_top),
            (lip_inner, LEDGE_TOP),
            (back_half - 0.7, LEDGE_TOP),
            align=None,
        )
    right_ledge = extrude(ledge_profile.sketch, amount=LEDGE_WIDTH)
    left_ledge = right_ledge.mirror(Plane.YZ)
    cradle = panel.fuse(tongue, right_ledge, left_ledge).clean()
    cradle.label = "Phone cradle with split ledge and locating tongue"
    return cradle


def cradle_for_print():
    """Lay the flat rear face on the print bed with the ledges facing up."""
    cradle = make_cradle().rotate(Axis.X, -90)
    return cradle.moved(Location((0, TONGUE_LENGTH, BACKREST_THICKNESS / 2)))


def print_layout():
    """Put both solids on one print bed with an 8 mm gap."""
    gap = 8.0
    base = make_base().moved(Location((BASE_WIDTH / 2, 0, 0)))
    cradle = cradle_for_print().moved(Location((BASE_WIDTH + gap + BACKREST_WIDTH / 2, 0, 0)))
    return Compound(label="Phone stand print layout", children=[base, cradle])


def stand_at(angle):
    assembly = AssemblyHelper(f"Adjustable phone stand at {angle} degrees")
    base = assembly.add(make_base(), "Four-angle base", color=Color("#777F76"))
    cradle = assembly.add(make_cradle(), "Phone cradle", color=Color("#A8B1A3"))
    selected_socket = assembly.rigid_frame(base, f"socket_{angle}_deg", slot_frame(angle))
    tongue = assembly.rigid_frame(cradle, "tongue_root", Location())
    assembly.connect(selected_socket, tongue, label="Tongue seated on socket floor")
    return assembly.build()


def gen_step():
    return stand_at(ASSEMBLY_ANGLE)
