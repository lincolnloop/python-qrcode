import io
from decimal import Decimal

import pytest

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
    assert file_like.read().decode() in str(img)


def test_svg_to_string_is_deprecated():
    img = qrcode.make("data", image_factory="svg")
    with pytest.warns(DeprecationWarning, match=r"str\(img\) or img.to_bytes\(\)"):
        data = img.to_string()
    assert data == str(img).encode("ascii", "xmlcharrefreplace")
    with pytest.warns(DeprecationWarning, match="to_string"):
        assert img.to_string(encoding="unicode") == str(img)


def test_render_svg_with_background():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=SvgImageWhite)
    img.save(io.BytesIO())


def test_svg_circle_drawer():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=svg.SvgPathImage, body="circle")
    img.save(io.BytesIO())


def test_svg_path_circle_radius_at_half_size():
    qr = qrcode.QRCode(box_size=10)
    qr.add_data("example")
    img = qr.make_image(
        image_factory=svg.SvgPathImage,
        body=SvgPathCircleDrawer(size_ratio=Decimal("0.5")),
    )
    # A half-width module is 5px across with a box size of 10, so its radius is 2.5.
    assert "A2.5,2.5 " in str(img)


def test_svg_unknown_drawer_alias():
    import pytest

    with pytest.raises(ValueError, match="Unknown drawer 'nope'"):
        qrcode.make("test", image_factory="svg-path", body="nope")

    with pytest.raises(ValueError, match="Unknown drawer 'nope'"):
        qrcode.make("test", image_factory="svg-fragment", body="nope")


def test_svg_colors_tuples_and_transparency():
    import xml.etree.ElementTree as ET

    # RGB and RGBA tuples on SvgPathImage
    img = qrcode.make(
        "test",
        image_factory="svg-path",
        fill_color=(29, 53, 87, 128),
        back_color=(241, 250, 238),
    )
    root = ET.fromstring(img.to_bytes())
    bg = next(
        el for el in root if el.tag.endswith("rect") and el.get("width") == "100%"
    )
    assert bg.get("fill") == "#f1faee"
    assert bg.get("fill-opacity") is None
    assert img.path.get("fill") == "#1d3557"
    assert img.path.get("fill-opacity") == "0.502"

    # Translucent fill on element-based SvgImage must not make opaque background translucent
    elem_img = qrcode.make(
        "test",
        image_factory="svg",
        fill_color=(29, 53, 87, 128),
        back_color="#ffffff",
    )
    elem_root = ET.fromstring(elem_img.to_bytes())
    assert elem_root.get("fill") == "#1d3557"
    assert elem_root.get("fill-opacity") == "0.502"
    elem_bg = next(
        el for el in elem_root if el.tag.endswith("rect") and el.get("width") == "100%"
    )
    assert elem_bg.get("fill") == "#ffffff"
    assert elem_bg.get("fill-opacity") == "1"

    # Translucent background
    trans_bg_img = qrcode.make(
        "test",
        image_factory="svg-path",
        back_color=(255, 255, 255, 128),
    )
    trans_root = ET.fromstring(trans_bg_img.to_bytes())
    trans_bg = next(
        el for el in trans_root if el.tag.endswith("rect") and el.get("width") == "100%"
    )
    assert trans_bg.get("fill") == "#ffffff"
    assert trans_bg.get("fill-opacity") == "0.502"

    # Transparent back_color overrides SvgPathFillImage.background = "white"
    cleared = qrcode.make(
        "test", image_factory="svg-path-fill", back_color="transparent"
    )
    cleared_root = ET.fromstring(cleared.to_bytes())
    assert not any(
        el.tag.endswith("rect") and el.get("width") == "100%" for el in cleared_root
    )

    # Zero-alpha RGBA back_color also omits background rect
    cleared_rgba = qrcode.make(
        "test", image_factory="svg-fill", back_color=(255, 255, 255, 0)
    )
    cleared_rgba_root = ET.fromstring(cleared_rgba.to_bytes())
    assert not any(
        el.tag.endswith("rect") and el.get("width") == "100%"
        for el in cleared_rgba_root
    )

    # Transparent fill_color emits fill="none"
    invisible = qrcode.make("test", image_factory="svg-path", fill_color="transparent")
    assert invisible.path.get("fill") == "none"

    # Root attrib fill-opacity must not leak onto an opaque background rect
    attrib_opacity_img = qrcode.make(
        "test",
        image_factory="svg",
        back_color="white",
        attrib={"fill-opacity": "0.4"},
    )
    attrib_root = ET.fromstring(attrib_opacity_img.to_bytes())
    attrib_bg = next(
        el
        for el in attrib_root
        if el.tag.endswith("rect") and el.get("width") == "100%"
    )
    assert attrib_bg.get("fill-opacity") == "1"


