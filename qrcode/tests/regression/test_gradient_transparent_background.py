"""
Gradient color masks on a transparent background, which failed with IndexError
when mixing their RGB colors into an RGBA image.
"""

import pytest

import qrcode

pytest.importorskip("PIL", reason="Requires PIL")

from qrcode.image.pil import PilImage
from qrcode.image.styles import colormasks

TRANSPARENT = (255, 255, 255, 0)


@pytest.mark.parametrize(
    ("mask_class", "colors"),
    [
        (colormasks.RadialGradientColorMask, ("center_color", "edge_color")),
        (colormasks.SquareGradientColorMask, ("center_color", "edge_color")),
        (colormasks.HorizontalGradientColorMask, ("left_color", "right_color")),
        (colormasks.VerticalGradientColorMask, ("top_color", "bottom_color")),
    ],
)
def test_gradient_on_a_transparent_background(mask_class, colors):
    red = (200, 0, 0)
    mask = mask_class(back_color=TRANSPARENT, **dict.fromkeys(colors, red))
    qr = qrcode.QRCode()
    qr.add_data("test")

    img = qr.make_image(image_factory=PilImage, color_mask=mask).get_image()

    assert img.getpixel((0, 0)) == TRANSPARENT
    # The corner of the top left eye, in opaque foreground color.
    assert img.getpixel((45, 45)) == (*red, 255)


@pytest.mark.parametrize(
    ("mask_class", "colors"),
    [
        (colormasks.RadialGradientColorMask, ("center_color", "edge_color")),
        (colormasks.SquareGradientColorMask, ("center_color", "edge_color")),
        (colormasks.HorizontalGradientColorMask, ("left_color", "right_color")),
        (colormasks.VerticalGradientColorMask, ("top_color", "bottom_color")),
    ],
)
def test_gradient_preserves_alpha_from_rgb_to_rgba(mask_class, colors):
    start_name, end_name = colors
    mask = mask_class(
        back_color=TRANSPARENT,
        **{start_name: (200, 0, 0), end_name: (0, 0, 200, 100)},
    )
    qr = qrcode.QRCode()
    qr.add_data("test")

    img = qr.make_image(image_factory=PilImage, color_mask=mask).get_image()

    assert img.mode == "RGBA"
    assert img.getpixel((0, 0)) == TRANSPARENT
    # Every gradient varies across the eyes: sample the corner eye closest to the end stop.
    w = img.width
    sample = (
        (w - 45, 45)
        if mask_class is colormasks.HorizontalGradientColorMask
        else (45, w - 45)
    )
    assert img.getpixel(sample)[3] < 200


@pytest.mark.parametrize(
    ("mask_class", "colors"),
    [
        (colormasks.RadialGradientColorMask, ("center_color", "edge_color")),
        (colormasks.SquareGradientColorMask, ("center_color", "edge_color")),
        (colormasks.HorizontalGradientColorMask, ("left_color", "right_color")),
        (colormasks.VerticalGradientColorMask, ("top_color", "bottom_color")),
    ],
)
def test_gradient_with_rgba_foreground_on_rgb_background(mask_class, colors):
    start_name, end_name = colors
    mask = mask_class(
        back_color=(255, 255, 255),
        **{start_name: (200, 0, 0, 128), end_name: (0, 0, 200, 64)},
    )
    qr = qrcode.QRCode()
    qr.add_data("test")

    img = qr.make_image(image_factory=PilImage, color_mask=mask).get_image()

    assert img.mode == "RGBA"
    assert img.getpixel((0, 0)) == (255, 255, 255, 255)
    assert 64 <= img.getpixel((45, 45))[3] <= 128
