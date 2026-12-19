from __future__ import annotations

import sys
import warnings
from bisect import bisect_left
from typing import Generic, NamedTuple, TypeVar, cast, overload

from qrcode import constants, exceptions, util
from qrcode.image.base import BaseImage
from qrcode.image.pure import PyPNGImage

ModulesType = list[list[bool | None]]
# Cache modules generated just based on the QR Code version
precomputed_qr_blanks: dict[int, ModulesType] = {}
# The row of each data module in placement order, the column of each, the number
# of data modules in each row of the matrix, and (by mask pattern) the mask for
# those modules as the bits of an integer.
DataPlacement = tuple[bytes, bytes, list[int], dict[int, int]]
_data_placements: dict[int, DataPlacement] = {}


def make(data=None, **kwargs):
    qr = QRCode(**kwargs)
    qr.add_data(data)
    return qr.make_image()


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


def _check_mask_pattern(mask_pattern):
    if mask_pattern is None:
        return
    if not isinstance(mask_pattern, int):
        raise TypeError(
            f"Invalid mask pattern (was {type(mask_pattern)}, expected int)"
        )
    if mask_pattern < 0 or mask_pattern > 7:
        raise ValueError(f"Mask pattern should be in range(8) (got {mask_pattern})")


def _check_error_correction(error_correction):
    if error_correction not in _ERROR_CORRECTION_LEVELS:
        raise ValueError(
            f"Invalid error correction level (was {error_correction!r}, expected "
            "one of the ERROR_CORRECT_* constants)"
        )


