from __future__ import annotations

import decimal
import math
import re
import uuid
import warnings
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, overload

import qrcode.image.base
from qrcode.compat.etree import ET
from qrcode.image.base import _external_stacklevel, _format_or_kind
from qrcode.image.styles.colormasks import ImageColorMask, _Gradient, _mask_colors
from qrcode.image.styles.embedded import logo_box, logo_warnings, validate_ratio
from qrcode.image.styles.moduledrawers import svg as svg_drawers

if TYPE_CHECKING:
    from qrcode.image.styles.moduledrawers.base import QRModuleDrawer


# A name as XML defines one: https://www.w3.org/TR/xml/#NT-Name
_NAME_START = (
    ":A-Z_a-z\xc0-\xd6\xd8-\xf6\xf8-\u02ff\u0370-\u037d\u037f-\u1fff"
    "\u200c\u200d\u2070-\u218f\u2c00-\u2fef\u3001-\ud7ff\uf900-\ufdcf"
    "\ufdf0-\ufffd\U00010000-\U000effff"
)
_XML_NAME = re.compile(
    f"[{_NAME_START}][{_NAME_START}.0-9\xb7\u0300-\u036f\u203f\u2040-]*"
)


def _check_xml_name(name, kind: str) -> None:
    """
    Raise ``ValueError`` for a tag or attribute name which isn't an XML name.

    lxml does this itself, but ``xml.etree`` writes a name as it is given, so
    markup in a name would be markup in the image.
    """
    text = name.text if isinstance(name, ET.QName) else name
    # A qualified name is "{namespace}name", and the namespace gets escaped.
    local = text.rpartition("}")[2] if str(text).startswith("{") else text
    if not isinstance(local, str) or not _XML_NAME.fullmatch(local):
        raise ValueError(f"Invalid {kind} name {text!r}")


def _format_svg_color(color) -> tuple[str | None, str | None]:
    """
    Format a CSS color string or RGB(A) tuple for SVG attributes.

    Returns ``(color_str, opacity_str)``; ``color_str`` is ``None`` for
    transparent or ``None``.
    """
    if color is None:
        return None, None
    if isinstance(color, str):
        stripped = color.strip()
        if not stripped or any(
            ord(c) < 0x20 or ord(c) in (0x7F, 0xFFFE, 0xFFFF) for c in stripped
        ):
            raise ValueError(f"Invalid color {color!r}")
        if stripped.lower() == "transparent":
            return None, None
        return stripped, None
    try:
        rgba = tuple(color)
    except TypeError:
        raise ValueError(f"Invalid color {color!r}") from None
    if len(rgba) not in (3, 4) or not all(
        isinstance(c, int) and not isinstance(c, bool) and 0 <= c <= 255 for c in rgba
    ):
        raise ValueError(f"Invalid color {color!r}")
    r, g, b = rgba[:3]
    if len(rgba) == 4:
        a = rgba[3]
        if a == 0:
            return None, None
        if a < 255:
            opacity = f"{a / 255:.3f}".rstrip("0").rstrip(".")
            return f"#{r:02x}{g:02x}{b:02x}", opacity
    return f"#{r:02x}{g:02x}{b:02x}", None


def _gradient_fill(svg, gradient: _Gradient, size: int) -> str:
    """One paint server for the whole QR, including separate module elements."""
    prefix = "qr-" + uuid.uuid4().hex
    defs = ET.SubElement(svg, "defs", fill="none")
    mid = size / 2

    def paint(name, tag, **attrs):
        element = ET.SubElement(
            defs,
            tag,
            id=name,
            gradientUnits="userSpaceOnUse",
            **{k: f"{v:.12g}" for k, v in attrs.items()},
        )
        for offset, color in enumerate((gradient.start, gradient.end)):
            stop = ET.SubElement(element, "stop", offset=str(offset))
            stop.set("stop-color", "#" + bytes(color[:3]).hex())
            if color[3] != 255:
                stop.set("stop-opacity", f"{color[3] / 255:.6g}")

    if gradient.kind == "radial":
        paint(prefix, "radialGradient", cx=mid, cy=mid, r=mid * math.sqrt(2))
    elif gradient.kind == "square":
        # Each triangle varies along the axis furthest from the centre.
        pattern = ET.SubElement(
            defs,
            "pattern",
            id=prefix,
            patternUnits="userSpaceOnUse",
            width=str(size),
            height=str(size),
        )
        corners = [(0, 0), (size, 0), (size, size), (0, size)]
        for i, (x, y) in enumerate(corners):
            a, b = corners[(i + 1) % 4]
            name = f"{prefix}-{i}"
            paint(
                name, "linearGradient", x1=mid, y1=mid, x2=(x + a) / 2, y2=(y + b) / 2
            )
            ET.SubElement(
                pattern,
                "path",
                d=f"M{mid},{mid}L{x},{y} {a},{b}Z",
                fill=f"url(#{name})",
                **{"shape-rendering": "crispEdges"},
            )
    else:
        horizontal = gradient.kind == "horizontal"
        paint(
            prefix,
            "linearGradient",
            x1=0,
            y1=0,
            x2=size if horizontal else 0,
            y2=0 if horizontal else size,
        )
    return f"url(#{prefix})"


