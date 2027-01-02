import math
import re
from functools import cache, lru_cache
from itertools import zip_longest

from qrcode import base, exceptions
from qrcode.base import RSBlock

# QR encoding modes.
MODE_NUMBER = 1 << 0
MODE_ALPHA_NUM = 1 << 1
MODE_8BIT_BYTE = 1 << 2
MODE_KANJI = 1 << 3

# Encoding mode sizes.
MODE_SIZE_SMALL = {
    MODE_NUMBER: 10,
    MODE_ALPHA_NUM: 9,
    MODE_8BIT_BYTE: 8,
    MODE_KANJI: 8,
}
MODE_SIZE_MEDIUM = {
    MODE_NUMBER: 12,
    MODE_ALPHA_NUM: 11,
    MODE_8BIT_BYTE: 16,
    MODE_KANJI: 10,
}
MODE_SIZE_LARGE = {
    MODE_NUMBER: 14,
    MODE_ALPHA_NUM: 13,
    MODE_8BIT_BYTE: 16,
    MODE_KANJI: 12,
}

ALPHA_NUM = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ $%*+-./:"
RE_ALPHA_NUM = re.compile(b"^[" + re.escape(ALPHA_NUM) + rb"]*\Z")

# The number of bits for numeric delimited data lengths.
NUMBER_LENGTH = {3: 10, 2: 7, 1: 4}

PATTERN_POSITION_TABLE = [
    [],
    [6, 18],
    [6, 22],
    [6, 26],
    [6, 30],
    [6, 34],
    [6, 22, 38],
    [6, 24, 42],
    [6, 26, 46],
    [6, 28, 50],
    [6, 30, 54],
    [6, 32, 58],
    [6, 34, 62],
    [6, 26, 46, 66],
    [6, 26, 48, 70],
    [6, 26, 50, 74],
    [6, 30, 54, 78],
    [6, 30, 56, 82],
    [6, 30, 58, 86],
    [6, 34, 62, 90],
    [6, 28, 50, 72, 94],
    [6, 26, 50, 74, 98],
    [6, 30, 54, 78, 102],
    [6, 28, 54, 80, 106],
    [6, 32, 58, 84, 110],
    [6, 30, 58, 86, 114],
    [6, 34, 62, 90, 118],
    [6, 26, 50, 74, 98, 122],
    [6, 30, 54, 78, 102, 126],
    [6, 26, 52, 78, 104, 130],
    [6, 30, 56, 82, 108, 134],
    [6, 34, 60, 86, 112, 138],
    [6, 30, 58, 86, 114, 142],
    [6, 34, 62, 90, 118, 146],
    [6, 30, 54, 78, 102, 126, 150],
    [6, 24, 50, 76, 102, 128, 154],
    [6, 28, 54, 80, 106, 132, 158],
    [6, 32, 58, 84, 110, 136, 162],
    [6, 26, 54, 82, 110, 138, 166],
    [6, 30, 58, 86, 114, 142, 170],
]

G15 = (1 << 10) | (1 << 8) | (1 << 5) | (1 << 4) | (1 << 2) | (1 << 1) | (1 << 0)
G18 = (
    (1 << 12)
    | (1 << 11)
    | (1 << 10)
    | (1 << 9)
    | (1 << 8)
    | (1 << 5)
    | (1 << 2)
    | (1 << 0)
)
G15_MASK = (1 << 14) | (1 << 12) | (1 << 10) | (1 << 4) | (1 << 1)

PAD0 = 0xEC
PAD1 = 0x11


# Precompute bit count limits, indexed by error correction level and code size
def _data_count(block):
    return block.data_count


BIT_LIMIT_TABLE = [
    [0]
    + [
        8 * sum(map(_data_count, base.rs_blocks(version, error_correction)))
        for version in range(1, 41)
    ]
    for error_correction in range(4)
]


def _bch_remainder(data, generator, shift):
    """
    The remainder of dividing the data, shifted up by ``shift`` bits, by the
    generator polynomial: the BCH check bits to put below the data.
    """
    d = data << shift
    while BCH_digit(d) - BCH_digit(generator) >= 0:
        d ^= generator << (BCH_digit(d) - BCH_digit(generator))
    return d


