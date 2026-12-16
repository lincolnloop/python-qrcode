"""
``make_image()`` rejects arguments which the image factory would not use.

https://github.com/lincolnloop/python-qrcode/issues/333
"""

import pytest

import qrcode
from qrcode.compat.etree import ET
from qrcode.image import svg
from qrcode.image.pure import PyPNGImage

SVG_FACTORIES = [
    svg.SvgFragmentImage,
    svg.SvgImage,
    svg.SvgFillImage,
    svg.SvgPathImage,
    svg.SvgPathFillImage,
]


def make_image(image_factory, **kwargs):
    qr = qrcode.QRCode()
    qr.add_data("test")
    return qr.make_image(image_factory=image_factory, **kwargs)


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
@pytest.mark.parametrize(
    "kwargs",
    [
        {"fil_color": "red"},
        {"fill_color": "red"},
        {"fit": True},
        {"version_number": "1"},
    ],
)
def test_svg_rejects_arguments_which_are_not_attributes(image_factory, kwargs):
    (name,) = kwargs

    with pytest.raises(TypeError, match=f"unexpected arguments: {name}"):
        make_image(image_factory, **kwargs)


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_accepts_root_element_attributes(image_factory):
    img = make_image(
        image_factory,
        id="code",
        preserveAspectRatio="none",
        attrib={"class": "some-css-class"},
    )
    root = ET.fromstring(img.to_string())

    assert root.get("id") == "code"
    assert root.get("preserveAspectRatio") == "none"
    assert root.get("class") == "some-css-class"


def test_pypng_rejects_unknown_arguments():
    pytest.importorskip("png", reason="PyPNG is not installed")

    with pytest.raises(TypeError, match="unexpected arguments: fil_color"):
        make_image(PyPNGImage, fil_color="red")


def test_pypng_accepts_the_color_arguments():
    """
    So that code written for Pillow still runs when only PyPNG is installed.
    """
    pytest.importorskip("png", reason="PyPNG is not installed")

    make_image(PyPNGImage, fill_color="black", back_color="white")


@pytest.mark.parametrize(
    "kwargs",
    [{"fil_color": "red"}, {"module_drawer": "circle"}, {"fit": True}],
)
def test_pil_rejects_unknown_arguments(kwargs):
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    (name,) = kwargs

    with pytest.raises(TypeError, match=f"PilImage got unexpected arguments: {name}"):
        make_image(PilImage, **kwargs)


@pytest.mark.parametrize("name", ["fil_color", "embeded_image_path"])
def test_styled_pil_rejects_unknown_arguments(name):
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.styledpil import StyledPilImage

    with pytest.raises(TypeError, match=f"unexpected arguments: {name}"):
        make_image(StyledPilImage, **{name: "x"})


def test_subclasses_may_take_their_own_arguments():
    class Titled(svg.SvgImage):
        def new_image(self, title_text=None, **kwargs):
            self.title_text = title_text
            self.extra = kwargs.pop("extra_option", None)
            return super().new_image(**kwargs)

    img = make_image(Titled, title_text="hello", extra_option=1)

    assert (img.title_text, img.extra) == ("hello", 1)


def test_subclass_of_a_raster_factory_may_take_its_own_arguments():
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    class Labelled(PilImage):
        def new_image(self, label=None, **kwargs):
            self.label = label
            return super().new_image(**kwargs)

    assert make_image(Labelled, label="hello").label == "hello"