def test_svg_invalid_colors_and_formats():
    import pytest

    for bad in (
        "",
        "   ",
        "red\x00",
        "red\nblue",
        123,
        (1, 2),
        (256, 0, 0),
        (True, 0, 0),
    ):
        with pytest.raises(ValueError, match="Invalid color"):
            qrcode.make("test", image_factory="svg-path", fill_color=bad)

    img = qrcode.make("test", image_factory="svg-path")
    assert img.to_bytes(format="svg") == img.to_bytes()
    with pytest.raises(ValueError, match="Cannot set SvgPathImage type to PNG"):
        img.to_bytes(format="PNG")


@pytest.mark.parametrize("factory", ["svg", "svg-path", "svg-fragment"])
@pytest.mark.parametrize("option", ["fill_color", "back_color", "eye_color"])
def test_svg_color_of_other_whole_numbers(factory, option):
    class Whole:
        """An integer which isn't an int, like those from numpy."""

        def __init__(self, value):
            self.value = value

        def __index__(self):
            return self.value

    whole = qrcode.make(
        "test",
        image_factory=factory,
        **{option: (Whole(200), Whole(0), Whole(0), Whole(255))},
    )
    plain = qrcode.make("test", image_factory=factory, **{option: (200, 0, 0, 255)})
    assert whole.to_bytes() == plain.to_bytes()

    for bad in ((True, 0, 0), (1.5, 0, 0), (Whole(256), 0, 0)):
        with pytest.raises(ValueError, match="Invalid color"):
            qrcode.make("test", image_factory=factory, **{option: bad})


def test_svg_direct_svg_method_keeps_subclass_background():
    class CustomBg(svg.SvgImage):
        background = "ivory"

        def new_image(self, **kwargs):
            return self._svg(**kwargs)

    img = qrcode.make("test", image_factory=CustomBg)
    assert b'fill="ivory"' in img.to_bytes()


@pytest.mark.parametrize("factory", [svg.SvgImage, svg.SvgPathImage])
@pytest.mark.parametrize("name", ["code.png", "code.pdf"])
def test_svg_save_refuses_other_format_suffix(tmp_path, factory, name):
    img = qrcode.make("test", image_factory=factory)
    out = tmp_path / name
    with pytest.raises(ValueError, match=f"{factory.__name__} only writes SVG"):
        img.save(out)
    assert not out.exists()
    img.save(out, format="SVG")
    assert out.read_bytes() == img.to_bytes()


@pytest.mark.parametrize("name", ["code.svg", "code.SVG", "code.svgz", "code"])
def test_svg_save_svg_suffixes(tmp_path, name):
    img = qrcode.make("test", image_factory=svg.SvgPathImage)
    img.save(tmp_path / name)
    assert (tmp_path / name).read_bytes() == img.to_bytes()


def _etree_output(img):
    """What xml.etree writes for the image's tree itself."""
    text = svg.ET.tostring(img.get_image(), encoding="unicode")
    stream = io.BytesIO()
    svg.ET.ElementTree(img.get_image()).write(
        stream, encoding="UTF-8", xml_declaration=True
    )
    return text, stream.getvalue()


def _output(img):
    stream = io.BytesIO()
    img.save(stream)
    return str(img), stream.getvalue()


@pytest.mark.parametrize(
    "change",
    [
        None,
        lambda root: root.append(svg.ET.Comment("made by hand")),
        lambda root: svg.ET.SubElement(root, "{http://example.com/x}extra"),
        lambda root: root.set("data-label", 'quotes " & <tags>\n'),
        lambda root: setattr(root[-1], "tail", "\n"),
    ],
    ids=["plain", "comment", "namespace", "escaped", "tail"],
)
def test_written_as_etree_writes_it(change):
    qr = qrcode.QRCode()
    qr.add_data("01234567")
    img = qr.make_image(image_factory=svg.SvgImage, title="ünïcode")
    if change:
        change(img.get_image())

    assert _output(img) == _etree_output(img)


