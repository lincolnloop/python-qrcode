import io
import shutil
import subprocess

import pytest

import qrcode
from qrcode.console_scripts import main
from qrcode.image.styles.body import BODY_SHAPES
from qrcode.tests.test_qrcode_pure_png import read_png

BODIES = (
    "square",
    "gapped-square",
    "circle",
    "gapped-circle",
    "rounded",
    "soft",
    "horizontal-bars",
    "vertical-bars",
)
FACTORIES = (
    "png",
    "pil",
    "svg",
    "svg-fill",
    "svg-path",
    "svg-path-fill",
    "svg-fragment",
)


@pytest.mark.parametrize("factory", FACTORIES)
def test_body_names(factory):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory=factory, box_size=9)
    qr.add_data("shapes")
    default = qr.make_image().to_bytes()
    images = {name: qr.make_image(body=name).to_bytes() for name in BODIES}
    assert images["square"] == default
    assert len(set(images.values())) == len(BODIES)
    with pytest.raises(ValueError, match="Unknown drawer"):
        qr.make_image(body="missing")


@pytest.mark.parametrize("factory", FACTORIES)
@pytest.mark.parametrize("body", BODIES)
def test_body_geometry(factory, body):
    """Check module centres and finder isolation, including odd module sizes."""
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory=factory, box_size=7, border=1)
    qr.add_data("shapes")
    img = qr.make_image(
        body=body,
        eye="leaf",
        eye_center="circle",
        fill_color="#153451",
        back_color="white",
    )
    raw = img.to_bytes()
    if factory == "png":
        dark = [[value >= 8 for value in row] for row in read_png(raw)[2]]
    else:
        image = pytest.importorskip("PIL.Image")
        if factory.startswith("svg"):
            rsvg = shutil.which("rsvg-convert")
            if not rsvg:
                pytest.skip("Install rsvg-convert to test SVG rasterization")
            raw = subprocess.check_output([rsvg], input=raw)
        pixels = image.open(io.BytesIO(raw)).convert("L")
        dark = [
            [pixels.getpixel((x, y)) < 128 for x in range(pixels.width)]
            for y in range(pixels.height)
        ]
    for y, line in enumerate(qr.get_matrix()):
        for x, value in enumerate(line):
            if not qr.is_constrained(y - 1, x - 1) or not img.is_eye(y - 1, x - 1):
                assert dark[7 * y + 3][7 * x + 3] == value
    # Sharp outer tip, rounded opposite corner and round centre of the leaf.
    assert dark[7][7]
    assert not dark[7][55]
    assert dark[31][31]
    assert not dark[21][21]


@pytest.mark.parametrize("body", BODIES)
def test_png_preserves_eyes_and_padding(body):
    qr = qrcode.QRCode(image_factory="png", box_size=5, border=3)
    qr.add_data("shapes")
    for eye in ("square", "bevel"):
        plain = read_png(qr.make_image(eye=eye).to_bytes())[2]
        data = qr.make_image(eye=eye, body=body).to_bytes()
        styled = read_png(data)[2]
        if eye == "square" and data[24] == 4:
            # Compare 1-bit and 4-bit greyscale using the same white value.
            plain = [[15 * pixel for pixel in row] for row in plain]
        edge = qr.border * qr.box_size
        last = len(plain) - edge - 7 * qr.box_size
        for x, y in ((edge, edge), (edge, last), (last, edge)):
            for i in range(y, y + 35):
                assert styled[i][x : x + 35] == plain[i][x : x + 35]
        assert all(all(row[:edge] + row[-edge:]) for row in styled)
        assert all(all(row) for row in styled[:edge] + styled[-edge:])


@pytest.mark.parametrize("body", BODIES)
def test_png_single_pixel_modules(body):
    qr = qrcode.QRCode(image_factory="png", box_size=1, border=0)
    qr.add_data("tiny")
    assert qr.make_image(body=body).to_bytes() == qr.make_image().to_bytes()


@pytest.mark.parametrize("factory", ["png", "svg-fragment", "svg-path"])
@pytest.mark.parametrize("style", BODIES)
def test_cli_body(factory, style, tmp_path):
    out = tmp_path / ("test.png" if factory == "png" else "test.svg")
    main(
        [
            "example",
            f"--factory={factory}",
            f"--factory-drawer={style}",
            f"--output={out}",
        ]
    )
    assert (
        out.read_bytes()
        == qrcode.make("example", image_factory=factory, body=style).to_bytes()
    )


@pytest.mark.parametrize("body", BODIES)
def test_body_spans(body):
    shape = BODY_SHAPES[body]
    for size in range(1, 41):
        rows = list(shape.spans(size, shape.corners()))
        assert len(rows) == size
        assert rows == rows[::-1]
        assert all(0 <= left <= right <= size for left, right in rows)


@pytest.mark.parametrize("body", BODIES)
def test_antialias_matches_supersampled_coverage(body):
    """Compare the packed tiles with an independent full-image box filter."""
    image = pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory="png", box_size=5, border=1)
    qr.add_data("coverage")
    options = {"body": body, "eye": "leaf", "eye_center": "circle"}
    actual = image.open(io.BytesIO(qr.make_image(**options).to_bytes())).convert("L")
    qr.box_size *= 4
    high = qr.make_image(**options, antialias=False).to_bytes()
    expected = (
        image.open(io.BytesIO(high))
        .convert("L")
        .resize(actual.size, image.Resampling.BOX)
    )
    # Four-bit greyscale rounds to the nearest multiple of 17.
    assert (
        max(
            abs(a - b)
            for a, b in zip(actual.tobytes(), expected.tobytes(), strict=True)
        )
        <= 9
    )
