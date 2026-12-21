import io
import shutil
import subprocess

import pytest

import qrcode

STYLES = ("rounded", "soft", "squircle", "leaf", "bevel")


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize(
    "factory", ["svg", "svg-fill", "svg-fragment", "svg-path", "svg-path-fill"]
)
def test_svg_eyes(factory, style):
    img = qrcode.make(
        "test",
        image_factory=factory,
        eye=style,
        eye_center="squircle",
        fill_color="#153451",
        box_size=3,
        border=2,
    )
    root = img.get_image()
    paths = [child for child in root if str(child.tag) == "path"]
    if factory.startswith("svg-path"):
        assert len(paths) == 1
        assert paths[0].get("fill") == "#153451"
    else:
        assert len(paths) == 3
        assert root.get("fill") == "#153451"
    # Leaf frames have two curved corners per contour. The centre has four.
    assert sum(path.attrib["d"].count("C") for path in paths) == (
        24 if style == "leaf" else 36
    )


@pytest.mark.parametrize("style", STYLES)
def test_eye_geometry(style):
    pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(box_size=7, border=0)
    qr.add_data("test")
    base = qr.make_image(image_factory="pil").get_image().convert("RGB")
    img = qr.make_image(eye=style)
    pixels = img.get_image()
    for row in range(img.width):
        for col in range(img.width):
            if img.is_eye(row, col):
                continue
            x, y = col * 7, row * 7
            box = (x, y, x + 7, y + 7)
            assert pixels.crop(box).tobytes() == base.crop(box).tobytes()
    last = pixels.width - 49
    for x, y in ((0, 0), (last, 0), (0, last)):
        for offset in range(49):
            expected = (0, 0, 0) if offset // 7 in (0, 2, 3, 4, 6) else (255, 255, 255)
            assert pixels.getpixel((x + offset, y + 24)) == expected
            assert pixels.getpixel((x + 24, y + offset)) == expected


@pytest.mark.parametrize("factory", ["png", "pil", "svg", "svg-path"])
@pytest.mark.parametrize("style", STYLES)
def test_center_matches_frame_by_default(factory, style):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("test")
    default = qr.make_image(eye=style).to_bytes()
    assert default == qr.make_image(eye=style, eye_center=style).to_bytes()
    assert default != qr.make_image(eye=style, eye_center="square").to_bytes()


def test_independent_center():
    pytest.importorskip("PIL.Image")
    img = qrcode.make("test", eye_center="leaf", back_color="transparent", border=0)
    pixels = img.get_image()
    assert pixels.getpixel((0, 0))[3] == 255
    assert pixels.getpixel((20, 20))[3] == 255
    assert pixels.getpixel((49, 20))[3] == 0
    assert pixels.getpixel((35, 35))[3] == 255


@pytest.mark.parametrize(
    ("frame", "center"),
    [("leaf", "bad"), ("gapped-circle", "leaf"), ("", "rounded"), ("leaf", "")],
)
@pytest.mark.parametrize("factory", ["png", "svg"])
def test_invalid_eyes(frame, center, factory):
    with pytest.raises(ValueError, match="Invalid eye"):
        qrcode.make("test", image_factory=factory, eye=frame, eye_center=center)


