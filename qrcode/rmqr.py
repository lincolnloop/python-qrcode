"""
rMQR Code: the 32 rectangular symbols (R7x43 to R17x139) of ISO/IEC 23941.

An rMQR Code (Rectangular Micro QR Code) is a strip from 7 to 17 modules high
and 27 to 139 wide. It has one finder pattern, at the top left, a smaller
finder sub-pattern at the bottom right, timing patterns along all four edges
and a quiet zone of two modules. There are two error correction levels (M and
H), one mask pattern, and two copies of the format information, which says
which version and level it is.

The tables here are those of ISO/IEC 23941:2022 as nine open source
implementations have them (the standard itself wasn't to hand), where they
differ taking the values which Zint cites the standard's tables for and which
Denso Wave's own sample symbols bear out.
"""

from __future__ import annotations

from functools import cache
from typing import Any, NamedTuple

from qrcode import constants, util
from qrcode._symbols import VersionChunksQRCode
from qrcode.base import RSBlock
from qrcode.image.styles.colormasks import SolidFillColorMask
from qrcode.main import (
    DataPlacement,
    GenericImage,
    Walk,
    _codeword_bits,
    _parse_level,
    _place_data,
    _placement_of,
    _setup_position_probe_pattern,
)


class Version(NamedTuple):
    """
    A version of an rMQR Code, as ``VERSIONS`` has them by name. Its ``name``,
    ``height`` and ``width`` are public; the other fields are the tables of
    the standard and are internal, so may change.
    """

    # The version indicator, which the format information holds: the place of
    # the version in the order of Table 1.
    indicator: int
    # The rows and the columns of modules (Table 1).
    height: int
    width: int
    # The codewords, of data and of error correction together (Table 1).
    total: int
    # The data codewords at level M and at level H (Table 6).
    data: tuple[int, int]
    # The error correction blocks at level M and at level H (Table 8).
    blocks: tuple[int, int]
    # The bits of the character count indicator of each mode (Table 3).
    mode_sizes: dict[int, int]

    @property
    def name(self) -> str:
        return f"R{self.height}x{self.width}"


# The mode indicators, which are three bits.
MODE_INDICATORS = {
    util.MODE_NUMBER: 1,
    util.MODE_ALPHA_NUM: 2,
    util.MODE_8BIT_BYTE: 3,
    util.MODE_KANJI: 4,
}


