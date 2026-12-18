"""
PNG output written with the standard library only (zlib and struct).

QR codes need just two colors, so the image is a 1-bit PNG: greyscale for
black on white, and a two-entry palette for anything else.
"""

import struct
import zlib
from pathlib import Path

from qrcode.image.base import BaseImage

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
    if name.startswith("#") and len(name) in (4, 7):
        digits = name[1:] if len(name) == 7 else "".join(c * 2 for c in name[1:])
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


class PurePngImage(BaseImage):
    """
    PNG image builder which needs no third party library.
    """

    kind = "PNG"
    allowed_kinds = ("PNG",)
    needs_drawrect = False
    accepted_options = frozenset({"fill_color", "back_color"})
    # The zlib level, 0 to 9. Level 9 takes several times as long to make a
    # file which is mostly a few percent smaller. Level 1 is twice as fast.
    compress_level = 6

    def new_image(self, fill_color="black", back_color="white"):
        self.fill_color = to_rgba(fill_color)
        self.back_color = to_rgba(back_color)
        # Black on white is the common case, and greyscale needs no palette.
        self.greyscale = (self.fill_color, self.back_color) == (BLACK, WHITE)

    def drawrect(self, row, col):
        """
        Not used.
        """

    def save(self, stream, kind=None):
        data = self.to_bytes()
        if isinstance(stream, (str, Path)):
            Path(stream).write_bytes(data)
        else:
            stream.write(data)

    def to_bytes(self) -> bytes:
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
        pixels = zlib.compress(self.scanlines(), self.compress_level)
        return b"".join(
            (
                b"\x89PNG\r\n\x1a\n",
                chunk(b"IHDR", header),
                color_chunks,
                chunk(b"IDAT", pixels),
                chunk(b"IEND", b""),
            )
        )

    def scanlines(self) -> bytes:
        """
        The image rows, one bit per pixel, each prefixed by its filter type.

        A module is ``box_size`` pixels tall, so most rows are a copy of the
        row above. Only the first row of each module is written out, with
        filter type 0. The rest use filter type 2 ("Up"), which stores each
        byte as its difference from the byte above: here, all zeros. zlib
        gets through those runs of zeros several times faster than it finds
        the repeats of a row written out in full.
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
        # A row of border modules, then more of the same.
        border = [scanline(light * (row_bytes * 8))][: self.border]
        border += [same_as_above] * (self.border - 1)
        rows = [
            # bytes() of a row of modules is a \0 or \1 for each.
            scanline(quiet + bytes(row).replace(b"\1", on).replace(b"\0", off) + end)
            for row in self.modules
        ]
        # Joining the first pixel row of each module row puts the other
        # pixel rows between them. The empty last item adds them at the end.
        return (same_as_above * (box - 1)).join((*border, *rows, *border, b""))


# The name from when this needed the pypng library.
PyPNGImage = PurePngImage
