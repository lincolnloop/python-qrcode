from __future__ import annotations

import decimal
import math
import re
import uuid
import warnings
import xml.etree.ElementTree as ET
from decimal import Decimal
from itertools import compress
from typing import TYPE_CHECKING, Literal, overload

import qrcode.image.base
from qrcode.image.base import _external_stacklevel, _format_or_kind
from qrcode.image.styles.colormasks import ImageColorMask, _Gradient, _mask_colors
from qrcode.image.styles.embedded import logo_box, logo_warnings, validate_ratio
from qrcode.image.styles.eyes import EyeDrawer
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

    ``xml.etree`` writes a name as it is given, so markup in a name would be
    markup in the image.
    """
    text = name.text if isinstance(name, ET.QName) else name
    # A qualified name is "{namespace}name", and the namespace gets escaped.
    local = text.rpartition("}")[2] if str(text).startswith("{") else text
    if not isinstance(local, str) or not _XML_NAME.fullmatch(local):
        raise ValueError(f"Invalid {kind} name {text!r}")


try:
    from xml.etree.ElementTree import (
        _escape_attrib,
        _escape_cdata,
        _get_writer,
    )
except ImportError:  # pragma: no cover (only if a Python renames them)
    _get_writer = None


class _NotPlainError(Exception):
    pass


def _plain_markup(root) -> str | None:
    """
    The markup of a tree as ``xml.etree`` writes it, or ``None`` if it has more
    than plain elements: string tags and attributes without a namespace, and
    string text. That is all an image has unless it was changed, so it can be
    written without ``xml.etree`` working out the namespaces and writing each
    piece through a text wrapper, which takes most of the time for a square
    for each module.
    """
    if _get_writer is None:
        return None
    parts: list[str] = []
    add = parts.append
    # Most attribute values (each row and column) appear many times.
    escaped: dict[str, str] = {}

    def attribute(value):
        if type(value) is not str:
            raise _NotPlainError
        text = escaped.get(value)
        if text is None:
            text = escaped[value] = _escape_attrib(value)
        return text

    def element(elem):
        tag = elem.tag
        if type(tag) is not str or tag[:1] == "{":
            raise _NotPlainError
        add("<" + tag)
        for name, value in elem.items():
            if type(name) is not str or name[:1] == "{":
                raise _NotPlainError
            add(f' {name}="{attribute(value)}"')
        text = elem.text
        if text is not None and type(text) is not str:
            raise _NotPlainError
        if text or len(elem):
            add(">")
            if text:
                add(_escape_cdata(text))
            for child in elem:
                element(child)
            add(f"</{tag}>")
        else:
            add(" />")
        tail = elem.tail
        if tail is not None and type(tail) is not str:
            raise _NotPlainError
        if tail:
            add(_escape_cdata(tail))

    try:
        element(root)
    except _NotPlainError:
        return None
    return "".join(parts)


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


# A CSS color with an alpha value: "#rgba", "#rrggbbaa", the fourth of four
# comma separated values, or the value after a slash.
_CSS_ALPHA = re.compile(
    r"#(?:[0-9a-f]{3}([0-9a-f])|[0-9a-f]{6}([0-9a-f]{2}))"
    r"|[a-z]+\((?:[^,/]+,){3}([^,/]+)\)|[a-z]+\([^,/]+/([^,/]+)\)"
)


def _is_opaque(color: str) -> bool:
    """Whether a CSS color is opaque, as far as its text tells."""
    color = color.strip().lower()
    if color == "none":
        return False
    match = _CSS_ALPHA.fullmatch(color)
    if not match:
        return True
    if digits := match[1] or match[2]:
        return not digits.strip("f")
    alpha = (match[3] or match[4]).strip()
    try:
        value = float(alpha.removesuffix("%"))
    except ValueError:
        return True
    return value >= (100 if alpha.endswith("%") else 1)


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
    _eye_fill: str | None = None
    default_drawer_class: type[QRModuleDrawer] = svg_drawers.SvgSquareDrawer
    drawer_aliases: qrcode.image.base.DrawerAliases = svg_drawers.body_aliases(
        svg_drawers.SvgSquareDrawer, svg_drawers.SvgCircleDrawer
    )
    accepted_options = frozenset(
        {
            "attrib",
            "fill_color",
            "back_color",
            "eye_color",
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
        # Save the unit size, for example the default box_size of 10 is '10'.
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
        # An image uses the same few values over and over, one for each row
        # or column of modules, so keep the text of each.
        cache = self.__dict__.setdefault("_units_text", {})
        key = units
        try:
            return cache[key]
        except KeyError:
            pass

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

        cache[key] = text_units = str(units)
        return text_units

    def save(self, stream, format=None, *, kind=None):
        format = _format_or_kind(format, kind)
        if format is None:
            self.check_path_kind(stream)
        self.check_kind(format)
        self._write(stream)

    def __str__(self) -> str:
        """The SVG markup as text, without an XML declaration."""
        markup = _plain_markup(self._img)
        if markup is None:
            return ET.tostring(self._img, encoding="unicode")
        return markup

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
        eye_color=None,
        embedded_image=None,
        embedded_image_path=None,
        embedded_image_ratio=0.25,
        **kwargs,
    ):
        validate_ratio(embedded_image_ratio)
        if eye_color is not None:
            color, opacity = _format_svg_color(eye_color)
            if color is None or opacity is not None or not _is_opaque(color):
                raise ValueError(f"eye_color must be opaque (was {eye_color!r})")
            self._eye_fill = color
            # The shapes of the eyes, kept apart to be given their own fill.
            self._eye_elements: list[ET.Element] = []
            self._eye_subpaths: list[str] = []
            self.needs_processing = True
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
            size = self._modules_size[0] if self._merge_modules else self.pixel_size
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

    def drawrect_context(self, row, col, qr):
        if self._eye_fill is None or not self.is_eye(row, col):
            super().drawrect_context(row, col, qr)
            return
        # A drawer adds elements or parts of a path, so move whichever are new.
        subpaths = getattr(self, "_subpaths", [])
        elements, paths = len(self._img), len(subpaths)
        super().drawrect_context(row, col, qr)
        self._take_eye_elements(elements)
        self._eye_subpaths += subpaths[paths:]
        del subpaths[paths:]

    def _take_eye_elements(self, start):
        self._eye_elements += self._img[start:]
        del self._img[start:]

    def _add_eyes(self):
        if self._eye_fill is None or not self._eye_elements:
            return
        group = ET.SubElement(
            self._img, "g", {"fill": self._eye_fill, "fill-opacity": "1"}
        )
        group.extend(self._eye_elements)
        self._eye_elements = []

    def process(self):
        self._add_eyes()
        if self._logo is not None:
            from qrcode.image._svg_images import add_image  # noqa: PLC0415

            offset, size = logo_box(
                self.pixel_size, self.box_size, self.embedded_image_ratio
            )
            add_image(self._img, self._logo, size, offset)

    def _svg(self, tag="svg", version="1.1", **kwargs):
        dimension = self.units(self.pixel_size, text=False)
        height = self.units(self.pixel_height, text=False)
        viewBox = kwargs.get("viewBox", f"0 0 {dimension} {height}")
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

    def _draw_all_modules(self) -> bool:
        # A square for each dark module, as the square drawer adds them, but
        # with the text of each row and column worked out once.
        drawers = (self.module_drawer, self.eye_drawer, self.alignment_drawer)
        if (
            type(self).drawrect_context is not SvgFragmentImage.drawrect_context
            or type(self).pixel_box is not SvgFragmentImage.pixel_box
            or type(self.module_drawer) is not svg_drawers.SvgSquareDrawer
            or any(
                type(d) not in (svg_drawers.SvgSquareDrawer, EyeDrawer)
                for d in drawers[1:]
            )
        ):
            return False
        width = len(self.modules[0])

        def starts(drawer, count):
            return [
                self.units((i + self.border) * self.box_size + drawer.box_delta)
                for i in range(count)
            ]

        tables = [
            None
            if type(d) is EyeDrawer or (i == 1 and self._eye_fill is not None)
            else (starts(d, width), starts(d, len(self.modules)), d.unit_size, d.tag)
            for i, d in enumerate(drawers)
        ]
        # The drawers draw the same square if they are the same size.
        same = tables[0] == tables[1] == tables[2]
        add = ET.SubElement
        root = self._img
        for row, modules in enumerate(self.modules):
            for col in compress(range(width), modules):
                if same:
                    kind = 0
                elif self.is_eye(row, col):
                    kind = 1
                else:
                    kind = 2 if self.is_alignment(row, col) else 0
                table = tables[kind]
                if table is None:
                    # Let the drawer handle whole patterns and separately
                    # colored eyes, keeping their place in the drawing order.
                    start = len(root)
                    drawers[kind].drawrect(self.pixel_box(row, col), True)
                    if kind == 1 and self._eye_fill is not None:
                        self._take_eye_elements(start)
                    continue
                xs, ys, size, tag = table
                add(
                    root,
                    tag,
                    {"x": xs[col], "y": ys[row], "width": size, "height": size},
                )
        return True

    def draw_eye(self, x, y, contours):
        scale = self.box_size
        if self._merge_modules:
            # Alongside the merged squares, which are in modules.
            x, y, scale = x / scale, y / scale, 1

        def point(pair):
            px, py = pair
            return f"{x + px * scale:.10g},{y + py * scale:.10g}"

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
        self._write_tree(stream, "us-ascii", declaration=False)

    def _write_tree(self, stream, encoding: str, declaration: bool) -> None:
        if not hasattr(stream, "write"):
            # ElementTree opens a path as text, with other line endings on Windows.
            with open(stream, "wb") as f:  # noqa: PTH123 (Path rejects bytes PathLike)
                self._write_tree(f, encoding, declaration)
            return
        markup = _plain_markup(self._img)
        if markup is None:
            ET.ElementTree(self._img).write(
                stream, encoding=encoding, xml_declaration=declaration
            )
            return
        with _get_writer(stream, encoding) as (write, declared_encoding):
            if declaration:
                write(f"<?xml version='1.0' encoding='{declared_encoding}'?>\n")
            write(markup)


class SvgImage(SvgFragmentImage):
    """
    Standalone SVG image builder

    Creates a QR-code image as a standalone SVG document.
    """

    def _write(self, stream):
        self._write_tree(stream, "UTF-8", declaration=True)


def _outline_path(modules, border: int) -> str:
    """
    Return the path data for the dark modules, in units of one module.

    Rather than a square for each module, this draws the outlines of the dark
    areas (and of the holes in them), which takes the fewest lines.

    The non-zero and the even-odd fill rules draw the same picture, so the path
    data can be reused elsewhere. For that, each dark area is drawn either
    clockwise or anticlockwise, with its holes the other way round.

    Where two dark modules touch only at a corner, four lines meet. If the two
    are drawn opposite ways round the lines can run straight on, crossing each
    other, which is shorter. Otherwise the outline has to turn there. The ways
    round are chosen so that few of them do.
    """
    stride = len(modules[0]) + 1
    size = stride + 1
    # Each row as a number with a byte for each module (one if it is dark),
    # with a light module either side and a light row above and below.
    rows = [
        0,
        *(int.from_bytes(bytes([0, *map(bool, row), 0])) for row in modules),
        0,
    ]

    # Sets of runs of dark modules, as trees: the parent of each run, and
    # whether it is drawn the other way round to its parent. Zero isn't a run.
    parents = [0]
    opposite = [0]
    sizes = [1]

    def add() -> int:
        parents.append(len(parents))
        opposite.append(0)
        sizes.append(1)
        return len(parents) - 1

    def find(item: int) -> tuple[int, int]:
        """The root of a set, and whether the item is opposite to it."""
        flip = 0
        while parents[item] != item:
            flip ^= opposite[item]
            item = parents[item]
        return item, flip

    def link(a: int, b: int, differ: int) -> int | None:
        """
        Join two sets, so that these items are opposite if ``differ``. If they
        already share one, only return whether they are.
        """
        a, flip_a = find(a)
        b, flip_b = find(b)
        if a == b:
            return flip_a ^ flip_b
        if sizes[a] < sizes[b]:
            a, b = b, a
        parents[b] = a
        opposite[b] = flip_a ^ flip_b ^ differ
        sizes[a] += sizes[b]
        return None

    # Number the runs, linking those which share a side.
    across_row = range(stride)
    above = [0] * size
    runs = [above]
    marks = []
    touches = []
    for y in range(len(rows) - 1):
        upper, lower = rows[y], rows[y + 1]
        here = [0] * size
        ends = compress(across_row, (lower ^ (lower >> 8)).to_bytes(size)[1:])
        for start, end in zip(ends, ends, strict=True):
            here[start + 1 : end + 1] = [add()] * (end - start)
        both = upper & lower
        for x in compress(across_row, (both & ~(both >> 8)).to_bytes(size)[1:]):
            link(above[x + 1], here[x + 1], 0)
        # Lines along the grid between these rows change at a corner, where one
        # or three of the four modules around it are dark, and where two dark
        # ones touch.
        lines = upper ^ lower
        before = lines >> 8
        touch = lines & before & (upper ^ (upper >> 8))
        marks.append((lines ^ before | touch).to_bytes(size)[1:])
        for x in compress(across_row, touch.to_bytes(size)[1:]):
            pair = (above[x], here[x + 1]) if above[x] else (above[x + 1], here[x])
            touches.append((y * stride + x, *pair))
        runs.append(here)
        above = here

    # Whether the outline turns, for each corner where two dark modules touch.
    turns = {corner: link(a, b, 1) == 0 for corner, a, b in touches}

    # The corners in reading order, with two for each touch where the outline
    # turns. Along each line of the grid, they are the ends of one line of the
    # path after another.
    corners: list[int] = []
    columns: list[list[int]] = [[] for _ in across_row]
    doubled = []
    for y, mark in enumerate(marks):
        for x in compress(across_row, mark):
            corner = y * stride + x
            turn = turns.get(corner)
            if turn is False:
                continue
            for _ in range(2 if turn else 1):
                columns[x].append(len(corners))
                corners.append(corner)
            if turn:
                doubled.append(len(corners) - 2)
    flat = range(len(corners))
    across = [0] * len(corners)
    down = [0] * len(corners)
    for other, line in ((across, flat), *((down, column) for column in columns)):
        for a, b in zip(line[::2], line[1::2], strict=True):
            other[a] = b
            other[b] = a

    # Two outlines which turn at the same corner can be drawn as one there.
    outlines = [0] * len(corners)
    for start in flat if doubled else ():
        if not outlines[start]:
            outline = add()
            at = start
            while not outlines[at]:
                end = across[at]
                outlines[at] = outlines[end] = outline
                at = down[end]
    for a in doubled:
        b = a + 1
        if link(outlines[a], outlines[b], 0) is None:
            to_a, to_b = down[a], down[b]
            down[a], down[b] = to_b, to_a
            down[to_a], down[to_b] = b, a

    path = []
    # Start each outline relative to the start of the last, where "z" ends.
    last_x = last_y = -border
    drawn = bytearray(len(corners))
    for start in flat:
        if drawn[start]:
            continue
        # The top left corner of an outline, so there is a line to its right.
        corner = corners[start]
        y, x = divmod(corner, stride)
        path.append(f"m{x - last_x} {y - last_y}")
        last_x, last_y = x, y
        below = runs[y + 1][x + 1]
        _, flip = find(below or runs[y][x + 1])
        # Clockwise around a dark area, unless it is flipped or this is a hole.
        clockwise = bool(below) != bool(flip)
        first, second = (across, down) if clockwise else (down, across)
        at = start
        while True:
            middle = first[at]
            end = second[middle]
            drawn[at] = drawn[middle] = 1
            one = corners[middle] - corners[at]
            two = corners[end] - corners[middle]
            if clockwise:
                path.append(f"h{one}")
                line = f"v{two // stride}"
            else:
                path.append(f"v{one // stride}")
                line = f"h{two}"
            if end == start:
                # "z" draws the last line.
                path.append("z")
                break
            path.append(line)
            at = end
    # The first move is from the corner of the image, so it is absolute.
    return "".join(path).replace("m", "M", 1)


class SvgPathImage(SvgImage):
    """
    SVG image builder with one single <path> element (removes white spaces
    between individual QR points).

    Square modules are merged into the outlines of the dark areas, which makes
    a much smaller file, also with named eyes and alignment patterns, which are
    a shape each. Other module drawers add a shape for each module, and
    so does a subclass which overrides ``drawrect_context()`` or ``pixel_box()``.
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
        # Whole squares can be merged, which process() does from the matrix,
        # unless a subclass overrides how they are drawn or placed. Named eyes
        # and alignment patterns are added to them as shapes of their own.
        cls = type(self)
        self._merge_modules = (
            cls.drawrect_context is SvgPathImage.drawrect_context
            and cls.pixel_box is SvgPathImage.pixel_box
            and self._is_whole_square(self.module_drawer)
            and all(
                self._is_whole_square(drawer)
                or (
                    type(drawer) is EyeDrawer
                    and cls.draw_eye is SvgPathImage.draw_eye
                    and cls._add_shape_path is SvgPathImage._add_shape_path
                )
                for drawer in (self.eye_drawer, self.alignment_drawer)
            )
        )
        return super().new_image(**kwargs)

    @staticmethod
    def _is_whole_square(drawer) -> bool:
        return (
            type(drawer) is svg_drawers.SvgPathSquareDrawer and drawer.size_ratio == 1
        )

    def _draw_all_modules(self) -> bool:
        # process() draws merged squares from the matrix.
        return self._merge_modules

    def _add_shape_path(self, path):
        self._subpaths.append(path)

    def process(self):
        attrib = {"d": "".join(self._subpaths), **self.QR_PATH_STYLE}
        if self._fill_color is not None:
            attrib["fill"] = self._fill_color
        if self._fill_opacity is not None:
            attrib["fill-opacity"] = self._fill_opacity
        eyes = "".join(self._eye_subpaths) if self._eye_fill is not None else ""
        if self._merge_modules:
            attrib["d"], eyes = self._merged_paths()
            # Both fill rules draw the outlines the same.
            attrib["fill-rule"] = "evenodd"
            # They are in modules, which keeps the numbers short.
            if self.box_size != 1:
                attrib["transform"] = f"scale({self.units(self.box_size)})"
        # Store the path just in case someone wants to use it again or in some
        # unique way.
        self.path = ET.Element(ET.QName("path"), attrib)
        self._subpaths = []
        self._img.append(self.path)
        if eyes:
            eye_attrib = {
                **self.path.attrib,
                "d": eyes,
                "fill": self._eye_fill,
                "fill-opacity": "1",
            }
            self._img.append(ET.Element(ET.QName("path"), eye_attrib))
        super().process()

    def _merged_paths(self) -> tuple[str, str]:
        """
        The outlines of the squares with any named patterns as shapes, and the
        same for the eyes if they have a colour of their own.
        """
        modules, eyes = self.modules, ""
        if type(self.eye_drawer) is EyeDrawer:
            _, modules = self._split(modules, self.eye_positions, 7)
            eyes = self._pattern_shapes(self.eye_drawer, self.eye_positions)
        elif self._eye_fill is not None:
            eye_modules, modules = self._split(modules, self.eye_positions, 7)
            eyes = _outline_path(eye_modules, self.border)
        shapes = ""
        if type(self.alignment_drawer) is EyeDrawer:
            _, modules = self._split(modules, self.alignment_positions, 5)
            shapes = self._pattern_shapes(
                self.alignment_drawer, self.alignment_positions
            )
        body = _outline_path(modules, self.border) + shapes
        return (body + eyes, "") if self._eye_fill is None else (body, eyes)

    def _pattern_shapes(self, drawer, positions) -> str:
        self._subpaths = []
        for row, col in positions:
            drawer.drawrect(self.pixel_box(row, col), True)
        return "".join(self._subpaths)

    @staticmethod
    def _split(modules, positions, size):
        """The dark modules in the patterns at these places, and the others."""
        patterns = [[False] * len(row) for row in modules]
        rest = [list(row) for row in modules]
        for top, left in positions:
            for row in range(top, top + size):
                patterns[row][left : left + size] = rest[row][left : left + size]
                rest[row][left : left + size] = [False] * size
        return patterns, rest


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
