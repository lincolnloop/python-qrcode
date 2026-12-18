from __future__ import annotations

import warnings
from typing import TYPE_CHECKING

from PIL import Image, ImageColor

import qrcode.image.base
from qrcode.constants import ERROR_CORRECT_H
from qrcode.image.base import _external_stacklevel
from qrcode.image.styles.colormasks import QRColorMask, SolidFillColorMask
from qrcode.image.styles.moduledrawers.pil import (
    CircleModuleDrawer,
    GappedCircleModuleDrawer,
    GappedSquareModuleDrawer,
    HorizontalBarsDrawer,
    RoundedModuleDrawer,
    SquareModuleDrawer,
    VerticalBarsDrawer,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

    from qrcode.main import QRCode


class StyledPilImage(qrcode.image.base.BaseImageWithDrawer):
    """
    Styled PIL image builder, default format is PNG.

    This differs from the PilImage in that there is a module_drawer, a
    color_mask, and an optional image

    The module_drawer should extend the QRModuleDrawer class and implement the
    drawrect_context(self, box, active, context), and probably also the
    initialize function. This will draw an individual "module" or square on
    the QR code.

    The color_mask will extend the QRColorMask class and will at very least
    implement the get_fg_pixel(image, x, y) function, calculating a color to
    put on the image at the pixel location (x,y) (more advanced functionality
    can be gotten by instead overriding other functions defined in the
    QRColorMask class)

    The Image can be specified either by path or with a Pillow Image, and if it
    is there will be placed in the middle of the QR code. No effort is done to
    ensure that the QR code is still legible after the image has been placed
    there; Q or H level error correction levels are recommended to maintain
    data integrity A resampling filter can be specified (defaulting to
    PIL.Image.Resampling.LANCZOS) for resizing; see PIL.Image.resize() for possible
    options for this parameter.
    The image size can be controlled by `embedded_image_ratio` which is a ratio
    between 0 and 1 that's set in relation to the overall width of the QR code.
    """

    kind = "PNG"

    needs_processing = True
    color_mask: QRColorMask
    default_drawer_class = SquareModuleDrawer
    drawer_aliases: qrcode.image.base.DrawerAliases = {
        "square": (SquareModuleDrawer, {}),
        "gapped-square": (GappedSquareModuleDrawer, {}),
        "circle": (CircleModuleDrawer, {}),
        "gapped-circle": (GappedCircleModuleDrawer, {}),
        "rounded": (RoundedModuleDrawer, {}),
        "vertical-bars": (VerticalBarsDrawer, {}),
        "horizontal-bars": (HorizontalBarsDrawer, {}),
    }
    accepted_options = frozenset(
        {
            "color_mask",
            "fill_color",
            "back_color",
            "embedded_image",
            "embedded_image_path",
            "embedded_image_ratio",
            "embedded_image_resample",
        }
    )

    def __init__(self, *args, **kwargs):
        # Checked here, unlike other unknown arguments, so that subclasses which
        # pass the old names don't silently lose their image.
        misspelled = sorted(name for name in kwargs if name.startswith("embeded_"))
        if misspelled:
            msg = (
                f"{type(self).__name__}: {', '.join(misspelled)} was removed, "
                "use the embedded_ spelling."
            )
            raise TypeError(msg)
        self.color_mask = self._get_color_mask(kwargs)

        embedded_image_path = kwargs.get("embedded_image_path")
        self.embedded_image = kwargs.get("embedded_image")
        self.embedded_image_ratio = kwargs.get("embedded_image_ratio", 0.25)
        self.embedded_image_resample = kwargs.get(
            "embedded_image_resample", Image.Resampling.LANCZOS
        )
        if not self.embedded_image and embedded_image_path:
            self.embedded_image = Image.open(embedded_image_path)

        # the paint_color is the color the module drawer will use to draw upon
        # a canvas During the color mask process, pixels that are paint_color
        # are replaced by a newly-calculated color
        self.paint_color = tuple(0 for i in self.color_mask.back_color)
        if self.color_mask.has_transparency:
            self.paint_color = (*self.color_mask.back_color[:3], 255)
        # Modules must be distinguishable from the background.
        if self.paint_color == tuple(self.color_mask.back_color):
            inverted = (255 - c for c in self.color_mask.back_color[:3])
            self.paint_color = (*inverted, *self.paint_color[3:])

        super().__init__(*args, **kwargs)

    @staticmethod
    def _get_color_mask(kwargs) -> QRColorMask:
        """
        Use ``color_mask``, or build a solid one from ``fill_color`` and
        ``back_color``.
        """
        if "fill_color" not in kwargs and "back_color" not in kwargs:
            return kwargs.get("color_mask", SolidFillColorMask())
        if "color_mask" in kwargs:
            msg = "Pass either color_mask or fill_color and back_color, not both."
            raise ValueError(msg)

        def rgb(color):
            if isinstance(color, int):
                # Read a number the way Pillow (and so PilImage) does.
                return Image.new("RGB", (1, 1), color).getpixel((0, 0))
            if not isinstance(color, str):
                return tuple(color)
            if color.lower() == "transparent":
                return (255, 255, 255, 0)
            return ImageColor.getrgb(color)

        def color(name, default):
            value = kwargs.get(name)
            return rgb(default if value is None else value)

        front = color("fill_color", "black")
        back = color("back_color", "white")
        # A translucent fill needs an image with an alpha channel.
        if len(front) == 4 and len(back) == 3:
            back = (*back, 255)
        return SolidFillColorMask(front_color=front, back_color=back)

    def warnings_for(self, qr: QRCode) -> Iterator[str]:
        if self.embedded_image and qr.error_correction != ERROR_CORRECT_H:
            yield (
                "Low error correction level with an embedded image might lead "
                "to unreadable QR codes. Use ERROR_CORRECT_H for better results."
            )

    def new_image(self, **kwargs):
        mode = (
            "RGBA"
            if (
                self.color_mask.has_transparency
                or (self.embedded_image and "A" in self.embedded_image.getbands())
            )
            else "RGB"
        )
        # This is the background color. Should be white or whiteish
        back_color = self.color_mask.back_color

        return Image.new(mode, (self.pixel_size, self.pixel_size), back_color)

    def init_new_image(self):
        self.color_mask.initialize(self, self._img)
        super().init_new_image()

    def process(self):
        self.color_mask.apply_mask(self._img)
        # Checked here too, for subclasses which override draw_embedded_image().
        if self.embedded_image:
            self.draw_embedded_image()

    def draw_embedded_image(self):
        if not self.embedded_image:
            return
        total_width, _ = self._img.size
        total_width = int(total_width)
        logo_width_ish = int(total_width * self.embedded_image_ratio)
        logo_offset = (
            int((int(total_width / 2) - int(logo_width_ish / 2)) / self.box_size)
            * self.box_size
        )  # round the offset to the nearest module
        logo_width = total_width - logo_offset * 2
        region = self.embedded_image
        width = height = logo_width
        if region.width > region.height:
            height = max(1, round(width * region.height / region.width))
        elif region.height > region.width:
            width = max(1, round(height * region.width / region.height))
        region = region.resize((width, height), self.embedded_image_resample)
        logo_position = ((total_width - width) // 2, (total_width - height) // 2)
        if "A" in region.getbands():
            self._img.alpha_composite(region, logo_position)
        else:
            self._img.paste(region, logo_position)

    def save(self, stream, format=None, **kwargs):
        if format is None:
            format = kwargs.get("kind", self.kind)
        kwargs.pop("kind", None)
        self._img.save(stream, format=format, **kwargs)

    def __getattr__(self, name):
        # Look _img up directly: when it isn't set yet (as on a copy, before
        # its state is restored), getattr(self, "_img") would come back here.
        try:
            img = self.__dict__["_img"]
        except KeyError:
            raise AttributeError(name) from None
        if name == "height":
            warnings.warn(
                f"{type(self).__name__}.height returns pixels from Pillow while "
                f"{type(self).__name__}.width returns QR modules. Use "
                "img.pixel_size, img.size, or img.get_image().height instead.",
                UserWarning,
                stacklevel=_external_stacklevel(),
            )
        return getattr(img, name)
