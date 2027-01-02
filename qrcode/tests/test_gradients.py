import io
import math
import re
import shutil
import struct
import subprocess
import sys
import zlib
from types import SimpleNamespace

import pytest

import qrcode
from qrcode.image.styles import colormasks as masks

GRADIENTS = (
    masks.HorizontalGradientColorMask,
    masks.VerticalGradientColorMask,
    masks.RadialGradientColorMask,
    masks.SquareGradientColorMask,
)
SVG = ("svg", "svg-fill", "svg-path", "svg-path-fill", "svg-fragment")
DATA = "https://github.com/lincolnloop/python-qrcode"
DARK = (29, 53, 87)
TEAL = (10, 123, 119)
WHITE = (255, 255, 255)


def decode_png(data):
    """The color type, and rows of pixels as RGB or RGBA, without Pillow."""
    chunks, pos = {}, 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        chunks[data[pos + 4 : pos + 8]] = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
    width, height, depth, color_type = struct.unpack(">IIBB", chunks[b"IHDR"][:10])
    assert depth == 8
    channels = {2: 3, 3: 1, 6: 4}[color_type]
    raw = zlib.decompress(chunks[b"IDAT"])
    stride = 1 + width * channels
    assert len(raw) == stride * height
    rows = []
    for start in range(0, len(raw), stride):
        line = raw[start + 1 : start + stride]
        if raw[start] == 2:
            assert not any(line)
            rows.append(rows[-1])
        else:
            assert raw[start] == 0
            # Otherwise it should have been filtered too.
            assert not rows or line != rows[-1]
            rows.append(line)
    if color_type == 3:
        palette = [bytes(c) for c in zip(*[iter(chunks[b"PLTE"])] * 3, strict=True)]
        if b"tRNS" in chunks:
            palette = [
                color + bytes([alpha])
                for color, alpha in zip(palette, chunks[b"tRNS"], strict=True)
            ]
        rows = [b"".join(map(palette.__getitem__, row)) for row in rows]
    return color_type, rows


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize("styled", [False, True])
def test_gradient_png_without_pillow(gradient, styled, monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)
    mask = gradient(WHITE, DARK, TEAL)
    options = (
        {"body": "rounded", "eye": "leaf", "eye_center": "squircle"} if styled else {}
    )
    image = qrcode.make("colors", box_size=7, border=1, color_mask=mask, **options)
    data = image.to_bytes()
    color_type, rows = decode_png(data)
    # Smooth edges need too many colors for a palette.
    assert color_type == (2 if styled else 3)
    size = image.pixel_size
    assert len(rows) == size
    assert rows[0] == bytes(WHITE) * size

    # Sample all three eyes, the white ring, and the quiet zone. The
    # gradient must use image coordinates even when adjacent rows repeat.
    canvas = SimpleNamespace(size=(size, size))
    for x, y in (
        (10, 10),
        (31, 31),
        (32, 32),
        (size - 32, 31),
        (31, size - 32),
        (17, 17),
        (0, 0),
    ):
        expected = WHITE if x in (0, 17) else mask.get_fg_pixel(canvas, x, y)
        assert tuple(rows[y][3 * x : 3 * x + 3]) == pytest.approx(expected, abs=1)


