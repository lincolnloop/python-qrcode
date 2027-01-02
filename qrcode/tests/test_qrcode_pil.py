import copy
import io
import itertools
import random
import warnings

import pytest

import qrcode
import qrcode.util
from qrcode.tests.consts import BLACK, RED, UNICODE_TEXT, WHITE

Image = pytest.importorskip("PIL.Image", reason="PIL is not installed")

if Image:
    from PIL import ImageChops, features

    from qrcode.image.pil import PilImage, _with_palette
    from qrcode.image.styles import colormasks, moduledrawers


@pytest.mark.parametrize("eye", [None, "leaf"])
@pytest.mark.parametrize("alignment", [None, "body", "square", "rounded"])
@pytest.mark.parametrize(
    "options",
    [{}, {"eye_color": "red"}, {"fill_color": "navy", "back_color": "transparent"}],
)
@pytest.mark.parametrize(("box_size", "border"), [(1, 0), (3, 4)])
def test_styled_squares_are_drawn_all_at_once(
    eye, alignment, options, box_size, border
):
    class Individual(PilImage):
        def pixel_box(self, row, col):
            return super().pixel_box(row, col)

    qr = qrcode.QRCode(version=7, box_size=box_size, border=border)
    qr.add_data(UNICODE_TEXT)
    options = {"eye": eye, "alignment": alignment, **options}
    expected = qr.make_image(image_factory=Individual, **options).get_image()
    actual = qr.make_image(image_factory=PilImage, **options).get_image()
    assert actual.mode == expected.mode
    assert actual.tobytes() == expected.tobytes()


def test_eye_points_may_be_lists():
    class Lists(PilImage):
        def draw_eye(self, x, y, contours):
            lists = [[[list(p) for p in corner] for corner in c] for c in contours]
            super().draw_eye(x, y, lists)

    img, usual = (
        qrcode.make("test", image_factory=factory, eye="leaf").get_image()
        for factory in (Lists, PilImage)
    )
    assert img.tobytes() == usual.tobytes()


def test_styled_squares_keep_what_a_subclass_drew():
    class Marked(PilImage):
        def init_new_image(self):
            super().init_new_image()
            self._img.putpixel((1, 1), RED)

    img = qrcode.make("test", image_factory=Marked, eye="leaf")
    assert img.get_image().getpixel((1, 1)) == RED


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
    img = qr.make_image(back_color=back_color)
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
    img = qr.make_image(image_factory=PilImage)
    img.save(io.BytesIO())


def test_render_styled_with_embedded_image():
    embedded_img = Image.new("RGB", (10, 10), color="red")
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PilImage, embedded_image=embedded_img)
    img.save(io.BytesIO())


@pytest.mark.parametrize(
    ("size", "expected_box"),
    [
        ((3, 1), (110, 133, 180, 156)),
        ((1, 3), (133, 110, 156, 180)),
        ((1, 1), (110, 110, 180, 180)),
        ((1000, 1), (110, 144, 180, 145)),
    ],
)
def test_embedded_image_proportions(size, expected_box):
    from PIL import ImageChops

    qr = qrcode.QRCode(version=1, box_size=10, error_correction=qrcode.ERROR_CORRECT_H)
    # The 21 modules of version 1 are 210px, so the centered logo fits a 70px square.
    qr.add_data("QR")
    plain = qr.make_image(image_factory=PilImage).get_image().convert("RGB")
    with_logo = qr.make_image(
        image_factory=PilImage, embedded_image=Image.new("RGB", size, "red")
    ).get_image()
    assert ImageChops.difference(plain, with_logo).getbbox() == expected_box


@pytest.mark.parametrize("back_color", ["white", "transparent"])
@pytest.mark.parametrize(
    ("mode", "options"),
    [
        ("P", {}),
        ("LA", {}),
        ("L", {"transparency": 255}),
        ("RGB", {"transparency": (255, 255, 255)}),
    ],
)
def test_embedded_image_transparency(mode, options, back_color):
    # The 21 modules of version 1 are 210px, so the logo fills a 70px square.
    logo = Image.new("RGBA", (70, 70), (255, 255, 255, 0))
    logo.paste("black", (20, 20, 50, 50))
    stream = io.BytesIO()
    logo.convert(mode).save(stream, format="PNG", **options)
    qr = qrcode.QRCode(version=1, box_size=10, error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data("QR")
    plain = qr.make_image(image_factory=PilImage, back_color=back_color)
    expected = plain.get_image().convert("RGBA")
    expected.alpha_composite(logo, (110, 110))

    img = qr.make_image(
        image_factory=PilImage, back_color=back_color, embedded_image=Image.open(stream)
    )

    # Premultiplied, as the color of a clear pixel doesn't show.
    actual = img.get_image().convert("RGBA").convert("RGBa")
    assert actual.tobytes() == expected.convert("RGBa").tobytes()


@pytest.mark.parametrize("mode", ["RGBA", "LA", "PA"])
def test_embedded_image_with_alpha_saves_as_jpeg(tmp_path, mode):
    """A logo's transparency doesn't give an opaque code an alpha channel."""
    logo = Image.new("RGBA", (90, 90), (255, 0, 0, 128)).convert(mode)
    img = qrcode.make(
        "test", image_factory="pil", error_correction="H", embedded_image=logo
    )
    assert img.mode == "RGB"
    out = tmp_path / "code.jpg"
    img.save(out)
    assert out.read_bytes().startswith(b"\xff\xd8\xff")


@pytest.mark.parametrize("mode", ["P", "1"])
def test_embedded_image_resample_of_palette_images(mode):
    # Pillow resizes these modes with NEAREST whatever the filter.
    logo = Image.linear_gradient("L").convert(mode)
    images = [
        qrcode.make(
            "QR", error_correction="H", embedded_image=logo, embedded_image_resample=r
        )
        for r in (Image.Resampling.NEAREST, Image.Resampling.LANCZOS)
    ]
    assert images[0].tobytes() != images[1].tobytes()


def test_render_styled_with_embedded_image_path(tmp_path):
    tmpfile = str(tmp_path / "test.png")
    embedded_img = Image.new("RGB", (10, 10), color="red")
    embedded_img.save(tmpfile)
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PilImage, embedded_image_path=tmpfile)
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
        image_factory=PilImage,
        body=drawer(),
    )
    img.save(io.BytesIO())


