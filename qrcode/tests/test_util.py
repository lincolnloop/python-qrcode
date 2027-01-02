import itertools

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


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("1111", 0),
        ("11111", 3),
        ("1111111", 5),
        ("111110111111", 7),
        ("111110000011111", 9),
        ("0000001111111", 9),
    ],
)
def test_lost_point_runs(line, expected):
    dark = int(line, 2)
    light = dark ^ ((1 << len(line)) - 1)
    assert util._lost_point_level1(dark, light, 1) == expected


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
        # A partial group at the bottom edge still contains a dark module.
        ("1" + "1011101" + "1", 12, 0),
        # Patterns which share modules each count, here the first and the last.
        ("101110111011101", 3, 80),
    ],
)
def test_lost_point_level3(pattern, start, expected):
    modules = _modules_with_row(pattern, start)
    rows = util._dark_bits(modules)
    stride = len(modules) + util._GAP
    assert util._lost_point_level3(rows, 1) == expected
    assert util._lost_point_level3(rows, stride) == 0
    transposed = util._dark_bits(zip(*modules, strict=True))
    assert util._lost_point_level3(transposed, 1) == 0
    assert util._lost_point_level3(transposed, stride) == expected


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
    "data",
    [b"", b"a", b"7", b"1a2", b"A1234a", b"12AB3!", b"0000A", b"ab12345", b"12345678"],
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


@pytest.mark.parametrize("version", [1, 10, 27])
def test_optimal_data_chunks_of_digits(version):
    data = b"12345678901234567890123456789"
    for length in range(1, len(data)):
        chunks = util.optimal_data_chunks(data[:length], version=version)
        assert [(chunk.mode, chunk.data) for chunk in chunks] == [
            (util.MODE_NUMBER, data[:length])
        ]


@pytest.mark.parametrize(
    ("data", "expected"),
    [(b"", 0), (b"123", 10), (b"1234", 14), (b"AB", 11), (b"ab", 16), (b"1Aa", 17)],
)
def test_fewest_data_bits(data, expected):
    assert util.fewest_data_bits(data) == expected


@pytest.mark.parametrize("version", [1, 10, 27])
@pytest.mark.parametrize(
    "data",
    [
        b"x12y34z",
        b"123x",
        b"x123",
        b"x12345z",
        b"x123456z",
        b"x12345678z",
        b"xABCDEFGHIJKz",
        b"123xABC123y4567",
        b"x1234y1234z",
        bytes(range(256)),
    ],
)
def test_byte_shortcut_preserves_split(data, version, monkeypatch):
    def split():
        return [
            (c.mode, c.data) for c in util.optimal_data_chunks(data, version=version)
        ]

    actual = split()
    monkeypatch.setattr(util, "_byte_only", lambda *_: False)
    assert actual == split()


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        # At equal cost prefer a numeric final mode, but keep extending a
        # byte segment when starting a new one would cost the same.
        (b"x123", [(util.MODE_8BIT_BYTE, b"x"), (util.MODE_NUMBER, b"123")]),
        (b"123x", [(util.MODE_8BIT_BYTE, b"123x")]),
        (b"A123456", [(util.MODE_ALPHA_NUM, b"A123456")]),
        (b"A1234567", [(util.MODE_ALPHA_NUM, b"A"), (util.MODE_NUMBER, b"1234567")]),
        (
            b"1234567ab12345ABC",
            [
                (util.MODE_NUMBER, b"1234567"),
                (util.MODE_8BIT_BYTE, b"ab"),
                (util.MODE_ALPHA_NUM, b"12345ABC"),
            ],
        ),
    ],
)
def test_split_boundaries_and_ties(data, expected):
    assert [(c.mode, c.data) for c in util.optimal_data_chunks(data)] == expected


