"""
Behaviour of the 8.2 release which later changes broke before 8.3.
"""

import pytest

import qrcode
from qrcode.compat.etree import ET
from qrcode.image import svg
from qrcode.image.base import BaseImageWithDrawer
from qrcode.image.styles.moduledrawers.base import QRModuleDrawer

SVG = "{http://www.w3.org/2000/svg}"


@pytest.mark.parametrize(
    "image_factory",
    [
        svg.SvgFragmentImage,
        svg.SvgImage,
        svg.SvgFillImage,
        svg.SvgPathImage,
        svg.SvgPathFillImage,
    ],
)
def test_svg_elements_are_all_in_the_svg_namespace(image_factory):
    """
    Browsers draw nothing for shapes outside the SVG namespace.
    """
    img = qrcode.make("test", image_factory=image_factory)
    root = ET.fromstring(img.to_string())

    assert {element.tag.startswith(SVG) for element in root.iter()} == {True}


def test_clear_keeps_the_version_passed_to_the_constructor():
    qr = qrcode.QRCode(version=10)
    qr.clear()
    qr.add_data("a")
    qr.make()

    assert qr.version == 10


def test_clear_keeps_the_version_set_on_the_instance():
    qr = qrcode.QRCode()
    qr.version = 10
    qr.clear()
    qr.add_data("a")
    qr.make()

    assert qr.version == 10


def test_clear_returns_to_the_requested_version_after_growing():
    """
    Unlike 8.2, which kept the version the earlier data had grown it to.
    """
    qr = qrcode.QRCode(version=2)
    qr.add_data("a" * 200)
    qr.make()
    assert qr.version > 2

    qr.clear()
    qr.add_data("a")
    qr.make()

    assert qr.version == 2


def test_pil_transparent_back_color_with_tuple_fill_color():
    pytest.importorskip("PIL")
    qr = qrcode.QRCode()
    qr.add_data("test")

    img = qr.make_image(fill_color=(0, 0, 128), back_color="Transparent")

    assert img.mode == "RGBA"


class NullDrawer(QRModuleDrawer):
    def drawrect(self, box, is_active):
        pass


class ImageWithoutDrawrect(BaseImageWithDrawer):
    """
    A third party factory, which only draws through its module drawer.
    """

    kind = "NULL"
    default_drawer_class = NullDrawer

    def new_image(self, **kwargs):
        return None

    def save(self, stream, kind=None):
        """
        Nothing saves this image.
        """


def test_image_factory_does_not_need_drawrect():
    img = qrcode.make("test", image_factory=ImageWithoutDrawrect)

    assert isinstance(img, ImageWithoutDrawrect)


@pytest.mark.parametrize("image_factory", [svg.SvgFragmentImage, ImageWithoutDrawrect])
def test_calling_unused_drawrect_does_nothing(image_factory):
    img = qrcode.make("test", image_factory=image_factory)

    assert img.drawrect(0, 0) is None


def test_make_impl_accepts_the_test_argument():
    qr = qrcode.QRCode(version=7)
    qr.add_data("test")

    qr.makeImpl(False, 0)

    assert qr.modules_count == 45


def test_setup_methods_can_be_overridden_with_the_test_argument():
    calls = []

    class Overriding(qrcode.QRCode):
        def setup_type_info(self, test, mask_pattern):
            calls.append("info")
            super().setup_type_info(test, mask_pattern)

        def setup_type_number(self, test):
            calls.append("number")
            super().setup_type_number(test)

    qr = Overriding(version=7, mask_pattern=0)
    qr.add_data("test")
    qr.make()

    assert calls == ["info", "number"]


def test_subclass_clear_can_use_the_constructor_attributes():
    class Scaled(qrcode.QRCode):
        def clear(self):
            super().clear()
            self.scale = self.box_size * 2

    assert Scaled().scale == 20


def test_star_import_of_the_pil_drawers():
    pytest.importorskip("PIL")
    namespace = {}

    with pytest.warns(DeprecationWarning, match="directly from this module"):
        exec("from qrcode.image.styles.moduledrawers import *", namespace)  # noqa: S102

    assert "SquareModuleDrawer" in namespace
