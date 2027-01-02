"""
PNG output written with the standard library only (zlib and struct).

Plain codes use 1 bit per pixel. Antialiased shapes use 4-bit greyscale
or a 16-entry palette with optional transparency. Gradients use a palette too,
unless they need more than 256 colors, as antialiased shapes do. Those, image
masks and logos use RGB or RGBA.
"""

import binascii
import math
import os
import struct
import zlib
from collections.abc import Iterator
from itertools import compress, groupby, repeat

from qrcode.image.base import (
    MAX_IMAGE_PIXELS,
    BaseImage,
    _check_alignment,
    _format_or_kind,
    _style_option,
)
from qrcode.image.styles.body import BODY_SHAPES, BodyShape
from qrcode.image.styles.colormasks import (
    ImageColorMask,
    _Gradient,
    _level_table,
    _mask_colors,
    _radial_rows,
    _whole_numbers,
)
from qrcode.image.styles.embedded import logo_warnings, validate_ratio
from qrcode.image.styles.eyes import EyeDrawer

BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)


def to_rgba(color) -> tuple[int, int, int, int]:
    """
    Convert a color name, "#rgb", "#rrggbb", or RGB(A) tuple to RGBA.
    """
    if not isinstance(color, str):
        return (*_whole_numbers(color), 255)[:4]
    name = color.lower()
    if name == "transparent":
        return (255, 255, 255, 0)
    if name in ("black", "white"):
        return BLACK if name == "black" else WHITE
    if name.startswith("#"):
        digits = name[1:]
        if len(digits) not in (3, 6) or any(
            c not in "0123456789abcdef" for c in digits
        ):
            raise ValueError(f"Invalid color {color!r}")
        if len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        return (*bytes.fromhex(digits), 255)
    try:
        from PIL import ImageColor  # noqa: PLC0415
    except ImportError:
        msg = f"Unknown color {color!r}: use a hex string or install Pillow"
        raise ValueError(msg) from None
    return to_rgba(ImageColor.getrgb(color))


def chunk(tag: bytes, data: bytes) -> bytes:
    """
    A PNG chunk: length, tag, data, then the CRC of the tag and data.
    """
    crc = zlib.crc32(tag + data)
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


# Each hex digit represents four horizontal samples. Count the dark samples
# in each digit, then add four rows to obtain 0..16 coverage per pixel.
_HEX = b"0123456789abcdef"
_COUNTS = bytes.maketrans(_HEX, bytes(i.bit_count() for i in range(16)))


def _smooth_rows(rows, width, greyscale):
    digits = _HEX[::-1] if greyscale else _HEX
    levels = bytes.maketrans(
        bytes(range(17)), bytes(digits[round(i * 15 / 16)] for i in range(17))
    )
    samples = (f"{bits:0{width}x}".encode().translate(_COUNTS) for bits in rows)
    for block in zip(samples, samples, samples, samples, strict=True):
        # Sum whole rows in parallel. Each byte holds at most 16, so
        # adjacent pixels cannot carry into one another.
        coverage = sum(int.from_bytes(row, "big") for row in block).to_bytes(
            width, "big"
        )
        yield coverage.translate(levels)


def _filter_rows(rows, row_bytes: int) -> Iterator[bytes]:
    """
    Scanlines for rows of pixels. Those the same as the row above use filter
    type 2 ("Up"), as a row of zeros is much faster to compress.
    """
    same_as_above = b"\2" + bytes(row_bytes)
    previous = None
    for row in rows:
        yield same_as_above if row == previous else b"\0" + row
        previous = row


def _palette(back, fill):
    """Interpolate premultiplied colors to avoid halos on transparent edges."""
    yield back
    for i in range(1, 15):
        a, b = (15 - i) * back[3], i * fill[3]
        if a + b:
            rgb = tuple(round((a * back[c] + b * fill[c]) / (a + b)) for c in range(3))
        else:
            rgb = back[:3]
        yield (*rgb, round((a + b) / 15))
    yield fill


