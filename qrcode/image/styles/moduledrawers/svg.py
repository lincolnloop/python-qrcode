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

    def _all_coords(self) -> list[Coords]:
        """The coordinates of each module on the diagonal from the top left."""
        img = self.img
        corners = [
            (i + img.border) * img.box_size
            for i in range(max(img.width, img.modules_height))
        ]
        return [self.coords(((corner, corner),)) for corner in corners]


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

    def row_painter(self, own):
        root, tag, size = self.img._img, self.tag, self.unit_size
        starts = [self.img.units(coords.x0) for coords in self._all_coords()]
        add = ET.SubElement

        def paint(row, cols):
            y = starts[row]
            for col in cols:
                add(
                    root, tag, {"x": starts[col], "y": y, "width": size, "height": size}
                )

        return paint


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

    def row_painter(self, own):
        root, tag, radius = self.img._img, self.tag, self.radius
        centres = [self.img.units(coords.xh) for coords in self._all_coords()]
        add = ET.SubElement

        def paint(row, cols):
            cy = centres[row]
            for col in cols:
                add(root, tag, {"cx": centres[col], "cy": cy, "r": radius})

        return paint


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

    def row_painter(self, own):
        add = self.img._subpaths.append
        spans = [
            (self.img.units(c.x0, text=False), self.img.units(c.x1, text=False))
            for c in self._all_coords()
        ]
        # The text of each column, around that of the row.
        columns = [(f"M{x0},", f"H{x1}V", f"H{x0}z") for x0, x1 in spans]
        rows = [(str(y0), str(y1)) for y0, y1 in spans]

        def paint(row, cols):
            y0, y1 = rows[row]
            for col in cols:
                start, across, back = columns[col]
                add(f"{start}{y0}{across}{y1}{back}")

        return paint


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

    def row_painter(self, own):
        add = self.img._subpaths.append
        units = self.img.units
        all_coords = self._all_coords()
        radius = units(self.box_half, text=False)
        arc = f"A{radius},{radius} 0 0 0 "
        rows = [str(units(c.yh, text=False)) for c in all_coords]
        columns = [
            (units(c.x0, text=False), units(c.x1, text=False)) for c in all_coords
        ]

        def paint(row, cols):
            y = rows[row]
            there, back = f",{y}{arc}", f",{y}z"
            for col in cols:
                x0, x1 = columns[col]
                add(f"M{x0}{there}{x1}{there}{x0}{back}")

        return paint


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
        img._add_shape_path(self._bar_path(x, y, length, joined_before, joined_after))

    def _bar_path(self, x, y, length, joined_before, joined_after):
        """The path of a bar whose last module starts length after its first."""
        box = self.img.box_size
        horizontal = self.shape.join_x
        rx, ry = self.shape.width * box / 2, self.shape.height * box / 2
        # An end which meets a module of another drawer, such as one in an
        # alignment pattern, is straight and reaches the edge.
        along = rx if horizontal else ry
        before = along if joined_before else 0
        if horizontal:
            start = f"M{x + rx - before:g},{y + box / 2 - ry:g}"
        else:
            start = f"M{x + box / 2 + rx:g},{y + ry - before:g}"
        # The rest is relative, so the same for each bar of this length.
        key = (length, bool(joined_before), bool(joined_after))
        if key not in self.paths:
            self.paths[key] = self._bar_outline(rx, ry, *key)
        return start + self.paths[key]

    def _bar_outline(self, rx, ry, length, joined_before, joined_after):
        along = rx if self.shape.join_x else ry
        before = along if joined_before else 0
        length += before + (along if joined_after else 0)
        arc = f"a{rx:g},{ry:g} 0 0 1 "
        if self.shape.join_x:
            end = f"v{2 * ry:g}" if joined_after else f"{arc}0,{2 * ry:g}"
            start = "" if joined_before else f"{arc}0,{-2 * ry:g}"
            return f"h{length:g}{end}h{-length:g}{start}z"
        end = f"h{-2 * rx:g}" if joined_after else f"{arc}{-2 * rx:g},0"
        start = "" if joined_before else f"{arc}{2 * rx:g},0"
        return f"v{length:g}{end}v{-length:g}{start}z"

    def row_painter(self, own):
        img = self.img
        add, box = img._add_shape_path, img.box_size
        # A light row and column after the last, which are also before the first.
        modules = [[*row, False] for row in img.modules]
        modules.append([False] * len(modules[0]))
        corners = [
            (i + img.border) * box for i in range(max(img.width, img.modules_height))
        ]
        if self.shape.join_x != self.shape.join_y:
            # Along the bars, which are in columns if they are vertical.
            horizontal = self.shape.join_x
            lines = modules if horizontal else list(zip(*modules, strict=True))
            owned = own if horizontal else list(zip(*own, strict=True))

            def paint_bars(row, cols):
                for col in cols:
                    across, start = (row, col) if horizontal else (col, row)
                    line, mine = lines[across], owned[across]
                    joined_before = line[start - 1]
                    if joined_before and mine[start - 1]:
                        # Drawn with the module it joins.
                        continue
                    end = start + 1
                    while line[end] and mine[end]:
                        end += 1
                    length = (end - 1 - start) * box
                    x, y = corners[col], corners[row]
                    add(self._bar_path(x, y, length, joined_before, line[end]))

            return paint_bars

        dx, dy, _ = self._path((False,) * 4)
        xs = [f"M{x + dx:g}," for x in corners]
        ys = [f"{y + dy:g}" for y in corners]
        paths = {}

        def paint(row, cols):
            above, line, below = modules[row - 1], modules[row], modules[row + 1]
            y = ys[row]
            for col in cols:
                near = above[col], line[col + 1], below[col], line[col - 1]
                path = paths.get(near)
                if path is None:
                    path = paths[near] = self._path(self.shape.corners(*near))[2]
                add(f"{xs[col]}{y}{path}")

        return paint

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


# The drawers with a row_painter(own), which returns a function to draw the dark
# modules of a row, given its number and their columns, as drawrect() would one by
# one. own has a row of bytes for each of the code: 1 if the module is this
# drawer's. A subclass may draw something else, so these are exact types.
ROW_DRAWERS = (
    SvgSquareDrawer,
    SvgCircleDrawer,
    SvgPathSquareDrawer,
    SvgPathCircleDrawer,
    SvgConnectedDrawer,
)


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
