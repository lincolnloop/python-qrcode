from __future__ import annotations

import os
import warnings
from typing import TYPE_CHECKING

from PIL import Image, ImageChops, ImageColor, ImageDraw

import qrcode.image.base
from qrcode.image.base import (
    _SUFFIX_KINDS,
    _external_stacklevel,
    _format_or_kind,
    path_suffix,
)
from qrcode.image.styles.body import SOFT_RADIUS
from qrcode.image.styles.colormasks import (
    QRColorMask,
    SolidFillColorMask,
    _strips,
)
from qrcode.image.styles.embedded import (
    eight_bit,
    logo_box,
    logo_warnings,
    upright,
    validate_ratio,
)
from qrcode.image.styles.eyes import EyeDrawer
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


# Each dark module (a byte of 1) opaque in a mask, and each light one clear.
_DARK_MASK = bytes.maketrans(b"\x01", b"\xff")
# The methods which choose how and where each module of a styled code is drawn.
_HOOKS = ("drawrect_context", "pixel_box", "_drawer_for", "is_eye", "is_alignment")
# The drawers which _draw_tiles() knows to paint the same tile for each module
# with the same neighbours. A subclass may not.
_TILE_DRAWERS = (
    GappedSquareModuleDrawer,
    CircleModuleDrawer,
    GappedCircleModuleDrawer,
    RoundedModuleDrawer,
    VerticalBarsDrawer,
    HorizontalBarsDrawer,
)
# The options for saving a PNG which don't depend on the mode of the image.
_PNG_SIZE_OPTIONS = {"compress_level", "compress_type", "dpi", "optimize"}
# The most colours in an image which is saved with a palette. It's enough for the
# shades of smooth modules and eyes in two colours. Gradients have more, and are
# often larger than they are as RGB, as Pillow doesn't filter a palette's rows.
# _with_palette() needs it to be 30 or less.
_PALETTE_COLORS = 30
# The fewest pixels in a colour image for which _draw_all_modules() scales up
# a pixel for each module rather than drawing them one by one.
_RESCALE_PIXELS = 1 << 18
# The mode in which to save a plain black and white code in the formats which
# Pillow can't write its 1-bit images in.
_BILEVEL_MODES = {
    "DDS": "L",
    "EPS": "L",
    "JPEG2000": "L",
    "QOI": "RGB",
    "SGI": "L",
}


def _with_palette(img, colors):
    """The same picture with a palette of its colours, if they are few enough."""
    # Number the colours by one channel at a time, until each has its own.
    numbers = dict.fromkeys(colors, 0)
    steps = []
    bands = [sorted(set(levels)) for levels in zip(*colors, strict=True)]
    for band in sorted(range(len(bands)), key=lambda i: -len(bands[i])):
        ranks = {level: rank for rank, level in enumerate(bands[band])}
        groups = {}
        for color, number in numbers.items():
            groups.setdefault(number, set()).add(ranks[color[band]])
        # An offset for each number so far, which added to the rank of a level
        # is different for every pair of them. There is always one: with n
        # colours, those placed rule out at most n * n / 4 offsets for the next
        # group, and the ranks are below n.
        offsets = {}
        order = {}
        for number in sorted(groups, key=lambda number: -len(groups[number])):
            offset = 0
            while any(offset + rank in order for rank in groups[number]):
                offset += 1
            offsets[number] = offset
            for rank in groups[number]:
                order[offset + rank] = len(order)
        numbers = {
            color: order[offsets[number] + ranks[color[band]]]
            for color, number in numbers.items()
        }
        steps.append((band, _table(offsets), _table(ranks), _table(order)))
        if len(order) == len(colors):
            break

    indexed = Image.new("L", img.size)
    for box in _strips(img.size):
        strip = img.crop(box)
        index = None
        for band, offsets, ranks, order in steps:
            rank = strip.getchannel(band).point(ranks)
            if index is not None:
                rank = ImageChops.add(index.point(offsets), rank)
            index = rank.point(order)
        indexed.paste(index, box)

    palette = sorted(numbers, key=numbers.get)
    indexed.putpalette(bytes(level for color in palette for level in color[:3]))
    if img.mode == "RGBA" and any(color[3] < 255 for color in palette):
        indexed.info["transparency"] = bytes(color[3] for color in palette)
    return indexed