@pytest.mark.parametrize("factory", SVG)
@pytest.mark.parametrize("gradient", GRADIENTS)
def test_svg_paint_servers(factory, gradient):
    mask = gradient((255, 255, 255, 0), (*DARK, 64), (*TEAL, 192))
    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("inline")
    img = qr.make_image(color_mask=mask)
    root = img.get_image()
    defs = root.find("defs")
    assert defs is not None
    ids = {node.get("id") for node in defs}
    assert len(ids) == (5 if gradient is masks.SquareGradientColorMask else 1)
    target = img.path if factory.startswith("svg-path") else root
    assert target.get("fill") in {f"url(#{name})" for name in ids}
    assert all(
        node.get("gradientUnits") == "userSpaceOnUse"
        for node in defs
        if node.tag != "pattern"
    )
    assert len(list(defs.iter("stop"))) in (2, 8)
    assert all(s.get("stop-opacity") is not None for s in defs.iter("stop"))
    assert not any(node.get("width") == "100%" for node in root)
    assert img.to_bytes() == img.to_bytes()  # IDs stay stable on repeated saves.
    other = qr.make_image(color_mask=mask).get_image()
    assert ids.isdisjoint(node.get("id") for node in other.iter())


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize("factory", SVG)
@pytest.mark.parametrize("styled", [False, True])
def test_svg_gradient_matches_png(gradient, factory, styled):
    image = pytest.importorskip("PIL.Image")
    converter = shutil.which("rsvg-convert")
    if not converter:
        pytest.skip("Install rsvg-convert for SVG rasterization")
    mask = gradient(WHITE, DARK, TEAL)
    opts = (
        {"body": "rounded", "eye": "leaf", "eye_center": "squircle"} if styled else {}
    )
    qr = qrcode.QRCode(box_size=7, border=2)
    qr.add_data(DATA)
    raw = qr.make_image(image_factory=factory, color_mask=mask, **opts).to_bytes()
    png = qr.make_image(image_factory="png", color_mask=mask, **opts).to_bytes()
    rendered = subprocess.check_output([converter], input=raw)
    actual = image.open(io.BytesIO(rendered)).convert("RGB")
    expected = image.open(io.BytesIO(png)).convert("RGB")
    assert actual.size == expected.size
    for y in range(3, actual.height, 7):
        for x in range(3, actual.width, 7):
            if styled and (
                min(x, actual.width - 1 - x) < 63 and min(y, actual.height - 1 - y) < 63
            ):
                continue
            assert actual.getpixel((x, y)) == pytest.approx(
                expected.getpixel((x, y)), abs=3
            )
    for x, y in ((38, 38), (actual.width - 39, 38), (38, actual.height - 39)):
        assert actual.getpixel((x, y)) == pytest.approx(
            expected.getpixel((x, y)), abs=3
        )


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize("box", [1, 5, 10])
def test_png_alpha_and_filtering(gradient, box):
    image = pytest.importorskip("PIL.Image")
    mask = gradient((*WHITE, 0), (*DARK, 100), (*DARK, 200))
    img = qrcode.make(
        DATA,
        image_factory="png",
        box_size=box,
        border=0,
        eye="leaf",
        body="circle",
        color_mask=mask,
    )
    pixels = image.open(io.BytesIO(img.to_bytes()))
    # Without smooth edges, there are few enough colors for a palette.
    assert pixels.mode == ("P" if box == 1 else "RGBA")
    pixels = pixels.convert("RGBA")
    assert pixels.getpixel((0, 0))[:3] == DARK
    assert pixels.getpixel((box, 3 * box))[3] == 0
    assert all(p[:3] == DARK for p in pixels.get_flattened_data() if p[3])
    if box > 1:
        assert any(0 < p[3] < 100 for p in pixels.get_flattened_data())


@pytest.mark.parametrize("factory", ["png", *SVG])
def test_unsupported_masks_and_conflicts(factory):
    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("conflicts")
    for option in ("fill_color", "back_color"):
        with pytest.raises(ValueError, match="color_mask"):
            qr.make_image(color_mask=GRADIENTS[0](), **{option: "red"})
    with pytest.raises(TypeError, match="Pillow"):
        qr.make_image(color_mask=masks.QRColorMask())
    with pytest.raises(ValueError, match="Invalid color"):
        qr.make_image(color_mask=GRADIENTS[0](left_color=(500, 0, 0)))
    solid = qr.make_image(
        color_mask=masks.SolidFillColorMask(WHITE, DARK), fill_color=None
    )
    assert (
        solid.to_bytes() == qr.make_image(fill_color=DARK, back_color=WHITE).to_bytes()
    )


@pytest.mark.parametrize("factory", ["png", *SVG])
@pytest.mark.parametrize("mask", [masks.SolidFillColorMask, *GRADIENTS])
def test_mask_subclasses(factory, mask):
    """A subclass that paints as its built-in mask is drawn without Pillow."""
    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("subclass")

    class Plain(mask):
        label = "keeps the built-in painting"

    def drawn(color_mask):
        # SVG gradient ids are random for each image.
        return re.sub(
            rb"qr-[0-9a-f]{32}",
            b"qr-id",
            qr.make_image(color_mask=color_mask).to_bytes(),
        )

    assert drawn(Plain()) == drawn(mask())

    class Custom(mask):
        # Any override of a painting method, here the base class's own.
        get_fg_pixel = masks.QRColorMask.get_fg_pixel

    with pytest.raises(TypeError, match="Pillow"):
        qr.make_image(color_mask=Custom())


