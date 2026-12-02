"""Extend the D435i mounting plate and add two offset mounting positions."""

from pathlib import Path

from build123d import GeomType, Keep, Location, Plane, Solid, Vector, import_step


SOURCE_STEP = Path(__file__).with_name("flexible-camera-mount.STEP")
ORIGINAL_LEFT_HOLE = Vector(7.757456045253352, 211.50407687657474, -160.6812198341927)
ORIGINAL_RIGHT_HOLE = Vector(52.75690606088136, 211.5064985763122, -160.45875090070774)
PLATE_NORMAL = Vector(-0.00464588445928453, 0.35222823403905534, 0.9359026054581319)
PLATE_LENGTH_AXIS = (ORIGINAL_RIGHT_HOLE - ORIGINAL_LEFT_HOLE).normalized()
PLATE_FRAME = Plane(ORIGINAL_LEFT_HOLE, x_dir=PLATE_LENGTH_AXIS, z_dir=PLATE_NORMAL)

TRAVEL = 10
HOLE_PITCH = 45
HOLE_RADIUS = 1.7
PLATE_THICKNESS = 4
RIGHT_SECTION = 40


def gen_step():
    (original,) = import_step(SOURCE_STEP).solids()
    plate = PLATE_FRAME.to_local_coords(original)

    # This end face belongs only to the tilted camera plate.
    (left_wall,) = [
        face for face in plate.faces()
        if face.geom_type == GeomType.PLANE
        and abs(face.center().X + 30.034) < 0.02
        and abs(face.center().Z - 2) < 0.02
        and abs(face.area - 96.39) < 0.1
    ]
    left_extension = Solid.extrude(left_wall, (-TRAVEL, 0, 0))

    # Move the original curved tip. The cut crosses only the camera plate.
    section_plane = Plane((RIGHT_SECTION, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    body = plate.split(section_plane, keep=Keep.BOTTOM)
    right_tip = plate.split(section_plane, keep=Keep.TOP)
    (section_face,) = [
        face for face in right_tip.faces()
        if face.geom_type == GeomType.PLANE
        and abs(face.center().X - RIGHT_SECTION) < 1e-5
        and abs(face.normal_at().X) > 0.999
    ]
    bridge = Solid.extrude(section_face, (TRAVEL, 0, 0))
    extended = body.fuse(left_extension, bridge, right_tip.moved(Location((TRAVEL, 0, 0))))

    # The original right hole moves with its tip to the outermost position.
    new_hole_centers = (-TRAVEL, TRAVEL, HOLE_PITCH - TRAVEL, HOLE_PITCH)
    drills = [
        Solid.make_cylinder(HOLE_RADIUS, PLATE_THICKNESS + 2, Plane((x, 0, -1)))
        for x in new_hole_centers
    ]
    (result,) = extended.cut(*drills).solids()
    if not result.is_valid:
        raise ValueError("The adjusted mount must be a valid solid")
    result = PLATE_FRAME.from_local_coords(result)
    result.label = "D435i end-effector camera mount, three mounting positions"
    return result
