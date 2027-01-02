from __future__ import annotations

import abc
import base64
import io
import os
import sys
import warnings
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

from qrcode.image.styles.eyes import _FRAME_PROFILES, EyeDrawer
from qrcode.image.styles.moduledrawers.base import QRModuleDrawer
from qrcode.util import pattern_position

if TYPE_CHECKING:
    from collections.abc import Iterable

    from qrcode.main import ActiveWithNeighbors, QRCode


_MIME_TYPES = {
    "GIF": "image/gif",
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "SVG": "image/svg+xml",
    "TEXT": "text/plain;charset=utf-8",
    "WEBP": "image/webp",
}

# The image formats of common file name suffixes, so that saving to a path
# whose suffix names a format the factory can't write fails rather than writing
# the wrong format under that name.
_SUFFIX_KINDS = {
    ".bmp": "BMP",
    ".eps": "EPS",
    ".gif": "GIF",
    ".ico": "ICO",
    ".jpeg": "JPEG",
    ".jpg": "JPEG",
    ".pbm": "PPM",
    ".pdf": "PDF",
    ".pgm": "PPM",
    ".png": "PNG",
    ".ppm": "PPM",
    ".ps": "EPS",
    ".svg": "SVG",
    ".tif": "TIFF",
    ".tiff": "TIFF",
    ".txt": "TEXT",
    ".webp": "WEBP",
    ".xbm": "XBM",
}


def path_suffix(stream) -> str | None:
    """
    The lowercase file name suffix of ``stream`` if it is a path, such as
    ``".png"``, or ``None`` for a file object or a path without one.
    """
    if not isinstance(stream, (str, bytes, os.PathLike)):
        return None
    return os.path.splitext(os.fsdecode(stream))[1].lower() or None  # noqa: PTH122


def _style_option(name, value, old_name, old_value):
    """Accept the 8.x styling keywords without silently overriding a new one."""
    if old_value is None:
        return value
    if value is not None:
        raise TypeError(f"Cannot pass both {name} and {old_name}")
    warnings.warn(
        f"{old_name} is deprecated, use {name} instead.",
        DeprecationWarning,
        stacklevel=_external_stacklevel(),
    )
    return old_value


def _format_or_kind(format, kind):
    """
    The ``format`` argument of ``save()``, given ``kind``, its deprecated
    other name, too. Warns if ``kind`` is used, and raises ``ValueError`` if
    both are given and differ.
    """
    if kind is None:
        return format
    warnings.warn(
        "The kind argument is deprecated, use format instead.",
        DeprecationWarning,
        stacklevel=_external_stacklevel(),
    )
    if format is not None and str(format).upper() != str(kind).upper():
        raise ValueError(f"Conflicting kind ({kind!r}) and format ({format!r})")
    return kind if format is None else format


DrawerAliases = dict[str, tuple[type[QRModuleDrawer], dict[str, Any]]]

# The default most pixels of a raster image: the most that Pillow opens
# without a decompression bomb warning (its Image.MAX_IMAGE_PIXELS).
MAX_IMAGE_PIXELS = 89_478_485

# The default most modules of a text image or a matrix, border included: a
# thousand each way, where the largest QR Code is 177.
MAX_MODULES = 1_000_000

# The qrcode package, less its tests, which are callers like any other.
# Not resolved, so that they match the code's filenames even through a link.
_PACKAGE_DIR = str(Path(__file__).absolute().parent.parent) + os.sep
_TESTS_DIR = f"{_PACKAGE_DIR}tests{os.sep}"


def _external_stacklevel() -> int:
    """
    The ``stacklevel`` for a ``warnings.warn()`` in the function calling this
    which points at the first caller outside qrcode, however it was reached.
    """
    frame = sys._getframe(1)
    level = 1
    while frame.f_back is not None:
        filename = frame.f_code.co_filename
        if not filename.startswith(_PACKAGE_DIR) or filename.startswith(_TESTS_DIR):
            break
        frame = frame.f_back
        level += 1
    return level


