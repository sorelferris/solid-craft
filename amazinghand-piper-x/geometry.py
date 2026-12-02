"""AmazingHand to PiPER-X, dimensions in mm. +Z points from J6 to the hand."""

from math import cos, radians, sin

from build123d import Color, Plane, Solid


BODY_OD = 53.0
SHOULDER = 3.0
PLUG_OD = 39.8
PLUG_LENGTH = 6.7
KEY_OFFSET = 17.85
KEY_RADIUS = 5.0
RADIAL_AXIS_DEPTH = 3.5
RADIAL_FULL_DRILL_DEPTH = 8.0
TAP_DRILL = 2.5  # M3 x 0.5 taps. STEP represents minor holes, without helices.
RADIAL_ANGLES = (45, 135, 225, 315)

REGISTER_OD = 32.0
REGISTER_HEIGHT = 0.7
REGISTER_BORE = 32.2
REGISTER_DEPTH = 0.9
JOIN_PCD = 28.0
JOIN_ANGLES = (0, 90, 180, 270)
CLEARANCE = 3.4
JOIN_HEAD_OD = 6.0
JOIN_HEAD_DEPTH = 3.2

CUP_OD = 57.0
CUP_ID = 50.0
CUP_HEIGHT = 34.0
CABLE_FLOOR_Z = 7.5
PORT_WIDTH = 24.0
PORT_FLOOR = 10.5
PORT_BOTTOM_RADIUS = 3.0

CAP_FACE_HEIGHT = 2.0
CAP_INSERT_LENGTH = 6.5
CAP_INSERT_OD = 49.76
HAND_OPENING = 34.0
CAP_BOLT_ANGLES = (0, 120, 240)
CAP_BOLT_DROP = 3.8  # below joint between cup and cap
CAP_TAP_DEPTH = 6.2
CAP_CSINK_OD = 6.72
CAP_HEAD_RECESS = 0.28
HAND_PCD = 42.0
HAND_ANGLES = (20, 100, 140, 220, 260, 340)
HAND_HEAD_OD = 6.2
HAND_SCREW_LAND = 4.0  # M3x10 projects 6.0 beyond the three wrist pads.


def xy_on_circle(diameter, angle):
    return (diameter * 0.5 * cos(radians(angle)),
            diameter * 0.5 * sin(radians(angle)))


def axial_bore(diameter, bottom, top, x=0.0, y=0.0):
    return Solid.make_cylinder(diameter / 2, top - bottom,
                               Plane(origin=(x, y, bottom)))


def flat_edges_at(shape, z):
    return [e for e in shape.edges() if abs(e.bounding_box().min.Z - z) < 1e-5
            and abs(e.bounding_box().max.Z - z) < 1e-5]


def arm_plug():
    """Z=0 is the original PiPER flange lip. The single key flat faces -X."""
    bottom = -PLUG_LENGTH
    plug = axial_bore(PLUG_OD, bottom, 0)
    trim = Solid.make_box(40, 60, PLUG_LENGTH + 2,
                          Plane(origin=(-KEY_OFFSET - 40, -30, bottom - 1)))
    plug = plug.cut(trim)
    key_edges = [e for e in plug.edges() if e.bounding_box().size.Z > PLUG_LENGTH - 0.01
                 and abs(e.center().X + KEY_OFFSET) < 0.01]
    plug = plug.fillet(KEY_RADIUS, key_edges)
    plug = plug.chamfer(0.3, None, flat_edges_at(plug, bottom))
    shoulder = axial_bore(BODY_OD, 0, SHOULDER)
    shoulder = shoulder.chamfer(0.35, None, flat_edges_at(shoulder, 0))
    plug = plug.fuse(shoulder, axial_bore(REGISTER_OD, SHOULDER, SHOULDER + REGISTER_HEIGHT))

    for angle in RADIAL_ANGLES:
        ux, uy = xy_on_circle(2, angle)
        direction = (-ux, -uy, 0)
        radius = PLUG_OD / 2
        start = Plane(origin=((radius + 1) * ux, (radius + 1) * uy, -RADIAL_AXIS_DEPTH),
                      z_dir=direction)
        drill = Solid.make_cylinder(TAP_DRILL / 2, RADIAL_FULL_DRILL_DEPTH + 1, start)
        tip_radius = radius - RADIAL_FULL_DRILL_DEPTH
        tip_plane = Plane(origin=(tip_radius * ux, tip_radius * uy, -RADIAL_AXIS_DEPTH),
                          z_dir=direction)
        tip = Solid.make_cone(TAP_DRILL / 2, 0, 0.75, tip_plane)
        plug = plug.cut(drill.fuse(tip))

    for angle in JOIN_ANGLES:
        x, y = xy_on_circle(JOIN_PCD, angle)
        plug = plug.cut(axial_bore(CLEARANCE, bottom - 1, SHOULDER + REGISTER_HEIGHT + 1, x, y),
                        axial_bore(JOIN_HEAD_OD, bottom - 1, bottom + JOIN_HEAD_DEPTH, x, y))
    plug.label = "PiPER-X keyed plug"
    plug.color = Color(0.40, 0.51, 0.59)
    return plug