def copy_2d_array(x):
    return [row[:] for row in x]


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

    def __init__(
        self,
        version=None,
        error_correction=constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
        image_factory: type[GenericImage] | None = None,
        mask_pattern=None,
    ):
        _check_box_size(box_size)
        _check_border(border)
        self.version = version
        self.error_correction = error_correction
        self.box_size = int(box_size)
        # Spec says border should be at least four boxes wide, but allow for
        # any (e.g. for producing printable QR codes).
        self.border = int(border)
        self.mask_pattern = mask_pattern
        self.image_factory = image_factory
        if image_factory is not None:
            assert issubclass(image_factory, BaseImage)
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
    def error_correction(self, value) -> None:
        value = int(value)
        _check_error_correction(value)
        if value != getattr(self, "_error_correction", None):
            self.data_cache = None
            # The version fitted to the data at the old level may not suit this one.
            self._set_version(self._requested_version)
        self._error_correction = value

    @property
    def mask_pattern(self):
        return self._mask_pattern

    @mask_pattern.setter
    def mask_pattern(self, pattern):
        _check_mask_pattern(pattern)
        if pattern != self._mask_pattern:
            self.data_cache = None
        self._mask_pattern = pattern

    def clear(self):
        """
        Reset the internal data.
        """
        self.modules = [[]]
        self.modules_count = 0
        self.data_cache = None
        self.data_list = []
        # What was added, with any data to optimize kept whole, so it can be
        # split again for the version that best_fit chooses, and the data_list
        # last split from it, to notice changes made to data_list directly.
        self._added_data = []
        self._split_data_list = []
        self._split_mode_sizes = None
        self._version = self._requested_version

    def add_data(self, data, optimize=True):
        """
        Add data to this QR Code.

        :param optimize: Split the data into the chunks of numeric,
            alphanumeric and byte data which make the smallest QR Code. Set to
            ``0`` or ``False`` to encode it as a single chunk. (Before 9.0 this
            was the shortest run of characters to split into a chunk; any
            other number now just turns optimizing on.)
        """
        added_data = self._get_added_data()
        if isinstance(data, util.QRData):
            added_data.append(data)
        elif optimize:
            added_data.append(util.to_bytestring(data))
        else:
            added_data.append(util.QRData(data))
        version = self._requested_version or 1
        self._set_data_list(self._data_chunks(version), version)
        self.data_cache = None

    def _get_added_data(self):
        if self.data_list != self._split_data_list:
            # data_list was changed directly, so start again from it.
            self._added_data = list(self.data_list)
        return self._added_data

    def _set_data_list(self, data_list, version):
        self.data_list = data_list
        self._split_data_list = list(data_list)
        # Which versions it was split for (those with these length sizes).
        self._split_mode_sizes = util.mode_sizes_for_version(version)

    def _fewest_bits(self, mode_sizes):
        """
        A number of bits that the data to optimize can't be encoded in fewer
        than, which takes far less time to work out than the best split.
        """
        to_split = [data for data in self._added_data if isinstance(data, bytes)]
        if not any(to_split):
            return 0
        # At least one chunk, and so one mode and length.
        return 4 + min(mode_sizes.values()) + sum(map(util.fewest_data_bits, to_split))

    def _data_chunks(self, version):
        data_list = []
        for data in self._added_data:
            if isinstance(data, util.QRData):
                data_list.append(data)
            else:
                data_list.extend(util.optimal_data_chunks(data, version=version))
        return data_list

    def make(self, fit=True):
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
        for r in range(-1, 8):
            if row + r <= -1 or self.modules_count <= row + r:
                continue

            for c in range(-1, 8):
                if col + c <= -1 or self.modules_count <= col + c:
                    continue

                if (
                    (0 <= r <= 6 and c in {0, 6})
                    or (0 <= c <= 6 and r in {0, 6})
                    or (2 <= r <= 4 and 2 <= c <= 4)
                ):
                    self.modules[row + r][col + c] = True
                else:
                    self.modules[row + r][col + c] = False

    def best_fit(self, start=None):
        """
        Find the minimum size required to fit in the data.
        """
        if start is None:
            start = 1
        util.check_version(start)

        # Use a copy of the limit table, for thread safety.
        limits = util.BIT_LIMIT_TABLE[self.error_correction][:]
        split = self.data_list == self._split_data_list
        self._get_added_data()
        # Chunk lengths take more bits from versions 10 and 27, which changes
        # both the size of the data and the best way to split it, so try each
        # range of versions in turn.
        for band_start, last in ((1, 9), (10, 26), (27, 40)):
            if last < start:
                continue
            first = max(band_start, start)
            mode_sizes = util.mode_sizes_for_version(first)
            if last < 40 and self._fewest_bits(mode_sizes) > limits[last]:
                # Too much data for these versions however it is split. (The
                # last range is always tried, to say how much there was.)
                continue
            if split and mode_sizes is self._split_mode_sizes:
                # add_data has already split it for these versions.
                data_list = self.data_list
            else:
                data_list = self._data_chunks(first)
            buffer = util.BitBuffer()
            for data in data_list:
                buffer.put(data.mode, 4)
                buffer.put(len(data), mode_sizes[data.mode])
                data.write(buffer)
            needed_bits = len(buffer)
            version = bisect_left(limits, needed_bits, first, last + 1)
            if version <= last:
                self._set_data_list(data_list, first)
                self._set_version(version)
                return version
        raise exceptions.DataOverflowError(
            "Data too large for a QR code at this error correction level. "
            f"Data size ({needed_bits} bits) > size available in version 40 "
            f"({limits[40]} bits)"
        )

    def best_mask_pattern(self):
        """
        Find the most efficient mask pattern.
        """
        min_lost_point = 0
        pattern = 0
        selected_modules = self.modules

        for i in range(8):
            self.makeImpl(False, i)

            lost_point = util.lost_point(self.modules)

            if i == 0 or min_lost_point > lost_point:
                min_lost_point = lost_point
                pattern = i

            # makeImpl builds a fresh matrix each time. Keep the requested
            # mask, or the best one so far, instead of leaving mask 7 cached.
            if i == (pattern if self.mask_pattern is None else self.mask_pattern):
                selected_modules = self.modules

        self.modules = selected_modules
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
        self, image_factory: type[GenericImageLocal] | None = None, **kwargs
    ) -> GenericImageLocal: ...

    def make_image(self, image_factory=None, **kwargs):
        """
        Make an image from the QR Code data.

        If the data has not been compiled yet, make it first.
        """
        if (
            kwargs.get("embedded_image_path") or kwargs.get("embedded_image")
        ) and self.error_correction != constants.ERROR_CORRECT_H:
            warnings.warn(
                "Low error correction level with an embedded image might lead to unreadable QR codes. "
                "Use ERROR_CORRECT_H for better results.",
                stacklevel=2,
            )

        _check_box_size(self.box_size)
        if self.data_cache is None:
            self.make()

        if image_factory is not None:
            assert issubclass(image_factory, BaseImage)
        else:
            image_factory = self.image_factory
            if image_factory is None:
                try:
                    from qrcode.image.pil import Image, PilImage  # noqa: PLC0415
                except ImportError:
                    image_factory = PyPNGImage
                else:
                    # Use PIL by default if available, otherwise use PyPNG.
                    image_factory = PilImage if Image else PyPNGImage

        im = image_factory(
            self.border,
            self.modules_count,
            self.box_size,
            qrcode_modules=self.modules,
            **kwargs,
        )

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
        for r in range(8, self.modules_count - 8):
            if self.modules[r][6] is not None:
                continue
            self.modules[r][6] = r % 2 == 0

        for c in range(8, self.modules_count - 8):
            if self.modules[6][c] is not None:
                continue
            self.modules[6][c] = c % 2 == 0

    def setup_position_adjust_pattern(self):
        pos = util.pattern_position(self.version)

        for i in range(len(pos)):
            row = pos[i]

            for j in range(len(pos)):
                col = pos[j]

                if self.modules[row][col] is not None:
                    continue

                for r in range(-2, 3):
                    for c in range(-2, 3):
                        if r in (-2, 2) or c in (-2, 2) or (r == 0 and c == 0):
                            self.modules[row + r][col + c] = True
                        else:
                            self.modules[row + r][col + c] = False

    def setup_type_number(self, test):
        bits = util.BCH_type_number(self.version)

        for i in range(18):
            mod = not test and ((bits >> i) & 1) == 1
            self.modules[i // 3][i % 3 + self.modules_count - 8 - 3] = mod

        for i in range(18):
            mod = not test and ((bits >> i) & 1) == 1
            self.modules[i % 3 + self.modules_count - 8 - 3][i // 3] = mod

    def setup_type_info(self, test, mask_pattern):
        data = (self.error_correction << 3) | mask_pattern
        bits = util.BCH_type_info(data)

        # vertical
        for i in range(15):
            mod = not test and ((bits >> i) & 1) == 1

            if i < 6:
                self.modules[i][8] = mod
            elif i < 8:
                self.modules[i + 1][8] = mod
            else:
                self.modules[self.modules_count - 15 + i][8] = mod

        # horizontal
        for i in range(15):
            mod = not test and ((bits >> i) & 1) == 1

            if i < 8:
                self.modules[8][self.modules_count - i - 1] = mod
            elif i < 9:
                self.modules[8][15 - i - 1 + 1] = mod
            else:
                self.modules[8][15 - i - 1] = mod

        # fixed module
        self.modules[self.modules_count - 8][8] = not test

    def map_data(self, data, mask_pattern):
        mask_func = util.mask_func(mask_pattern)
        rows, cols, unset, masks = self._data_placement(self.version)
        modules = self.modules
        if [row.count(None) for row in modules] != unset:
            # Something has set other modules (a subclass, say), so work out
            # where the data goes in this matrix alone.
            rows, cols = self._data_modules()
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

    @staticmethod
    def _data_placement(version: int) -> DataPlacement:
        """
        Return where the data goes for a version: the row and the column of
        each data module (as from ``_data_modules``), how many there are in
        each row of the matrix, and somewhere to keep the mask patterns.
        """
        placement = _data_placements.get(version)
        if placement is None:
            # From a matrix of our own, as neither the caller's nor the cached
            # blank is sure to be the usual one.
            plain = QRCode(version=version)
            plain.modules_count = version * 4 + 17
            plain._setup_blank()
            plain.setup_type_info(test=False, mask_pattern=0)
            if version >= 7:
                plain.setup_type_number(test=False)
            unset = [row.count(None) for row in plain.modules]
            placement = (*plain._data_modules(), unset, {})
            _data_placements[version] = placement
        return placement

    def _data_modules(self) -> tuple[bytes, bytes]:
        """
        Return the row of each unset module, and the column of each, in the
        order that the data is placed.
        """
        rows = bytearray()
        cols = bytearray()
        modules = self.modules
        row_range = range(self.modules_count - 1, -1, -1)

        for right in range(self.modules_count - 1, 0, -2):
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

    def get_matrix(self):
        """
        Return the QR Code as a multidimensional array, including the border.

        To return the array without a border, set ``self.border`` to 0 first.
        """
        if self.data_cache is None:
            self.make()

        if not self.border:
            return self.modules

        width = len(self.modules) + self.border * 2
        code = [[False] * width for _ in range(self.border)]
        x_border = [False] * self.border
        for module in self.modules:
            code.append(x_border + cast("list[bool]", module) + x_border)
        code += [[False] * width for _ in range(self.border)]

        return code

    def active_with_neighbors(self, row: int, col: int) -> ActiveWithNeighbors:
        context: list[bool] = []
        for r in range(row - 1, row + 2):
            for c in range(col - 1, col + 2):
                context.append(self.is_constrained(r, c) and bool(self.modules[r][c]))
        return ActiveWithNeighbors(*context)
