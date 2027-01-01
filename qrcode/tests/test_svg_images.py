import base64
import io
import shutil
import subprocess

import pytest

import qrcode
from qrcode.image.styles.colormasks import HorizontalGradientColorMask, ImageColorMask
from qrcode.image.styles.embedded import eight_bit

FACTORIES = ("svg", "svg-fill", "svg-fragment", "svg-path", "svg-path-fill")
LOGO = b"""<?xml version="1.0"?>
<!-- A non-square logo -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">
<rect width="20" height="10" fill="red"/></svg>"""
MASK = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">
<rect width="10" height="10" fill="#112233"/>
<rect x="10" width="10" height="10" fill="#005544"/></svg>"""


def embedded(node, mime):
    prefix, data = node.get("href").split(",", 1)
    assert prefix == f"data:image/{mime};base64"
    return base64.b64decode(data, validate=True)


@pytest.mark.parametrize("border", [0, 4, 12])
def test_logo_size_does_not_grow_with_the_border(border):
    img = qrcode.make(
        "QR",
        image_factory="svg",
        error_correction="H",
        border=border,
        embedded_image=LOGO,
    )
    overlay = img.get_image()[-1]
    # A quarter of the 21 modules of version 1, on module boundaries.
    assert overlay.get("width") == "70"
    assert overlay.get("x") == str(10 * border + 70)


@pytest.mark.parametrize("factory", FACTORIES)
def test_svg_logo_and_mask_paths(factory, tmp_path):
    logo = tmp_path / "logo.svg"
    logo.write_bytes(LOGO)
    pixels = qrcode.make("test", image_factory="png").to_bytes()
    pattern = tmp_path / "sample.png"
    pattern.write_bytes(pixels)
    img = qrcode.make(
        "QR",
        image_factory=factory,
        error_correction="H",
        embedded_image_path=logo,
        color_mask=ImageColorMask(color_mask_path=pattern),
    )
    logo.unlink()
    pattern.unlink()
    root = img.get_image()
    overlay = root[-1]
    assert overlay.tag == "image"
    assert embedded(overlay, "svg+xml") == LOGO
    assert overlay.get("preserveAspectRatio") == "xMidYMid meet"
    assert overlay.get("width") == overlay.get("height") == "70"
    assert overlay.get("x") == overlay.get("y") == "110"
    tile = root.find("defs/pattern")
    assert tile.get("patternUnits") == "userSpaceOnUse"
    paint = img.path if factory.startswith("svg-path") else root
    assert paint.get("fill") == f"url(#{tile.get('id')})"
    assert tile.get("width") == ("29" if factory.startswith("svg-path") else "290")
    assert embedded(tile.find("image"), "png") == pixels
    assert tile.find("image").get("preserveAspectRatio") == "none"
    assert b"logo.svg" not in img.to_bytes()


@pytest.mark.parametrize("factory", FACTORIES)
@pytest.mark.parametrize("styled", [False, True])
def test_render_image_fill_and_overlay(factory, styled):
    image = pytest.importorskip("PIL.Image")
    converter = shutil.which("rsvg-convert")
    if not converter:
        pytest.skip("Install rsvg-convert for SVG rasterization")
    options = (
        {"body": "rounded", "eye": "leaf", "eye_center": "squircle"} if styled else {}
    )
    qr = qrcode.QRCode(image_factory=factory, error_correction="H")
    qr.add_data("QR")
    mask = ImageColorMask(color_mask_image=MASK, back_color=(0, 0, 0, 0))

    def render(**kwargs):
        data = qr.make_image(color_mask=mask, **options, **kwargs).to_bytes()
        png = subprocess.check_output([converter], input=data)
        return image.open(io.BytesIO(png)).convert("RGBA")

    plain = render()
    logo = render(embedded_image=LOGO)
    assert logo.getpixel((0, 0))[3] == 0
    assert logo.getpixel((75, 75)) == (17, 34, 51, 255)
    assert logo.getpixel((215, 75)) == (0, 85, 68, 255)
    assert logo.getpixel((75, 215)) == (17, 34, 51, 255)
    assert logo.getpixel((145, 145)) == (255, 0, 0, 255)
    assert logo.getpixel((115, 145)) == (255, 0, 0, 255)
    # The 2:1 artwork fits inside the centred 70 x 70 box without stretching.
    for y in (115, 122, 168, 175):
        assert logo.getpixel((145, y)) == plain.getpixel((145, y))


def test_svg_image_source_precedence_and_reuse():
    stream = io.BytesIO(LOGO)
    stream.seek(3)
    mask = ImageColorMask(color_mask_image=stream, color_mask_path="missing")
    qr = qrcode.QRCode(image_factory="svg-path", error_correction="H")
    qr.add_data("QR")
    ids = set()
    for _ in range(2):
        root = qr.make_image(
            color_mask=mask,
            embedded_image=stream,
            embedded_image_path="missing",
            embedded_image_ratio=0.1,
        ).get_image()
        ids.add(root.find("defs/pattern").get("id"))
        assert embedded(root[-1], "svg+xml") == LOGO
        assert root[-1].get("width") == "30"
        assert stream.tell() == 3
    assert len(ids) == 2


def test_svg_logo_with_gradient_and_warning():
    with pytest.warns(UserWarning, match="Low error correction") as warnings:
        img = qrcode.make(
            "QR",
            image_factory="svg-path",
            embedded_image=LOGO,
            color_mask=HorizontalGradientColorMask(),
        )
    assert warnings[0].filename == __file__
    assert img.get_image().find("defs/linearGradient") is not None
    assert embedded(img.get_image()[-1], "svg+xml") == LOGO


@pytest.mark.parametrize("ratio", [0, -1, 1.1, float("nan")])
def test_svg_bad_ratio(ratio):
    with pytest.raises(ValueError, match="embedded_image_ratio"):
        qrcode.make(
            "QR", image_factory="svg", embedded_image=LOGO, embedded_image_ratio=ratio
        )


@pytest.mark.parametrize("data", [b"", b"not an image", b"<html/>", b"<svg>"])
def test_svg_invalid_image(data):
    with pytest.raises(ValueError, match="PNG, JPEG or SVG"):
        qrcode.make("QR", image_factory="svg", embedded_image=data)
    with pytest.raises(ValueError, match="PNG, JPEG or SVG"):
        qrcode.make(
            "QR", image_factory="svg", color_mask=ImageColorMask(color_mask_image=data)
        )


MOST_BYTES = 16 * 1024 * 1024
JPEG = b"\xff\xd8\xff"


class Stream:
    """A stream which records how much it was asked for."""

    def __init__(self, data):
        self.data = data
        self.sizes = []

    def read(self, size=-1):
        self.sizes.append(size)
        return self.data if size < 0 else self.data[:size]


def test_svg_largest_image():
    data = JPEG + bytes(MOST_BYTES - len(JPEG))
    img = qrcode.make(
        "QR", image_factory="svg", error_correction="H", embedded_image=data
    )
    assert embedded(img.get_image()[-1], "jpeg") == data


@pytest.mark.parametrize("source", ["bytes", "seekable", "stream", "path"])
@pytest.mark.parametrize("use", ["logo", "mask"])
def test_svg_image_too_large(source, use, tmp_path):
    data = JPEG + bytes(MOST_BYTES - len(JPEG) + 1)
    if source == "seekable":
        image = io.BytesIO(data)
    elif source == "stream":
        image = Stream(data)
    elif source == "path":
        image = tmp_path / "large.jpg"
        image.write_bytes(data)
    else:
        image = data
    by_path = source == "path"
    if use == "logo":
        options = {"embedded_image_path" if by_path else "embedded_image": image}
    else:
        mask = {"color_mask_path" if by_path else "color_mask_image": image}
        options = {"color_mask": ImageColorMask(**mask)}
    with pytest.raises(ValueError, match="more than 16 MiB"):
        qrcode.make("QR", image_factory="svg", error_correction="H", **options)
    if source == "stream":
        # No more is read than it takes to know that it is too large.
        assert image.sizes == [MOST_BYTES + 1]


def test_svg_jpeg_and_pillow_source():
    image = pytest.importorskip("PIL.Image")
    source = image.new("RGB", (15, 10), "red")
    buffer = io.BytesIO()
    source.save(buffer, format="JPEG")
    img = qrcode.make(
        "QR",
        image_factory="svg",
        error_correction="H",
        color_mask=ImageColorMask(color_mask_image=source),
        embedded_image=buffer.getvalue(),
    )
    root = img.get_image()
    assert embedded(root[-1], "jpeg") == buffer.getvalue()
    assert embedded(root.find("defs/pattern/image"), "png").startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "mode", ["PA", "RGBa", "RGBX", "CMYK", "YCbCr", "LAB", "HSV", "I", "F", "I;16L"]
)
def test_svg_pillow_modes(mode):
    """A Pillow image which can't be written as a PNG as it is, is converted."""
    image = pytest.importorskip("PIL.Image")
    source = image.new("RGBA", (4, 4), (255, 0, 0, 128)).convert(mode)
    img = qrcode.make(
        "QR", image_factory="svg", error_correction="H", embedded_image=source
    )
    data = embedded(img.get_image()[-1], "png")
    result = image.open(io.BytesIO(data))
    assert result.mode == ("RGBA" if mode in ("PA", "RGBa") else "RGB")
    expected = eight_bit(source).convert(result.mode)
    assert result.getpixel((0, 0)) == expected.getpixel((0, 0))


def test_svg_logo_which_can_only_be_saved():
    """An object needs no more of Pillow's API than a save() method."""
    logo = qrcode.make("test", image_factory="png")
    img = qrcode.make(
        "QR", image_factory="svg", error_correction="H", embedded_image=logo
    )
    assert embedded(img.get_image()[-1], "png") == logo.to_bytes()


def test_png_image_mask_error():
    with pytest.raises(ValueError, match="SVG or Pillow"):
        qrcode.make(
            "QR", image_factory="png", color_mask=ImageColorMask(color_mask_image=MASK)
        )