@pytest.mark.parametrize(
    "mask",
    [
        colormasks.SolidFillColorMask(),
        colormasks.SolidFillColorMask(back_color=WHITE, front_color=RED),
        colormasks.SolidFillColorMask(back_color=(255, 0, 255, 255), front_color=RED),
        colormasks.RadialGradientColorMask(
            back_color=WHITE, center_color=BLACK, edge_color=RED
        ),
        colormasks.SquareGradientColorMask(
            back_color=WHITE, center_color=BLACK, edge_color=RED
        ),
        colormasks.HorizontalGradientColorMask(
            back_color=WHITE, left_color=RED, right_color=BLACK
        ),
        colormasks.VerticalGradientColorMask(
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
    img = qr.make_image(image_factory=PilImage, color_mask=mask)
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
        "Use error correction level H for better results."
    )

    with pytest.warns(match=message) as warned:
        qr.make_image(image_factory=PilImage, embedded_image_path=tmpfile)
    assert warned[0].filename == __file__
    with pytest.warns(match=message):
        qr.make_image(image_factory=PilImage, embedded_image=embedded_img)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_M)
    qr.add_data(UNICODE_TEXT)
    with pytest.warns(match=message):
        qr.make_image(image_factory=PilImage, embedded_image_path=tmpfile)
    with pytest.warns(match=message):
        qr.make_image(image_factory=PilImage, embedded_image=embedded_img)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_Q)
    qr.add_data(UNICODE_TEXT)
    with pytest.warns(match=message):
        qr.make_image(image_factory=PilImage, embedded_image_path=tmpfile)
    with pytest.warns(match=message):
        qr.make_image(image_factory=PilImage, embedded_image=embedded_img)

    # The only accepted correction level when an embedded image is provided
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(UNICODE_TEXT)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        qr.make_image(image_factory=PilImage, embedded_image_path=tmpfile)
        qr.make_image(image_factory=PilImage, embedded_image=embedded_img)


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
    img = qr.make_image(image_factory=PilImage, color_mask=mask).get_image()
    output_mode = "RGBA" if len(back_color) == 4 else "RGB"
    assert img.getpixel((0, 0)) == back_color
    assert img.getpixel((8, 8)) == source.convert(output_mode).getpixel((0, 0))
    assert source.mode == mode
    assert source.tobytes() == original


@pytest.mark.parametrize("back_color", [(240, 200, 160), (240, 200, 160, 128)])
def test_image_color_mask_blends_with_background(back_color):
    # Two pixels of the same dark module: one clear and one half opaque.
    source = Image.new("RGBA", (58, 58), (0, 0, 0, 128))
    source.putpixel((8, 8), (255, 0, 0, 0))
    mask = colormasks.ImageColorMask(back_color=back_color, color_mask_image=source)
    img = qrcode.make(
        "QR", version=1, box_size=2, image_factory=PilImage, color_mask=mask
    ).get_image()

    expected = Image.new("RGBA", source.size, back_color)
    expected.alpha_composite(source)
    assert img.getpixel((8, 8)) == back_color
    assert img.getpixel((9, 8)) == expected.convert(img.mode).getpixel((9, 8))
    assert img.getpixel((0, 0)) == back_color


def test_image_color_mask_palette_transparency(tmp_path):
    source = Image.new("P", (2, 2))
    source.putpalette([0, 0, 0])
    path = tmp_path / "mask.png"
    source.save(path, transparency=0)
    mask = colormasks.ImageColorMask(color_mask_path=path)

    img = qrcode.make("QR", image_factory=PilImage, color_mask=mask).get_image()

    assert img.getpixel((40, 40)) == (255, 255, 255)


