import abc
import xml.etree.ElementTree as ET
from decimal import Decimal
from typing import TYPE_CHECKING, NamedTuple

from qrcode.image.styles.body import BODY_SHAPES, GAP_RATIO
from qrcode.image.styles.moduledrawers.base import QRModuleDrawer

if TYPE_CHECKING:
    from qrcode.image.svg import SvgFragmentImage, SvgPathImage

ANTIALIASING_FACTOR = 4


class Coords(NamedTuple):
    x0: Decimal
    y0: Decimal
    x1: Decimal
    y1: Decimal
    xh: Decimal
    yh: Decimal


class BaseSvgQRModuleDrawer(QRModuleDrawer):
    img: "SvgFragmentImage"

    def __init__(self, *, size_ratio: Decimal = Decimal(1), **kwargs):
        super().__init__(**kwargs)
        self.size_ratio = size_ratio

    def initialize(self, *args, **kwargs) -> None:
        super().initialize(*args, **kwargs)
        self.box_delta = (1 - self.size_ratio) * self.img.box_size / 2
        self.box_size = Decimal(self.img.box_size) * self.size_ratio
        self.box_half = self.box_size / 2

    def coords(self, box) -> Coords:
        row, col = box[0]
        x = row + self.box_delta
        y = col + self.box_delta

        return Coords(
            x,
            y,
            x + self.box_size,
            y + self.box_size,
            x + self.box_half,
            y + self.box_half,
        )


class SvgQRModuleDrawer(BaseSvgQRModuleDrawer):
    tag = "rect"

    def initialize(self, *args, **kwargs) -> None:
        super().initialize(*args, **kwargs)

    def drawrect(self, box, is_active: bool):
        if not is_active:
            return
        self.img._img.append(self.el(box))

    @abc.abstractmethod
    def el(self, box): ...


class SvgSquareDrawer(SvgQRModuleDrawer):
    def initialize(self, *args, **kwargs) -> None:
        super().initialize(*args, **kwargs)
        self.unit_size = self.img.units(self.box_size)

    def el(self, box):
        coords = self.coords(box)
        return ET.Element(
            self.tag,
            x=self.img.units(coords.x0),
            y=self.img.units(coords.y0),
            width=self.unit_size,
            height=self.unit_size,
        )


class SvgCircleDrawer(SvgQRModuleDrawer):
    supports_eyes = False
    tag = "circle"

    def initialize(self, *args, **kwargs) -> None:
        super().initialize(*args, **kwargs)
        self.radius = self.img.units(self.box_half)

    def el(self, box):
        coords = self.coords(box)
        return ET.Element(
            self.tag,
            cx=self.img.units(coords.xh),
            cy=self.img.units(coords.yh),
            r=self.radius,
        )


class SvgPathQRModuleDrawer(BaseSvgQRModuleDrawer):
    img: "SvgPathImage"

    def drawrect(self, box, is_active: bool):
        if not is_active:
            return
        self.img._subpaths.append(self.subpath(box))

    @abc.abstractmethod
    def subpath(self, box) -> str: ...


class SvgPathSquareDrawer(SvgPathQRModuleDrawer):
    def subpath(self, box) -> str:
        coords = self.coords(box)
        x0 = self.img.units(coords.x0, text=False)
        y0 = self.img.units(coords.y0, text=False)
        x1 = self.img.units(coords.x1, text=False)
        y1 = self.img.units(coords.y1, text=False)

        return f"M{x0},{y0}H{x1}V{y1}H{x0}z"


class SvgPathCircleDrawer(SvgPathQRModuleDrawer):
    supports_eyes = False

    def initialize(self, *args, **kwargs) -> None:
        super().initialize(*args, **kwargs)

    def subpath(self, box) -> str:
        coords = self.coords(box)
        x0 = self.img.units(coords.x0, text=False)
        yh = self.img.units(coords.yh, text=False)
        radius = self.img.units(self.box_half, text=False)
        x1 = self.img.units(coords.x1, text=False)

        # rx,ry is the centerpoint of the arc
        # 1? is the x-axis-rotation
        # 2? is the large-arc-flag
        # 3? is the sweep flag
        # x,y is the point the arc is drawn to

        return f"M{x0},{yh}A{radius},{radius} 0 0 0 {x1},{yh}A{radius},{radius} 0 0 0 {x0},{yh}z"


