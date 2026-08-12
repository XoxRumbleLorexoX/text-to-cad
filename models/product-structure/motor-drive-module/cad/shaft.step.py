"""Straight 8 mm shaft for the product-structure reference fixture."""

from build123d import Align, Cylinder


SHAFT_RADIUS_MM = 4.0
SHAFT_LENGTH_MM = 70.0


def gen_step():
    shaft = Cylinder(SHAFT_RADIUS_MM, SHAFT_LENGTH_MM, align=(Align.CENTER, Align.CENTER, Align.CENTER))
    shaft.label = "drive_shaft"
    return shaft
