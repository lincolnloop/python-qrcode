#!/usr/bin/env python
"""
qr - Convert stdin (or the first argument) to a QR Code.

When stdout is a tty the QR Code is printed to the terminal; when stdout is
redirected or --output is set an image or text file is written (PNG by default,
SVG for .svg, text for .txt, or Pillow formats by suffix).

Put -- before data which may start with a dash, so that it isn't read as an
option: qr -- "$data"
"""

from __future__ import annotations

import optparse
import os
import sys
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import qrcode
from qrcode.image.styles.body import BODY_SHAPES

if TYPE_CHECKING:
    from collections.abc import Iterable

    from qrcode.image.base import BaseImage

# The next block is added to get the terminal to display properly on MS platforms
if sys.platform.startswith(("win", "cygwin")):  # pragma: no cover
    import colorama

    colorama.init()

default_factories = {
    k: v for k, v in qrcode.image.FACTORIES.items() if k != "styled-pil"
}

error_correction = {
    "L": qrcode.ERROR_CORRECT_L,
    "M": qrcode.ERROR_CORRECT_M,
    "Q": qrcode.ERROR_CORRECT_Q,
    "H": qrcode.ERROR_CORRECT_H,
}


def main(args=None):
    if args is None:
        args = sys.argv[1:]

    version = metadata.version("qrcode")
    parser = optparse.OptionParser(usage=(__doc__ or "").strip(), version=version)

    # Wrap parser.error in a typed NoReturn method for better typing.
    def raise_error(msg: str) -> NoReturn:
        parser.error(msg)
        raise  # pragma: no cover # noqa: PLE0704

    parser.add_option(
        "--factory",
        help="Full python path to the image factory class to "
        "create the image with. You can use the following shortcuts to the "
        f"built-in image factory classes: {commas(default_factories)}. "
        "A full path is imported, so only give one which you trust.",
    )
    parser.add_option(
        "--factory-drawer",
        help=f"Use an alternate drawer. {get_drawer_help()}. "
        "Ignored for implicit text output (TTY, --ascii, .txt); "
        "rejected with --factory=text.",
    )
    parser.add_option(
        "--micro",
        action="store_true",
        help="Make a Micro QR Code (versions M1 to M4), which holds much less "
        "data: 35 digits or 15 bytes at most. The error correction level "
        "defaults to the lowest of the smallest version which fits (and has "
        "no H), the border to 2 and the mask patterns are 0-3.",
    )
    parser.add_option(
        "--rmqr",
        action="store_true",
        help="Make an rMQR Code (Rectangular Micro QR Code), a strip from 7 "
        "to 17 modules high: the version with the smallest area which fits "
        "the data, which is at most 361 digits or 150 bytes. The error "
        "correction level is M or H, the border defaults to 2 and there is "
        "one mask pattern.",
    )
    parser.add_option(
        "--height",
        type=int,
        help="With --rmqr, the rows of modules (7, 9, 11, 13, 15 or 17) of "
        "the version, which is the one with the smallest area of that height "
        "which fits the data.",
    )
    parser.add_option(
        "--optimize",
        type=int,
        help="Use 0 to encode the data as a single chunk rather than "
        "splitting it into the numeric, alphanumeric and byte chunks which make "
        "the smallest QR code (the default). Other numbers are accepted for "
        "compatibility and turn optimizing on.",
    )
    parser.add_option(
        "--error-correction",
        type="choice",
        choices=sorted(error_correction.keys()),
        help="The error correction level to use. Choices are L (7%), "
        "M (15%, default), Q (25%), and H (30%). With --micro, the default "
        "is the lowest level of the version used, and there is no H. With "
        "--rmqr, there is only M and H.",
    )
    parser.add_option(
        "--box-size",
        type=int,
        default=10,
        help="The size of each box in pixels, or in SVG units (default: 10). "
        "Ignored for text output.",
    )
    parser.add_option(
        "--border",
        type=int,
        help="The border thickness in boxes (default: 4, the minimum in the "
        "specification, or 2 with --micro or --rmqr).",
    )
    parser.add_option(
        "--mask-pattern",
        type=int,
        help="The mask pattern (0-7, or 0-3 with --micro) to use. By default "
        "the pattern that scores best under the standard rules is chosen "
        "automatically. An rMQR Code has only one.",
    )
    parser.add_option(
        "--fill-color",
        help="Foreground color for the QR modules (e.g. 'black', '#1d3557'). "
        "Ignored for implicit text output (TTY, --ascii, .txt); "
        "rejected with --factory=text.",
    )
    parser.add_option(
        "--back-color",
        help="Background color (e.g. 'white', 'transparent', '#f1faee'). "
        "Ignored for implicit text output (TTY, --ascii, .txt); "
        "rejected with --factory=text.",
    )
    parser.add_option(
        "--ascii",
        help="Print as Unicode block art even if stdout is redirected or "
        "--output is set (ignored when --factory is given).",
        action="store_true",
    )
    parser.add_option(
        "--output",
        help="The output file. If not specified, output is sent to "
        "stdout. A '.svg' suffix selects the 'svg-path' factory "
        "and a '.txt' suffix the 'text' factory when --factory and --ascii are "
        "not given; with Pillow, other suffixes pick that format. A suffix "
        "the selected factory can't write is an error.",
    )

    opts, args = parser.parse_args(args)

    if opts.factory:
        try:
            if opts.factory.lower() in qrcode.image.FACTORIES:
                image_factory = qrcode.image.resolve_factory(opts.factory)
            else:
                image_factory = get_factory(opts.factory)
        except (AttributeError, ImportError, ValueError) as e:
            raise_error(str(e))
    else:
        image_factory = _infer_factory(opts.output, opts.ascii)
    # Text the script chose itself, which ignores the image styling options.
    implicit_text = not opts.factory and image_factory is qrcode.image.TextImage

    if opts.micro and opts.rmqr:
        raise_error("Use either --micro or --rmqr, not both")
    if opts.height is not None and not opts.rmqr:
        raise_error("--height is only for --rmqr")
    try:
        if opts.rmqr:
            qr = qrcode.RMQRCode(
                box_size=opts.box_size,
                border=2 if opts.border is None else opts.border,
                error_correction=opts.error_correction or "M",
                image_factory=image_factory,
                height=opts.height,
            )
            # It has only the one, so there is none to choose.
            qr.mask_pattern = opts.mask_pattern
        elif opts.micro:
            qr = qrcode.MicroQRCode(
                box_size=opts.box_size,
                border=2 if opts.border is None else opts.border,
                error_correction=opts.error_correction,
                mask_pattern=opts.mask_pattern,
                image_factory=image_factory,
            )
        else:
            qr = qrcode.QRCode(
                box_size=opts.box_size,
                border=4 if opts.border is None else opts.border,
                error_correction=error_correction[opts.error_correction or "M"],
                mask_pattern=opts.mask_pattern,
                image_factory=image_factory,
            )
    except (TypeError, ValueError) as e:
        raise_error(str(e))

    if args:
        data = args[0]
        data = data.encode(errors="surrogateescape")
    else:
        data = sys.stdin.buffer.read()
    if opts.optimize is None:
        qr.add_data(data)
    else:
        qr.add_data(data, optimize=opts.optimize)

    try:
        qr.make()
    except qrcode.exceptions.DataOverflowError as e:
        raise_error(str(e))

    kwargs = {}
    if implicit_text and not opts.output and not opts.ascii:
        kwargs["tty"] = True
    if not implicit_text and opts.fill_color is not None:
        kwargs["fill_color"] = opts.fill_color
    if not implicit_text and opts.back_color is not None:
        kwargs["back_color"] = opts.back_color
    if opts.factory_drawer and not implicit_text:
        aliases = _body_names(qr.image_factory)
        if not aliases:
            raise_error("The selected factory has no drawer aliases.")
        if opts.factory_drawer not in aliases:
            raise_error(
                f"{opts.factory_drawer} factory drawer not found."
                f" Expected {commas(sorted(aliases))}"
            )
        kwargs["body"] = opts.factory_drawer
    try:
        img = qr.make_image(**kwargs)
    except (TypeError, ValueError) as e:
        raise_error(str(e))

    if opts.output:
        try:
            # --ascii writes text whatever the suffix.
            if implicit_text and opts.ascii:
                format = "TEXT"
            else:
                format = img._format_for_path(opts.output)
            data = img.to_bytes(format=format) if format else img.to_bytes()
        except (OSError, ValueError) as e:
            raise_error(str(e))
        Path(opts.output).write_bytes(data)
    elif image_factory is qrcode.image.TextImage:
        _ensure_stdout_can_print_blocks()
        img.save(sys.stdout)
        sys.stdout.flush()
    else:
        sys.stdout.flush()
        img.save(sys.stdout.buffer)


