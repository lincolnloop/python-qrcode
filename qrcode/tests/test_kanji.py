from unittest import mock

import pytest

import qrcode
from qrcode import micro, util
from qrcode.exceptions import DataOverflowError
from qrcode.util import (
    MODE_8BIT_BYTE,
    MODE_ALPHA_NUM,
    MODE_KANJI,
    MODE_NUMBER,
    QRData,
)


def bit_string(buffer: util.BitBuffer) -> str:
    return "".join(f"{byte:08b}" for byte in buffer.buffer)[: len(buffer)]


def _decode_kanji_bits(bits: str, count: int) -> bytes:
    """Decode ``count`` 13-bit Kanji values back to Shift JIS (ISO 18004 6.4.6)."""
    out = bytearray()
    for i in range(count):
        value = int(bits[i * 13 : (i + 1) * 13], 2)
        high, low = divmod(value, 0xC0)
        low_byte = low + 0x40
        assert low_byte != 0x7F
        assert low_byte <= 0xFC
        high_byte = high + (0x81 if high < 0x1F else 0xC1)
        out.extend((high_byte, low_byte))
    return bytes(out)


def test_spec_examples():
    # ISO/IEC 18004:2006 6.4.6 examples: 点 (0x935F) and 茗 (0xE4AA).
    for source in ("点茗", b"\x93\x5f\xe4\xaa"):
        data = QRData(source, mode=MODE_KANJI)
        assert data.mode == MODE_KANJI
        assert data.data == b"\x93\x5f\xe4\xaa"
        assert len(data) == 2
        assert util.chunk_data_bits(data) == 26

        buffer = util.BitBuffer()
        data.write(buffer)
        assert bit_string(buffer) == "0110110011111" + "1101010101010"
        assert _decode_kanji_bits(bit_string(buffer), len(data)) == b"\x93\x5f\xe4\xaa"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (b"\x81\x40", 0),
        (b"\x81\x7e", 0x3E),
        (b"\x81\x80", 0x40),
        (b"\x9f\xfc", 0x1E * 0xC0 + 0xBC),
        (b"\xe0\x40", 0x1F * 0xC0),
        (b"\xea\xfc", 0x29 * 0xC0 + 0xBC),
        (b"\xeb\x40", 0x2A * 0xC0),
        (b"\xeb\x7e", 0x2A * 0xC0 + 0x3E),
        (b"\xeb\x80", 0x2A * 0xC0 + 0x40),
        (b"\xeb\xbf", (1 << 13) - 1),
    ],
)
def test_kanji_range_boundaries(raw, expected):
    data = QRData(raw, mode=MODE_KANJI)
    assert len(data) == 1
    buffer = util.BitBuffer()
    data.write(buffer)
    bits = bit_string(buffer)
    assert bits == f"{expected:013b}"
    assert _decode_kanji_bits(bits, 1) == raw


def test_empty_kanji():
    for source in ("", b""):
        data = QRData(source, mode=MODE_KANJI)
        assert len(data) == 0
        assert util.chunk_data_bits(data) == 0
        buffer = util.BitBuffer()
        data.write(buffer)
        assert len(buffer) == 0


@pytest.mark.parametrize(
    "bad",
    [
        # Odd byte length.
        b"\x93",
        b"\x93\x5f\xe4",
        # Lead byte outside 0x81..0x9F and 0xE0..0xEB.
        b"\x80\x40",
        b"\xa0\x40",
        b"\xdf\x40",
        b"\xec\x40",
        # Trail byte below 0x40, equal to 0x7F, or above 0xFC / 0xBF.
        b"\x81\x3f",
        b"\x82\x30",
        b"\xe0\x3f",
        b"\x81\x7f",
        b"\xe0\x7f",
        b"\xeb\x7f",
        b"\x81\xfd",
        b"\x9f\xfd",
        b"\xea\xfd",
        b"\xeb\xc0",
        b"\xeb\xfc",
    ],
)
def test_invalid_kanji_bytes_rejected(bad):
    with pytest.raises(ValueError, match="mode 8"):
        QRData(bad, mode=MODE_KANJI)

    unchecked = QRData(bad, mode=MODE_KANJI, check_data=False)
    with pytest.raises(ValueError, match=r"Kanji|MODE_KANJI"):
        unchecked.write(util.BitBuffer())


@pytest.mark.parametrize("bad", ["A", "AB", "点A", "ｱｲ", "😀", "é", "€", 123])
def test_invalid_kanji_strings_rejected(bad):
    with pytest.raises(ValueError, match="mode 8"):
        QRData(bad, mode=MODE_KANJI)


def test_kanji_not_chosen_automatically():
    data = QRData("点茗")
    assert data.mode == MODE_8BIT_BYTE
    assert data.data == "点茗".encode()

    # Forcing 8-bit byte mode on Shift JIS bytes must still work.
    raw = QRData(b"\x93\x5f", mode=MODE_8BIT_BYTE)
    assert raw.mode == MODE_8BIT_BYTE
    assert raw.data == b"\x93\x5f"