def test_optimal_data_chunks_depends_on_version():
    data = b"abcde123456fghij"
    modes = [c.mode for c in util.optimal_data_chunks(data, version=9)]
    assert modes == [util.MODE_8BIT_BYTE, util.MODE_NUMBER, util.MODE_8BIT_BYTE]
    modes = [c.mode for c in util.optimal_data_chunks(data, version=10)]
    assert modes == [util.MODE_8BIT_BYTE]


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


@pytest.mark.parametrize("words", [0, 1, 2, 3, 2281])
@pytest.mark.parametrize("tail", [0, 4])
def test_padding_writes_whole_pairs_and_partial_final_word(words, tail):
    buffer = util.BitBuffer()
    buffer.put(0b101, 3)
    limit = 8 + 8 * words + tail
    util._pad_buffer(buffer, limit, 4)

    expected = [0b10100000] + [0xEC if i % 2 == 0 else 0x11 for i in range(words)]
    if tail:
        expected.append(0)
    assert buffer.buffer == expected
    assert len(buffer) == limit


@pytest.mark.parametrize("ec_count", [3, 7, 30])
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


@pytest.mark.parametrize("ec_count", [2, 7, 18, 30])
def test_rs_single_byte_products(ec_count):
    # A single byte exercises that exact factor in the first division step.
    generator = base.Polynomial([1], 0)
    for i in range(ec_count):
        generator = generator * base.Polynomial([1, base.gexp(i)], 0)
    for factor in range(256):
        expected = [
            base.gexp(base.glog(factor) + base.glog(c)) if factor and c else 0
            for c in generator.num[1:]
        ]
        assert util._rs_remainder([factor], ec_count) == expected


@pytest.mark.parametrize("version", [1, 9, 10, 26, 27, 40])
def test_write_data_list(version):
    data_list = [
        util.QRData(b"12345", mode=util.MODE_NUMBER),
        util.QRData(b"HELLO", mode=util.MODE_ALPHA_NUM),
        util.QRData(b"hello", mode=util.MODE_8BIT_BYTE),
    ]
    expected = util.BitBuffer()
    for data in data_list:
        expected.put(data.mode, 4)
        expected.put(len(data), util.length_in_bits(data.mode, version))
        data.write(expected)

    buffer = util.BitBuffer()
    util.write_data_list(buffer, data_list, version)

    assert (buffer.buffer, len(buffer)) == (expected.buffer, len(expected))


@pytest.mark.parametrize("kind", [bytearray, memoryview])
@pytest.mark.parametrize("optimize", [True, False])
def test_bytes_like_data(kind, optimize):
    """Bytes-like data is encoded as its bytes, not as its repr."""
    data = b"ABC123\x00\xff" * 3
    expected = qrcode.QRCode()
    expected.add_data(data, optimize=optimize)
    qr = qrcode.QRCode()
    qr.add_data(kind(data), optimize=optimize)
    assert b"".join(chunk.data for chunk in qr.data_list) == data
    assert qr.get_matrix() == expected.get_matrix()


@pytest.mark.parametrize("kind", [bytearray, memoryview])
def test_bytes_like_kanji_data(kind):
    data = "漢字".encode("shift_jis")
    assert util.QRData(kind(data), mode=util.MODE_KANJI).data == data


def test_create_data_rejects_an_invalid_mode():
    data = util.QRData("abc")
    data.mode = 3

    with pytest.raises(TypeError, match=r"Invalid mode \(3\)"):
        util.create_data(1, 0, [data])


@pytest.mark.parametrize(
    ("data", "mode"),
    [
        (b"ABC $%*+-./:", util.MODE_ALPHA_NUM),
        (b"123456AB123456CD123456", util.MODE_ALPHA_NUM),
        (b"abc\x00\xff", util.MODE_8BIT_BYTE),
    ],
)
def test_single_mode_skips_mode_search(monkeypatch, data, mode):
    monkeypatch.setattr(util, "_split_modes", lambda *_: pytest.fail("mode search"))
    chunks = list(util.optimal_data_chunks(data))
    assert [(chunk.mode, chunk.data) for chunk in chunks] == [(mode, data)]