@pytest.mark.parametrize("mode", ["L", "P"])
def test_image_color_mask_modes_from_file(mode, tmp_path):
    source = Image.new("RGB", (2, 2), (20, 40, 60)).convert(mode)
    path = tmp_path / "mask.png"
    source.save(path)
    mask = colormasks.ImageColorMask(color_mask_path=path)
    qr = qrcode.QRCode(box_size=2)
    qr.add_data("color modes")
    img = qr.make_image(image_factory=PilImage, color_mask=mask).get_image()
    assert img.getpixel((8, 8)) == source.convert("RGB").getpixel((0, 0))


@pytest.mark.parametrize(
    ("orientation", "stored"), [(3, "ROTATE_180"), (6, "ROTATE_90"), (8, "ROTATE_270")]
)
@pytest.mark.parametrize("use", ["logo", "mask"])
def test_artwork_from_file_follows_exif_orientation(tmp_path, use, orientation, stored):
    upright = Image.new("RGB", (40, 80), "red")
    upright.paste("blue", (0, 40, 40, 80))
    upright.paste("green", (0, 0, 20, 40))
    upright.save(tmp_path / "upright.png")
    exif = Image.Exif()
    exif[0x0112] = orientation
    upright.transpose(Image.Transpose[stored]).save(tmp_path / "photo.png", exif=exif)

    def make(name):
        path = tmp_path / name
        options = (
            {"embedded_image_path": path}
            if use == "logo"
            else {"color_mask": colormasks.ImageColorMask(color_mask_path=path)}
        )
        img = qrcode.make("QR", error_correction="H", image_factory=PilImage, **options)
        return img.get_image()

    assert make("photo.png").tobytes() == make("upright.png").tobytes()


def test_logo_with_corrupt_exif(tmp_path):
    source = Image.new("RGB", (40, 80), "red")
    path = tmp_path / "logo.png"
    source.save(path, exif=b"not EXIF data")
    img = qrcode.make(
        "QR", error_correction="H", image_factory=PilImage, embedded_image_path=path
    )
    assert img.embedded_image.tobytes() == source.tobytes()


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
    img = qr.make_image(
        image_factory=PilImage, body="gapped-square", **kwargs
    ).get_image()
    assert {color for _, color in img.getcolors(1000)} == expected


def test_styled_image_rejects_colors_with_a_color_mask():
    qr = qrcode.QRCode()
    qr.add_data("x")
    with pytest.raises(ValueError, match="color_mask"):
        qr.make_image(
            image_factory=PilImage,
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

    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PilImage, body="gapped-square", **kwargs)
    expected = qr.make_image(
        image_factory=PilImage, body="gapped-square", **pil_equivalent
    )
    assert img.tobytes() == expected.tobytes()


def test_low_error_correction_warning_points_at_the_caller():
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data(UNICODE_TEXT)

    with pytest.warns(UserWarning, match="Low error correction") as warned:
        qr.make_image(
            image_factory=PilImage,
            embedded_image=Image.new("RGB", (10, 10), color="red"),
        )

    assert warned[0].filename == __file__


@pytest.mark.parametrize("body", ["square", "rounded"])
def test_copy_pil_image(body):
    img = qrcode.make("test", image_factory=PilImage, body=body)

    copied = copy.copy(img)

    assert copied.size == img.size
    assert copied.tobytes() == img.tobytes()


def test_pil_image_attribute_before_init():
    # A copy has no _img until its state is restored, and looking anything up
    # on it then must not recurse.
    img = object.__new__(PilImage)

    with pytest.raises(AttributeError):
        img.size  # noqa: B018


def test_pil_image_missing_attribute():
    img = qrcode.make("test")

    with pytest.raises(AttributeError):
        img.not_an_attribute  # noqa: B018


def test_draw_embedded_image_is_only_called_with_an_image():
    # Subclasses may override it without checking for an image themselves.
    class Logo(PilImage):
        calls = 0

        def draw_embedded_image(self):
            assert self.embedded_image is not None
            Logo.calls += 1

    qrcode.make("test", image_factory=Logo)
    assert Logo.calls == 0
    qrcode.make(
        "test",
        error_correction="H",
        image_factory=Logo,
        embedded_image=Image.new("RGB", (10, 10), "red"),
    )
    assert Logo.calls == 1


def test_pil_fast_path():
    assert qrcode.image.PilImage is PilImage
    plain = qrcode.make("test", image_factory="pil")
    assert isinstance(plain, PilImage)
    assert plain.mode == "1"
    assert not plain.needs_context
    assert not plain.needs_processing
    assert (
        plain.to_bytes() == qrcode.make("test", body="square", eye="square").to_bytes()
    )


