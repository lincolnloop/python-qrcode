import io
import struct
import zlib
from pathlib import Path

import pytest

import qrcode
from qrcode.image._png_images import decode, resize
from qrcode.image.pure import chunk
from qrcode.image.styles.colormasks import HorizontalGradientColorMask, ImageColorMask

LOGO = Path(__file__).resolve().parents[2] / "docs/assets/images/logo.png"


def artwork(
    w=2,
    h=1,
    raw=b"\0\xff\x00\x00\xff\x00\xff\x00\x00",
    depth=8,
    interlace=0,
    mode=6,
    transparent=None,
):
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, mode, 0, 0, interlace))
        + (chunk(b"tRNS", transparent) if transparent else b"")
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def make(**options):
    return qrcode.make(
        "data", image_factory="png", error_correction="H", box_size=4, **options
    )


def test_transparent_edges():
    rows = decode(artwork(), None)
    assert next(resize(rows, 3, 1))[:8] == bytes([255, 0, 0, 255, 255, 0, 0, 128])
    qr = make(
        embedded_image=artwork(), back_color="transparent", fill_color="transparent"
    )
    rows = decode(qr.to_bytes(), None)
    pixels = [
        (x, y) for y, row in enumerate(rows) for x, a in enumerate(row[3::4]) if a
    ]
    assert max(y for x, y in pixels) - min(y for x, y in pixels) + 1 == 10
    assert all(rows[y][4 * x : 4 * x + 3] == bytes([255, 0, 0]) for x, y in pixels)


def test_logo_size_does_not_grow_with_the_border():
    def logo_rows(border):
        qr = make(embedded_image=artwork(), back_color="transparent", border=border)
        rows = decode(qr.to_bytes(), None)
        return sum(1 for row in rows if bytes([255, 0, 0, 255]) in row)

    assert logo_rows(0) == logo_rows(4) == logo_rows(12) == 10


def test_mask_and_logo():
    src = io.BytesIO(artwork(1, 1, b"\0\x00\x10\x20\xff"))
    src.seek(5)
    img = make(
        body="rounded",
        eye="leaf",
        color_mask=ImageColorMask(color_mask_image=src),
        embedded_image_path=LOGO,
    )
    assert src.tell() == 5
    assert img.to_bytes() == img.to_bytes()
    rows = decode(img.to_bytes(), None)
    assert rows[0] == b"\xff" * len(rows[0])
    assert rows[30][18 * 4 : 19 * 4] == bytes([0, 16, 32, 255])
    assert (
        img.to_bytes()
        != make(
            body="rounded", eye="leaf", color_mask=ImageColorMask(color_mask_image=src)
        ).to_bytes()
    )


def test_gradient_logo():
    plain = make(color_mask=HorizontalGradientColorMask()).to_bytes()
    logo = make(
        color_mask=HorizontalGradientColorMask(), embedded_image=LOGO.read_bytes()
    ).to_bytes()
    a, b = decode(plain, None), decode(logo, None)
    assert a[:38] == b[:38]
    assert a != b


def test_warning():
    with pytest.warns(UserWarning, match="error correction"):
        qrcode.make("QR", image_factory="png", embedded_image=artwork())


@pytest.mark.parametrize(
    "data",
    [
        b"bad",
        artwork()[:-1],
        artwork()[:-1] + b"x",
        artwork(w=999999),
        artwork(w=0),
        artwork(depth=16),  # truncated RGBA samples
        artwork(depth=16, mode=3, raw=bytes(5)),
        artwork(depth=12),
        artwork(interlace=1),
        artwork(interlace=2),
        artwork(raw=b"\0" * 100000),
        artwork(raw=b"\x05" + bytes(8)),
        artwork(raw=b""),
    ],
)
def test_invalid(data):
    with pytest.raises(ValueError):
        make(embedded_image=data)


