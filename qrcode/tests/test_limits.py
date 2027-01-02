"""
Limits on the work which untrusted input can ask for: data which no QR code
can hold is turned down without encoding it, and raster images have a largest
size.
"""

from unittest import mock

import pytest

import qrcode
from qrcode import util
from qrcode.exceptions import DataOverflowError
from qrcode.image.text import TextImage

_unreachable = mock.Mock(side_effect=AssertionError("oversized data was encoded"))


def test_oversized_data_is_not_split(monkeypatch):
    monkeypatch.setattr(util, "optimal_data_chunks", _unreachable)
    qr = qrcode.QRCode()
    qr.add_data(b"1x" * 4000)
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


def test_oversized_total_is_not_split(monkeypatch):
    qr = qrcode.QRCode()
    # Each of these would fit, but not both.
    qr.add_data(b"x" * 2000)
    monkeypatch.setattr(util, "optimal_data_chunks", _unreachable)
    qr.add_data(b"x" * 2000)
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


def test_oversized_append_falls_back_to_bytes_and_clear_resets_bound(monkeypatch):
    qr = qrcode.QRCode()
    qr.add_data(b"1234567890")
    assert qr.data_list[0].mode == util.MODE_NUMBER
    with monkeypatch.context() as patch:
        patch.setattr(util, "optimal_data_chunks", _unreachable)
        qr.add_data(b"x" * 3000)
        # Once over the limit, further appends need no measuring either.
        patch.setattr(util, "fewest_data_bits", _unreachable)
        qr.add_data(b"123")
    assert [c.mode for c in qr.data_list] == [util.MODE_8BIT_BYTE] * 3
    qr.clear()
    qr.add_data(b"1234567890")
    assert qr.data_list[0].mode == util.MODE_NUMBER


def test_oversized_mixed_additions_recheck_after_edit():
    qr = qrcode.QRCode()
    qr.add_data(b"1234567890")
    qr.add_data(b"x" * 3000, optimize=False)
    assert [c.mode for c in qr.data_list] == [util.MODE_8BIT_BYTE] * 2
    qr.data_list[1].data = b"x"
    qr.add_data(b"1234567890")
    assert qr.data_list[-1].mode == util.MODE_NUMBER
    qr.make()
    assert qr.version == 2


@pytest.mark.parametrize("optimize", [True, False])
@pytest.mark.parametrize(
    "data",
    ["1" * 8000, "A" * 8000, b"\xff" * 8000],
    ids=["digits", "alphanumeric", "bytes"],
)
def test_oversized_data_is_not_written(monkeypatch, data, optimize):
    monkeypatch.setattr(util.QRData, "write", _unreachable)
    qr = qrcode.QRCode()
    qr.add_data(data, optimize=optimize)
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


@pytest.mark.parametrize("optimize", [True, False])
@pytest.mark.parametrize(
    ("character", "most"),
    [("1", 7089), ("A", 4296), (b"\xff", 2953)],
    ids=["digits", "alphanumeric", "bytes"],
)
def test_largest_data_still_fits(character, most, optimize):
    # A fixed mask pattern skips scoring all eight, which is slow at version 40.
    qr = qrcode.QRCode(error_correction="L", mask_pattern=0)
    qr.add_data(character * most, optimize=optimize)
    qr.make()
    assert qr.version == 40

    qr = qrcode.QRCode(error_correction="L", mask_pattern=0)
    qr.add_data(character * (most + 1), optimize=optimize)
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


@pytest.fixture(params=["png", "pil"])
def raster_factory(request):
    if request.param == "pil":
        pytest.importorskip("PIL", reason="Requires PIL")
    return qrcode.image.resolve_factory(request.param)


def test_raster_image_too_large(raster_factory):
    # 29 modules of 400 pixels: 134 megapixels.
    with pytest.raises(ValueError, match="max_pixels"):
        qrcode.make("x", box_size=400, image_factory=raster_factory)


def test_raster_image_too_large_from_border(raster_factory):
    # 3021 modules of 10 pixels: 912 megapixels.
    with pytest.raises(ValueError, match="max_pixels"):
        qrcode.make("x", border=1500, image_factory=raster_factory)


def test_raster_limit_can_be_changed(raster_factory):
    # A version 1 code with the default box size and border is 290 pixels wide.
    class Exact(raster_factory):
        max_pixels = 290 * 290

    class Small(raster_factory):
        max_pixels = 290 * 290 - 1

    assert qrcode.make("x", image_factory=Exact).pixel_size == 290
    with pytest.raises(ValueError, match="max_pixels"):
        qrcode.make("x", image_factory=Small)


def test_raster_limit_can_be_removed(raster_factory):
    class Small(raster_factory):
        max_pixels = 1

    class Unlimited(Small):
        max_pixels = None

    assert qrcode.make("x", image_factory=Unlimited).pixel_size == 290


def test_svg_has_no_size_limit():
    img = qrcode.make("x", box_size=100_000, image_factory="svg-path")
    assert img.pixel_size == 2_900_000
    assert b"<svg" in img.to_bytes()


@pytest.mark.parametrize("ratio", [0, -0.25, 1.01, 3, float("nan")])
def test_embedded_image_ratio_out_of_range(ratio):
    Image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    with pytest.raises(ValueError, match="embedded_image_ratio"):
        qrcode.make(
            "x",
            error_correction="H",
            image_factory="pil",
            embedded_image=Image.new("RGB", (10, 10), "red"),
            embedded_image_ratio=ratio,
        )


def test_embedded_image_ratio_whole_code():
    Image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    img = qrcode.make(
        "x",
        error_correction="H",
        image_factory="pil",
        embedded_image=Image.new("RGB", (10, 10), "red"),
        embedded_image_ratio=1,
    )
    # The default border is 4 modules of 10px, which the logo leaves clear.
    assert img.get_image().getpixel((39, 39)) == (255, 255, 255)
    assert img.get_image().getpixel((40, 40)) == (255, 0, 0)
    assert img.get_image().getpixel((249, 249)) == (255, 0, 0)
    assert img.get_image().getpixel((250, 250)) == (255, 255, 255)


def test_text_too_large_from_border():
    # 1021 modules square, which is over a million.
    with pytest.raises(ValueError, match="max_modules"):
        qrcode.make("x", border=500, image_factory="text")


def test_ascii_too_large_from_border():
    qr = qrcode.QRCode(border=500)
    qr.add_data("x")
    with pytest.raises(ValueError, match="max_modules"):
        qr.get_ascii()


def test_text_limit_can_be_changed():
    # A version 1 code with the default border is 29 modules wide.
    class Exact(TextImage):
        max_modules = 29 * 29

    class Small(TextImage):
        max_modules = 29 * 29 - 1

    # Two rows of modules to a line.
    assert str(qrcode.make("x", image_factory=Exact)).count("\n") == 15
    with pytest.raises(ValueError, match="max_modules"):
        qrcode.make("x", image_factory=Small)


def test_text_limit_can_be_removed():
    class Small(TextImage):
        max_modules = 1

    class Unlimited(Small):
        max_modules = None

    assert str(qrcode.make("x", image_factory=Unlimited)).count("\n") == 15


def test_matrix_too_large_from_border():
    qr = qrcode.QRCode()
    qr.add_data("x")
    # 999 modules square is under a million, and 1001 is over.
    assert len(qr.get_matrix(border=489)) == 999
    with pytest.raises(ValueError, match="border"):
        qr.get_matrix(border=490)

    qr.border = 490
    with pytest.raises(ValueError, match="border"):
        qr.get_matrix()
