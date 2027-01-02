"""``eye_color`` paints the finder patterns, and nothing else."""

import io
import struct
import zlib

import pytest

import qrcode
from qrcode.console_scripts import main
from qrcode.image.styles.colormasks import (
    HorizontalGradientColorMask,
    ImageColorMask,
    RadialGradientColorMask,
    SquareGradientColorMask,
    VerticalGradientColorMask,
)
from qrcode.image.svg import _outline_path

BOX = 10
RED = (200, 0, 0)
BLUE = (0, 0, 200)
WHITE = (255, 255, 255)
RASTER = ["png", "pil"]
GRADIENTS = [
    RadialGradientColorMask,
    SquareGradientColorMask,
    HorizontalGradientColorMask,
    VerticalGradientColorMask,
]
SVG = ["svg", "svg-fill", "svg-fragment", "svg-path", "svg-path-fill"]


def make_qr(cls=qrcode.QRCode, box_size=BOX, **kwargs):
    qr = cls(box_size=box_size, border=1, **kwargs)
    qr.add_data("eye colour, with alignment")
    return qr


def render(qr, factory, **options):
    pytest.importorskip("PIL.Image")
    from PIL import Image

    image = qr.make_image(image_factory=factory, **options)
    stream = io.BytesIO()
    image.save(stream)
    return Image.open(stream).convert("RGBA"), image


def split(picture, image, box=BOX):
    """The pixels inside the eyes, and all the others."""
    boxes = [
        ((left + 1) * box, (top + 1) * box, (left + 8) * box, (top + 8) * box)
        for top, left in image.eye_positions
    ]
    inside, outside = [], []
    pixels = picture.load()
    for y in range(picture.height):
        for x in range(picture.width):
            eye = any(a <= x < c and b <= y < d for a, b, c, d in boxes)
            (inside if eye else outside).append(pixels[x, y])
    return inside, outside


def assert_only_eyes_differ(qr_factory, factory, **options):
    plain, image = render(qr_factory(), factory, **options)
    colored, _ = render(qr_factory(), factory, eye_color=RED, **options)
    # The eyes should look like those of a code which is all red.
    red = {k: v for k, v in options.items() if k not in ("fill_color", "color_mask")}
    all_red, _ = render(qr_factory(), factory, fill_color=RED, **red)
    eyes, rest = split(colored, image)

    assert rest == split(plain, image)[1]
    assert eyes == split(all_red, image)[0]


@pytest.mark.parametrize("factory", RASTER)
@pytest.mark.parametrize(
    "options",
    [
        {},
        {"body": "circle"},
        {"body": "circle", "eye": "rounded", "alignment": "body"},
        {"eye": "leaf", "eye_center": "circle"},
        {"fill_color": "#0000c8", "back_color": "white"},
    ],
)
def test_raster_eyes_take_the_color(factory, options):
    assert_only_eyes_differ(lambda: make_qr(version=2), factory, **options)


def image_mask():
    Image = pytest.importorskip("PIL.Image")
    return ImageColorMask(color_mask_image=Image.new("RGB", (8, 8), BLUE))


@pytest.mark.parametrize("factory", RASTER)
@pytest.mark.parametrize("mask", [*GRADIENTS, image_mask])
def test_raster_eyes_are_solid_over_a_color_mask(factory, mask):
    assert_only_eyes_differ(
        make_qr, factory, color_mask=mask(), body="circle", eye="rounded"
    )


@pytest.mark.parametrize("mask", [RadialGradientColorMask, image_mask])
def test_png_color_mask_without_antialiasing(mask):
    assert_only_eyes_differ(
        make_qr, "png", color_mask=mask(), body="circle", antialias=False
    )


