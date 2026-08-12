"""Simplified motor envelope for the product-structure reference fixture."""

from build123d import Align, Cylinder


BODY_RADIUS_MM = 20.0
BODY_LENGTH_MM = 40.0
SHAFT_RADIUS_MM = 4.0
SHAFT_EXTENSION_MM = 12.0


def gen_step():
    body = Cylinder(BODY_RADIUS_MM, BODY_LENGTH_MM, align=(Align.CENTER, Align.CENTER, Align.CENTER))
    shaft = Cylinder(
        SHAFT_RADIUS_MM,
        BODY_LENGTH_MM + 2 * SHAFT_EXTENSION_MM,
        align=(Align.CENTER, Align.CENTER, Align.CENTER),
    )
    motor = body.fuse(shaft)
    motor.label = "reference_motor"
    return motor
