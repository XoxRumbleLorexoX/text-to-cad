"""Compact bearing housing for the product-structure reference fixture."""

from build123d import Align, Box, Cylinder, Location


WIDTH_MM = 60.0
DEPTH_MM = 60.0
HEIGHT_MM = 20.0
BEARING_SEAT_RADIUS_MM = 12.2
MOUNT_HOLE_RADIUS_MM = 2.25
MOUNT_OFFSET_MM = 24.0


def gen_step():
    centered = (Align.CENTER, Align.CENTER, Align.CENTER)
    housing = Box(WIDTH_MM, DEPTH_MM, HEIGHT_MM, align=centered)
    bearing_seat = Cylinder(BEARING_SEAT_RADIUS_MM, HEIGHT_MM + 2.0, align=centered)
    housing = housing - bearing_seat
    for x, y in (
        (-MOUNT_OFFSET_MM, -MOUNT_OFFSET_MM),
        (MOUNT_OFFSET_MM, -MOUNT_OFFSET_MM),
        (-MOUNT_OFFSET_MM, MOUNT_OFFSET_MM),
        (MOUNT_OFFSET_MM, MOUNT_OFFSET_MM),
    ):
        hole = Cylinder(MOUNT_HOLE_RADIUS_MM, HEIGHT_MM + 2.0, align=centered).locate(Location((x, y, 0)))
        housing = housing - hole
    housing.label = "bearing_housing"
    return housing
