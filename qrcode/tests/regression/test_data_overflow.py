import io

import pytest

import qrcode
from qrcode import util
from qrcode.console_scripts import main
from qrcode.exceptions import DataOverflowError


@pytest.mark.parametrize("version", [None, 1, 40])
@pytest.mark.parametrize("error_correction", range(4))
def test_best_fit_overflow(version, error_correction):
    max_bytes = (util.BIT_LIMIT_TABLE[error_correction][40] - 4 - 16) // 8
    # A fixed mask pattern skips scoring all eight, which is slow at version 40.
    options = {
        "version": version,
        "error_correction": error_correction,
        "mask_pattern": 0,
    }
    qr = qrcode.QRCode(**options)
    qr.add_data(b"\xff" * max_bytes, optimize=0)
    qr.make()
    assert qr.version == 40

    qr = qrcode.QRCode(**options)
    qr.add_data(b"\xff" * (max_bytes + 1), optimize=0)
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


def test_best_fit_overflow_after_mode_size_recheck():
    # Fits version 40 with version 1 length fields, but not with the wider
    # version 27+ fields, so the overflow is only found on the recursion.
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    chunks = util.BIT_LIMIT_TABLE[qrcode.ERROR_CORRECT_L][40] // (4 + 10 + 10)
    for _ in range(chunks):
        qr.add_data(util.QRData(b"111", mode=util.MODE_NUMBER))
    with pytest.raises(DataOverflowError):
        qr.make()


def test_overflow_multiple_chunks():
    qr = qrcode.QRCode()
    for _ in range(40):
        qr.add_data(b"x" * 100, optimize=0)
    with pytest.raises(DataOverflowError):
        qr.make()


@pytest.mark.parametrize(
    "call",
    [
        lambda qr: qr.version,
        lambda qr: qr.get_ascii(),
        lambda qr: qr.print_ascii(out=io.StringIO()),
        lambda qr: qr.get_matrix(),
        lambda qr: qr.make_image(),
    ],
)
def test_overflow_implicit_make(call):
    qr = qrcode.QRCode()
    qr.add_data(b"x" * 8000)
    with pytest.raises(DataOverflowError):
        call(qr)


def test_overflow_is_value_error():
    with pytest.raises(ValueError, match="too large"):
        qrcode.make(b"x" * 8000)


def test_script_overflow(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["x" * 8000, "--ascii"])
    assert exc.value.code == 2
    assert "too large" in capsys.readouterr().err


def test_mask_func_invalid():
    with pytest.raises(ValueError, match="Bad mask pattern: 8"):
        util.mask_func(8)


@pytest.mark.parametrize("data", [b"a", b"Aa", b"aA", b"ABa"])
def test_alphanumeric_write_invalid(data):
    qr_data = util.QRData(data, mode=util.MODE_ALPHA_NUM, check_data=False)
    with pytest.raises(ValueError, match="alphanumeric"):
        qr_data.write(util.BitBuffer())