@pytest.mark.parametrize("factory", RASTER)
def test_raster_eyes_with_a_logo(factory, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    path = tmp_path / "logo.png"
    Image.new("RGB", (8, 8), BLUE).save(path)

    assert_only_eyes_differ(
        lambda: make_qr(error_correction="H"),
        factory,
        embedded_image_path=str(path),
    )


@pytest.mark.parametrize("factory", RASTER)
@pytest.mark.parametrize("antialias", [True, False])
def test_raster_eyes_on_a_transparent_background(factory, antialias):
    options = {"back_color": "transparent", "body": "circle"}
    if factory == "png":
        options["antialias"] = antialias

    assert_only_eyes_differ(make_qr, factory, **options)


@pytest.mark.parametrize("factory", RASTER)
def test_logo_goes_over_the_eyes(factory, tmp_path):
    Image = pytest.importorskip("PIL.Image")
    path = tmp_path / "logo.png"
    Image.new("RGB", (8, 8), BLUE).save(path)

    with pytest.warns(UserWarning, match="image"):
        picture, _ = render(
            make_qr(),
            factory,
            eye_color=RED,
            embedded_image_path=str(path),
            embedded_image_ratio=1,
        )

    # Well inside the top left eye.
    assert picture.getpixel((BOX + 5, BOX + 5)) == (*BLUE, 255)


@pytest.mark.parametrize("factory", RASTER)
def test_box_size_1(factory):
    qr = make_qr(box_size=1)
    picture, image = render(qr, factory, eye_color=RED)
    eyes, rest = split(picture, image, box=1)

    assert set(eyes) == {(*RED, 255), (*WHITE, 255)}
    assert (*RED, 255) not in rest


def test_png_keeps_its_format_for_the_fill_color():
    def png(**options):
        return make_qr().make_image(image_factory="png", **options).to_bytes()

    assert png(eye_color="black") == png()
    assert png(eye_color="#c80000") != png()


def png_colors(image):
    """The color of each pixel of an indexed PNG, decoded without Pillow."""
    data = image.to_bytes()
    chunks, pos = {}, 8
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        chunks[data[pos + 4 : pos + 8]] = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
    # 2 bits of palette index, as there are no shades between the colors.
    assert chunks[b"IHDR"][8:10] == bytes((2, 3))
    palette = list(zip(*[iter(chunks[b"PLTE"])] * 3, strict=True))
    raw = zlib.decompress(chunks[b"IDAT"])
    stride = (image.pixel_size + 3) // 4 + 1
    assert len(raw) == stride * image.pixel_height
    rows = []
    for start in range(0, len(raw), stride):
        line = raw[start + 1 : start + stride]
        if raw[start] == 2:
            # The same as the row above.
            assert not any(line)
            rows.append(rows[-1])
            continue
        assert raw[start] == 0
        values = [byte >> shift & 3 for byte in line for shift in (6, 4, 2, 0)]
        rows.append([palette[value] for value in values[: image.pixel_size]])
    return rows


@pytest.mark.parametrize("antialias", [True, False])
@pytest.mark.parametrize("cls", [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode])
def test_png_pixels_without_pillow(cls, antialias):
    qr = cls(box_size=2, border=1)
    qr.add_data("123")

    image = qr.make_image(
        image_factory="png", fill_color=BLUE, eye_color=RED, antialias=antialias
    )

    expected = [
        [
            WHITE if not dark else RED if image.is_eye(row, col) else BLUE
            for col, dark in enumerate(modules)
        ]
        for row, modules in enumerate(qr.modules)
    ]
    rows = png_colors(image)[2:-2]
    assert rows[::2] == rows[1::2]
    assert [line[2:-2:2] for line in rows[::2]] == expected


@pytest.mark.parametrize("factory", RASTER)
@pytest.mark.parametrize("cls", [qrcode.MicroQRCode, qrcode.RMQRCode])
def test_one_eye_symbols(cls, factory):
    def qr():
        result = cls(box_size=BOX, border=1)
        result.add_data("123")
        return result

    assert_only_eyes_differ(qr, factory)


def svg_of(qr, factory, **options):
    return str(qr.make_image(image_factory=factory, **options))


def elements(markup):
    from xml.etree import ElementTree as ET

    return [(el.tag.rpartition("}")[2], el) for el in ET.fromstring(markup).iter()]


@pytest.mark.parametrize("factory", ["svg", "svg-fill", "svg-fragment"])
@pytest.mark.parametrize("options", [{}, {"body": "circle", "eye": "rounded"}])
def test_svg_eyes_are_grouped(factory, options):
    plain = elements(svg_of(make_qr(), factory, **options))
    markup = svg_of(
        make_qr(), factory, eye_color=RED, fill_color=(0, 0, 0, 128), **options
    )
    colored = elements(markup)

    [group] = [el for tag, el in colored if tag == "g"]
    assert group.get("fill") == "#c80000"
    assert group.get("fill-opacity") == "1"
    # Every shape is still there, some now in the group.
    assert len(colored) == len(plain) + 1
    if options:
        assert len(group) == 3
    else:
        assert len(group) == 3 * 33


@pytest.mark.parametrize("factory", ["svg-path", "svg-path-fill"])
@pytest.mark.parametrize("options", [{}, {"body": "circle", "eye": "rounded"}])
def test_svg_path_eyes_have_their_own_path(factory, options):
    markup = svg_of(
        make_qr(), factory, eye_color="#c80000", fill_color=(0, 0, 0, 128), **options
    )

    body, eyes = [el for tag, el in elements(markup) if tag == "path"]
    assert body.get("fill") == "#000000"
    assert eyes.get("fill") == "#c80000"
    assert eyes.get("fill-opacity") == "1"
    assert eyes.get("transform") == body.get("transform")
    # Three eyes, each a frame's outside and inside, then its center.
    assert eyes.get("d").lower().count("z") == 9
    plain = elements(svg_of(make_qr(), factory, **options))
    [whole] = [el for tag, el in plain if tag == "path"]
    assert len(body.get("d")) < len(whole.get("d"))


def one_of(cls):
    qr = cls(border=1)
    qr.add_data("123")
    return qr


SYMBOLS = [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode]


def shapes(markup):
    return sorted(
        (tag, sorted(el.items()))
        for tag, el in elements(markup)
        if tag not in ("svg", "g")
    )


@pytest.mark.parametrize("cls", SYMBOLS)
@pytest.mark.parametrize("factory", ["svg", "svg-fill", "svg-fragment"])
def test_svg_shapes_only_move(factory, cls):
    plain = svg_of(one_of(cls), factory)

    colored = svg_of(one_of(cls), factory, eye_color=RED)

    assert shapes(colored) == shapes(plain)
    [group] = [el for tag, el in elements(colored) if tag == "g"]
    assert len(group) == 33 * (3 if cls is qrcode.QRCode else 1)


@pytest.mark.parametrize("cls", SYMBOLS)
def test_svg_path_splits_the_modules(cls):
    qr = one_of(cls)

    image = qr.make_image(image_factory="svg-path", eye_color=RED)

    body, eyes = [el for tag, el in elements(str(image)) if tag == "path"]

    def outline(in_eye):
        modules = [
            [dark and image.is_eye(row, col) == in_eye for col, dark in enumerate(line)]
            for row, line in enumerate(qr.modules)
        ]
        return _outline_path(modules, 1)

    assert body.get("d") == outline(False)
    assert eyes.get("d") == outline(True)


@pytest.mark.parametrize("factory", SVG)
def test_svg_eyes_over_a_gradient(factory):
    markup = svg_of(
        make_qr(), factory, eye_color="red", color_mask=RadialGradientColorMask()
    )

    assert 'fill="red"' in markup
    assert "url(#qr-" in markup


@pytest.mark.parametrize("factory", [*RASTER, "svg", "svg-path"])
@pytest.mark.parametrize("color", ["transparent", (200, 0, 0, 100)])
def test_eyes_have_to_be_opaque(factory, color):
    if factory == "pil":
        pytest.importorskip("PIL.Image")

    with pytest.raises(ValueError, match="opaque"):
        make_qr().make_image(image_factory=factory, eye_color=color)


@pytest.mark.parametrize(
    "color",
    [
        "none",
        "#c8000080",
        "#c808",
        "rgba(200, 0, 0, 0.5)",
        "rgb(200 0 0 / 50%)",
        "hsla(0, 100%, 40%, 0)",
    ],
)
def test_svg_eyes_have_to_be_opaque_in_any_css_form(color):
    with pytest.raises(ValueError, match="opaque"):
        make_qr().make_image(image_factory="svg", eye_color=color)


@pytest.mark.parametrize(
    "color",
    [
        "red",
        "#c80000ff",
        "#c00f",
        "rgb(200, 0, 0)",
        "rgb(200 0 0 / 100%)",
        "rgba(200, 0, 0, 1)",
        "var(--eyes)",
        "rgb(200 0 0 / var(--alpha))",
    ],
)
def test_svg_takes_an_opaque_css_color(color):
    markup = svg_of(make_qr(), "svg", eye_color=color)

    [group] = [el for tag, el in elements(markup) if tag == "g"]
    assert group.get("fill") == color


def test_text_does_not_take_it():
    with pytest.raises(TypeError, match="eye_color"):
        make_qr().make_image(image_factory="text", eye_color="red")


@pytest.mark.parametrize("factory", ["png", "pil", "svg"])
def test_cli(factory, tmp_path):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    path = tmp_path / "code"

    main([f"--factory={factory}", "--eye-color=#c80000", "-o", str(path), "hi"])

    qr = qrcode.QRCode()
    qr.add_data("hi")
    expected = qr.make_image(image_factory=factory, eye_color="#c80000")
    assert path.read_bytes() == expected.to_bytes()


def test_cli_factory_without_it(capsys):
    with pytest.raises(SystemExit):
        main(["--factory=text", "--eye-color=red", "hi"])

    error = capsys.readouterr().err
    assert "--factory=text doesn't take --eye-color" in error


def test_cli_implicit_text_ignores_it(tmp_path):
    plain, colored = tmp_path / "plain.txt", tmp_path / "colored.txt"

    main(["-o", str(plain), "hi"])
    main(["--eye-color=red", "-o", str(colored), "hi"])

    assert colored.read_bytes() == plain.read_bytes()