class SvgFragmentImage(qrcode.image.base.BaseImageWithDrawer):
    """
    SVG image builder

    Creates a QR-code image as a SVG document fragment.
    """

    _SVG_namespace = "http://www.w3.org/2000/svg"
    kind = "SVG"
    allowed_kinds = ("SVG",)
    background: str | None = None
    _apply_fill_to_root = True
    _merge_modules = False
    _fill_color: str | None = None
    _fill_opacity: str | None = None
    _back_color: str | None = None
    _back_opacity: str | None = None
    _back_color_set = False
    default_drawer_class: type[QRModuleDrawer] = svg_drawers.SvgSquareDrawer
    drawer_aliases: qrcode.image.base.DrawerAliases = svg_drawers.body_aliases(
        svg_drawers.SvgSquareDrawer, svg_drawers.SvgCircleDrawer
    )
    accepted_options = frozenset(
        {
            "attrib",
            "fill_color",
            "back_color",
            "color_mask",
            "embedded_image",
            "embedded_image_path",
            "embedded_image_ratio",
        }
    )
    _logo = None

    def __init__(self, *args, **kwargs):
        ET.register_namespace("svg", self._SVG_namespace)
        # make_image() passes the size in modules positionally, so a width
        # keyword is the SVG attribute.
        self._svg_width = kwargs.pop("width", None) if args else None
        if not isinstance(self._svg_width, (str, ET.QName, type(None))):
            msg = f"{type(self).__name__} got unexpected arguments: width"
            raise TypeError(msg)
        super().__init__(*args, **kwargs)
        # Save the unit size, for example the default box_size of 10 is '1mm'.
        self.unit_size = self.units(self.box_size)

    def _accepts_option(self, name, value):
        # Other arguments set attributes on the root element. No SVG attribute
        # has an underscore in its name, and their values are strings.
        return name in self.accepted_options or (
            "_" not in name and isinstance(value, (str, ET.QName))
        )

    @overload
    def units(self, pixels: int | Decimal, text: Literal[False]) -> Decimal: ...

    @overload
    def units(self, pixels: int | Decimal, text: Literal[True] = True) -> str: ...

    def units(self, pixels: int, text=True) -> Decimal | str:
        """
        Converts pixel values into a decimal representation with up to three decimal
        places of precision or a string representation, optionally rounding to
        lower precision without data loss.
        """
        units = Decimal(pixels)
        if not text:
            return units

        # Round the decimal to 3 decimal places first, then try to reduce precision
        # further by attempting to round to 2 decimals, 1 decimal, and whole numbers.
        # If any rounding causes data loss (raises Inexact), keep the previous
        # precision.
        units = units.quantize(Decimal("0.001"))
        context = decimal.Context(traps=[decimal.Inexact])
        try:
            for d in (Decimal("0.01"), Decimal("0.1"), Decimal(0)):
                units = units.quantize(d, context=context)
        except decimal.Inexact:
            pass

        return str(units)

    def save(self, stream, format=None, *, kind=None):
        format = _format_or_kind(format, kind)
        if format is None:
            self.check_path_kind(stream)
        self.check_kind(format)
        self._write(stream)

    def __str__(self) -> str:
        """The SVG markup as text, without an XML declaration."""
        return ET.tostring(self._img, encoding="unicode")

    def _repr_svg_(self) -> str:
        """Inline SVG for notebook displays, without the XML declaration."""
        return str(self)

    def to_string(self, **kwargs):
        """
        Deprecated: use ``str(img)`` for text, or :meth:`to_bytes` for the
        encoded document. The keyword arguments go to ``ET.tostring()``.
        """
        warnings.warn(
            "to_string() is deprecated, use str(img) or img.to_bytes() instead.",
            DeprecationWarning,
            stacklevel=_external_stacklevel(),
        )
        return ET.tostring(self._img, **kwargs)

    def new_image(
        self,
        *,
        fill_color=None,
        back_color=None,
        color_mask=None,
        embedded_image=None,
        embedded_image_path=None,
        embedded_image_ratio=0.25,
        **kwargs,
    ):
        validate_ratio(embedded_image_ratio)
        if embedded_image is not None or embedded_image_path is not None:
            from qrcode.image._svg_images import image_uri  # noqa: PLC0415

            self._logo = image_uri(embedded_image, embedded_image_path)
            self.embedded_image_ratio = embedded_image_ratio
            self.needs_processing = True
        paint = None
        if color_mask is not None:
            fill_color, back_color, paint = _mask_colors(
                color_mask, fill_color, back_color, allow_image=True
            )
        if fill_color is not None:
            color, opacity = _format_svg_color(fill_color)
            self._fill_color = "none" if color is None else color
            self._fill_opacity = opacity
        else:
            self._fill_color = None
            self._fill_opacity = None

        bg_input = self.background if back_color is None else back_color
        self._back_color, self._back_opacity = _format_svg_color(bg_input)
        self._back_color_set = True
        svg = self._svg(**kwargs)
        if paint is not None:
            # A merged outline is scaled from modules to pixels by the path.
            size = (
                self.pixel_size // self.box_size
                if self._merge_modules
                else self.pixel_size
            )
            if isinstance(paint, ImageColorMask):
                from qrcode.image._svg_images import image_fill  # noqa: PLC0415

                self._fill_color = image_fill(svg, paint, size)
            else:
                self._fill_color = _gradient_fill(svg, paint, size)
            if self._apply_fill_to_root:
                svg.set("fill", self._fill_color)
        return svg

    def warnings_for(self, qr):
        if self._logo is not None:
            yield from logo_warnings(qr)

    def process(self):
        if self._logo is not None:
            from qrcode.image._svg_images import add_image  # noqa: PLC0415

            offset, size = logo_box(
                self.pixel_size, self.box_size, self.embedded_image_ratio
            )
            add_image(self._img, self._logo, size, offset)

    def _svg(self, tag="svg", version="1.1", **kwargs):
        dimension = self.units(self.pixel_size, text=False)
        viewBox = kwargs.get("viewBox", f"0 0 {dimension} {dimension}")
        kwargs["viewBox"] = viewBox
        _check_xml_name(tag, "tag")
        attrib = kwargs.get("attrib")
        for name in (*(attrib if isinstance(attrib, dict) else ()), *kwargs):
            _check_xml_name(name, "attribute")
        svg = ET.Element(
            tag,
            version=version,
            **kwargs,
        )
        # A plain default namespace, which the unprefixed children also get and
        # which works when inlined in HTML.
        svg.set("xmlns", self._SVG_namespace)
        if self._svg_width is not None:
            svg.set("width", self._svg_width)
        if self._apply_fill_to_root:
            if self._fill_color is not None:
                svg.set("fill", self._fill_color)
            if self._fill_opacity is not None:
                svg.set("fill-opacity", self._fill_opacity)
        back_color = self._back_color
        back_opacity = self._back_opacity
        if not self._back_color_set and self.background is not None:
            back_color, back_opacity = _format_svg_color(self.background)
        if back_color is not None:
            rect_attrib = {
                "fill": back_color,
                "x": "0",
                "y": "0",
                "width": "100%",
                "height": "100%",
            }
            if back_opacity is not None:
                rect_attrib["fill-opacity"] = back_opacity
            elif self._apply_fill_to_root and (
                self._fill_opacity is not None or svg.get("fill-opacity") is not None
            ):
                rect_attrib["fill-opacity"] = "1"
            svg.append(ET.Element("rect", rect_attrib))
        return svg

    def draw_eye(self, x, y, contours):
        def point(pair):
            px, py = pair
            return f"{x + px * self.box_size:.10g},{y + py * self.box_size:.10g}"

        parts = []
        for corners in contours:
            for i, (start, a, b, end) in enumerate(corners):
                parts.append(("L" if i else "M") + point(start))
                if start != end:
                    parts.append(f"C{point(a)} {point(b)} {point(end)}")
            parts.append("Z")
        self._add_shape_path("".join(parts))

    def _add_shape_path(self, path):
        ET.SubElement(self._img, "path", d=path)

    def _write(self, stream):
        ET.ElementTree(self._img).write(stream, xml_declaration=False)