@pytest.mark.parametrize("gradient", GRADIENTS)
def test_sharp_gradient_preserves_module_coverage(gradient):
    image = pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory="png", border=1, box_size=5)
    qr.add_data("sharp gradients")
    opts = {"eye": "leaf", "body": "horizontal-bars", "antialias": False}
    plain = qr.make_image(**opts).to_bytes()
    colored = qr.make_image(**opts, color_mask=gradient(WHITE, DARK, TEAL)).to_bytes()
    mask = (
        image.open(io.BytesIO(colored))
        .convert("L")
        .point(lambda c: 255 if c == 255 else 0)
    )
    assert mask.tobytes() == image.open(io.BytesIO(plain)).convert("L").tobytes()


@pytest.mark.parametrize("gradient", GRADIENTS)
def test_misspelled_names_are_deprecated(gradient):
    new = gradient.__name__
    old = new.replace("Gradient", "Gradiant")
    with pytest.warns(
        DeprecationWarning, match=f"{old} is deprecated, use {new}"
    ) as caught:
        assert getattr(masks, old) is gradient
    assert caught[0].filename == __file__


def test_unknown_mask_name():
    with pytest.raises(AttributeError, match="no attribute 'MissingColorMask'"):
        _ = masks.MissingColorMask


def test_interp_color_preserves_alpha_in_both_orders():
    mask = masks.QRColorMask()
    assert mask.interp_color((200, 0, 0), (0, 0, 200, 100), 0.5) == (100, 0, 100, 177)
    assert mask.interp_color((0, 0, 200, 100), (200, 0, 0), 0.5) == (100, 0, 100, 177)
    assert mask.interp_color((200, 0, 0), (0, 0, 200, 0), 1.0) == (0, 0, 200, 0)
    assert mask.interp_color((200, 0, 0), (0, 0, 200), 0.5) == (100, 0, 100)


@pytest.mark.parametrize("factory", ["png", *SVG])
def test_mask_colors_accept_other_whole_numbers(factory):
    class Whole:
        """An integer which isn't an int, like those from numpy."""

        def __init__(self, value):
            self.value = value

        def __index__(self):
            return self.value

    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("whole numbers")
    mask = masks.HorizontalGradientColorMask(
        back_color=(Whole(255), Whole(255), Whole(255)),
        left_color=[Whole(DARK[0]), DARK[1], DARK[2]],
        right_color=(TEAL[0], Whole(TEAL[1]), TEAL[2]),
    )
    expected = masks.HorizontalGradientColorMask(WHITE, DARK, TEAL)

    def drawn(color_mask):
        return re.sub(
            rb"qr-[0-9a-f]{32}",
            b"qr-id",
            qr.make_image(color_mask=color_mask).to_bytes(),
        )

    assert drawn(mask) == drawn(expected)

    with pytest.raises(ValueError, match="Invalid color"):
        qr.make_image(color_mask=masks.SolidFillColorMask(back_color=(True, 0, 0)))


@pytest.mark.parametrize("version", [1, 2])
@pytest.mark.parametrize("box_size", [1, 3, 4])
@pytest.mark.parametrize("body", ["square", "circle"])
@pytest.mark.parametrize("back", [(255, 255, 255), (250, 240, 20), (255, 255, 255, 0)])
@pytest.mark.parametrize(
    "name", ["Radial", "Square", "Horizontal", "Vertical", "Image"]
)
def test_pillow_masks_match_each_pixel(name, back, body, box_size, version):
    Image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    cls = getattr(masks, f"{name}{'' if name == 'Image' else 'Gradient'}ColorMask")

    class EachPixel(cls):
        """An override has the colour of each pixel worked out on its own."""

        def get_bg_pixel(self, image, x, y):
            return super().get_bg_pixel(image, x, y)

    if name == "Image":
        art = Image.merge("RGB", [Image.radial_gradient("L")] * 3)
        colors = {"color_mask_image": art}
    else:
        ends = {
            "Horizontal": ("left_color", "right_color"),
            "Vertical": ("top_color", "bottom_color"),
        }.get(name, ("center_color", "edge_color"))
        colors = dict(zip(ends, ((200, 30, 77), (20, 90, 10)), strict=True))

    qr = qrcode.QRCode(version=version, box_size=box_size, border=1)
    qr.add_data("x")
    fast, slow = (
        qr.make_image(
            image_factory="pil", body=body, color_mask=mask(back_color=back, **colors)
        ).get_image()
        for mask in (cls, EachPixel)
    )
    assert fast.mode == slow.mode
    assert fast.tobytes() == slow.tobytes()


