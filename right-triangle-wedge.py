"""Solid right-triangular wedge. All dimensions are in millimeters."""

from build123d import Face, Solid, Wire


LENGTH = 35
WIDTH = 50
HEIGHT = 21


def gen_step():
    """Build the wedge with its tall end at X=0 and its tip at X=LENGTH."""
    profile = Face(Wire.make_polygon([(0, 0, 0), (LENGTH, 0, 0), (0, 0, HEIGHT)]))
    wedge = Solid.extrude(profile, (0, WIDTH, 0))
    wedge.label = "Right triangular wedge 35 x 50 x 21 mm"
    return wedge
