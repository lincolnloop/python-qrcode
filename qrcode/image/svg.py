from __future__ import annotations

import decimal
import warnings
from decimal import Decimal
from typing import TYPE_CHECKING, Literal, overload

import qrcode.image.base
from qrcode.compat.etree import ET
from qrcode.image.styles.moduledrawers import svg as svg_drawers

if TYPE_CHECKING:
    from qrcode.image.styles.moduledrawers.base import QRModuleDrawer


class SvgFragmentImage(qrcode.image.base.BaseImageWithDrawer):
    """
    SVG image builder

    Creates a QR-code image as a SVG document fragment.
    """

    _SVG_namespace = "http://www.w3.org/2000/svg"
    kind = "SVG"
    allowed_kinds = ("SVG",)
    default_drawer_class: type[QRModuleDrawer] = svg_drawers.SvgSquareDrawer
    accepted_options = frozenset({"attrib"})
    # Stack depth from _drop_color_options() to the caller of make_image().
    _warning_stacklevel = 4

    def __init__(self, *args, **kwargs):
        ET.register_namespace("svg", self._SVG_namespace)
        self._drop_color_options(kwargs)
        # make_image() passes the size in modules positionally, so a width
        # keyword is the SVG attribute.
        self._svg_width = kwargs.pop("width", None) if args else None
        if not isinstance(self._svg_width, (str, ET.QName, type(None))):
            msg = f"{type(self).__name__} got unexpected arguments: width"
            raise TypeError(msg)
        super().__init__(*args, **kwargs)
        # Save the unit size, for example the default box_size of 10 is '1mm'.
        self.unit_size = self.units(self.box_size)

    def _drop_color_options(self, kwargs):
        # Like the argument check, leave subclasses to their own arguments.
        if "accepted_options" not in type(self).__dict__:
            return
        names = sorted({"fill_color", "back_color"} & kwargs.keys())
        if not names:
            return
        for name in names:
            del kwargs[name]
        warnings.warn(
            f"SVG factories ignore {', '.join(names)}, which never changed their "
            "colors. Passing them will be an error in 10.0.",
            DeprecationWarning,
            stacklevel=self._warning_stacklevel,
        )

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

    def save(self, stream, kind=None):
        self.check_kind(kind=kind)
        self._write(stream)

    def to_string(self, **kwargs):
        return ET.tostring(self._img, **kwargs)

    def new_image(self, **kwargs):
        return self._svg(**kwargs)

    def _svg(self, tag="svg", version="1.1", **kwargs):
        dimension = self.units(self.pixel_size, text=False)
        viewBox = kwargs.get("viewBox", f"0 0 {dimension} {dimension}")
        kwargs["viewBox"] = viewBox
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
        return svg

    def _write(self, stream):
        ET.ElementTree(self._img).write(stream, xml_declaration=False)


class SvgImage(SvgFragmentImage):
    """
    Standalone SVG image builder

    Creates a QR-code image as a standalone SVG document.
    """

    accepted_options = frozenset({"attrib"})
    background: str | None = None
    drawer_aliases: qrcode.image.base.DrawerAliases = {
        "circle": (svg_drawers.SvgCircleDrawer, {}),
        "gapped-circle": (svg_drawers.SvgCircleDrawer, {"size_ratio": Decimal("0.8")}),
        "gapped-square": (svg_drawers.SvgSquareDrawer, {"size_ratio": Decimal("0.8")}),
    }

    def _svg(self, tag="svg", **kwargs):
        svg = super()._svg(tag=tag, **kwargs)
        if self.background:
            svg.append(
                ET.Element(
                    "rect",
                    fill=self.background,
                    x="0",
                    y="0",
                    width="100%",
                    height="100%",
                )
            )
        return svg

    def _write(self, stream):
        ET.ElementTree(self._img).write(stream, encoding="UTF-8", xml_declaration=True)


class SvgPathImage(SvgImage):
    """
    SVG image builder with one single <path> element (removes white spaces
    between individual QR points).
    """

    accepted_options = frozenset({"attrib"})
    QR_PATH_STYLE = {
        "fill": "#000000",
        "fill-opacity": "1",
        "fill-rule": "nonzero",
        "stroke": "none",
    }

    needs_processing = True
    # This class has its own __init__, one frame more.
    _warning_stacklevel = 5
    path: ET.Element | None = None
    default_drawer_class: type[QRModuleDrawer] = svg_drawers.SvgPathSquareDrawer
    drawer_aliases = {
        "circle": (svg_drawers.SvgPathCircleDrawer, {}),
        "gapped-circle": (
            svg_drawers.SvgPathCircleDrawer,
            {"size_ratio": Decimal("0.8")},
        ),
        "gapped-square": (
            svg_drawers.SvgPathSquareDrawer,
            {"size_ratio": Decimal("0.8")},
        ),
    }

    def __init__(self, *args, **kwargs):
        self._subpaths: list[str] = []
        super().__init__(*args, **kwargs)

    def _svg(self, viewBox=None, **kwargs):
        if viewBox is None:
            dimension = self.units(self.pixel_size, text=False)
            viewBox = f"0 0 {dimension} {dimension}"
        return super()._svg(viewBox=viewBox, **kwargs)

    def process(self):
        # Store the path just in case someone wants to use it again or in some
        # unique way.
        self.path = ET.Element(
            ET.QName("path"),
            d="".join(self._subpaths),
            **self.QR_PATH_STYLE,
        )
        self._subpaths = []
        self._img.append(self.path)


class SvgFillImage(SvgImage):
    """
    An SvgImage that fills the background to white.
    """

    background = "white"
    accepted_options = frozenset({"attrib"})


class SvgPathFillImage(SvgPathImage):
    """
    An SvgPathImage that fills the background to white.
    """

    background = "white"
    accepted_options = frozenset({"attrib"})
