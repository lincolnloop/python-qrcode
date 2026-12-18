import pytest

import qrcode
from qrcode import base, util


def test_check_wrong_version():
    with pytest.raises(ValueError):
        util.check_version(0)

    with pytest.raises(ValueError):
        util.check_version(41)


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        (1, [1068, 1130, 1070, 1028, 1055, 1104, 1151, 1067]),
        (7, [1930, 2183, 2120, 2055, 2160, 2151, 2179, 2374]),
    ],
)
def test_lost_point(version, expected):
    lost_points = []
    for mask_pattern in range(8):
        qr = qrcode.QRCode(version=version, mask_pattern=mask_pattern)
        qr.add_data("lost point")
        qr.make(fit=False)
        lost_points.append(util.lost_point(qr.modules))

    assert lost_points == expected


def test_lost_point_runs():
    assert util._lost_point_level1(0b1111) == 0
    assert util._lost_point_level1(0b11111) == 3
    assert util._lost_point_level1(0b1111111) == 5
    assert util._lost_point_level1(0b11111_0_111111) == 3 + 4


def test_lost_point_blocks():
    stride = 5
    two_by_two = 0b0011 | 0b0011 << stride
    two_by_three = 0b0111 | 0b0111 << stride

    assert util._lost_point_level2(0b0011, stride) == 0
    assert util._lost_point_level2(two_by_two, stride) == 3
    assert util._lost_point_level2(two_by_three, stride) == 6


def _modules_with_row(pattern, start, size=21):
    """A light symbol with a single row of dark and light modules in it."""
    modules = [[False] * size for _ in range(size)]
    for i, bit in enumerate(pattern):
        modules[10][start + i] = bit == "1"
    return modules


def _lost_point_level3(modules):
    """The rule 3 penalty of the rows and of the columns."""
    return sum(
        util._lost_point_level3(util._dark_bits(lines))
        for lines in (modules, zip(*modules, strict=True))
    )


@pytest.mark.parametrize(
    ("pattern", "start", "expected"),
    [
        # Light on both sides is still one pattern, not two (ISO 18004 Table 11).
        ("1011101", 8, 40),
        # Light on one side only.
        ("00001011101", 5, 40),
        ("10111010000", 5, 40),
        # The area beyond the edge of the symbol counts as light.
        ("1011101" + "1", 0, 40),
        ("1" + "1011101", 13, 40),
        # Dark within four modules on both sides.
        ("1" + "1011101" + "1", 6, 0),
        ("0001" + "1011101" + "1000", 5, 0),
        # Patterns which share modules each count, here the first and the last.
        ("101110111011101", 3, 80),
    ],
)
def test_lost_point_level3(pattern, start, expected):
    modules = _modules_with_row(pattern, start)
    assert _lost_point_level3(modules) == expected


def test_lost_point_level3_columns():
    modules = _modules_with_row("1011101", 8)
    transposed = [list(column) for column in zip(*modules, strict=True)]
    assert _lost_point_level3(transposed) == 40
    # Only the columns have it.
    assert util._lost_point_level3(util._dark_bits(transposed)) == 0


def test_bit_buffer_put():
    lengths = [0, 1, 3, 4, 8, 9, 13, 16, 40]
    for start in range(len(lengths)):
        buffer = util.BitBuffer()
        expected = util.BitBuffer()
        for length in lengths[start:] + lengths[:start]:
            num = 0xA5C3_0F96_E1 >> start
            buffer.put(num, length)
            for i in range(length):
                expected.put_bit(((num >> (length - i - 1)) & 1) == 1)

        assert buffer.buffer == expected.buffer
        assert len(buffer) == len(expected)


# 7 is in the generator polynomial lookup table, 3 is not.
@pytest.mark.parametrize("ec_count", [7, 3])
def test_rs_remainder(ec_count):
    generator = base.Polynomial([1], 0)
    for i in range(ec_count):
        generator = generator * base.Polynomial([1, base.gexp(i)], 0)
    for size in range(1, 60):
        # Some zeros, including leading ones, among the data.
        data = [(i * size * 37) % 256 * (i % 3 > 0) for i in range(size)]
        remainder = base.Polynomial(data, ec_count) % generator
        expected = [0] * (ec_count - len(remainder)) + list(remainder)

        assert util._rs_remainder(data, ec_count) == expected[-ec_count:]