def radial_tool_plane(angle, radius, z):
    ux, uy = xy_on_circle(2.0, angle)
    return Plane(origin=(radius * ux, radius * uy, z), z_dir=(-ux, -uy, 0))


def wire_cup():
    """Base at Z=0; the full-diameter open mouth receives pre-connected plugs."""
    cup = axial_bore(CUP_OD, 0, CUP_HEIGHT)
    cup = cup.chamfer(0.5, None, flat_edges_at(cup, 0))
    pocket = axial_bore(CUP_ID, CABLE_FLOOR_Z, CUP_HEIGHT + 1)
    pocket = pocket.fillet(0.8, flat_edges_at(pocket, CABLE_FLOOR_Z))
    cup = cup.cut(pocket)

    # Cut downwards from the joint, so wires can be laid into the side outlet.
    slot = Solid.make_box(CUP_OD, PORT_WIDTH, CUP_HEIGHT + 1 - PORT_FLOOR,
                          Plane(origin=(-CUP_OD, -PORT_WIDTH / 2, PORT_FLOOR)))
    long_edges = [e for e in flat_edges_at(slot, PORT_FLOOR)
                  if e.bounding_box().size.X > CUP_OD - 0.01]
    slot = slot.fillet(PORT_BOTTOM_RADIUS, long_edges)
    cup = cup.cut(slot)
    rim_edges = [e for e in cup.edges() if e.bounding_box().size.Z > 10
                 and abs(abs(e.center().Y) - PORT_WIDTH / 2) < 0.01]
    cup = cup.fillet(0.6, rim_edges)

    cup = cup.cut(axial_bore(REGISTER_BORE, -1, REGISTER_DEPTH))
    for angle in JOIN_ANGLES:
        x, y = xy_on_circle(JOIN_PCD, angle)
        cup = cup.cut(axial_bore(TAP_DRILL, -1, CABLE_FLOOR_Z + 1, x, y))

    # Countersinks are recessed slightly to seat flat heads in the curved OD.
    outer = CUP_OD / 2
    seat_z = CUP_HEIGHT - CAP_BOLT_DROP
    sink_depth = (CAP_CSINK_OD - CLEARANCE) / 2
    for angle in CAP_BOLT_ANGLES:
        through = Solid.make_cylinder(CLEARANCE / 2, (CUP_OD - CUP_ID) / 2 + 2,
                                      radial_tool_plane(angle, outer + 1, seat_z))
        overrun = 1.0 + CAP_HEAD_RECESS
        seat = Solid.make_cone(CAP_CSINK_OD / 2 + overrun, CLEARANCE / 2,
                               overrun + sink_depth, radial_tool_plane(angle, outer + 1, seat_z))
        cup = cup.cut(through, seat)
    cup.label = "Open storage cup with lay-in cable outlet"
    cup.color = Color(0.60, 0.68, 0.70)
    return cup


def wrist_plate():
    """Cup lip is Z=0; the three hand support pads meet the face at Z=+2."""
    bottom = -CAP_INSERT_LENGTH
    insert = axial_bore(CAP_INSERT_OD, bottom, 0)
    insert = insert.chamfer(0.35, None, flat_edges_at(insert, bottom))
    plate = insert.fuse(axial_bore(CUP_OD, 0, CAP_FACE_HEIGHT))
    plate = plate.cut(axial_bore(HAND_OPENING, bottom - 1, CAP_FACE_HEIGHT + 1))
    plate = plate.fillet(0.45, flat_edges_at(plate, CAP_FACE_HEIGHT))
    for angle in HAND_ANGLES:
        x, y = xy_on_circle(HAND_PCD, angle)
        plate = plate.cut(axial_bore(CLEARANCE, bottom - 1, CAP_FACE_HEIGHT + 1, x, y),
                          axial_bore(HAND_HEAD_OD, bottom - 1, CAP_FACE_HEIGHT - HAND_SCREW_LAND, x, y))

    # Blind side taps terminate in the solid ring, clear of wrist screws and wires.
    for angle in CAP_BOLT_ANGLES:
        radius = CAP_INSERT_OD / 2
        z = -CAP_BOLT_DROP
        bore = Solid.make_cylinder(TAP_DRILL / 2, CAP_TAP_DEPTH + 1,
                                   radial_tool_plane(angle, radius + 1, z))
        tip = Solid.make_cone(TAP_DRILL / 2, 0, 0.75,
                              radial_tool_plane(angle, radius - CAP_TAP_DEPTH, z))
        plate = plate.cut(bore.fuse(tip))
    plate.label = "Removable AmazingHand wrist lid"
    plate.color = Color(0.79, 0.81, 0.80)
    return plate