def _alignment_positions(width: int, height: int) -> tuple[tuple[int, int], ...]:
    version, extra = divmod(width - 17, 4)
    if width != height or extra or not 2 <= version <= 40:
        return ()
    centres = pattern_position(version)
    first, last = centres[0], centres[-1]
    finders = {(first, first), (first, last), (last, first)}
    return tuple(
        (row - 2, col - 2)
        for row in centres
        for col in centres
        if (row, col) not in finders
    )


def _check_alignment(alignment) -> None:
    """
    Alignment patterns take the frame shapes of the eyes, or "body".
    """
    names = (*_FRAME_PROFILES, "body")
    if alignment is not None and (
        not isinstance(alignment, str) or alignment not in names
    ):
        msg = f"Invalid alignment {alignment!r}. Choose from {', '.join(names)}"
        raise ValueError(msg)


class BaseImage(abc.ABC):
    """
    Base QRCode image output class.
    """

    kind: str | None = None
    allowed_kinds: tuple[str, ...] | None = None
    needs_context = False
    needs_processing = False
    needs_drawrect = True
    # The make_image() arguments this factory takes. Enforced for the built-in
    # factories, and for any other class which declares them itself, so that
    # other subclasses can take their own.
    accepted_options: frozenset[str] | None = None
    _checks_options = False
    # The most pixels the image may have, so that a box_size or border from
    # untrusted input can't use up the memory. The factories which make a
    # raster image set it, and None is no limit.
    max_pixels: int | None = None
    # The module being drawn, as (row, column).
    _drawing: tuple[int, int] | None = None

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        cls._checks_options = cls.accepted_options is not None and (
            "accepted_options" in cls.__dict__
            or cls.__module__.startswith("qrcode.image.")
        )

    def __init__(
        self, border: int, width: int, box_size: int, *args: Any, **kwargs: Any
    ) -> None:
        self.border: int = border
        self.width: int = width
        # The rows of modules, which only a rectangular code (an rMQR Code)
        # passes, as they are otherwise as many as the columns (``width``).
        self.modules_height: int = kwargs.pop("qrcode_height", width)
        self.box_size: int = box_size
        # The columns and the rows of modules, with the border.
        self._modules_size: tuple[int, int] = (
            width + border * 2,
            self.modules_height + border * 2,
        )
        # The width of the image in pixels, and its height: the same, unless
        # the code is rectangular.
        self.pixel_size: int = self._modules_size[0] * box_size
        self.pixel_height: int = self._modules_size[1] * box_size
        if (
            self.max_pixels is not None
            and self.pixel_size * self.pixel_height > self.max_pixels
        ):
            raise ValueError(
                f"Image too large: {self.pixel_size} x {self.pixel_height} pixels, "
                f"where {type(self).__name__} makes at most {self.max_pixels:,} "
                "(its max_pixels). Use a smaller box size or border."
            )
        self.modules = kwargs.pop("qrcode_modules")
        # The top left module of each finder pattern, as (row, column). A QR
        # Code has three, and a Micro QR Code (which passes its own) has one.
        self.eye_positions: tuple[tuple[int, int], ...] = kwargs.pop(
            "qrcode_eyes", ((0, 0), (0, width - 7), (width - 7, 0))
        )
        # The top left module of each 5x5 alignment pattern. Only a QR Code of
        # version 2 and up has them among the square codes, and rMQR Code
        # patterns, which are smaller, are drawn as part of the body.
        self.alignment_positions = _alignment_positions(width, self.modules_height)
        self._check_options(kwargs)
        self._img = self.new_image(**kwargs)
        self.init_new_image()

    @property
    def modules_count(self) -> int:
        """
        Matrix width in modules, excluding the border.
        """
        return self.width

    def _check_options(self, options: dict[str, Any]) -> None:
        if not self._checks_options:
            return
        unexpected = sorted(
            name
            for name, value in options.items()
            if not self._accepts_option(name, value)
        )
        if unexpected:
            msg = (
                f"{type(self).__name__} got unexpected arguments: "
                f"{', '.join(unexpected)}"
            )
            raise TypeError(msg)

    def _accepts_option(self, name: str, value: Any) -> bool:
        return self.accepted_options is not None and name in self.accepted_options

    def drawrect(self, row, col):  # noqa: B027 (optional, see needs_drawrect)
        """
        Draw a single rectangle of the QR code.

        Only called for a factory with ``needs_drawrect`` set and
        ``needs_context`` unset, so it does nothing unless overridden.
        """

    def _draw_all_modules(self) -> bool:
        """
        Draw every module at once, as ``drawrect()`` (or, with
        ``needs_context``, ``drawrect_context()``) for each would, and return
        ``True``; or return ``False`` to have them drawn one by one.
        """
        return False

    def drawrect_context(self, row: int, col: int, qr: QRCode):
        """
        Draw a single rectangle of the QR code given the surrounding context
        """
        raise NotImplementedError("BaseImage.drawrect_context")  # pragma: no cover

    def process(self):
        """
        Processes QR code after completion
        """
        raise NotImplementedError("BaseImage.process")  # pragma: no cover

    @abc.abstractmethod
    def save(self, stream, format=None):
        """
        Save the image to a path or binary stream, in ``format`` if given, else
        in the one a path's suffix names, else in the factory's ``kind``.
        """

    def show(self) -> None:
        """Preview the image on the desktop, or raise ViewerError."""
        from qrcode.image._display import show  # noqa: PLC0415

        show(self)

    def to_bytes(self, **kwargs) -> bytes:
        """
        Return the encoded image as ``bytes``.

        Keyword arguments are forwarded to :meth:`save`, so a factory which can
        write more than one format takes ``format=`` to choose it.
        """
        buffer = io.BytesIO()
        self.save(buffer, **kwargs)
        return buffer.getvalue()

    def to_data_uri(self, **kwargs) -> str:
        """
        The image as a ``data:`` URI, for ``<img src=...>`` or a CSS ``url()``.

        The keyword arguments are those of :meth:`save`, so a factory which can
        write more than one format takes ``format=`` to choose it.
        """
        format = _format_or_kind(kwargs.pop("format", None), kwargs.pop("kind", None))
        if format is not None:
            kwargs["format"] = format
        format = str(format or self.kind).upper()
        mime_type = _MIME_TYPES.get(format)
        if mime_type is None:
            raise ValueError(f"Cannot make a data URI of a {format} image")
        data = self.to_bytes(**kwargs)
        return f"data:{mime_type};base64,{base64.b64encode(data).decode()}"

    def pixel_box(self, row, col):
        """
        A helper method for pixel-based image generators that specifies the
        four pixel coordinates for a single rect.
        """
        x = (col + self.border) * self.box_size
        y = (row + self.border) * self.box_size
        return (
            (x, y),
            (x + self.box_size - 1, y + self.box_size - 1),
        )

    @abc.abstractmethod
    def new_image(self, **kwargs) -> Any:
        """
        Build the image class. Subclasses should return the class created.
        """

    def init_new_image(self):  # noqa: B027 (an optional hook)
        pass

    def warnings_for(self, qr: QRCode) -> Iterable[str]:
        """
        Warnings about making this image of this QR code, which
        ``make_image()`` gives. For example, that it may be hard to read.
        """
        return ()

    def get_image(self, **kwargs):
        """
        Return the image class for further processing.
        """
        return self._img

    def check_kind(self, kind):
        """
        Get the image type.
        """
        if kind is None:
            kind = self.kind
        elif isinstance(kind, str):
            kind = kind.upper()
        if self.allowed_kinds and kind not in self.allowed_kinds:
            raise ValueError(f"Cannot set {type(self).__name__} type to {kind}")
        return kind

    def _format_for_path(self, path) -> str | None:
        """
        The ``format`` which ``save(path)`` would use, or ``None`` for the
        default, so the ``qr`` script can make the bytes before it opens the
        file. Raises ``ValueError`` as ``save()`` would for the path's suffix.
        """
        self.check_path_kind(path)
        return None

    def check_path_kind(self, stream):
        """
        Raise a ``ValueError`` when ``stream`` is a path whose suffix names an
        image format which this factory's ``allowed_kinds`` don't include, as
        for a PNG-only factory saving to ``"code.pdf"``.
        """
        suffix_kind = _SUFFIX_KINDS.get(path_suffix(stream) or "")
        if self.allowed_kinds and suffix_kind and suffix_kind not in self.allowed_kinds:
            kinds = " or ".join(self.allowed_kinds)
            raise ValueError(
                f"Cannot save as {suffix_kind} to {os.fsdecode(stream)!r}: "
                f"{type(self).__name__} only writes {kinds}. Pass "
                f"format={self.allowed_kinds[0]!r} to save under that name anyway."
            )

    def is_eye(self, row: int, col: int) -> bool:
        """
        Find whether the referenced module is in an eye.
        """
        for top, left in self.eye_positions:
            if 0 <= row - top < 7 and 0 <= col - left < 7:
                return True
        return False

    @cached_property
    def _alignment_modules(self) -> dict[tuple[int, int], tuple[int, int]]:
        """
        Each module of an alignment pattern, with its place in the pattern.
        """
        return {
            (top + row, left + col): (row, col)
            for top, left in self.alignment_positions
            for row in range(5)
            for col in range(5)
        }

    def is_alignment(self, row: int, col: int) -> bool:
        """
        Find whether the referenced module is in an alignment pattern.
        """
        return (row, col) in self._alignment_modules

    def _pattern_rows(self) -> list[bytes]:
        """
        A number for each module, in rows: 1 in an eye, 2 in an alignment
        pattern and 0 elsewhere.
        """
        columns = range(len(self.modules[0]))
        cls = type(self)
        if (
            cls.is_eye is not BaseImage.is_eye
            or cls.is_alignment is not BaseImage.is_alignment
        ):
            return [
                bytes(
                    1
                    if self.is_eye(row, col)
                    else 2 * bool(self.is_alignment(row, col))
                    for col in columns
                )
                for row in range(len(self.modules))
            ]
        rows = [bytearray(len(columns)) for _ in self.modules]
        for positions, size, number in (
            (self.alignment_positions, 5, b"\2"),
            (self.eye_positions, 7, b"\1"),
        ):
            for top, left in positions:
                for row in rows[top : top + size]:
                    row[left : left + size] = number * size
        return list(map(bytes, rows))


