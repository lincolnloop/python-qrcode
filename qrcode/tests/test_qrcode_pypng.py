import io
from pathlib import Path

import pytest

import qrcode
import qrcode.util
from qrcode.image.pure import PyPNGImage
from qrcode.tests.consts import UNICODE_TEXT

png = pytest.importorskip("png", reason="png is not installed")


def test_render_pypng():
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PyPNGImage)
    assert isinstance(img.get_image(), png.Writer)

    img.save(io.BytesIO())


def test_render_pypng_to_str(tmp_path):
    qr = qrcode.QRCode()
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PyPNGImage)
    assert isinstance(img.get_image(), png.Writer)

    expected = io.BytesIO()
    img.save(expected)

    output = tmp_path / "test_file.png"
    img.save(str(output))

    assert output.read_bytes() == expected.getvalue()


@pytest.mark.parametrize("path_type", [str, Path])
@pytest.mark.parametrize("box_size", [1, 3])
def test_render_pypng_to_path(tmp_path, path_type, box_size):
    qr = qrcode.QRCode(box_size=box_size)
    qr.add_data(UNICODE_TEXT)
    img = qr.make_image(image_factory=PyPNGImage)
    expected = io.BytesIO()
    img.save(expected)

    output_path = tmp_path / "qrcode.png"
    img.save(path_type(output_path))

    assert output_path.read_bytes() == expected.getvalue()