def _table(values: dict[int, int]) -> list[int]:
    """What to make of each level of a channel, for ``Image.point()``."""
    return [values.get(level, 0) for level in range(256)]


def save_format(image, stream, format=None, kind=None) -> str:
    """
    The Pillow format for saving ``image`` to ``stream``: ``format`` (or the
    deprecated ``kind``) if given, else the one Pillow gives the suffix of a
    path, else the image's ``kind`` (PNG). Raises ``ValueError`` for a suffix
    which names a format Pillow can't write, such as ``.svg`` or ``.psd``.
    """
    format = _format_or_kind(format, kind)
    if format is not None:
        return format
    suffix = path_suffix(stream)
    if suffix:
        pil_format = Image.registered_extensions().get(suffix)
        # Pillow can only read some formats, such as PSD.
        if pil_format in Image.SAVE:
            return pil_format
        kind_name = pil_format or _SUFFIX_KINDS.get(suffix)
        if kind_name:
            hint = (
                'Use image_factory="text"'
                if kind_name == "TEXT"
                else "Use an SVG image factory"
                if kind_name == "SVG"
                else "Use another image factory"
            )
            raise ValueError(
                f"Cannot save as {kind_name} to "
                f"{os.fsdecode(stream)!r}: {type(image).__name__} writes images "
                f"with Pillow, which doesn't write that format. {hint}, or "
                "pass format= to save under that name anyway."
            )
    return image.kind