@pytest.mark.parametrize("shortcut", [True, False])
def test_legacy_pillow_factory(shortcut):
    from qrcode.image.styledpil import StyledPilImage

    assert qrcode.image.StyledPilImage is StyledPilImage
    factory = "styled-pil" if shortcut else StyledPilImage
    with pytest.deprecated_call(match="Use PilImage") as warned:
        img = qrcode.make("test", image_factory=factory)
    assert warned[0].filename == __file__
    assert isinstance(img, PilImage)
    assert img.mode == "RGB"
    options = {"body": "rounded", "eye": "leaf", "eye_center": "circle"}
    with pytest.deprecated_call(match="Use PilImage"):
        legacy = qrcode.make("test", image_factory=factory, **options)
    assert (
        legacy.to_bytes()
        == qrcode.make("test", image_factory="pil", **options).to_bytes()
    )


def test_pil_for_styling_kwargs():
    img = qrcode.make("test", body="rounded", eye="square")
    assert isinstance(img, PilImage)
    assert isinstance(img.module_drawer, moduledrawers.pil.RoundedModuleDrawer)
    assert isinstance(img.eye_drawer, moduledrawers.pil.SquareModuleDrawer)

    logo = Image.new("RGB", (10, 10), "red")
    img2 = qrcode.make("test", error_correction="H", embedded_image=logo)
    assert isinstance(img2, PilImage)

    img3 = qrcode.make("test", eye_center="circle")
    assert isinstance(img3, PilImage)
    assert img3.eye_drawer.frame == "square"
    assert img3.eye_drawer.center == "circle"

    img4 = qrcode.make("test", color_mask=colormasks.SolidFillColorMask())
    assert isinstance(img4, PilImage)

    # Per-call factory overrides constructor factory, including styling kwargs.
    qr = qrcode.QRCode(image_factory="png")
    qr.add_data("test")
    overridden = qr.make_image(image_factory="pil", body="rounded")
    assert isinstance(overridden, PilImage)

    # Repeated alias resolutions return independent drawer instances.
    second = qr.make_image(image_factory="pil", body="rounded")
    assert overridden.module_drawer is not second.module_drawer


@pytest.mark.parametrize(
    ("alias", "expected_cls"),
    [
        ("square", moduledrawers.pil.SquareModuleDrawer),
        ("gapped-square", moduledrawers.pil.GappedSquareModuleDrawer),
        ("circle", moduledrawers.pil.CircleModuleDrawer),
        ("gapped-circle", moduledrawers.pil.GappedCircleModuleDrawer),
        ("rounded", moduledrawers.pil.RoundedModuleDrawer),
        ("soft", moduledrawers.pil.RoundedModuleDrawer),
        ("vertical-bars", moduledrawers.pil.VerticalBarsDrawer),
        ("horizontal-bars", moduledrawers.pil.HorizontalBarsDrawer),
    ],
)
def test_styled_pil_drawer_aliases(alias, expected_cls):
    img = qrcode.make("test", image_factory="pil", body=alias)
    assert isinstance(img.module_drawer, expected_cls)


def test_styled_pil_unknown_drawer_alias():
    with pytest.raises(ValueError, match="Unknown drawer 'nope'"):
        qrcode.make("test", image_factory="pil", body="nope")


@pytest.mark.parametrize("body", ["square", "rounded"])
def test_pil_to_bytes_and_dimensions(body):
    img = qrcode.make("test", image_factory="pil", body=body)
    assert img.modules_count == img.width
    data = img.to_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    gif_data = img.to_bytes(format="GIF")
    assert gif_data.startswith(b"GIF")

    with pytest.warns(UserWarning, match=r"\.height returns pixels") as warned:
        height = img.height
    assert height == img.pixel_size
    assert warned[0].filename == __file__


@pytest.mark.parametrize("body", ["square", "rounded"])
@pytest.mark.parametrize(
    ("name", "expected"),
    [("code.jpg", b"\xff\xd8\xff"), ("code.PDF", b"%PDF"), ("code.gif", b"GIF8")],
)
def test_save_format_from_suffix(tmp_path, body, name, expected):
    img = qrcode.make("test", image_factory="pil", body=body, fill_color="red")
    out = tmp_path / name
    img.save(out)
    assert out.read_bytes().startswith(expected)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("code.eps", b"%!PS-Adobe"),
        ("code.dds", b"DDS "),
        pytest.param(
            "code.jp2",
            b"\0\0\0\x0cjP  ",
            marks=pytest.mark.skipif(
                not features.check("jpg_2000"), reason="Requires OpenJPEG"
            ),
        ),
        ("code.qoi", b"qoif"),
        ("code.sgi", b"\x01\xda"),
    ],
)
def test_save_black_and_white_without_bilevel_support(tmp_path, name, expected):
    """Pillow can't write mode "1", which plain codes use, in these formats."""
    img = qrcode.make("test", image_factory="pil")
    assert img.mode == "1"
    out = tmp_path / name
    img.save(out)
    assert out.read_bytes().startswith(expected)
    assert img.mode == "1"


@pytest.mark.parametrize("style", [{"body": "rounded"}, {"eye": "leaf"}])
def test_save_png_with_palette(style):
    img = qrcode.make("test", image_factory="pil", **style)
    original = img.get_image()
    out = io.BytesIO()
    img.save(out)
    with Image.open(out) as saved:
        assert saved.mode == "P"
        assert saved.convert("RGB") == original
    assert img.get_image() is original
    assert original.mode == "RGB"