@pytest.mark.parametrize("mode", ["1", "L", "LA", "P", "RGB", "RGBA"])
def test_decode(mode):
    Image = pytest.importorskip("PIL.Image")
    with Image.open(LOGO) as source:
        img = source.resize((53, 37)).convert(mode)
        img.info.clear()
        buf = io.BytesIO()
        kwargs = {}
        if mode == "P":
            kwargs = {"bits": 4, "transparency": bytes(range(16))}
        elif mode == "L":
            kwargs = {"transparency": 255}
        elif mode == "RGB":
            kwargs = {"transparency": (255, 255, 255)}
        img.save(buf, format="PNG", **kwargs)
    assert b"".join(decode(buf, None)) == Image.open(buf).convert("RGBA").tobytes()


def test_opaque_resize():
    Image = pytest.importorskip("PIL.Image")
    with Image.open(LOGO) as source:
        rgb = source.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
    rows = decode(buf, None)
    pixels = b"".join(resize(rows, 301, 277))
    expected = (
        rgb.resize((301, 277), Image.Resampling.BILINEAR).convert("RGBA").tobytes()
    )
    assert max(abs(a - b) for a, b in zip(pixels, expected, strict=True)) <= 2


@pytest.mark.parametrize(
    ("width", "height"), [(1, 1), (1, 12), (3, 2), (9, 11), (37, 29)]
)
def test_adam7(width, height):
    # Pass numbers over one 8-by-8 block, independent of the reader's strides.
    pattern = (
        "16462646",
        "77777777",
        "56565656",
        "77777777",
        "36463646",
        "77777777",
        "56565656",
        "77777777",
    )
    rows = [
        bytes((i * 37 + y * 23) % 256 for i in range(4 * width)) for y in range(height)
    ]
    raw = bytearray()
    for number in "1234567":
        prev = None
        for y, row in enumerate(rows):
            line = b"".join(
                row[x * 4 : x * 4 + 4]
                for x in range(width)
                if pattern[y % 8][x % 8] == number
            )
            if not line:
                continue
            # Up must restart from a zero row in each pass.
            raw.append(2)
            raw.extend(
                (v - b) & 255
                for v, b in zip(line, prev or bytes(len(line)), strict=True)
            )
            prev = line
    interlaced = artwork(width, height, raw, interlace=1)
    normal = artwork(width, height, b"".join(b"\0" + row for row in rows))
    assert decode(interlaced, None) == rows

    def render(data):
        return make(
            embedded_image=data, color_mask=ImageColorMask(color_mask_image=data)
        ).to_bytes()

    assert render(interlaced) == render(normal)


def test_adam7_packed_palette():
    # A 3x3 image has data in passes 1, 4, 5, 6 and 7. Each row is padded.
    raw = b"\x00\x80\x00\x00\x00\xc0\x00\x00\x00\x80\x00\x40"
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 3, 1, 3, 0, 0, 1))
        + chunk(b"PLTE", bytes([10, 20, 30, 100, 120, 140]))
        + chunk(b"tRNS", bytes([0]))
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )
    a, b = bytes([10, 20, 30, 0]), bytes([100, 120, 140, 255])
    assert decode(png, None) == [b + a + a, a + b + a, b + b + b]


@pytest.mark.parametrize("step", [1, 2, 3, 4, 6, 8])
def test_paeth_runs(step):
    from qrcode.image._png_images import _unfilter

    # Zero residuals at unaligned offsets surrounded by high-contrast bytes.
    prev = (
        bytes(range(80))
        + bytes([255, 7, 29, 1, 57, 0, 11, 2][:step]) * 100
        + bytes(range(128))
    )
    data = bytes(range(39)) + bytes(len(prev) - 98) + bytes(range(59))
    expected = bytearray()
    for i, v in enumerate(data):
        left = expected[i - step] if i >= step else 0
        up = prev[i]
        corner = prev[i - step] if i >= step else 0
        p = left + up - corner
        pred = min((left, up, corner), key=lambda x, p=p: abs(x - p))
        expected.append((pred + v) % 256)
    assert _unfilter(data, prev, step, 4) == expected