def BCH_type_info(data):
    return ((data << 10) | _bch_remainder(data, G15, 10)) ^ G15_MASK


def BCH_type_number(data):
    return (data << 12) | _bch_remainder(data, G18, 12)


def BCH_digit(data):
    digit = 0
    while data != 0:
        digit += 1
        data >>= 1
    return digit


def pattern_position(version):
    return PATTERN_POSITION_TABLE[version - 1]


def mask_func(pattern):
    """
    Return the mask function for the given mask pattern.
    """
    if pattern == 0:  # 000
        return lambda i, j: (i + j) % 2 == 0
    if pattern == 1:  # 001
        return lambda i, j: i % 2 == 0
    if pattern == 2:  # 010
        return lambda i, j: j % 3 == 0
    if pattern == 3:  # 011
        return lambda i, j: (i + j) % 3 == 0
    if pattern == 4:  # 100
        return lambda i, j: (math.floor(i / 2) + math.floor(j / 3)) % 2 == 0
    if pattern == 5:  # 101
        return lambda i, j: (i * j) % 2 + (i * j) % 3 == 0
    if pattern == 6:  # 110
        return lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0
    if pattern == 7:  # 111
        return lambda i, j: ((i * j) % 3 + (i + j) % 2) % 2 == 0
    raise ValueError(f"Bad mask pattern: {pattern!r}")


def mode_sizes_for_version(version):
    if version < 10:
        return MODE_SIZE_SMALL
    if version < 27:
        return MODE_SIZE_MEDIUM
    return MODE_SIZE_LARGE


def length_in_bits(mode, version):
    if mode not in (MODE_NUMBER, MODE_ALPHA_NUM, MODE_8BIT_BYTE, MODE_KANJI):
        raise TypeError(f"Invalid mode ({mode})")  # pragma: no cover

    check_version(version)

    return mode_sizes_for_version(version)[mode]


def check_version(version):
    if version < 1 or version > 40:
        raise ValueError(f"Invalid version (was {version}, expected 1 to 40)")


# Translate a row of 0/1 bytes to the ASCII digits int() wants.
_BIT_DIGITS = bytes.maketrans(b"\x00\x01", b"01")
# How many light modules there are after each line packed into an integer. It
# is the width of the light area that the 1:1:3:1:1 rule looks for.
_GAP = 4


def lost_point(modules):
    """
    Return the penalty score of a (complete) matrix for mask evaluation.

    Each line of modules is packed into the bits of one large integer, so the
    rules become a few shifts and popcounts. There is one integer with a bit
    set for each dark module and another for each light one. Both have four
    zero bits after each line, so that nothing is found running from the end
    of one line onto the next.
    """
    return _packed_penalty(_dark_bits(modules), len(modules))


@lru_cache(maxsize=40)
def _every_module(count):
    return int(("1" * count + "0" * _GAP) * count, 2)


def _packed_penalty(dark: int, modules_count: int) -> int:
    stride = modules_count + _GAP
    light = dark ^ _every_module(modules_count)
    # One bit along a row, one whole row down a column. The gaps are
    # neither dark nor light, so runs stop at the edge in both directions.
    penalty = 0
    for step in (1, stride):
        penalty += _lost_point_level1(dark, light, step)
        penalty += _lost_point_level3(dark, step)
    penalty += _lost_point_level2(dark, stride) + _lost_point_level2(light, stride)
    return penalty + _lost_point_level4(dark.bit_count(), modules_count)


_BIT_VALUES = bytes.maketrans(b"01", b"\x00\x01")


def _unpack_rows(rows, count):
    """Undo _dark_bits, dropping the gap after each row."""
    stride = count + _GAP
    digits = f"{rows:0{count * stride}b}".encode().translate(_BIT_VALUES)
    # A boolean view converts a whole row at a time, without a Python
    # bool() call per module. Each list remains independently mutable.
    bits = memoryview(digits).cast("?")
    return [bits[i : i + count].tolist() for i in range(0, len(bits), stride)]