GREYS = Image.linear_gradient("L")
REDS = Image.merge("RGB", [GREYS, *[Image.new("L", GREYS.size)] * 2])
CLEAR = Image.merge("RGBA", [GREYS] * 4)


@pytest.mark.parametrize(
    ("style", "mode"),
    [
        ({"fill_color": "#222", "back_color": "#eee"}, "P"),
        ({"fill_color": "navy", "eye_color": "red"}, "P"),
        ({"back_color": "transparent"}, "P"),
        ({"eye": "leaf", "fill_color": "navy", "eye_color": "red"}, "P"),
        ({"fill_color": "#0008", "back_color": "#ff08"}, "P"),
        # Its red is as red as white, and no more green or blue than black.
        ({"body": "square", "embedded_image": Image.new("RGB", (9, 9), "red")}, "P"),
        ({"embedded_image": GREYS}, "L"),
        ({"embedded_image": REDS}, "RGB"),
        ({"embedded_image": CLEAR, "back_color": "transparent"}, "RGBA"),
    ],
)
@pytest.mark.parametrize("options", [{}, {"optimize": True, "dpi": (300, 300)}])
def test_mode_of_styled_png(style, mode, options):
    style = {"body": "rounded", **style}
    img = qrcode.make("test", image_factory="pil", error_correction="H", **style)
    with Image.open(io.BytesIO(img.to_bytes(**options))) as saved:
        assert saved.mode == mode
        assert saved.convert(img.mode).tobytes() == img.get_image().tobytes()


@pytest.mark.parametrize("mode", ["RGB", "RGBA"])
@pytest.mark.parametrize("count", [1, 2, 3, 29, 30])
def test_palette_is_exact(mode, count, monkeypatch):
    """Colours which share levels, so that no one channel tells them apart."""
    monkeypatch.setattr("qrcode.image.styles.colormasks._STRIP_PIXELS", 20)
    rng = random.Random(count)  # noqa: S311 (not for secrets)
    every = list(itertools.product((0, 9, 90, 255), repeat=len(mode)))
    for _ in range(50):
        colors = rng.sample(every, count)
        img = Image.new(mode, (9, 10))
        img.putdata([*colors, *rng.choices(colors, k=90 - count)])

        indexed = _with_palette(img, colors)

        assert indexed.mode == "P"
        assert indexed.convert(mode).tobytes() == img.tobytes()


def test_only_png_is_saved_with_palette():
    img = qrcode.make("test", image_factory="pil", body="rounded")
    with Image.open(io.BytesIO(img.to_bytes(format="JPEG"))) as saved:
        assert saved.mode == "RGB"


class EachModule(PilImage):
    """Overriding this has each module of a styled code drawn by itself."""

    def drawrect_context(self, row, col, qr):
        super().drawrect_context(row, col, qr)


@pytest.mark.parametrize("body", [b for b in PilImage.drawer_aliases if b != "square"])
@pytest.mark.parametrize(
    "style",
    [
        {},
        {"alignment": "body"},
        {"eye": "leaf", "eye_color": "red"},
        {"eye": "leaf", "alignment": "square", "back_color": "transparent"},
        {"eye": moduledrawers.pil.RoundedModuleDrawer(0.5), "fill_color": "white"},
    ],
)
@pytest.mark.parametrize(("box_size", "border"), [(1, 0), (7, 4)])
def test_tiles_are_drawn_all_at_once_as_one_by_one(body, style, box_size, border):
    qr = qrcode.QRCode(version=7, box_size=box_size, border=border)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PilImage, body=body, **style).get_image()
    each = qr.make_image(image_factory=EachModule, body=body, **style).get_image()
    assert img.mode == each.mode
    assert img.tobytes() == each.tobytes()


def test_tiles_of_a_rectangular_code():
    qr = qrcode.RMQRCode()
    qr.add_data("01234567")
    img = qr.make_image(image_factory=PilImage, body="rounded").get_image()
    each = qr.make_image(image_factory=EachModule, body="rounded").get_image()
    assert img.tobytes() == each.tobytes()


def test_tiles_of_a_drawer_subclass_are_drawn_one_by_one():
    class Counting(moduledrawers.pil.RoundedModuleDrawer):
        calls = 0

        def drawrect(self, box, is_active):
            Counting.calls += 1
            super().drawrect(box, is_active)

    qr = qrcode.QRCode(version=1)
    qr.add_data("test")
    qr.make_image(image_factory=PilImage, body=Counting())
    assert Counting.calls == 21 * 21 - 3 * 49


def test_tiles_follow_a_subclass_which_says_where_the_eyes_are():
    class NoEyes(PilImage):
        def is_eye(self, row, col):
            return False

    class NoEyesEachModule(NoEyes, EachModule):
        pass

    options = {"body": "rounded", "eye_color": None}
    img, each, usual = (
        qrcode.make("test", image_factory=factory, **options).get_image().tobytes()
        for factory in (NoEyes, NoEyesEachModule, PilImage)
    )
    assert img == each
    assert img != usual


