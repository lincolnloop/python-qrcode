#!/usr/bin/env python
"""
Convert stdin (or the data argument) to a QR Code.

When stdout is a terminal the QR Code is printed as Unicode block art; when
stdout is redirected or --output is set an image or text file is written (PNG
by default, SVG for .svg, text for .txt, or Pillow formats by suffix).

Put -- before data which may start with a dash, so that it isn't read as an
option: qr -- "$data"
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import warnings
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import qrcode
from qrcode.image.base import _SUFFIX_KINDS, BaseImageWithDrawer
from qrcode.image.styles.body import BODY_SHAPES
from qrcode.image.styles.eyes import _CENTER_PROFILES, _FRAME_PROFILES

if TYPE_CHECKING:
    from collections.abc import Iterable

    from qrcode.image.base import BaseImage

# Let the Windows console show the ANSI colors of terminal output.
if sys.platform == "win32":  # pragma: no cover
    import colorama

    colorama.just_fix_windows_console()

default_factories = {
    k: v for k, v in qrcode.image.FACTORIES.items() if k != "styled-pil"
}

error_correction = {
    "L": qrcode.ERROR_CORRECT_L,
    "M": qrcode.ERROR_CORRECT_M,
    "Q": qrcode.ERROR_CORRECT_Q,
    "H": qrcode.ERROR_CORRECT_H,
}


RMQR_HEIGHTS = (7, 9, 11, 13, 15, 17)

# The make_image() arguments of the image options.
IMAGE_OPTIONS = {
    "fill_color": "--fill-color",
    "back_color": "--back-color",
    "eye_color": "--eye-color",
    "body": "--body",
    "eye": "--eye",
    "eye_center": "--eye-center",
    "alignment": "--alignment",
    "embedded_image_path": "--logo",
    "embedded_image_ratio": "--logo-ratio",
}


def _logo_ratio(value: str) -> float:
    """An argparse type for --logo-ratio: more than 0, and at most 1."""
    try:
        ratio = float(value)
    except ValueError:
        ratio = None
    if ratio is None or not 0 < ratio <= 1:
        msg = f"expected a number more than 0 and at most 1, got {value!r}"
        raise argparse.ArgumentTypeError(msg)
    return ratio


def _whole_number(minimum: int):
    """An argparse type for a whole number of at least ``minimum``."""

    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError:
            number = None
        if number is None or number < minimum:
            msg = f"expected a whole number of {minimum} or more, got {value!r}"
            raise argparse.ArgumentTypeError(msg)
        return number

    return parse


class _VersionAction(argparse.Action):
    """
    Print the version, looking it up only when asked. It is slow to find, and
    there is none when running from a copy of the source which isn't installed.
    """

    def __call__(self, parser, namespace, values, option_string=None):
        try:
            version = metadata.version("qrcode")
        except metadata.PackageNotFoundError:
            version = "unknown"
        # As argparse does for --help, there being no stdout under pythonw.
        print(version, file=sys.stdout or sys.stderr)
        parser.exit()


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qr",
        usage="%(prog)s [options] [--] [data]",
        description=(__doc__ or "").strip(),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "data",
        nargs="*",
        help="The data to encode. Read from stdin when not given, less one "
        "trailing newline (as echo adds).",
    )
    parser.add_argument(
        "--version",
        action=_VersionAction,
        nargs=0,
        help="show program's version number and exit",
    )

    symbol = parser.add_argument_group("symbol options")
    kind = symbol.add_mutually_exclusive_group()
    kind.add_argument(
        "--micro",
        action="store_true",
        help="Make a Micro QR Code (versions M1 to M4), which holds much less "
        "data: 35 digits or 15 bytes at most. The error correction level "
        "defaults to the lowest of the smallest version which fits (and has "
        "no H), the border to 2 and the mask patterns are 0-3.",
    )
    kind.add_argument(
        "--rmqr",
        action="store_true",
        help="Make an rMQR Code (Rectangular Micro QR Code), a strip from 7 "
        "to 17 modules high: the version with the smallest area which fits "
        "the data, which is at most 361 digits or 150 bytes. The error "
        "correction level is M or H, the border defaults to 2 and there is "
        "one mask pattern.",
    )
    symbol.add_argument(
        "--rows",
        type=int,
        choices=RMQR_HEIGHTS,
        metavar="ROWS",
        help="Make an rMQR Code with this many rows of modules (7, 9, 11, 13, "
        "15 or 17): the version with the smallest area of that height which "
        "fits the data. Implies --rmqr.",
    )
    symbol.add_argument(
        "--qr-version",
        metavar="VERSION",
        help="Make this version, rather than the smallest which fits the "
        "data: 1 to 40, M1 to M4 for a Micro QR Code, or the name of an rMQR "
        "version such as R13x43. M1 to M4 imply --micro, and an rMQR name "
        "--rmqr.",
    )
    symbol.add_argument(
        "--error-correction",
        type=str.upper,
        choices=list(error_correction),
        metavar="LEVEL",
        help="The error correction level to use: L (7%%), M (15%%, default), "
        "Q (25%%) or H (30%%), in either case. With --logo, the default is H. "
        "With --micro, the default is "
        "the lowest level of the version used, and there is no H. With --rmqr, "
        "there is only M and H.",
    )
    symbol.add_argument(
        "--mask-pattern",
        type=_whole_number(0),
        metavar="PATTERN",
        help="The mask pattern (0-7, or 0-3 with --micro) to use. By default "
        "the pattern that scores best under the standard rules is chosen "
        "automatically. An rMQR Code has only one.",
    )
    symbol.add_argument(
        "--no-optimize",
        dest="optimize",
        action="store_const",
        const=0,
        help="Encode the data as a single chunk rather than splitting it into "
        "the numeric, alphanumeric and byte chunks which make the smallest "
        "code.",
    )
    # The 8.x spelling: 0 is --no-optimize, and other numbers the default.
    symbol.add_argument("--optimize", type=int, help=argparse.SUPPRESS)

    image = parser.add_argument_group("image options")
    image.add_argument(
        "--factory",
        help="Full python path to the image factory class to "
        "create the image with. You can use the following shortcuts to the "
        f"built-in image factory classes: {commas(default_factories)}. "
        "A full path is imported, so only give one which you trust.",
    )
    image.add_argument(
        "--body",
        metavar="SHAPE",
        help=f"The shape of the data modules. {get_drawer_help()}. "
        "Ignored for implicit text output (terminal, --text, .txt); "
        "rejected with --factory=text.",
    )
    # The 8.x name of --body.
    image.add_argument("--factory-drawer", dest="body", help=argparse.SUPPRESS)
    image.add_argument(
        "--eye",
        choices=list(_FRAME_PROFILES),
        metavar="STYLE",
        help="The style of the three finder patterns (the eyes): "
        f"{commas(_FRAME_PROFILES)}. The center follows it unless "
        "--eye-center is given. A Micro QR or rMQR Code keeps a square frame, "
        "as scanners find it by its outline. Ignored for implicit text output.",
    )
    image.add_argument(
        "--eye-center",
        choices=list(_CENTER_PROFILES),
        metavar="STYLE",
        help=f"The style of the centers of the eyes: {commas(_CENTER_PROFILES)}. "
        "Ignored for implicit text output.",
    )
    image.add_argument(
        "--alignment",
        choices=[*_FRAME_PROFILES, "body"],
        metavar="STYLE",
        help="The style of the small alignment patterns, which codes of version "
        f"2 and up have: {commas(_FRAME_PROFILES)}, or body to draw them with "
        "the data modules. They follow --eye unless given. Not for --rmqr. "
        "Ignored for implicit text output.",
    )
    image.add_argument(
        "--logo",
        metavar="PATH",
        help="An image (PNG, or any format Pillow reads) to put in the middle "
        "of the code. The error correction level defaults to H, which reads "
        "best with part of the code covered. Not for an rMQR Code. Ignored "
        "for implicit text output.",
    )
    image.add_argument(
        "--logo-ratio",
        type=_logo_ratio,
        metavar="RATIO",
        help="The width of the --logo as a fraction of the code's, more than "
        "0 and at most 1 (default: 0.25). A larger logo covers more of the "
        "code and is harder to read.",
    )
    image.add_argument(
        "--box-size",
        type=_whole_number(1),
        default=10,
        metavar="SIZE",
        help="The size of each box in pixels, or in SVG units (default: 10). "
        "Ignored for text output.",
    )
    image.add_argument(
        "--border",
        type=_whole_number(0),
        metavar="BOXES",
        help="The border thickness in boxes (default: 4, the minimum in the "
        "specification, or 2 with --micro or --rmqr).",
    )
    image.add_argument(
        "--fill-color",
        metavar="COLOR",
        help="Foreground color for the QR modules (e.g. 'black', '#1d3557'). "
        "Ignored for implicit text output (terminal, --text, .txt); "
        "rejected with --factory=text.",
    )
    image.add_argument(
        "--back-color",
        metavar="COLOR",
        help="Background color (e.g. 'white', 'transparent', '#f1faee'). "
        "Ignored for implicit text output (terminal, --text, .txt); "
        "rejected with --factory=text.",
    )
    image.add_argument(
        "--eye-color",
        metavar="COLOR",
        help="An opaque color for the eyes, the large corner squares (a Micro QR "
        "or rMQR Code has one). They match the rest of the code unless given. "
        "Ignored for implicit text output (terminal, --text, .txt); rejected "
        "with --factory=text.",
    )

    output = parser.add_argument_group("output options")
    output.add_argument(
        "-o",
        "--output",
        metavar="PATH",
        help="The output file, or '-' for stdout (the default). A '.svg' "
        "suffix selects the 'svg-path' factory and a '.txt' suffix the 'text' "
        "factory when --factory and --text are not given; a PNG ('.png', or "
        "stdout) is written by the built-in 'png' factory, or by Pillow for "
        "a colour or logo which only Pillow reads; with Pillow, other "
        "suffixes pick that format. A suffix the selected factory can't write "
        "is an error.",
    )
    output.add_argument(
        "--text",
        action="store_true",
        help="Write Unicode block art, as in a terminal, even if stdout is "
        "redirected or --output is set, whatever its suffix.",
    )
    output.add_argument(
        "--invert",
        action="store_true",
        help="Swap the solid and empty blocks of text output, for light text "
        "on a dark background. Terminal output is always light on dark.",
    )
    # The 8.x name of --text.
    output.add_argument(
        "--ascii", dest="text", action="store_true", help=argparse.SUPPRESS
    )
    return parser


def main(args=None):
    if args is None:
        args = sys.argv[1:]

    parser = make_parser()

    # Wrap parser.error in a typed NoReturn function for better typing.
    def raise_error(msg: str) -> NoReturn:
        parser.error(msg)
        raise  # pragma: no cover # noqa: PLE0704

    opts = parser.parse_args(args)

    def show_warning(message, *args, **kwargs):
        sys.stderr.write(f"{parser.prog}: warning: {message}\n")

    # Warnings, such as that a logo may make the code hard to read, are shown
    # as the script's own rather than with the line of the library's code.
    with warnings.catch_warnings():
        warnings.simplefilter("default")
        warnings.showwarning = show_warning
        _run(opts, raise_error)


def _run(opts, raise_error) -> None:
    if opts.output == "-":
        opts.output = None

    if len(opts.data) > 1:
        raise_error(
            f"Got {len(opts.data)} data arguments, expected one: quote data "
            'which contains spaces, such as qr "hello world"'
        )
    if not opts.data and (sys.stdin is None or _isatty(sys.stdin)):
        raise_error("No data: give it as an argument or pipe it in")
    if not opts.output and sys.stdout is None:
        raise_error("No stdout: use --output to write the code to a file")

    for message in _symbol_option_errors(opts):
        raise_error(message)

    if opts.factory:
        try:
            if opts.factory.lower() in qrcode.image.FACTORIES:
                image_factory = qrcode.image.resolve_factory(opts.factory)
            else:
                image_factory = get_factory(opts.factory)
        except (AttributeError, ImportError, ValueError) as e:
            raise_error(str(e))
        if not (
            isinstance(image_factory, type)
            and issubclass(image_factory, qrcode.image.BaseImage)
        ):
            raise_error(f"--factory={opts.factory} is not an image factory class")
        if opts.text and image_factory is not qrcode.image.TextImage:
            raise_error(f"--text can't be used with --factory={opts.factory}")
    else:
        image_factory = _infer_factory(opts.output, opts.text)
    # Text the script chose itself, which ignores the image styling options.
    implicit_text = not opts.factory and image_factory is qrcode.image.TextImage

    # A rendered logo covers part of the code, so it is best read with the
    # most error correction. Micro QR codes have no H, and implicit text
    # output does not render a logo.
    logo_level = "H" if opts.logo and not (opts.micro or implicit_text) else None
    level = opts.error_correction or logo_level
    try:
        if opts.rmqr:
            qr = qrcode.RMQRCode(
                box_size=opts.box_size,
                border=2 if opts.border is None else opts.border,
                error_correction=level or "M",
                image_factory=image_factory,
                height=opts.rows,
                version=opts.qr_version,
            )
        elif opts.micro:
            qr = qrcode.MicroQRCode(
                version=opts.qr_version,
                box_size=opts.box_size,
                border=2 if opts.border is None else opts.border,
                error_correction=level,
                mask_pattern=opts.mask_pattern,
                image_factory=image_factory,
            )
        else:
            qr = qrcode.QRCode(
                version=opts.qr_version,
                box_size=opts.box_size,
                border=4 if opts.border is None else opts.border,
                error_correction=error_correction[level or "M"],
                mask_pattern=opts.mask_pattern,
                image_factory=image_factory,
            )
    except (TypeError, ValueError) as e:  # pragma: no cover
        raise_error(str(e))

    if opts.data:
        data = opts.data[0].encode(errors="surrogateescape")
    else:
        data = getattr(sys.stdin, "buffer", sys.stdin).read()
        if isinstance(data, str):  # A text-only stream, such as an io.StringIO.
            data = data.encode(errors="surrogateescape")
        # The newline which echo, or the end of a file, adds isn't part of
        # the data. Give the data as an argument to keep one.
        if data.endswith(b"\n"):
            data = data[:-2] if data.endswith(b"\r\n") else data[:-1]
    if opts.optimize is None:
        qr.add_data(data)
    else:
        qr.add_data(data, optimize=opts.optimize)

    try:
        # A version which is asked for is kept, rather than grown to fit.
        qr.make(fit=opts.qr_version is None)
    except qrcode.exceptions.DataOverflowError as e:
        if opts.qr_version is None:
            raise_error(str(e))
        raise_error(f"The data doesn't fit --qr-version={opts.given_version}: {e}")

    kwargs = {}
    if implicit_text and not opts.output and not opts.text:
        kwargs["tty"] = True
    if opts.invert:
        kwargs["invert"] = True
    if not implicit_text:
        for name, option in IMAGE_OPTIONS.items():
            value = getattr(opts, option[2:].replace("-", "_"))
            if value is not None:
                kwargs[name] = value
    factory_name = _factory_name(opts.factory, image_factory)
    for name in kwargs.keys() - {"tty"}:
        if not _takes_option(image_factory, name):
            option = IMAGE_OPTIONS.get(name, "--" + name)
            raise_error(f"--factory={factory_name} doesn't take {option}")
    if "body" in kwargs:
        shapes = _body_names(image_factory)
        if kwargs["body"] not in shapes:
            raise_error(
                f"Unknown --body={kwargs['body']} for --factory={factory_name}: "
                f"use {commas(sorted(shapes))}"
            )
    try:
        try:
            img = qr.make_image(**kwargs)
        except (TypeError, ValueError):
            # The built-in PNG writer reads fewer colours and only PNG logos,
            # so leave anything else it was picked for to Pillow.
            if opts.factory or image_factory is not qrcode.image.PngImage:
                raise
            if not _has_pil():
                raise
            image_factory = qrcode.image.resolve_factory("pil")
            img = qr.make_image(image_factory=image_factory, **kwargs)
    except (TypeError, ValueError) as e:
        raise_error(str(e))
    except OSError as e:
        raise_error(f"Can't read --logo={opts.logo}: {e.strerror or e}")

    if image_factory is qrcode.image.TextImage and not opts.output:
        _ensure_stdout_can_print_blocks()
        # Not img.show(), as print() does nothing, silently, without a stdout.
        sys.stdout.write(str(img))
        sys.stdout.flush()
        return

    if not opts.output:
        output = img.to_bytes()
    elif image_factory is qrcode.image.TextImage and opts.text:
        # --text writes text whatever the suffix.
        output = img.to_bytes(format="TEXT")
    else:
        try:
            format = img._format_for_path(opts.output)
        except ValueError:
            raise_error(_suffix_error(opts, factory_name))
        try:
            output = img.to_bytes(format=format) if format else img.to_bytes()
        except (OSError, ValueError) as e:  # pragma: no cover
            raise_error(str(e))

    if opts.output:
        try:
            Path(opts.output).write_bytes(output)
        except OSError as e:
            raise_error(f"Can't write {opts.output}: {e.strerror or e}")
        return

    if _isatty(sys.stdout) and not _is_text(output):
        raise_error(
            "Won't write image data to a terminal: use --output, or redirect "
            "stdout to a file"
        )
    sys.stdout.flush()
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(output)
        buffer.flush()
    elif _is_text(output):  # A text-only stream, such as an io.StringIO.
        sys.stdout.write(output.decode())
    else:
        raise_error("Can't write image data to a text stream: use --output")


def _symbol_option_errors(opts) -> Iterable[str]:
    """
    Check the options which the kind of symbol limits, so that the errors name
    the options rather than the library's arguments.
    """
    opts.given_version = opts.qr_version
    if opts.qr_version is not None:
        yield from _check_version(opts)
    if opts.rows is not None:
        if opts.micro:
            yield "--rows is for an rMQR Code, not --micro"
        if opts.qr_version is not None:
            yield "Give --rows or --qr-version, not both"
        opts.rmqr = True
    if opts.micro or opts.rmqr:
        kind = "--micro" if opts.micro else "--rmqr"
        if opts.eye not in (None, "square"):
            yield (
                f"--eye can't be used with {kind}: scanners find the code by "
                "the outline of its finder pattern. Use --eye-center to style "
                "the center"
            )
    if opts.rmqr and opts.alignment not in (None, "body"):
        yield "--alignment can't be used with --rmqr yet"
    if opts.logo_ratio is not None and opts.logo is None:
        yield "--logo-ratio is for --logo"
    if opts.rmqr:
        if opts.logo is not None:
            yield (
                "--logo can't be used with --rmqr: a logo would cover most of "
                "the rows of a code this low"
            )
        if opts.error_correction in ("L", "Q"):
            yield "An rMQR Code has only error correction levels M and H"
        if opts.mask_pattern is not None:
            yield "--mask-pattern can't be used with --rmqr: it has one mask pattern"
    elif opts.micro:
        if opts.qr_version == 1 and opts.error_correction is not None:
            yield (
                "Micro QR version M1 only detects errors, so it has no "
                "--error-correction level: leave it out, or use M2 to M4"
            )
        elif opts.qr_version in (2, 3) and opts.error_correction in ("Q", "H"):
            yield (
                f"Micro QR version M{opts.qr_version} has no error correction "
                f"level {opts.error_correction}: use L or M, or M4 for Q"
            )
        elif opts.error_correction == "H":
            yield "A Micro QR Code has no error correction level H: use L, M or Q"
        if opts.mask_pattern is not None and opts.mask_pattern > 3:
            yield (
                f"--mask-pattern={opts.mask_pattern} is too high for --micro, "
                "which has mask patterns 0 to 3"
            )
    elif opts.mask_pattern is not None and opts.mask_pattern > 7:
        yield f"--mask-pattern={opts.mask_pattern} is too high: use 0 to 7"


def _check_version(opts) -> Iterable[str]:
    """
    Turn --qr-version into the version the code takes, and make M1 to M4 a
    Micro QR Code and an rMQR name an rMQR Code.
    """
    version = opts.qr_version.strip()
    if re.fullmatch(r"[0-9]+", version):
        number = int(version)
        if opts.rmqr:
            yield (
                f"--qr-version={version} isn't an rMQR version: give its "
                "name, such as R13x43"
            )
        elif opts.micro and not 1 <= number <= 4:
            yield f"--qr-version={version} isn't a Micro QR version: use M1 to M4"
        elif not 1 <= number <= 40:
            yield f"--qr-version={version} isn't a version: use 1 to 40"
        opts.qr_version = number
    elif re.fullmatch(r"[Mm][1-4]", version):
        if opts.rmqr:
            yield f"--qr-version={version} is a Micro QR version, not --rmqr"
        opts.micro = True
        opts.qr_version = int(version[1])
    elif version.upper().replace("X", "x") in qrcode.rmqr.VERSIONS:
        if opts.micro:
            yield f"--qr-version={version} is an rMQR version, not --micro"
        opts.rmqr = True
        opts.qr_version = version
    else:
        yield (
            f"--qr-version={version} isn't a version: use 1 to 40, M1 to M4, "
            "or an rMQR version such as R13x43"
        )


def _factory_name(given: str | None, factory: type[BaseImage] | None) -> str:
    """The name to give a factory in an error: its shortcut, if it has one."""
    if given:
        return given
    if factory is None:
        return "pil" if _has_pil() else "png"
    path = f"{factory.__module__}.{factory.__qualname__}"
    for name, factory_path in default_factories.items():
        if factory_path == path:
            return name
    return path  # pragma: no cover


def _has_pil() -> bool:
    try:
        import PIL  # noqa: F401, PLC0415
    except ImportError:
        return False
    return True


def _takes_option(factory: type[BaseImage] | None, name: str) -> bool:
    """
    Whether ``factory`` takes the image option ``name``: as far as can be told,
    as only the built-in factories, and those which name theirs, say.
    """
    if name == "body":
        return bool(_body_names(factory))
    if factory is None:
        return True
    # These take the eye styles themselves, before checking the other options.
    if name in ("eye", "eye_center", "alignment") and issubclass(
        factory, BaseImageWithDrawer
    ):
        return True
    if not factory._checks_options:
        return True
    return name in (factory.accepted_options or ())


def _suffix_error(opts, factory_name: str) -> str:
    suffix = Path(opts.output).suffix.lower()
    kind = _SUFFIX_KINDS.get(suffix, suffix)
    # The script picks the factory for these itself without --factory.
    hint = {
        "SVG": "Leave out --factory, or use an SVG one such as svg-path",
        "TEXT": "Leave out --factory",
    }.get(kind, "Use another file name or factory")
    return (
        f"Can't write {opts.output}: the {factory_name} factory doesn't "
        f"write {kind} files. {hint}."
    )


def _infer_factory(output: str | None, text: bool) -> type[BaseImage] | None:
    """
    The factory for when --factory isn't given: text for --text, a terminal
    or a '.txt' file, 'svg-path' for a '.svg' file, 'png' for a '.png' file or
    stdout (which is quicker than Pillow, and makes the same picture), else
    the default.
    """
    if text or (not output and _stdout_is_tty()):
        return qrcode.image.TextImage
    suffix = Path(output).suffix.lower() if output else ""
    if suffix == ".svg":
        return qrcode.image.SvgPathImage
    if suffix == ".txt":
        return qrcode.image.TextImage
    if suffix == ".png" or not output:
        return qrcode.image.PngImage
    return None


def _stdout_is_tty() -> bool:
    return _isatty(sys.stdout)


def _isatty(stream) -> bool:
    try:
        return os.isatty(stream.fileno())
    except (AttributeError, OSError, ValueError):  # No file descriptor.
        return False


def _is_text(output: bytes) -> bool:
    """Whether output is UTF-8 text, such as SVG, which is safe to print."""
    try:
        output.decode()
    except UnicodeDecodeError:
        return False
    return True


def _ensure_stdout_can_print_blocks() -> None:
    """
    Switch stdout to UTF-8 if it can't encode the block characters.

    Windows uses the ANSI code page for redirected output, which lacks them.
    """
    if getattr(sys.stdout, "encoding", None) is None:
        return
    try:
        "\u2588\u2580\u2584".encode(sys.stdout.encoding)
    except UnicodeEncodeError:
        sys.stdout.reconfigure(encoding="utf-8")


def get_factory(module: str) -> type[BaseImage]:
    if "." not in module:
        raise ValueError(
            f"Unknown image factory {module!r}: use {commas(default_factories)}, "
            "or the full python path to a factory class"
        )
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
