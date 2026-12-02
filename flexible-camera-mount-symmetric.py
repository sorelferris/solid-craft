"""Center the D435i mounting plate on the lower bracket's symmetry plane."""

from pathlib import Path

from build123d import Location, Plane, RectangleRounded, Solid, Vector, extrude, import_step


SOURCE_STEP = Path(__file__).with_name("flexible-camera-mount.STEP")
ORIGINAL_LEFT_HOLE = Vector(7.757456045253352, 211.50407687657474, -160.6812198341927)
ORIGINAL_RIGHT_HOLE = Vector(52.75690606088136, 211.5064985763122, -160.45875090070774)
PLATE_NORMAL = Vector(-0.00464588445928453, 0.35222823403905534, 0.9359026054581319)
PLATE_LENGTH_AXIS = (ORIGINAL_RIGHT_HOLE - ORIGINAL_LEFT_HOLE).normalized()
PLATE_FRAME = Plane(ORIGINAL_LEFT_HOLE, x_dir=PLATE_LENGTH_AXIS, z_dir=PLATE_NORMAL)

# The lower bracket's concentric cylindrical faces share this local X coordinate.
SUPPORT_CENTER_X = -7.5
PLATE_CENTER_Y = -5.0
PLATE_LENGTH = 150
PLATE_WIDTH = 24.3
PLATE_THICKNESS = 4
CORNER_RADIUS = 6
HOLE_RADIUS = 1.7
HOLE_PITCH = 45
MAX_MOUNTING_OFFSET = 45
POSITION_STEP = 15
ROW_SPACING = 6
MOUNTING_ROWS = (0, -ROW_SPACING, -2 * ROW_SPACING)


def gen_step():
    (source,) = import_step(SOURCE_STEP).solids()
    bracket = PLATE_FRAME.to_local_coords(source)

    # Keep the original plate-to-bracket transition and fill out the symmetric
    # profile on the existing mounting plane.
    profile = Location((SUPPORT_CENTER_X, PLATE_CENTER_Y, 0)) * RectangleRounded(
        PLATE_LENGTH, PLATE_WIDTH, CORNER_RADIUS
    )
    plate = extrude(profile, amount=PLATE_THICKNESS)
    offsets = range(-MAX_MOUNTING_OFFSET, MAX_MOUNTING_OFFSET + 1, POSITION_STEP)
    hole_centers = {
        (SUPPORT_CENTER_X + offset + side * HOLE_PITCH / 2, y)
        for y in MOUNTING_ROWS
        for offset in offsets
        for side in (-1, 1)
    }
    holes = [
        Solid.make_cylinder(HOLE_RADIUS, PLATE_THICKNESS + 2, Plane((x, y, -1)))
        for x, y in sorted(hole_centers)
    ]
    (result,) = bracket.fuse(plate).cut(*holes).solids()
    if not result.is_valid:
        raise ValueError("The symmetric mount must be a valid solid")
    result = PLATE_FRAME.from_local_coords(result)
    result.label = "D435i end-effector camera mount, symmetric plate"
    return result