class SvgImage(SvgFragmentImage):
    """
    Standalone SVG image builder

    Creates a QR-code image as a standalone SVG document.
    """

    def _write(self, stream):
        ET.ElementTree(self._img).write(stream, encoding="UTF-8", xml_declaration=True)


def _outline_path(modules, border: int) -> str:
    """
    Return the path data for the dark modules, in units of one module.

    Rather than a square for each module, this draws the outlines of the dark
    areas (and of the holes in them), which takes the fewest lines. It collects
    every side of a module which has dark on one side and light on the other,
    then follows them around, each exactly once, until none are left.

    Where two dark modules touch only at a corner, four of these sides meet and
    the outline runs straight on, crossing itself. The even-odd fill rule
    draws that correctly whichever way round each loop goes, since a point is
    inside the shape when there is an odd number of lines between it and the
    outside.
    """
    size = len(modules)
    blank = [False] * (size + 2)
    rows = [blank, *([False, *map(bool, row), False] for row in modules), blank]
    # The sides, as (x, y, is_vertical) of their left or top end. This order
    # makes the first one left of any outline the top side of its top left
    # corner.
    sides = {}
    for y in range(size + 1):
        above, below = rows[y], rows[y + 1]
        for x in range(size + 1):
            if above[x + 1] != below[x + 1]:
                sides[x, y, False] = True
            if below[x] != below[x + 1]:
                sides[x, y, True] = True

    path = []
    # Start each outline relative to the start of the last, where "z" ends.
    last_x = last_y = -border
    for start in tuple(sides):
        if start not in sides:
            continue
        x, y, _ = start
        path.append(f"m{x - last_x} {y - last_y}")
        last_x, last_y = x, y
        dx, dy = 1, 0
        length = 0
        while True:
            # Straight on where possible, otherwise turn right or left.
            for step_x, step_y in ((dx, dy), (-dy, dx), (dy, -dx)):
                # A step up or to the left takes the side which ends here.
                side = (x + min(step_x, 0), y + min(step_y, 0), step_x == 0)
                if sides.pop(side, False):
                    break
            else:
                # Back at the start: "z" draws the last line.
                path.append("z")
                break
            if (step_x, step_y) != (dx, dy):
                path.append(f"{'h' if dx else 'v'}{length * (dx + dy)}")
                dx, dy = step_x, step_y
                length = 0
            x += dx
            y += dy
            length += 1
    # The first move is from the corner of the image, so it is absolute.
    return "".join(path).replace("m", "M", 1)