class SvgConnectedDrawer(QRModuleDrawer):
    """Use elliptical arcs on exposed corners and straight edges at joins."""

    img: "SvgFragmentImage"
    needs_neighbors = True

    def __init__(self, style):
        self.shape = BODY_SHAPES[style]

    def initialize(self, img):
        super().initialize(img)
        self.paths = {}
        # The modules, after its first, which each bar drawn so far covers.
        self.covered = set()

    def drawrect(self, box, is_active):
        if not is_active:
            return
        shape = self.shape
        if shape.join_x != shape.join_y:
            # One path per run avoids hairline seams at fractional zoom.
            self._bar(box[0], is_active)
            return
        corners = shape.corners(is_active.N, is_active.E, is_active.S, is_active.W)
        if corners not in self.paths:
            self.paths[corners] = self._path(corners)
        dx, dy, path = self.paths[corners]
        x, y = box[0]
        self.img._add_shape_path(f"M{x + dx:g},{y + dy:g}{path}")

    def _bar(self, origin, is_active):
        x, y = origin
        img = self.img
        box = img.box_size
        row, col = img._module_at(x, y)
        if (row, col) in self.covered:
            return
        horizontal = self.shape.join_x
        step_y, step_x = (0, 1) if horizontal else (1, 0)
        joined_before = is_active.W if horizontal else is_active.N
        length = 0
        while True:
            row += step_y
            col += step_x
            joined_after = (
                row < img.modules_height
                and col < img.width
                and bool(img.modules[row][col])
            )
            if not joined_after or img._drawer_for(row, col) is not self:
                break
            # A subclass may leave a gap between modules, or put them out of line.
            offset = length + box
            if img.pixel_box(row, col)[0] != (x + step_x * offset, y + step_y * offset):
                break
            self.covered.add((row, col))
            length += box
        rx, ry = self.shape.width * box / 2, self.shape.height * box / 2
        # An end which meets a module of another drawer, such as one in an
        # alignment pattern, is straight and reaches the edge.
        along = rx if horizontal else ry
        before = along if joined_before else 0
        length += before + (along if joined_after else 0)
        arc = f"a{rx:g},{ry:g} 0 0 1 "
        if horizontal:
            end = f"v{2 * ry:g}" if joined_after else f"{arc}0,{2 * ry:g}"
            start = "" if joined_before else f"{arc}0,{-2 * ry:g}"
            path = f"M{x + rx - before:g},{y + box / 2 - ry:g}h{length:g}{end}h{-length:g}{start}z"
        else:
            end = f"h{-2 * rx:g}" if joined_after else f"{arc}{-2 * rx:g},0"
            start = "" if joined_before else f"{arc}{2 * rx:g},0"
            path = f"M{x + box / 2 + rx:g},{y + ry - before:g}v{length:g}{end}v{-length:g}{start}z"
        img._add_shape_path(path)

    def _path(self, corners):
        # Start at the top midpoint. Each quadrant is an arc or two lines.
        box = self.img.box_size
        hx, hy = self.shape.width * box / 2, self.shape.height * box / 2
        rx, ry = hx * self.shape.radius, hy * self.shape.radius
        nw, ne, se, sw = corners
        arc = f"a{rx:g},{ry:g} 0 0 1 "
        parts = []
        for curved, sx, sy, horizontal in (
            (ne, 1, 1, True),
            (se, -1, 1, False),
            (sw, -1, -1, True),
            (nw, 1, -1, False),
        ):
            x, y = sx * hx, sy * hy
            if curved:
                # Straight runs either side of the arc vanish at full radius.
                lead, tail = (
                    (f"h{x - sx * rx:g}", f"v{y - sy * ry:g}")
                    if horizontal
                    else (f"v{y - sy * ry:g}", f"h{x - sx * rx:g}")
                )
                if self.shape.radius == 1:
                    lead = tail = ""
                parts.append(f"{lead}{arc}{sx * rx:g},{sy * ry:g}{tail}")
            elif horizontal:
                parts.append(f"h{x:g}v{y:g}")
            else:
                parts.append(f"v{y:g}h{x:g}")
        return box / 2, box / 2 - hy, "".join(parts) + "z"


def body_aliases(square, circle):
    gap = Decimal(str(GAP_RATIO))
    return {
        "square": (square, {}),
        "circle": (circle, {}),
        "gapped-circle": (circle, {"size_ratio": gap}),
        "gapped-square": (square, {"size_ratio": gap}),
        **{
            name: (SvgConnectedDrawer, {"style": name})
            for name in ("rounded", "soft", "horizontal-bars", "vertical-bars")
        },
    }
