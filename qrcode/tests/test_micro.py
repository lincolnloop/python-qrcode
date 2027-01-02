import io
from collections import Counter
from unittest import mock

import pytest

import qrcode
from qrcode import micro, util
from qrcode.console_scripts import main
from qrcode.exceptions import DataOverflowError
from qrcode.image.svg import SvgPathImage
from qrcode.image.text import TextImage
from qrcode.util import MODE_8BIT_BYTE, MODE_ALPHA_NUM, MODE_NUMBER, QRData

L = qrcode.ERROR_CORRECT_L
M = qrcode.ERROR_CORRECT_M
Q = qrcode.ERROR_CORRECT_Q
H = qrcode.ERROR_CORRECT_H

# Every symbol, with the capacities of ISO/IEC 18004:2006 Table 7: its data
# bits, then the most digits, alphanumeric characters and bytes it holds.
CAPACITIES = [
    (1, None, 20, 5, 0, 0),
    (2, L, 40, 10, 6, 0),
    (2, M, 32, 8, 5, 0),
    (3, L, 84, 23, 14, 9),
    (3, M, 68, 18, 11, 7),
    (4, L, 128, 35, 21, 15),
    (4, M, 112, 30, 18, 13),
    (4, Q, 80, 21, 13, 9),
]

# ISO/IEC 18004:2006 Figure I.4, the final symbol of Annex I.3.
ANNEX_I3 = """
#######.#.#.#
#.....#.###.#
#.###.#..##.#
#.###.#..####
#.###.#.###..
#.....#.#...#
#######..####
.........##..
##.#....#...#
.##.#.#.#.#.#
###..#######.
...#.#....##.
###.#..##.###
"""

# Symbols which zxing-cpp decodes, and which are the same as segno makes.
M1_12345 = """
#######.#.#
#.....#.##.
#.###.#.#..
#.###.#....
#.###.#.###
#.....#..##
#######.#..
.........##
##..###..##
.#.#...##..
####.....##
"""
M3_M_MICRO_QR = """
#######.#.#.#.#
#.....#..##.###
#.###.#.#..##.#
#.###.#.#...###
#.###.#.##...##
#.....#.#...#.#
#######..#..###
........##.....
#....##.#..#.#.
....#.#.....###
#..#...####....
..#.#.###..#.#.
#.##..#########
.#..#.##......#
###.###..####.#
"""
M3_L_WIKIPEDIA = """
#######.#.#.#.#
#.....#....#.#.
#.###.#.#######
#.###.#.#.#..##
#.###.#....#.##
#.....#.#.#.#.#
#######..#..##.
.........#.#..#
######....#.#.#
...#..##....###
###.##.####.###
.#....#..###.#.
#.#####.###.#.#
.#....#..#.###.
###.##.#.#.####
"""
M4_L_HELLO_WORLD = """
#######.#.#.#.#.#
#.....#.##...#...
#.###.#..#...#...
#.###.#.##..###.#
#.###.#..##.###.#
#.....#.#...##.#.
#######.##.###..#
...........####.#
#..#.###..#.#...#
.###.##.#..##....
##..##.####..#.#.
...#..###...###..
####.#...##.###.#
..##...#...##..#.
##.#.#...##.##...
......#.#..##....
##.#...####.###.#
"""
M4_Q_QR_MICRO = """
#######.#.#.#.#.#
#.....#....#.#.##
#.###.#.####..#.#
#.###.#..##.#.###
#.###.#.#.#...#..
#.....#.####..###
#######.##..#...#
.........#.##.#..
#.###.###....#.##
......#..###.....
#..#.##.###.##...
.#.#...##....##.#
#.#.####..#.##.##
.#...##..##.##.##
##...######..##..
..#..#.##.####.#.
#...#..#.#####.#.
"""


def as_text(modules):
    rows = ["".join("#" if module else "." for module in row) for row in modules]
    return "\n" + "\n".join(rows) + "\n"


def fitted(data, **kwargs):
    qr = qrcode.MicroQRCode(**kwargs)
    qr.add_data(data)
    qr.make()
    return qr


def test_annex_i3_codewords():
    """The worked example of ISO/IEC 18004:2006 Annex I.3, bit for bit."""
    qr = qrcode.MicroQRCode(version=2, error_correction=L)
    qr.add_data("01234567")
    qr.make(fit=False)

    assert [chunk.mode for chunk in qr.data_list] == [MODE_NUMBER]
    buffer = util.BitBuffer()
    micro.write_data_list(buffer, qr.data_list, 2)
    assert len(buffer) == 1 + 4 + 10 + 10 + 7
    assert [f"{codeword:08b}" for codeword in qr.data_cache] == [
        # The data, the terminator and three padding bits.
        "01000000",
        "00011000",
        "10101100",
        "11000011",
        "00000000",
        # The error correction codewords.
        "10000110",
        "00001101",
        "00100010",
        "10101110",
        "00110000",
    ]


