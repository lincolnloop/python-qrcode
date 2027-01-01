"""
SvgPathImage draws the outlines of the dark areas instead of a square for each
module. These tests read the path back into a matrix of modules.
"""

import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from itertools import accumulate

import pytest

import qrcode
from qrcode.console_scripts import main
from qrcode.image import svg
from qrcode.image.styles.colormasks import HorizontalGradientColorMask
from qrcode.image.styles.moduledrawers.svg import (
    SvgPathSquareDrawer,
)

SVG = "{http://www.w3.org/2000/svg}"
URL = "https://github.com/lincolnloop/python-qrcode"


def parse_path(d):
    """
    Return the polygons, as lists of points, of path data which only uses
    explicit M, L, H, V and Z commands, absolute or relative.
    """
    polygons = []
    x = y = Decimal(0)
    tokens = iter(re.findall(r"[A-Za-z]|-?\d*\.?\d+", d))
    for token in tokens:
        command = token.upper()
        if command == "Z":
            x, y = polygons[-1][0]
            continue
        assert command in "MLHV", f"Unsupported path command {token}"
        relative = token.islower()
        new_x, new_y = (x, y) if not relative else (Decimal(0), Decimal(0))
        if command != "V":
            new_x = Decimal(next(tokens))
        if command != "H":
            new_y = Decimal(next(tokens))
        if relative:
            new_x, new_y = (
                x + (new_x if command != "V" else 0),
                y + (new_y if command != "H" else 0),
            )
        x, y = new_x, new_y
        if command == "M":
            polygons.append([])
        polygons[-1].append((x, y))
    return polygons


def path_matrix(source, size):
    """
    Return the modules which the path of an SVG fills, as rows of booleans
    for an image of ``size`` modules, quiet zone included.

    Fails unless every line of the path follows the grid of modules, so that a
    module is either wholly filled or not at all, and unless the non-zero and
    the even-odd fill rules fill the same modules.
    """
    root = ET.fromstring(source)
    path = root.find(f"{SVG}path")
    box_size = Decimal(root.get("viewBox").split()[-1]) / size
    scale = Decimal(
        re.fullmatch(r"scale\((.+)\)", path.get("transform", "scale(1)"))[1]
    )
    # Each vertical line changes how often the path winds around the modules to
    # its right.
    turns = [[0] * (size + 1) for _ in range(size)]
    for polygon in parse_path(path.get("d")):
        points = [(x * scale / box_size, y * scale / box_size) for x, y in polygon]
        for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1], strict=True):
            assert x0 == x1 or y0 == y1, "The path has a diagonal line"
            assert {x0 % 1, y0 % 1} == {0}, "The path leaves the grid"
            for row in range(int(min(y0, y1)), int(max(y0, y1))):
                turns[row][int(x0)] += 1 if y1 > y0 else -1
    windings = [list(accumulate(row[:-1])) for row in turns]
    matrix = [[winding != 0 for winding in row] for row in windings]
    assert matrix == [[winding % 2 == 1 for winding in row] for row in windings]
    return matrix


def make_path(image_factory, modules, *, border=0, box_size=1, **kwargs):
    """Draw a matrix of modules with a path factory, without a QRCode."""
    img = image_factory(
        border, len(modules), box_size, qrcode_modules=modules, **kwargs
    )
    img.process()
    return img


def test_parse_path():
    assert parse_path("M1,2H3V4L1 4zm5 5h1v-1l-1 0Z") == [
        [(1, 2), (3, 2), (3, 4), (1, 4)],
        [(6, 7), (7, 7), (7, 6), (6, 6)],
    ]


@pytest.mark.parametrize(
    "image_factory", [svg.SvgPathImage, svg.SvgPathFillImage], ids=lambda f: f.__name__
)
@pytest.mark.parametrize("border", [0, 1, 4])
@pytest.mark.parametrize("box_size", [1, 3, 10])
@pytest.mark.parametrize("version", [1, 2, 7])
def test_path_draws_the_matrix(image_factory, version, box_size, border):
    qr = qrcode.QRCode(version=version, box_size=box_size, border=border)
    qr.add_data(URL[: 14 * version])
    img = qr.make_image(image_factory=image_factory)

    matrix = qr.get_matrix()
    assert path_matrix(str(img), len(matrix)) == matrix
    size = len(matrix) * box_size
    assert img.get_image().get("viewBox") == f"0 0 {size} {size}"


def test_path_is_small():
    qr = qrcode.QRCode()
    qr.add_data(URL)
    img = qr.make_image(image_factory=svg.SvgPathImage)

    assert qr.version == 4
    # A square for each module took 11078 bytes.
    assert len(str(img)) <= 1678


def test_path_is_scaled_to_the_box_size():
    qr = qrcode.QRCode(box_size=10)
    qr.add_data(URL)
    path = qr.make_image(image_factory=svg.SvgPathImage).path

    assert path.get("transform") == "scale(10)"
    # In modules: the top left finder pattern starts after a border of four.
    assert path.get("d").startswith("M4 4h7v7h-7zm")
    assert re.fullmatch(r"M4 4(h-?\d+|v-?\d+|zm-?\d+ \d+)+z", path.get("d"))


