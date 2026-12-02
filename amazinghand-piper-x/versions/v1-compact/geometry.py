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

WRIST_HEIGHT = 18.0
HAND_PCD = 42.0
HAND_ANGLES = (20, 100, 140, 220, 260, 340)
HAND_HEAD_OD = 6.2
HAND_SCREW_LAND = 4.0  # M3x10 projects 6.0 beyond the three wrist pads.
CABLE_BORE = 33.0
CABLE_WIDTH = 18.0
CABLE_PORT_HEIGHT = 8.0
WIRE_LOADING_GAP = 6.0
CABLE_FLOOR_Z = 7.5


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


def wrist_plate():
    """Z=0 mates to the plug shoulder, Z=18 meets the wrist's three high pads."""
    plate = axial_bore(BODY_OD, 0, WRIST_HEIGHT)
    plate = plate.chamfer(0.35, None, flat_edges_at(plate, 0))

    # Load wire by wire from the top while terminated plugs stay outside.
    # The narrow throat retains both sides of the third wrist support pad.
    dish = axial_bore(CABLE_BORE, CABLE_FLOOR_Z, WRIST_HEIGHT + 1)
    channel = Solid.make_box(BODY_OD, WIRE_LOADING_GAP, WRIST_HEIGHT - CABLE_FLOOR_Z + 1,
                             Plane(origin=(-BODY_OD, -WIRE_LOADING_GAP / 2, CABLE_FLOOR_Z)))
    plate = plate.cut(dish.fuse(channel))
    cable_corners = [e for e in plate.edges() if e.bounding_box().size.Z > 1
                     and abs(abs(e.center().Y) - WIRE_LOADING_GAP / 2) < 1e-5]
    plate = plate.fillet(1.5, cable_corners)
    # Round the mating-face perimeter and the lip in contact with the wire bundle.
    plate = plate.fillet(0.75, flat_edges_at(plate, WRIST_HEIGHT))
    # A side mill opens an 18 x 8 obround beneath the 6 mm loading slot.
    port_start = -BODY_OD / 2 - 1
    port_length = -port_start
    port_radius = CABLE_PORT_HEIGHT / 2
    port_span = CABLE_WIDTH - CABLE_PORT_HEIGHT
    port_mid_z = CABLE_FLOOR_Z + port_radius
    port = Solid.make_box(port_length, port_span, CABLE_PORT_HEIGHT,
                          Plane(origin=(port_start, -port_span / 2, CABLE_FLOOR_Z)))
    for y in (-port_span / 2, port_span / 2):
        end = Solid.make_cylinder(port_radius, port_length,
                                  Plane(origin=(port_start, y, port_mid_z), z_dir=(1, 0, 0)))
        port = port.fuse(end)
    plate = plate.cut(port)

    plate = plate.cut(axial_bore(REGISTER_BORE, -1, REGISTER_DEPTH))
    for angle in JOIN_ANGLES:  # tapped through the pocket floor
        x, y = xy_on_circle(JOIN_PCD, angle)
        plate = plate.cut(axial_bore(TAP_DRILL, -1, CABLE_FLOOR_Z + 1, x, y))
    for angle in HAND_ANGLES:  # six fasteners, three centering holes unused
        x, y = xy_on_circle(HAND_PCD, angle)
        plate = plate.cut(axial_bore(CLEARANCE, -1, WRIST_HEIGHT + 1, x, y),
                          axial_bore(HAND_HEAD_OD, -1, WRIST_HEIGHT - HAND_SCREW_LAND, x, y))
    plate.label = "AmazingHand wrist plate with cable outlet"
    plate.color = Color(0.76, 0.78, 0.79)
    return plate