def test_annex_i3_symbol():
    qr = qrcode.MicroQRCode(version=2, error_correction=L)
    qr.add_data("01234567")
    assert as_text(qr.get_matrix(border=0)) == ANNEX_I3
    assert qr.symbol_name == "M2-L"
    assert qr.best_mask_pattern() == 1
    assert micro.BCH_format_info(1, 1) == 0b101000010011001


@pytest.mark.parametrize(
    ("data", "error_correction", "name", "expected"),
    [
        ("12345", None, "M1", M1_12345),
        ("MICRO QR", M, "M3-M", M3_M_MICRO_QR),
        ("Wikipedia", L, "M3-L", M3_L_WIKIPEDIA),
        ("Hello, world!", L, "M4-L", M4_L_HELLO_WORLD),
        ("qr micro", Q, "M4-Q", M4_Q_QR_MICRO),
    ],
)
def test_known_symbols(data, error_correction, name, expected):
    qr = fitted(data, error_correction=error_correction)
    assert qr.symbol_name == name
    assert as_text(qr.modules) == expected


def test_format_info_example():
    # ISO/IEC 18004:2006 6.9.2: symbol number 0 with mask pattern 11.
    assert micro.BCH_format_info(0, 3) == 0b100101100011100


def test_format_info_values():
    # Every valid sequence (ISO/IEC 18004:2006 Table C.1, with the Micro QR
    # mask), by mask pattern then symbol number.
    expected = [
        [0x4445, 0x55AE, 0x6793, 0x7678, 0x06DE, 0x1735, 0x2508, 0x34E3],
        [0x4172, 0x5099, 0x62A4, 0x734F, 0x03E9, 0x1202, 0x203F, 0x31D4],
        [0x4E2B, 0x5FC0, 0x6DFD, 0x7C16, 0x0CB0, 0x1D5B, 0x2F66, 0x3E8D],
        [0x4B1C, 0x5AF7, 0x68CA, 0x7921, 0x0987, 0x186C, 0x2A51, 0x3BBA],
    ]
    assert [
        [micro.BCH_format_info(number, mask) for number in range(8)]
        for mask in range(4)
    ] == expected
    # The data is the top five bits, once the mask is taken off.
    assert (micro.BCH_format_info(5, 2) ^ micro.FORMAT_MASK) >> 10 == 0b10110


@pytest.mark.parametrize("mask_pattern", range(4))
@pytest.mark.parametrize(
    ("version", "error_correction", "number"),
    [
        (1, None, 0),
        (2, L, 1),
        (2, M, 2),
        (3, L, 3),
        (3, M, 4),
        (4, L, 5),
        (4, M, 6),
        (4, Q, 7),
        # With no level asked for, the others have L.
        (2, None, 1),
        (3, None, 3),
        (4, None, 5),
    ],
)
def test_format_info_placement(version, error_correction, number, mask_pattern):
    qr = qrcode.MicroQRCode(
        version=version, error_correction=error_correction, mask_pattern=mask_pattern
    )
    qr.add_data("1")
    qr.make(fit=False)
    # Down the column beside the finder pattern from the least significant
    # bit, then back along the row beneath it (Figure 26).
    places = [(row, 8) for row in range(1, 9)] + [(8, col) for col in range(7, 0, -1)]
    bits = sum(qr.modules[row][col] << i for i, (row, col) in enumerate(places))
    assert bits == micro.BCH_format_info(number, mask_pattern)
    assert (bits ^ micro.FORMAT_MASK) >> 10 == (number << 2) | mask_pattern


def test_format_info_test_mode():
    qr = qrcode.MicroQRCode(version=2)
    qr.add_data("1")
    qr.makeImpl(True, 0)
    assert not any(qr.modules[row][8] for row in range(1, 9))
    assert not any(qr.modules[8][1:9])


@pytest.mark.parametrize("version", range(1, 5))
def test_function_patterns(version):
    qr = qrcode.MicroQRCode(version=version)
    qr.add_data("1")
    qr.make(fit=False)
    count = version * 2 + 9
    assert qr.modules_count == count
    assert [len(row) for row in qr.modules] == [count] * count
    assert all(module is not None for row in qr.modules for module in row)

    # One finder pattern, with its separator.
    finder = [
        "#######.",
        "#.....#.",
        "#.###.#.",
        "#.###.#.",
        "#.###.#.",
        "#.....#.",
        "#######.",
        "........",
    ]
    assert as_text(row[:8] for row in qr.modules[:8]) == "\n" + "\n".join(finder) + "\n"
    # Timing patterns along the top and left edges.
    assert qr.modules[0][8:] == [col % 2 == 0 for col in range(8, count)]
    assert [row[0] for row in qr.modules[8:]] == [
        row % 2 == 0 for row in range(8, count)
    ]


def test_function_pattern_hooks():
    qr = qrcode.MicroQRCode(version=3)
    qr.add_data("1")
    qr.make(fit=False)
    before = [row[:] for row in qr.modules]
    # Neither of which a Micro QR Code has.
    qr.setup_position_adjust_pattern()
    qr.setup_type_number(False)
    assert qr.modules == before


