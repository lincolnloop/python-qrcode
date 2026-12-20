"""
Micro QR Code: the four small symbols (versions M1 to M4) of ISO/IEC 18004.

A Micro QR Code has one finder pattern rather than three, its timing patterns
along the top and left edges, no alignment patterns and a quiet zone of two
modules. Shorter mode and length indicators leave more of so small a symbol
for data, and its format information says which version it is.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from qrcode import constants, exceptions, util
from qrcode.base import RSBlock
from qrcode.main import (
    GenericImage,
    QRCode,
    _setup_position_probe_pattern,
)


class Symbol(NamedTuple):
    # The symbol number, which the format information holds (Table 13).
    number: int
    # The bits of data (Table 7). Not a multiple of eight in M1 and M3, as
    # their final data codeword is four bits long.
    data_bits: int
    # The number of error correction codewords (Table 9).
    ec_count: int


# By version (1 to 4, for M1 to M4) and error correction level. M1 has no
# level: it only detects errors.
SYMBOLS: dict[tuple[int, int | None], Symbol] = {
    (1, None): Symbol(0, 20, 2),
    (2, constants.ERROR_CORRECT_L): Symbol(1, 40, 5),
    (2, constants.ERROR_CORRECT_M): Symbol(2, 32, 6),
    (3, constants.ERROR_CORRECT_L): Symbol(3, 84, 6),
    (3, constants.ERROR_CORRECT_M): Symbol(4, 68, 8),
    (4, constants.ERROR_CORRECT_L): Symbol(5, 128, 8),
    (4, constants.ERROR_CORRECT_M): Symbol(6, 112, 10),
    (4, constants.ERROR_CORRECT_Q): Symbol(7, 80, 14),
}

# The mode indicators (Table 2). They are one bit fewer than the version, so
# M1 (which is only numeric) has none.
MODE_INDICATORS = {
    util.MODE_NUMBER: 0,
    util.MODE_ALPHA_NUM: 1,
    util.MODE_8BIT_BYTE: 2,
    util.MODE_KANJI: 3,
}

# The bits of the character count indicator of each mode a version has, by
# version (Table 3).
MODE_SIZES: tuple[dict[int, int], ...] = (
    {},
    {util.MODE_NUMBER: 3},
    {util.MODE_NUMBER: 4, util.MODE_ALPHA_NUM: 3},
    {
        util.MODE_NUMBER: 5,
        util.MODE_ALPHA_NUM: 4,
        util.MODE_8BIT_BYTE: 4,
        util.MODE_KANJI: 3,
    },
    {
        util.MODE_NUMBER: 6,
        util.MODE_ALPHA_NUM: 5,
        util.MODE_8BIT_BYTE: 5,
        util.MODE_KANJI: 4,
    },
)

# The four mask patterns, as the QR Code patterns they are (Table 10).
MASK_PATTERNS = (1, 4, 6, 7)

# What the format information is XORed with (6.9.2).
FORMAT_MASK = 0b100010001000101

# The most characters any Micro QR Code holds (35 digits in M4-L). Longer data
# isn't split, as however it is split it won't fit.
_MOST_CHARS = 35

_LEVEL_NAMES = {
    constants.ERROR_CORRECT_L: "L",
    constants.ERROR_CORRECT_M: "M",
    constants.ERROR_CORRECT_Q: "Q",
}
_LEVELS = {name: level for level, name in _LEVEL_NAMES.items()}


def check_version(version):
    if version < 1 or version > 4:
        raise ValueError(
            f"Invalid Micro QR version (was {version}, expected 1 to 4, for M1 to M4)"
        )


def check_mask_pattern(mask_pattern):
    if mask_pattern is None:
        return
    if not isinstance(mask_pattern, int):
        raise TypeError(
            f"Invalid mask pattern (was {type(mask_pattern)}, expected int)"
        )
    if mask_pattern < 0 or mask_pattern > 3:
        raise ValueError(f"Mask pattern should be in range(4) (got {mask_pattern})")


def parse_error_correction(error_correction) -> int | None:
    if error_correction is None:
        return None
    if isinstance(error_correction, str):
        level = _LEVELS.get(error_correction.upper())
        if level is not None:
            return level
    elif (
        isinstance(error_correction, int)
        and not isinstance(error_correction, bool)
        and error_correction in _LEVEL_NAMES
    ):
        return error_correction
    raise ValueError(
        f"Invalid Micro QR error correction level (was {error_correction!r}, "
        "expected None, one of 'L', 'M', 'Q' or the constants for them: "
        "there is no level H)"
    )


def level_for(version: int, error_correction: int | None) -> int | None:
    """
    The error correction level which a version has when this one is asked for.

    With ``None`` asked for it is the lowest the version has: none at all for
    M1 (which only detects errors), and L for the others.
    """
    if error_correction is None and version > 1:
        return constants.ERROR_CORRECT_L
    return error_correction


def symbol_name(version: int, level: int | None) -> str:
    if level is None:
        return f"M{version}"
    return f"M{version}-{_LEVEL_NAMES[level]}"


def symbol_for(version: int, error_correction: int | None) -> Symbol:
    """
    The symbol of a version with the level asked for (see ``level_for``).
    """
    check_version(version)
    symbol = SYMBOLS.get((version, level_for(version, error_correction)))
    if symbol is None:
        if version == 1:
            raise ValueError(
                "Micro QR version M1 only detects errors, so it has no error "
                "correction level. Use error_correction=None, or version 2 "
                "or more."
            )
        raise ValueError(
            f"Micro QR version M{version} has no error correction level "
            f"{_LEVEL_NAMES[error_correction]} (M2 and M3 have L and M, and "
            "M4 has L, M and Q)"
        )
    return symbol


def BCH_format_info(symbol_number: int, mask_pattern: int) -> int:
    """
    The 15 bits of format information: the symbol number, the mask pattern and
    the same BCH code which a QR Code has, with a mask of its own.
    """
    data = (symbol_number << 2) | mask_pattern
    return util.BCH_type_info(data) ^ util.G15_MASK ^ FORMAT_MASK


def write_data_list(buffer: util.BitBuffer, data_list, version: int) -> None:
    """
    Write each chunk of data to the buffer: its mode, its length in the bits
    which this version takes for that mode, then the data.
    """
    mode_sizes = MODE_SIZES[version]
    for data in data_list:
        size = mode_sizes.get(data.mode)
        if size is None:
            if data.mode not in MODE_INDICATORS:
                raise TypeError(f"Invalid mode ({data.mode})")
            raise exceptions.DataOverflowError(
                f"Micro QR version M{version} can't hold this data: it has "
                + ("only numeric data" if version == 1 else "no byte or kanji data")
            )
        if len(data) >> size:
            raise exceptions.DataOverflowError(
                f"Data too large for Micro QR version M{version}: a chunk of "
                f"{len(data)} characters, of at most {(1 << size) - 1}"
            )
        buffer.put(MODE_INDICATORS[data.mode], version - 1)
        buffer.put(len(data), size)
        data.write(buffer)


def create_data(version: int, error_correction: int | None, data_list) -> list[int]:
    """
    Return the data codewords, then the error correction codewords.

    The final data codeword of M1 and M3 is four bits long. It is the high
    four bits of the codeword returned for it, the low four being zeros.
    """
    symbol = symbol_for(version, error_correction)
    buffer = util.BitBuffer()
    write_data_list(buffer, data_list, version)

    bit_limit = symbol.data_bits
    if len(buffer) > bit_limit:
        raise exceptions.DataOverflowError(
            f"Code length overflow. Data size ({len(buffer)}) > size available ({bit_limit})"
        )

    # Terminate the bits: 3, 5, 7 or 9 zeros, or as many as there is room for.
    buffer.put(0, min(bit_limit - len(buffer), version * 2 + 1))

    # Fill out the last codeword with zeros (which may be the four bit one).
    buffer.put(0, min(-len(buffer) % 8, bit_limit - len(buffer)))

    # Add the alternating pad codewords until the buffer is full, a four bit
    # final codeword being 0000.
    pad = util.PAD0
    while bit_limit - len(buffer) >= 8:
        buffer.put(pad, 8)
        pad = util.PAD0 ^ util.PAD1 ^ pad
    buffer.put(0, bit_limit - len(buffer))

    data_count = (bit_limit + 7) // 8
    return util.create_bytes(
        buffer, [RSBlock(data_count + symbol.ec_count, data_count)]
    )


def mask_score(modules) -> int:
    """
    Return the score of a (complete) matrix for mask evaluation, by the dark
    modules along its right and bottom edges, which are next to the quiet zone
    with no pattern of their own. The highest score is the best (6.8.2.2).
    """
    # Less the first module of each edge, which ends a timing pattern.
    right = sum(bool(row[-1]) for row in modules[1:])
    bottom = sum(map(bool, modules[-1][1:]))
    return min(right, bottom) * 16 + max(right, bottom)


def make(
    data: Any,
    *,
    version: int | None = None,
    error_correction: int | str | None = None,
    box_size: int = 10,
    border: int = 2,
    image_factory=None,
    mask_pattern: int | None = None,
    optimize: bool | int = True,
    **image_kwargs: Any,
):
    """
    Make an image of a Micro QR Code, as ``qrcode.make()`` does of a QR Code.
    """
    if data is None:
        raise TypeError("data must not be None")
    qr: MicroQRCode = MicroQRCode(
        version=version,
        error_correction=error_correction,
        box_size=box_size,
        border=border,
        image_factory=image_factory,
        mask_pattern=mask_pattern,
    )
    qr.add_data(data, optimize=optimize)
    return qr.make_image(**image_kwargs)


class MicroQRCode(QRCode[GenericImage]):
    """
    A Micro QR Code, made in the same way as a ``QRCode``.

    :param version: 1 to 4 for versions M1 to M4, or ``None`` for the smallest
        which fits the data.
    :param error_correction: ``None`` for the lowest level of whichever
        version is used (M1 only detects errors, the others have L), or L, M
        or Q for that level, which leaves out the versions without it: M1 has
        no levels, and only M4 has Q. There is no level H.
    :param border: The quiet zone, which is two modules for a Micro QR Code.
    :param mask_pattern: 0 to 3, or ``None`` for the best.

    M1 holds only digits, and M2 only digits and the alphanumeric characters,
    so other data needs M3 or M4.
    """

    _check_version = staticmethod(check_version)
    _check_mask_pattern = staticmethod(check_mask_pattern)

    def __init__(
        self,
        version: int | None = None,
        error_correction: int | str | None = None,
        box_size: int = 10,
        border: int = 2,
        image_factory: type[GenericImage] | str | None = None,
        mask_pattern: int | None = None,
    ) -> None:
        super().__init__(
            version=version,
            # The properties below take None, which QRCode's hints don't.
            error_correction=error_correction,  # type: ignore[arg-type]
            box_size=box_size,
            border=border,
            image_factory=image_factory,  # type: ignore[arg-type]
            mask_pattern=mask_pattern,
        )

    @property
    def error_correction(self) -> int | None:  # type: ignore[override]
        """
        The level asked for, which is ``None`` for the lowest that the version
        has. ``symbol_name`` has the level of the symbol.
        """
        return self._error_correction

    @error_correction.setter
    def error_correction(self, value: int | str | None) -> None:
        value = parse_error_correction(value)
        if value != getattr(self, "_error_correction", value):
            self.data_cache = None
            # The version fitted to the data at the old level may not suit this one.
            self._set_version(self._requested_version)
        self._error_correction = value

    @property
    def symbol_name(self) -> str:
        """
        The version and level of the symbol, such as ``"M1"`` or ``"M3-L"``.
        """
        version = self.version
        symbol_for(version, self.error_correction)
        return symbol_name(version, level_for(version, self.error_correction))

    def clear(self) -> None:
        super().clear()
        # QRData to keep as they are, and bytes to split (as _AddedData has).
        self._items: list[util.QRData | bytes] = []
        # A copy of data_list as it was last set here.
        self._chunks: list[util.QRData] = []

    def _sync_items(self) -> None:
        """
        Start again from ``data_list`` if something else has changed it.
        """
        if self.data_list != self._chunks:
            self._items = list(self.data_list)

    def _chunks_for(self, version: int) -> list[util.QRData]:
        """
        The data as chunks for this version, split into the modes it has to
        take the fewest bits.
        """
        mode_sizes = MODE_SIZES[version]
        header = {
            mode: (version - 1 + size) * 6
            for mode, size in mode_sizes.items()
            if mode in util._SIXTH_BITS
        }
        chunks = []
        for item in self._items:
            if isinstance(item, util.QRData):
                chunks.append(item)
            elif not item:
                continue
            elif len(item) > _MOST_CHARS or util.optimal_mode(item) not in mode_sizes:
                # Which the version can't hold, as writing it will say.
                chunks.append(util.QRData(item, check_data=False))
            else:
                chunks.extend(util._optimal_chunks(item, header))
        return chunks

    def _keep_chunks(self, chunks: list[util.QRData]) -> None:
        self._chunks = list(chunks)
        self.data_list = chunks

    def add_data(self, data: Any, optimize: bool | int = True) -> None:
        """
        Add data to this Micro QR Code.

        :param optimize: Split the data into the chunks of numeric,
            alphanumeric and byte data which make the smallest symbol. Set to
            ``0`` or ``False`` to encode it as a single chunk.
        """
        self._sync_items()
        if isinstance(data, util.QRData):
            self._items.append(data)
        elif optimize:
            self._items.append(util.to_bytestring(data))
        else:
            self._items.append(util.QRData(data))
        # M4 has every mode, so will do until the version is known.
        self._keep_chunks(self._chunks_for(self._requested_version or 4))
        self.data_cache = None

    def best_fit(self, start: int | None = None) -> int:
        """
        Find the smallest version (from ``start``) which fits the data and has
        the error correction level.
        """
        if start is None:
            start = 1
        check_version(start)
        self._sync_items()

        reason = ""
        for version in range(start, 5):
            level = level_for(version, self.error_correction)
            symbol = SYMBOLS.get((version, level))
            if symbol is None:
                continue
            chunks = self._chunks_for(version)
            buffer = util.BitBuffer()
            try:
                write_data_list(buffer, chunks, version)
            except exceptions.DataOverflowError as e:
                reason = str(e)
                continue
            if len(buffer) <= symbol.data_bits:
                self._keep_chunks(chunks)
                self._set_version(version)
                return version
            reason = (
                f"Data size ({len(buffer)} bits) > size available in version "
                f"{symbol_name(version, level)} ({symbol.data_bits} bits)"
            )
        # Every level is one that M4 has, so there is always a reason.
        raise exceptions.DataOverflowError(
            f"Data too large for a Micro QR code at this error correction level. {reason}"
        )

    def make_image(self, image_factory=None, **kwargs):
        """
        Make an image from the Micro QR Code data.

        If the data has not been compiled yet, make it first.

        The modules (``body``) and the centre of the finder pattern
        (``eye_center``) can be styled, but not its frame (``eye``): a scanner
        finds and squares up a Micro QR Code by the outline of that one
        pattern, so one with rounded or cut off corners often can't be read.
        """
        for option in ("eye", "eye_drawer"):
            if kwargs.get(option) not in (None, "square"):
                raise ValueError(
                    f"A Micro QR Code can't have a styled eye frame ({option}), "
                    "as scanners find it by the outline of its one finder "
                    "pattern. Use eye_center and body to style it."
                )
        # Its one finder pattern, where the image factories expect three.
        return super().make_image(image_factory, qrcode_eyes=((0, 0),), **kwargs)

    def makeImpl(self, test, mask_pattern):
        check_mask_pattern(mask_pattern)
        version = self.version
        # Checks that the version has the level.
        symbol_for(version, self.error_correction)
        self.modules_count = version * 2 + 9
        self._setup_blank()
        self.setup_type_info(test, mask_pattern)

        if self.data_cache is None:
            # Split for this version, as it may not be the one last split for.
            self._sync_items()
            self._keep_chunks(self._chunks_for(version))
            self.data_cache = create_data(
                version, self.error_correction, self.data_list
            )
        self.map_data(self.data_cache, mask_pattern)

    def _setup_blank(self):
        self.modules = [[None] * self.modules_count for i in range(self.modules_count)]
        self.setup_position_probe_pattern(0, 0)
        self.setup_timing_pattern()

    def setup_position_probe_pattern(self, row, col):
        _setup_position_probe_pattern(self.modules, self.modules_count, row, col)

    def setup_timing_pattern(self):
        # Along the top and left edges, from the finder pattern's separator.
        for i in range(8, self.modules_count):
            self.modules[0][i] = self.modules[i][0] = i % 2 == 0

    def setup_position_adjust_pattern(self):
        """
        A Micro QR Code has no alignment patterns.
        """

    def setup_type_number(self, test):
        """
        A Micro QR Code has no version information.
        """

    def setup_type_info(self, test, mask_pattern):
        symbol = symbol_for(self.version, self.error_correction)
        bits = BCH_format_info(symbol.number, mask_pattern)

        # Once only, around the finder pattern: down beside it from the least
        # significant bit, then back along beneath it (Figure 26).
        for i in range(15):
            mod = not test and ((bits >> i) & 1) == 1
            if i < 8:
                self.modules[i + 1][8] = mod
            else:
                self.modules[8][15 - i] = mod

    def best_mask_pattern(self) -> int:
        """
        Find the mask pattern with the highest score.
        """
        best_score = -1
        pattern = 0

        for i in range(len(MASK_PATTERNS)):
            self.makeImpl(False, i)
            score = mask_score(self.modules)
            if score > best_score:
                best_score = score
                pattern = i

        return pattern

    def map_data(self, data, mask_pattern):
        mask_func = util.mask_func(MASK_PATTERNS[mask_pattern])
        modules = self.modules
        count = self.modules_count
        symbol = symbol_for(self.version, self.error_correction)

        # The data codewords less the bits which a four bit final one lacks,
        # then the error correction codewords.
        digits = "".join([f"{codeword & 0xFF:08b}" for codeword in data])
        data_count = (symbol.data_bits + 7) // 8
        digits = digits[: symbol.data_bits] + digits[data_count * 8 :]

        # Two columns at a time from the right, up then down in turn. There is
        # no timing pattern to step over, as a QR Code has, since it is in
        # the column left over at the left edge.
        places = []
        row_range = range(count - 1, -1, -1)
        for right in range(count - 1, 0, -2):
            for row in row_range:
                for col in (right, right - 1):
                    if modules[row][col] is None:
                        places.append((row, col))
            row_range = row_range[::-1]

        # Zeros fill any modules left over. A module is dark where its bit and
        # the mask differ.
        digits = digits[: len(places)].ljust(len(places), "0")
        for (row, col), digit in zip(places, digits, strict=True):
            modules[row][col] = (digit == "1") != mask_func(row, col)