def test_path_is_scaled_to_a_fractional_box_size():
    modules = [[True, False], [True, True]]
    img = make_path(svg.SvgPathImage, modules, border=1, box_size=Decimal("2.5"))

    assert img.get_image().get("viewBox") == "0 0 10.0 10.0"
    assert img.path.get("transform") == "scale(2.5)"
    assert path_matrix(str(img), 4) == [
        [False] * 4,
        [False, True, False, False],
        [False, True, True, False],
        [False] * 4,
    ]


def test_path_has_no_transform_for_a_box_size_of_one():
    qr = qrcode.QRCode(box_size=1)
    qr.add_data(URL)
    path = qr.make_image(image_factory=svg.SvgPathImage).path

    assert "transform" not in path.attrib


def test_path_fill_image_has_a_background():
    qr = qrcode.QRCode()
    qr.add_data(URL)
    root = qr.make_image(image_factory=svg.SvgPathFillImage).get_image()

    assert [el.tag for el in root] == ["rect", "path"]
    assert root[0].get("fill") == "white"


def test_path_keeps_the_width_and_height():
    qr = qrcode.QRCode()
    qr.add_data(URL)
    img = qr.make_image(image_factory=svg.SvgPathImage, width="29mm", height="29mm")

    root = img.get_image()
    assert (root.get("width"), root.get("height")) == ("29mm", "29mm")
    assert root.get("viewBox") == "0 0 410 410"
    assert path_matrix(str(img), 41) == qr.get_matrix()


def test_path_runs_straight_through_diagonal_modules():
    # Two modules which only touch at a corner are drawn as a figure of eight,
    # one clockwise and the other anticlockwise.
    modules = [[True, False], [False, True]]
    img = make_path(svg.SvgPathImage, modules)

    assert img.path.get("d") == "M0 0h1v2h1v-1h-2z"
    assert img.path.get("fill-rule") == "evenodd"
    assert path_matrix(str(img), 2) == modules


def test_path_turns_where_an_area_touches_itself():
    # Both of the modules which touch are in one area, drawn one way round, so
    # the outline turns there, and draws the hole as part of the same loop.
    modules = [[True, True, True], [True, False, True], [True, True, False]]
    img = make_path(svg.SvgPathImage, modules)

    assert img.path.get("d").count("z") == 1
    assert path_matrix(str(img), 3) == modules


@pytest.mark.parametrize(
    "modules",
    [
        [[True, False, True], [False, True, False], [True, False, True]],
        [[False, True, False], [True, False, True], [False, True, False]],
        [[True, True, True], [True, False, True], [True, True, True]],
        [[True, True, False], [True, False, True], [False, True, True]],
        [[True] * 3] * 3,
    ],
    ids=["checks", "diamond", "ring", "diagonal-hole", "full"],
)
@pytest.mark.parametrize("border", [0, 2])
def test_path_draws_awkward_shapes(modules, border):
    img = make_path(svg.SvgPathImage, modules, border=border, box_size=10)

    blank = [False] * (3 + border * 2)
    expected = [
        *[blank] * border,
        *([False] * border + row + [False] * border for row in modules),
        *[blank] * border,
    ]
    assert path_matrix(str(img), len(expected)) == expected


def test_path_of_a_symbol_with_no_dark_modules_is_empty():
    img = make_path(svg.SvgPathFillImage, [[False] * 3] * 3, border=1)

    assert img.path.get("d") == ""
    assert path_matrix(str(img), 5) == [[False] * 5] * 5


def test_path_uses_the_even_odd_rule_whatever_the_style():
    class Colored(svg.SvgPathImage):
        QR_PATH_STYLE = {"fill": "darkblue", "fill-rule": "nonzero"}

    path = qrcode.make(URL, image_factory=Colored).path

    assert path.get("fill") == "darkblue"
    assert path.get("fill-rule") == "evenodd"
    assert svg.SvgPathImage.QR_PATH_STYLE["fill-rule"] == "nonzero"


class CustomSquareDrawer(SvgPathSquareDrawer):
    pass


@pytest.mark.parametrize(
    "drawers",
    [
        {"body": "circle"},
        {"body": "gapped-square"},
        {"eye": SvgPathSquareDrawer(size_ratio=Decimal("0.8"))},
        {"body": CustomSquareDrawer()},
    ],
    ids=["circle", "gapped", "gapped-eyes", "subclass"],
)
def test_other_drawers_still_draw_each_module(drawers):
    qr = qrcode.QRCode(version=1)
    qr.add_data("drawers")
    path = qr.make_image(image_factory=svg.SvgPathImage, **drawers).path

    dark = sum(map(sum, qr.modules))
    assert path.get("d").count("M") == dark
    assert path.get("fill-rule") == "nonzero"
    assert "transform" not in path.attrib


class EachModule(svg.SvgPathImage):
    """Overriding this has every module drawn by itself, in pixels."""

    def drawrect_context(self, row, col, qr):
        super().drawrect_context(row, col, qr)