@pytest.mark.parametrize(
    ("version", "error_correction", "data_bits", "digits", "alpha_num", "byte"),
    CAPACITIES,
)
def test_capacity(version, error_correction, data_bits, digits, alpha_num, byte):
    assert micro.symbol_for(version, error_correction).data_bits == data_bits
    for most, character in ((digits, "1"), (alpha_num, "A"), (byte, "a")):
        qr = qrcode.MicroQRCode(version=version, error_correction=error_correction)
        if most:
            qr.add_data(character * most)
            qr.make(fit=False)
            assert len(qr.data_cache) == {1: 5, 2: 10, 3: 17, 4: 24}[version]
            qr.clear()
        qr.add_data(character * (most + 1))
        with pytest.raises(DataOverflowError):
            qr.make(fit=False)


@pytest.mark.parametrize(
    ("version", "error_correction", "data_bits", "digits", "alpha_num", "byte"),
    CAPACITIES,
)
def test_best_fit_capacity(
    version, error_correction, data_bits, digits, alpha_num, byte
):
    """The most data of each symbol fits it, and nothing smaller."""
    for most, character in ((digits, "1"), (alpha_num, "A"), (byte, "a")):
        if not most:
            continue
        qr = fitted(character * most, error_correction=error_correction)
        assert qr.version == version
        # One more character needs a larger version, or doesn't fit.
        qr = qrcode.MicroQRCode(error_correction=error_correction)
        qr.add_data(character * (most + 1))
        try:
            assert qr.best_fit() > version
        except DataOverflowError:
            assert version == 4 or error_correction == Q


@pytest.mark.parametrize(
    ("data", "error_correction", "name"),
    [
        ("", None, "M1"),
        ("12345", None, "M1"),
        ("123456", None, "M2-L"),
        ("12345", L, "M2-L"),
        ("12345", "m", "M2-M"),
        ("12345", Q, "M4-Q"),
        ("ABCDEF", None, "M2-L"),
        ("ABCDEF", M, "M3-M"),
        ("abc", None, "M3-L"),
        ("abcdefghi", None, "M3-L"),
        ("abcdefghij", None, "M4-L"),
        ("abcdefghij", M, "M4-M"),
        ("abcdefghi", "Q", "M4-Q"),
    ],
)
def test_best_fit(data, error_correction, name):
    assert fitted(data, error_correction=error_correction).symbol_name == name


def test_best_fit_start():
    qr = qrcode.MicroQRCode()
    qr.add_data("1")
    assert qr.best_fit(start=3) == 3
    assert qr.version == 3
    with pytest.raises(ValueError, match="expected 1 to 4"):
        qr.best_fit(start=5)


def test_fit_grows_from_version():
    qr = qrcode.MicroQRCode(version=1)
    qr.add_data("ABC")
    qr.make()
    assert qr.symbol_name == "M2-L"


@pytest.mark.parametrize(
    ("data", "error_correction", "match"),
    [
        # 36 digits are 3 + 6 + 120 bits, which is one more than there is.
        ("1" * 36, None, r"\(129 bits\) > size available in version M4-L \(128"),
        ("a" * 16, L, r"\(136 bits\) > size available in version M4-L"),
        ("a" * 10, Q, r"\(88 bits\) > size available in version M4-Q \(80 bits\)"),
        ("a" * 40, None, "of at most 31 characters, and one has 40"),
    ],
)
def test_overflow(data, error_correction, match):
    qr = qrcode.MicroQRCode(error_correction=error_correction)
    qr.add_data(data, optimize=False)
    with pytest.raises(DataOverflowError, match=match):
        qr.make()


def test_modes_of_versions():
    for version, data, message in (
        (1, "A", "M1 can't hold this data: it has only numeric data"),
        (1, "a", "M1 can't hold this data: it has only numeric data"),
        (2, "a", "M2 can't hold this data: it has no byte or kanji data"),
    ):
        qr = qrcode.MicroQRCode(version=version)
        qr.add_data(data)
        with pytest.raises(DataOverflowError, match=message):
            qr.make(fit=False)
        qr.make()
        assert qr.version > version


def test_too_much_data_is_not_split():
    qr = qrcode.MicroQRCode()
    qr.add_data("ab12CD" * 100)
    assert len(qr.data_list) == 1
    with pytest.raises(DataOverflowError, match="Data too large for a Micro QR code"):
        qr.make()


def test_invalid_mode():
    class Unknown(QRData):
        def __init__(self):
            self.mode = 16
            self.data = b"1"

    qr = qrcode.MicroQRCode()
    qr.add_data(Unknown())
    with pytest.raises(TypeError, match="Invalid mode"):
        qr.make()


