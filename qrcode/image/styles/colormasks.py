import math
import warnings
from functools import partial
from itertools import islice
from operator import index, itemgetter
from typing import TYPE_CHECKING, NamedTuple

from qrcode.image.styles.embedded import eight_bit, upright

if TYPE_CHECKING:
    from collections.abc import Iterator

# How much of an image is painted at once. Smaller strips take less memory, and
# larger ones fewer steps.
_STRIP_PIXELS = 1 << 16

# The gradient masks were misspelled before 9.0.
_RENAMED = {
    f"{kind}GradiantColorMask": f"{kind}GradientColorMask"
    for kind in ("Radial", "Square", "Horizontal", "Vertical")
}


def __getattr__(name: str):
    new_name = _RENAMED.get(name)
    if new_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    warnings.warn(
        f"{name} is deprecated, use {new_name} instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    return globals()[new_name]


class QRColorMask:
    """
    QRColorMask is used to color in the QRCode.

    By the time apply_mask is called, the QRModuleDrawer of the PilImage
    will have drawn all of the modules on the canvas (the color of these
    modules will be mostly black, although antialiasing may result in
    gradients) In the base class, apply_mask is implemented such that the
    background color will remain, but the foreground pixels will be replaced by
    a color determined by a call to get_fg_pixel. There is additional
    calculation done to preserve the gradient artifacts of antialiasing.

    All QRColorMask objects should be careful about RGB vs RGBA color spaces.
    """

    back_color = (255, 255, 255)
    has_transparency = False
    paint_color = back_color

    def initialize(self, styledPilImage, image):
        self.paint_color = styledPilImage.paint_color

    def apply_mask(self, image, use_cache=False):
        if _apply_built_in(self, image):
            return
        width, height = image.size
        pixels = image.load()
        fg_color_cache = {} if use_cache else None
        for x in range(width):
            for y in range(height):
                current_color = pixels[x, y]
                if current_color == self.back_color:
                    continue
                if use_cache and current_color in fg_color_cache:
                    pixels[x, y] = fg_color_cache[current_color]
                    continue
                norm = self.extrap_color(
                    self.back_color, self.paint_color, current_color
                )
                if norm is not None:
                    new_color = self.interp_color(
                        self.get_bg_pixel(image, x, y),
                        self.get_fg_pixel(image, x, y),
                        norm,
                    )
                    pixels[x, y] = new_color

                    if use_cache:
                        fg_color_cache[current_color] = new_color
                else:
                    pixels[x, y] = self.get_bg_pixel(image, x, y)

    def get_fg_pixel(self, image, x, y):
        raise NotImplementedError("QRModuleDrawer.paint_fg_pixel")

    def get_bg_pixel(self, image, x, y):
        return self.back_color

    # The following functions are helpful for color calculation:

    # interpolate a number between two numbers
    def interp_num(self, n1, n2, norm):
        return int(n2 * norm + n1 * (1 - norm))

    # interpolate a color between two colors
    def interp_color(self, col1, col2, norm):
        # An RGB color mixed with an RGBA one is opaque.
        if len(col1) < len(col2):
            col1 = (*col1, 255)
        elif len(col2) < len(col1):
            col2 = (*col2, 255)
        return tuple(self.interp_num(col1[i], col2[i], norm) for i in range(len(col1)))

    # find the interpolation coefficient between two numbers
    def extrap_num(self, n1, n2, interped_num):
        if n2 == n1:
            return None
        return (interped_num - n1) / (n2 - n1)

    # find the interpolation coefficient between two numbers
    def extrap_color(self, col1, col2, interped_color):
        normed = []
        for c1, c2, ci in zip(col1, col2, interped_color, strict=False):
            extrap = self.extrap_num(c1, c2, ci)
            if extrap is not None:
                normed.append(extrap)
        if not normed:
            return None
        return sum(normed) / len(normed)


def _color_back(back_color, *fg_colors):
    """
    Return the background colour, and whether the image needs an alpha channel:
    only if one of the colours isn't opaque, so that the image can otherwise be
    saved as a JPEG. The background has an alpha value only if the image does.
    """
    if len(back_color) == 4 and back_color[3] == 255:
        back_color = back_color[:3]
    has_transparency = len(back_color) == 4
    if not has_transparency and any(
        len(color) == 4 and color[3] < 255 for color in fg_colors
    ):
        return (*back_color, 255), True
    return back_color, has_transparency


class SolidFillColorMask(QRColorMask):
    """
    Just fills in the background with one color and the foreground with another
    """

    def __init__(self, back_color=(255, 255, 255), front_color=(0, 0, 0)):
        self.back_color, self.has_transparency = _color_back(back_color, front_color)
        self.front_color = front_color

    def apply_mask(self, image):
        from PIL import Image  # noqa: PLC0415

        if self.back_color == (255, 255, 255) and self.front_color == (0, 0, 0):
            # Optimization: the image is already drawn by QRModuleDrawer in
            # black and white, so if these are also our mask colors we don't
            # need to do anything. This is much faster than actually applying a
            # mask.
            return

        # The canvas holds modules in paint_color on back_color, with blends of
        # the two on antialiased edges. Measure how far each pixel is from the
        # background, on the channel where the two differ most.
        channel = max(
            range(len(self.back_color)),
            key=lambda i: abs(self.paint_color[i] - self.back_color[i]),
        )
        back = self.back_color[channel]
        span = self.paint_color[channel] - back
        levels = [max(0, min(255, round((p - back) * 255 / span))) for p in range(256)]
        for box in _strips(image.size):
            strip = image.crop(box)
            image.paste(
                Image.composite(
                    Image.new(image.mode, strip.size, self.front_color),
                    Image.new(image.mode, strip.size, self.back_color),
                    strip.getchannel(channel).point(levels),
                ),
                box,
            )

    def get_fg_pixel(self, image, x, y):
        return self.front_color


class RadialGradientColorMask(QRColorMask):
    """
    Fills in the foreground with a radial gradient from the center to the edge
    """

    def __init__(
        self, back_color=(255, 255, 255), center_color=(0, 0, 0), edge_color=(0, 0, 255)
    ):
        self.back_color, self.has_transparency = _color_back(
            back_color, center_color, edge_color
        )
        self.center_color = center_color
        self.edge_color = edge_color

    def get_fg_pixel(self, image, x, y):
        width, _ = image.size
        normedDistanceToCenter = math.sqrt(
            (x - width / 2) ** 2 + (y - width / 2) ** 2
        ) / (math.sqrt(2) * width / 2)
        return self.interp_color(
            self.center_color, self.edge_color, normedDistanceToCenter
        )


class SquareGradientColorMask(QRColorMask):
    """
    Fills in the foreground with a square gradient from the center to the edge
    """

    def __init__(
        self, back_color=(255, 255, 255), center_color=(0, 0, 0), edge_color=(0, 0, 255)
    ):
        self.back_color, self.has_transparency = _color_back(
            back_color, center_color, edge_color
        )
        self.center_color = center_color
        self.edge_color = edge_color

    def get_fg_pixel(self, image, x, y):
        width, _ = image.size
        normedDistanceToCenter = max(abs(x - width / 2), abs(y - width / 2)) / (
            width / 2
        )
        return self.interp_color(
            self.center_color, self.edge_color, normedDistanceToCenter
        )


class HorizontalGradientColorMask(QRColorMask):
    """
    Fills in the foreground with a gradient sweeping from the left to the right
    """

    def __init__(
        self, back_color=(255, 255, 255), left_color=(0, 0, 0), right_color=(0, 0, 255)
    ):
        self.back_color, self.has_transparency = _color_back(
            back_color, left_color, right_color
        )
        self.left_color = left_color
        self.right_color = right_color

    def get_fg_pixel(self, image, x, y):
        width, _ = image.size
        return self.interp_color(self.left_color, self.right_color, x / width)


class VerticalGradientColorMask(QRColorMask):
    """
    Fills in the foreground with a gradient sweeping from the top to the bottom
    """

    def __init__(
        self, back_color=(255, 255, 255), top_color=(0, 0, 0), bottom_color=(0, 0, 255)
    ):
        self.back_color, self.has_transparency = _color_back(
            back_color, top_color, bottom_color
        )
        self.top_color = top_color
        self.bottom_color = bottom_color

    def get_fg_pixel(self, image, x, y):
        width, _ = image.size
        return self.interp_color(self.top_color, self.bottom_color, y / width)


class ImageColorMask(QRColorMask):
    """
    Fills in the foreground with pixels from another image, either passed by
    path or passed by image object.
    """

    def __init__(
        self, back_color=(255, 255, 255), color_mask_path=None, color_mask_image=None
    ):
        self.back_color, self.has_transparency = _color_back(back_color)
        if color_mask_image is None and color_mask_path is None:
            raise ValueError("Provide color_mask_image or color_mask_path")
        self.color_mask_image = color_mask_image
        self.color_mask_path = color_mask_path

    def initialize(self, styledPilImage, image):
        # The PNG and SVG writers read the source directly.
        from PIL import Image  # noqa: PLC0415

        def prepare(source):
            source = eight_bit(source)
            if not source.has_transparency_data:
                return source.convert(image.mode).resize(image.size)

            # Blend the artwork over the background before painting the modules.
            # Converting to RGB first would expose the colors of clear pixels.
            mask = source.convert("RGBA").resize(image.size)
            if image.mode == "RGBA":
                return Image.alpha_composite(image, mask)
            result = image.copy()
            result.paste(mask, mask=mask)
            return result

        self.paint_color = styledPilImage.paint_color
        if self.color_mask_image is not None:
            self.color_img = prepare(self.color_mask_image)
        else:
            with Image.open(self.color_mask_path) as original:
                self.color_img = prepare(upright(original))

    def get_fg_pixel(self, image, x, y):
        return self.color_img.getpixel((x, y))


class _Gradient(NamedTuple):
    kind: str
    start: tuple
    end: tuple


# The methods that decide a mask's colors. The standard-library writers paint
# the built-in masks themselves, so they take a subclass only if it keeps all
# of these: one that overrides any of them needs Pillow to be drawn as meant.
_PAINT_METHODS = (
    "initialize",
    "apply_mask",
    "get_fg_pixel",
    "get_bg_pixel",
    "interp_num",
    "interp_color",
    "extrap_num",
    "extrap_color",
)


def _is_plain(mask, cls) -> bool:
    """Whether mask is a cls, or a subclass that paints exactly as cls does."""
    if type(mask) is cls:
        return True
    return isinstance(mask, cls) and all(
        getattr(type(mask), name) is getattr(cls, name) for name in _PAINT_METHODS
    )


def _whole_numbers(color) -> tuple[int, ...]:
    """
    The channels of an RGB or RGBA colour as ``int``, from whole numbers of any
    type, such as those from numpy. Raises ``ValueError`` for anything else.
    """
    try:
        channels = tuple(color)
        values = tuple(map(index, channels))
    except TypeError:
        raise ValueError(f"Invalid color {color!r}") from None
    if (
        len(values) not in (3, 4)
        or not all(0 <= value <= 255 for value in values)
        or any(isinstance(channel, bool) for channel in channels)
    ):
        raise ValueError(f"Invalid color {color!r}")
    return values


def _mask_colors(mask, fill_color, back_color, *, allow_image=False):
    """Resolve the built-in masks supported by the standard-library writers."""
    if fill_color is not None or back_color is not None:
        raise ValueError(
            "Pass either color_mask or fill_color and back_color, not both."
        )

    def rgba(color):
        if not isinstance(color, (tuple, list)):
            raise ValueError(f"Invalid color {color!r}")  # noqa: TRY004 (as for any colour)
        return (*_whole_numbers(color), 255)[:4]

    if allow_image and _is_plain(mask, ImageColorMask):
        return None, rgba(mask.back_color), mask
    if _is_plain(mask, SolidFillColorMask):
        return rgba(mask.front_color), rgba(mask.back_color), None
    if _is_plain(mask, HorizontalGradientColorMask):
        kind, start, end = "horizontal", mask.left_color, mask.right_color
    elif _is_plain(mask, VerticalGradientColorMask):
        kind, start, end = "vertical", mask.top_color, mask.bottom_color
    elif _is_plain(mask, RadialGradientColorMask):
        kind, start, end = "radial", mask.center_color, mask.edge_color
    elif _is_plain(mask, SquareGradientColorMask):
        kind, start, end = "square", mask.center_color, mask.edge_color
    else:
        raise TypeError("Unsupported color_mask. Custom masks require Pillow.")
    return None, rgba(mask.back_color), _Gradient(kind, rgba(start), rgba(end))


def _strips(size) -> list[tuple[int, int, int, int]]:
    """
    The box of each strip of rows in an image of this size. Painting a strip at
    a time needs far less memory than layers the size of a large image.
    """
    width, height = size
    step = max(1, _STRIP_PIXELS // width)
    return [(0, y, width, min(height, y + step)) for y in range(0, height, step)]


def _apply_built_in(mask, image) -> bool:
    """
    Apply a gradient or image mask to strips of the image, which is much faster
    than working out each pixel. Returns whether it could.
    """
    try:
        _, back, paint = _mask_colors(mask, None, None, allow_image=True)
    except (TypeError, ValueError):
        # A custom mask, or colours which only the pixel by pixel way takes.
        return False
    bands = len(image.getbands())
    back, paint_color = back[:bands], tuple(mask.paint_color)
    if (
        image.mode not in ("RGB", "RGBA")
        or len(mask.back_color) != bands
        or len(paint_color) != bands
        or back == paint_color
    ):
        return False

    # The canvas holds modules in paint_color on back_color, with blends of the
    # two on antialiased edges. They can be told apart by one channel, unless a
    # subclass has drawn something else.
    channel = max(range(bands), key=lambda i: abs(paint_color[i] - back[i]))
    colors = [color for _, color in image.getcolors(256) or ()]
    if not colors or len({color[channel] for color in colors}) != len(colors):
        return False

    boxes = _strips(image.size)
    if isinstance(paint, _Gradient):
        fronts = _gradient_strips(mask, paint, image.mode, image.size, boxes)
    else:
        front = mask.color_img
        if front.mode != image.mode or front.size != image.size:
            return False
        fronts = map(front.crop, boxes)

    # Where each colour is, and what it makes of each level of the gradient.
    blends = []
    for color in colors:
        norm = 0 if color == back else mask.extrap_color(back, paint_color, color)
        if norm == 1:
            continue
        where = [255 * (value == color[channel]) for value in range(256)]
        levels = norm and [
            [_mix(mask, level, value, norm) for value in range(256)] for level in back
        ]
        blends.append((where, levels))

    from PIL import Image  # noqa: PLC0415

    for box, front in zip(boxes, fronts, strict=True):
        canvas = image.crop(box).getchannel(channel)
        sources = front.split()
        results = [source.copy() for source in sources]
        for where, levels in blends:
            places = canvas.point(where)
            for i, source in enumerate(sources):
                blend = source.point(levels[i]) if levels else back[i]
                results[i].paste(blend, (0, 0), places)
        image.paste(Image.merge(image.mode, results), box)
    return True


def _mix(mask, start, end, position) -> int:
    """Part of the way between two levels, which rounding can't take outside."""
    if start == end:
        # Rounding down could give one less, such as an alpha of 254.
        return start
    return max(0, min(255, mask.interp_num(start, end, position)))


def _level_table(level, last, length: int) -> bytes:
    """
    The level, from 0 to 255, for each number below ``length``. It should only
    rise or only fall, as it is worked out just where it changes. ``last`` is a
    guess at the last number with a level, which saves searching for it.
    """
    table = bytearray()
    while len(table) < length:
        value = level(len(table))
        low, high = len(table), length
        guess = math.floor(last(value))
        guesses = [guess + 1, guess]
        while high - low > 1:
            between = guesses.pop() if guesses else (low + high) // 2
            if not low < between < high:
                continue
            if level(between) == value:
                low = between
            else:
                high = between
        table += bytes([value]) * (high - len(table))
    return bytes(table)


def _radial_rows(table: bytes, across: list[int], down: list[int]) -> "Iterator[bytes]":
    """
    Rows of the levels at each distance from the middle, given the squares of
    the distances across and down. Only a quarter is looked up, as the rest
    mirrors it. The middle is the start of a pixel rather than halfway through
    it, so the first pixel has nothing to mirror.
    """
    width = len(across)
    half = width // 2 + 1
    pick = itemgetter(*across[:half])
    view = memoryview(table)
    # The left of each row, until the one which mirrors it below the middle.
    seen: dict[int, bytes] = {}
    for square in down:
        left = seen.pop(square, None)
        if left is None:
            left = seen[square] = bytes(pick(view[square:]))
        yield left + left[width - half : 0 : -1]


def _gradient_strips(mask, gradient, mode, size, boxes):
    """The colours of a gradient for every pixel of each strip of an image."""
    from PIL import Image  # noqa: PLC0415

    width, height = size
    bands = len(mode)
    kind, start, end = gradient

    def color(position):
        return bytes(_mix(mask, start[i], end[i], position) for i in range(bands))

    if kind in ("horizontal", "vertical"):
        across = kind == "horizontal"
        line = b"".join(color(x / width) for x in range(width if across else height))
        for _, top, _, bottom in boxes:
            if across:
                strip = Image.frombytes(mode, (width, 1), line)
            else:
                part = line[top * bands : bottom * bands]
                strip = Image.frombytes(mode, (1, bottom - top), part)
            yield strip.resize((width, bottom - top), Image.Resampling.NEAREST)
        return

    middle = width / 2
    if kind == "square":
        row = b"".join(color(abs(x - middle) / middle) for x in range(width))
        for _, top, _, bottom in boxes:
            rows = []
            for y in range(top, bottom):
                # Nearer the middle than this row is, the row decides the colour.
                far = abs(y - middle)
                first = math.ceil(middle - far)
                last = min(width, math.floor(middle + far) + 1)
                rows.append(
                    row[: first * bands]
                    + color(far / middle) * (last - first)
                    + row[last * bands :]
                )
            yield Image.frombytes(mode, (width, bottom - top), b"".join(rows))
        return

    # Radial: look up each channel by the squared distance from the middle. As
    # the middle can be half a pixel, the squares are kept whole without the
    # quarter which every one of them then has.
    across = [math.floor((x - middle) ** 2) for x in range(width)]
    down = [math.floor((y - middle) ** 2) for y in range(height)]
    part = 2 * (middle % 1) ** 2
    longest = math.sqrt(2) * middle

    def level(channel, square):
        position = math.sqrt(square + part) / longest
        return _mix(mask, *channel, position)

    def last(channel, value):
        first, final = channel
        # Levels are rounded down, so a rising one changes at the next.
        position = (value + (final > first) - first) / (final - first)
        return (position * longest) ** 2 - part

    length = max(across) + max(down) + 1
    pairs = list(zip(start, end, strict=True))[:bands]
    rows = {
        pair: _radial_rows(
            _level_table(partial(level, pair), partial(last, pair), length),
            across,
            down,
        )
        for pair in set(pairs)
        if pair[0] != pair[1]
    }
    for _, top, _, bottom in boxes:
        strip = (width, bottom - top)
        channels = {
            pair: Image.frombytes("L", strip, b"".join(islice(rows[pair], strip[1])))
            if pair in rows
            else Image.new("L", strip, pair[0])
            for pair in set(pairs)
        }
        yield Image.merge(mode, [channels[pair] for pair in pairs])
