import base64
import io

import pytest

import qrcode
from qrcode.image.pure import PyPNGImage
from qrcode.image.svg import SvgPathImage
from qrcode.tests.consts import UNICODE_TEXT
from qrcode.tests.test_qrcode_pure_png import expected_rows, read_png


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


def test_pure_png_data_uri():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PyPNGImage)
    _, _, rows, _ = read_png(decode(img.to_data_uri(), "image/png"))

    # Black is 0 and white is 1 in the PNG.
    assert rows == expected_rows(qr, dark=0, light=1)


def test_data_uri_of_an_unknown_format():
    pytest.importorskip("PIL.Image", reason="PIL is not installed")

    img = qrcode.make(UNICODE_TEXT)
    with pytest.raises(ValueError, match="data URI"):
        img.to_data_uri(format="TIFF")


@pytest.mark.parametrize("factory", ["png", "svg", "svg-path"])
def test_kind_argument_is_deprecated(tmp_path, factory):
    img = qrcode.make("test", image_factory=factory)
    kind = img.kind
    with pytest.deprecated_call(match="use format instead"):
        assert img.to_bytes(kind=kind) == img.to_bytes()
    with pytest.deprecated_call():
        assert img.to_data_uri(kind=kind) == img.to_data_uri()
    with pytest.deprecated_call():
        img.save(tmp_path / "code", kind=kind.lower())
    assert (tmp_path / "code").read_bytes() == img.to_bytes()
    with pytest.deprecated_call(), pytest.raises(ValueError, match="Conflicting"):
        img.to_bytes(kind=kind, format="JPEG")