def test_mode_indicators():
    """Indicators one bit shorter than the version, then Table 3's lengths."""

    def bits(version, *chunks):
        buffer = util.BitBuffer()
        micro.write_data_list(buffer, chunks, version)
        digits = "".join(f"{byte:08b}" for byte in buffer.buffer)
        return digits[: len(buffer)]

    one = QRData("1", mode=MODE_NUMBER)
    letter = QRData("A", mode=MODE_ALPHA_NUM)
    byte = QRData("a", mode=MODE_8BIT_BYTE)
    assert bits(1, one) == "001" + "0001"
    assert bits(2, one) == "0" + "0001" + "0001"
    assert bits(2, letter) == "1" + "001" + "001010"
    assert bits(3, one) == "00" + "00001" + "0001"
    assert bits(3, letter) == "01" + "0001" + "001010"
    assert bits(3, byte) == "10" + "0001" + "01100001"
    assert bits(4, one) == "000" + "000001" + "0001"
    assert bits(4, letter) == "001" + "00001" + "001010"
    assert bits(4, byte) == "010" + "00001" + "01100001"
    assert bits(4, one, byte) == bits(4, one) + bits(4, byte)


def test_mixed_modes():
    # ISO/IEC 18004:2006 J.3.2: six digits and eight alphanumeric characters
    # are 77 bits in M3 and 81 in M4.
    data = "123456ABCDEFGH"
    qr = fitted(data)
    assert qr.symbol_name == "M3-L"
    assert [(chunk.mode, chunk.data) for chunk in qr.data_list] == [
        (MODE_NUMBER, b"123456"),
        (MODE_ALPHA_NUM, b"ABCDEFGH"),
    ]
    buffer = util.BitBuffer()
    micro.write_data_list(buffer, qr.data_list, 3)
    assert len(buffer) == 77

    qr = fitted(data, error_correction=M)
    assert qr.symbol_name == "M4-M"
    buffer = util.BitBuffer()
    micro.write_data_list(buffer, qr.data_list, 4)
    assert len(buffer) == 81


def test_split_depends_on_version():
    # ISO/IEC 18004:2006 Table J.2: before bytes, two digits are worth a
    # chunk of their own in M3 and three are in M4.
    for version, data, modes in (
        (3, "1abc", [MODE_8BIT_BYTE]),
        (3, "12abc", [MODE_NUMBER, MODE_8BIT_BYTE]),
        (4, "12abc", [MODE_8BIT_BYTE]),
        (4, "123abc", [MODE_NUMBER, MODE_8BIT_BYTE]),
    ):
        qr = qrcode.MicroQRCode(version=version)
        qr.add_data(data)
        assert [chunk.mode for chunk in qr.data_list] == modes


def test_not_optimized():
    qr = qrcode.MicroQRCode()
    qr.add_data("123456ABCDEFGH", optimize=False)
    qr.make()
    assert [chunk.mode for chunk in qr.data_list] == [MODE_ALPHA_NUM]
    assert qr.symbol_name == "M3-L"


def test_qrdata_kept():
    chunk = QRData("12", mode=MODE_8BIT_BYTE)
    qr = qrcode.MicroQRCode()
    qr.add_data(chunk)
    qr.add_data("34")
    qr.make()
    assert qr.data_list[0] is chunk
    assert [chunk.mode for chunk in qr.data_list] == [MODE_8BIT_BYTE, MODE_NUMBER]
    assert qr.symbol_name == "M3-L"


def test_data_list_changed():
    qr = qrcode.MicroQRCode()
    qr.add_data("abc")
    qr.data_list = [QRData("123")]
    qr.add_data("4")
    qr.make()
    assert [chunk.data for chunk in qr.data_list] == [b"123", b"4"]
    # Two lengths of 3 bits, then 10 and 4 bits of digits, are M1's 20 bits.
    assert qr.symbol_name == "M1"


def test_version_changed_after_data():
    qr = qrcode.MicroQRCode()
    qr.add_data("12abc")
    assert [chunk.mode for chunk in qr.data_list] == [MODE_8BIT_BYTE]
    qr.version = 3
    qr.make(fit=False)
    # Split again for M3, where the digits are worth a chunk of their own.
    assert [chunk.mode for chunk in qr.data_list] == [MODE_NUMBER, MODE_8BIT_BYTE]
    assert qr.symbol_name == "M3-L"
    assert qr.modules_count == 15


def test_clear():
    qr = fitted("abc")
    assert qr.version == 3
    qr.clear()
    assert qr.data_list == []
    qr.add_data("1")
    qr.make()
    assert qr.version == 1


@pytest.mark.parametrize(
    ("version", "data", "expected"),
    [
        # A length of none, the terminator and two bits to fill the codeword,
        # a pad codeword, then the four bit one.
        (1, "", [0b000_000_00, 0xEC, 0b0000_0000]),
        # 001 0001 000, six bits to fill the codeword, then the four bit one.
        (1, "1", [0b001_0001_0, 0b00_000000, 0b0000_0000]),
        # 100 0000000001 0010 000 fills the symbol, the terminator being the
        # last of it.
        (1, "0012", [0b100_00000, 0b00001_001, 0b0_000_0000]),
        # 101 0000000001 0010111 fills the symbol, so there is no terminator.
        (1, "00123", [0b101_00000, 0b00001_001, 0b0111_0000]),
        # 0 1010, 34 bits of digits, then the one bit of the terminator which
        # there is room for.
        (2, "0000000001", [0b0_1010_000, 0, 0, 0, 0b000_0001_0]),
        # Both pad codewords, in turn.
        (2, "1", [0b0_0001_000, 0b1_00000_00, 0xEC, 0x11, 0xEC]),
    ],
)
def test_padding(version, data, expected):
    qr = qrcode.MicroQRCode(version=version)
    qr.add_data(data)
    qr.make(fit=False)
    count = len(expected)
    assert qr.data_cache[:count] == expected
    assert len(qr.data_cache) == {1: 5, 2: 10}[version]


