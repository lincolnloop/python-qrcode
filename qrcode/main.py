from __future__ import annotations

import sys
import warnings
from bisect import bisect_left
from typing import Any, Generic, NamedTuple, TypeVar, cast, overload

from qrcode import constants, exceptions, util
from qrcode.image import resolve_factory
from qrcode.image.base import BaseImage, _external_stacklevel
from qrcode.image.pure import PngImage

ModulesType = list[list[bool | None]]
# Cache modules generated just based on the QR Code version
precomputed_qr_blanks: dict[int, ModulesType] = {}
# The row of each data module in placement order, the column of each, the number
# of data modules in each row of the matrix, and (by mask pattern) the mask for
# those modules as the bits of an integer.
DataPlacement = tuple[bytes, bytes, list[int], dict[int, int]]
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
    if int(size) < 0:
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
        raise ValueError(f"Mask pattern should be in range(8) (got {mask_pattern})")


def _parse_error_correction(error_correction) -> int:
    if isinstance(error_correction, str):
        level = _ERROR_CORRECTION_NAMES.get(error_correction.upper())
        if level is not None:
            return level
    elif (
        isinstance(error_correction, int)
        and not isinstance(error_correction, bool)
        and error_correction in _ERROR_CORRECTION_LEVELS
    ):
        return error_correction
    raise ValueError(
        f"Invalid error correction level (was {error_correction!r}, expected "
        "one of 'L', 'M', 'Q', 'H' or the ERROR_CORRECT_* constants)"
    )


_PIL_ONLY_OPTIONS = frozenset(
    {
        "embedded_image",
        "embedded_image_path",
        "embedded_image_ratio",
        "embedded_image_resample",
    }
)


def copy_2d_array(x):
    return [row[:] for row in x]


# The patterns which every code of a version has, and the format and version
# information, set on a matrix of modules. QRCode's setup_*() methods call
# these on its own matrix, and can be overridden. Each takes the size of the
# code (modules_count) rather than taking it from the matrix, which a subclass
# may have made larger.


def _setup_position_probe_pattern(
    modules: ModulesType, count: int, row: int, col: int
) -> None:
    for r in range(-1, 8):
        if row + r <= -1 or count <= row + r:
            continue

        for c in range(-1, 8):
            if col + c <= -1 or count <= col + c:
                continue

            modules[row + r][col + c] = (
                (0 <= r <= 6 and c in {0, 6})
                or (0 <= c <= 6 and r in {0, 6})
                or (2 <= r <= 4 and 2 <= c <= 4)
            )


def _setup_timing_pattern(modules: ModulesType, count: int) -> None:
    for i in range(8, count - 8):
        if modules[i][6] is None:
            modules[i][6] = i % 2 == 0
        if modules[6][i] is None:
            modules[6][i] = i % 2 == 0


def _setup_position_adjust_pattern(modules: ModulesType, version: int) -> None:
    pos = util.pattern_position(version)

    for row in pos:
        for col in pos:
            if modules[row][col] is not None:
                continue

            for r in range(-2, 3):
                for c in range(-2, 3):
                    modules[row + r][col + c] = (
                        r in (-2, 2) or c in (-2, 2) or (r == 0 and c == 0)
                    )