@pytest.mark.parametrize(
    ("version", "count_bits"),
    [(1, 8), (10, 10), (27, 12)],
)
def test_qr_write_data_list_and_roundtrip(version, count_bits):
    text = "点茗日本語"
    chunk = QRData(text, mode=MODE_KANJI)
    buffer = util.BitBuffer()
    util.write_data_list(buffer, [chunk], version)
    bits = bit_string(buffer)

    assert bits[:4] == "1000"
    assert int(bits[4 : 4 + count_bits], 2) == len(text)
    payload = bits[4 + count_bits :]
    assert len(payload) == len(text) * 13
    assert _decode_kanji_bits(payload, len(text)).decode("shift_jis") == text


@pytest.mark.parametrize(
    ("level", "most"),
    [("L", 10), ("M", 8), ("Q", 7), ("H", 4)],
)
def test_qr_version_1_capacities(level, most):
    # ISO/IEC 18004:2006 Table 7, Version 1 Kanji capacities.
    qr = qrcode.QRCode(version=1, error_correction=level, mask_pattern=0)
    qr.add_data(QRData("点" * most, mode=MODE_KANJI))
    qr.make(fit=False)

    qr = qrcode.QRCode(version=1, error_correction=level, mask_pattern=0)
    qr.add_data(QRData("点" * (most + 1), mode=MODE_KANJI))
    with pytest.raises(DataOverflowError):
        qr.make(fit=False)


def test_qr_version_40_capacity_and_overflow_limit(monkeypatch):
    # ISO/IEC 18004:2006: Version 40-L holds at most 1817 Kanji characters.
    qr = qrcode.QRCode(error_correction="L", mask_pattern=0)
    qr.add_data(QRData("点" * 1817, mode=MODE_KANJI))
    qr.make()
    assert qr.version == 40

    # Oversized Kanji data is rejected by best_fit() without writing it.
    unreachable = mock.Mock(side_effect=AssertionError("oversized data was written"))
    monkeypatch.setattr(QRData, "write", unreachable)
    qr = qrcode.QRCode(error_correction="L", mask_pattern=0)
    qr.add_data(QRData("点" * 1818, mode=MODE_KANJI))
    with pytest.raises(DataOverflowError, match="too large"):
        qr.make()


def test_qr_mixed_modes_and_make():
    qr = qrcode.QRCode(mask_pattern=0)
    qr.add_data("12345")
    qr.add_data(QRData("東京都", mode=MODE_KANJI))
    qr.add_data("ABC")
    qr.make()
    assert [c.mode for c in qr.data_list] == [
        MODE_NUMBER,
        MODE_KANJI,
        MODE_ALPHA_NUM,
    ]
    assert qr.version == 1

    img = qrcode.make(QRData("点茗", mode=MODE_KANJI), image_factory="text")
    assert "█" in str(img)


@pytest.mark.parametrize(
    ("version", "level", "most"),
    [
        (3, "L", 6),
        (3, "M", 4),
        (4, "L", 9),
        (4, "M", 8),
        (4, "Q", 5),
    ],
)
def test_micro_qr_capacities(version, level, most):
    # ISO/IEC 18004:2006 Table 7, Micro QR Kanji capacities.
    qr = qrcode.MicroQRCode(version=version, error_correction=level, mask_pattern=0)
    qr.add_data(QRData("点" * most, mode=MODE_KANJI))
    qr.make(fit=False)
    assert qr.symbol_name == f"M{version}-{level}"

    qr = qrcode.MicroQRCode(version=version, error_correction=level, mask_pattern=0)
    qr.add_data(QRData("点" * (most + 1), mode=MODE_KANJI))
    with pytest.raises(DataOverflowError):
        qr.make(fit=False)


def test_micro_qr_kanji_write_fit_and_rejection():
    # M1 and M2 do not support Kanji mode.
    for version in (1, 2):
        qr = qrcode.MicroQRCode(version=version)
        qr.add_data(QRData("点", mode=MODE_KANJI))
        with pytest.raises(DataOverflowError):
            qr.make(fit=False)

    # M3 character count indicator is 3 bits (max 7); 8 characters overflows it.
    qr = qrcode.MicroQRCode(version=3)
    qr.add_data(QRData("点" * 8, mode=MODE_KANJI))
    with pytest.raises(DataOverflowError, match="at most 7 characters, and one has 8"):
        qr.make(fit=False)

    # Best fit picks M3-L for up to 6 Kanji and M4-L for 7..9 Kanji.
    qr = qrcode.MicroQRCode()
    qr.add_data(QRData("点茗", mode=MODE_KANJI))
    qr.make()
    assert qr.symbol_name == "M3-L"

    # Verify M3 bitstream: 2-bit mode indicator (11) + 3-bit count (010) + 26 bits.
    buffer = util.BitBuffer()
    micro.write_data_list(buffer, qr.data_list, 3)
    bits = bit_string(buffer)
    assert bits[:5] == "11" + "010"
    assert _decode_kanji_bits(bits[5:], 2).decode("shift_jis") == "点茗"

    qr = qrcode.MicroQRCode()
    qr.add_data(QRData("点" * 7, mode=MODE_KANJI))
    qr.make()
    assert qr.symbol_name == "M4-L"

    img = qrcode.make_micro(QRData("点茗", mode=MODE_KANJI), image_factory="text")
    assert "█" in str(img)
