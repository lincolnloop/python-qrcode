from __future__ import annotations

import sys
import warnings
from bisect import bisect_left
from functools import cache, lru_cache
from itertools import groupby
from struct import Struct
from typing import TYPE_CHECKING, Any, Generic, NamedTuple, TypeVar, cast, overload

from qrcode import constants, exceptions, util
from qrcode.image import resolve_factory
from qrcode.image.base import MAX_MODULES, BaseImage, _external_stacklevel
from qrcode.image.pure import PngImage
from qrcode.image.text import TextImage

if TYPE_CHECKING:
    from collections.abc import Iterator

ModulesType = list[list[bool | None]]
# Pattern writers also fill a private byte template with 0, 1 and 2 (unset).
_ModuleGrid = ModulesType | list[bytearray]
_UNSET = 2
# Cache modules generated just based on the QR Code version
precomputed_qr_blanks: dict[int, ModulesType] = {}
# The methods which set the patterns of a blank, and can be overridden.
_BLANK_METHODS = (
    "_setup_blank",
    "setup_position_probe_pattern",
    "setup_position_adjust_pattern",
    "setup_timing_pattern",
)
# The row of each data module in placement order, the column of each, the number
# of data modules in each row of the matrix, and (by mask pattern) the mask for
# those modules as the bits of an integer.
DataPlacement = tuple[bytes, bytes, list[int], dict[int, int]]
# What _data_modules() takes after the matrix: its columns and rows, the column
# which the placement starts at, and where there is a vertical timing pattern.
Walk = tuple[int, int, int, int]
_data_placements: dict[int, DataPlacement] = {}


@overload
def make(
    data: Any,
    *,
    version: int | None = None,
    error_correction: int | str = constants.ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: type[GenericImageLocal],
    mask_pattern: int | None = None,
    optimize: bool | int = True,
    **image_kwargs: Any,
) -> GenericImageLocal: ...


@overload
def make(
    data: Any,
    *,
    version: int | None = None,
    error_correction: int | str = constants.ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: str | None = None,
    mask_pattern: int | None = None,
    optimize: bool | int = True,
    **image_kwargs: Any,
) -> BaseImage: ...


def make(
    data: Any,
    *,
    version: int | None = None,
    error_correction: int | str = constants.ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: type[BaseImage] | str | None = None,
    mask_pattern: int | None = None,
    optimize: bool | int = True,
    **image_kwargs: Any,
) -> BaseImage:
    if data is None:
        raise TypeError("data must not be None")
    qr = QRCode(
        version=version,
        error_correction=error_correction,
        box_size=box_size,
        border=border,
        image_factory=image_factory,
        mask_pattern=mask_pattern,
    )
    qr.add_data(data, optimize=optimize)
    return qr.make_image(**image_kwargs)


def _check_box_size(size):
    if int(size) <= 0:
        raise ValueError(f"Invalid box size (was {size}, expected larger than 0)")


def _check_border(size):
    # int() truncates toward zero, so a border of -0.5 would become 0 and
    # slip past a check on the truncated value; check the value itself too.
    # A size which cannot be compared with 0 (such as a string) is left to
    # the int() check, which is what has always accepted or rejected it.
    try:
        negative = size < 0
    except TypeError:
        negative = False
    if negative or int(size) < 0:
        raise ValueError(
            f"Invalid border value (was {size}, expected 0 or larger than that)"
        )


_ERROR_CORRECTION_LEVELS = (
    constants.ERROR_CORRECT_L,
    constants.ERROR_CORRECT_M,
    constants.ERROR_CORRECT_Q,
    constants.ERROR_CORRECT_H,
)
_ERROR_CORRECTION_NAMES = {
    "L": constants.ERROR_CORRECT_L,
    "M": constants.ERROR_CORRECT_M,
    "Q": constants.ERROR_CORRECT_Q,
    "H": constants.ERROR_CORRECT_H,
}


def _check_mask_pattern(mask_pattern):
    if mask_pattern is None:
        return
    if not isinstance(mask_pattern, int):
        raise TypeError(
            f"Invalid mask pattern (was {type(mask_pattern)}, expected int)"
        )
    if mask_pattern < 0 or mask_pattern > 7:
        raise ValueError(f"Invalid mask pattern (was {mask_pattern}, expected 0 to 7)")


def _parse_level(value, names: dict[str, int], levels, message: str) -> int:
    """
    The error correction level which ``value`` is, as the name of one (in any
    case) in ``names`` or as one of ``levels`` itself. Anything else is a
    ``ValueError`` with the ``message``, formatted with the repr of ``value``.
    """
    if isinstance(value, str):
        level = names.get(value.upper())
        if level is not None:
            return level
    elif isinstance(value, int) and not isinstance(value, bool) and value in levels:
        return value
    raise ValueError(message.format(value))


def _parse_error_correction(error_correction) -> int:
    return _parse_level(
        error_correction,
        _ERROR_CORRECTION_NAMES,
        _ERROR_CORRECTION_LEVELS,
        "Invalid error correction level (was {!r}, expected "
        "one of 'L', 'M', 'Q', 'H' or the ERROR_CORRECT_* constants)",
    )


def copy_2d_array(x):
    return [row[:] for row in x]


# The patterns which every code of a version has, and the format and version
# information, set on a matrix of modules. QRCode's setup_*() methods call
# these on its own matrix, and can be overridden. Each takes the size of the
# code (modules_count) rather than taking it from the matrix, which a subclass
# may have made larger.


