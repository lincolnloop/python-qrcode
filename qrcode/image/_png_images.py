"""PNG artwork reader and scanline compositor."""

import re
import struct
import zlib
from contextlib import suppress
from functools import lru_cache

from qrcode.image.styles.embedded import MAX_ARTWORK_BYTES, eight_bit, logo_box

# Reading a pixel here takes far longer than it does in Pillow, and artwork
# is drawn smaller than this.
_MAX_PIXELS = 1024 * 1024
_MAX_SIDE = 16384


def _check_size(w, h):
    if not w or not h or w * h > _MAX_PIXELS or max(w, h) > _MAX_SIDE:
        raise ValueError(
            f"Invalid PNG artwork size (was {w} x {h}, expected at most "
            f"{_MAX_PIXELS:,} pixels and {_MAX_SIDE:,} a side). Use a smaller image."
        )


def _pillow_rows(image):
    """RGBA rows of a Pillow image, which has its pixels decoded already."""
    w, h = image.size
    _check_size(w, h)
    data = eight_bit(image).convert("RGBA").tobytes()
    stride = 4 * w
    return [data[y : y + stride] for y in range(0, len(data), stride)]


def _source(image, path):
    if image is None and hasattr(path, "read"):
        image = path
    if image is None:
        with open(path, "rb") as f:  # noqa: PTH123
            data = f.read(MAX_ARTWORK_BYTES + 1)
    elif isinstance(image, (bytes, bytearray, memoryview)):
        data = bytes(image)
    elif hasattr(image, "read"):
        if getattr(image, "seekable", lambda: False)():
            pos = image.tell()
            try:
                image.seek(0)
                data = image.read(MAX_ARTWORK_BYTES + 1)
            finally:
                image.seek(pos)
        else:
            data = image.read(MAX_ARTWORK_BYTES + 1)
    else:
        raise TypeError("Expected PNG bytes, a binary stream or a Pillow image")
    if not isinstance(data, bytes) or len(data) > MAX_ARTWORK_BYTES:
        raise ValueError("Expected binary PNG data up to 16 MiB")
    return data


def _chunks(data):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected PNG artwork. Use SVG or Pillow for other formats.")
    pos = 8
    while pos + 12 <= len(data):
        n, tag = struct.unpack_from(">I4s", data, pos)
        end = pos + 8 + n
        if end + 4 > len(data) or zlib.crc32(data[pos + 4 : end]) != int.from_bytes(
            data[end : end + 4], "big"
        ):
            raise ValueError("Corrupt PNG chunk")
        yield tag, data[pos + 8 : end]
        pos = end + 4
        if tag == b"IEND" and not n and pos == len(data):
            return
    raise ValueError("Incomplete PNG")


_ZERO_RUN = re.compile(rb"\x00{32,}")
_ADAM7 = (
    (0, 0, 8, 8),
    (4, 0, 8, 8),
    (0, 4, 4, 8),
    (2, 0, 4, 4),
    (0, 2, 2, 4),
    (1, 0, 2, 2),
    (0, 1, 1, 2),
)


def _paeth(row, prev, step, start, stop):
    for i in range(start, stop):
        left = row[i - step] if i >= step else 0
        up = prev[i]
        corner = prev[i - step] if i >= step else 0
        if left == corner:
            pred = up
        elif up == corner:
            pred = left
        else:
            a, b = abs(up - corner), abs(left - corner)
            c = abs(left + up - 2 * corner)
            pred = left if a <= b and a <= c else up if b <= c else corner
        row[i] = (row[i] + pred) & 255


