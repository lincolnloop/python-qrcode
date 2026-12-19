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


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_width_and_height_size_the_image(image_factory):
    img = make_image(image_factory, width="29mm", height="30mm")
    root = ET.fromstring(img.to_string())

    assert (root.get("width"), root.get("height")) == ("29mm", "30mm")
    # The number of modules is left alone.
    assert img.width == 21


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_width_must_be_a_string(image_factory):
    with pytest.raises(TypeError, match="unexpected arguments: width"):
        make_image(image_factory, width=100)


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_accepts_color_arguments(image_factory):
    img = make_image(image_factory, fill_color="red", back_color="blue")
    root = ET.fromstring(img.to_string())

    bg_rects = [
        el for el in root if el.tag.endswith("rect") and el.get("width") == "100%"
    ]
    assert len(bg_rects) == 1
    assert bg_rects[0].get("fill") == "blue"

    if issubclass(image_factory, svg.SvgPathImage):
        assert img.path.get("fill") == "red"
        assert "fill" not in root.attrib
    else:
        assert root.get("fill") == "red"


def test_svg_subclasses_keep_their_color_arguments():
    class Colored(svg.SvgImage):
        def new_image(self, fill_color=None, **kwargs):
            self.color = fill_color
            return super().new_image(**kwargs)

    assert make_image(Colored, fill_color="red").color == "red"


def test_pypng_rejects_unknown_arguments():
    with pytest.raises(TypeError, match="unexpected arguments: fil_color"):
        make_image(PyPNGImage, fil_color="red")


def test_pypng_accepts_the_color_arguments():
    """
    So that code written for Pillow still runs when only PyPNG is installed.
    """
    make_image(PyPNGImage, fill_color="black", back_color="white")


@pytest.mark.parametrize(
    "kwargs",
    [{"fil_color": "red"}, {"fit": True}],
)
def test_pil_rejects_unknown_arguments(kwargs):
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    (name,) = kwargs

    with pytest.raises(TypeError, match=f"PilImage got unexpected arguments: {name}"):
        make_image(PilImage, **kwargs)


def test_styled_pil_rejects_unknown_arguments():
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    with pytest.raises(TypeError, match="unexpected arguments: fil_color"):
        make_image(PilImage, body="rounded", fil_color="x")


@pytest.mark.parametrize(
    "name",
    [
        "embeded_image",
        "embeded_image_path",
        "embeded_image_ratio",
        "embeded_image_resample",
    ],
)
def test_styled_pil_rejects_the_old_spelling_even_in_subclasses(name):
    """
    Otherwise a subclass would silently draw a code without its logo.
    """
    pytest.importorskip("PIL", reason="Requires PIL")
    from qrcode.image.pil import PilImage

    class Branded(PilImage):
        pass

    for factory in (PilImage, Branded):
        with pytest.raises(TypeError, match=f"{name}.*embedded_"):
            make_image(factory, **{name: "x"})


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


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_built_in_factories_check_without_declaring(image_factory):
    # Each built-in factory is checked, whether or not it repeats the
    # accepted_options of the class it extends.
    with pytest.raises(TypeError, match="unexpected arguments: not_an_option"):
        make_image(image_factory, not_an_option="x")


def test_subclass_which_declares_options_is_checked():
    class Strict(svg.SvgImage):
        accepted_options = frozenset({"attrib", "title_text"})

        def new_image(self, title_text=None, **kwargs):
            return super().new_image(**kwargs)

    make_image(Strict, title_text="hello")
    with pytest.raises(TypeError, match="Strict got unexpected arguments: titel"):
        make_image(Strict, titel_text_x=1, titel=2)


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
@pytest.mark.parametrize(
    "kwargs",
    [
        {"tag": "svg><script>alert(1)</script><svg"},
        {"tag": "{urn:x}svg><script>"},
        {'onload="alert(1)" x': "1"},
        {"attrib": {'x="1"><script>alert(1)</script><g y': "1"}},
        {"attrib": {"{urn:x}a><script>": "1"}},
        {"attrib": {"": "1"}},
    ],
    ids=["tag", "qualified tag", "argument", "attrib", "qualified attrib", "empty"],
)
def test_svg_rejects_markup_in_names(image_factory, kwargs):
    # xml.etree writes a name as it is given, so markup in a name would be
    # markup in the image.
    with pytest.raises(ValueError, match=r"Invalid (tag|attribute) name"):
        make_image(image_factory, **kwargs)


@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_accepts_qualified_and_punctuated_names(image_factory):
    img = make_image(
        image_factory,
        tag=ET.QName("http://www.w3.org/2000/svg", "g"),
        attrib={
            "data-id.x": "7",
            "{http://www.w3.org/1999/xlink}title": "code",
        },
    )
    root = ET.fromstring(img.to_bytes())

    assert root.tag == "{http://www.w3.org/2000/svg}g"
    assert root.get("data-id.x") == "7"
    assert root.get("{http://www.w3.org/1999/xlink}title") == "code"


@pytest.mark.skipif(
    ET.__name__ != "xml.etree.ElementTree",
    reason="lxml takes a prefix only from a qualified name",
)
@pytest.mark.parametrize("image_factory", SVG_FACTORIES)
def test_svg_accepts_prefixed_names(image_factory):
    img = make_image(
        image_factory,
        attrib={"xmlns:xlink": "http://www.w3.org/1999/xlink", "xlink:title": "code"},
    )
    root = ET.fromstring(img.to_bytes())

    assert root.get("{http://www.w3.org/1999/xlink}title") == "code"