def _setup_position_probe_pattern(
    modules: _ModuleGrid,
    count: int,
    row: int,
    col: int,
    height: int | None = None,
) -> None:
    # The rows are as many as the columns (``count``) unless ``height`` says.
    if height is None:
        height = count
    for r in range(-1, 8):
        if row + r <= -1 or height <= row + r:
            continue

        for c in range(-1, 8):
            if col + c <= -1 or count <= col + c:
                continue

            modules[row + r][col + c] = (
                (0 <= r <= 6 and c in {0, 6})
                or (0 <= c <= 6 and r in {0, 6})
                or (2 <= r <= 4 and 2 <= c <= 4)
            )


def _setup_timing_pattern(
    modules: _ModuleGrid, count: int, unset: int | None = None
) -> None:
    for i in range(8, count - 8):
        if modules[i][6] == unset:
            modules[i][6] = i % 2 == 0
        if modules[6][i] == unset:
            modules[6][i] = i % 2 == 0


def _setup_position_adjust_pattern(
    modules: _ModuleGrid, version: int, unset: int | None = None
) -> None:
    pos = util.pattern_position(version)

    for row in pos:
        for col in pos:
            if modules[row][col] != unset:
                continue

            for r in range(-2, 3):
                for c in range(-2, 3):
                    modules[row + r][col + c] = (
                        r in (-2, 2) or c in (-2, 2) or (r == 0 and c == 0)
                    )