@pytest.mark.parametrize(("mode", "channels"), [(0, 1), (2, 3), (4, 2), (6, 4)])
@pytest.mark.parametrize("interlace", [0, 1])
def test_16bit_artwork(mode, channels, interlace):
    # Nine pixels wide so Adam7's final horizontal pass also uses Sub.
    values = (0, 128, 129, 32767, 32768, 65406, 65407, 65535)
    pixels = [
        tuple(values[(x + c) % len(values)] for c in range(channels)) for x in range(9)
    ]
    passes = ((0, 8), (4,), (2, 6), (1, 3, 5, 7)) if interlace else (range(9),)
    raw = bytearray()
    for indices in passes:
        raw.append(1)
        prev = bytes(2 * channels)
        for x in indices:
            pixel = struct.pack(f">{channels}H", *pixels[x])
            raw.extend((v - b) & 255 for v, b in zip(pixel, prev, strict=True))
            prev = pixel
    source = artwork(9, 1, raw, depth=16, interlace=interlace, mode=mode)
    expected = bytearray()
    for pixel in pixels:
        rgb = pixel[:3] if channels >= 3 else pixel[:1] * 3
        alpha = pixel[-1] if channels in (2, 4) else 65535
        expected.extend(round(v * 255 / 65535) for v in (*rgb, alpha))
    assert decode(source, None) == [bytes(expected)]

    def render(data):
        return make(
            embedded_image=data, color_mask=ImageColorMask(color_mask_image=data)
        ).to_bytes()

    result = render(source)
    assert result[24] == 8
    assert result == render(artwork(9, 1, b"\0" + expected))


@pytest.mark.parametrize(("mode", "channels"), [(0, 1), (2, 3)])
def test_16bit_transparency_uses_exact_samples(mode, channels):
    key = b"\x12\x34" * channels
    near = key[:-1] + b"\x35"
    src = artwork(raw=b"\0" + key + near, mode=mode, depth=16, transparent=key)
    assert decode(src, None) == [bytes([18, 18, 18, 0, 18, 18, 18, 255])]


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "P", "CMYK"])
def test_pillow_image(mode):
    Image = pytest.importorskip("PIL.Image")
    with Image.open(LOGO) as source:
        img = source.resize((53, 37)).convert(mode)
    expected = img.convert("RGBA").tobytes()
    assert b"".join(decode(img, None)) == expected
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, format="PNG")
    assert (
        make(
            embedded_image=img, color_mask=ImageColorMask(color_mask_image=img)
        ).to_bytes()
        == make(
            embedded_image=buf, color_mask=ImageColorMask(color_mask_image=buf)
        ).to_bytes()
    )


