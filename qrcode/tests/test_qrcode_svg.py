import io
from decimal import Decimal

import qrcode
from qrcode.image import svg
from qrcode.image.styles.moduledrawers.svg import SvgPathCircleDrawer
from qrcode.tests.consts import UNICODE_TEXT


class SvgImageWhite(svg.SvgImage):
    background = "white"


def test_render_svg():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgImage)
    img.save(io.BytesIO())


def test_render_svg_path():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgPathImage)
    img.save(io.BytesIO())


def test_render_svg_fragment():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgFragmentImage)
    img.save(io.BytesIO())


def test_svg_string():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgFragmentImage)
    file_like = io.BytesIO()
    img.save(file_like)
    file_like.seek(0)
    assert file_like.read() in img.to_string()


def test_render_svg_with_background():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=SvgImageWhite)
    img.save(io.BytesIO())


def test_svg_circle_drawer():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgPathImage, module_drawer="circle")
    img.save(io.BytesIO())


def test_svg_path_circle_radius_at_half_size():
    qr = qrcode.QRCode(box_size=10)
    qr.add_data("example")
    img = qr.make_image(
        image_factory=svg.SvgPathImage,
        module_drawer=SvgPathCircleDrawer(size_ratio=Decimal("0.5")),
    )
    # A half-width module is 5px across with a box size of 10, so its radius is 2.5.
    assert b"A2.5,2.5 " in img.to_string()


def test_svg_unknown_drawer_alias():
    import pytest

    with pytest.raises(ValueError, match="Unknown drawer 'nope'"):
        qrcode.make("test", image_factory="svg-path", module_drawer="nope")

    with pytest.raises(ValueError, match="SvgFragmentImage has no drawer aliases"):
        qrcode.make("test", image_factory="svg-fragment", module_drawer="circle")