def _setup_type_number(
    modules: ModulesType, count: int, version: int, test=False
) -> None:
    bits = util.BCH_type_number(version)

    for i in range(18):
        mod = not test and ((bits >> i) & 1) == 1
        modules[i // 3][i % 3 + count - 8 - 3] = mod
        modules[i % 3 + count - 8 - 3][i // 3] = mod


def _setup_type_info(
    modules: ModulesType,
    count: int,
    error_correction: int,
    mask_pattern: int,
    test=False,
) -> None:
    data = (error_correction << 3) | mask_pattern
    bits = util.BCH_type_info(data)

    # vertical
    for i in range(15):
        mod = not test and ((bits >> i) & 1) == 1

        if i < 6:
            modules[i][8] = mod
        elif i < 8:
            modules[i + 1][8] = mod
        else:
            modules[count - 15 + i][8] = mod

    # horizontal
    for i in range(15):
        mod = not test and ((bits >> i) & 1) == 1

        if i < 8:
            modules[8][count - i - 1] = mod
        elif i < 9:
            modules[8][15 - i - 1 + 1] = mod
        else:
            modules[8][15 - i - 1] = mod

    # fixed module
    modules[count - 8][8] = not test


def _data_modules(modules: ModulesType, count: int) -> tuple[bytes, bytes]:
    """
    Return the row of each unset module, and the column of each, in the order
    that the data is placed.
    """
    rows = bytearray()
    cols = bytearray()
    row_range = range(count - 1, -1, -1)

    for right in range(count - 1, 0, -2):
        # The vertical timing pattern has a column of its own.
        col = right - 1 if right <= 6 else right
        for row in row_range:
            this_row = modules[row]
            if this_row[col] is None:
                rows.append(row)
                cols.append(col)
            if this_row[col - 1] is None:
                rows.append(row)
                cols.append(col - 1)
        row_range = row_range[::-1]

    return bytes(rows), bytes(cols)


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
        for row, col in ((0, 0), (count - 7, 0), (0, count - 7)):
            _setup_position_probe_pattern(modules, count, row, col)
        _setup_position_adjust_pattern(modules, version)
        _setup_timing_pattern(modules, count)
        _setup_type_info(modules, count, 0, 0)
        if version >= 7:
            _setup_type_number(modules, count, version)
        unset = [row.count(None) for row in modules]
        placement = (*_data_modules(modules, count), unset, {})
        _data_placements[version] = placement
    return placement


# The bits of data in the largest QR Code, at the lowest error correction.
_MOST_BITS = max(limits[40] for limits in util.BIT_LIMIT_TABLE)


class _AddedData:
    """
    The data added to a QRCode, and the chunks it was last split into.

    Data to optimize is kept whole, so that it can be split again for the
    versions which ``best_fit()`` tries: chunk lengths take more bits from
    versions 10 and 27, which changes the best way to split it. The chunks
    are kept too, to tell when the QRCode's ``data_list`` has been changed
    directly, and so should be started again from.
    """

    def __init__(self) -> None:
        # QRData to keep as they are, and bytes to split.
        self._items: list[util.QRData | bytes] = []
        # A copy of the last split, and the list which data_list was given.
        self._chunks: list[util.QRData] = []
        self._data_list: list[util.QRData] = []
        # The length sizes of the versions which the chunks were split for.
        self._mode_sizes: dict[int, int] | None = None

    def sync(self, data_list: list[util.QRData]) -> None:
        """
        Start again from ``data_list`` if it is not the last split.
        """
        if data_list != self._chunks:
            self._items = list(data_list)
            self._mode_sizes = None
        self._data_list = data_list

    def add(self, item: util.QRData | bytes) -> None:
        self._items.append(item)
        self._mode_sizes = None

    def chunks_for(self, version: int) -> list[util.QRData]:
        """
        The chunks for this version: ``data_list`` if it was split for
        versions with the same length sizes, otherwise a new split (which is
        not kept).
        """
        if util.mode_sizes_for_version(version) is self._mode_sizes:
            return self._data_list
        # The best split takes seconds for each megabyte, which is wasted on
        # more data than any QR Code holds: best_fit() turns it down unsplit.
        too_much = self.fewest_bits(40) > _MOST_BITS
        chunks = []
        for item in self._items:
            if isinstance(item, util.QRData):
                chunks.append(item)
            elif too_much:
                chunks.append(
                    util.QRData(item, mode=util.MODE_8BIT_BYTE, check_data=False)
                )
            else:
                chunks.extend(util.optimal_data_chunks(item, version=version))
        return chunks

    def keep(self, chunks: list[util.QRData], version: int) -> list[util.QRData]:
        """
        Keep these chunks as the split for this version, and return them for
        ``data_list``. A list which is already ``data_list`` stays the same
        list, for anyone holding on to it.
        """
        self._chunks = list(chunks)
        self._data_list = chunks
        self._mode_sizes = util.mode_sizes_for_version(version)
        return chunks

    def fewest_bits(self, version: int) -> int:
        """
        A number of bits that the data can't be encoded in fewer than in this
        version, which takes far less time to work out than splitting the data
        to optimize and writing it all.
        """
        mode_sizes = util.mode_sizes_for_version(version)
        bits = 0
        to_split = []
        for item in self._items:
            if isinstance(item, util.QRData):
                bits += 4 + mode_sizes.get(item.mode, 0) + util.chunk_data_bits(item)
            else:
                to_split.append(item)
        if any(to_split):
            # At least one chunk, and so one mode and length.
            bits += 4 + min(mode_sizes.values())
            bits += sum(map(util.fewest_data_bits, to_split))
        return bits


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
    _version: int | None = None
    _mask_pattern: int | None = None
    # The version asked for by the caller, rather than one fitted to the data.
    _requested_version: int | None = None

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
        if self._version is None:
            self.best_fit()
        return cast("int", self._version)

    @version.setter
    def version(self, value) -> None:
        if value is not None:
            value = int(value)
            util.check_version(value)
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
        _check_mask_pattern(pattern)
        if pattern != self._mask_pattern:
            self.data_cache = None
        self._mask_pattern = pattern

    def clear(self) -> None:
        """
        Reset the internal data.
        """
        self.modules = [[]]
        self.modules_count = 0
        self.data_cache = None
        self.data_list = []
        self._added_data = _AddedData()
        self._version = self._requested_version

    def add_data(self, data: Any, optimize: bool | int = True) -> None:
        """
        Add data to this QR Code.

        :param optimize: Split the data into the chunks of numeric,
            alphanumeric and byte data which make the smallest QR Code. Set to
            ``0`` or ``False`` to encode it as a single chunk. (Before 9.0 this
            was the shortest run of characters to split into a chunk; any
            other number now just turns optimizing on.)
        """
        self._added_data.sync(self.data_list)
        if isinstance(data, util.QRData):
            self._added_data.add(data)
        elif optimize:
            self._added_data.add(util.to_bytestring(data))
        else:
            self._added_data.add(util.QRData(data))
        version = self._requested_version or 1
        self.data_list = self._added_data.keep(
            self._added_data.chunks_for(version), version
        )
        self.data_cache = None

    def make(self, fit: bool = True) -> None:
        """
        Compile the data into a QR Code array.

        :param fit: If ``True`` (or if a size has not been provided), find the
            best fit for the data to avoid data overflow errors.
        """
        if fit or self._version is None:
            self.best_fit(start=self._version)
        if self.mask_pattern is None:
            self.makeImpl(False, self.best_mask_pattern())
        else:
            self.makeImpl(False, self.mask_pattern)

    def makeImpl(self, test, mask_pattern):
        self.modules_count = self.version * 4 + 17

        if self.version in precomputed_qr_blanks:
            self.modules = copy_2d_array(precomputed_qr_blanks[self.version])
        else:
            self._setup_blank()
            precomputed_qr_blanks[self.version] = copy_2d_array(self.modules)

        self.setup_type_info(test, mask_pattern)

        if self.version >= 7:
            self.setup_type_number(test)

        if self.data_cache is None:
            self.data_cache = util.create_data(
                self.version, self.error_correction, self.data_list
            )
        self.map_data(self.data_cache, mask_pattern)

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
        self._added_data.sync(self.data_list)
        # Chunk lengths take more bits from versions 10 and 27, which changes
        # both the size of the data and the best way to split it, so try each
        # range of versions in turn.
        for band_start, last in ((1, 9), (10, 26), (27, 40)):
            if last < start:
                continue
            first = max(band_start, start)
            fewest_bits = self._added_data.fewest_bits(first)
            if fewest_bits > limits[last]:
                # Too much data for these versions however it is split, so
                # it isn't split or written, which takes time for a lot.
                needed = f"at least {fewest_bits}"
                continue
            # The split from add_data() is used if it suits these versions.
            data_list = self._added_data.chunks_for(first)
            buffer = util.BitBuffer()
            util.write_data_list(buffer, data_list, first)
            needed_bits = len(buffer)
            version = bisect_left(limits, needed_bits, first, last + 1)
            if version <= last:
                self.data_list = self._added_data.keep(data_list, first)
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
        min_lost_point = 0
        pattern = 0

        for i in range(8):
            self.makeImpl(False, i)

            lost_point = util.lost_point(self.modules)

            if i == 0 or min_lost_point > lost_point:
                min_lost_point = lost_point
                pattern = i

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

        if self.data_cache is None:
            self.make()

        modcount = self.modules_count
        out.write("\x1b[1;47m" + (" " * (modcount * 2 + 4)) + "\x1b[0m\n")
        for r in range(modcount):
            out.write("\x1b[1;47m  \x1b[40m")
            for c in range(modcount):
                if self.modules[r][c]:
                    out.write("  ")
                else:
                    out.write("\x1b[1;47m  \x1b[40m")
            out.write("\x1b[1;47m  \x1b[0m\n")
        out.write("\x1b[1;47m" + (" " * (modcount * 2 + 4)) + "\x1b[0m\n")
        out.flush()

    def get_ascii(self, tty: bool = False, invert: bool = False) -> str:
        """
        Return the QR Code as a string using ASCII characters.

        :param tty: use fixed TTY color codes (forces invert=True)
        :param invert: invert the ASCII characters (solid <-> transparent)
        """
        if self.data_cache is None:
            self.make()

        modcount = self.modules_count
        codes = [bytes((code,)).decode("cp437") for code in (255, 223, 220, 219)]
        output = []
        if tty:
            invert = True
        if invert:
            codes.reverse()

        def get_module(x, y) -> int:
            if invert and self.border and max(x, y) >= modcount + self.border:
                return 1
            if min(x, y) < 0 or max(x, y) >= modcount:
                return 0
            return cast("int", self.modules[x][y])

        for r in range(-self.border, modcount + self.border, 2):
            if tty:
                if not invert or r < modcount + self.border - 1:
                    output.append("\x1b[48;5;232m")  # Background black
                output.append("\x1b[38;5;255m")  # Foreground white
            for c in range(-self.border, modcount + self.border):
                pos = get_module(r, c) + (get_module(r + 1, c) << 1)
                output.append(codes[pos])
            if tty:
                output.append("\x1b[0m")
            output.append("\n")
        return "".join(output)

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
        _check_box_size(self.box_size)
        if self.data_cache is None:
            self.make()

        if image_factory is not None:
            image_factory = resolve_factory(image_factory)
        elif self.image_factory is not None:
            image_factory = resolve_factory(self.image_factory)
        else:
            try:
                image_factory = resolve_factory("pil")
            except ImportError:
                if kwargs.keys() & _PIL_ONLY_OPTIONS:
                    raise
                image_factory = PngImage

        im = image_factory(
            self.border,
            self.modules_count,
            self.box_size,
            qrcode_modules=self.modules,
            **kwargs,
        )
        for message in im.warnings_for(self):
            warnings.warn(message, stacklevel=_external_stacklevel())

        if im.needs_drawrect:
            for r in range(self.modules_count):
                for c in range(self.modules_count):
                    if im.needs_context:
                        im.drawrect_context(r, c, qr=self)
                    elif self.modules[r][c]:
                        im.drawrect(r, c)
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
        mask_func = util.mask_func(mask_pattern)
        rows, cols, unset, masks = _data_placement(self.version)
        modules = self.modules
        if [row.count(None) for row in modules] != unset:
            # Something has set other modules (a subclass, say), so work out
            # where the data goes in this matrix alone.
            rows, cols = _data_modules(modules, self.modules_count)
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

        # Line the data up with the mask as one big number, zeros filling any
        # modules left over (or dropping any data there are no modules for).
        # A module is dark where its bit and the mask differ.
        try:
            codewords = bytes(data)
        except ValueError:
            # Only the low eight bits of each codeword are used.
            codewords = bytes([codeword & 0xFF for codeword in data])
        bits = int.from_bytes(codewords, "big")
        spare = len(rows) - len(data) * 8
        bits = (bits << spare if spare >= 0 else bits >> -spare) ^ mask
        digits = f"{bits:0{len(rows)}b}"
        for row, col, digit in zip(rows, cols, digits, strict=True):
            modules[row][col] = digit == "1"

    def get_matrix(self, border: int | None = None) -> list[list[bool]]:
        """
        Return the QR Code as a multidimensional array, including the border.

        :param border: Border thickness in modules. Defaults to ``self.border``.
            Pass ``0`` to return the array without a border.
        """
        if border is None:
            border = self.border
        else:
            _check_border(border)
            border = int(border)

        if self.data_cache is None:
            self.make()

        if not border:
            return cast("list[list[bool]]", self.modules)

        width = len(self.modules) + border * 2
        code = [[False] * width for _ in range(border)]
        x_border = [False] * border
        for module in self.modules:
            code.append(x_border + cast("list[bool]", module) + x_border)
        code += [[False] * width for _ in range(border)]

        return code

    def active_with_neighbors(self, row: int, col: int) -> ActiveWithNeighbors:
        context: list[bool] = []
        for r in range(row - 1, row + 2):
            for c in range(col - 1, col + 2):
                context.append(self.is_constrained(r, c) and bool(self.modules[r][c]))
        return ActiveWithNeighbors(*context)