def test_four_bit_final_codeword():
    """M3-L's 84 bits of data are ten codewords and one of four bits."""
    qr = qrcode.MicroQRCode(version=3, error_correction=L)
    qr.add_data("1")
    qr.make(fit=False)
    # 00 00001 0001, the terminator, six bits to fill the codeword, seven pad
    # codewords and the four bit one.
    assert qr.data_cache[:11] == [
        0b00_00001_0,
        0b001_00000,
        0b00_000000,
        *[0xEC, 0x11] * 3,
        0xEC,
        0b0000_0000,
    ]
    assert len(qr.data_cache) == 17

    # A final codeword's low four bits aren't placed: the first of the error
    # correction codewords follows its high four.
    mask_pattern = qr.best_mask_pattern()
    qr.makeImpl(False, mask_pattern)
    expected = [row[:] for row in qr.modules]
    qr._setup_blank()
    qr.setup_type_info(False, mask_pattern)
    qr.map_data([*qr.data_cache[:10], 0x0F, *qr.data_cache[11:]], mask_pattern)
    assert qr.modules == expected


def test_terminator_cut_short():
    # 14 alphanumeric characters are 83 of M3-L's 84 bits, so the terminator
    # is one bit, in the four bit codeword after the last three of the data.
    qr = qrcode.MicroQRCode(version=3, error_correction=L)
    qr.add_data("A" * 14)
    qr.make(fit=False)
    buffer = util.BitBuffer()
    micro.write_data_list(buffer, qr.data_list, 3)
    assert len(buffer) == 83
    assert f"{10 * 45 + 10:011b}".endswith("100")
    assert qr.data_cache[10] == 0b1000_0000


def test_map_data_short():
    qr = qrcode.MicroQRCode(version=1, mask_pattern=0)
    qr.add_data("1")
    qr.make(fit=False)
    qr._setup_blank()
    qr.setup_type_info(False, 0)
    qr.map_data([], 0)
    # Only the mask, on the rows which are even.
    assert qr.modules[10][1:] == [True] * 10
    assert qr.modules[9][1:] == [False] * 10


def test_data_placement():
    """Up the two columns at the right first, then down the next two."""
    qr = qrcode.MicroQRCode(version=1, mask_pattern=0)
    qr.add_data("1")
    qr.make(fit=False)

    def placed(data):
        qr._setup_blank()
        qr.setup_type_info(False, 0)
        qr.map_data(data, 0)
        return [row[:] for row in qr.modules]

    # Beside the format information and the finder pattern there are only two
    # rows, which the last four pairs of columns have.
    expected = [(row, col) for row in range(10, 0, -1) for col in (10, 9)]
    expected += [(9, 8), (9, 7), (10, 8), (10, 7)]
    expected += [(10, 6), (10, 5), (9, 6), (9, 5)]
    expected += [(9, 4), (9, 3), (10, 4), (10, 3)]
    expected += [(10, 2), (10, 1), (9, 2), (9, 1)]
    assert len(expected) == len(set(expected)) == 36

    empty = placed([0] * 5)
    for index, place in enumerate(expected):
        # The low four bits of the third codeword aren't placed.
        bit = index if index < 20 else index + 4
        modules = placed(list((1 << (39 - bit)).to_bytes(5, "big")))
        changed = [
            (row, col)
            for row in range(11)
            for col in range(11)
            if modules[row][col] != empty[row][col]
        ]
        assert changed == [place]


def test_mask_score():
    # ISO/IEC 18004:2006 Figure 24: 8 dark at the right and 6 at the bottom.
    modules = [[False] * 13 for _ in range(13)]
    for row in range(1, 9):
        modules[row][12] = True
    for col in range(1, 7):
        modules[12][col] = True
    assert micro.mask_score(modules) == 6 * 16 + 8
    # The end of each timing pattern isn't counted.
    modules[0][12] = modules[12][0] = True
    assert micro.mask_score(modules) == 104
    # The other way around, which shares the corner.
    modules = [list(row) for row in zip(*modules, strict=True)]
    assert micro.mask_score(modules) == 104
    modules[12][12] = True
    assert micro.mask_score(modules) == 7 * 16 + 9


@pytest.mark.parametrize("data", ["01234567", "1", "ABC-123", "abc", "Hello, world!"])
def test_best_mask_pattern(data):
    qr = qrcode.MicroQRCode()
    qr.add_data(data)
    scores = []
    for mask_pattern in range(4):
        qr.makeImpl(False, mask_pattern)
        scores.append(micro.mask_score(qr.modules))
    # The highest score, and the first of those which share it.
    assert qr.best_mask_pattern() == scores.index(max(scores))
    qr.make()
    assert micro.mask_score(qr.modules) == max(scores)