def _unfilter(data, prev, step, kind):
    if kind == 0:
        return data
    if kind == 2:
        # Up adds bytes modulo 256. Pad each byte so carries stay in its lane.
        if data.count(0) == len(data):
            return prev
        padded = bytearray(2 * len(data))
        padded[::2] = data
        delta = int.from_bytes(padded, "little")
        padded[::2] = prev
        return (delta + int.from_bytes(padded, "little")).to_bytes(
            len(padded), "little"
        )[::2]
    row = bytearray(data)
    if kind == 1:
        for i in range(step, len(row)):
            row[i] = (row[i] + row[i - step]) & 255
    elif kind == 3:
        for i, val in enumerate(row):
            left = row[i - step] if i >= step else 0
            row[i] = (val + (left + prev[i]) // 2) & 255
    elif kind == 4:
        # Where the upper and upper-left bytes match, Paeth chooses left.
        # With zero residuals this repeats the preceding pixel. Find whole
        # runs at once, even if the runs start partway through a pixel.
        above = int.from_bytes(prev, "big")
        changes = above ^ (above >> (8 * step))
        active = (changes | int.from_bytes(data, "big")).to_bytes(len(data), "big")
        start = 0
        for match in _ZERO_RUN.finditer(active, step):
            lo, hi = match.span()
            _paeth(row, prev, step, start, lo)
            left = row[lo - step : lo]
            row[lo:hi] = (left * ((hi - lo + step - 1) // step))[: hi - lo]
            start = hi
        _paeth(row, prev, step, start, len(row))
    else:
        raise ValueError("Invalid PNG filter")
    return bytes(row)


def _passes(w, h, bits, interlace):
    for x, y, dx, dy in _ADAM7 if interlace else ((0, 0, 1, 1),):
        width = len(range(x, w, dx))
        if width and y < h:
            yield x, dx, range(y, h, dy), width, (width * bits + 7) // 8


def _rgba16(row, channels, transparent):
    # 65535 = 255 * 257. Round to the nearest 8-bit level, including alpha.
    samples = bytes((n + 128) // 257 for (n,) in struct.iter_unpack(">H", row))
    if channels == 4:
        return samples
    width = len(samples) // channels
    buf = bytearray(4 * width)
    for c in range(3):
        buf[c::4] = samples[c::3] if channels == 3 else samples[::channels]
    if channels == 2:
        buf[3::4] = samples[1::2]
    elif transparent:
        # Distinct 16-bit colours can round to the same 8-bit colour.
        step = channels * 2
        buf[3::4] = bytes(
            0 if row[i : i + step] == transparent else 255
            for i in range(0, len(row), step)
        )
    else:
        buf[3::4] = b"\xff" * width
    return bytes(buf)


def _orientation(exif):
    """
    Return the orientation in EXIF data, from 1 (upright) to 8. Corrupt data
    is no reason to refuse the image, so it counts as upright.
    """
    exif = exif.removeprefix(b"Exif\0\0")
    order = {b"II*\0": "<", b"MM\0*": ">"}.get(exif[:4])
    if order:
        with suppress(struct.error):
            (start,) = struct.unpack_from(order + "I", exif, 4)
            (count,) = struct.unpack_from(order + "H", exif, start)
            for entry in range(start + 2, start + 2 + 12 * count, 12):
                tag, kind, _, value = struct.unpack_from(order + "HHIH", exif, entry)
                # The orientation is a "short", a 16-bit number.
                if tag == 0x0112 and kind == 3 and 1 <= value <= 8:
                    return value
    return 1


def _upright(rows, orientation):
    """Turn RGBA rows the way up which an EXIF orientation says."""
    if orientation in (3, 4, 6, 7):
        rows = rows[::-1]
    if orientation in (2, 3, 7, 8):
        rows = [memoryview(row).cast("I")[::-1].tobytes() for row in rows]
    if orientation > 4:
        # Swap the rows and the columns.
        width = len(rows[0]) // 4
        pixels = memoryview(b"".join(rows)).cast("I")
        rows = [pixels[x::width].tobytes() for x in range(width)]
    return rows


def decode(image, path):
    if image is not None and hasattr(image, "getbands"):
        return _pillow_rows(image)
    chunks = _chunks(_source(image, path))
    tag, header = next(chunks)
    if tag != b"IHDR" or len(header) != 13:
        raise ValueError("Invalid PNG header")
    w, h, depth, mode, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", header
    )
    _check_size(w, h)
    depths = {0: (1, 2, 4, 8, 16), 2: (8, 16), 3: (1, 2, 4, 8), 4: (8, 16), 6: (8, 16)}
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(mode)
    if (
        not channels
        or compression
        or filtering
        or interlace > 1
        or depth not in depths[mode]
    ):
        raise ValueError("Unsupported PNG header")
    palette = alpha = exif = b""
    packed = bytearray()
    for tag, payload in chunks:
        if tag == b"IDAT":
            packed.extend(payload)
        elif tag == b"PLTE":
            if len(payload) % 3 or not 0 < len(payload) <= 768:
                raise ValueError("Invalid PNG palette")
            palette = payload
        elif tag == b"tRNS":
            alpha = payload
        elif tag == b"eXIf":
            exif = payload
        elif tag != b"IEND" and not tag[0] & 32:
            raise ValueError("Unsupported PNG chunk")
    bits = channels * depth
    filter_step = (bits + 7) // 8
    passes = list(_passes(w, h, bits, interlace))
    expected = sum((stride + 1) * len(ys) for _, _, ys, _, stride in passes)
    inflater = zlib.decompressobj()
    try:
        raw = inflater.decompress(packed, expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid PNG compressed data") from exc
    if len(raw) != expected or not inflater.eof or inflater.unused_data:
        raise ValueError("Incorrect PNG data length")
    if alpha and (
        (mode == 3 and len(alpha) > len(palette) // 3)
        or (mode != 3 and len(alpha) != {0: 2, 2: 6}.get(mode))
    ):
        raise ValueError("Invalid PNG transparency")
    limit = (1 << depth) - 1
    if mode == 3:
        colors = [
            palette[i : i + 3] + bytes([alpha[i // 3] if i // 3 < len(alpha) else 255])
            for i in range(0, len(palette), 3)
        ]
    elif mode == 0 and depth < 16:
        clear = int.from_bytes(alpha, "big") if alpha else -1
        colors = [
            bytes([255 * i // limit] * 3 + [0 if i == clear else 255])
            for i in range(limit + 1)
        ]

    def expand(row, w):
        if depth == 16:
            return _rgba16(row, channels, alpha)
        if mode in (0, 3):
            indices = (
                row
                if depth == 8
                else (
                    (row[x * depth // 8] >> (8 - depth - x * depth % 8)) & limit
                    for x in range(w)
                )
            )
            try:
                rgba = b"".join(map(colors.__getitem__, indices))
            except IndexError as exc:
                raise ValueError("Missing PNG palette entry") from exc
        elif mode == 6:
            rgba = row
        else:
            buf = bytearray(w * 4)
            for c in range(3):
                buf[c::4] = row[c::3] if mode == 2 else row[::2]
            if mode == 4:
                buf[3::4] = row[1::2]
            elif alpha:
                buf[3::4] = bytes(
                    0 if row[x : x + 3] == alpha[1::2] else 255
                    for x in range(0, len(row), 3)
                )
            else:
                buf[3::4] = b"\xff" * w
            rgba = bytes(buf)
        return rgba

    rows = [bytearray(w * 4) for _ in range(h)] if interlace else []
    pos = 0
    for x, dx, ys, width, stride in passes:
        prev = bytes(stride)
        for y in ys:
            prev = _unfilter(
                raw[pos + 1 : pos + 1 + stride], prev, filter_step, raw[pos]
            )
            pos += stride + 1
            rgba = expand(prev, width)
            if interlace:
                for channel in range(4):
                    rows[y][4 * x + channel :: 4 * dx] = rgba[channel::4]
            else:
                rows.append(rgba)
    return _upright(list(map(bytes, rows)), _orientation(exif))


def _axis(src, dst):
    for x in range(dst):
        pos = max(0, min(src - 1, (x + 0.5) * src / dst - 0.5))
        i = int(pos)
        yield i, min(i + 1, src - 1), round((pos - i) * 256)


def _opaque_resize(rows, xs, height, offsets):
    # Pack a whole row into an integer. Each 24-bit channel has room
    # for the two 8-bit interpolation weights and rounding.
    size = len(xs) * 12
    rounding = int.from_bytes(b"\x00\x80\x00" * (4 * len(xs)), "big")

    @lru_cache(maxsize=2)
    def horizontal(row):
        if offsets:
            row = b"".join(row[x : x + 8] for x in offsets)
        pixels = [
            r << 72 | g << 48 | b << 24 | 255
            for r, g, b, _ in struct.iter_unpack("4B", row)
        ]
        return int.from_bytes(
            b"".join(
                (pixels[i] * (256 - t) + pixels[j] * t).to_bytes(12, "big")
                for i, j, t in xs
            ),
            "big",
        )

    for i, j, t in _axis(len(rows), height):
        top = horizontal(rows[i])
        bottom = horizontal(rows[j])
        result = top * (256 - t) + bottom * t + rounding
        yield result.to_bytes(size, "big")[::3]


def resize(rows, width, height):
    """Bilinear interpolation in premultiplied alpha, two source rows at a time."""
    w = len(rows[0]) // 4
    if (w, len(rows)) == (width, height):
        yield from rows
        return
    xs = list(_axis(w, width))

    offsets = None
    if w > 2 * width:
        # Bilinear reduction reads only two adjacent samples per output column.
        offsets = [4 * i for i, _, _ in xs]
        xs = [(2 * x, 2 * x + 1, t) for x, (_, _, t) in enumerate(xs)]

    if all(row[3::4].count(255) == w for row in rows):
        yield from _opaque_resize(rows, xs, height, offsets)
        return

    # Four 32-bit lanes fit a premultiplied channel and two 8-bit weights.
    @lru_cache(maxsize=2)
    def horizontal(row):
        if offsets:
            row = b"".join(row[x : x + 8] for x in offsets)
        pixels = [
            (r << 96 | g << 64 | b << 32 | 1) * a
            for r, g, b, a in struct.iter_unpack("4B", row)
        ]
        return [pixels[i] * (256 - t) + pixels[j] * t for i, j, t in xs]

    @lru_cache(maxsize=1024)
    def unpack(p):
        a = p & 0xFFFFFFFF
        if not a:
            return bytes(4)
        half = a // 2
        return bytes(
            (
                ((p >> 96) + half) // a,
                (((p >> 64) & 0xFFFFFFFF) + half) // a,
                (((p >> 32) & 0xFFFFFFFF) + half) // a,
                (a + 32768) >> 16,
            )
        )

    last = None
    for i, j, t in _axis(len(rows), height):
        key = (rows[i], rows[j], t if rows[i] != rows[j] else 0)
        if key != last:
            top, bottom = horizontal(rows[i]), horizontal(rows[j])
            result = b"".join(
                unpack(a * (256 - t) + b * t) for a, b in zip(top, bottom, strict=True)
            )
            last = key
        yield result


def _over(bg, fg, coverage=15):
    a = fg[3] * coverage
    if not a:
        return bg
    if a == 3825:
        return fg[: len(bg)]
    back = (3825 - a) * (bg[3] if len(bg) == 4 else 255)
    total = a * 255 + back
    rgb = bytes(
        (fg[i] * a * 255 + bg[i] * back + total // 2) // total for i in range(3)
    )
    return rgb if len(bg) == 3 else rgb + bytes([(total + 1912) // 3825])


def paint_rows(img):
    size = img.pixel_size
    n = img.channels
    bg = bytes(img.back_color[:n])
    edge = img.border * img.box_size
    quiet = bg * edge
    blank = bg * size
    coverage = img._coverage()
    mask = resize(img.mask, size, size) if img.mask else None
    if img.gradient:
        for row in img._gradient_lines(img.gradient):
            yield row[1:]
        return
    # The colors by coverage: of the fill, unless a mask paints instead, then
    # of any eye color.
    colors = [] if mask else [bytes(c[:n]) for c in img._shades(img.fill_color)]
    eyes = (
        [bytes(c[:n]) for c in img._shades(img.eye_color)[1:]] if img.eye_color else []
    )
    colors += eyes
    full = 15 if img.antialias else 1
    blend = lru_cache(maxsize=1024)(_over)
    previous = None
    for y in range(size):
        source = next(mask) if mask else None
        if y < edge or y >= size - edge:
            yield blank
            continue
        levels = next(coverage)
        if previous != (source, levels):
            if source is None:
                pixels = b"".join(map(colors.__getitem__, levels))
            else:
                step = 1 if img.antialias else 15
                pixels = b"".join(
                    eyes[a - full - 1]
                    if a > full
                    else blend(bg, source[4 * x : 4 * x + 4], a * step)
                    if a
                    else bg
                    for x, a in enumerate(levels, edge)
                )
            result = quiet + pixels + quiet
            previous = (source, levels)
        yield result


def scanlines(img):
    n = img.channels
    if img.logo:
        w, h = len(img.logo[0]) // 4, len(img.logo)
        _, side = logo_box(
            img.pixel_size, img.box_size, img.embedded_image_ratio, img.border
        )
        scale = side / max(w, h)
        width, height = max(1, round(w * scale)), max(1, round(h * scale))
        x0 = (img.pixel_size - width) // 2 * n
        y0 = (img.pixel_size - height) // 2
        logo = resize(img.logo, width, height)
    repeat = b"\2" + bytes(img.pixel_size * n)
    last = None
    for y, base in enumerate(paint_rows(img)):
        row = base
        if img.logo and y0 <= y < y0 + height:
            src = next(logo)
            end = x0 + width * n
            if src[3::4].count(255) == width:
                if n == 4:
                    over = src
                else:
                    rgb = bytearray(src)
                    del rgb[3::4]
                    over = bytes(rgb)
            else:
                over = b"".join(
                    _over(row[x : x + n], src[i : i + 4])
                    for x, i in zip(
                        range(x0, end, n), range(0, len(src), 4), strict=True
                    )
                )
            row = row[:x0] + over + row[end:]
        yield repeat if row == last else b"\0" + row
        last = row