@pytest.mark.parametrize("factory", ["pil", "png"])
@pytest.mark.parametrize("mode", ["I;16", "I;16B"])
@pytest.mark.parametrize("transparent", [None, 0, 65535])
def test_pillow_image_16bit_grey(factory, mode, transparent):
    """Pillow clips 16-bit greys to white, where they should be scaled."""
    Image = pytest.importorskip("PIL.Image")
    levels = [x * 65535 // 89 for x in range(90)]
    order = ">" if mode == "I;16B" else "<"
    deep = Image.frombytes(mode, (90, 90), struct.pack(f"{order}90H", *levels) * 90)
    grey = Image.frombytes("L", (90, 90), bytes((v + 128) // 257 for v in levels) * 90)
    if transparent is not None:
        deep.info["transparency"] = transparent
        grey.info["transparency"] = transparent // 257

    def render(image):
        return qrcode.make(
            "data",
            image_factory=factory,
            error_correction="H",
            embedded_image=image,
            color_mask=ImageColorMask(color_mask_image=image),
        ).to_bytes()

    assert render(deep) == render(grey)
    assert deep.mode == mode


def test_pillow_image_size_limit():
    Image = pytest.importorskip("PIL.Image")
    with pytest.raises(ValueError, match="Invalid PNG artwork size"):
        decode(Image.new("L", (16385, 1)), None)
    with pytest.raises(ValueError, match="Invalid PNG artwork size"):
        decode(Image.new("L", (1025, 1024)), None)


def test_largest_artwork():
    rows = decode(artwork(1024, 1024, (b"\0" + bytes(4 * 1024)) * 1024), None)
    assert len(rows) == 1024
    assert rows[-1] == bytes(4 * 1024)


@pytest.mark.parametrize("size", [(1025, 1024), (1024, 1025), (16385, 1), (0, 1)])
def test_artwork_size_limit(size):
    # The size is turned down from the header, before any pixels are read.
    with pytest.raises(ValueError, match="Invalid PNG artwork size") as excinfo:
        decode(artwork(*size, b""), None)
    assert f"was {size[0]} x {size[1]}" in str(excinfo.value)
    assert "1,048,576 pixels" in str(excinfo.value)


def test_unsupported_source():
    with pytest.raises(TypeError, match="Pillow image"):
        make(embedded_image=object())


@pytest.mark.parametrize("step", [1, 3, 4, 8])
def test_average_filter(step):
    from qrcode.image._png_images import _unfilter

    prev = bytes((i * 89 + 7) % 256 for i in range(96))
    data = bytes((i * 53 + 201) % 256 for i in range(96))
    expected = bytearray()
    for i, v in enumerate(data):
        left = expected[i - step] if i >= step else 0
        expected.append((v + (left + prev[i]) // 2) % 256)
    assert _unfilter(data, prev, step, 3) == expected
    # The first row of an image averages with a zero row above.
    assert _unfilter(b"\x10\x20", bytes(2), 1, 3) == b"\x10\x28"


def turned_png(exif):
    """A PNG 3 pixels wide and 2 high, of the greys 0 to 5, with EXIF data."""
    return b"".join(
        [
            b"\x89PNG\r\n\x1a\n",
            chunk(b"IHDR", struct.pack(">IIBBBBB", 3, 2, 8, 0, 0, 0, 0)),
            chunk(b"IDAT", zlib.compress(b"\0\0\1\2\0\3\4\5")),
            chunk(b"eXIf", exif),
            chunk(b"IEND", b""),
        ]
    )


def exif_data(orientation, order="<", kind=3):
    # The orientation comes after another tag, the width.
    return {"<": b"II*\0", ">": b"MM\0*"}[order] + struct.pack(
        order + "IHHHIHHHHIHHI",
        *(8, 2),
        *(0x0100, 3, 1, 3, 0),
        *(0x0112, kind, 1, orientation, 0),
        0,
    )


@pytest.mark.parametrize("order", ["<", ">"])
@pytest.mark.parametrize(
    ("orientation", "expected"),
    [
        (1, ["012", "345"]),
        (2, ["210", "543"]),
        (3, ["543", "210"]),
        (4, ["345", "012"]),
        (5, ["03", "14", "25"]),
        (6, ["30", "41", "52"]),
        (7, ["52", "41", "30"]),
        (8, ["25", "14", "03"]),
    ],
)
def test_exif_orientation(orientation, expected, order):
    png = turned_png(exif_data(orientation, order))
    rows = decode(png, None)
    assert ["".join(str(grey) for grey in row[::4]) for row in rows] == expected
    assert all(set(row[3::4]) == {255} for row in rows)

    image = pytest.importorskip("PIL.Image")
    ops = pytest.importorskip("PIL.ImageOps")
    upright = ops.exif_transpose(image.open(io.BytesIO(png)))
    assert b"".join(rows) == upright.convert("RGBA").tobytes()


@pytest.mark.parametrize(
    "exif",
    [
        b"",
        b"not EXIF data",
        exif_data(6)[:9],
        exif_data(6)[:30],
        exif_data(0),
        exif_data(9),
        exif_data(6, kind=2),
    ],
)
def test_unusable_exif_is_ignored(exif):
    assert decode(turned_png(exif), None) == decode(turned_png(exif_data(1)), None)


def test_exif_orientation_of_logo_and_mask():
    turned, upright = turned_png(exif_data(6)), turned_png(exif_data(1))
    for make_options in (
        lambda png: {"embedded_image": png},
        lambda png: {"color_mask": ImageColorMask(color_mask_image=png)},
    ):
        as_turned, as_upright = (
            make(**make_options(png)).to_bytes() for png in (turned, upright)
        )
        assert as_turned != as_upright
