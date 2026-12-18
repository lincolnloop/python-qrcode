import pytest

from qrcode import util


def test_check_wrong_version():
    with pytest.raises(ValueError):
        util.check_version(0)

    with pytest.raises(ValueError):
        util.check_version(41)


def _modules_with_row(pattern, start, size=21):
    """A light symbol with a single row of dark and light modules in it."""
    modules = [[False] * size for _ in range(size)]
    for i, bit in enumerate(pattern):
        modules[10][start + i] = bit == "1"
    return modules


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
    ],
)
def test_lost_point_level3(pattern, start, expected):
    modules = _modules_with_row(pattern, start)
    assert util._lost_point_level3(modules, len(modules)) == expected


def test_lost_point_level3_columns():
    modules = _modules_with_row("1011101", 8)
    transposed = [list(column) for column in zip(*modules, strict=True)]
    assert util._lost_point_level3(transposed, len(transposed)) == 40
