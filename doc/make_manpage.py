"""
Write the qr(1) man page from the qr script's argparse parser.

    python doc/make_manpage.py > doc/qr.1

(or ``just man``). A test checks that doc/qr.1 matches what this writes, so
regenerate it after changing an option.
"""

from __future__ import annotations

import argparse
import re
import sys

from qrcode.console_scripts import make_parser

SEE_ALSO = "https://github.com/lincolnloop/python-qrcode/"


def roff(text: str) -> str:
    """Escape text for roff: backslashes, minus signs and leading dots."""
    text = text.replace("\\", "\\e").replace("-", "\\-")
    return re.sub(r"^([.'])", r"\\&\1", text, flags=re.MULTILINE)


def paragraphs(text: str) -> list[str]:
    """Split text at blank lines and join each paragraph's lines."""
    return [" ".join(p.split()) for p in re.split(r"\n\s*\n", text.strip())]


def option_label(action: argparse.Action) -> str:
    if not action.option_strings:
        return action.metavar or action.dest
    names = ", ".join(f"\\fB{roff(name)}\\fR" for name in action.option_strings)
    if action.nargs == 0:
        return names
    metavar = action.metavar or action.dest.upper()
    return f"{names}=\\fI{roff(metavar)}\\fR"


def manpage(parser: argparse.ArgumentParser) -> str:
    # Python 3.14 colors the usage when it thinks the output is a terminal.
    parser.color = False
    formatter = parser._get_formatter()
    description = paragraphs(parser.description or "")
    lines = [
        ".\\\" Made by doc/make_manpage.py from the qr script's options.",
        f'.TH {parser.prog.upper()} 1 "" "qrcode" "User Commands"',
        ".SH NAME",
        f"{parser.prog} \\- {roff(description[0].rstrip('.'))}",
        ".SH SYNOPSIS",
        roff(parser.format_usage().removeprefix("usage: ").strip()),
        ".SH DESCRIPTION",
    ]
    for paragraph in description[1:]:
        lines += [roff(paragraph), ".PP"]
    lines.pop()
    for group in parser._action_groups:
        actions = [
            action
            for action in group._group_actions
            if action.help is not argparse.SUPPRESS
        ]
        if not actions:
            continue
        title = "ARGUMENTS" if group.title == "positional arguments" else group.title
        lines.append(f".SH {roff(title.upper())}")
        for action in actions:
            help_text = formatter._expand_help(action)
            lines += [
                ".TP",
                option_label(action),
                roff(" ".join(help_text.split())),
            ]
    lines += [".SH SEE ALSO", roff(SEE_ALSO)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.stdout.write(manpage(make_parser()))
