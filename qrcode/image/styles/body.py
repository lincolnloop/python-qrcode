"""Geometry for body modules, measured in fractions of one module."""

from math import sqrt
from typing import NamedTuple

GAP_RATIO = 0.8
# Corner radius of the "soft" body, as a fraction of half a module.
SOFT_RADIUS = 0.5


class BodyShape(NamedTuple):
    width: float = 1
    height: float = 1
    radius: float = 1
    join_x: bool = False
    join_y: bool = False

    def corners(self, north=False, east=False, south=False, west=False):
        """Which corners to round, clockwise from top left."""
        if not self.join_x:
            east = west = False
        if not self.join_y:
            north = south = False
        return (
            not (north or west),
            not (north or east),
            not (south or east),
            not (south or west),
        )

    def spans(self, size, corners):
        """Horizontal pixel spans, sampled at pixel centres, end exclusive."""
        nw, ne, se, sw = corners
        cx = size / 2
        half_width, half_height = cx * self.width, cx * self.height
        rx, ry = half_width * self.radius, half_height * self.radius
        margin = int(cx - half_width + 0.5)
        for y in range(size):
            dy = y + 0.5 - cx
            if abs(dy) >= half_height:
                yield 0, 0
                continue
            cut = margin
            if ry and abs(dy) > half_height - ry:
                # Intersect this row with the quarter ellipse at the corner.
                t = (abs(dy) - half_height + ry) / ry
                cut = int(cx - half_width + rx * (1 - sqrt(max(0, 1 - t * t))) + 0.5)
            left, right = (nw, ne) if dy < 0 else (sw, se)
            yield cut if left else margin, size - (cut if right else margin)


BODY_SHAPES = {
    "square": BodyShape(radius=0),
    "gapped-square": BodyShape(GAP_RATIO, GAP_RATIO, radius=0),
    "circle": BodyShape(),
    "gapped-circle": BodyShape(GAP_RATIO, GAP_RATIO),
    "rounded": BodyShape(join_x=True, join_y=True),
    "soft": BodyShape(radius=SOFT_RADIUS, join_x=True, join_y=True),
    "horizontal-bars": BodyShape(height=GAP_RATIO, join_x=True),
    "vertical-bars": BodyShape(width=GAP_RATIO, join_y=True),
}
