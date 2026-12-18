from __future__ import annotations

import abc
import base64
import io
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

from qrcode.image.styles.moduledrawers.base import QRModuleDrawer

if TYPE_CHECKING:
    from collections.abc import Iterable

    from qrcode.main import ActiveWithNeighbors, QRCode


_MIME_TYPES = {
    "GIF": "image/gif",
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "SVG": "image/svg+xml",
    "WEBP": "image/webp",
}

DrawerAliases = dict[str, tuple[type[QRModuleDrawer], dict[str, Any]]]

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
        self.box_size: int = box_size
        self.pixel_size: int = (self.width + self.border * 2) * self.box_size
        self.modules = kwargs.pop("qrcode_modules")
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
    def save(self, stream, kind=None):
        """
        Save the image file.
        """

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
        kind = str(kwargs.get("format") or kwargs.get("kind") or self.kind).upper()
        mime_type = _MIME_TYPES.get(kind)
        if mime_type is None:
            raise ValueError(f"Cannot make a data URI of a {kind} image")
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

    def is_eye(self, row: int, col: int) -> bool:
        """
        Find whether the referenced module is in an eye.
        """
        return (
            (row < 7 and col < 7)
            or (row < 7 and self.width - col < 8)
            or (self.width - row < 8 and col < 7)
        )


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

    def __init__(
        self,
        *args,
        module_drawer: QRModuleDrawer | str | None = None,
        eye_drawer: QRModuleDrawer | str | None = None,
        **kwargs,
    ):
        self.module_drawer = (
            self.get_drawer(module_drawer) or self.get_default_module_drawer()
        )
        # The eye drawer can be overridden by another module drawer as well,
        # but you have to be more careful with these in order to make the QR
        # code still parseable
        self.eye_drawer = self.get_drawer(eye_drawer) or self.get_default_eye_drawer()
        super().__init__(*args, **kwargs)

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

        return super().init_new_image()

    def drawrect_context(self, row: int, col: int, qr: QRCode):
        box = self.pixel_box(row, col)
        drawer = self.eye_drawer if self.is_eye(row, col) else self.module_drawer
        is_active: bool | ActiveWithNeighbors = (
            qr.active_with_neighbors(row, col)
            if drawer.needs_neighbors
            else bool(qr.modules[row][col])
        )

        drawer.drawrect(box, is_active)