def test_tiles_keep_what_a_subclass_drew():
    class Marked(PilImage):
        def init_new_image(self):
            super().init_new_image()
            self._img.paste(RED, (0, 0, *self._img.size))

    img = qrcode.make("test", image_factory=Marked, body="rounded").get_image()
    # The light separator beside the first finder pattern.
    assert img.getpixel((40 + 75, 45)) == RED


def test_save_styled_png_after_adding_colour():
    img = qrcode.make("test", image_factory="pil", body="rounded")
    img.save(io.BytesIO())
    img.get_image().putpixel((0, 0), RED)
    out = io.BytesIO()
    img.save(out)
    with Image.open(out) as saved:
        assert saved.convert("RGB").getpixel((0, 0)) == RED


@pytest.mark.parametrize("as_option", [True, False])
def test_save_styled_png_with_transparency(as_option):
    img = qrcode.make("test", image_factory="pil", body="rounded")
    options = {"transparency": WHITE}
    if not as_option:
        img.get_image().info.update(options)
        options = {}
    out = io.BytesIO()
    img.save(out, **options)
    with Image.open(out) as saved:
        assert saved.mode == "RGB"
        assert saved.info["transparency"] == WHITE


@pytest.mark.parametrize("body", ["square", "rounded"])
@pytest.mark.parametrize("name", ["code", "code.qr", "code.png"])
def test_save_png_without_known_suffix(tmp_path, body, name):
    img = qrcode.make("test", image_factory="pil", body=body)
    out = tmp_path / name
    img.save(str(out))
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("body", ["square", "rounded"])
def test_save_explicit_format_beats_suffix(tmp_path, body):
    img = qrcode.make("test", image_factory="pil", body=body)
    out = tmp_path / "code.jpg"
    img.save(out, format="PNG")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("body", ["square", "rounded"])
def test_save_refuses_svg_suffix(tmp_path, body):
    img = qrcode.make("test", image_factory="pil", body=body)
    with pytest.raises(ValueError, match="SVG"):
        img.save(tmp_path / "code.svg")
    assert not (tmp_path / "code.svg").exists()


def test_save_refuses_txt_suffix(tmp_path):
    img = qrcode.make("test", image_factory="pil")
    with pytest.raises(ValueError, match=r'Cannot save as TEXT.*image_factory="text"'):
        img.save(tmp_path / "code.txt")
    assert not (tmp_path / "code.txt").exists()


def test_save_refuses_suffix_pillow_only_reads(tmp_path):
    img = qrcode.make("test", image_factory="pil")
    out = tmp_path / "code.psd"
    with pytest.raises(ValueError, match="Cannot save as PSD"):
        img.save(out)
    assert not out.exists()
    img.save(out, format="PNG")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


@pytest.mark.parametrize("body", ["square", "rounded"])
def test_save_kind_is_deprecated(tmp_path, body):
    img = qrcode.make("test", image_factory="pil", body=body)
    out = tmp_path / "code.jpg"
    with pytest.deprecated_call(match="use format instead"):
        img.save(out, kind="PNG")
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    with pytest.deprecated_call(), pytest.raises(ValueError, match="Conflicting"):
        img.save(io.BytesIO(), kind="PNG", format="JPEG")
    with pytest.deprecated_call():
        img.save(io.BytesIO(), kind="png", format="PNG")


@pytest.mark.parametrize("body", ["square", "rounded"])
@pytest.mark.parametrize("color", ["#ff0000ff", (255, 0, 0, 255)])
def test_pil_opaque_rgba_fill_can_be_saved_as_jpeg(body, color):
    img = qrcode.make("alpha", image_factory="pil", body=body, fill_color=color)
    assert img.mode == "RGB"
    assert img.getpixel((45, 45)) == (255, 0, 0)
    img.save(io.BytesIO(), format="JPEG")


@pytest.mark.parametrize("body", ["square", "rounded"])
@pytest.mark.parametrize("color", ["#e8efffff", (232, 239, 255, 255)])
def test_pil_opaque_rgba_background_can_be_saved_as_jpeg(tmp_path, body, color):
    img = qrcode.make("alpha", image_factory="pil", body=body, back_color=color)
    out = tmp_path / "code.jpg"
    img.save(out)
    with Image.open(out) as saved:
        assert saved.format == "JPEG"
        assert saved.getpixel((0, 0)) == pytest.approx((232, 239, 255), abs=2)
    assert img.mode == "RGB"
    assert img.getpixel((0, 0)) == (232, 239, 255)
    img.get_image().save(io.BytesIO(), format="JPEG")


