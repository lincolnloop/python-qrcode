from __future__ import annotations

import io

import pytest

import qrcode

pytest.importorskip("PIL.Image", reason="PIL is not installed")

from qrcode.image.pil import PilImage
from qrcode.image.styles.colormasks import (
    HorizontalGradientColorMask,
    RadialGradientColorMask,
    SolidFillColorMask,
)
from qrcode.image.styles.moduledrawers.pil import CircleModuleDrawer

COLORS = [
    ((255, 255, 255), (0, 0, 0)),
    ((0, 0, 0), (0, 0, 139)),
    ((255, 255, 0), (0, 0, 128)),
    ((255, 0, 0), (255, 255, 255)),
    ((255, 0, 0), (255, 255, 255, 0)),
    ((255, 255, 255), (0, 0, 0, 255)),
]


def module_colors(color_mask) -> tuple[set, set]:
    """
    Return the colours found at the centre of the dark and the light modules.
    """
    qr = qrcode.QRCode(border=1)
    qr.add_data("x")
    img = qr.make_image(image_factory=PilImage, color_mask=color_mask)
    found = ({*()}, {*()})
    for r, row in enumerate(qr.get_matrix()):
        for c, dark in enumerate(row):
            pixel = img.get_image().getpixel((c * 10 + 5, r * 10 + 5))
            found[0 if dark else 1].add(pixel)
    return found


@pytest.mark.parametrize(("front", "back"), COLORS)
def test_solid_fill_colors_every_module(front, back):
    dark, light = module_colors(SolidFillColorMask(front_color=front, back_color=back))
    opaque_front = (*front, 255) if len(back) == 4 else front
    assert dark == {opaque_front}
    assert light == {back}


def test_gradient_on_a_black_background():
    dark, light = module_colors(
        RadialGradientColorMask(
            back_color=(0, 0, 0),
            center_color=(255, 255, 255),
            edge_color=(0, 255, 0),
        )
    )
    assert (0, 0, 0) not in dark
    assert light == {(0, 0, 0)}


def test_solid_fill_keeps_antialiased_edges():
    qr = qrcode.QRCode()
    qr.add_data("x")
    img = qr.make_image(
        image_factory=PilImage,
        body=CircleModuleDrawer(),
        color_mask=SolidFillColorMask(front_color=(255, 0, 0)),
    ).get_image()
    assert len(img.getcolors(1000)) > 2


@pytest.mark.parametrize("front", [(0, 0, 0, 128), (255, 0, 0, 0)])
def test_solid_fill_preserves_rgba_front_color_on_rgb_background(front):
    dark, light = module_colors(
        SolidFillColorMask(back_color=(255, 255, 255), front_color=front)
    )
    assert dark == {front}
    assert light == {(255, 255, 255, 255)}

    qr = qrcode.QRCode(border=1)
    qr.add_data("x")
    img = qr.make_image(
        image_factory=PilImage,
        color_mask=SolidFillColorMask(back_color=(255, 255, 255), front_color=front),
        eye_color="blue",
    ).get_image()
    assert img.mode == "RGBA"
    assert img.getpixel((15, 15)) == (0, 0, 255, 255)


@pytest.mark.parametrize(
    "mask",
    [
        SolidFillColorMask(front_color=(255, 0, 0, 255)),
        HorizontalGradientColorMask(left_color=(255, 0, 0, 255), right_color=(0, 0, 0)),
        HorizontalGradientColorMask(left_color=(0, 0, 0), right_color=(255, 0, 0, 255)),
    ],
)
def test_opaque_rgba_foreground_can_be_saved_as_jpeg(mask):
    img = qrcode.make("x", image_factory=PilImage, color_mask=mask)
    assert img.get_image().mode == "RGB"
    img.save(io.BytesIO(), format="JPEG")