def test_a_fragment_is_written_without_a_declaration_in_ascii():
    qr = qrcode.QRCode()
    qr.add_data("01234567")
    img = qr.make_image(image_factory=svg.SvgFragmentImage, title="ünïcode")
    stream = io.BytesIO()
    img.save(stream)

    expected = io.BytesIO()
    svg.ET.ElementTree(img.get_image()).write(expected, xml_declaration=False)
    assert stream.getvalue() == expected.getvalue()
    assert b"&#252;" in stream.getvalue()


@pytest.mark.parametrize(
    "drawers",
    [
        {},
        {"eye": svg.svg_drawers.SvgSquareDrawer(size_ratio=Decimal("0.5"))},
        {"eye": "leaf"},
        {"eye": "leaf", "eye_color": "red", "alignment": "body"},
        {"eye": "leaf", "alignment": "square"},
        {"eye_color": "red", "alignment": "bevel"},
    ],
    ids=["same", "smaller-eyes", "leaf", "colored", "square", "bevel"],
)
def test_squares_are_drawn_all_at_once_as_one_by_one(drawers):
    class Bulk(svg.SvgImage):
        def _draw_all_modules(self):
            assert super()._draw_all_modules()
            return True

    class OneByOne(svg.SvgImage):
        def drawrect_context(self, row, col, qr):
            super().drawrect_context(row, col, qr)

    qr = qrcode.QRCode(version=7, box_size=3)
    qr.add_data("01234567")

    img = qr.make_image(image_factory=Bulk, **drawers)
    one_by_one = qr.make_image(image_factory=OneByOne, **drawers)
    assert str(img) == str(one_by_one)


def test_a_subclass_can_move_the_squares():
    class Lower(svg.SvgImage):
        def pixel_box(self, row, col):
            return super().pixel_box(row + 1, col)

    qr = qrcode.QRCode()
    qr.add_data("01234567")
    first = qr.make_image(image_factory=Lower).get_image()[0]

    # The corner module, a row below the quiet zone of four.
    assert (first.get("x"), first.get("y")) == ("40", "50")


@pytest.mark.parametrize("factory", [svg.SvgImage, svg.SvgPathImage])
@pytest.mark.parametrize(
    "style",
    [
        {"body": "horizontal-bars"},
        {"body": "vertical-bars"},
        {"eye": "leaf", "alignment": "bevel"},
    ],
)
@pytest.mark.parametrize("moved", [1, -1])
def test_a_subclass_can_move_bars_and_named_eyes(factory, style, moved):
    class EachModule(factory):
        """Which SvgPathImage doesn't merge, as it doesn't the moved ones."""

        def drawrect_context(self, row, col, qr):
            super().drawrect_context(row, col, qr)

    class Moved(factory):
        def pixel_box(self, row, col):
            return super().pixel_box(row + moved, col + moved)

    def shapes(factory, border):
        qr = qrcode.QRCode(version=2, border=border)
        qr.add_data("01234567")
        img = qr.make_image(image_factory=factory, **style)
        return [element.attrib for element in img.get_image()]

    class MovedDirectly(Moved):
        def drawrect_context(self, row, col, qr):
            drawer = self.module_drawer
            if self.is_eye(row, col):
                drawer = self.eye_drawer
            elif self.is_alignment(row, col):
                drawer = self.alignment_drawer
            is_active = qr.active_with_neighbors(row, col)
            drawer.drawrect(self.pixel_box(row, col), is_active)

    # The same as in a wider or narrower border.
    expected = shapes(EachModule, 4 + moved)
    assert shapes(Moved, 4) == expected
    # However the drawers are called.
    assert shapes(MovedDirectly, 4) == expected


@pytest.mark.parametrize("body", ["horizontal-bars", "vertical-bars"])
def test_bars_are_split_where_a_subclass_leaves_gaps(body):
    class Spread(svg.SvgImage):
        def pixel_box(self, row, col):
            (x0, y0), (x1, y1) = super().pixel_box(row, col)
            return (x0 + col, y0 + row), (x1 + col, y1 + row)

    qr = qrcode.QRCode(version=1)
    qr.add_data("01234567")
    img = qr.make_image(image_factory=Spread, body=body)

    assert len(img.get_image()) == sum(map(sum, qr.modules))
