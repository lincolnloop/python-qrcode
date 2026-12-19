import copy
import io
import warnings

import pytest

import qrcode
import qrcode.util
from qrcode.tests.consts import BLACK, RED, UNICODE_TEXT, WHITE

Image = pytest.importorskip("PIL.Image", reason="PIL is not installed")

if Image:
    from qrcode.image.pil import PilImage
    from qrcode.image.styledpil import StyledPilImage
    from qrcode.image.styles import colormasks, moduledrawers


def test_render_pil():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image()
    img.save(io.BytesIO())
    assert isinstance(img.get_image(), Image.Image)


@pytest.mark.parametrize("back_color", ["TransParent", "red", (255, 195, 235)])
def test_render_pil_background(back_color):
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(back_color="TransParent")
    img.save(io.BytesIO())


def test_render_pil_with_rgb_color_tuples():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(back_color=(255, 195, 235), fill_color=(55, 95, 35))
    img.save(io.BytesIO())


def test_render_with_pattern():
    qr = qrcode.QRCode(mask_pattern=3)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image()
    img.save(io.BytesIO())


def test_render_styled_Image():
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=StyledPilImage)
    img.save(io.BytesIO())


def test_render_styled_with_embedded_image():
    embedded_img = Image.new("RGB", (10, 10), color="red")
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=StyledPilImage, embedded_image=embedded_img)
    img.save(io.BytesIO())


@pytest.mark.parametrize(
    ("size", "expected_box"),
    [
        ((3, 1), (100, 130, 190, 160)),
        ((1, 3), (130, 100, 160, 190)),
        ((1, 1), (100, 100, 190, 190)),
        ((1000, 1), (100, 144, 190, 145)),
    ],
)
def test_embedded_image_proportions(size, expected_box):
    from PIL import ImageChops

    qr = qrcode.QRCode(version=1, box_size=10, error_correction=qrcode.ERROR_CORRECT_H)
    # With version 1 and the default border, the centered logo fits a 90px square.
    qr.add_data("QR")
    plain = qr.make_image(image_factory=StyledPilImage).get_image()
    with_logo = qr.make_image(
        image_factory=StyledPilImage, embedded_image=Image.new("RGB", size, "red")
    ).get_image()
    assert ImageChops.difference(plain, with_logo).getbbox() == expected_box


def test_render_styled_with_embedded_image_path(tmp_path):
    tmpfile = str(tmp_path / "test.png")
    embedded_img = Image.new("RGB", (10, 10), color="red")
    embedded_img.save(tmpfile)
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=StyledPilImage, embedded_image_path=tmpfile)
    img.save(io.BytesIO())


@pytest.mark.parametrize(
    "drawer",
    [
        moduledrawers.pil.CircleModuleDrawer,
        moduledrawers.pil.GappedCircleModuleDrawer,
        moduledrawers.pil.GappedSquareModuleDrawer,
        moduledrawers.pil.HorizontalBarsDrawer,
        moduledrawers.pil.RoundedModuleDrawer,
        moduledrawers.pil.SquareModuleDrawer,
        moduledrawers.pil.VerticalBarsDrawer,
    ],
)
def test_render_styled_with_drawer(drawer):
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(
        image_factory=StyledPilImage,
        body=drawer(),
    )
    img.save(io.BytesIO())


@pytest.mark.parametrize(
    "mask",
    [
        colormasks.SolidFillColorMask(),
        colormasks.SolidFillColorMask(back_color=WHITE, front_color=RED),
        colormasks.SolidFillColorMask(back_color=(255, 0, 255, 255), front_color=RED),
        colormasks.RadialGradiantColorMask(
            back_color=WHITE, center_color=BLACK, edge_color=RED
        ),
        colormasks.SquareGradiantColorMask(
            back_color=WHITE, center_color=BLACK, edge_color=RED
        ),
        colormasks.HorizontalGradiantColorMask(
            back_color=WHITE, left_color=RED, right_color=BLACK
        ),
        colormasks.VerticalGradiantColorMask(
            back_color=WHITE, top_color=RED, bottom_color=BLACK
        ),
        colormasks.ImageColorMask(
            back_color=WHITE, color_mask_image=Image.new("RGB", (10, 10), color="red")
        ),
    ],
)
def test_render_styled_with_mask(mask):
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=StyledPilImage, color_mask=mask)
    img.save(io.BytesIO())


