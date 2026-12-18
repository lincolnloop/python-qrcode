import itertools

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


def _brute_force_bits(data, version):
    """The fewest bits for the data, trying every mode for every byte."""
    modes = (util.MODE_NUMBER, util.MODE_ALPHA_NUM, util.MODE_8BIT_BYTE)
    best = None
    for choice in itertools.product(modes, repeat=len(data)):
        buffer = util.BitBuffer()
        try:
            for mode, chunk in itertools.groupby(
                zip(choice, data, strict=True), lambda c: c[0]
            ):
                qr_data = util.QRData(bytes(byte for _, byte in chunk), mode=mode)
                buffer.put(mode, 4)
                buffer.put(len(qr_data), util.length_in_bits(mode, version))
                qr_data.write(buffer)
        except ValueError:
            continue
        if best is None or len(buffer) < best:
            best = len(buffer)
    return best


@pytest.mark.parametrize("version", [1, 10, 27])
@pytest.mark.parametrize(
    "data", [b"", b"a", b"1a2", b"A1234a", b"12AB3!", b"0000A", b"ab12345"]
)
def test_optimal_data_chunks_is_optimal(data, version):
    buffer = util.BitBuffer()
    chunks = list(util.optimal_data_chunks(data, version=version))
    for chunk in chunks:
        buffer.put(chunk.mode, 4)
        buffer.put(len(chunk), util.length_in_bits(chunk.mode, version))
        chunk.write(buffer)
    assert b"".join(chunk.data for chunk in chunks) == data
    assert len(buffer) == (_brute_force_bits(data, version) or 0)


def test_optimal_data_chunks_depends_on_version():
    data = b"abcde123456fghij"
    modes = [c.mode for c in util.optimal_data_chunks(data, version=9)]
    assert modes == [util.MODE_8BIT_BYTE, util.MODE_NUMBER, util.MODE_8BIT_BYTE]
    modes = [c.mode for c in util.optimal_data_chunks(data, version=10)]
    assert modes == [util.MODE_8BIT_BYTE]