@pytest.mark.parametrize(
    "options",
    [{"eye": style} for style in STYLES]
    + [{"eye_center": "circle"}, {"eye": "rounded", "eye_center": "circle"}],
)
@pytest.mark.parametrize("factory", ["png", "pil", "svg-path-fill"])
def test_eye_decode(options, factory):
    """Exercise real decoders where the optional system tools are available."""
    image = pytest.importorskip("PIL.Image")
    filters = pytest.importorskip("PIL.ImageFilter")
    zbar = shutil.which("zbarimg")
    rsvg = shutil.which("rsvg-convert")
    if not zbar or (factory == "svg-path-fill" and not rsvg):
        pytest.skip("Install zbarimg and rsvg-convert for scan tests")
    data = "https://github.com/lincolnloop/python-qrcode"
    raw = qrcode.make(data, image_factory=factory, **options).to_bytes()
    if factory == "svg-path-fill":
        raw = subprocess.check_output([rsvg], input=raw)
    original = image.open(io.BytesIO(raw)).convert("RGB")
    small = original.resize((original.width // 2,) * 2)
    for capture in (
        original,
        small.rotate(12, expand=True, fillcolor="white"),
        small.filter(filters.GaussianBlur(0.8)),
    ):
        buf = io.BytesIO()
        capture.save(buf, "PNG")
        assert (
            subprocess.check_output(
                [zbar, "--quiet", "--raw", "-"], input=buf.getvalue()
            ).strip()
            == data.encode()
        )


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize(("box", "border", "palette"), [(3, 0, True), (6, 3, False)])
@pytest.mark.parametrize("antialias", [True, False])
def test_png_eyes(style, box, border, palette, antialias):
    from qrcode.tests.test_qrcode_pure_png import expected_rows, read_png

    qr = qrcode.QRCode(box_size=box, border=border)
    qr.add_data("test")
    colors = {"fill_color": "#153451", "back_color": "transparent"} if palette else {}
    img = qr.make_image(image_factory="png", eye=style, antialias=antialias, **colors)
    kind, chunks, rows, _ = read_png(img.to_bytes())
    full = 15 if antialias else 1
    dark, light = (full, 0) if palette else (0, full)
    assert kind == (3 if palette else 0)
    if palette:
        assert chunks[b"tRNS"] == bytes(range(0, 256, 255 // full))
    # Check all three eyes (including the reflected leaf), and ensure every
    # pixel outside the finders still matches the matrix and quiet zone.
    expected = expected_rows(qr, dark, light)
    edge = border * box
    width = 7 * box
    last = len(rows) - edge - width
    first = [row[edge : edge + width] for row in rows[edge : edge + width]]
    square = [row[edge : edge + width] for row in expected[edge : edge + width]]
    # Soft corners are under a pixel at these sizes without antialiasing.
    assert (first == square) == (style == "soft" and not antialias)
    for i, line in enumerate(first):
        assert line[width // 2] == expected[edge + i][edge + width // 2]
        assert first[width // 2][i] == expected[edge + width // 2][edge + i]
        expected[edge + i][edge : edge + width] = line
        expected[edge + i][last : last + width] = line[::-1]
        expected[last + i][edge : edge + width] = first[-1 - i]
    assert rows == expected


def test_png_square_and_single_pixel_eyes():
    for box in (1, 7):
        qr = qrcode.QRCode(box_size=box, image_factory="png")
        qr.add_data("test")
        plain = qr.make_image().to_bytes()
        assert qr.make_image(eye="square").to_bytes() == plain
        if box == 1:
            assert qr.make_image(eye="leaf").to_bytes() == plain


def test_png_eyes_without_pillow(monkeypatch):
    import sys

    from qrcode.image import PngImage, PyPNGImage

    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)
    assert PyPNGImage is PngImage
    for options in ({"eye": "leaf"}, {"eye_center": "squircle"}):
        img = qrcode.make("test", **options)
        assert isinstance(img, PngImage)
        assert (
            img.to_bytes()
            == qrcode.make("test", image_factory="png", **options).to_bytes()
        )


@pytest.mark.parametrize(
    ("factory", "old", "new", "style"),
    [
        ("svg-path", "module_drawer", "body", "circle"),
        ("png", "eye_drawer", "eye", "leaf"),
        (None, "module_drawer", "body", "rounded"),
    ],
)
def test_deprecated_style_names(factory, old, new, style):
    if factory is None:
        pytest.importorskip("PIL.Image")
    with pytest.warns(
        DeprecationWarning, match=f"{old} is deprecated, use {new}"
    ) as caught:
        legacy = qrcode.make("test", image_factory=factory, **{old: style})
    assert caught[0].filename == __file__
    current = qrcode.make("test", image_factory=factory, **{new: style})
    assert legacy.to_bytes() == current.to_bytes()
    with pytest.raises(TypeError, match=f"both {new} and {old}"):
        qrcode.make("test", image_factory=factory, **{old: style, new: style})


def test_body_eye_and_center():
    pytest.importorskip("PIL.Image")
    from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

    img = qrcode.make("test", body="rounded", eye="leaf", eye_center="squircle")
    assert isinstance(img.module_drawer, RoundedModuleDrawer)
    assert img.eye_drawer.frame == "leaf"
    assert img.eye_drawer.center == "squircle"
    with pytest.warns(DeprecationWarning, match="module_drawer"):
        legacy = qrcode.make(
            "test",
            module_drawer=RoundedModuleDrawer(),
            eye="leaf",
            eye_center="squircle",
        )
    assert legacy.to_bytes() == img.to_bytes()


@pytest.mark.parametrize("factory", ["png", "pil", "svg", "svg-path"])
@pytest.mark.parametrize(
    "name",
    ["gapped-circle", "gapped-square", "vertical-bars", "horizontal-bars"],
)
def test_eye_names_are_whole_patterns_only(factory, name):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    with pytest.raises(ValueError, match="Invalid eye"):
        qrcode.make("test", image_factory=factory, eye=name)


@pytest.mark.parametrize("factory", ["pil", "svg", "svg-path"])
def test_legacy_gapped_square_eye(factory):
    alias = "gapped-square"
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    cls, kwargs = qrcode.image.resolve_factory(factory).drawer_aliases[alias]
    with pytest.warns(DeprecationWarning, match=cls.__name__):
        legacy = qrcode.make("test", image_factory=factory, eye_drawer=alias)
    explicit = qrcode.make("test", image_factory=factory, eye=cls(**kwargs))
    assert legacy.to_bytes() == explicit.to_bytes()
    with pytest.raises(TypeError, match="both eye and eye_drawer"):
        qrcode.make("test", image_factory=factory, eye="leaf", eye_drawer=alias)


@pytest.mark.parametrize("factory", ["pil", "svg", "svg-path"])
@pytest.mark.parametrize("alias", ["circle", "gapped-circle"])
def test_dotted_drawers_are_body_only(factory, alias):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    cls, kwargs = qrcode.image.resolve_factory(factory).drawer_aliases[alias]
    for options in (
        {"eye": cls(**kwargs)},
        {"eye_drawer": alias},
        {"eye_drawer": cls(**kwargs)},
    ):
        with pytest.raises(ValueError, match="Dotted eyes"):
            qrcode.make("test", image_factory=factory, **options)
    assert qrcode.make(
        "test", image_factory=factory, body=alias, eye_center="circle"
    ).to_bytes()


def test_circular_center_keeps_square_frame():
    from qrcode.tests.test_qrcode_pure_png import read_png

    img = qrcode.make(
        "test",
        image_factory="png",
        eye_center="circle",
        border=0,
        box_size=10,
        antialias=False,
    )
    _, _, rows, _ = read_png(img.to_bytes())
    for y in range(70):
        for x in range(70):
            radius_squared = (x - 34.5) ** 2 + (y - 34.5) ** 2
            dark = min(x, y, 69 - x, 69 - y) < 10 or radius_squared < 15**2
            assert rows[y][x] == int(not dark)


@pytest.mark.parametrize("factory", ["png", "pil", "svg", "svg-path", "svg-fragment"])
@pytest.mark.parametrize("style", ["circle", "cushion", "extra-rounded"])
def test_center_only_styles(factory, style):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = qrcode.QRCode(image_factory=factory)
    qr.add_data("test")
    with pytest.raises(ValueError, match=f'eye_center="{style}"'):
        qr.make_image(eye=style)
    assert qr.make_image(eye_center=style).to_bytes() != qr.make_image().to_bytes()