def _versions():
    rows = (
        # height, width, total, data (M, H), blocks (M, H), then the bits of
        # the count of numeric, alphanumeric, byte and kanji characters.
        (7, 43, 13, (6, 3), (1, 1), (4, 3, 3, 2)),
        (7, 59, 21, (12, 7), (1, 1), (5, 5, 4, 3)),
        (7, 77, 32, (20, 10), (1, 1), (6, 5, 5, 4)),
        (7, 99, 44, (28, 14), (1, 1), (7, 6, 5, 5)),
        (7, 139, 68, (44, 24), (1, 2), (7, 6, 6, 5)),
        (9, 43, 21, (12, 7), (1, 1), (5, 5, 4, 3)),
        (9, 59, 33, (21, 11), (1, 1), (6, 5, 5, 4)),
        (9, 77, 49, (31, 17), (1, 2), (7, 6, 5, 5)),
        (9, 99, 66, (42, 22), (1, 2), (7, 6, 6, 5)),
        (9, 139, 99, (63, 33), (2, 3), (8, 7, 6, 6)),
        (11, 27, 15, (7, 5), (1, 1), (4, 4, 3, 2)),
        (11, 43, 31, (19, 11), (1, 1), (6, 5, 5, 4)),
        (11, 59, 47, (31, 15), (1, 2), (7, 6, 5, 5)),
        (11, 77, 67, (43, 23), (1, 2), (7, 6, 6, 5)),
        (11, 99, 89, (57, 29), (2, 2), (8, 7, 6, 6)),
        (11, 139, 132, (84, 42), (2, 3), (8, 7, 7, 6)),
        (13, 27, 21, (12, 7), (1, 1), (5, 5, 4, 3)),
        (13, 43, 41, (27, 13), (1, 1), (6, 6, 5, 5)),
        (13, 59, 60, (38, 20), (1, 2), (7, 6, 6, 5)),
        (13, 77, 85, (53, 29), (2, 2), (7, 7, 6, 6)),
        (13, 99, 113, (73, 35), (2, 3), (8, 7, 7, 6)),
        (13, 139, 166, (106, 54), (3, 4), (8, 8, 7, 7)),
        (15, 43, 51, (33, 15), (1, 2), (7, 6, 6, 5)),
        (15, 59, 74, (48, 26), (1, 2), (7, 7, 6, 5)),
        (15, 77, 103, (67, 31), (2, 3), (8, 7, 7, 6)),
        (15, 99, 136, (88, 48), (2, 4), (8, 7, 7, 6)),
        (15, 139, 199, (127, 69), (3, 5), (9, 8, 7, 7)),
        (17, 43, 61, (39, 21), (1, 2), (7, 6, 6, 5)),
        (17, 59, 88, (56, 28), (2, 2), (8, 7, 6, 6)),
        (17, 77, 122, (78, 38), (2, 3), (8, 7, 7, 6)),
        (17, 99, 160, (100, 56), (3, 4), (8, 8, 7, 6)),
        (17, 139, 232, (152, 76), (4, 6), (9, 8, 8, 7)),
    )
    for indicator, (*sizes, counts) in enumerate(rows):
        version = Version(
            indicator, *sizes, dict(zip(MODE_INDICATORS, counts, strict=True))
        )
        yield version.name, version


# By name, such as "R13x43", in the order of Table 1.
VERSIONS: dict[str, Version] = dict(_versions())

HEIGHTS = (7, 9, 11, 13, 15, 17)

# The columns of the centre modules of the alignment patterns, by the width
# of the symbol (Table D.1).
ALIGNMENT_COLUMNS: dict[int, tuple[int, ...]] = {
    27: (),
    43: (21,),
    59: (19, 39),
    77: (25, 51),
    99: (23, 49, 75),
    139: (27, 55, 83, 111),
}

# The one mask pattern, as the QR Code pattern it is (7.8.2).
MASK_PATTERN = 4

# What the format information is XORed with: the copy beside the finder
# pattern, and the copy beside the finder sub-pattern (7.9).
FORMAT_MASK_FINDER = 0b011111101010110010
FORMAT_MASK_SUB_FINDER = 0b100000101001111011

# The most characters any rMQR Code holds (361 digits in R17x139-M). Longer
# data isn't split, as however it is split it won't fit.
_MOST_CHARS = 361

_LEVEL_NAMES = {constants.ERROR_CORRECT_M: "M", constants.ERROR_CORRECT_H: "H"}
_LEVELS = {name: level for level, name in _LEVEL_NAMES.items()}

# What best_fit() makes the smallest, as the order to try the versions in.
STRATEGIES = {
    # The area, and of two with the same area (R7x99 and R9x77) the narrower.
    "area": lambda version: (version.height * version.width, version.width),
    "width": lambda version: (version.width, version.height),
}


def _check_version(version) -> str:
    """
    Return the name of a version as ``VERSIONS`` has it, given its name in
    either case, or raise an error if it isn't one.
    """
    if not isinstance(version, str):
        raise TypeError(
            f"Invalid rMQR version (was {type(version)}, expected a name such "
            'as "R13x43")'
        )
    name = version.upper().replace("X", "x")
    if name not in VERSIONS:
        raise ValueError(
            f"Invalid rMQR version (was {version!r}, expected one of "
            f"{', '.join(VERSIONS)})"
        )
    return name


def _check_mask_pattern(mask_pattern):
    if mask_pattern is not None:
        raise ValueError(
            "An rMQR Code has only one mask pattern, so there is none to "
            f"choose (mask_pattern was {mask_pattern!r})"
        )