def _dark_bits(lines):
    """
    Pack lines of modules into an integer: a bit for each module, set if it is
    dark, the first module of the first line in the highest bit, and ``_GAP``
    zero bits after each line.
    """
    gap = bytes(_GAP)
    return int((gap.join(map(bytes, lines)) + gap).translate(_BIT_DIGITS), 2)


def _lost_point_level1(dark: int, light: int, step: int) -> int:
    # Four consecutive pairs of the same colour make a run of five.
    pairs = (dark & (dark >> step)) | (light & (light >> step))
    runs = pairs & (pairs >> step)
    runs &= runs >> (2 * step)
    # Charge 3 for each five, less 2 for each overlap. A run of n >= 5
    # has n - 4 fives and n - 5 overlaps, costing n - 2 in all.
    return 3 * runs.bit_count() - 2 * (runs & (runs >> step)).bit_count()


def _lost_point_level2(colour, stride):
    # Each 2x2 block of one colour costs 3 (so larger blocks count overlaps).
    # A bit is left set where it, the next, and the two a row along are set.
    blocks = colour & (colour >> 1)
    blocks &= blocks >> stride
    return blocks.bit_count() * 3


def _lost_point_level3(dark: int, step: int) -> int:
    # A 1 : 1 : 3 : 1 : 1 ratio (dark:light:dark:light:dark) pattern in a row or
    # column, preceded or followed by a light area 4 modules wide, costs 40
    # (ISO/IEC 18004, Table 11). Each pattern costs that once, however many
    # light areas it has beside it, and the symbol is surrounded by the light
    # quiet zone, so the area past its edge counts as light.
    #
    # Find 101, then two of those with one dark module between (1011101).
    # The four-bit gap prevents a match straddling two rows.
    ends = dark & (dark >> (2 * step)) & ~(dark >> step)
    patterns = ends & (ends >> (4 * step)) & (dark >> (3 * step))

    # Mark the START of every group of four containing any dark module.
    # Shifting left keeps even partial groups at the bottom edge. Relative
    # to a pattern's last bit, the groups start 10 steps back and 1 ahead.
    occupied = dark | (dark << step)
    occupied |= occupied << (2 * step)
    blocked = (occupied >> (10 * step)) & (occupied << step)
    return (patterns & ~blocked).bit_count() * 40


def _lost_point_level4(dark_count, modules_count):
    percent = float(dark_count) / (modules_count**2)
    # Every 5% departure from 50%, rating++
    rating = int(abs(percent * 100 - 50) / 5)
    return rating * 10


# Bits per character in each mode, in sixths of a bit so that numeric (10 bits
# for 3 digits) and alphanumeric (11 bits for 2 characters) are whole numbers.
# Rounding a segment's total up to a whole bit gives its exact size.
_SIXTH_BITS = {MODE_NUMBER: 20, MODE_ALPHA_NUM: 33, MODE_8BIT_BYTE: 48}
_DIGITS = frozenset(b"0123456789")
_ALPHA_NUM_BYTES = frozenset(ALPHA_NUM)


def _whole_bits(sixths):
    return (sixths + 5) // 6 * 6


def optimal_data_chunks(data, minimum=None, version=1):
    """
    An iterator returning the QRData chunks which encode the data in the fewest
    bits for this version. The best split depends on the version, as the
    length of each chunk takes more bits from versions 10 and 27.

    :param minimum: Ignored. Before 9.0 this was the shortest run of numeric or
        alphanumeric characters to split into a chunk.
    """
    data = to_bytestring(data)
    if data.isdigit():
        # Nothing beats one numeric chunk, so there is no need to look.
        yield QRData(data, mode=MODE_NUMBER, check_data=False)
        return
    header = {mode: (4 + length_in_bits(mode, version)) * 6 for mode in _SIXTH_BITS}
    yield from _optimal_chunks(data, header)


