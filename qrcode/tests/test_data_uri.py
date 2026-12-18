import base64
import io

import pytest

import qrcode
from qrcode.image.svg import SvgPathImage
from qrcode.tests.consts import UNICODE_TEXT


def decode(uri, mime):
    prefix = f"data:{mime};base64,"
    assert uri.startswith(prefix)
    return base64.b64decode(uri[len(prefix) :], validate=True)


def test_svg_data_uri():
    img = qrcode.make(UNICODE_TEXT, image_factory=SvgPathImage)
    expected = io.BytesIO()
    img.save(expected)

    assert decode(img.to_data_uri(), "image/svg+xml") == expected.getvalue()


def test_pil_data_uri():
    Image = pytest.importorskip("PIL.Image", reason="PIL is not installed")

    img = qrcode.make(UNICODE_TEXT)
    decoded = Image.open(io.BytesIO(decode(img.to_data_uri(), "image/png")))

    assert decoded.format == "PNG"
    assert decoded.size == (img.pixel_size, img.pixel_size)
    assert decoded.convert("L").tobytes() == img.convert("L").tobytes()


def test_pil_data_uri_with_another_format():
    Image = pytest.importorskip("PIL.Image", reason="PIL is not installed")

    img = qrcode.make(UNICODE_TEXT)
    uri = img.to_data_uri(format="GIF")

    assert Image.open(io.BytesIO(decode(uri, "image/gif"))).format == "GIF"


def test_styled_pil_data_uri():
    Image = pytest.importorskip("PIL.Image", reason="PIL is not installed")
    from qrcode.image.styledpil import StyledPilImage

    img = qrcode.make(UNICODE_TEXT, image_factory=StyledPilImage)
    decoded = Image.open(io.BytesIO(decode(img.to_data_uri(), "image/png")))

    assert decoded.format == "PNG"


def test_pypng_data_uri():
    png = pytest.importorskip("png", reason="pypng is not installed")
    from qrcode.image.pure import PyPNGImage

    img = qrcode.make(UNICODE_TEXT, image_factory=PyPNGImage)
    width, height, *_ = png.Reader(bytes=decode(img.to_data_uri(), "image/png")).read()

    assert width == height == (img.width + 2 * img.border) * img.box_size


def test_data_uri_of_an_unknown_format():
    pytest.importorskip("PIL.Image", reason="PIL is not installed")

    img = qrcode.make(UNICODE_TEXT)
    with pytest.raises(ValueError, match="data URI"):
        img.to_data_uri(format="TIFF")
