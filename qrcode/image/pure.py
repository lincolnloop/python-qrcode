"""
PNG output written with the standard library only (zlib and struct).

QR codes need just two colors, so the image is a 1-bit PNG: greyscale for
black on white, and a two-entry palette for anything else.
"""

import os
import struct
import zlib
from collections.abc import Iterator

from qrcode.image.base import BaseImage, _format_or_kind, _style_option
from qrcode.image.styles.body import BODY_SHAPES
from qrcode.image.styles.eyes import EyeDrawer

BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255, 255)


def to_rgba(color) -> tuple[int, int, int, int]:
    """
    Convert a color name, "#rgb", "#rrggbb", or RGB(A) tuple to RGBA.
    """
    if not isinstance(color, str):
        rgba = tuple(color)
        if len(rgba) not in (3, 4) or not all(0 <= c <= 255 for c in rgba):
            raise ValueError(f"Invalid color {color!r}")
        return (*rgba, 255)[:4]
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


class PngImage(BaseImage):
    """
    PNG image builder which needs no third party library.
    """

    kind = "PNG"
    allowed_kinds = ("PNG",)
    needs_drawrect = False
    accepted_options = frozenset(
        {
            "fill_color",
            "back_color",
            "compress_level",
            "body",
            "module_drawer",
            "eye",
            "eye_center",
            "eye_drawer",
        }
    )
    compress_level = 6

    eyes: EyeDrawer | None = None

    def new_image(
        self,
        fill_color="black",
        back_color="white",
        compress_level=None,
        body=None,
        module_drawer=None,
        eye=None,
        eye_center=None,
        eye_drawer=None,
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
            self.eyes = EyeDrawer(eye, eye_center)
        if compress_level is not None:
            if type(compress_level) is not int or compress_level not in range(10):
                raise ValueError("compress_level must be an integer from 0 to 9")
            self.compress_level = compress_level
        self.fill_color = to_rgba(fill_color)
        self.back_color = to_rgba(back_color)
        # Black on white is the common case, and greyscale needs no palette.
        self.greyscale = (self.fill_color, self.back_color) == (BLACK, WHITE)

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
        if self.greyscale:
            color_chunks = b""
        else:
            palette = bytes(self.back_color[:3] + self.fill_color[:3])
            color_chunks = chunk(b"PLTE", palette)
            if self.back_color[3] < 255 or self.fill_color[3] < 255:
                alpha = bytes((self.back_color[3], self.fill_color[3]))
                color_chunks += chunk(b"tRNS", alpha)
        # Width, height, bit depth 1, color type 0 (grey) or 3 (palette),
        # then deflate compression, adaptive filtering and no interlace.
        header = struct.pack(
            ">IIBBBBB", size, size, 1, 0 if self.greyscale else 3, 0, 0, 0
        )
        # A 16 KiB window and smaller zlib buffers roughly halve peak memory
        # in our PNG benchmarks with little change in file size.
        compressor = zlib.compressobj(self.compress_level, wbits=14, memLevel=6)
        pixels = [compressor.compress(block) for block in self._iter_scanlines()]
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
        # In greyscale, 0 is black. In the palette, 0 is the background.
        light, dark = (b"1", b"0") if self.greyscale else (b"0", b"1")
        box = self.box_size
        size = self.pixel_size
        row_bytes = (size + 7) // 8
        quiet = light * (self.border * box)
        # The bits after the last pixel, which fill up the final byte.
        end = quiet + light * (row_bytes * 8 - size)
        on, off = dark * box, light * box

        def scanline(bits: bytes) -> bytes:
            return b"\0" + int(bits, 2).to_bytes(row_bytes, "big")

        same_as_above = b"\2" + bytes(row_bytes)
        repeats = same_as_above * (box - 1)

        def border_rows() -> Iterator[bytes]:
            if self.border:
                yield scanline(light * (row_bytes * 8)) + repeats
                for _ in range(self.border - 1):
                    yield same_as_above + repeats

        yield from border_rows()
        if box > 1 and (self.body or self.eyes):
            yield from self._styled_lines(quiet, end, on, off, same_as_above)
        else:
            for row in self.modules:
                # bytes() of a row of modules is a zero or one for each.
                bits = bytes(row).replace(b"\1", on).replace(b"\0", off)
                yield scanline(quiet + bits + end) + repeats
        yield from border_rows()

    def _styled_lines(self, quiet, end, on, off, up):
        """Cache module tiles by corner pattern, streaming one module row at a time."""
        box = self.box_size
        light, dark = off[:1], on[:1]
        blank, solid = (off,) * box, (on,) * box
        tiles = {}
        shape = self.body
        # Reverse the top-left eye vertically for both opposite corners.
        eyes = mirrored = ()
        if self.eyes:
            table = bytes.maketrans(b"01", light + dark)
            eyes = tuple(
                f"{bits:0{7 * box}b}".encode().translate(table)
                for bits in self.eyes.bit_rows(box)
            )
            mirrored = eyes[::-1]
        for y, row in enumerate(self.modules):
            top = y < 7
            bottom = y >= self.width - 7
            start = 7 if eyes and (top or bottom) else 0
            stop = self.width - 7 if eyes and top else self.width
            parts = []
            i = (y if top else y - self.width + 7) * box
            if start:
                parts.append((eyes if top else mirrored)[i : i + box])
            for x in range(start, stop):
                if not row[x]:
                    parts.append(blank)
                elif not shape or self.is_eye(y, x):
                    parts.append(solid)
                else:
                    corners = shape.corners(
                        y > 0 and self.modules[y - 1][x],
                        x + 1 < self.width and row[x + 1],
                        y + 1 < self.width and self.modules[y + 1][x],
                        x > 0 and row[x - 1],
                    )
                    if corners not in tiles:
                        tiles[corners] = tuple(
                            light * a + dark * (b - a) + light * (box - b)
                            for a, b in shape.spans(box, corners)
                        )
                    parts.append(tiles[corners])
            if eyes and top:
                parts.append(mirrored[i : i + box])
            previous = None
            for pieces in zip(*parts, strict=True):
                line = b"".join(pieces)
                if line == previous:
                    yield up
                else:
                    yield b"\0" + int(quiet + line + end, 2).to_bytes(
                        len(up) - 1, "big"
                    )
                    previous = line


# The name from when this needed the pypng library.
PyPNGImage = PngImage