@pytest.mark.parametrize("pixels", [1, 1000])
@pytest.mark.parametrize("name", [*(g.__name__ for g in GRADIENTS), "solid", "image"])
@pytest.mark.parametrize("back", [(250, 240, 20), (255, 255, 255, 0)])
def test_pillow_masks_in_strips(name, back, pixels, monkeypatch):
    """Painting strips of a few rows gives the same picture as all at once."""
    Image = pytest.importorskip("PIL.Image")
    if name == "solid":
        mask = masks.SolidFillColorMask(back, TEAL)
    elif name == "image":
        art = Image.linear_gradient("L").convert("RGB")
        mask = masks.ImageColorMask(back, color_mask_image=art)
    else:
        mask = getattr(masks, name)(back, DARK, TEAL)
    qr = qrcode.QRCode(box_size=5)
    qr.add_data("strips")

    def image():
        made = qr.make_image(image_factory="pil", body="circle", color_mask=mask)
        return made.get_image()

    monkeypatch.setattr(masks, "_STRIP_PIXELS", 1 << 30)
    expected = image()
    monkeypatch.setattr(masks, "_STRIP_PIXELS", pixels)

    assert image().tobytes() == expected.tobytes()


def test_pillow_gradient_keeps_a_channel_which_does_not_change():
    pytest.importorskip("PIL", reason="Requires PIL")
    mask = masks.HorizontalGradientColorMask(
        left_color=(200, 30, 77), right_color=(200, 90, 10)
    )
    img = qrcode.make("x", image_factory="pil", color_mask=mask).get_image()
    assert {red for _, (red, _, _) in img.getcolors(1000)} == {200, 255}


def test_pillow_gradient_over_other_colors():
    """A subclass may draw more colours than the mask can tell apart."""
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    class Colorful(PilImage):
        def process(self):
            self._img.putpixel((0, 0), (0, 255, 255))
            self._img.putpixel((1, 0), (0, 0, 255))
            super().process()

    mask = masks.VerticalGradientColorMask()
    img = qrcode.make("x", image_factory=Colorful, color_mask=mask).get_image()
    assert img.getpixel((0, 0)) != (255, 255, 255)
    assert img.getpixel((2, 0)) == (255, 255, 255)


def expected_pixels(image):
    """The pixels of a gradient, each worked out on its own."""
    size = image.pixel_size
    edge = image.border * image.box_size
    middle = size / 2
    step = {
        "horizontal": lambda x, y: 255 * x / size,
        "vertical": lambda x, y: 255 * y / size,
        "square": lambda x, y: 255 * max(abs(x - middle), abs(y - middle)) / middle,
        "radial": lambda x, y: (
            math.sqrt((2 * x - size) ** 2 + (2 * y - size) ** 2)
            * (255 / (size * math.sqrt(2)))
        ),
    }[image.gradient.kind]
    ramp = list(image._gradient_ramp(image.gradient))
    blank = ramp[0][0]
    rows = [blank * size] * edge
    for y, coverage in enumerate(image._coverage(), edge):
        line = b"".join(
            ramp[round(step(x, y))][level] if level else blank
            for x, level in enumerate(coverage, edge)
        )
        rows.append(blank * edge + line + blank * edge)
    return rows + [blank * size] * edge


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize("options", [{}, {"body": "rounded"}, {"eye_color": TEAL}])
@pytest.mark.parametrize("border", [0, 1])
def test_repeated_png_rows_are_filtered(gradient, options, border):
    mask = gradient(WHITE, DARK, TEAL)
    image = qrcode.make(
        "colors",
        image_factory="png",
        box_size=20,
        border=border,
        color_mask=mask,
        **options,
    )
    _, rows = decode_png(image.to_bytes())

    assert rows == expected_pixels(image)
    filters = {line[0] for line in image._iter_scanlines()}
    if border or gradient in GRADIENTS[:2]:
        assert filters == {0, 2}