@pytest.mark.parametrize("eye_color", [None, "red"])
@pytest.mark.parametrize(
    "style",
    [
        {"eye": "leaf"},
        {"eye": "leaf", "alignment": "body"},
        {"eye": "rounded", "eye_center": "circle", "alignment": "square"},
        {"alignment": "bevel"},
    ],
)
def test_named_patterns_are_drawn_beside_merged_squares(style, eye_color):
    # With a box size of one, a module is a pixel, so that the shapes of the
    # patterns are written the same whether or not the squares are merged.
    qr = qrcode.QRCode(version=7, box_size=1, border=4)
    qr.add_data("patterns")
    merged = qr.make_image(image_factory=svg.SvgPathImage, eye_color=eye_color, **style)
    each = qr.make_image(image_factory=EachModule, eye_color=eye_color, **style)

    def split(img):
        """The modules drawn as squares, and the shapes of the patterns."""
        size = img.pixel_size
        modules = [[False] * size for _ in range(size)]
        shapes = []
        for path in img.get_image().findall("path"):
            d = path.get("d")
            # Only the shapes of patterns end with a capital.
            start = re.search(r"M[^Mz]*Z|$", d).start()
            squares = "".join(re.findall(r"M[^Zz]*z", d)) if img is each else d[:start]
            shapes.append(re.findall(r"M[^MzZ]*Z", d))
            source = f'<svg xmlns="{SVG[1:-1]}" viewBox="0 0 {size} {size}">'
            source += f'<path d="{squares}"/></svg>'
            for row, more in zip(modules, path_matrix(source, size), strict=True):
                row[:] = map(any, zip(row, more, strict=True))
        return modules, [sorted(part) for part in shapes]

    assert split(merged) == split(each)
    assert len(merged.to_bytes()) < len(each.to_bytes()) / 2


@pytest.mark.parametrize(("eye", "merged"), [(None, True), ("leaf", False)])
def test_a_subclass_drawing_its_own_eyes_still_merges_plain_squares(eye, merged):
    class OwnEyes(svg.SvgPathImage):
        def draw_eye(self, x, y, contours):
            super().draw_eye(x, y, contours)

    img = qrcode.make("x", image_factory=OwnEyes, eye=eye)
    assert ("transform" in img.path.attrib) == merged


def test_named_patterns_are_scaled_with_merged_squares():
    img = qrcode.make("x", image_factory=svg.SvgPathImage, box_size=3, eye="leaf")
    assert img.path.get("transform") == "scale(3)"
    # The finder's pointed corner, just inside the quiet zone of four.
    assert "M4,4" in img.path.get("d")


def test_a_square_for_each_module_is_the_same_picture():
    # A subclass of the square drawer is not merged into outlines.
    qr = qrcode.QRCode(version=1)
    qr.add_data("drawers")
    img = qr.make_image(
        image_factory=svg.SvgPathImage,
        body=CustomSquareDrawer(),
        eye=CustomSquareDrawer(),
    )

    assert path_matrix(str(img), 29) == qr.get_matrix()


def test_a_subclass_drawing_each_module_is_still_called():
    # Merged squares skip drawing the modules one by one, but not for a
    # subclass which draws them itself.
    class Counting(svg.SvgPathImage):
        calls = 0

        def drawrect_context(self, row, col, qr):
            Counting.calls += 1
            super().drawrect_context(row, col, qr)

    qr = qrcode.QRCode(version=1)
    qr.add_data("drawers")
    img = qr.make_image(image_factory=Counting)

    assert Counting.calls == 21 * 21
    assert path_matrix(str(img), 29) == qr.get_matrix()


def test_a_subclass_can_leave_modules_out():
    class Hole(svg.SvgPathImage):
        def drawrect_context(self, row, col, qr):
            if not (8 <= row < 13 and 8 <= col < 13):
                super().drawrect_context(row, col, qr)

    qr = qrcode.QRCode(version=1)
    qr.add_data("drawers")
    img = qr.make_image(image_factory=Hole)

    # The same rows and columns, after a quiet zone of four.
    expected = qr.get_matrix()
    assert any(any(row[12:17]) for row in expected[12:17])
    for row in expected[12:17]:
        row[12:17] = [False] * 5
    assert path_matrix(str(img), 29) == expected

    # These squares are in pixels, and so is the gradient across the image.
    mask = HorizontalGradientColorMask()
    img = qr.make_image(image_factory=Hole, color_mask=mask)
    assert f'x2="{img.pixel_size}"' in str(img)


def test_a_subclass_can_move_the_modules_of_a_path():
    class Lower(svg.SvgPathImage):
        def pixel_box(self, row, col):
            return super().pixel_box(row + 1, col)

    qr = qrcode.QRCode(version=1)
    qr.add_data("drawers")
    img = qr.make_image(image_factory=Lower)

    assert path_matrix(str(img), 29) == [[False] * 29, *qr.get_matrix()[:-1]]


def test_script_svg_path(capfdbinary):
    main(["testtext", "--factory=svg-path"])

    out = capfdbinary.readouterr().out
    qr = qrcode.QRCode()
    qr.add_data("testtext")
    assert path_matrix(out, 29) == qr.get_matrix()
    assert len(out) < 1000
