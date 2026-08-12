"""Simplified 8 x 24 x 7 mm bearing envelope for the reference fixture."""

from build123d import Align, Cylinder


OUTER_RADIUS_MM = 12.0
BORE_RADIUS_MM = 4.1
WIDTH_MM = 7.0


def gen_step():
    outer = Cylinder(OUTER_RADIUS_MM, WIDTH_MM, align=(Align.CENTER, Align.CENTER, Align.CENTER))
    bore = Cylinder(BORE_RADIUS_MM, WIDTH_MM + 2.0, align=(Align.CENTER, Align.CENTER, Align.CENTER))
    bearing = outer - bore
    bearing.label = "reference_bearing"
    return bearing