def test_mask_patterns():
    """The four patterns are the QR Code ones of Table 10."""
    qr = qrcode.MicroQRCode(version=4)
    qr.add_data("1")
    qr.make(fit=False)
    conditions = [
        lambda i, j: i % 2 == 0,
        lambda i, j: (i // 2 + j // 3) % 2 == 0,
        lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0,
        lambda i, j: ((i + j) % 2 + (i * j) % 3) % 2 == 0,
    ]
    for mask_pattern, condition in enumerate(conditions):
        qr._setup_blank()
        qr.setup_type_info(False, mask_pattern)
        unset = [
            (row, col)
            for row in range(17)
            for col in range(17)
            if qr.modules[row][col] is None
        ]
        assert len(unset) == 192
        # No data at all leaves just the mask.
        qr.map_data([], mask_pattern)
        assert all(qr.modules[row][col] == condition(row, col) for row, col in unset)


def test_mask_pattern_given():
    qr = qrcode.MicroQRCode(mask_pattern=3)
    qr.add_data("01234567")
    qr.make()
    places = [(row, 8) for row in range(1, 9)] + [(8, col) for col in range(7, 0, -1)]
    bits = sum(qr.modules[row][col] << i for i, (row, col) in enumerate(places))
    assert bits == micro.BCH_format_info(1, 3)
    assert as_text(qr.modules) != ANNEX_I3


def test_invalid_mask_pattern():
    with pytest.raises(ValueError, match="expected 0 to 3"):
        qrcode.MicroQRCode(mask_pattern=4)
    with pytest.raises(ValueError, match="expected 0 to 3"):
        qrcode.MicroQRCode(mask_pattern=-1)
    with pytest.raises(TypeError, match="expected int"):
        qrcode.MicroQRCode(mask_pattern="1")
    qr = qrcode.MicroQRCode()
    qr.add_data("1")
    with pytest.raises(ValueError, match="expected 0 to 3"):
        qr.makeImpl(False, 7)


@pytest.mark.parametrize("version", [0, 5, 40])
def test_invalid_version(version):
    with pytest.raises(ValueError, match="expected 1 to 4"):
        qrcode.MicroQRCode(version=version)


@pytest.mark.parametrize("error_correction", [H, "H", "x", True, 1.0, 7])
def test_invalid_error_correction(error_correction):
    with pytest.raises(ValueError, match="there is no level H"):
        qrcode.MicroQRCode(error_correction=error_correction)


@pytest.mark.parametrize(
    ("version", "error_correction", "match"),
    [
        (1, L, "M1 only detects errors"),
        (1, M, "M1 only detects errors"),
        (2, Q, "M2 has no error correction level Q"),
        (3, Q, "M3 has no error correction level Q"),
    ],
)
def test_level_not_of_version(version, error_correction, match):
    qr = qrcode.MicroQRCode(version=version, error_correction=error_correction)
    qr.add_data("1")
    with pytest.raises(ValueError, match=match):
        qr.make(fit=False)
    with pytest.raises(ValueError, match=match):
        _ = qr.symbol_name
    # Fitting moves on to a version which has the level.
    qr.make()
    assert qr.version == (4 if error_correction == Q else 2)


def test_symbol_for():
    assert micro.symbol_for(1, None) == micro.Symbol(0, 20, 2)
    assert micro.symbol_for(4, None) == micro.symbol_for(4, L)
    assert micro.symbol_for(4, Q) == micro.Symbol(7, 80, 14)
    with pytest.raises(ValueError, match="expected 1 to 4"):
        micro.symbol_for(5, L)
    # Every symbol's codewords fill its data modules (Table 1).
    data_modules = {1: 36, 2: 80, 3: 132, 4: 192}
    for (version, _level), symbol in micro.SYMBOLS.items():
        assert symbol.data_bits + symbol.ec_count * 8 == data_modules[version]


def test_properties():
    qr = qrcode.MicroQRCode()
    assert qr.border == 2
    assert qr.error_correction is None
    assert qr.mask_pattern is None
    qr.add_data("123456")
    assert qr.version == 2
    assert len(qr.get_matrix()) == 13 + 4
    assert len(qr.get_matrix(border=0)) == 13

    # Changing the level fits the data again, and makes it again.
    qr.error_correction = "q"
    assert qr.error_correction == Q
    assert qr.data_cache is None
    assert qr.version == 4
    assert qr.symbol_name == "M4-Q"
    qr.make()
    qr.error_correction = Q
    assert qr.data_cache is not None
    qr.mask_pattern = 2
    assert qr.data_cache is None
    qr.make()
    qr.mask_pattern = 2
    assert qr.data_cache is not None

    qr.version = None
    qr.error_correction = None
    assert qr.symbol_name == "M2-L"
    qr.version = "3"
    assert qr.version == 3


def test_qrcode_unchanged():
    """A QRCode of the same data is still the full symbol."""
    qr = qrcode.QRCode(border=0)
    qr.add_data("01234567")
    assert len(qr.get_matrix()) == 21
    assert isinstance(qrcode.MicroQRCode(), qrcode.QRCode)


def test_make_image():
    qr = qrcode.MicroQRCode(box_size=3)
    qr.add_data("12345")
    img = qr.make_image()
    assert img.width == 11
    assert img.pixel_size == (11 + 2 * 2) * 3
    stream = io.BytesIO()
    img.save(stream)
    assert stream.getvalue().startswith(b"\x89PNG")


def test_one_eye():
    """
    The image has the one finder pattern as an eye, where a QR Code has three.
    """
    qr = qrcode.MicroQRCode(version=4)
    qr.add_data("12345")
    img = qr.make_image()
    assert img.eye_positions == ((0, 0),)
    eye = {(row, col) for row in range(17) for col in range(17) if img.is_eye(row, col)}
    assert eye == {(row, col) for row in range(7) for col in range(7)}

    img = qrcode.make("12345")
    assert img.eye_positions == ((0, 0), (0, 14), (14, 0))
    assert img.is_eye(6, 14)
    assert img.is_eye(20, 6)
    assert not img.is_eye(14, 14)
    assert not img.is_eye(7, 0)


def test_body_shape_in_every_corner():
    """
    The modules in the corners which a QR Code has finder patterns in are data
    here, so they take the shape of the body.
    """
    qr = qrcode.MicroQRCode(version=4, border=0, image_factory="png")
    qr.add_data("12345")
    rows = list(qr.make_image(body="circle", antialias=False)._coverage())
    assert qr.modules[0][16]
    assert qr.modules[16][0]
    for row, modules in enumerate(qr.modules):
        for col, dark in enumerate(modules):
            # A circle leaves the corner of its module light.
            square = dark and row < 7 and col < 7
            assert rows[row * 10][col * 10] == square, (row, col)


def test_body_shape_pil():
    pytest.importorskip("PIL.Image")
    qr = qrcode.MicroQRCode(version=4, border=0, image_factory="pil")
    qr.add_data("12345")
    pixels = qr.make_image(body="circle").get_image().convert("L")
    for row, modules in enumerate(qr.modules):
        for col, dark in enumerate(modules):
            square = bool(dark and row < 7 and col < 7)
            assert (pixels.getpixel((col * 10, row * 10)) < 128) == square, (row, col)


def test_body_shape_svg():
    qr = qrcode.MicroQRCode(version=4, image_factory="svg")
    qr.add_data("12345")
    img = qr.make_image(body="circle")
    tags = Counter(str(element.tag).rpartition("}")[2] for element in img.get_image())
    # The 33 dark modules of the one finder pattern stay square.
    dark = sum(map(sum, qr.modules))
    assert tags == {"circle": dark - 33, "rect": 33}


@pytest.mark.parametrize("factory", ["pil", "svg", "svg-path"])
def test_eye_center(factory):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = qrcode.MicroQRCode(image_factory=factory)
    qr.add_data("12345")
    with mock.patch.object(qr.image_factory, "draw_eye") as draw_eye:
        qr.make_image(eye_center="circle")
    # Once, at the top left of the symbol inside its border.
    draw_eye.assert_called_once()
    assert draw_eye.call_args.args[:2] == (20, 20)


def test_eye_center_png():
    qr = qrcode.MicroQRCode(box_size=4, border=0, image_factory="png")
    qr.add_data("12345")
    plain = list(qr.make_image(antialias=False)._coverage())
    styled = list(qr.make_image(eye_center="circle", antialias=False)._coverage())
    # Only the finder pattern differs: nothing beside it or below it.
    edge = 7 * 4
    assert styled[edge:] == plain[edge:]
    assert [row[edge:] for row in styled] == [row[edge:] for row in plain]
    assert styled != plain


@pytest.mark.parametrize("option", ["eye", "eye_drawer"])
def test_eye_frame_rejected(option):
    qr = qrcode.MicroQRCode(image_factory="png")
    qr.add_data("12345")
    with pytest.raises(ValueError, match=f"styled eye frame \\({option}\\)"):
        qr.make_image(**{option: "rounded"})
    # A square frame is the one it has.
    plain = qr.make_image().to_bytes()
    assert qr.make_image(eye="square").to_bytes() == plain


def test_embedded_image_warning():
    """
    Not the advice to use level H, which a Micro QR Code doesn't have.
    """
    logo = qrcode.make("logo", image_factory="png", box_size=1).to_bytes()
    qr = qrcode.MicroQRCode(error_correction=Q, image_factory="png")
    qr.add_data("12345")
    with pytest.warns(UserWarning, match="Micro QR Code unreadable") as warned:
        qr.make_image(embedded_image=logo)
    assert len(warned) == 1


def test_make_svg():
    qr = qrcode.MicroQRCode(image_factory=SvgPathImage)
    qr.add_data("12345")
    svg = qr.make_image().to_bytes()
    assert b'viewBox="0 0 150 150"' in svg


def test_get_ascii():
    qr = qrcode.MicroQRCode(border=0)
    qr.add_data("12345")
    text = qr.get_ascii()
    assert len(text.splitlines()) == 6
    assert text.splitlines()[0] == "█▀▀▀▀▀█\xa0█▄▀"


def test_make_shortcut():
    img = micro.make("12345", image_factory=TextImage, border=1)
    assert img.width == 11
    assert img.border == 1
    img = micro.make("abc", error_correction="M", mask_pattern=0, optimize=False)
    assert img.width == 15
    assert img.border == 2
    with pytest.raises(TypeError, match="data must not be None"):
        micro.make(None)
    assert qrcode.make_micro is micro.make
    assert "make_micro" in qrcode.__all__


@mock.patch("os.isatty", return_value=True)
def test_script(mock_isatty, capfd):
    main(["--micro", "12345"])
    qr = qrcode.MicroQRCode()
    qr.add_data("12345")
    assert capfd.readouterr().out == qr.get_ascii(tty=True)


@mock.patch("os.isatty", return_value=True)
def test_script_options(mock_isatty, capfd):
    main(["--micro", "--error-correction=Q", "--border=0", "--mask-pattern=1", "1"])
    qr = qrcode.MicroQRCode(error_correction=Q, border=0, mask_pattern=1)
    qr.add_data("1")
    assert qr.symbol_name == "M4-Q"
    assert capfd.readouterr().out == qr.get_ascii(tty=True)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--error-correction=H", "1"], "has no error correction level H"),
        (["--mask-pattern=5", "1"], "which has mask patterns 0 to 3"),
        (["a" * 16], "Data too large for a Micro QR code"),
    ],
)
def test_script_errors(args, message, capsys):
    with pytest.raises(SystemExit):
        main(["--micro", *args])
    assert message in capsys.readouterr().err


