"""The SVG factories draw whole rows, as drawing each module would."""

from decimal import Decimal

import pytest

import qrcode
from qrcode.image.styles.moduledrawers import svg as drawers
from qrcode.image.svg import SvgImage, SvgPathImage


class ModulesImage(SvgImage):
    def drawrect_context(self, row, col, qr):
        # Overriding this has each module drawn by itself.
        super().drawrect_context(row, col, qr)


class ModulesPathImage(SvgPathImage):
    def drawrect_context(self, row, col, qr):
        super().drawrect_context(row, col, qr)


FACTORIES = [(SvgImage, ModulesImage), (SvgPathImage, ModulesPathImage)]
BODIES = [
    "circle",
    "gapped-circle",
    "gapped-square",
    "rounded",
    "soft",
    "horizontal-bars",
    "vertical-bars",
]
OPTIONS = [
    {},
    {"alignment": "body"},
    {"eye": "rounded"},
    {"eye": "rounded", "alignment": "body", "eye_color": "red"},
    {"eye_color": "red"},
]


def make(kind):
    # Version 7 has several alignment patterns, which data runs up to.
    qr = {
        "qr": lambda: qrcode.QRCode(version=7),
        "micro": qrcode.MicroQRCode,
        "rmqr": qrcode.RMQRCode,
    }[kind]()
    qr.add_data("12345")
    return qr


def assert_same(qr, factories, **options):
    rows, modules = (str(qr.make_image(factory, **options)) for factory in factories)
    assert rows == modules


@pytest.mark.parametrize("factories", FACTORIES)
@pytest.mark.parametrize("body", BODIES)
@pytest.mark.parametrize("options", OPTIONS)
def test_rows_match_modules(factories, body, options):
    assert_same(make("qr"), factories, body=body, **options)


@pytest.mark.parametrize("factories", FACTORIES)
@pytest.mark.parametrize("body", BODIES)
@pytest.mark.parametrize("kind", ["micro", "rmqr"])
@pytest.mark.parametrize(("box_size", "border"), [(10, 4), (3, 0)])
def test_rows_match_modules_of_other_codes(factories, body, kind, box_size, border):
    qr = make(kind)
    qr.box_size, qr.border = box_size, border
    assert_same(qr, factories, body=body)


@pytest.mark.parametrize("factories", FACTORIES)
@pytest.mark.parametrize("style", ["rounded", "horizontal-bars", "vertical-bars"])
def test_rows_match_modules_with_drawer_instances(factories, style):
    # Shared with the patterns, which bars then run into, and not shared.
    drawer = drawers.SvgConnectedDrawer(style)
    assert_same(make("qr"), factories, body=drawer, eye=drawer, eye_color="red")
    assert_same(
        make("qr"), factories, body=drawer, eye=drawers.SvgConnectedDrawer(style)
    )


def test_rows_match_modules_with_element_drawers_in_a_path_image():
    body = drawers.SvgCircleDrawer(size_ratio=Decimal("0.5"))
    eye = drawers.SvgSquareDrawer()
    assert_same(make("qr"), FACTORIES[1], body=body, eye=eye, eye_color="red")


@pytest.mark.parametrize("name", ["is_eye", "is_alignment"])
@pytest.mark.parametrize("factories", FACTORIES)
def test_rows_use_overridden_patterns(factories, name):
    def first_rows(self, row, col):
        return row < 9

    changed = [type(f.__name__, (f,), {name: first_rows}) for f in factories]
    options = {"body": "circle", "alignment": "square"}
    qr = make("qr")
    assert_same(qr, changed, **options)
    assert str(qr.make_image(changed[0], **options)) != str(
        qr.make_image(factories[0], **options)
    )