def test_embedded_image_and_error_correction(tmp_path):
    "If an embedded image is specified, error correction should be the highest so the QR code is readable"
    tmpfile = str(tmp_path / "test.png")
    embedded_img = Image.new("RGB", (10, 10), color="red")
    embedded_img.save(tmpfile)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)

    message = (
        "Low error correction level with an embedded image might lead to unreadable QR codes. "
        "Use ERROR_CORRECT_H for better results."
    )

    with pytest.warns(match=message) as warned:
        qr.make_image(image_factory=StyledPilImage, embedded_image_path=tmpfile)
    assert warned[0].filename == __file__
    with pytest.warns(match=message):
        qr.make_image(image_factory=StyledPilImage, embedded_image=embedded_img)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_M)
    qr.add_data(UNICODE_TEXT)
    with pytest.warns(match=message):
        qr.make_image(image_factory=StyledPilImage, embedded_image_path=tmpfile)
    with pytest.warns(match=message):
        qr.make_image(image_factory=StyledPilImage, embedded_image=embedded_img)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_Q)
    qr.add_data(UNICODE_TEXT)
    with pytest.warns(match=message):
        qr.make_image(image_factory=StyledPilImage, embedded_image_path=tmpfile)
    with pytest.warns(match=message):
        qr.make_image(image_factory=StyledPilImage, embedded_image=embedded_img)

    # The only accepted correction level when an embedded image is provided
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        qr.make_image(image_factory=StyledPilImage, embedded_image_path=tmpfile)
        qr.make_image(image_factory=StyledPilImage, embedded_image=embedded_img)


def test_shortcut():
    qrcode.make("image")


@pytest.mark.parametrize("mode", ["L", "P", "RGB", "RGBA", "CMYK"])
@pytest.mark.parametrize("back_color", [(255, 255, 255), (255, 255, 255, 0)])
def test_image_color_mask_modes(mode, back_color):
    source = Image.new("RGB", (2, 2), (20, 40, 60)).convert(mode)
    original = source.tobytes()
    mask = colormasks.ImageColorMask(back_color=back_color, color_mask_image=source)
    qr = qrcode.QRCode(box_size=2)
    qr.add_data("color modes")
    img = qr.make_image(image_factory=StyledPilImage, color_mask=mask).get_image()
    output_mode = "RGBA" if len(back_color) == 4 else "RGB"
    assert img.getpixel((0, 0)) == back_color
    assert img.getpixel((8, 8)) == source.convert(output_mode).getpixel((0, 0))
    assert source.mode == mode
    assert source.tobytes() == original


@pytest.mark.parametrize("mode", ["L", "P"])
def test_image_color_mask_modes_from_file(mode, tmp_path):
    source = Image.new("RGB", (2, 2), (20, 40, 60)).convert(mode)
    path = tmp_path / "mask.png"
    source.save(path)
    mask = colormasks.ImageColorMask(color_mask_path=path)
    qr = qrcode.QRCode(box_size=2)
    qr.add_data("color modes")
    img = qr.make_image(image_factory=StyledPilImage, color_mask=mask).get_image()
    assert img.getpixel((8, 8)) == source.convert("RGB").getpixel((0, 0))


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"fill_color": "red"}, {(255, 0, 0), (255, 255, 255)}),
        ({"back_color": "Blue"}, {(0, 0, 0), (0, 0, 255)}),
        ({"fill_color": (255, 255, 255), "back_color": "black"}, {WHITE, BLACK}),
        ({"back_color": "transparent"}, {(0, 0, 0, 255), (255, 255, 255, 0)}),
        ({"fill_color": "#ff000080"}, {(255, 0, 0, 128), (255, 255, 255, 255)}),
    ],
)
def test_styled_image_uses_fill_and_back_color(kwargs, expected):
    qr = qrcode.QRCode()
    qr.add_data("x")
    img = qr.make_image(image_factory=StyledPilImage, **kwargs).get_image()
    assert {color for _, color in img.getcolors(1000)} == expected


