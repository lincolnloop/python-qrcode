import io
import re
import shutil
import subprocess

import pytest

import qrcode
from qrcode.console_scripts import main
from qrcode.image.styles.body import BODY_SHAPES
from qrcode.image.svg import SvgPathImage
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


@pytest.mark.parametrize("factory", ["svg", "svg-path"])
@pytest.mark.parametrize("alignment", ["square", "rounded", "body"])
@pytest.mark.parametrize("body", ["horizontal-bars", "vertical-bars"])
def test_svg_bars_beside_alignment_patterns(body, alignment, factory):
    """
    Every dark data module is in one bar, including those in a run which
    starts or ends in an alignment pattern that isn't drawn with the body.
    """
    qr = qrcode.QRCode(version=7, box_size=10, border=0)
    qr.add_data("bars")
    img = qr.make_image(image_factory=factory, body=body, alignment=alignment)

    horizontal = body == "horizontal-bars"
    # The start of each bar, how far its first straight side goes, and whether
    # the end which that side leads to is round.
    bars = re.findall(
        rf"M([\d.]+),([\d.]+){'h' if horizontal else 'v'}([\d.]+)([ahv])",
        img.to_bytes().decode(),
    )
    drawn = []
    for x, y, length, end in bars:
        start, across = (float(x), y) if horizontal else (float(y), x)
        first = int(start // 10)
        stop = start + float(length) + (5 if end == "a" else 0)
        assert stop % 10 == 0
        # Bars are 8 wide, and an "M" is at the top or the right of one.
        line = int(float(across) // 10)
        drawn += [
            (line, i) if horizontal else (i, line)
            for i in range(first, int(stop) // 10)
        ]
    expected = [
        (row, col)
        for row, modules in enumerate(qr.modules)
        for col, dark in enumerate(modules)
        if dark
        and not img.is_eye(row, col)
        and (alignment == "body" or not img.is_alignment(row, col))
    ]
    assert sorted(drawn) == expected


def test_svg_bar_ends_beside_alignment_pattern():
    """Bars are straight where they meet a module drawn some other way."""
    qr = qrcode.QRCode(version=2, box_size=10, border=0)
    qr.add_data("bars")
    qr.make()
    # The alignment pattern is in rows and columns 16 to 20.
    qr.modules[17] = [False] * 25
    for col in (14, 15, 16, 20, 21, 22):
        qr.modules[17][col] = True
    img = qr.make_image(image_factory="svg-path", body="horizontal-bars")
    path = img.path.get("d")
    assert "M145,171h15v8h-15a5,4 0 0 1 0,-8z" in path
    assert "M210,171h15a5,4 0 0 1 0,8h-15z" in path


def test_svg_bar_starts_after_a_module_left_out():
    """The rest of a bar is drawn if a subclass leaves out its first module."""

    class Gap(SvgPathImage):
        def drawrect_context(self, row, col, qr):
            if col != 8:
                super().drawrect_context(row, col, qr)

    qr = qrcode.QRCode(version=1, box_size=10, border=0)
    qr.add_data("bars")
    qr.make()
    qr.modules[10] = [8 <= col < 12 for col in range(21)]
    img = qr.make_image(image_factory=Gap, body="horizontal-bars")
    assert "M90,101h25a5,4 0 0 1 0,8h-25z" in img.path.get("d")