def _check_height(height):
    if height is not None and height not in HEIGHTS:
        raise ValueError(
            f"Invalid rMQR height (was {height!r}, expected None or one of "
            f"{', '.join(map(str, HEIGHTS))})"
        )


def _check_height_of_version(version: str | None, height: int | None) -> None:
    """
    Raise an error if a version which is asked for and a height which is
    asked for don't agree.
    """
    if version is not None and height not in (None, VERSIONS[version].height):
        raise ValueError(
            f"rMQR version {version} doesn't have the height asked for ({height})"
        )


def _check_strategy(strategy):
    if not isinstance(strategy, str) or strategy not in STRATEGIES:
        raise ValueError(
            f"Invalid rMQR strategy (was {strategy!r}, expected one of "
            f"{', '.join(map(repr, STRATEGIES))})"
        )


def _parse_error_correction(error_correction) -> int:
    return _parse_level(
        error_correction,
        _LEVELS,
        _LEVEL_NAMES,
        "Invalid rMQR error correction level (was {!r}, "
        "expected 'M', 'H' or the constants for them: there is no level L or Q)",
    )


def _symbol_name(version: str, error_correction: int) -> str:
    return f"{version}-{_LEVEL_NAMES[error_correction]}"


def _level_index(error_correction: int) -> int:
    """
    Where the tables have the level: 0 for M and 1 for H.
    """
    return int(error_correction == constants.ERROR_CORRECT_H)


def data_count(version: Version, error_correction: int) -> int:
    """
    The data codewords of a version at an error correction level.
    """
    return version.data[_level_index(error_correction)]


def rs_blocks(version: Version, error_correction: int) -> list[RSBlock]:
    """
    The error correction blocks of a version at a level. Each has the same
    number of error correction codewords, and where the data codewords don't
    divide evenly between them, the later blocks have one more.
    """
    count = version.blocks[_level_index(error_correction)]
    codewords = data_count(version, error_correction)
    data, longer = divmod(codewords, count)
    ec_count = (version.total - codewords) // count
    return [
        RSBlock(data + ec_count + (i >= count - longer), data + (i >= count - longer))
        for i in range(count)
    ]


def BCH_format_info(version: Version, error_correction: int) -> tuple[int, int]:
    """
    The 18 bits of format information, as its two copies: the version
    indicator, a bit for level H and the BCH code which the version
    information of a QR Code has, each copy with a mask of its own.
    """
    data = version.indicator | _level_index(error_correction) << 5
    bits = util.BCH_type_number(data)
    return bits ^ FORMAT_MASK_FINDER, bits ^ FORMAT_MASK_SUB_FINDER


def write_data_list(buffer: util.BitBuffer, data_list, version: Version) -> None:
    """
    Write each chunk of data to the buffer: its mode, its length in the bits
    which this version takes for that mode, then the data.
    """
    util._write_chunks(
        buffer,
        data_list,
        version.mode_sizes,
        MODE_INDICATORS,
        3,
        f"rMQR version {version.name}",
    )


def create_data(version: Version, error_correction: int, data_list) -> list[int]:
    """
    Return the codewords of the symbol: the data codewords of each block in
    turn, then the error correction codewords likewise.
    """
    buffer = util.BitBuffer()
    write_data_list(buffer, data_list, version)
    # Terminated by three zeros, or as many as there is room for.
    util._pad_buffer(buffer, data_count(version, error_correction) * 8, 3)

    return util.create_bytes(buffer, rs_blocks(version, error_correction))


def make(
    data: Any,
    *,
    version: str | None = None,
    error_correction: int | str = constants.ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 2,
    image_factory=None,
    height: int | None = None,
    strategy: str = "area",
    optimize: bool | int = True,
    **image_kwargs: Any,
):
    """
    Make an image of an rMQR Code, as ``qrcode.make()`` does of a QR Code.
    """
    if data is None:
        raise TypeError("data must not be None")
    qr: RMQRCode = RMQRCode(
        version=version,
        error_correction=error_correction,
        box_size=box_size,
        border=border,
        image_factory=image_factory,
        height=height,
        strategy=strategy,
    )
    qr.add_data(data, optimize=optimize)
    return qr.make_image(**image_kwargs)