def test_styled_image_rejects_colors_with_a_color_mask():
    qr = qrcode.QRCode()
    qr.add_data("x")
    with pytest.raises(ValueError, match="color_mask"):
        qr.make_image(
            image_factory=StyledPilImage,
            fill_color="red",
            color_mask=colormasks.SolidFillColorMask(),
        )


@pytest.mark.parametrize(
    ("kwargs", "pil_equivalent"),
    [
        ({"fill_color": 255}, {"fill_color": "red"}),
        (
            {"fill_color": 0, "back_color": 0x00FF00},
            {"fill_color": "black", "back_color": "lime"},
        ),
        ({"fill_color": None}, {}),
        ({"back_color": None}, {}),
    ],
)
def test_styled_image_takes_number_and_none_colors(kwargs, pil_equivalent):
    """Numbers mean what they do to PilImage; ``None`` means the default."""
    from qrcode.image.styledpil import StyledPilImage

    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=StyledPilImage, **kwargs)
    expected = qr.make_image(image_factory=StyledPilImage, **pil_equivalent)
    assert img.tobytes() == expected.tobytes()


def test_low_error_correction_warning_points_at_the_caller():
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)

    with pytest.warns(UserWarning, match="Low error correction") as warned:
        qr.make_image(
            image_factory=StyledPilImage,
            embedded_image=Image.new("RGB", (10, 10), color="red"),
        )

    assert warned[0].filename == __file__


def _pil_factory(name):
    return PilImage if name == "PilImage" else StyledPilImage


@pytest.mark.parametrize("factory", ["PilImage", "StyledPilImage"])
def test_copy_pil_image(factory):
    img = qrcode.make("test", image_factory=_pil_factory(factory))

    copied = copy.copy(img)

    assert copied.size == img.size
    assert copied.tobytes() == img.tobytes()


@pytest.mark.parametrize("factory", ["PilImage", "StyledPilImage"])
def test_pil_image_attribute_before_init(factory):
    # A copy has no _img until its state is restored, and looking anything up
    # on it then must not recurse.
    img = object.__new__(_pil_factory(factory))

    with pytest.raises(AttributeError):
        img.size  # noqa: B018


def test_pil_image_missing_attribute():
    img = qrcode.make("test")

    with pytest.raises(AttributeError):
        img.not_an_attribute  # noqa: B018


def test_draw_embedded_image_is_only_called_with_an_image():
    # Subclasses may override it without checking for an image themselves.
    class Logo(StyledPilImage):
        def draw_embedded_image(self):
            assert self.embedded_image is not None

    qrcode.make("test", image_factory=Logo)


def test_pil_string_factory_aliases_and_exports():
    assert qrcode.image.PilImage is PilImage
    assert qrcode.image.StyledPilImage is StyledPilImage
    assert isinstance(qrcode.make("test", image_factory="pil"), PilImage)
    assert isinstance(qrcode.make("test", image_factory="styled-pil"), StyledPilImage)


def test_auto_selects_styled_pil_for_styling_kwargs():
    img = qrcode.make("test", body="rounded", eye="square")
    assert isinstance(img, StyledPilImage)
    assert isinstance(img.module_drawer, moduledrawers.pil.RoundedModuleDrawer)
    assert isinstance(img.eye_drawer, moduledrawers.pil.SquareModuleDrawer)

    logo = Image.new("RGB", (10, 10), "red")
    img2 = qrcode.make("test", error_correction="H", embedded_image=logo)
    assert isinstance(img2, StyledPilImage)

    img3 = qrcode.make("test", eye_center="circle")
    assert isinstance(img3, StyledPilImage)
    assert img3.eye_drawer.frame == "square"
    assert img3.eye_drawer.center == "circle"

    img4 = qrcode.make("test", color_mask=colormasks.SolidFillColorMask())
    assert isinstance(img4, StyledPilImage)

    # Explicit PilImage does not auto-switch.
    with pytest.raises(TypeError, match="unexpected arguments: body"):
        qrcode.make("test", image_factory="pil", body="rounded")

    # Per-call factory overrides constructor factory, including styling kwargs.
    qr = qrcode.QRCode(image_factory="pil")
    qr.add_data("test")
    overridden = qr.make_image(image_factory="styled-pil", body="rounded")
    assert isinstance(overridden, StyledPilImage)

    # Repeated alias resolutions return independent drawer instances.
    second = qr.make_image(image_factory="styled-pil", body="rounded")
    assert overridden.module_drawer is not second.module_drawer