def _setup_type_number(
    modules: _ModuleGrid, count: int, version: int, test=False
) -> None:
    bits = util.BCH_type_number(version)

    for i in range(18):
        mod = not test and ((bits >> i) & 1) == 1
        modules[i // 3][i % 3 + count - 8 - 3] = mod
        modules[i % 3 + count - 8 - 3][i // 3] = mod


def _format_positions(count: int) -> Iterator[tuple[int, int]]:
    """Row in column 8 and column in row 8, low format bit first."""
    # Skip the timing patterns at row and column 6.
    for i, row in enumerate((0, 1, 2, 3, 4, 5, 7, 8)):
        yield row, count - 1 - i
    for i, col in enumerate((7, 5, 4, 3, 2, 1, 0)):
        yield count - 7 + i, col


def _setup_type_info(
    modules: _ModuleGrid,
    count: int,
    error_correction: int,
    mask_pattern: int,
    test=False,
) -> None:
    data = (error_correction << 3) | mask_pattern
    bits = util.BCH_type_info(data)

    for i, (row, col) in enumerate(_format_positions(count)):
        mod = not test and ((bits >> i) & 1) == 1
        modules[row][8] = mod
        modules[8][col] = mod

    # fixed module
    modules[count - 8][8] = not test


def _column_pairs(height: int, first: int, timing: int) -> Iterator[tuple[int, range]]:
    rows = range(height - 1, -1, -1)
    for right in range(first, 0, -2):
        yield right - 1 if right <= timing else right, rows
        rows = rows[::-1]


def _data_modules(
    modules: ModulesType, width: int, height: int, first: int, timing: int = 0
) -> tuple[bytes, bytes]:
    """
    Return the row of each unset module, and the column of each, in the order
    that the data is placed: two columns at a time, from the pair with the
    column ``first`` on the right, up then down in turn. A vertical timing
    pattern in column ``timing`` has its own column, so the pairs at or left
    of it are one to the left.
    """
    rows = bytearray()
    cols = bytearray()
    for col, row_range in _column_pairs(height, first, timing):
        for row in row_range:
            this_row = modules[row]
            if this_row[col] is None:
                rows.append(row)
                cols.append(col)
            if this_row[col - 1] is None:
                rows.append(row)
                cols.append(col - 1)

    return bytes(rows), bytes(cols)


def _fill_template(modules: _ModuleGrid, version: int, unset: int | None) -> None:
    """Standard function patterns, with format bits clear and data unset."""
    count = len(modules)
    for row, col in ((0, 0), (count - 7, 0), (0, count - 7)):
        _setup_position_probe_pattern(modules, count, row, col)
    _setup_position_adjust_pattern(modules, version, unset)
    _setup_timing_pattern(modules, count, unset)
    _setup_type_info(modules, count, 0, 0, test=True)
    if version >= 7:
        _setup_type_number(modules, count, version)


def _data_placement(version: int) -> DataPlacement:
    """
    Return where the data goes for a version: the row and the column of each
    data module (as from ``_data_modules``), how many there are in each row of
    the matrix, and somewhere to keep the mask patterns.
    """
    placement = _data_placements.get(version)
    if placement is None:
        # From a matrix of our own, as neither a QRCode's (which a subclass may
        # set differently) nor the cached blank is sure to be the usual one.
        count = version * 4 + 17
        modules: ModulesType = [[None] * count for _ in range(count)]
        _fill_template(modules, version, None)
        placement = _placement_of(modules, _qr_walk(count))
        _data_placements[version] = placement
    return placement


@cache
def _mask_tile(pattern: int) -> bytes:
    # The row periods divide 12 (including 4 for mask 4), the column
    # periods divide 6. Repeat this tile instead of calling mask_func at
    # every module of every version.
    mask = util.mask_func(pattern)
    return bytes(mask(i, j) for i in range(12) for j in range(6))


# The start, stop and step of a destination slice and of its source slice.
# Six signed shorts take 12 bytes per copy. Even version 40 fits, including
# the top padding row and the gaps between lines (178 * 181 < 32768).
_COLUMN_COPY = Struct("6h")


def _column_copies(available: bytes, count: int) -> tuple[bytes, int]:
    """Group the QR walk into vertical stretches of one or two free columns."""
    stride = count + util._GAP
    copies = bytearray()
    offset = 0
    for col, rows in _column_pairs(count, count - 1, 6):
        # A spare zero row at the top lets an upward slice stop just above
        # the first row without Python treating it as a negative index.
        start = (rows.start + 1) * stride + col
        step = rows.step * stride
        # Take the two columns from the availability map in walk order.
        free = zip(
            available[col::stride][:: rows.step],
            available[col - 1 :: stride][:: rows.step],
            strict=True,
        )
        for (right, left), group in groupby(free):
            height = len(list(group))
            stop = start + height * step
            # With both columns free, alternate bits go to the right and
            # left. Beside a reserved column the free one takes every bit.
            width = right + left
            end = offset + height * width
            if right:
                copies += _COLUMN_COPY.pack(start, stop, step, offset, end, width)
            if left:
                copies += _COLUMN_COPY.pack(
                    start - 1, stop - 1, step, offset + right, end, width
                )
            start = stop
            offset = end
    return bytes(copies), offset


class _QRLayout:
    """How to build a standard QR matrix directly in the scorer's row order."""

    def __init__(self, version: int):
        self.count = version * 4 + 17
        blank = bytearray([_UNSET]) * self.count
        modules = [blank.copy() for _ in range(self.count)]
        _fill_template(modules, version, _UNSET)
        # The unset positions are both the cells to fill in the column walk
        # and those to mask afterwards.
        gap = bytes(util._GAP)
        template = gap.join(modules) + gap
        available = template.translate(
            bytes.maketrans(b"\x00\x01\x02", b"\x00\x00\x01")
        )
        self.copies, self.length = _column_copies(available, self.count)
        self.available = int(available.translate(util._BIT_DIGITS), 2)
        self.fixed = int(
            template.translate(bytes.maketrans(b"\x00\x01\x02", b"010")), 2
        )
        self.masks: dict[int, int] = {}
        self.levels = {0: 0}

    def _format(self, level: int, pattern: int) -> int:
        # Pack the two copies of the format word directly. Each row starts
        # at its most significant bit and ends with the scorer's gap.
        stride = self.count + util._GAP

        def module(row: int, col: int) -> int:
            return 1 << ((self.count - row) * stride - 1 - col)

        packed = module(self.count - 8, 8)  # fixed dark module
        bits = util.BCH_type_info((level << 3) | pattern)
        for i, (row, col) in enumerate(_format_positions(self.count)):
            if bits & (1 << i):
                packed |= module(row, 8) | module(8, col)
        return packed

    def mask(self, pattern: int) -> int:
        # Only build the masks that are requested. A fixed mask skips the
        # other seven, as well as their scores.
        if pattern not in self.masks:
            count = self.count
            tile = _mask_tile(pattern)
            lines = [
                (tile[i : i + 6] * (count // 6 + 1))[:count]
                for i in range(0, len(tile), 6)
            ]
            repeated = util._dark_bits((lines * (count // 12 + 1))[:count])
            self.masks[pattern] = (
                (repeated & self.available) | self.fixed | self._format(0, pattern)
            )
        return self.masks[pattern]

    def place(self, data: list[int], level: int) -> int:
        bits = _fit_bits(_codeword_bits(data), 8 * len(data), self.length)
        digits = f"{bits:0{self.length}b}".encode()
        grid = bytearray(b"0") * ((self.count + 1) * (self.count + util._GAP))
        for start, stop, step, first, end, width in _COLUMN_COPY.iter_unpack(
            self.copies
        ):
            grid[start:stop:step] = digits[first:end:width]

        # The format word is a linear BCH code XOR a constant. The bits
        # changed by a correction level are independent of the mask, so
        # apply them once to the data before trying the masks.
        if level not in self.levels:
            self.levels[level] = self._format(level, 0) ^ self._format(0, 0)
        return int(grid, 2) ^ self.levels[level]


# One compact layout per QR version, shared by every correction level.
# No payloads or finished matrices are retained.
@lru_cache(maxsize=40)
def _qr_layout(version: int) -> _QRLayout:
    return _QRLayout(version)


def _qr_walk(count: int) -> Walk:
    return count, count, count - 1, 6


def _placement_of(modules: ModulesType, walk: Walk) -> DataPlacement:
    """
    Where the data goes in a matrix which has its other modules set: see
    ``_data_placement``.
    """
    unset = [row.count(None) for row in modules]
    return (*_data_modules(modules, *walk), unset, {})


def _codeword_bits(data) -> int:
    """
    The codewords, the first being the highest bits, as one integer.
    """
    try:
        codewords = bytes(data)
    except ValueError:
        # Only the low eight bits of each codeword are used.
        codewords = bytes([codeword & 0xFF for codeword in data])
    return int.from_bytes(codewords, "big")


def _fit_bits(bits: int, length: int, count: int) -> int:
    """Fill spare modules with zeros, or drop bits that do not fit."""
    spare = count - length
    return bits << spare if spare >= 0 else bits >> -spare


def _place_data(
    modules: ModulesType,
    placement: DataPlacement,
    walk: Walk,
    mask_pattern: int,
    bits: int,
    length: int,
    subclass: bool,
) -> None:
    """
    Set the unset modules of a matrix to the data (the ``length`` bits which
    are ``bits``), masked with a QR Code mask pattern. ``placement`` is where
    the data goes if the matrix is as it was made for, and otherwise it is
    worked out again by the ``walk`` (something has set other modules, a
    subclass, say). For a ``subclass``, every module is checked: it may have
    moved some along a row, which leaves as many unset.
    """
    mask_func = util.mask_func(mask_pattern)
    rows, cols, unset, masks = placement
    if [row.count(None) for row in modules] != unset or (
        subclass
        and any(
            modules[row][col] is not None for row, col in zip(rows, cols, strict=True)
        )
    ):
        rows, cols = _data_modules(modules, *walk)
        masks = {}
        if not rows:
            return

    mask = masks.get(mask_pattern)
    if mask is None:
        # A bit for each data module, the first to be placed at the top.
        mask = masks[mask_pattern] = int(
            "0"
            + "".join(
                [
                    "1" if mask_func(row, col) else "0"
                    for row, col in zip(rows, cols, strict=True)
                ]
            ),
            2,
        )

    # A module is dark where its bit and the mask differ.
    bits = _fit_bits(bits, length, len(rows)) ^ mask
    digits = f"{bits:0{len(rows)}b}"
    for row, col, digit in zip(rows, cols, digits, strict=True):
        modules[row][col] = digit == "1"


# The bits of data in the largest QR Code, at the lowest error correction.
_MOST_BITS = max(limits[40] for limits in util.BIT_LIMIT_TABLE)


class ActiveWithNeighbors(NamedTuple):
    NW: bool
    N: bool
    NE: bool
    W: bool
    me: bool
    E: bool
    SW: bool
    S: bool
    SE: bool

    def __bool__(self) -> bool:
        return self.me


GenericImage = TypeVar("GenericImage", bound=BaseImage)
GenericImageLocal = TypeVar("GenericImageLocal", bound=BaseImage)


class QRCode(Generic[GenericImage]):
    modules: ModulesType
    _any_version: Any = 1
    _version: int | None = None
    _mask_pattern: int | None = None
    # The mask which the last trial of best_mask_pattern() picked, and its matrix.
    _mask_trial: tuple[int, ModulesType] | None = None
    # The version asked for by the caller, rather than one fitted to the data.
    _requested_version: int | None = None
    # The checks of a version and of a mask pattern, which raise an error for
    # one this kind of code doesn't have.
    _check_version = staticmethod(util.check_version)
    _check_mask_pattern = staticmethod(_check_mask_pattern)

    @overload
    def __init__(
        self: QRCode[GenericImage],
        version: int | None = None,
        error_correction: int | str = constants.ERROR_CORRECT_M,
        box_size: int = 10,
        border: int = 4,
        *,
        image_factory: type[GenericImage],
        mask_pattern: int | None = None,
    ) -> None: ...

    @overload
    def __init__(
        self: QRCode[GenericImage],
        version: int | None,
        error_correction: int | str,
        box_size: int,
        border: int,
        image_factory: type[GenericImage],
        mask_pattern: int | None = None,
    ) -> None: ...

    @overload
    def __init__(
        self: QRCode[BaseImage],
        version: int | None = None,
        error_correction: int | str = constants.ERROR_CORRECT_M,
        box_size: int = 10,
        border: int = 4,
        image_factory: str | None = None,
        mask_pattern: int | None = None,
    ) -> None: ...

    def __init__(
        self,
        version: int | None = None,
        error_correction: int | str = constants.ERROR_CORRECT_M,
        box_size: int = 10,
        border: int = 4,
        image_factory: type[GenericImage] | str | None = None,
        mask_pattern: int | None = None,
    ) -> None:
        _check_box_size(box_size)
        _check_border(border)
        self.version = version
        self.error_correction = error_correction
        self.box_size = int(box_size)
        # Spec says border should be at least four boxes wide, but allow for
        # any (e.g. for producing printable QR codes).
        self.border = int(border)
        self.mask_pattern = mask_pattern
        if image_factory is not None:
            image_factory = resolve_factory(image_factory)
        self.image_factory = image_factory
        # Last, so that subclasses overriding it can use the attributes above.
        self.clear()

    @property
    def version(self) -> int:
        self._sync_items()
        if self._version is None:
            self.best_fit()
        return cast("int", self._version)

    @version.setter
    def version(self, value) -> None:
        if value is not None:
            value = self._parse_version(value)
        self._requested_version = value
        self._set_version(value)

    def _set_version(self, value: int | None) -> None:
        if value != self._version:
            self.data_cache = None
        self._version = value

    @property
    def error_correction(self) -> int:
        return self._error_correction

    @error_correction.setter
    def error_correction(self, value: int | str) -> None:
        value = _parse_error_correction(value)
        if value != getattr(self, "_error_correction", None):
            self.data_cache = None
            # The version fitted to the data at the old level may not suit this one.
            self._set_version(self._requested_version)
        self._error_correction = value

    @property
    def mask_pattern(self) -> int | None:
        return self._mask_pattern

    @mask_pattern.setter
    def mask_pattern(self, pattern: int | None) -> None:
        self._check_mask_pattern(pattern)
        if pattern != self._mask_pattern:
            self.data_cache = None
        self._mask_pattern = pattern

    @property
    def modules_height(self) -> int:
        """
        The rows of the matrix. ``modules_count`` is its columns, and for
        every code but a rectangular one (an rMQR Code) they are the same.
        """
        return self.modules_count

    def clear(self) -> None:
        """
        Reset the internal data.
        """
        self.modules = [[]]
        self.modules_count = 0
        self.data_cache = None
        # Keep unsplit input so each version can choose its cheapest modes.
        self._items: list[util.QRData | bytes] = []
        self._chunks: list[util.QRData] = []
        self._pending_version: int | None = None
        self._chunk_state: list[tuple[util.QRData, int, bytes]] | None = None
        self._min_bits = 0
        self._has_raw_data = False
        self._splits: dict[tuple[int, ...], list[util.QRData]] = {}
        self._version = self._requested_version

    @property
    def data_list(self) -> list[util.QRData]:
        """Current data chunks. Direct edits are treated as fixed input."""
        self._watch_chunks()
        return self._chunks

    @data_list.setter
    def data_list(self, chunks: list[util.QRData]) -> None:
        self._watch_chunks()
        self._chunks = chunks

    def _watch_chunks(self) -> None:
        # Until a caller can edit a chunk, the current split can grow in
        # place without copying and comparing the whole list on each append.
        if self._chunk_state is None:
            if self._pending_version is not None:
                self._keep_chunks(self._chunks_for(self._pending_version))
            self._chunks = list(self._chunks)
            self._chunk_state = self._snapshot()

    def add_data(self, data: Any, optimize: bool | int = True) -> None:
        """
        Add data to this QR Code.

        :param optimize: Split the data into the chunks of numeric,
            alphanumeric and byte data which make the smallest QR Code. Set to
            ``0`` or ``False`` to encode it as a single chunk. (Before 9.0 this
            was the shortest run of characters to split into a chunk; any
            other number now just turns optimizing on.)
        """
        self._sync_items()
        supplied_chunk = isinstance(data, util.QRData)
        if not supplied_chunk:
            data = util.to_bytestring(data) if optimize else util.QRData(data)

        # Separate additions cannot share a segment. Keep the split for
        # these header widths and discard any other trial versions.
        version = self._requested_version or self._any_version
        key = self._split_key(*self._count_sizes(version))
        previous = self._previous_chunks(key)
        self._items.append(data)
        self._invalidate_data()

        # Let best_fit() rule out entire ranges of header widths before
        # splitting private input. A caller reading data_list first still
        # gets the split for the version in effect at this addition.
        if (
            type(self) is QRCode
            and previous is None
            and self._chunk_state is None
            and not supplied_chunk
        ):
            self._pending_version = version
            return

        chunks = self._split_items(version, previous)
        self._splits[key] = chunks
        self._keep_chunks(chunks)
        if supplied_chunk:
            self._watch_chunks()

    def _previous_chunks(self, key) -> list[util.QRData] | None:
        previous = self._splits.get(key)
        if previous is None or self._chunk_state is None:
            return previous
        # Only the current split has been checked for edits. An earlier
        # one may still be in the caller's hands after a change of version.
        if previous != self._chunks:
            return None
        # The old public list should keep its own generated chunks. Only
        # explicitly fixed chunks stay shared across additions.
        fixed = {id(item) for item in self._items if isinstance(item, util.QRData)}
        if previous and not fixed:
            self._chunk_state = None
        return [
            c if id(c) in fixed else util.QRData(c.data, mode=c.mode, check_data=False)
            for c in previous
        ]

    def _invalidate_data(self) -> None:
        """Discard the split, fitted version and codewords for the previous input."""
        self._splits.clear()
        self.data_cache = None
        self._set_version(self._requested_version)

    def _snapshot(self) -> list[tuple[util.QRData, int, bytes]]:
        # A list copy alone still shares each mutable QRData with the caller.
        return [(chunk, chunk.mode, chunk.data) for chunk in self._chunks]

    def _sync_items(self) -> None:
        """Treat direct edits to data_list as a new set of fixed chunks."""
        if self._chunk_state is None:
            return
        state = self._snapshot()
        if state != self._chunk_state:
            self._items = list(self._chunks)
            self._chunk_state = state
            self._invalidate_data()

    def _count_sizes(self, version) -> tuple[dict[int, int], int]:
        """Character count widths by mode, and the mode indicator width."""
        return util.mode_sizes_for_version(version), 4

    @staticmethod
    def _split_key(mode_sizes: dict[int, int], indicator_bits: int) -> tuple[int, ...]:
        return (indicator_bits, *mode_sizes.values())

    def _chunks_for(self, version) -> list[util.QRData]:
        """Versions with identical headers can reuse the same split."""
        key = self._split_key(*self._count_sizes(version))
        if key not in self._splits:
            self._splits[key] = self._split_items(version)
        return self._splits[key]

    def _split_items(self, version, previous=None) -> list[util.QRData]:
        # An edit invalidates the previous split, so on append only the
        # new item needs measuring.
        if previous is None:
            self._min_bits = 0
            self._has_raw_data = False
            chunks, items = [], self._items
        else:
            chunks, items = previous, self._items[-1:]
        if self._min_bits <= _MOST_BITS:
            self._min_bits, self._has_raw_data = util._count_input(
                items,
                util.mode_sizes_for_version(40),
                4,
                self._min_bits,
                self._has_raw_data,
            )
            if self._min_bits > _MOST_BITS:
                # On crossing the limit, replace all splits with byte chunks.
                chunks, items = [], self._items

        too_much = self._min_bits > _MOST_BITS
        for item in items:
            if isinstance(item, util.QRData):
                chunks.append(item)
            elif too_much:
                chunks.append(
                    util.QRData(item, mode=util.MODE_8BIT_BYTE, check_data=False)
                )
            else:
                chunks.extend(util.optimal_data_chunks(item, version=version))
        return chunks

    def _keep_chunks(self, chunks: list[util.QRData]) -> None:
        self._pending_version = None
        if self._chunk_state is None:
            self._chunks = chunks
        else:
            # Preserve the public list when reused.
            if self._chunks != chunks:
                self._chunks = list(chunks)
            self._chunk_state = self._snapshot()

    def _ensure_made(self) -> None:
        if self.data_cache is not None:
            self._sync_items()
        if self.data_cache is None:
            self.make()

    def capacity(
        self, mode: int = util.MODE_8BIT_BYTE, version: int | str | None = None
    ) -> int:
        """
        How much more data fits, after what has already been added, at this
        error correction level. This is 0 if that doesn't fit.

        This much of any data will fit, added in one ``add_data()`` call. Bytes
        with runs of digits or of uppercase can be stored more compactly, so
        more of them may fit.

        :param mode: ``util.MODE_8BIT_BYTE`` counts bytes (of a ``str``, as
            UTF-8). ``util.MODE_NUMBER``, ``util.MODE_ALPHA_NUM`` and
            ``util.MODE_KANJI`` count characters of that mode.
        :param version: The version to count in (its name, for an rMQR Code).
            If ``None``, the one this code was given, or else the largest. A
            version which ``make()`` or ``best_fit()`` chose for the data
            doesn't count. For a code given no version, ``qr.best_fit()`` here
            gives the room left before it gets bigger.
        """
        if mode not in util.MODE_SIZE_SMALL:
            raise TypeError(f"Invalid mode ({mode})")
        if version is None:
            version = self._requested_version
        else:
            version = self._parse_version(version)
        if version is None:
            version = self._largest_version()
        self._sync_items()
        return self._room_in(version, mode)

    def _parse_version(self, version):
        version = int(version)
        self._check_version(version)
        return version

    def _largest_version(self):
        """The version which holds the most."""
        return 40

    def _bit_limit(self, version) -> int:
        return util.BIT_LIMIT_TABLE[self.error_correction][version]

    def _write_chunks(self, buffer: util.BitBuffer, chunks, version) -> None:
        util.write_data_list(buffer, chunks, version)

    def _room_in(self, version, mode: int) -> int:
        bit_limit = self._bit_limit(version)
        mode_sizes, indicator_bits = self._count_sizes(version)
        if mode not in mode_sizes:
            return 0
        if util.fewest_bits(self._items, mode_sizes, indicator_bits) > bit_limit:
            # Too much however it is split, so it isn't split or written,
            # which takes time for a lot.
            return 0
        try:
            used = util._data_bits(
                self._chunks_for(version),
                mode_sizes,
                indicator_bits,
                self._write_chunks,
                version,
            )
        except exceptions.DataOverflowError:
            return 0
        bits = bit_limit - used - indicator_bits - mode_sizes[mode]
        return util._chars_in_bits(mode, max(0, bits))

    def _fit_start(self):
        return self._version

    def make(self, fit: bool = True) -> None:
        """
        Compile the data into a QR Code array.

        :param fit: If ``True`` (or if a size has not been provided), find the
            best fit for the data to avoid data overflow errors.
        """
        # A shorter replacement may also change the starting version.
        self._sync_items()
        if fit or self._version is None:
            self.best_fit(start=self._fit_start())
        if self.mask_pattern is None:
            pattern = self.best_mask_pattern()
            # Its trials have usually made the matrix of this mask already.
            made, self._mask_trial = self._mask_trial, None
            if made is None or made[0] != pattern or made[1] is not self.modules:
                self.makeImpl(False, pattern)
        else:
            self.makeImpl(False, self.mask_pattern)

    def _packed_data(self) -> tuple[_QRLayout, int]:
        layout = _qr_layout(self.version)
        self.modules_count = layout.count
        return layout, layout.place(self._codewords(), self.error_correction)

    def makeImpl(self, test, mask_pattern):
        if type(self) is QRCode and not test:
            layout, rows = self._packed_data()
            self.modules = util._unpack_rows(
                rows ^ layout.mask(mask_pattern), self.modules_count
            )
            return

        self.modules_count = self.version * 4 + 17
        # The blanks are shared by every code, so one which sets its patterns
        # differently neither uses them nor adds to them.
        shared = all(
            getattr(type(self), name) is getattr(QRCode, name)
            for name in _BLANK_METHODS
        )
        if shared and self.version in precomputed_qr_blanks:
            self.modules = copy_2d_array(precomputed_qr_blanks[self.version])
        else:
            self._setup_blank()
            if shared:
                precomputed_qr_blanks[self.version] = copy_2d_array(self.modules)

        self.setup_type_info(test, mask_pattern)

        if self.version >= 7:
            self.setup_type_number(test)

        self.map_data(self._codewords(), mask_pattern)

    def _codewords(self) -> list[int]:
        if self.data_cache is None:
            # Split for this version, as it may not be the one last split for.
            self._sync_items()
            self._keep_chunks(self._chunks_for(self.version))
            self.data_cache = util.create_data(
                self.version, self.error_correction, self._chunks
            )
        return self.data_cache

    def _setup_blank(self):
        """
        Start a new matrix with the patterns every code of this version has.
        """
        self.modules = [[None] * self.modules_count for i in range(self.modules_count)]
        self.setup_position_probe_pattern(0, 0)
        self.setup_position_probe_pattern(self.modules_count - 7, 0)
        self.setup_position_probe_pattern(0, self.modules_count - 7)
        self.setup_position_adjust_pattern()
        self.setup_timing_pattern()

    def setup_position_probe_pattern(self, row, col):
        _setup_position_probe_pattern(self.modules, self.modules_count, row, col)

    def best_fit(self, start: int | None = None) -> int:
        """
        Find the minimum size required to fit in the data.
        """
        if start is None:
            start = 1
        util.check_version(start)

        # Use a copy of the limit table, for thread safety.
        limits = util.BIT_LIMIT_TABLE[self.error_correction][:]
        self._sync_items()
        # Chunk lengths take more bits from versions 10 and 27, which changes
        # both the size of the data and the best way to split it, so try each
        # range of versions in turn.
        for band_start, last in ((1, 9), (10, 26), (27, 40)):
            if last < start:
                continue
            first = max(band_start, start)
            fewest_bits = util.fewest_bits(
                self._items, util.mode_sizes_for_version(first), 4
            )
            if fewest_bits > limits[last]:
                # Too much data for these versions however it is split, so
                # it isn't split or written, which takes time for a lot.
                needed = f"at least {fewest_bits}"
                continue
            # Reuse an existing split if these versions have the same headers.
            data_list = self._chunks_for(first)
            needed_bits = util._data_bits(
                data_list,
                util.mode_sizes_for_version(first),
                4,
                util.write_data_list,
                first,
            )
            version = bisect_left(limits, needed_bits, first, last + 1)
            if version <= last:
                self._keep_chunks(data_list)
                self._set_version(version)
                return version
            needed = str(needed_bits)
        raise exceptions.DataOverflowError(
            "Data too large for a QR code at this error correction level. "
            f"Data size ({needed} bits) > size available in version 40 "
            f"({limits[40]} bits)"
        )

    def best_mask_pattern(self) -> int:
        """
        Find the most efficient mask pattern.
        """
        # Subclasses may reserve different modules or change how data is placed.
        if type(self) is not QRCode:
            return self._lowest_penalty(8, util.lost_point)

        layout, rows = self._packed_data()
        scores = [
            util._packed_penalty(rows ^ layout.mask(i), self.modules_count)
            for i in range(8)
        ]
        pattern = scores.index(min(scores))
        # A direct call must leave an explicitly requested mask in place.
        keep = pattern if self.mask_pattern is None else self.mask_pattern
        self.modules = util._unpack_rows(rows ^ layout.mask(keep), self.modules_count)
        if self.mask_pattern is None:
            self._mask_trial = (pattern, self.modules)
        return pattern

    def _lowest_penalty(self, patterns: int, penalty) -> int:
        """
        The mask pattern, of the first ``patterns`` of them, which makes the
        matrix with the lowest penalty (the first of any with the same).
        """
        # best_mask_pattern() can also be called directly on a made code.
        self._sync_items()
        lowest = None
        pattern = 0
        kept = self.modules

        for i in range(patterns):
            self.makeImpl(False, i)
            lost = penalty(self.modules)
            if lowest is None or lowest > lost:
                lowest = lost
                pattern = i
            # Each trial makes a new matrix and caches the data, so keep the
            # matrix of the mask the code uses rather than the last one tried.
            if i == (pattern if self.mask_pattern is None else self.mask_pattern):
                kept = self.modules

        self.modules = kept
        if self.mask_pattern is None:
            self._mask_trial = (pattern, kept)
        return pattern

    def print_tty(self, out=None):
        """
        Output the QR Code only using TTY colors.

        If the data has not been compiled yet, make it first.
        """
        if out is None:
            out = sys.stdout

        if not out.isatty():
            raise OSError("Not a tty")

        self._ensure_made()

        light = "\x1b[1;47m  \x1b[40m"
        border = "\x1b[1;47m" + (" " * (self.modules_count * 2 + 4)) + "\x1b[0m\n"
        out.write(border)
        for row in self.modules:
            line = "".join(["  " if dark else light for dark in row])
            out.write(f"{light}{line}\x1b[1;47m  \x1b[0m\n")
        out.write(border)
        out.flush()

    def get_ascii(self, tty: bool = False, invert: bool = False) -> str:
        """
        Return the QR Code as a string using ASCII characters.

        :param tty: use fixed TTY color codes (forces invert=True)
        :param invert: invert the ASCII characters (solid <-> transparent)
        """
        return str(self.make_image(TextImage, tty=tty, invert=invert))

    def print_ascii(self, out=None, tty=False, invert=False):
        """
        Output the QR Code using ASCII characters.

        :param tty: use fixed TTY color codes (forces invert=True)
        :param invert: invert the ASCII characters (solid <-> transparent)
        """
        if out is None:
            out = sys.stdout

        if tty and not out.isatty():
            raise OSError("Not a tty")

        out.write(self.get_ascii(tty=tty, invert=invert))
        out.flush()

    def _image_kwargs(self) -> dict[str, Any]:
        """
        What this kind of code tells an image factory besides its modules,
        beyond the ``make_image()`` options (``qrcode_eyes``, the top left
        module of each finder pattern, and ``qrcode_height``, the rows of
        modules, for a code which isn't square and has fewer than three
        finder patterns).
        """
        return {}

    def _check_image_options(self, options: dict[str, Any]) -> None:
        """
        Raise an error for ``make_image()`` options which this kind of code
        can't have.
        """

    def _logo_warnings(self) -> Iterator[str]:
        """
        Warnings about an image embedded in this kind of code.
        """
        if self.error_correction != constants.ERROR_CORRECT_H:
            yield (
                "Low error correction level with an embedded image might lead "
                "to unreadable QR codes. Use error correction level H for better results."
            )

    @overload
    def make_image(self, image_factory: None = None, **kwargs) -> GenericImage: ...

    @overload
    def make_image(
        self, image_factory: type[GenericImageLocal], **kwargs
    ) -> GenericImageLocal: ...

    @overload
    def make_image(self, image_factory: str, **kwargs) -> BaseImage: ...

    def make_image(self, image_factory=None, **kwargs):
        """
        Make an image from the QR Code data.

        If the data has not been compiled yet, make it first.
        """
        self._check_image_options(kwargs)
        _check_box_size(self.box_size)
        _check_border(self.border)
        self._ensure_made()

        if image_factory is not None:
            image_factory = resolve_factory(image_factory)
        elif self.image_factory is not None:
            image_factory = resolve_factory(self.image_factory)
        else:
            try:
                image_factory = resolve_factory("pil")
            except ImportError:
                if "embedded_image_resample" in kwargs:
                    raise
                image_factory = PngImage

        im = image_factory(
            self.border,
            self.modules_count,
            self.box_size,
            qrcode_modules=self.modules,
            **self._image_kwargs(),
            **kwargs,
        )
        for message in im.warnings_for(self):
            warnings.warn(message, stacklevel=_external_stacklevel())

        if im.needs_drawrect and not im._draw_all_modules():
            for r in range(self.modules_height):
                for c in range(self.modules_count):
                    if im.needs_context:
                        # For the drawers, however drawrect_context() calls them.
                        im._drawing = r, c
                        im.drawrect_context(r, c, qr=self)
                    elif self.modules[r][c]:
                        im.drawrect(r, c)
            im._drawing = None
        if im.needs_processing:
            im.process()

        return im

    # return true if and only if (row, col) is in the module
    def is_constrained(self, row: int, col: int) -> bool:
        return (
            row >= 0
            and row < len(self.modules)
            and col >= 0
            and col < len(self.modules[row])
        )

    def setup_timing_pattern(self):
        _setup_timing_pattern(self.modules, self.modules_count)

    def setup_position_adjust_pattern(self):
        _setup_position_adjust_pattern(self.modules, self.version)

    def setup_type_number(self, test):
        _setup_type_number(self.modules, self.modules_count, self.version, test)

    def setup_type_info(self, test, mask_pattern):
        _setup_type_info(
            self.modules, self.modules_count, self.error_correction, mask_pattern, test
        )

    def map_data(self, data, mask_pattern):
        _place_data(
            self.modules,
            _data_placement(self.version),
            _qr_walk(self.modules_count),
            mask_pattern,
            _codeword_bits(data),
            len(data) * 8,
            subclass=type(self) is not QRCode,
        )

    def get_matrix(self, border: int | None = None) -> list[list[bool]]:
        """
        Return the QR Code as a multidimensional array, including the border.

        :param border: Border thickness in modules. Defaults to ``self.border``.
            Pass ``0`` to return the array without a border.
        """
        if border is None:
            border = self.border
        _check_border(border)
        border = int(border)

        self._ensure_made()

        if not border:
            return copy_2d_array(cast("list[list[bool]]", self.modules))

        # As wide as its first row, as an rMQR Code is wider than it is high.
        width = len(self.modules[0]) + border * 2
        height = len(self.modules) + border * 2
        if width * height > MAX_MODULES:
            raise ValueError(
                f"Matrix too large: a border of {border} makes {width} x {height} "
                f"modules, which is more than {MAX_MODULES}. Use a smaller border, "
                "or add one to get_matrix(border=0) yourself."
            )
        code = [[False] * width for _ in range(border)]
        x_border = [False] * border
        for module in self.modules:
            code.append(x_border + cast("list[bool]", module) + x_border)
        code += [[False] * width for _ in range(border)]

        return code

    def active_with_neighbors(self, row: int, col: int) -> ActiveWithNeighbors:
        modules = self.modules
        if 0 < row < len(modules) - 1 and 0 < col < len(modules[row]) - 1:
            # Read the interior directly instead of slicing and joining three
            # rows for every module of a neighbour-aware drawer.
            above, center, below = modules[row - 1], modules[row], modules[row + 1]
            left, right = col - 1, col + 1
            return ActiveWithNeighbors(
                bool(above[left]),
                bool(above[col]),
                bool(above[right]),
                bool(center[left]),
                bool(center[col]),
                bool(center[right]),
                bool(below[left]),
                bool(below[col]),
                bool(below[right]),
            )
        context: list[bool] = []
        for r in range(row - 1, row + 2):
            for c in range(col - 1, col + 2):
                context.append(self.is_constrained(r, c) and bool(self.modules[r][c]))
        return ActiveWithNeighbors(*context)