def _walk(width: int, height: int) -> Walk:
    """
    Two columns at a time from the right, from the pair beside the timing
    pattern in the column left over at the right edge. Every pair of columns
    is used, to the last at the left edge.
    """
    return width, height, width - 2, 0


@cache
def _placement(name: str) -> DataPlacement:
    """
    Where the data goes in a version: see ``main._data_placement``.
    """
    qr = RMQRCode(version=name)
    qr._setup_blank()
    qr.setup_type_info(False, 0)
    modules = qr.modules
    return _placement_of(modules, _walk(len(modules[0]), len(modules)))


@cache
def _candidates(strategy: str, height: int | None, start: str | None, level: int):
    """Order the eligible sizes once for each combination of fit options."""
    least = VERSIONS[start] if start is not None else None
    versions = (
        v
        for v in VERSIONS.values()
        if (height is None or v.height == height)
        and (least is None or (v.height >= least.height and v.width >= least.width))
    )
    return tuple(
        (v.name, _symbol_name(v.name, level), data_count(v, level) * 8)
        for v in sorted(versions, key=STRATEGIES[strategy])
    )


class RMQRCode(VersionChunksQRCode[GenericImage]):
    """
    An rMQR Code (Rectangular Micro QR Code), made in the same way as a
    ``QRCode``.

    :param version: The name of a version, from ``"R7x43"`` to ``"R17x139"``
        (R, the rows of modules, x, the columns), or ``None`` for the best
        fit for the data. ``rmqr.VERSIONS`` has them all. Its height must be
        the ``height`` if there is one, or a ``ValueError`` is raised.
    :param error_correction: M or H. There is no level L or Q.
    :param border: The quiet zone, which is two modules for an rMQR Code.
    :param height: The rows of modules (7, 9, 11, 13, 15 or 17) of the version
        which is fitted to the data, or ``None`` for any.
    :param strategy: What the version fitted to the data has the least of:
        ``"area"`` (the default) or ``"width"``.

    There is one mask pattern, so none to choose. ``modules_count`` is the
    columns of the matrix and ``modules_height`` its rows.

    The modules (``body``), the centre of the finder pattern (``eye_center``)
    and the colors of its image can be styled. Its frame (``eye``) can't, as a
    scanner finds the symbol by the outline of its one finder pattern. Nor can
    it have a gradient, an image mask or an embedded image, which aren't
    supported yet for an rMQR Code.
    """

    _check_mask_pattern = staticmethod(_check_mask_pattern)
    # Every version has every mode, and this one the longest lengths.
    _any_version = "R17x139"
    _title = "An rMQR Code"
    _most_chars = _MOST_CHARS
    _version: str | None = None  # type: ignore[assignment]
    _requested_version: str | None = None  # type: ignore[assignment]

    def __init__(
        self,
        version: str | None = None,
        error_correction: int | str = constants.ERROR_CORRECT_M,
        box_size: int = 10,
        border: int = 2,
        image_factory: type[GenericImage] | str | None = None,
        *,
        height: int | None = None,
        strategy: str = "area",
    ) -> None:
        self.height = height
        self.strategy = strategy
        super().__init__(
            # The version property below takes a name, which QRCode's hints don't.
            version=version,  # type: ignore[arg-type]
            error_correction=error_correction,
            box_size=box_size,
            border=border,
            image_factory=image_factory,  # type: ignore[arg-type]
        )

    @property
    def version(self) -> str:  # type: ignore[override]
        """
        The name of the version, such as ``"R13x43"``: the one asked for, or
        else the best fit for the data.
        """
        self._sync_items()
        if self._version is None:
            self.best_fit()
        return self._version  # type: ignore[return-value]

    @version.setter
    def version(self, value: str | None) -> None:
        if value is not None:
            value = self._parse_version(value)
        self._requested_version = value
        self._set_version(value)  # type: ignore[arg-type]

    @property
    def error_correction(self) -> int:
        return self._error_correction

    @error_correction.setter
    def error_correction(self, value: int | str) -> None:
        self._set_fit_option("_error_correction", _parse_error_correction(value))

    @property
    def height(self) -> int | None:
        """
        The rows of modules which the version fitted to the data is to have.
        It can't differ from the height of a version which was asked for.
        """
        return self._height

    @height.setter
    def height(self, value: int | None) -> None:
        _check_height(value)
        _check_height_of_version(self._requested_version, value)
        self._set_fit_option("_height", value)

    @property
    def strategy(self) -> str:
        """
        What the version fitted to the data has the least of.
        """
        return self._strategy

    @strategy.setter
    def strategy(self, value: str) -> None:
        _check_strategy(value)
        self._set_fit_option("_strategy", value)

    def _set_fit_option(self, name: str, value) -> None:
        if value != getattr(self, name, value):
            self.data_cache = None
            # The version fitted to the data before may not be the fit now.
            self._set_version(self._requested_version)  # type: ignore[arg-type]
        setattr(self, name, value)

    @property
    def symbol_name(self) -> str:
        """
        The version and level of the symbol, such as ``"R13x43-M"``.
        """
        return _symbol_name(self.version, self.error_correction)

    @property
    def modules_height(self) -> int:
        return VERSIONS[self.version].height if self.modules_count else 0

    def _count_sizes(self, version: str) -> tuple[dict[int, int], int]:
        return VERSIONS[version].mode_sizes, 3

    def _write_chunks(self, buffer, chunks, version: str) -> None:
        write_data_list(buffer, chunks, VERSIONS[version])

    def _create_data(self, version: str) -> list[int]:
        return create_data(VERSIONS[version], self.error_correction, self.data_list)

    def _fit_start(self):
        # A wider fit can be shorter. Only a caller-specified version
        # constrains both dimensions.
        return self._requested_version

    def best_fit(self, start: str | None = None) -> str:  # type: ignore[override]
        """
        Find the version which fits the data and is the smallest by the
        ``strategy``, of those with the ``height`` if there is one.

        :param start: The name of a version which the fit is to be at least
            as high and as wide as.
        """
        if start is not None:
            start = _check_version(start)
            _check_height_of_version(start, self.height)
        candidates = _candidates(
            self.strategy, self.height, start, self.error_correction
        )
        # The last of them holds the most: R17x139 if it is not left out by the
        # height, and otherwise the widest of that height.
        return self._best_of(
            candidates,
            "an rMQR code" + (f" of height {self.height}" if self.height else ""),
        )  # type: ignore[return-value]

    def _parse_version(self, version: str) -> str:
        version = _check_version(version)
        _check_height_of_version(version, self.height)
        return version

    def _largest_version(self):
        # The last holds the most of those of the height, as in best_fit().
        return _candidates(self.strategy, self.height, None, self.error_correction)[-1][
            0
        ]

    def _bit_limit(self, version: str) -> int:
        return data_count(VERSIONS[version], self.error_correction) * 8

    def best_mask_pattern(self) -> int:
        """
        An rMQR Code has one mask pattern.
        """
        return 0

    def _image_kwargs(self) -> dict[str, Any]:
        # Its rows, where the image factories expect as many as it has columns.
        return {**super()._image_kwargs(), "qrcode_height": self.modules_height}

    def _check_image_options(self, options: dict[str, Any]) -> None:
        super()._check_image_options(options)
        for option in ("embedded_image", "embedded_image_path"):
            if options.get(option) is not None:
                raise ValueError(
                    f"{self._title} can't have an embedded image ({option}): "
                    "it is only placed on a square code, and would cover "
                    "most of the rows of a symbol this low."
                )
        if options.get("alignment") not in (None, "body"):
            raise ValueError(
                f"{self._title} can't have an alignment style yet: its "
                "alignment patterns are drawn with the body shape."
            )
        color_mask = options.get("color_mask")
        if color_mask is not None and not isinstance(color_mask, SolidFillColorMask):
            raise ValueError(
                f"{self._title} can't have a {type(color_mask).__name__}: "
                "gradients and image masks aren't supported yet for an "
                "rMQR Code. "
                "Use fill_color and back_color (or a SolidFillColorMask)."
            )

    def makeImpl(self, test, mask_pattern):
        version = VERSIONS[self.version]
        self.modules_count = version.width
        self._setup_blank()
        self.setup_type_info(test, mask_pattern)

        self._compile_data(version.name)
        self.map_data(self.data_cache, mask_pattern)

    def _setup_blank(self):
        version = VERSIONS[self.version]
        self.modules = [[None] * version.width for i in range(version.height)]
        self.setup_timing_pattern()
        self.setup_position_adjust_pattern()
        self.setup_finder_sub_pattern()
        self.setup_corner_finder_patterns()
        # Last, as its separator is where the bottom left corner finder
        # pattern of a symbol 9 modules high would be.
        self.setup_position_probe_pattern(0, 0)

    def setup_position_probe_pattern(self, row, col):
        # The finder pattern, with a separator to its right, and beneath it
        # in a symbol which has a row there besides the timing pattern.
        modules = self.modules
        _setup_position_probe_pattern(modules, len(modules[0]), row, col, len(modules))

    def setup_finder_sub_pattern(self):
        # In the bottom right corner: five modules square, with one in the
        # middle.
        for row in self.modules[-5:]:
            row[-5:] = [True] * 5
        for row in self.modules[-4:-1]:
            row[-4:-1] = [False] * 3
        self.modules[-3][-3] = True

    def setup_corner_finder_patterns(self):
        # In the other two corners: three dark modules around a light one,
        # the dark one in the corner itself being part of a timing pattern.
        modules = self.modules
        modules[-2][0] = modules[-1][1] = True
        modules[-2][1] = False
        modules[0][-2] = modules[1][-1] = True
        modules[1][-2] = False

    def setup_timing_pattern(self):
        # Along all four edges.
        modules = self.modules
        for col in range(len(modules[0])):
            modules[0][col] = modules[-1][col] = col % 2 == 0
        for row in range(len(modules)):
            modules[row][0] = modules[row][-1] = row % 2 == 0

    def setup_position_adjust_pattern(self):
        # Each alignment pattern is a timing pattern down the symbol, between
        # a square at the top and one at the bottom: three dark modules each
        # way around a light one.
        modules = self.modules
        for col in ALIGNMENT_COLUMNS[len(modules[0])]:
            for row in range(len(modules)):
                modules[row][col] = row % 2 == 0
            for row in (0, 1, 2, -3, -2, -1):
                modules[row][col - 1] = modules[row][col + 1] = True

    def setup_type_number(self, test):
        """
        An rMQR Code has no version information: the format information
        has its version.
        """

    def setup_type_info(self, test, mask_pattern):
        modules = self.modules
        finder, sub_finder = BCH_format_info(
            VERSIONS[self.version], self.error_correction
        )
        # Each copy from its least significant bit: five modules down, then
        # the five to their right, then five more. The last three bits are
        # down from the top of the next column beside the finder pattern, and
        # along the top of the finder sub-pattern.
        height, width = len(modules), len(modules[0])
        for i in range(18):
            modules[1 + i % 5][8 + i // 5] = not test and (finder >> i) & 1 == 1
            mod = not test and (sub_finder >> i) & 1 == 1
            if i < 15:
                modules[height - 6 + i % 5][width - 8 + i // 5] = mod
            else:
                modules[height - 6][width - 20 + i] = mod

    def map_data(self, data, mask_pattern):
        modules = self.modules
        _place_data(
            modules,
            _placement(self.version),
            _walk(len(modules[0]), len(modules)),
            MASK_PATTERN,
            _codeword_bits(data),
            len(data) * 8,
            subclass=type(self) is not RMQRCode,
        )
