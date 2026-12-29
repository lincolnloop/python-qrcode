import io
import os
import struct
import sys
import zlib
from pathlib import Path

import pytest

import qrcode
from qrcode.image.pure import PngImage, PyPNGImage, to_rgba
from qrcode.tests.consts import UNICODE_TEXT


def read_png(data):
    """
    Decode the 1-bit and 4-bit PNGs written by PngImage, checking every CRC.
    """
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    chunks, pos = {}, 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag, body = data[pos + 4 : pos + 8], data[pos + 8 : pos + 8 + length]
        (crc,) = struct.unpack(">I", data[pos + 8 + length : pos + 12 + length])
        assert crc == zlib.crc32(tag + body)
        assert tag not in chunks
        chunks[tag] = body
        pos += 12 + length
    assert pos == len(data)
    assert next(iter(chunks)) == b"IHDR"
    assert list(chunks)[-2:] == [b"IDAT", b"IEND"]
    width, height, depth, color_type, *_ = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
    assert depth in (1, 4)
    raw = zlib.decompress(chunks[b"IDAT"])
    stride = (width * depth + 7) // 8 + 1
    assert len(raw) == stride * height
    rows, filters = [], []
    above = bytes(stride - 1)
    for y in range(height):
        filter_type = raw[y * stride]
        line = raw[y * stride + 1 : (y + 1) * stride]
        assert filter_type in (0, 2)
        if filter_type == 2:
            # "Up": each byte is the difference from the byte above it.
            line = bytes((a + b) % 256 for a, b in zip(line, above, strict=True))
        if depth == 4:
            rows.append([int(digit, 16) for digit in line.hex()[:width]])
        else:
            bits = "".join(f"{byte:08b}" for byte in line)
            rows.append([int(bit) for bit in bits[:width]])
        above = line
        filters.append(filter_type)
    return color_type, chunks, rows, filters


def expected_rows(qr, dark, light):
    size = qr.modules_count + qr.border * 2
    grid = [[light] * size for _ in range(size)]
    for r, row in enumerate(qr.modules):
        for c, module in enumerate(row):
            if module:
                grid[r + qr.border][c + qr.border] = dark
    return [
        [value for value in row for _ in range(qr.box_size)]
        for row in grid
        for _ in range(qr.box_size)
    ]


def expected_filters(qr):
    """
    Only the first pixel row of each module row is written out in full, and
    in the border only the first pixel row of all.
    """
    box = qr.box_size
    border = ([0] + [2] * (qr.border * box - 1))[: qr.border * box]
    return border + ([0] + [2] * (box - 1)) * qr.modules_count + border


@pytest.mark.parametrize(
    ("version", "box_size", "border"),
    [
        (None, 1, 0),
        (None, 1, 1),
        (None, 1, 4),
        (None, 2, 1),
        (None, 3, 2),
        (None, 7, 0),
        (None, 8, 4),
        (None, 10, 4),
        (1, 10, 0),
        (1, 13, 5),
        (40, 1, 0),
        (40, 2, 4),
    ],
)
def test_black_on_white_is_greyscale(version, box_size, border):
    qr = qrcode.QRCode(version=version, box_size=box_size, border=border)
    qr.add_data(UNICODE_TEXT)
    data = qr.make_image(image_factory=PngImage).to_bytes()

    color_type, chunks, rows, filters = read_png(data)
    assert color_type == 0
    assert b"PLTE" not in chunks
    assert rows == expected_rows(qr, dark=0, light=1)
    assert filters == expected_filters(qr)


@pytest.mark.parametrize(
    ("fill_color", "back_color", "palette", "alpha"),
    [
        ("#f00", "white", b"\xff\xff\xff\xff\x00\x00", None),
        ((0, 0, 255), "#00ff00", b"\x00\xff\x00\x00\x00\xff", None),
        ("white", "black", b"\x00\x00\x00\xff\xff\xff", None),
        ("black", "transparent", b"\xff\xff\xff\x00\x00\x00", b"\x00\xff"),
        ((1, 2, 3, 128), "white", b"\xff\xff\xff\x01\x02\x03", b"\xff\x80"),
    ],
)
@pytest.mark.parametrize(("box_size", "border"), [(1, 0), (2, 4), (9, 1)])
def test_colors_use_a_palette(fill_color, back_color, palette, alpha, box_size, border):
    qr = qrcode.QRCode(box_size=box_size, border=border)
    qr.add_data("colors")
    img = qr.make_image(
        image_factory=PngImage, fill_color=fill_color, back_color=back_color
    )

    color_type, chunks, rows, filters = read_png(img.to_bytes())
    assert color_type == 3
    assert chunks[b"PLTE"] == palette
    assert chunks.get(b"tRNS") == alpha
    assert rows == expected_rows(qr, dark=1, light=0)
    assert filters == expected_filters(qr)