# Even two digits save less than ten bits over byte mode.
_LONG_ALPHA_RUN = re.compile(b"[" + re.escape(ALPHA_NUM) + b"]{3,}")
_LONG_DIGIT_RUN = re.compile(rb"[0-9]{7}")


def _byte_only(data, header):
    """Can we rule out even a tie with a single byte chunk?

    Called when some bytes require byte mode. Each alphanumeric run can
    save at most the difference between its byte cost and its cheapest
    possible data bits. Using any of that run costs at least one header,
    plus a new byte header if byte mode must resume on the other side.
    """
    cheapest = min(header.values())
    if cheapest < 10 * 6:
        # Smaller symbols can have headers short enough for shorter runs.
        return False
    for match in _LONG_ALPHA_RUN.finditer(data):
        run = match.group()
        overhead = cheapest
        if match.start() and match.end() < len(data):
            overhead += header[MODE_8BIT_BYTE]
        if (8 * len(run) - fewest_data_bits(run)) * 6 >= overhead:
            return False
    return True


def _optimal_chunks(data, header):
    """
    The QRData chunks which encode the data in the fewest bits, given the bits
    which the mode and length of a chunk take in each mode (in sixths of a
    bit). Only the modes in ``header`` are used, so each byte of the data must
    suit at least one of them.
    """
    # A homogeneous run has no cheaper mode to switch to. Numeric runs
    # have already been handled by the caller.
    if not data:
        return
    other = len(data.translate(None, ALPHA_NUM))
    if (
        other
        and MODE_8BIT_BYTE in header
        and (other == len(data) or _byte_only(data, header))
    ):
        yield QRData(data, mode=MODE_8BIT_BYTE, check_data=False)
        return
    if not other and MODE_ALPHA_NUM in header:
        # Six digits save at most 6 * (33 - 20) sixths = 13 bits over
        # alphanumeric. A standard QR numeric header alone costs at least
        # 14 bits. For shorter headers even a short run may pay for itself.
        if header.get(MODE_NUMBER, math.inf) >= 14 * 6:
            try_numeric = _LONG_DIGIT_RUN.search(data) is not None
        else:
            try_numeric = not _DIGITS.isdisjoint(data)
        if not try_numeric:
            yield QRData(data, mode=MODE_ALPHA_NUM, check_data=False)
            return

    yield from _split_modes(data, header)


def _split_modes(data, header):
    """Cheapest split for a mixed input, with one running cost per mode."""
    number_header = header.get(MODE_NUMBER, math.inf)
    alpha_header = header.get(MODE_ALPHA_NUM, math.inf)
    byte_header = header.get(MODE_8BIT_BYTE, math.inf)
    number_cost = alpha_cost = byte_cost = math.inf
    number_path = alpha_path = byte_path = None
    best_cost = 0
    best = None

    for i, byte in enumerate(data):
        # Keep a linked list of chunk starts for each possible last mode.
        # Continuing a chunk keeps its path and its fractional cost. Starting
        # one links to the cheapest complete prefix, rounded to whole bits.
        if byte in _DIGITS:
            if number_cost > best_cost + number_header:
                number_cost = best_cost + number_header
                number_path = (i, MODE_NUMBER, best)
            number_cost += _SIXTH_BITS[MODE_NUMBER]
        else:
            number_cost = math.inf

        if byte in _ALPHA_NUM_BYTES:
            if alpha_cost > best_cost + alpha_header:
                alpha_cost = best_cost + alpha_header
                alpha_path = (i, MODE_ALPHA_NUM, best)
            alpha_cost += _SIXTH_BITS[MODE_ALPHA_NUM]
        else:
            alpha_cost = math.inf

        if byte_cost > best_cost + byte_header:
            byte_cost = best_cost + byte_header
            byte_path = (i, MODE_8BIT_BYTE, best)
        byte_cost += _SIXTH_BITS[MODE_8BIT_BYTE]

        # A byte chunk already ends on a whole bit. Comparing against a
        # rounded cost lets numeric win ties, then alphanumeric, then byte.
        best_cost, best = byte_cost, byte_path
        if alpha_cost <= best_cost and alpha_cost != math.inf:
            best_cost, best = _whole_bits(alpha_cost), alpha_path
        if number_cost <= best_cost:
            best_cost, best = _whole_bits(number_cost), number_path

    chunks = []
    end = len(data)
    while best is not None:
        start, mode, best = best
        chunks.append(QRData(data[start:end], mode=mode, check_data=False))
        end = start
    yield from reversed(chunks)