class PilImage(qrcode.image.base.BaseImageWithDrawer):
    """Pillow output with optional body shapes, custom eyes, masks and logos.

    Plain squares draw directly onto the final image. Styled images use
    module drawers and a colour mask before compositing any embedded image.
    """

    kind = "PNG"
    needs_context = False
    needs_processing = False
    max_pixels = qrcode.image.base.MAX_IMAGE_PIXELS
    color_mask: QRColorMask
    eye_color: tuple[int, ...] | None = None
    default_drawer_class = SquareModuleDrawer
    drawer_aliases: qrcode.image.base.DrawerAliases = {
        "square": (SquareModuleDrawer, {}),
        "gapped-square": (GappedSquareModuleDrawer, {}),
        "circle": (CircleModuleDrawer, {}),
        "gapped-circle": (GappedCircleModuleDrawer, {}),
        "rounded": (RoundedModuleDrawer, {}),
        "soft": (RoundedModuleDrawer, {"radius_ratio": SOFT_RADIUS}),
        "vertical-bars": (VerticalBarsDrawer, {}),
        "horizontal-bars": (HorizontalBarsDrawer, {}),
    }
    accepted_options = frozenset(
        {
            "color_mask",
            "fill_color",
            "back_color",
            "eye_color",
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

        embedded_image_path = kwargs.get("embedded_image_path")
        self.embedded_image = kwargs.get("embedded_image")
        self.embedded_image_ratio = kwargs.get("embedded_image_ratio", 0.25)
        validate_ratio(self.embedded_image_ratio)
        self.embedded_image_resample = kwargs.get(
            "embedded_image_resample", Image.Resampling.LANCZOS
        )
        if not self.embedded_image and embedded_image_path:
            self.embedded_image = upright(Image.open(embedded_image_path))

        super().__init__(*args, **kwargs)

    @staticmethod
    def _get_color_mask(kwargs) -> QRColorMask:
        """
        Use ``color_mask``, or build a solid one from ``fill_color`` and
        ``back_color``.
        """
        color_mask = kwargs.get("color_mask")
        if color_mask is not None:
            if (
                kwargs.get("fill_color") is not None
                or kwargs.get("back_color") is not None
            ):
                msg = "Pass either color_mask or fill_color and back_color, not both."
                raise ValueError(msg)
            return color_mask
        return PilImage._solid_colors(kwargs)

    @staticmethod
    def _rgb(color) -> tuple[int, ...]:
        if isinstance(color, int):
            # Read a number the way Pillow (and so PilImage) does.
            return Image.new("RGB", (1, 1), color).getpixel((0, 0))
        if not isinstance(color, str):
            return tuple(color)
        if color.lower() == "transparent":
            return (255, 255, 255, 0)
        return ImageColor.getrgb(color)

    @staticmethod
    def _solid_colors(kwargs) -> SolidFillColorMask:
        if "fill_color" not in kwargs and "back_color" not in kwargs:
            return SolidFillColorMask()

        def color(name, default):
            value = kwargs.get(name)
            return PilImage._rgb(default if value is None else value)

        front = color("fill_color", "black")
        back = color("back_color", "white")
        return SolidFillColorMask(front_color=front, back_color=back)

    def warnings_for(self, qr: QRCode) -> Iterator[str]:
        if self.embedded_image:
            yield from logo_warnings(qr)

    def new_image(self, **kwargs):
        eye_color = kwargs.get("eye_color")
        if eye_color is not None:
            self.eye_color = self._rgb(eye_color)
            if len(self.eye_color) == 4 and self.eye_color[3] != 255:
                raise ValueError(f"eye_color must be opaque (was {eye_color!r})")

        if (
            not self.needs_context
            # A subclass which draws each module itself has the same image and
            # colours to draw with whatever the style, as with StyledPilImage.
            and type(self).drawrect_context is PilImage.drawrect_context
            and type(self.module_drawer) is SquareModuleDrawer
            and type(self.eye_drawer) is SquareModuleDrawer
            and type(self.alignment_drawer) is SquareModuleDrawer
            and kwargs.get("color_mask") is None
            and self.embedded_image is None
            and self.eye_color is None
        ):
            return self._plain_image(**kwargs)

        self.needs_context = self.needs_processing = True
        self.color_mask = self._get_color_mask(kwargs)
        # Draw in a temporary colour that the mask can replace after antialiasing.
        self.paint_color = tuple(0 for i in self.color_mask.back_color)
        if self.color_mask.has_transparency:
            self.paint_color = (*self.color_mask.back_color[:3], 255)
        # Modules must be distinguishable from the background.
        if self.paint_color == tuple(self.color_mask.back_color):
            inverted = (255 - c for c in self.color_mask.back_color[:3])
            self.paint_color = (*inverted, *self.paint_color[3:])

        # A logo is blended with the background, so its own transparency doesn't
        # need an alpha channel here (which a JPEG couldn't store).
        mode = "RGBA" if self.color_mask.has_transparency else "RGB"
        back_color = self.color_mask.back_color

        return Image.new(mode, (self.pixel_size, self.pixel_height), back_color)

    def _plain_image(self, **kwargs):
        front = kwargs.get("fill_color")
        back = kwargs.get("back_color")
        if (
            front is None or (isinstance(front, str) and front.lower() == "black")
        ) and (back is None or (isinstance(back, str) and back.lower() == "white")):
            mode = "1"
            fill_color = 0
            back_color = 255
        else:
            colors = self._solid_colors(kwargs)
            mode = "RGBA" if colors.has_transparency else "RGB"
            fill_color = colors.front_color
            # Preserve the original transparent black background for plain PIL.
            back_color = (
                None
                if isinstance(back, str) and back.lower() == "transparent"
                else colors.back_color
            )

        img = Image.new(mode, (self.pixel_size, self.pixel_height), back_color)
        self.fill_color = fill_color
        self._idr = ImageDraw.Draw(img)
        return img

    def drawrect(self, row, col):
        box = self.pixel_box(row, col)
        self._idr.rectangle(box, fill=self.fill_color)

    def _draw_all_modules(self) -> bool:
        # A pixel for each module, scaled up, is the same as a square for each
        # dark one, unless a subclass draws its own or places them elsewhere.
        if self.needs_context and self._draw_tiles():
            return True
        cls = type(self)
        if (
            cls.drawrect is not PilImage.drawrect
            or cls.pixel_box is not PilImage.pixel_box
        ):
            return False
        if self.needs_context:
            return self._draw_square_body()
        untouched = (
            cls.__init__ is PilImage.__init__
            and cls.new_image is PilImage.new_image
            and cls.init_new_image is PilImage.init_new_image
        )
        if self._img.mode != "1" and (
            # Painting colour through a mask the size of the image is slower
            # than drawing the squares, and a second image in colour only pays
            # for itself in a large one.
            not untouched or self.pixel_size * self.pixel_height < _RESCALE_PIXELS
        ):
            return False
        width = len(self.modules[0])
        height = len(self.modules)
        dark = b"".join(map(bytes, self.modules)).translate(_DARK_MASK)
        mask = Image.frombytes("L", (width, height), dark)
        if untouched:
            # Nothing else has drawn on the background yet, so colour a pixel
            # for each module and scale the whole image up.
            mode, size = self._img.mode, self._img.size
            small = Image.new(mode, self._modules_size, self._img.getpixel((0, 0)))
            small.paste(self.fill_color, (self.border, self.border), mask)
            # Let go of the blank image first, so as not to hold two large ones.
            del self._img, self._idr
            if self.box_size != 1:
                small = small.resize(size, Image.Resampling.NEAREST)
            self._img = small
            self._idr = ImageDraw.Draw(small)
            return True
        if self.box_size != 1:
            mask = mask.resize(
                (width * self.box_size, height * self.box_size),
                Image.Resampling.NEAREST,
            )
        offset = self.border * self.box_size
        self._img.paste(self.fill_color, (offset, offset), mask)
        return True

    def _draw_square_body(self) -> bool:
        """
        Paint the squares of a styled image through one mask, then draw the
        patterns which aren't squares over the gaps left for them.
        """
        patterns = (
            (self.eye_drawer, self.eye_positions, 7),
            (self.alignment_drawer, self.alignment_positions, 5),
        )
        if (
            type(self).drawrect_context is not PilImage.drawrect_context
            or type(self.module_drawer) is not SquareModuleDrawer
            or any(type(d) not in (SquareModuleDrawer, EyeDrawer) for d, *_ in patterns)
        ):
            return False

        rows = [bytearray(map(bool, row)) for row in self.modules]
        whole = [pattern for pattern in patterns if type(pattern[0]) is EyeDrawer]
        for _, positions, size in whole:
            for top, left in positions:
                for row in rows[top : top + size]:
                    row[left : left + size] = bytes(size)

        size = (len(rows[0]), len(rows))
        mask = Image.frombytes("L", size, b"".join(rows).translate(_DARK_MASK))
        if self.box_size != 1:
            mask = mask.resize(
                (size[0] * self.box_size, size[1] * self.box_size),
                Image.Resampling.NEAREST,
            )
        offset = self.border * self.box_size
        self._img.paste(self.paint_color, (offset, offset), mask)
        for drawer, positions, _ in whole:
            for top, left in positions:
                drawer.drawrect(self.pixel_box(top, left), True)
        return True

    def init_new_image(self):
        if not self.needs_context:
            return
        self.color_mask.initialize(self, self._img)
        super().init_new_image()

    def _draw_tiles(self) -> bool:
        """
        Build each row of a styled body from the drawers' tiles, and paste it in
        one go, rather than pasting a tile for each module.
        """
        cls = type(self)
        drawers = (self.module_drawer, self.eye_drawer, self.alignment_drawer)
        if (
            any(getattr(cls, hook) is not getattr(PilImage, hook) for hook in _HOOKS)
            or type(self.module_drawer) not in _TILE_DRAWERS
            or any(
                type(drawer) not in (*_TILE_DRAWERS, SquareModuleDrawer, EyeDrawer)
                for drawer in drawers
            )
        ):
            return False

        box = self.box_size
        width = len(self.modules[0])
        # Which drawer each module is for, if not that of the body.
        places = {}
        whole = []
        for drawer, positions, size in (
            (self.alignment_drawer, self.alignment_positions, 5),
            (self.eye_drawer, self.eye_positions, 7),
        ):
            if type(drawer) is EyeDrawer:
                whole.append((drawer, positions))
            for top, left in positions:
                for row in range(top, top + size):
                    for col in range(left, left + size):
                        places[row, col] = drawer

        pixel = len(self._img.getbands())
        blank = (bytes(box * pixel),) * box
        solid = (bytes(self.paint_color) * box,) * box
        tiles: dict[tuple, tuple[bytes, ...]] = {}

        def tile(drawer, corners):
            data = drawer._cached_tile(corners).tobytes()
            step = box * pixel
            return tuple(data[i : i + step] for i in range(0, len(data), step))

        # A light row around the code, and a light module at the end of each,
        # which is also the one before the first (at -1).
        rows = [bytes([*map(bool, row), 0]) for row in self.modules]
        edge = bytes(width + 1)
        offset = self.border * box
        size = (width * box, box)
        for y, (above, row, below) in enumerate(
            zip([edge, *rows], rows, [*rows[1:], edge], strict=False)
        ):
            parts = []
            dark = bytearray()
            for x in range(width):
                drawer = places.get((y, x), self.module_drawer)
                if not row[x] or type(drawer) is EyeDrawer:
                    parts.append(blank)
                    dark.append(0)
                    continue
                dark.append(255)
                if type(drawer) is SquareModuleDrawer:
                    parts.append(solid)
                    continue
                # Only these neighbours matter to the shapes.
                near = drawer.needs_neighbors and (
                    above[x],
                    row[x + 1],
                    below[x],
                    row[x - 1],
                )
                key = (drawer, near)
                if key not in tiles:
                    corners = drawer.shape.corners(*near or ())
                    tiles[key] = tile(drawer, corners)
                parts.append(tiles[key])
            # A row at a time, so as not to hold a second copy of a large image.
            pixels = b"".join(map(b"".join, zip(*parts, strict=True)))
            # Leave alone whatever a subclass has drawn behind the light modules.
            mask = Image.frombytes("L", (width, 1), bytes(dark))
            self._img.paste(
                Image.frombytes(self._img.mode, size, pixels),
                (offset, offset + y * box),
                mask.resize(size, Image.Resampling.NEAREST),
            )
        for drawer, positions in whole:
            for top, left in positions:
                drawer.drawrect(self.pixel_box(top, left), True)
        return True

    def draw_eye(self, x, y, contours):
        # Leave the colour mask to process it with the rest of the image. The
        # alignment patterns, of which there can be 46, are all the same.
        masks = self.__dict__.setdefault("_pattern_masks", {})
        # Text, as a caller's points may be in lists.
        key = (self.box_size, repr(contours))
        if key not in masks:
            masks[key] = self._pattern_mask(contours)
        mask = masks[key]
        self._img.paste(self.paint_color, (x, y, x + mask.width, y + mask.height), mask)

    def _pattern_mask(self, contours):
        # Rasterize only the pattern at higher resolution.
        # 7 modules for a finder, 5 for an alignment pattern.
        width = round(max(px for corner in contours[0] for px, _ in corner))
        size = width * self.box_size
        scale = 4 * self.box_size
        mask = Image.new("L", (size * 4, size * 4))
        draw = ImageDraw.Draw(mask)

        def sample(a, b, c, d, t):
            u = 1 - t
            value = u**3 * a + 3 * u**2 * t * b + 3 * u * t**2 * c + t**3 * d
            # Pillow includes both endpoints. Mirror at the centre so the
            # left and right edges have identical coverage.
            return round(value * scale) - (value > width / 2)

        for corners, fill in zip(contours, (255, 0, 255), strict=True):
            points = []
            for corner in corners:
                xs, ys = zip(*corner, strict=True)
                for step in range(17):
                    t = step / 16
                    points.append((sample(*xs, t), sample(*ys, t)))
            draw.polygon(points, fill=fill)
        return mask.resize((size, size), Image.Resampling.BOX)

    def process(self):
        # Keep the eyes as drawn, to colour them apart from the rest.
        eyes = self._cut_eyes() if self.eye_color is not None else []
        self.color_mask.apply_mask(self._img)
        for eye, corner in eyes:
            self._img.paste(eye, corner)
        # Checked here too, for subclasses which override draw_embedded_image().
        if self.embedded_image:
            self.draw_embedded_image()

    def _cut_eyes(self):
        """Each eye painted in ``eye_color``, and where it goes in the image."""
        back = tuple(self.color_mask.back_color)
        # As opaque as the background is able to be.
        front = (*self.eye_color[:3], 255)[: len(back)]
        paint = SolidFillColorMask(back_color=back, front_color=front)
        paint.paint_color = self.paint_color
        size = 7 * self.box_size
        eyes = []
        for row, col in self.eye_positions:
            x, y = self.pixel_box(row, col)[0]
            eye = self._img.crop((x, y, x + size, y + size))
            paint.apply_mask(eye)
            eyes.append((eye, (x, y)))
        return eyes

    def draw_embedded_image(self):
        if not self.embedded_image:
            return
        total_width, _ = self._img.size
        total_width = int(total_width)
        _, logo_width = logo_box(
            total_width, self.box_size, self.embedded_image_ratio, self.border
        )
        region = eight_bit(self.embedded_image).convert("RGBA")
        width = height = logo_width
        if region.width > region.height:
            height = max(1, round(width * region.height / region.width))
        elif region.height > region.width:
            width = max(1, round(height * region.width / region.height))
        region = region.resize((width, height), self.embedded_image_resample)
        logo_position = ((total_width - width) // 2, (total_width - height) // 2)
        if self._img.mode == "RGBA":
            self._img.alpha_composite(region, logo_position)
        else:
            self._img.paste(region, logo_position, region)

    def show(self, *args, **kwargs) -> None:
        """Delegate to Pillow, including its optional window title."""
        self._img.show(*args, **kwargs)

    def save(self, stream, format=None, **kwargs):
        format = save_format(self, stream, format, kwargs.pop("kind", None))
        img = self._img
        if img.mode == "1" and (mode := _BILEVEL_MODES.get(format.upper())):
            img = img.convert(mode)
        elif format.upper() == "PNG" and kwargs.keys() <= _PNG_SIZE_OPTIONS:
            img = self._smaller_mode(img)
        img.save(stream, format=format, **kwargs)

    @staticmethod
    def _smaller_mode(img):
        """
        The same picture with a palette, if it has few enough colours, or else in
        greyscale if it is ``RGB`` but only grey.
        """
        # Metadata, such as a transparent colour or a profile, is for the mode.
        if img.mode not in ("RGB", "RGBA") or img.info:
            return img
        # Checked from the pixels, as a logo, a subclass or a caller drawing on
        # the image may have added colours.
        if colors := img.getcolors(_PALETTE_COLORS):
            return _with_palette(img, [color for _, color in colors])
        if img.mode == "RGBA":
            return img
        for box in _strips(img.size):
            red, green, blue = img.crop(box).split()
            if not red == green == blue:
                return img
        return img.getchannel("R")

    def _format_for_path(self, path) -> str:
        return save_format(self, path)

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