@pytest.mark.parametrize("compress_level", [0, 1, 9])
def test_compress_level(compress_level):
    class Compressed(PngImage):
        pass

    Compressed.compress_level = compress_level
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)

    data = qr.make_image(image_factory=Compressed).to_bytes()
    img = qr.make_image(image_factory=PngImage, compress_level=compress_level)
    assert img.to_bytes() == data
    _, chunks, rows, _ = read_png(data)
    assert zlib.decompress(chunks[b"IDAT"]) == img.scanlines()
    assert img.compress_level == compress_level
    assert qr.make_image(image_factory=PngImage).compress_level == 6
    assert rows == expected_rows(qr, dark=0, light=1)


def test_streamed_png_spans_multiple_uncompressed_blocks(monkeypatch):
    qr = qrcode.QRCode(version=15)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PngImage, compress_level=0)
    expected = img.scanlines()
    monkeypatch.setattr(img, "scanlines", lambda: pytest.fail("Buffered whole image"))

    _, chunks, _, _ = read_png(img.to_bytes())
    assert len(chunks[b"IDAT"]) >= len(expected) > 65535
    assert zlib.decompress(chunks[b"IDAT"]) == expected


@pytest.mark.parametrize("level", [-1, 10, 1.0, True, "6"])
def test_invalid_compress_level(level):
    with pytest.raises(ValueError, match="compress_level"):
        qrcode.QRCode().make_image(image_factory=PngImage, compress_level=level)


@pytest.mark.parametrize(
    "color",
    [
        "#12345",
        (1, 2),
        (0, 0, 256),
        "not a color",
        123,
        None,
        (1.5, 0, 0),
        (0, 0, 0, 128.5),
        (True, 0, 0),
        ("255", 0, 0),
    ],
)
def test_invalid_colors(color):
    with pytest.raises(ValueError):
        to_rgba(color)


def test_color_of_other_whole_numbers():
    class Whole:
        """An integer which isn't an int, like those from numpy."""

        def __index__(self):
            return 200

    assert to_rgba([Whole(), 0, 0]) == (200, 0, 0, 255)


def test_color_names_need_pillow(monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)
    with pytest.raises(ValueError, match="install Pillow"):
        to_rgba("red")


def test_color_names_with_pillow():
    pytest.importorskip("PIL")
    assert to_rgba("red") == (255, 0, 0, 255)


@pytest.mark.parametrize(
    ("fill_color", "back_color"),
    [
        ("black", "white"),
        ("white", "black"),
        ("#123456", "#fedcba"),
        ("black", "transparent"),
    ],
)
@pytest.mark.parametrize(
    ("version", "box_size", "border"),
    [(None, 1, 0), (None, 1, 4), (None, 3, 0), (None, 10, 4), (1, 33, 2), (40, 4, 1)],
)
def test_pillow_reads_the_same_pixels(
    fill_color, back_color, version, box_size, border
):
    Image = pytest.importorskip("PIL.Image")
    pil = pytest.importorskip("qrcode.image.pil")
    qr = qrcode.QRCode(version=version, box_size=box_size, border=border)
    qr.add_data(UNICODE_TEXT)
    colors = {"fill_color": fill_color, "back_color": back_color}
    data = qr.make_image(image_factory=PngImage, **colors).to_bytes()
    pil_data = io.BytesIO()
    qr.make_image(image_factory=pil.PilImage, **colors).save(pil_data)

    ours, theirs = Image.open(io.BytesIO(data)), Image.open(pil_data)
    assert ours.size == theirs.size
    if (fill_color, back_color) == ("black", "white"):
        assert ours.mode == theirs.mode == "1"

    def on_red(image):
        # The color of a fully transparent pixel is not seen, and differs.
        red = Image.new("RGBA", image.size, "red")
        return Image.alpha_composite(red, image.convert("RGBA")).tobytes()

    assert on_red(ours) == on_red(theirs)


def test_old_name():
    assert PyPNGImage is PngImage


@pytest.mark.parametrize("path_type", [str, Path])
def test_save_to_path(tmp_path, path_type):
    img = qrcode.make(UNICODE_TEXT, image_factory=PngImage)
    expected = io.BytesIO()
    img.save(expected)

    output_path = tmp_path / "qrcode.png"
    img.save(path_type(output_path))

    assert output_path.read_bytes() == expected.getvalue()