class BaseImageWithDrawer(BaseImage):
    default_drawer_class: type[QRModuleDrawer]
    drawer_aliases: DrawerAliases = {}

    def get_default_module_drawer(self) -> QRModuleDrawer:
        return self.default_drawer_class()

    def get_default_eye_drawer(self) -> QRModuleDrawer:
        return self.default_drawer_class()

    needs_context = True

    module_drawer: QRModuleDrawer
    eye_drawer: QRModuleDrawer
    alignment_drawer: QRModuleDrawer

    def __init__(
        self,
        *args,
        body: QRModuleDrawer | str | None = None,
        eye: QRModuleDrawer | str | None = None,
        eye_center: str | None = None,
        alignment: str | None = None,
        **kwargs,
    ):
        body = _style_option(
            "body", body, "module_drawer", kwargs.pop("module_drawer", None)
        )
        legacy_eye = kwargs.pop("eye_drawer", None)
        # Legacy aliases drew individual modules, even inside finder patterns.
        if (
            isinstance(legacy_eye, str)
            and legacy_eye in self.drawer_aliases
            and legacy_eye != "square"
        ):
            if eye is not None:
                raise TypeError("Cannot pass both eye and eye_drawer")
            eye = self.get_drawer(legacy_eye)
            self._check_eye_drawer(eye)
            warnings.warn(
                f'eye_drawer="{legacy_eye}" is deprecated. Pass a {type(eye).__name__} instance to eye for module styling.',
                DeprecationWarning,
                stacklevel=_external_stacklevel(),
            )
        else:
            if legacy_eye is not None:
                self._check_eye_drawer(legacy_eye)
            eye = _style_option("eye", eye, "eye_drawer", legacy_eye)
        self.module_drawer = self.get_drawer(body) or self.get_default_module_drawer()
        if isinstance(eye, str) or eye_center is not None:
            if eye is not None and not isinstance(eye, str):
                msg = "eye_center requires a named eye style"
                raise ValueError(msg)
            if eye == "square" and eye_center is None:
                self.eye_drawer = self.get_default_eye_drawer()
            else:
                self.eye_drawer = EyeDrawer(eye, eye_center)
        else:
            self.eye_drawer = eye or self.get_default_eye_drawer()
            self._check_eye_drawer(self.eye_drawer)
        _check_alignment(alignment)
        if alignment is None:
            self.alignment_drawer = self.eye_drawer
        elif alignment == "body":
            self.alignment_drawer = self.module_drawer
        elif alignment == "square":
            self.alignment_drawer = self.get_default_eye_drawer()
        else:
            self.alignment_drawer = EyeDrawer(alignment)
        super().__init__(*args, **kwargs)

    @staticmethod
    def _check_eye_drawer(drawer):
        if not getattr(drawer, "supports_eyes", True):
            msg = 'Dotted eyes are unsupported. Use body="circle" for dots or eye_center="circle" for a circular centre.'
            raise ValueError(msg)

    def draw_eye(self, x, y, contours):
        msg = f"{type(self).__name__} does not support whole eyes"
        raise NotImplementedError(msg)

    def get_drawer(self, drawer: QRModuleDrawer | str | None) -> QRModuleDrawer | None:
        if not isinstance(drawer, str):
            return drawer
        if drawer not in self.drawer_aliases:
            if not self.drawer_aliases:
                raise ValueError(f"{type(self).__name__} has no drawer aliases")
            valid = ", ".join(sorted(self.drawer_aliases))
            raise ValueError(
                f"Unknown drawer {drawer!r} for {type(self).__name__}; "
                f"expected one of {valid}"
            )
        drawer_cls, kwargs = self.drawer_aliases[drawer]
        return drawer_cls(**kwargs)

    def init_new_image(self):
        self.module_drawer.initialize(img=self)
        self.eye_drawer.initialize(img=self)
        self.alignment_drawer.initialize(img=self)

        return super().init_new_image()

    def _drawer_for(self, row: int, col: int) -> QRModuleDrawer:
        """The drawer of the module here: of an eye, an alignment pattern or data."""
        if self.is_eye(row, col):
            return self.eye_drawer
        if self.is_alignment(row, col):
            return self.alignment_drawer
        return self.module_drawer

    def drawrect_context(self, row: int, col: int, qr: QRCode):
        box = self.pixel_box(row, col)
        drawer = self._drawer_for(row, col)
        is_active: bool | ActiveWithNeighbors = (
            qr.active_with_neighbors(row, col)
            if drawer.needs_neighbors
            else bool(qr.modules[row][col])
        )

        # Usually set already, unless a subclass has this draw another module.
        outer, self._drawing = self._drawing, (row, col)
        drawer.drawrect(box, is_active)
        self._drawing = outer

    def _module_at(self, x, y) -> tuple[int, int]:
        """
        The row and column of the module a drawer was given the corner of.

        Only worked out from the corner, which a subclass may have moved by
        overriding ``pixel_box()``, if the image isn't being made.
        """
        return self._drawing or (
            y // self.box_size - self.border,
            x // self.box_size - self.border,
        )