def test_best_mask_pattern_first_of_equal_scores():
    qr = qrcode.MicroQRCode(version=4)
    qr.add_data("1")
    scores = iter([3, 9, 9, 1])
    with mock.patch.object(micro, "mask_score", side_effect=lambda _: next(scores)):
        assert qr.best_mask_pattern() == 1


@pytest.mark.parametrize("mask_pattern", [None, 0])
def test_best_mask_pattern_preserves_matrix(mask_pattern):
    """Trying each mask leaves the matrix of the mask the code uses (#455)."""
    qr = qrcode.MicroQRCode(mask_pattern=mask_pattern)
    qr.add_data("01234567")
    best = qr.best_mask_pattern()
    assert best != len(micro.MASK_PATTERNS) - 1

    expected = qrcode.MicroQRCode(
        mask_pattern=best if mask_pattern is None else mask_pattern
    )
    expected.add_data("01234567")
    assert qr.get_matrix() == expected.get_matrix()


def test_short_digit_run_can_save_bits_with_micro_headers():
    qr = qrcode.MicroQRCode(version=2)
    qr.add_data(b"A123")
    assert [(c.mode, c.data) for c in qr.data_list] == [
        (MODE_ALPHA_NUM, b"A"),
        (MODE_NUMBER, b"123"),
    ]