def test_save_to_pathlike_and_kind_validation(tmp_path):
    class CustomPath:
        def __init__(self, path):
            self._path = path

        def __fspath__(self):
            return str(self._path)

    class BytesPath:
        def __init__(self, path):
            self._path = path

        def __fspath__(self):
            return os.fsencode(self._path)

    img = qrcode.make("test", image_factory=PngImage)
    assert img.modules_count == img.width

    out = tmp_path / "custom.png"
    img.save(CustomPath(out), format="png")
    assert out.read_bytes() == img.to_bytes(format="PNG")
    assert img.to_bytes("png") == img.to_bytes()

    bytes_out = tmp_path / "bytes.png"
    img.save(BytesPath(bytes_out))
    assert bytes_out.read_bytes() == img.to_bytes()

    with pytest.raises(ValueError, match="Cannot set PngImage type to JPEG"):
        img.save(out, format="JPEG")
    with pytest.raises(ValueError, match="Cannot set PngImage type to JPEG"):
        img.to_bytes(format="JPEG")


def test_pure_png_subclass_with_no_arg_to_bytes(tmp_path):
    class CustomPng(PngImage):
        def to_bytes(self) -> bytes:
            return b"custom-png"

    img = qrcode.make("test", image_factory=CustomPng)
    out = tmp_path / "sub.png"
    img.save(out)
    assert out.read_bytes() == b"custom-png"


@pytest.mark.parametrize("name", ["code.pdf", "code.svg", "code.JPG"])
def test_save_refuses_other_format_suffix(tmp_path, name):
    img = qrcode.make("test", image_factory=PngImage)
    out = tmp_path / name
    with pytest.raises(ValueError, match="PngImage only writes PNG"):
        img.save(out)
    assert not out.exists()
    # An explicit format saves under any name.
    img.save(out, format="PNG")
    assert out.read_bytes() == img.to_bytes()


@pytest.mark.parametrize("name", ["code", "code.qr", "code.PNG"])
def test_save_png_suffixes(tmp_path, name):
    img = qrcode.make("test", image_factory=PngImage)
    img.save(tmp_path / name)
    assert (tmp_path / name).read_bytes() == img.to_bytes()


@pytest.mark.parametrize("box", [2, 3, 5, 7, 10, 13])
@pytest.mark.parametrize("border", [0, 2])
def test_antialias_depth_and_coverage(box, border):
    qr = qrcode.QRCode(box_size=box, border=border, image_factory="png")
    qr.add_data("edges")
    options = {"body": "rounded", "eye": "leaf", "eye_center": "circle"}
    image = qr.make_image(**options)
    kind, chunks, rows, filters = read_png(image.to_bytes())
    assert kind == 0
    assert chunks[b"IHDR"][8] == 4
    assert b"PLTE" not in chunks
    assert zlib.decompress(chunks[b"IDAT"]) == image.scanlines()
    assert any(0 < p < 15 for line in rows for p in line)
    assert all(len(line) == image.pixel_size for line in rows)
    if border:
        assert all(p == 15 for line in rows[: border * box] for p in line)
        assert 2 in filters
    sharp = qr.make_image(antialias=False, **options)
    assert sharp.to_bytes()[24] == 1
    assert image.to_bytes() == qr.make_image(antialias=True, **options).to_bytes()


@pytest.mark.parametrize(
    "options",
    [{}, {"body": "square"}, {"eye_center": "square"}, {"body": "gapped-square"}],
)
def test_pixel_aligned_shapes_stay_one_bit(options):
    qr = qrcode.QRCode(image_factory="png", box_size=10)
    qr.add_data("sharp")
    data = qr.make_image(**options).to_bytes()
    assert data[24] == 1
    assert data == qr.make_image(antialias=False, **options).to_bytes()


def test_antialias_uses_premultiplied_colors():
    qr = qrcode.QRCode(image_factory="png", box_size=7)
    qr.add_data("alpha")
    fill = (12, 34, 56, 180)
    data = qr.make_image(
        body="circle", fill_color=fill, back_color="transparent"
    ).to_bytes()
    kind, chunks, rows, _ = read_png(data)
    assert kind == 3
    assert chunks[b"PLTE"] == b"\xff\xff\xff" + bytes(fill[:3]) * 15
    assert chunks[b"tRNS"] == bytes(range(0, 181, 12))
    assert any(0 < pixel < 15 for row in rows for pixel in row)
    data = qr.make_image(
        eye="leaf", back_color=(255, 0, 0, 128), fill_color=(0, 0, 255, 64)
    ).to_bytes()
    _, chunks, _, _ = read_png(data)
    # Index 10 is 2/3 foreground coverage, with half the background opacity.
    assert chunks[b"PLTE"][30:33] == bytes((128, 0, 128))
    assert chunks[b"tRNS"][10] == 85


def test_antialias_requires_boolean():
    with pytest.raises(TypeError, match="antialias"):
        qrcode.make("test", image_factory="png", antialias="false")
