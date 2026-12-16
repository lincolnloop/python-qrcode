"""
Gradient color masks on a transparent background, which failed with IndexError
when mixing their RGB colors into an RGBA image.
"""

import pytest

import qrcode

pytest.importorskip("PIL", reason="Requires PIL")

from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles import colormasks

TRANSPARENT = (255, 255, 255, 0)


@pytest.mark.parametrize(
    ("mask_class", "colors"),
    [
        (colormasks.RadialGradiantColorMask, ("center_color", "edge_color")),
        (colormasks.SquareGradiantColorMask, ("center_color", "edge_color")),
        (colormasks.HorizontalGradiantColorMask, ("left_color", "right_color")),
        (colormasks.VerticalGradiantColorMask, ("top_color", "bottom_color")),
    ],
)
def test_gradient_on_a_transparent_background(mask_class, colors):
    red = (200, 0, 0)
    mask = mask_class(back_color=TRANSPARENT, **dict.fromkeys(colors, red))
    qr = qrcode.QRCode()
    qr.add_data("test")

    img = qr.make_image(image_factory=StyledPilImage, color_mask=mask).get_image()

    assert img.getpixel((0, 0)) == TRANSPARENT
    # The corner of the top left eye, in opaque foreground color.
    assert img.getpixel((45, 45)) == (*red, 255)
