"""Shared outlines for the 7x7 finder patterns, in module units."""

from __future__ import annotations

from functools import lru_cache
from typing import TYPE_CHECKING

from qrcode.image.styles.body import SOFT_RADIUS
from qrcode.image.styles.moduledrawers.base import QRModuleDrawer

if TYPE_CHECKING:
    from qrcode.image.base import BaseImageWithDrawer

# Corner radius as a fraction of the side, and cubic Bézier handle length
# as a fraction of the radius. 0.5523 approximates a quarter circle.
_FRAME_PROFILES = {
    "square": (0, 0),
    "rounded": (0.22, 0.5523),
    "soft": (0, 0.5523),
    "squircle": (0.5, 1.0),
    "leaf": (0.25, 0.5523),
    "bevel": (0.12, 0),
}
_CENTER_PROFILES = {
    **_FRAME_PROFILES,
    "circle": (0.5, 0.5522847498307936),
    "cushion": (0.5, 0.73),
    "extra-rounded": (0.38, 0.5523),
}
# Corner radii in modules, the same for every contour, rather than a fraction
# of the side. Soft eyes match the corners of soft body modules.
_FIXED_RADII = {"soft": SOFT_RADIUS / 2}


def _corners(style: str, inset: int, flip: bool, size: int = 7):
    """Yield each corner's start, two controls and end, clockwise."""
    low, high = inset, size - inset
    fraction, handle = _CENTER_PROFILES[style]
    radius = _FIXED_RADII.get(style, (high - low) * fraction)
    for x, y, dx, dy in (
        (low, low, 0, 1),
        (high, low, -1, 0),
        (high, high, 0, -1),
        (low, high, 1, 0),
    ):
        # Mirror the leaf so the pointed diagonal faces the outside corner.
        r = 0 if style == "leaf" and (x == y) != flip else radius
        k = r * (1 - handle)
        yield (
            (x + dx * r, y + dy * r),
            (x + dx * k, y + dy * k),
            (x + dy * k, y - dx * k),
            (x + dy * r, y - dx * r),
        )


class EyeDrawer(QRModuleDrawer):
    """
    Draw an entire finder or alignment pattern at its top-left module, skipping
    the rest of its modules.
    """

    img: BaseImageWithDrawer

    def __init__(self, frame: str | None = None, center: str | None = None):
        if frame is None:
            frame = "square"
        if center is None:
            center = frame
        for option, style, profiles in (
            ("eye", frame, _FRAME_PROFILES),
            ("eye_center", center, _CENTER_PROFILES),
        ):
            if not isinstance(style, str) or style not in profiles:
                msg = f"Invalid {option} {style!r}. Choose from {', '.join(profiles)}"
                if (
                    option == "eye"
                    and isinstance(style, str)
                    and style in _CENTER_PROFILES
                ):
                    msg += f'. Use eye_center="{style}" for the centre only.'
                raise ValueError(msg)
        self.frame = frame
        self.center = center

    def bit_rows(self, box: int, size: int = 7) -> tuple[int, ...]:
        # Bound retained memory. A bitmap grows quadratically with box size.
        if box > 64:
            return _eye_rows.__wrapped__(self.frame, self.center, box, size)
        return _eye_rows(self.frame, self.center, box, size)

    def drawrect(self, box, is_active):
        x, y = box[0]
        img = self.img
        row = y // img.box_size - img.border
        col = x // img.box_size - img.border
        eye = (row, col) in img.eye_positions
        if eye or (row, col) in img.alignment_positions:
            # A finder is turned to face its corner of the code. Alignment
            # patterns are all turned like the top-left one.
            flip = eye and row != col
            size = 7 if eye else 5
            contours = [
                list(_corners(style, inset, flip, size))
                for inset, style in enumerate((self.frame, self.frame, self.center))
            ]
            # Reverse the hole so nonzero winding fills only the frame and centre.
            contours[1] = [corner[::-1] for corner in reversed(contours[1])]
            self.img.draw_eye(x, y, contours)


def _insets(style: str, inset: int, box: int, size: int):
    """Rasterize one corner. At each pixel centre, find the curve's x intercept."""
    corner = next(_corners(style, inset, style == "leaf", size))
    (x0, y0), (_, y1), (x2, _), (x3, y3) = corner
    # Only the top half needs solving. The other half is its reflection.
    height = (size - 2 * inset) * box
    for row in range((height + 1) // 2):
        y = (row + 0.5) / box + inset
        if y >= y0:
            yield inset * box
            continue
        # The cubic is monotone in y. Bisect to subpixel precision.
        lo, hi = 0.0, 1.0
        for _ in range(16):
            t = (lo + hi) / 2
            u = 1 - t
            if u**3 * y0 + 3 * u * u * t * y1 + (3 * u * t * t + t**3) * y3 > y:
                lo = t
            else:
                hi = t
        x = (u**3 + 3 * u * u * t) * x0 + 3 * u * t * t * x2 + t**3 * x3
        yield round(x * box)


@lru_cache(maxsize=16)
def _eye_rows(frame: str, center: str, box: int, size: int) -> tuple[int, ...]:
    """
    Each bit represents a dark pixel, in a finder (size 7) or an alignment
    pattern (size 5). Mirror a finder for the other two.
    """
    width = size * box
    rows = [0] * width
    for inset, style in enumerate((frame, frame, center)):
        edge = inset * box
        for i, cut in enumerate(_insets(style, inset, box, size), edge):
            # XOR the three nested module spans to cut out the light ring.
            # A leaf has sharp top-left and bottom-right corners.
            left = edge if style == "leaf" else cut
            rows[i] ^= (1 << (width - left)) - (1 << cut)
            if i != width - 1 - i:
                rows[-1 - i] ^= (1 << (width - cut)) - (1 << left)
    return tuple(rows)