@pytest.mark.parametrize("alpha", [255, 254, 0])
@pytest.mark.parametrize(
    "mask",
    [
        colormasks.SolidFillColorMask,
        colormasks.RadialGradientColorMask,
        colormasks.SquareGradientColorMask,
        colormasks.HorizontalGradientColorMask,
        colormasks.VerticalGradientColorMask,
        lambda back_color: colormasks.ImageColorMask(
            back_color=back_color, color_mask_image=Image.new("RGB", (9, 9), "navy")
        ),
    ],
)
def test_color_mask_has_alpha_only_for_a_background_which_is_not_opaque(mask, alpha):
    color_mask = mask(back_color=(232, 239, 255, alpha))
    img = qrcode.make("alpha", image_factory="pil", color_mask=color_mask)
    opaque = alpha == 255
    assert img.mode == ("RGB" if opaque else "RGBA")
    assert img.getpixel((0, 0)) == (232, 239, 255, alpha)[: 3 if opaque else 4]
    if opaque:
        img.save(io.BytesIO(), format="JPEG")
    else:
        with pytest.raises(OSError, match="RGBA"):
            img.save(io.BytesIO(), format="JPEG")


@pytest.mark.parametrize("body", ["square", "rounded"])
@pytest.mark.parametrize("color", ["#ff000080", (255, 0, 0, 128)])
def test_pil_translucent_fill(body, color):
    img = qrcode.make("alpha", image_factory="pil", body=body, fill_color=color)
    assert img.mode == "RGBA"
    assert img.getpixel((45, 45)) == (255, 0, 0, 128)
    assert img.getpixel((0, 0)) == (255, 255, 255, 255)


def test_none_color_options_mean_the_default():
    plain = qrcode.make("test", image_factory="pil")
    for kwargs in (
        {"color_mask": None},
        {"color_mask": None, "fill_color": "black"},
        {"color_mask": None, "fill_color": None, "back_color": None},
    ):
        img = qrcode.make("test", image_factory="pil", **kwargs)
        assert img.to_bytes() == plain.to_bytes()
    mask = colormasks.SolidFillColorMask(front_color=RED)
    expected = qrcode.make("test", image_factory="pil", color_mask=mask).to_bytes()
    img = qrcode.make(
        "test", image_factory="pil", color_mask=mask, fill_color=None, back_color=None
    )
    assert img.to_bytes() == expected


class OneByOne(PilImage):
    """Plain squares drawn a module at a time, as subclasses may."""

    def drawrect(self, row, col):
        super().drawrect(row, col)


@pytest.mark.parametrize(
    ("factory", "colors"),
    [
        (qrcode.QRCode, {}),
        (qrcode.QRCode, {"fill_color": (255, 0, 0, 128), "back_color": "white"}),
        (qrcode.QRCode, {"back_color": "transparent"}),
        (qrcode.MicroQRCode, {"fill_color": "navy"}),
        (qrcode.RMQRCode, {}),
    ],
)
# A large box makes an image big enough for colours to be scaled up too.
@pytest.mark.parametrize(("box_size", "border"), [(1, 0), (3, 2), (40, 4)])
@pytest.mark.parametrize("hooked", [False, True])
def test_plain_squares_are_drawn_all_at_once(factory, colors, box_size, border, hooked):
    """Painting every module at once matches drawing a square for each."""

    class Hooked(PilImage):
        # Which could draw on the image before the modules.
        def new_image(self, **kwargs):
            return super().new_image(**kwargs)

    qr = factory(box_size=box_size, border=border)
    qr.add_data("01234567")

    img = qr.make_image(image_factory=Hooked if hooked else PilImage, **colors)
    one_by_one = qr.make_image(image_factory=OneByOne, **colors).get_image()

    assert img.mode == one_by_one.mode
    assert img.get_image().tobytes() == one_by_one.tobytes()


# Images of both sizes, as colours are only scaled up in a large one.
@pytest.mark.parametrize("box_size", [10, 40])
@pytest.mark.parametrize("fill_color", ["black", "red"])
def test_subclass_may_draw_in_init(box_size, fill_color):
    class Marked(PilImage):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._img.putpixel((1, 1), 0)

    img = qrcode.make(
        "test", image_factory=Marked, box_size=box_size, fill_color=fill_color
    )
    assert img.get_image().convert("RGB").getpixel((1, 1)) == BLACK


def test_subclass_drawrect_is_called_for_each_module():
    class Counting(PilImage):
        calls = 0

        def drawrect(self, row, col):
            Counting.calls += 1

    qr = qrcode.QRCode(version=1)
    qr.add_data("01234567")
    qr.make_image(image_factory=Counting)

    assert Counting.calls == sum(map(sum, qr.modules))


# Both ways of drawing all the modules at once: in black and white, and in
# colour in a large image.
@pytest.mark.parametrize(("box_size", "fill_color"), [(10, "black"), (40, "red")])
def test_subclass_can_move_the_modules(box_size, fill_color):
    class Lower(PilImage):
        def pixel_box(self, row, col):
            return super().pixel_box(row + 1, col)

    img = qrcode.make(
        "test", image_factory=Lower, box_size=box_size, fill_color=fill_color
    )
    img = img.get_image().convert("RGB")

    # The corner module, a row below the quiet zone of four.
    assert img.getpixel((4 * box_size, 4 * box_size)) == WHITE
    assert img.getpixel((4 * box_size, 5 * box_size)) != WHITE