class PngImage(BaseImage):
    """
    PNG image builder which needs no third party library.
    """

    kind = "PNG"
    allowed_kinds = ("PNG",)
    needs_drawrect = False
    max_pixels = MAX_IMAGE_PIXELS
    accepted_options = frozenset(
        {
            "color_mask",
            "embedded_image",
            "embedded_image_path",
            "embedded_image_ratio",
            "fill_color",
            "back_color",
            "eye_color",
            "compress_level",
            "antialias",
            "body",
            "module_drawer",
            "eye",
            "eye_center",
            "alignment",
            "eye_drawer",
        }
    )
    compress_level = 6

    eyes: EyeDrawer | None = None
    # The shape of whole alignment patterns, unless they are square, or drawn
    # with the body shape.
    alignment: EyeDrawer | None = None
    alignment_body = False
    # The colour of the finder patterns, if other than the fill.
    eye_color: tuple[int, int, int, int] | None = None

    def _repr_png_(self) -> bytes:
        """PNG data for notebook displays."""
        return self.to_bytes()

    def new_image(
        self,
        fill_color=None,
        back_color=None,
        color_mask=None,
        embedded_image=None,
        embedded_image_path=None,
        embedded_image_ratio=0.25,
        compress_level=None,
        antialias=True,
        body=None,
        module_drawer=None,
        eye=None,
        eye_center=None,
        eye_drawer=None,
        alignment=None,
        eye_color=None,
    ):
        body = _style_option("body", body, "module_drawer", module_drawer)
        if body is not None and (not isinstance(body, str) or body not in BODY_SHAPES):
            msg = (
                f"Unknown drawer {body!r} for PNG. Choose from {', '.join(BODY_SHAPES)}"
            )
            raise ValueError(msg)
        self.body = BODY_SHAPES[body] if body and body != "square" else None
        eye = _style_option("eye", eye, "eye_drawer", eye_drawer)
        if eye is not None or eye_center is not None:
            eyes = EyeDrawer(eye, eye_center)
            if eyes.frame != "square" or eyes.center != "square":
                self.eyes = eyes
        _check_alignment(alignment)
        if alignment is None:
            self.alignment = self.eyes
        elif alignment == "body":
            self.alignment_body = True
        elif alignment != "square":
            self.alignment = EyeDrawer(alignment)
        if not self.alignment_positions:
            self.alignment = None
        if not isinstance(antialias, bool):
            raise TypeError("antialias must be a boolean")
        # A 10% gap on each side needs no smoothing at multiples of ten.
        smooth_body = self.body is not None and (
            body != "gapped-square" or self.box_size % 10 != 0
        )
        self.antialias = (
            antialias
            and self.box_size > 1
            and (smooth_body or self.eyes is not None or self.alignment is not None)
        )
        if compress_level is not None:
            if type(compress_level) is not int or compress_level not in range(10):
                raise ValueError("compress_level must be an integer from 0 to 9")
            self.compress_level = compress_level
        validate_ratio(embedded_image_ratio)
        self.embedded_image_ratio = embedded_image_ratio
        self.logo = self.mask = None
        if embedded_image is not None or embedded_image_path is not None:
            from qrcode.image._png_images import decode  # noqa: PLC0415

            self.logo = decode(embedded_image, embedded_image_path)
        self.gradient: _Gradient | None = None
        if color_mask is not None:
            fill_color, back_color, paint = _mask_colors(
                color_mask, fill_color, back_color, allow_image=True
            )
            if isinstance(paint, ImageColorMask):
                from qrcode.image._png_images import decode  # noqa: PLC0415

                self.mask = decode(paint.color_mask_image, paint.color_mask_path)
            else:
                self.gradient = paint
        self.fill_color = BLACK if fill_color is None else to_rgba(fill_color)
        self.back_color = WHITE if back_color is None else to_rgba(back_color)
        if eye_color is not None:
            rgba = to_rgba(eye_color)
            if rgba[3] != 255:
                raise ValueError(f"eye_color must be opaque (was {eye_color!r})")
            # The same as the fill needs nothing more than the fill does.
            if self.gradient or self.mask or rgba != self.fill_color:
                self.eye_color = rgba
        if self.gradient or self.mask or self.logo:
            self.greyscale = False
            self.channels = (
                3 if self.back_color[3] == 255 and self.fill_color[3] == 255 else 4
            )
            return
        # Black on white is the common case, and greyscale needs no palette.
        self.greyscale = self.eye_color is None and (
            (self.fill_color, self.back_color) == (BLACK, WHITE)
        )

    def warnings_for(self, qr):
        if self.logo:
            yield from logo_warnings(qr)

    def save(self, stream, format=None, *, kind=None):
        format = _format_or_kind(format, kind)
        if format is None:
            self.check_path_kind(stream)
        self.check_kind(format)
        data = self.to_bytes()
        if isinstance(stream, (str, bytes, os.PathLike)):
            with open(stream, "wb") as f:  # noqa: PTH123 (Path rejects bytes PathLike)
                f.write(data)
        else:
            stream.write(data)

    def to_bytes(self, format=None, *, kind=None) -> bytes:
        self.check_kind(_format_or_kind(format, kind))
        size = self.pixel_size
        depth = 4 if self.antialias else 1
        color_type = 0 if self.greyscale else 3
        lines = None
        colors = ()
        if self.gradient and not self.logo:
            depth = 8
            colors, lines = self._gradient_lines(self.gradient)
        elif not (self.greyscale or self.mask or self.logo):
            colors = self._shades(self.fill_color)
            if self.eye_color:
                # Its own shades, past those of the fill.
                depth = 8 if self.antialias else 2
                colors += self._shades(self.eye_color)[1:]
        color_chunks = b""
        if colors:
            palette = bytes(channel for color in colors for channel in color[:3])
            color_chunks = chunk(b"PLTE", palette)
            alpha = bytes(color[3] for color in colors if len(color) == 4)
            if alpha.strip(b"\xff"):
                color_chunks += chunk(b"tRNS", alpha)
        elif not self.greyscale:
            depth = 8
            color_type = 2 if self.channels == 3 else 6
        # Width, height, bit depth, color type,
        # then deflate compression, adaptive filtering and no interlace.
        header = struct.pack(
            ">IIBBBBB",
            size,
            self.pixel_height,
            depth,
            color_type,
            0,
            0,
            0,
        )
        # A 16 KiB window and smaller zlib buffers roughly halve peak memory
        # in our PNG benchmarks with little change in file size. Rows with a byte
        # or more for each pixel are longer, and repeat from further back.
        window = 15 if depth == 8 else 14
        compressor = zlib.compressobj(self.compress_level, wbits=window, memLevel=6)
        pixels = [
            compressor.compress(block) for block in lines or self._iter_scanlines()
        ]
        pixels.append(compressor.flush())
        return b"".join(
            (
                b"\x89PNG\r\n\x1a\n",
                chunk(b"IHDR", header),
                color_chunks,
                chunk(b"IDAT", b"".join(pixels)),
                chunk(b"IEND", b""),
            )
        )

    def _shades(self, color) -> tuple:
        """The colors from the background to ``color``, by coverage."""
        if self.antialias:
            return tuple(_palette(self.back_color, color))
        return (self.back_color, color)

    def scanlines(self) -> bytes:
        """
        Return all uncompressed PNG scanlines.
        """
        return b"".join(self._iter_scanlines())

    def _iter_scanlines(self) -> Iterator[bytes]:
        """
        Yield one module row at a time, including its repeated pixel rows.

        Write the first row of each module and any changes in styled rows
        with filter type 0. Repeated rows use filter type 2 ("Up"), which
        stores differences from the row above as all zeros.
        """
        if self.mask or self.logo:
            from qrcode.image._png_images import scanlines  # noqa: PLC0415

            yield from scanlines(self)
            return
        if self.gradient:
            yield from self._gradient_lines(self.gradient)[1]
            return
        if self.eye_color:
            # A byte or 2 bits for each pixel.
            per_byte = 1 if self.antialias else 4
            row_bytes = (self.pixel_size + per_byte - 1) // per_byte
            yield from _filter_rows(self._indexed_rows(row_bytes), row_bytes)
            return
        # In greyscale, 0 is black. In the palette, 0 is the background.
        full = b"f" if self.antialias else b"1"
        light, dark = (full, b"0") if self.greyscale else (b"0", full)
        per_byte = 2 if self.antialias else 8
        box = self.box_size
        size = self.pixel_size
        row_bytes = (size + per_byte - 1) // per_byte
        quiet = light * (self.border * box)
        # The bits after the last pixel, which fill up the final byte.
        end = quiet + light * (row_bytes * per_byte - size)
        on, off = dark * box, light * box

        def scanline(bits: bytes) -> bytes:
            if self.antialias:
                return b"\0" + binascii.unhexlify(bits)
            return b"\0" + int(bits, 2).to_bytes(row_bytes, "big")

        same_as_above = b"\2" + bytes(row_bytes)
        repeats = same_as_above * (box - 1)

        def border_rows() -> Iterator[bytes]:
            if self.border:
                yield scanline(light * (row_bytes * per_byte)) + repeats
                for _ in range(self.border - 1):
                    yield same_as_above + repeats

        yield from border_rows()
        if self._styled:
            for line in self._styled_lines(on, off):
                yield same_as_above if line is None else scanline(quiet + line + end)
        else:
            for row in self.modules:
                # bytes() of a row of modules is a zero or one for each.
                bits = bytes(row).replace(b"\1", on).replace(b"\0", off)
                yield scanline(quiet + bits + end) + repeats
        yield from border_rows()

    def _indexed_rows(self, row_bytes: int) -> Iterator[bytes]:
        """
        Stream rows of a palette index for each pixel: a byte each if there are
        shades, or 2 bits for just the background, fill and eye colors.
        """
        edge = self.border * self.box_size
        quiet = bytes(edge)
        # The pixels after the last, which fill up the final byte.
        end = quiet if self.antialias else bytes(edge + -self.pixel_size % 4)
        digits = bytes.maketrans(b"\0\1\2", b"012")
        blank = bytes(row_bytes)
        for _ in range(edge):
            yield blank
        previous = None
        for coverage in self._coverage():
            if coverage is not previous:
                previous = coverage
                row = quiet + coverage + end
                if not self.antialias:
                    row = int(row.translate(digits), 4).to_bytes(row_bytes)
            yield row
        for _ in range(edge):
            yield blank

    def _coverage(self):
        """
        Yield the coverage of each pixel in each row inside the quiet zone. In
        an eye with its own color, it is past the values for the fill.
        """
        if not self.eye_color:
            yield from self._shape_coverage()
            return
        # The value for full coverage in the fill color.
        full = 15 if self.antialias else 1
        shift = bytes([0, *range(full + 1, 2 * full + 1), *bytes(255 - full)])
        size = 7 * self.box_size
        for y, coverage in enumerate(self._shape_coverage()):
            if y % self.box_size == 0:
                row = y // self.box_size
                lefts = [
                    left * self.box_size
                    for top, left in self.eye_positions
                    if 0 <= row - top < 7
                ]
                previous = None
            # Repeated pixel rows share the same bytes object. Only reuse
            # the result within one module row, where the eyes stay put.
            if coverage is not previous:
                previous = coverage
                painted = coverage
                if lefts:
                    line = bytearray(coverage)
                    for x in lefts:
                        line[x : x + size] = line[x : x + size].translate(shift)
                    painted = bytes(line)
            yield painted

    def _shape_coverage(self):
        """Yield binary or 4-bit coverage for each row inside the quiet zone."""
        box = self.box_size
        off = b"0" * box
        if self._styled:
            on = (b"f" if self.antialias else b"1") * box
            levels = (
                bytes.maketrans(_HEX, bytes(range(16)))
                if self.antialias
                else bytes.maketrans(b"01", b"\0\1")
            )
            for line in self._styled_lines(on, off):
                if line is not None:
                    coverage = line.translate(levels)
                yield coverage
        else:
            for row in self.modules:
                line = bytes(row).replace(b"\1", b"\1" * box).replace(b"\0", bytes(box))
                for _ in range(box):
                    yield line

    def _gradient_ramp(self, gradient: _Gradient):
        """Precompute each gradient color and its antialiased edge shades."""
        bg = self.back_color
        for step in range(256):
            t = step / 255
            color = tuple(
                round(a + (b - a) * t)
                for a, b in zip(gradient.start, gradient.end, strict=True)
            )
            # Composite translucent stops over the background, as SVG does.
            if color[3] != 255:
                remaining = (1 - color[3] / 255) * bg[3]
                opacity = color[3] + remaining
                if opacity:
                    rgb = tuple(
                        round((color[i] * color[3] + bg[i] * remaining) / opacity)
                        for i in range(3)
                    )
                    color = (*rgb, round(opacity))
                else:
                    color = bg
            colors = self._shades(color)
            if self.eye_color:
                colors += self._shades(self.eye_color)[1:]
            yield tuple(bytes(c[: self.channels]) for c in colors)

    def _gradient_lines(self, gradient: _Gradient):
        """The palette of a gradient, if it has one, and its scanlines."""
        palette, rows = self._gradient_pixels(gradient)
        pixel_bytes = 1 if palette else self.channels
        return palette, _filter_rows(rows, self.pixel_size * pixel_bytes)

    def _gradient_steps(self, gradient: _Gradient) -> Iterator[bytes]:
        """
        Stream the step of the gradient, from 0 to 255, for each pixel inside
        the quiet zone. Repeated rows are the same object.
        """
        size = self.pixel_size
        edge = self.border * self.box_size
        coords = range(edge, size - edge)
        count = len(coords)
        if gradient.kind == "radial":
            squares = [(2 * x - size) ** 2 // 4 for x in coords]
            # Left out of the squares, if the middle is half a pixel.
            part = 2 * (size % 2)
            scale = 255 / (size * math.sqrt(2))
            table = _level_table(
                lambda square: round(math.sqrt(4 * square + part) * scale),
                lambda step: (((step + 0.5) / scale) ** 2 - part) / 4,
                2 * max(squares) + 1,
            )
            yield from _radial_rows(table, squares, squares)
        elif gradient.kind == "square":
            axis = bytes(round(255 * abs(2 * x - size) / size) for x in coords)
            half = count // 2 + 1
            # max(abs(x - mid), abs(y - mid)) is constant in the middle.
            rows = [
                axis[:y] + axis[y : y + 1] * (count - 2 * y) + axis[count - y :]
                for y in range(half)
            ]
            # The first row has nothing to mirror, as the middle starts a pixel.
            yield from rows
            yield from rows[count - half : 0 : -1]
        else:
            axis = bytes(round(255 * x / size) for x in coords)
            if gradient.kind == "horizontal":
                yield from repeat(axis, count)
                return
            for step, same in groupby(axis):
                yield from repeat(bytes([step]) * count, len(list(same)))

    def _gradient_pixels(self, gradient: _Gradient):
        """
        The palette of a gradient and its rows of pixels: a palette index for
        each, or the color itself if there is no palette, as there would be too
        many colors.
        """
        if self.antialias:
            return None, self._gradient_rows(gradient)
        steps = list(self._gradient_steps(gradient))
        unused = bytes(range(256))
        for row in steps:
            unused = unused.translate(None, row)
        ramp = list(self._gradient_ramp(gradient))
        palette = {bytes(self.back_color[: self.channels]): 0}
        indexes = bytearray(256)
        for step in set(range(256)).difference(unused):
            indexes[step] = palette.setdefault(ramp[step][1], len(palette) & 255)
        if self.eye_color:
            eye = palette.setdefault(ramp[0][2], len(palette) & 255)
        else:
            eye = 0
        if len(palette) > 256:
            return None, self._gradient_rows(gradient)
        return list(palette), self._gradient_indexes(steps, bytes(indexes), eye)

    def _gradient_indexes(self, steps, indexes: bytes, eye: int) -> Iterator[bytes]:
        """Stream rows of a palette index for each pixel of a gradient."""
        edge = self.border * self.box_size
        quiet = bytes(edge)
        blank = bytes(self.pixel_size)
        count = self.pixel_size - 2 * edge
        yield from repeat(blank, edge)
        # The gradient shows through the fill, and is hidden by the rest.
        fill = bytes([0, 255]).ljust(256, b"\0")
        eyes = bytes([0, 0, eye]).ljust(256, b"\0")
        last_coverage = last_steps = None
        for coverage, row_steps in zip(self._coverage(), steps, strict=True):
            if coverage is not last_coverage or row_steps is not last_steps:
                if coverage is not last_coverage:
                    shown = int.from_bytes(coverage.translate(fill))
                    rest = int.from_bytes(coverage.translate(eyes))
                if row_steps is not last_steps:
                    colors = int.from_bytes(row_steps.translate(indexes))
                last_coverage, last_steps = coverage, row_steps
                row = quiet + (colors & shown | rest).to_bytes(count) + quiet
            yield row
        yield from repeat(blank, edge)

    def _gradient_rows(self, gradient: _Gradient) -> Iterator[bytes]:
        """Stream RGB or RGBA rows, including a solid quiet zone."""
        size = self.pixel_size
        edge = self.border * self.box_size
        channels = self.channels
        bg = bytes(self.back_color[:channels])
        quiet = bg * edge
        blank = bg * size
        yield from repeat(blank, edge)

        ramp = list(self._gradient_ramp(gradient))
        # The value for full coverage in the fill color.
        full = 15 if self.antialias else 1
        levels = [bytes(shades[full][i] for shades in ramp) for i in range(channels)]
        count = size - 2 * edge
        row_bytes = count * channels
        behind = int.from_bytes(bg * count)
        # The gradient shows through the fill, over the background. Pixels with
        # any other coverage are then painted one at a time.
        fill = bytes(255 * (value == full) for value in range(256))
        other = bytes(value not in (0, full) for value in range(256))
        last_coverage = last_steps = None
        for coverage, steps in zip(
            self._coverage(), self._gradient_steps(gradient), strict=True
        ):
            if coverage is not last_coverage or steps is not last_steps:
                if coverage is not last_coverage:
                    mask = bytearray(row_bytes)
                    for i in range(channels):
                        mask[i::channels] = coverage.translate(fill)
                    shown = int.from_bytes(mask)
                    rest = behind & ~shown
                    others = list(compress(range(count), coverage.translate(other)))
                if steps is not last_steps:
                    pixels = bytearray(row_bytes)
                    for i, level in enumerate(levels):
                        pixels[i::channels] = steps.translate(level)
                    colors = int.from_bytes(pixels)
                last_coverage, last_steps = coverage, steps
                line = bytearray((colors & shown | rest).to_bytes(row_bytes))
                for x in others:
                    start = x * channels
                    line[start : start + channels] = ramp[steps[x]][coverage[x]]
                row = quiet + line + quiet
            yield row
        yield from repeat(blank, edge)

    def _body_tile(self, shape: BodyShape, corners, light, dark):
        box = self.box_size
        if not self.antialias:
            return tuple(
                light * a + dark * (b - a) + light * (box - b)
                for a, b in shape.spans(box, corners)
            )
        # Convert each high-resolution span to an eye-style row of bits.
        size = 4 * box
        rows = (
            (1 << (size - a)) - (1 << (size - b)) for a, b in shape.spans(size, corners)
        )
        return tuple(_smooth_rows(rows, box, self.greyscale))

    @property
    def _styled(self) -> bool:
        """Whether any module is drawn as other than a square."""
        return self.box_size > 1 and bool(self.body or self.eyes or self.alignment)

    def _pattern_lines(self, drawer: EyeDrawer, size: int, on, off):
        """The pixel rows of a whole finder or alignment pattern."""
        box = self.box_size
        if self.antialias:
            rows = drawer.bit_rows(4 * box, size)
            return tuple(_smooth_rows(rows, size * box, self.greyscale))
        table = bytes.maketrans(b"01", off[:1] + on[:1])
        return tuple(
            f"{bits:0{size * box}b}".encode().translate(table)
            for bits in drawer.bit_rows(box, size)
        )

    def _styled_lines(self, on, off):
        """Cache module tiles by neighbours, streaming one module row at a time."""
        box = self.box_size
        light, dark = off[:1], on[:1]
        blank, solid = (off,) * box, (on,) * box
        shape = self.body
        # Reverse the top-left eye vertically for both opposite corners.
        eyes = self._pattern_lines(self.eyes, 7, on, off) if self.eyes else ()
        mirrored = eyes[::-1]
        # A Micro QR Code has only the top-left eye.
        right = bool(eyes) and (0, self.width - 7) in self.eye_positions
        below = (self.width - 7, 0) in self.eye_positions
        # A whole alignment pattern, cut into a tile for each of its modules.
        alignment = []
        if self.alignment:
            lines = self._pattern_lines(self.alignment, 5, on, off)
            alignment = [
                [
                    tuple(line[x : x + box] for line in lines[y : y + box])
                    for x in range(0, 5 * box, box)
                ]
                for y in range(0, 5 * box, box)
            ]

        # Each row as a number, with a byte for each module: a bit for whether it
        # is dark, one for each neighbour and one for whether it is a square.
        rows = [int.from_bytes(bytes(map(bool, row))) for row in self.modules]
        whole = (1 << 8 * self.width) - 1
        square = bytes([0, 32, 0 if self.alignment_body else 32]).ljust(256, b"\0")
        if not shape:
            square = b"\x20" * 256
        tiles, shapes = {}, {}

        def tile(code):
            if not code & 1:
                return blank
            if code & 32:
                return solid
            corners = shape.corners(code & 2, code & 4, code & 8, code & 16)
            if corners not in shapes:
                shapes[corners] = self._body_tile(shape, corners, light, dark)
            return shapes[corners]

        for y, (above, row, under, pattern) in enumerate(
            zip([0, *rows], rows, [*rows[1:], 0], self._pattern_rows(), strict=False)
        ):
            codes = (
                row
                | above << 1
                | (row << 8 & whole) << 2
                | under << 3
                | row >> 8 << 4
                | int.from_bytes(pattern.translate(square))
            ).to_bytes(self.width)
            for code in set(codes).difference(tiles):
                tiles[code] = tile(code)
            parts = [tiles[code] for code in codes]
            if alignment:
                # Its light modules too, which a curve may run into.
                for top, left in self.alignment_positions:
                    if 0 <= y - top < 5:
                        parts[left : left + 5] = alignment[y - top]
            top = y < 7
            i = (y if top else y - self.width + 7) * box
            if right and top:
                parts[-7:] = [mirrored[i : i + box]]
            if eyes and (top or (below and y >= self.width - 7)):
                parts[:7] = [(eyes if top else mirrored)[i : i + box]]
            previous = None
            for pieces in zip(*parts, strict=True):
                line = b"".join(pieces)
                if line == previous:
                    yield None
                else:
                    yield line
                    previous = line


# The name from when this needed the pypng library.
PyPNGImage = PngImage