class SvgPathImage(SvgImage):
    """
    SVG image builder with one single <path> element (removes white spaces
    between individual QR points).

    Square modules are merged into the outlines of the dark areas, which makes
    a much smaller file. Other module drawers add a shape for each module.
    """

    QR_PATH_STYLE = {
        "fill": "#000000",
        "fill-opacity": "1",
        "fill-rule": "nonzero",
        "stroke": "none",
    }

    _apply_fill_to_root = False
    needs_processing = True
    path: ET.Element | None = None
    default_drawer_class: type[QRModuleDrawer] = svg_drawers.SvgPathSquareDrawer
    drawer_aliases = svg_drawers.body_aliases(
        svg_drawers.SvgPathSquareDrawer, svg_drawers.SvgPathCircleDrawer
    )

    def new_image(self, **kwargs):
        self._subpaths: list[str] = []
        # Whole squares can be merged, which process() does from the matrix.
        self._merge_modules = all(
            type(drawer) is svg_drawers.SvgPathSquareDrawer and drawer.size_ratio == 1
            for drawer in (self.module_drawer, self.eye_drawer)
        )
        return super().new_image(**kwargs)

    def drawrect_context(self, row, col, qr):
        if not self._merge_modules:
            super().drawrect_context(row, col, qr)

    def _add_shape_path(self, path):
        self._subpaths.append(path)

    def process(self):
        attrib = {"d": "".join(self._subpaths), **self.QR_PATH_STYLE}
        if self._fill_color is not None:
            attrib["fill"] = self._fill_color
        if self._fill_opacity is not None:
            attrib["fill-opacity"] = self._fill_opacity
        if self._merge_modules:
            attrib["d"] = _outline_path(self.modules, self.border)
            # The outlines cross where modules touch at a corner.
            attrib["fill-rule"] = "evenodd"
            # They are in modules, which keeps the numbers short.
            if self.box_size != 1:
                attrib["transform"] = f"scale({self.units(self.box_size)})"
        # Store the path just in case someone wants to use it again or in some
        # unique way.
        self.path = ET.Element(ET.QName("path"), attrib)
        self._subpaths = []
        self._img.append(self.path)
        super().process()


class SvgFillImage(SvgImage):
    """
    An SvgImage that fills the background to white.
    """

    background = "white"


class SvgPathFillImage(SvgPathImage):
    """
    An SvgPathImage that fills the background to white.
    """

    background = "white"