def _infer_factory(output: str | None, ascii: bool) -> type[BaseImage] | None:
    """
    The factory for when --factory isn't given: text for --ascii, a terminal
    or a '.txt' file, 'svg-path' for a '.svg' file, else the default.
    """
    if ascii or (not output and _stdout_is_tty()):
        return qrcode.image.TextImage
    suffix = Path(output).suffix.lower() if output else ""
    if suffix == ".svg":
        return qrcode.image.SvgPathImage
    if suffix == ".txt":
        return qrcode.image.TextImage
    return None


def _stdout_is_tty() -> bool:
    try:
        return os.isatty(sys.stdout.fileno())
    except (OSError, ValueError):  # No file descriptor, as for an io.StringIO.
        return False


def _ensure_stdout_can_print_blocks() -> None:
    """
    Switch stdout to UTF-8 if it can't encode the block characters.

    Windows uses the ANSI code page for redirected output, which lacks them.
    """
    try:
        "\u2588\u2580\u2584".encode(sys.stdout.encoding)
    except UnicodeEncodeError:
        sys.stdout.reconfigure(encoding="utf-8")


def get_factory(module: str) -> type[BaseImage]:
    if "." not in module:
        raise ValueError("The image factory is not a full python path")
    module, name = module.rsplit(".", 1)
    imp = __import__(module, {}, {}, [name])
    return getattr(imp, name)


def _body_names(factory):
    if factory is None or issubclass(factory, qrcode.image.PngImage):
        return BODY_SHAPES.keys()
    return getattr(factory, "drawer_aliases", {}).keys()


def get_drawer_help() -> str:
    help: dict[str, set] = {}

    for alias, module in default_factories.items():
        try:
            image = get_factory(module)
        except ImportError:  # pragma: no cover
            continue
        aliases = _body_names(image)
        if not aliases:
            continue
        factories = help.setdefault(commas(sorted(aliases)), set())
        factories.add(alias)

    return ". ".join(
        f"For {commas(sorted(factories), 'and')}, use: {aliases}"
        for aliases, factories in help.items()
    )


def commas(items: Iterable[str], joiner="or") -> str:
    items = tuple(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return f"{', '.join(items[:-1])} {joiner} {items[-1]}"


if __name__ == "__main__":  # pragma: no cover
    main()