@pytest.mark.parametrize("gradient", GRADIENTS)
def test_logo_over_repeated_gradient_rows(gradient):
    pytest.importorskip("PIL.Image")
    from PIL import Image, ImageChops

    options = {
        "image_factory": "png",
        "box_size": 20,
        "error_correction": "H",
        "color_mask": gradient(WHITE, DARK, TEAL),
    }
    logo = Image.new("RGB", (10, 10), TEAL)
    plain, branded = (
        Image.open(io.BytesIO(image.to_bytes())).convert("RGB")
        for image in (
            qrcode.make("colors", **options),
            qrcode.make("colors", embedded_image=logo, **options),
        )
    )

    # Only the middle of the picture changes.
    left, top, right, bottom = ImageChops.difference(plain, branded).getbbox()
    size = plain.width
    assert min(left, top) > size // 4
    assert max(right, bottom) < size - size // 4
    assert branded.getpixel((size // 2, size // 2)) == TEAL


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize("box_size", [1, 2, 5])
@pytest.mark.parametrize("border", [0, 1])
@pytest.mark.parametrize("back", [WHITE, (*WHITE, 0), (*TEAL, 128)])
@pytest.mark.parametrize(
    "options",
    [
        {},
        {"eye_color": TEAL},
        {"body": "circle", "eye_color": TEAL},
        {"body": "circle", "eye_color": TEAL, "antialias": False},
    ],
)
def test_png_gradient_pixels(gradient, box_size, border, back, options):
    image = qrcode.make(
        "colors",
        image_factory="png",
        box_size=box_size,
        border=border,
        color_mask=gradient(back, DARK, (255, 200, 0)),
        **options,
    )

    color_type, rows = decode_png(image.to_bytes())

    assert rows == expected_pixels(image)
    smooth = image.antialias
    assert color_type == (3 if not smooth else 2 if len(back) == 3 else 6)


@pytest.mark.parametrize("gradient", GRADIENTS)
@pytest.mark.parametrize(("border", "color_type"), [(0, 2), (4, 3)])
def test_png_gradient_with_too_many_colors(gradient, border, color_type):
    """Every step of a gradient, and the background, are one over the limit."""
    image = qrcode.make(
        "colors",
        image_factory="png",
        version=10,
        border=border,
        color_mask=gradient(WHITE, (0, 0, 0), (255, 128, 0)),
    )

    used, rows = decode_png(image.to_bytes())

    assert used == color_type
    assert rows == expected_pixels(image)


@pytest.mark.parametrize("size", [(2, 2), (9, 9), (10, 10), (12, 7), (7, 12)])
@pytest.mark.parametrize("colors", [(DARK, TEAL), ((0, 9, 255), (255, 9, 0))])
def test_pillow_radial_gradient_mirrors(size, colors):
    """The first row and column have nothing to mirror."""
    Image = pytest.importorskip("PIL.Image")
    mask = masks.RadialGradientColorMask(WHITE, *colors)
    gradient = masks._mask_colors(mask, None, None)[2]

    image = Image.new("RGB", size)
    # Strips which the mirrored rows are spread over.
    boxes = [(0, y, size[0], min(y + 2, size[1])) for y in range(0, size[1], 2)]
    strips = masks._gradient_strips(mask, gradient, "RGB", size, boxes)
    for box, strip in zip(boxes, strips, strict=True):
        image.paste(strip, box)

    for x in range(size[0]):
        for y in range(size[1]):
            # A level which doesn't change isn't rounded down.
            expected = tuple(
                start if start == end else max(0, min(255, level))
                for start, end, level in zip(
                    *colors, mask.get_fg_pixel(image, x, y), strict=True
                )
            )
            assert image.getpixel((x, y)) == expected


@pytest.mark.parametrize("error", [0, -1, 1, -50, 50, 10**9, -(10**9)])
@pytest.mark.parametrize("falling", [False, True])
def test_level_table_corrects_guesses(error, falling):
    def level(number):
        value = min(200, math.isqrt(number))
        return 255 - value if falling else value

    def last(value):
        value = 255 - value if falling else value
        return (value + 1) ** 2 - 1 + error

    table = masks._level_table(level, last, 50_000)

    assert table == bytes(map(level, range(50_000)))