@pytest.mark.parametrize(
    ("alias", "expected_cls"),
    [
        ("square", moduledrawers.pil.SquareModuleDrawer),
        ("gapped-square", moduledrawers.pil.GappedSquareModuleDrawer),
        ("circle", moduledrawers.pil.CircleModuleDrawer),
        ("gapped-circle", moduledrawers.pil.GappedCircleModuleDrawer),
        ("rounded", moduledrawers.pil.RoundedModuleDrawer),
        ("vertical-bars", moduledrawers.pil.VerticalBarsDrawer),
        ("horizontal-bars", moduledrawers.pil.HorizontalBarsDrawer),
    ],
)
def test_styled_pil_drawer_aliases(alias, expected_cls):
    img = qrcode.make("test", image_factory="styled-pil", body=alias)
    assert isinstance(img.module_drawer, expected_cls)


def test_styled_pil_unknown_drawer_alias():
    with pytest.raises(ValueError, match="Unknown drawer 'nope'"):
        qrcode.make("test", image_factory="styled-pil", body="nope")


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_pil_to_bytes_and_dimensions(factory):
    img = qrcode.make("test", image_factory=factory)
    assert img.modules_count == img.width
    data = img.to_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    gif_data = img.to_bytes(format="GIF")
    assert gif_data.startswith(b"GIF")

    with pytest.warns(UserWarning, match=r"\.height returns pixels") as warned:
        height = img.height
    assert height == img.pixel_size
    assert warned[0].filename == __file__


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
@pytest.mark.parametrize(
    ("name", "expected"),
    [("code.jpg", b"\xff\xd8\xff"), ("code.PDF", b"%PDF"), ("code.gif", b"GIF8")],
)
def test_save_format_from_suffix(tmp_path, factory, name, expected):
    img = qrcode.make("test", image_factory=factory, fill_color="red")
    out = tmp_path / name
    img.save(out)
    assert out.read_bytes().startswith(expected)


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
@pytest.mark.parametrize("name", ["code", "code.qr", "code.png"])
def test_save_png_without_known_suffix(tmp_path, factory, name):
    img = qrcode.make("test", image_factory=factory)
    out = tmp_path / name
    img.save(str(out))
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_save_explicit_format_beats_suffix(tmp_path, factory):
    img = qrcode.make("test", image_factory=factory)
    out = tmp_path / "code.jpg"
    img.save(out, format="PNG")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_save_refuses_svg_suffix(tmp_path, factory):
    img = qrcode.make("test", image_factory=factory)
    with pytest.raises(ValueError, match="SVG"):
        img.save(tmp_path / "code.svg")
    assert not (tmp_path / "code.svg").exists()


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_save_kind_is_deprecated(tmp_path, factory):
    img = qrcode.make("test", image_factory=factory)
    out = tmp_path / "code.jpg"
    with pytest.deprecated_call(match="use format instead"):
        img.save(out, kind="PNG")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.deprecated_call(), pytest.raises(ValueError, match="Conflicting"):
        img.save(io.BytesIO(), kind="PNG", format="JPEG")
    with pytest.deprecated_call():
        img.save(io.BytesIO(), kind="png", format="PNG")


def test_none_color_options_mean_the_default():
    plain = qrcode.make("test", image_factory="styled-pil")
    for kwargs in (
        {"color_mask": None},
        {"color_mask": None, "fill_color": "black"},
        {"color_mask": None, "fill_color": None, "back_color": None},
    ):
        img = qrcode.make("test", image_factory="styled-pil", **kwargs)
        assert img.to_bytes() == plain.to_bytes()
    mask = colormasks.SolidFillColorMask(front_color=RED)
    expected = qrcode.make("test", image_factory="styled-pil", color_mask=mask)
    img = qrcode.make(
        "test",
        image_factory="styled-pil",
        color_mask=mask,
        fill_color=None,
        back_color=None,
    )
    assert img.to_bytes() == expected.to_bytes()