def test_digits_are_not_split():
    qr = qrcode.MicroQRCode()
    with mock.patch.object(util, "_optimal_chunks", side_effect=AssertionError):
        qr.add_data("1" * 35)
        qr.make()
    assert [(chunk.mode, len(chunk)) for chunk in qr.data_list] == [(MODE_NUMBER, 35)]
    assert qr.symbol_name == "M4-L"


def test_split_is_kept():
    """
    The split for a version is made once: best_fit() and then makeImpl()
    use it, until the data changes.
    """
    qr = qrcode.MicroQRCode()
    with mock.patch.object(util, "_optimal_chunks", wraps=util._optimal_chunks) as dp:
        qr.add_data("HELLO World")
        assert dp.call_count == 1
        qr.make()
        version = qr.version
        splits = dp.call_count
        assert qr.best_fit() == version
        qr.make()
        assert dp.call_count == splits
        qr.add_data("more")
        # Both of the items again, for M4 only.
        assert list(qr._splits) == [(3, 6, 5, 5, 4)]
        assert dp.call_count == splits + 2
        qr.clear()
        assert qr._splits == {}


def test_too_much_data_is_not_split_for_each_version():
    """
    Versions which can't hold the fewest bits that the data takes are skipped,
    so the data is split for M4 (by add_data()) and for the version which
    says why it doesn't fit, and for no other.
    """
    qr = qrcode.MicroQRCode()
    with mock.patch.object(util, "_optimal_chunks", wraps=util._optimal_chunks) as dp:
        qr.add_data("Hello world 123 abc DEF 456")
        assert dp.call_count == 1
        with pytest.raises(DataOverflowError, match=r"Data size \(\d+ bits\) > .*M4-L"):
            qr.best_fit()
        # M4 has been split for already.
        assert dp.call_count == 1
