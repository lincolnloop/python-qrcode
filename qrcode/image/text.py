"""
Text output: the QR code drawn with Unicode half-block characters, two module
rows to each line of text.
"""

from __future__ import annotations

import os
from itertools import groupby

from qrcode.image.base import MAX_MODULES, BaseImage, _format_or_kind

# A space, an upper half, a lower half and a full block, indexed by whether the
# upper module (bit 0) and the lower one (bit 1) of a character are dark.
# The space is a no-break space, as cp437 code 255 always gave.
_BLOCKS = ("\xa0", "\u2580", "\u2584", "\u2588")

_TTY_BACKGROUND = "\x1b[48;5;232m"
_TTY_DARK_FOREGROUND = "\x1b[38;5;232m"
_TTY_FOREGROUND = "\x1b[38;5;255m"
_TTY_RESET = "\x1b[0m"


class TextImage(BaseImage):
    """
    The QR code as text, which ``str(img)`` returns and :meth:`save`
    writes as UTF-8.

    ``box_size`` doesn't apply: each module is half a character.

    :param invert: swap the solid and empty characters, for light text on a
        dark background.
    :param tty: add ANSI codes for white on black, which also inverts.
    """

    kind = "TEXT"
    allowed_kinds = ("TEXT",)
    needs_drawrect = False
    accepted_options = frozenset({"invert", "tty"})
    # The most modules the text may have, border included, so that a border
    # from untrusted input can't use up the memory. None is no limit.
    max_modules: int | None = MAX_MODULES

    def new_image(self, invert=False, tty=False):
        width, height = self._modules_size
        if self.max_modules is not None and width * height > self.max_modules:
            raise ValueError(
                f"Text too large: {width} x {height} modules is more than "
                f"{type(self).__name__}.max_modules ({self.max_modules}). Use a "
                "smaller border, or set max_modules to allow it."
            )
        for name, value in (("invert", invert), ("tty", tty)):
            if not isinstance(value, bool):
                raise TypeError(f"{name} must be a boolean")
        self.tty = tty
        self.invert = invert or tty

    def get_image(self, **kwargs) -> str:
        return str(self)

    def __str__(self) -> str:
        """Return the QR code as text, ending with a newline."""
        size = self.width
        height = self.modules_height
        border = self.border
        invert = self.invert
        blocks = _BLOCKS[::-1] if invert else _BLOCKS
        modules = self.modules

        blank = [False] * size

        def get_row(index: int):
            return modules[index] if 0 <= index < height else blank

        output = []
        for row in range(-border, height + border, 2):
            if self.tty and not border and row == height - 1:
                # A space would take the terminal's background, which may be
                # light. Paint both colours as upper halves, leaving the
                # unused lower halves in the terminal's own background.
                for active, run in groupby(modules[row]):
                    output.append(_TTY_DARK_FOREGROUND if active else _TTY_FOREGROUND)
                    output.append(_BLOCKS[1] * len(list(run)))
                output.append(_TTY_RESET + "\n")
                continue
            if self.tty:
                if row < height + border - 1:
                    output.append(_TTY_BACKGROUND)
                output.append(_TTY_FOREGROUND)
            upper = get_row(row)
            lower = get_row(row + 1)
            # Inverted, the unused lower half of the last line stays dark,
            # including under the side borders, so that the light quiet zone
            # isn't lost against a dark background.
            edge = blocks[0]
            if invert and row + 1 == height + border:
                lower = [True] * size
                edge = blocks[2]
            padding = edge * border
            output.append(padding)
            output.append(
                "".join(
                    blocks[top + (bottom << 1)]
                    for top, bottom in zip(upper, lower, strict=True)
                )
            )
            output.append(padding)
            if self.tty:
                output.append(_TTY_RESET)
            output.append("\n")
        return "".join(output)

    def show(self) -> None:
        """Print the QR code to standard output."""
        print(str(self), end="", flush=True)  # noqa: T201

    def save(self, stream, format=None, *, kind=None):
        """
        Write the text to a path or stream: as UTF-8 to a path or a binary
        stream, as ``str`` to a text stream (one with an ``encoding``).
        """
        format = _format_or_kind(format, kind)
        if format is None:
            self.check_path_kind(stream)
        self.check_kind(format)
        text = str(self)
        if isinstance(stream, (str, bytes, os.PathLike)):
            with open(stream, "wb") as f:  # noqa: PTH123 (Path rejects bytes PathLike)
                f.write(text.encode("utf-8"))
        elif hasattr(stream, "encoding"):
            stream.write(text)
        else:
            stream.write(text.encode("utf-8"))