def test_subclass_can_move_named_eyes():
    class Nudged(PilImage):
        def pixel_box(self, row, col):
            (x0, y0), (x1, y1) = super().pixel_box(row, col)
            return (x0 - 1, y0 - 1), (x1 - 1, y1 - 1)

    def draw(factory):
        qr = qrcode.QRCode(version=2)
        qr.add_data("test")
        style = {"eye": "leaf", "alignment": "bevel"}
        return qr.make_image(image_factory=factory, **style).get_image()

    expected = draw(PilImage).crop((1, 1, 321, 321))
    assert draw(Nudged).crop((0, 0, 320, 320)).tobytes() == expected.tobytes()


@pytest.mark.parametrize(
    "body",
    [
        "square",
        "gapped-square",
        "circle",
        "gapped-circle",
        "rounded",
        "horizontal-bars",
        "vertical-bars",
    ],
)
def test_subclass_can_shrink_the_modules(body):
    class Inset(PilImage):
        def pixel_box(self, row, col):
            (x0, y0), (x1, y1) = super().pixel_box(row, col)
            return (x0 + 2, y0 + 2), (x1 - 2, y1 - 2)

    def draw(factory, box_size):
        qr = qrcode.QRCode(version=1, box_size=box_size, border=0)
        qr.add_data("test")
        img = qr.make_image(image_factory=factory, body=body)
        return img.get_image().convert("RGB")

    # Each module is as it is in a code of that size, with a gap around it.
    small = draw(PilImage, 6)
    expected = Image.new("RGB", (210, 210), "white")
    for y in range(21):
        for x in range(21):
            module = small.crop((x * 6, y * 6, x * 6 + 6, y * 6 + 6))
            expected.paste(module, (x * 10 + 2, y * 10 + 2))
    assert draw(Inset, 10).tobytes() == expected.tobytes()


@pytest.mark.parametrize(
    "body", ["square", "gapped-square", "circle", "gapped-circle", "rounded"]
)
def test_subclass_can_enlarge_the_modules(body):
    class Outset(PilImage):
        def pixel_box(self, row, col):
            (x0, y0), (x1, y1) = super().pixel_box(row, col)
            return (x0 - 2, y0 - 2), (x1 + 2, y1 + 2)

    def draw(factory, box_size):
        qr = qrcode.QRCode(version=1, box_size=box_size, border=1)
        qr.add_data("test")
        return qr.make_image(image_factory=factory, body=body).get_image().convert("L")

    # A module isn't cut off by the ones drawn after it, which overlap it.
    large = draw(PilImage, 14)
    actual = draw(Outset, 10)
    for y in range(1, 22):
        for x in range(1, 22):
            module = large.crop((x * 14, y * 14, x * 14 + 14, y * 14 + 14))
            left, top = x * 10 - 2, y * 10 - 2
            drawn = actual.crop((left, top, left + 14, top + 14))
            assert ImageChops.darker(drawn, module).tobytes() == drawn.tobytes()


@pytest.mark.parametrize("options", [{}, {"fill_color": "red"}, {"body": "circle"}])
def test_subclass_can_leave_modules_out(options):
    class Hole(PilImage):
        def drawrect_context(self, row, col, qr):
            if not (8 <= row < 13 and 8 <= col < 13):
                super().drawrect_context(row, col, qr)

    qr = qrcode.QRCode(version=1)
    qr.add_data("test")
    # The same rows and columns, after a quiet zone of four modules of ten pixels.
    box = (120, 120, 170, 170)
    full = qr.make_image(image_factory=PilImage, **options).convert("RGB")
    img = qr.make_image(image_factory=Hole, **options).convert("RGB")

    assert full.crop(box).getcolors() != [(2500, WHITE)]
    assert img.crop(box).getcolors() == [(2500, WHITE)]
    # Nothing else is missing.
    img.paste(full.crop(box), box)
    assert img.tobytes() == full.tobytes()


@pytest.mark.filterwarnings("ignore:StyledPilImage:DeprecationWarning")
@pytest.mark.parametrize(
    "options",
    [{}, {"fill_color": "red"}, {"back_color": "transparent"}, {"body": "circle"}],
)
def test_subclass_can_move_from_styled_pil_image(options):
    from qrcode.image.styledpil import StyledPilImage

    class Clear:
        """Draws with the colours and the mask which a styled image has."""

        def drawrect_context(self, row, col, qr):
            super().drawrect_context(row, col, qr)
            if (row, col) in ((9, 9), (10, 10)):
                colour = self.paint_color if row == 9 else self.color_mask.back_color
                (left, top), (right, bottom) = self.pixel_box(row, col)
                self._img.paste(tuple(colour), (left, top, right + 1, bottom + 1))

    old, new = (
        qrcode.make("test", image_factory=type("Moved", (Clear, base), {}), **options)
        for base in (StyledPilImage, PilImage)
    )
    assert new.mode == old.mode
    assert new.tobytes() == old.tobytes()