def fewest_data_bits(data: bytes) -> int:
    """
    The bits it would take to encode each byte in the mode that suits it best,
    leaving out the mode and length of each chunk. No split into chunks can
    take fewer.
    """
    other = len(data.translate(None, ALPHA_NUM))
    digits = len(data) - len(data.translate(None, b"0123456789"))
    alpha_num = len(data) - digits - other
    sixths = (
        digits * _SIXTH_BITS[MODE_NUMBER]
        + alpha_num * _SIXTH_BITS[MODE_ALPHA_NUM]
        + other * _SIXTH_BITS[MODE_8BIT_BYTE]
    )
    return -(-sixths // 6)


def chunk_data_bits(chunk: "QRData") -> int:
    """
    The bits which the data of this chunk takes, leaving out its mode and
    length, worked out from how long it is rather than by writing it. This is
    0 for a mode which isn't one of the four written here.
    """
    if chunk.mode == MODE_KANJI:
        return len(chunk) * 13
    return -(-len(chunk) * _SIXTH_BITS.get(chunk.mode, 0) // 6)


def _chars_in_bits(mode: int, bits: int) -> int:
    """
    The most characters (bytes, for byte data) of this mode which these bits
    hold, leaving out the mode and length of their chunk.
    """
    if mode == MODE_KANJI:
        return bits // 13
    return bits * 6 // _SIXTH_BITS[mode]


def _data_bits(chunks, mode_sizes, indicator_bits, write, version) -> int:
    """Measure ordinary chunks directly, leaving custom encodings and
    validation errors to the same writer used to compile the symbol.
    """
    bits = 0
    for chunk in chunks:
        size = mode_sizes.get(chunk.mode)
        if type(chunk) is not QRData or size is None or len(chunk) >> size:
            buffer = BitBuffer()
            write(buffer, chunks, version)
            return len(buffer)
        bits += indicator_bits + size + chunk_data_bits(chunk)
    return bits


def fewest_bits(items, mode_sizes, indicator_bits: int) -> int:
    """
    A number of bits that the data can't be encoded in fewer than, with these
    bits of the count of each mode and this many for the mode indicator. The
    ``items`` are ``QRData`` to keep as they are, and ``bytes`` to split into
    chunks. This takes far less time to work out than splitting and writing
    the data.
    """
    bits, _ = _count_input(items, mode_sizes, indicator_bits)
    return bits


def _count_input(items, mode_sizes, indicator_bits, bits=0, has_raw_data=False):
    """Extend a lower bound, counting the first raw data header just once."""
    for item in items:
        if isinstance(item, QRData):
            # Custom writers can emit fewer bits than their declared mode.
            if type(item) is not QRData:
                continue
            bits += (
                indicator_bits + mode_sizes.get(item.mode, 0) + chunk_data_bits(item)
            )
        elif item:
            if not has_raw_data:
                # At least one chunk, and so one mode and length.
                bits += indicator_bits + min(mode_sizes.values())
                has_raw_data = True
            bits += fewest_data_bits(item)
    return bits, has_raw_data


def _kanji_code(high: int, low: int) -> int | None:
    """
    Return the 13-bit Kanji mode value of a Shift JIS byte pair, or None if it
    is outside the Shift JIS ranges of ISO/IEC 18004 (6.3.5, 6.4.6).
    """
    if low < 0x40 or low == 0x7F:
        return None
    if 0x81 <= high <= 0x9F and low <= 0xFC:
        return (high - 0x81) * 0xC0 + (low - 0x40)
    if (0xE0 <= high <= 0xEA and low <= 0xFC) or (high == 0xEB and low <= 0xBF):
        return (high - 0xC1) * 0xC0 + (low - 0x40)
    return None


def to_bytestring(data, encoding="utf-8"):
    """
    Convert data to a byte-string: the bytes of a ``bytearray`` or a
    ``memoryview``, and the encoded text of anything else which isn't a
    byte-string already.
    """
    if isinstance(data, (bytearray, memoryview)):
        return bytes(data)
    if not isinstance(data, bytes):
        data = str(data).encode(encoding)
    return data


def optimal_mode(data):
    """
    Calculate the optimal mode for this chunk of data.
    """
    if data.isdigit():
        return MODE_NUMBER
    if RE_ALPHA_NUM.match(data):
        return MODE_ALPHA_NUM
    return MODE_8BIT_BYTE


class QRData:
    """
    Data held in a QR compatible format.

    Supports numeric, alphanumeric, 8-bit byte and Shift JIS Kanji
    (``MODE_KANJI``) modes. ``MODE_KANJI`` is not chosen automatically; pass
    ``mode=MODE_KANJI`` with a ``str`` (encoded as Shift JIS) or Shift JIS
    ``bytes``.
    """

    def __init__(self, data, mode=None, check_data=True):
        """
        If ``mode`` isn't provided, the most compact QR data type possible is
        chosen (from numeric, alphanumeric and 8-bit byte).
        """
        if mode == MODE_KANJI:
            if check_data:
                try:
                    data = to_bytestring(data, "shift_jis")
                except UnicodeEncodeError as e:
                    raise ValueError(
                        f"Provided data can not be represented in mode {mode}"
                    ) from e
                if len(data) % 2 or any(
                    _kanji_code(data[i], data[i + 1]) is None
                    for i in range(0, len(data), 2)
                ):
                    raise ValueError(
                        f"Provided data can not be represented in mode {mode}"
                    )
            self.mode = mode
            self.data = data
            return

        if check_data:
            data = to_bytestring(data)

        if mode is None:
            self.mode = optimal_mode(data)
        else:
            self.mode = mode
            if mode not in (MODE_NUMBER, MODE_ALPHA_NUM, MODE_8BIT_BYTE):
                raise TypeError(f"Invalid mode ({mode})")  # pragma: no cover
            if check_data and mode < optimal_mode(data):  # pragma: no cover
                raise ValueError(f"Provided data can not be represented in mode {mode}")

        self.data = data

    def __len__(self):
        if self.mode == MODE_KANJI:
            return len(self.data) // 2
        return len(self.data)

    def write(self, buffer):
        data = self.data
        if self.mode == MODE_NUMBER:
            # Three digits to ten bits, then four or seven bits for the rest.
            whole = len(data) - len(data) % 3
            groups = [f"{int(data[i : i + 3]):010b}" for i in range(0, whole, 3)]
            buffer.put(int("".join(groups) or "0", 2), len(groups) * 10)
            if whole < len(data):
                chars = data[whole:]
                buffer.put(int(chars), NUMBER_LENGTH[len(chars)])
        elif self.mode == MODE_ALPHA_NUM:
            # Two characters to eleven bits, then six bits for an odd one.
            find = ALPHA_NUM.find
            whole = len(data) - len(data) % 2
            groups = []
            for i in range(0, whole, 2):
                a = find(data[i])
                b = find(data[i + 1])
                if a < 0 or b < 0:
                    raise ValueError(
                        f"Character {data[i : i + 2]!r} is not in the alphanumeric "
                        f"table; cannot encode in MODE_ALPHA_NUM"
                    )
                groups.append(f"{a * 45 + b:011b}")
            buffer.put(int("".join(groups) or "0", 2), len(groups) * 11)
            if whole < len(data):
                chars = data[whole:]
                a = find(chars)
                if a < 0:
                    raise ValueError(
                        f"Character {chars!r} is not in the alphanumeric "
                        f"table; cannot encode in MODE_ALPHA_NUM"
                    )
                buffer.put(a, 6)
        elif self.mode == MODE_KANJI:
            # Each Shift JIS byte pair compacts to thirteen bits.
            if len(data) % 2:
                raise ValueError(
                    "Kanji data must have an even number of Shift JIS bytes"
                )
            groups = []
            for i in range(0, len(data), 2):
                code = _kanji_code(data[i], data[i + 1])
                if code is None:
                    raise ValueError(
                        f"Bytes {data[i : i + 2]!r} are not in the Shift JIS Kanji "
                        "ranges; cannot encode in MODE_KANJI"
                    )
                groups.append(f"{code:013b}")
            buffer.put(int("".join(groups) or "0", 2), len(groups) * 13)
        else:
            buffer.put(int.from_bytes(data, "big"), len(data) * 8)

    def __repr__(self):
        return repr(self.data)


class BitBuffer:
    def __init__(self):
        self.buffer: list[int] = []
        self.length = 0

    def __repr__(self):
        return ".".join([str(n) for n in self.buffer])

    def put(self, num, length):
        if length <= 0:
            return
        # The bits go straight after the ones already there, so work on the
        # bytes from the last one that isn't full: any bits it has, then the
        # new ones, then zeros to fill out the final byte.
        start, used = divmod(self.length, 8)
        size = (used + length + 7) // 8
        bits = (num & ((1 << length) - 1)) << (size * 8 - used - length)
        existing = self.buffer[start : start + size]
        if existing:
            bits |= int.from_bytes(bytes(existing), "big") << (
                8 * (size - len(existing))
            )
        self.buffer[start : start + size] = bits.to_bytes(size, "big")
        self.length += length

    def __len__(self):
        return self.length

    def put_bit(self, bit):
        buf_index = self.length // 8
        if len(self.buffer) <= buf_index:
            self.buffer.append(0)
        if bit:
            self.buffer[buf_index] |= 0x80 >> (self.length % 8)
        self.length += 1


@cache
def _rs_generator(ec_count: int) -> tuple[list[int], list[int], list[int | None]]:
    """Packed multiples of the Reed-Solomon generator, omitting its leading 1."""
    # Multiply by (x + alpha**i) at each step, updating from the constant
    # term back so that each coefficient is read before it is changed.
    generator = [1]
    for i in range(ec_count):
        generator.append(0)
        for j in range(i, -1, -1):
            if generator[j]:
                generator[j + 1] ^= base.gexp(base.glog(generator[j]) + i)

    # Split tables (Plank, Greenan & Miller, UT-CS-13-717), applied to
    # the whole packed generator. Build one table per half-byte
    # from its four single-bit products. Each new bit doubles the table:
    # the second half is the first half XOR the product for that bit.
    low, high = [0], [0]
    for bit in range(8):
        product = int.from_bytes(
            bytes(base.gexp(base.glog(c) + bit) if c else 0 for c in generator[1:]),
            "big",
        )
        table = low if bit < 4 else high
        table += [value ^ product for value in table]
    return low, high, [None] * 256


def _rs_remainder(data: list[int], ec_count: int) -> list[int]:
    """
    Return the error correction codewords for a block of data codewords.

    This is long division by the generator polynomial. The remainder is kept
    as one integer, a byte per coefficient, so that each step is a shift and
    an XOR with the generator multiplied by the leading coefficient.
    """
    low, high, multiples = _rs_generator(ec_count)
    top = 8 * (ec_count - 1)
    keep = (1 << top) - 1
    remainder = 0
    for codeword in data:
        factor = codeword ^ (remainder >> top)
        multiple = multiples[factor]
        if multiple is None:
            # Only keep products for factors that occur in actual blocks.
            multiple = multiples[factor] = low[factor & 15] ^ high[factor >> 4]
        remainder = ((remainder & keep) << 8) ^ multiple
    return list(remainder.to_bytes(ec_count, "big"))


def create_bytes(buffer: BitBuffer, rs_blocks: list[RSBlock]):
    offset = 0
    data = []
    correction = []
    for block in rs_blocks:
        end = offset + block.data_count
        words = [buffer.buffer[i] & 0xFF for i in range(offset, end)]
        offset = end
        data.append(words)
        correction.append(_rs_remainder(words, block.total_count - block.data_count))

    if len(data) == 1:
        return data[0] + correction[0]

    # Interleave the data blocks by column, then the correction blocks.
    # Skip missing words in the last column of shorter blocks.
    return [
        word
        for blocks in (data, correction)
        for column in zip_longest(*blocks)
        for word in column
        if word is not None
    ]


def _write_chunks(
    buffer: BitBuffer,
    data_list,
    mode_sizes: dict[int, int],
    indicators: dict[int, int],
    indicator_bits: int,
    label: str,
    lacks: str | None = None,
) -> None:
    """
    Write each chunk of data to the buffer for a kind of symbol with a count
    of fewer bits than a QR Code has: its mode (as ``indicator_bits`` of the
    mode's ``indicators``), its length in the bits which ``mode_sizes`` has for
    that mode, then the data.

    A mode which isn't in ``mode_sizes`` is a ``TypeError``, or, if the symbol
    (called ``label`` in the errors) has an indicator for it, a data overflow
    which says what ``lacks`` of the modes.
    """
    for data in data_list:
        size = mode_sizes.get(data.mode)
        if size is None:
            if lacks is None or data.mode not in indicators:
                raise TypeError(f"Invalid mode ({data.mode})")
            raise exceptions.DataOverflowError(
                f"{label} can't hold this data: it has {lacks}"
            )
        if len(data) >> size:
            raise exceptions.DataOverflowError(
                f"{label} holds chunks of at most {(1 << size) - 1} "
                f"characters, and one has {len(data)}"
            )
        buffer.put(indicators[data.mode], indicator_bits)
        buffer.put(len(data), size)
        data.write(buffer)


def _pad_buffer(buffer: BitBuffer, bit_limit: int, terminator_bits: int) -> None:
    """
    Fill the buffer out to ``bit_limit`` bits, or raise a data overflow if it
    has more than that already: a terminator of ``terminator_bits`` zeros (or
    as many as there is room for), zeros to the end of the codeword, then the
    alternating pad codewords. A ``bit_limit`` which isn't a multiple of eight
    ends with a shorter codeword of zeros, which is how a Micro QR Code has
    its four bit final one.
    """
    if len(buffer) > bit_limit:
        raise exceptions.DataOverflowError(
            f"Code length overflow. Data size ({len(buffer)} bits) > size available ({bit_limit} bits)"
        )
    buffer.put(0, min(bit_limit - len(buffer), terminator_bits))
    buffer.put(0, min(-len(buffer) % 8, bit_limit - len(buffer)))
    # The buffer is now full or byte-aligned. Append all complete pad
    # codewords together, leaving any final partial codeword for Micro QR.
    words = (bit_limit - len(buffer)) // 8
    if words:
        buffer.buffer.extend(bytes((PAD0, PAD1)) * (words // 2))
        if words % 2:
            buffer.buffer.append(PAD0)
        buffer.length += words * 8
    buffer.put(0, bit_limit - len(buffer))


def write_data_list(buffer: BitBuffer, data_list, version: int) -> None:
    """
    Write each chunk of data to the buffer: its mode, its length in the bits
    which this version takes for that mode, then the data.
    """
    mode_sizes = mode_sizes_for_version(version)
    for data in data_list:
        size = mode_sizes.get(data.mode)
        if size is None:
            raise TypeError(f"Invalid mode ({data.mode})")
        buffer.put(data.mode, 4)
        buffer.put(len(data), size)
        data.write(buffer)


def create_data(version, error_correction, data_list):
    check_version(version)
    buffer = BitBuffer()
    write_data_list(buffer, data_list, version)

    # Calculate the maximum number of bits for the given version.
    rs_blocks = base.rs_blocks(version, error_correction)
    bit_limit = sum(block.data_count * 8 for block in rs_blocks)
    # Terminate the bits (add up to four 0s), delimit them into 8-bit words and
    # add the alternating padding words until the buffer is full.
    _pad_buffer(buffer, bit_limit, 4)

    return create_bytes(buffer, rs_blocks)
