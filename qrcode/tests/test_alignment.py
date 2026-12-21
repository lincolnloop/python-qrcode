"""The 5x5 alignment patterns, which follow the eye style unless told otherwise."""

import io

import pytest

import qrcode
from qrcode.util import pattern_position

BOX = 20
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
RASTER = ["png", "pil"]
SVG = ["svg", "svg-fill", "svg-fragment", "svg-path", "svg-path-fill"]


def make_qr(version=2, box_size=BOX):
    qr = qrcode.QRCode(version=version, box_size=box_size, border=0)
    qr.add_data("test")
    qr.make(fit=False)
    return qr


def centres(version):
    positions = pattern_position(version)
    ends = (positions[0], positions[-1])
    finders = {(ends[0], ends[0]), (ends[0], ends[1]), (ends[1], ends[0])}
    return [(r, c) for r in positions for c in positions if (r, c) not in finders]


def render(qr, factory, **options):
    pytest.importorskip("PIL.Image")
    from PIL import Image

    if factory == "png":
        stream = io.BytesIO()
        qr.make_image(image_factory="png", **options).save(stream)
        return Image.open(stream).convert("RGB")
    return qr.make_image(image_factory=factory, **options).get_image().convert("RGB")


def corners(image, top, left, size=1, box=BOX):
    """
    The colors just inside the corners of a square of modules, clockwise from
    the top left.
    """
    x0, y0 = left * box, top * box
    x1, y1 = x0 + size * box - 1, y0 + size * box - 1
    return [image.getpixel(p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


@pytest.mark.parametrize("factory", RASTER)
def test_alignment_stays_square_with_a_styled_body(factory):
    qr = make_qr()
    image = render(qr, factory, body="circle")
    plain = render(qr, factory)
    box = (16 * BOX, 16 * BOX, 21 * BOX, 21 * BOX)
    assert image.crop(box).tobytes() == plain.crop(box).tobytes()


@pytest.mark.parametrize("factory", RASTER)
def test_alignment_body_draws_modules_with_the_body_shape(factory):
    image = render(make_qr(), factory, body="circle", alignment="body")
    assert corners(image, 16, 16) == [WHITE] * 4


@pytest.mark.parametrize("factory", RASTER)
def test_every_alignment_pattern_is_styled(factory):
    image = render(make_qr(version=7, box_size=8), factory, body="circle")
    assert len(centres(7)) == 6
    for row, col in centres(7):
        assert corners(image, row - 2, col - 2, 5, box=8) == [BLACK] * 4


@pytest.mark.parametrize("factory", RASTER)
def test_alignment_follows_a_leaf_eye(factory):
    image = render(make_qr(version=7), factory, eye="leaf")
    # Every one is turned the same way, with the points at the top left and
    # towards the corner which has no finder pattern.
    for row, col in centres(7):
        assert corners(image, row - 2, col - 2, 5) == [BLACK, WHITE, BLACK, WHITE]


@pytest.mark.parametrize("factory", RASTER)
def test_alignment_follows_the_eye_center(factory):
    image = render(make_qr(), factory, eye_center="circle")
    assert corners(image, 18, 18) == [WHITE] * 4
    assert corners(image, 16, 16, 5) == [BLACK] * 4


@pytest.mark.parametrize("body", ["square", "circle"])
@pytest.mark.parametrize("factory", RASTER)
def test_alignment_has_its_own_style(factory, body):
    image = render(make_qr(), factory, body=body, alignment="rounded")
    assert corners(image, 16, 16, 5) == [WHITE] * 4
    # The finder patterns keep their own style.
    assert corners(image, 0, 0, 7) == [BLACK] * 4


@pytest.mark.parametrize("factory", RASTER)
def test_square_alignment_with_a_styled_eye(factory):
    image = render(make_qr(), factory, eye="rounded", alignment="square")
    assert corners(image, 16, 16, 5) == [BLACK] * 4
    assert corners(image, 0, 0, 7) == [WHITE] * 4


@pytest.mark.parametrize("factory", SVG)
def test_svg_alignment_follows_a_named_eye(factory):
    img = make_qr().make_image(image_factory=factory, eye="leaf")
    paths = [child for child in img.get_image() if str(child.tag) == "path"]
    # Two curved corners for each of the three contours of four patterns.
    assert sum(path.attrib["d"].count("C") for path in paths) == 4 * 6


@pytest.mark.parametrize("factory", SVG)
def test_svg_alignment_has_its_own_style(factory):
    img = make_qr().make_image(image_factory=factory, alignment="rounded")
    paths = [child for child in img.get_image() if str(child.tag) == "path"]
    assert sum(path.attrib["d"].count("C") for path in paths) == 12


def test_svg_alignment_is_square_with_a_styled_body():
    img = make_qr().make_image(image_factory="svg", body="circle")
    squares = [c for c in img.get_image() if c.tag == "rect" and "x" in c.attrib]
    body = make_qr().make_image(image_factory="svg", body="circle", alignment="body")
    old = [c for c in body.get_image() if c.tag == "rect" and "x" in c.attrib]
    # The 16 modules of the ring and the one in the middle.
    assert len(squares) - len(old) == 17


def test_alignment_follows_an_eye_drawer_instance():
    pytest.importorskip("PIL.Image")
    from qrcode.image.styles.moduledrawers.pil import GappedSquareModuleDrawer

    image = render(make_qr(), "pil", eye=GappedSquareModuleDrawer())
    assert corners(image, 16, 16) == [WHITE] * 4


@pytest.mark.parametrize("factory", [*RASTER, "svg", "svg-path"])
@pytest.mark.parametrize("style", ["circle", "cushion", "dots", 5])
def test_invalid_alignment(factory, style):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    with pytest.raises(ValueError, match="alignment"):
        make_qr().make_image(image_factory=factory, alignment=style)


def test_codes_without_alignment_patterns_ignore_the_option():
    for qr in (make_qr(version=1), qrcode.MicroQRCode()):
        qr.add_data("1")
        plain = qr.make_image(image_factory="png").to_bytes()
        image = qr.make_image(image_factory="png", alignment="rounded")
        assert image.to_bytes() == plain


def test_rmqr_refuses_an_alignment_style():
    qr = qrcode.RMQRCode()
    qr.add_data("test")
    with pytest.raises(ValueError, match="alignment"):
        qr.make_image(image_factory="png", alignment="rounded")
    qr.make_image(image_factory="png", alignment="body")


def test_cli_alignment(tmp_path):
    from qrcode.console_scripts import main

    old, new = tmp_path / "old.png", tmp_path / "new.png"
    common = ["--body=circle", "--qr-version=2", "test"]
    main([f"--output={old}", "--alignment=body", *common])
    main([f"--output={new}", *common])
    assert old.read_bytes() != new.read_bytes()


@pytest.mark.parametrize("factory", ["png", "pil", "svg", "svg-path"])
def test_cli_alignment_with_each_factory(tmp_path, factory):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    from qrcode.console_scripts import main

    output = tmp_path / ("code.svg" if factory.startswith("svg") else "code.png")
    main([f"--factory={factory}", f"--output={output}", "--alignment=leaf", "test"])
    assert output.stat().st_size


def test_cli_refuses_an_alignment_style_for_rmqr(capsys):
    from qrcode.console_scripts import main

    with pytest.raises(SystemExit):
        main(["--rmqr", "--alignment=leaf", "test"])
    assert "--alignment can't be used with --rmqr" in capsys.readouterr().err
