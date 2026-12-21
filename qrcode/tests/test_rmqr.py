import io
import re
import struct
import warnings
from collections import Counter
from unittest import mock

import pytest

import qrcode
from qrcode import rmqr, util
from qrcode.base import RSBlock
from qrcode.console_scripts import main
from qrcode.exceptions import DataOverflowError
from qrcode.image.pure import PngImage
from qrcode.image.styles.colormasks import (
    HorizontalGradiantColorMask,
    SolidFillColorMask,
)
from qrcode.image.svg import SvgImage, SvgPathImage
from qrcode.image.text import TextImage
from qrcode.tests.test_kanji import bit_string
from qrcode.tests.test_qrcode_pure_png import read_png
from qrcode.util import MODE_8BIT_BYTE, MODE_ALPHA_NUM, MODE_KANJI, MODE_NUMBER, QRData

L = qrcode.ERROR_CORRECT_L
M = qrcode.ERROR_CORRECT_M
Q = qrcode.ERROR_CORRECT_Q
H = qrcode.ERROR_CORRECT_H

# The tables below are those which nine open source implementations agree on
# (see specs/rmqr/implementations-compared.md), not a copy of the ones in
# qrcode.rmqr: the capacities are worked out there from the data codewords
# and the bits of the character count indicators.

# Every version: its data codewords at level M and the most digits,
# alphanumeric characters and bytes they hold, then the same at level H.
CAPACITIES = [
    ("R7x43", 13, (6, 12, 7, 5), (3, 5, 3, 2)),
    ("R7x59", 21, (12, 26, 16, 11), (7, 14, 8, 6)),
    ("R7x77", 32, (20, 45, 27, 19), (10, 21, 13, 9)),
    ("R7x99", 44, (28, 64, 39, 27), (14, 30, 18, 13)),
    ("R7x139", 68, (44, 102, 62, 42), (24, 54, 33, 22)),
    ("R9x43", 21, (12, 26, 16, 11), (7, 14, 8, 6)),
    ("R9x59", 33, (21, 47, 29, 20), (11, 23, 14, 10)),
    ("R9x77", 49, (31, 71, 43, 30), (17, 37, 23, 16)),
    ("R9x99", 66, (42, 97, 59, 40), (22, 49, 30, 20)),
    ("R9x139", 99, (63, 147, 89, 61), (33, 75, 46, 31)),
    ("R11x27", 15, (7, 14, 8, 6), (5, 9, 6, 4)),
    ("R11x43", 31, (19, 42, 26, 18), (11, 23, 14, 10)),
    ("R11x59", 47, (31, 71, 43, 30), (15, 33, 20, 14)),
    ("R11x77", 67, (43, 100, 60, 41), (23, 52, 31, 21)),
    ("R11x99", 89, (57, 133, 81, 55), (29, 66, 40, 27)),
    ("R11x139", 132, (84, 198, 120, 82), (42, 97, 59, 40)),
    ("R13x27", 21, (12, 26, 16, 11), (7, 14, 8, 6)),
    ("R13x43", 41, (27, 62, 37, 26), (13, 28, 17, 12)),
    ("R13x59", 60, (38, 88, 53, 36), (20, 45, 27, 18)),
    ("R13x77", 85, (53, 124, 75, 51), (29, 66, 40, 27)),
    ("R13x99", 113, (73, 171, 104, 71), (35, 80, 49, 33)),
    ("R13x139", 166, (106, 251, 152, 104), (54, 126, 76, 52)),
    ("R15x43", 51, (33, 76, 46, 31), (15, 33, 20, 13)),
    ("R15x59", 74, (48, 112, 68, 46), (26, 59, 36, 24)),
    ("R15x77", 103, (67, 157, 95, 65), (31, 71, 43, 29)),
    ("R15x99", 136, (88, 207, 126, 86), (48, 111, 68, 46)),
    ("R15x139", 199, (127, 301, 182, 125), (69, 162, 98, 67)),
    ("R17x43", 61, (39, 90, 55, 37), (21, 47, 28, 19)),
    ("R17x59", 88, (56, 131, 79, 54), (28, 63, 38, 26)),
    ("R17x77", 122, (78, 183, 111, 76), (38, 87, 53, 36)),
    ("R17x99", 160, (100, 236, 143, 98), (56, 131, 79, 54)),
    ("R17x139", 232, (152, 361, 219, 150), (76, 178, 108, 74)),
]
# The symbols of Denso Wave's sample images (all level M), by version: the
# data, then the modules.
DENSO_WAVE = {
    "R7x43": (
        "123456789012",
        """
#######.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.###
#.....#..#.#.######.#.#.....#...##.##...#.#
#.###.#.#.###...#..####.##.#.##.#.#########
#.###.#..##..##.###........#######....#...#
#.###.#...#.##...######..##.#####.##..#.#.#
#.....#.####.########.#.##.#..#.#.###.#...#
#######.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#####
""",
    ),
    "R9x43": (
        "12345678901234567890123456",
        """
#######.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.###
#.....#.#.##.#..#...#.##..#.#.#.####.####.#
#.###.#..#.###.##.#.####..#..#.#.##......##
#.###.#.....#..##.##..###.##.........#..##.
#.###.#.###.###.#..###...#.#..##..#...#####
#.....#..#.#....####...#..#.##.##...###...#
#######..##........######..##..###..#.#.#.#
........##.##.###.#.#.##.#..#.......###...#
###.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#####
""",
    ),
    "R11x27": (
        "12345678901234",
        """
#######.#.#.#.#.#.#.#.#.###
#.....#.###.#.#...##....#.#
#.###.#..#####...##......##
#.###.#...#..#.###.##...##.
#.###.#....##...#.#####..##
#.....#..###..##....###.##.
#######..#.###.......######
........#...#######.#.#...#
###.....#.##.#.#..##.##.#.#
#.#.##.#...##.......#.#...#
###.#.#.#.#.#.#.#.#.#.#####
""",
    ),
    "R13x27": (
        "12345678901234567890123456",
        """
#######.#.#.#.#.#.#.#.#.###
#.....#....#..##...#..##..#
#.###.#.##......##..###...#
#.###.#..##.#.##.....#.....
#.###.#.###.#..##.##.##..##
#.....#...###...##..#.##...
#######..#..######....###.#
........#.#..#.#.#.#...##..
##.#.##.#.##.#.##..#..#####
.##..##.#.#.#.#####...#...#
#.....#..###...####.#.#.#.#
#...##.#..#..#.#......#...#
###.#.#.#.#.#.#.#.#.#.#####
""",
    ),
    "R17x43": (
        "123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890",
        """
#######.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.###
#.....#..#...#.#..#.#.#####......#.#.#..#.#
#.###.#...#.###.##..####.#....#..##..##..##
#.###.#.#...#######.#.#.#....#.#.##.#..#...
#.###.#.#...#..#.#.#.#.###..##....#..######
#.....#.#######.#####....#.#..#..#.#.##....
#######..#####..#.######.###.##.#.....#.###
........#..###.##..##..#####.#....#.##.#.#.
##..####.#.#.##.###.##.##...##.#.#..##..###
.###...#..#..#...##.#....##...#..##.##...#.
###.##..#..###.#...####.####.......#..##.##
..##..#..#.###..##....#.##..#..######.####.
###.###.#.#.#.#..#...#####.#.##.#...#######
..####.....##.##.#.##...##.#..#...#####...#
#.#......#..##.#..#####.#...#...##...##.#.#
#.#.##.##.#.#.#..####.#.###..#..##.##.#...#
###.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#####
""",
    ),
}

# Symbols which Zint makes the same, module for module, and which zxing-cpp
# decodes: the version, level and data, then the modules.
ZINT = [
    (
        "R7x99",
        "H",
        "RMQR 99",
        """
#######.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.###
#.....#.######.###...##.#..#.###.#..#########..##.###......####.#..##.#.###.#..##..#####.##.##....#
#.###.#...##..##.##.#.#####..##.###...###..####.####..##..###.#...######..######.#..##...##.#######
#.###.#.#..#...##.#.###.#.##..####.###.#.#...##.#.......##.#.......#.#.####.#.#..##.#.#.#..####...#
#.###.#.##..#....#...####.#.##..#######.##.#.######.#.#.#..####..#..#.###.###.#.##.#..#.###.###.#.#
#.....#...#.#..###...##.##.##.###.#...#...#.#.###.#.......###.#.#.##.#.#..#.#.###.#.#.###.#...#...#
#######.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#####
""",
    ),
    (
        "R13x99",
        "H",
        "python-qrcode",
        """
#######.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.###
#.....#.#..##.#.#.#...#.##.#.##...#..##.##...#..#.#...#..#.....#.###.....##.##.#.#..#..#.##....#..#
#.###.#..##.#...#....#######.#.....##...#.#.#..####.....#..#.#.#..#..#.#..###..######...###.#....##
#.###.#..####.######......#.#....#.#...#.###..##..#.#.#.###.##..#.#######....##.....##..#....#..##.
#.###.#...#...##..####.#.#...###.#...####.#...#..#.##..##...#.#....##.#.##.#.###..#..####..#.#.#.##
#.....#..#..#....##..#...#####..###.##.#.#.#.##.....#..#..#....#.#.#...###..##.#.#.##.#.####..####.
#######.#.##...#.....#.#..##.#.#####....#.##...####.#..###.###.#.....#.###.##.#.#.###..#..#.#######
.........##..##...#.##..###...###.#.#.#...##.###..##..#..#######.....##.#...#..####.##.###.....#...
####.###...#...#..###..#.#....###....##..##.####.#..##.####......###.#...#.#..##.#...##.###..######
.##.#.##.###..#.#....#..#..##.....#..##.....#.#........####.#..#..########...##.##.#.###..#...#...#
#.#...####.#.#...#.#.####.#.##..#...##..#.#.#...####.##.#.#.###.##..#.#.######..#.####.#####..#.#.#
#......##..###.#.#.#..#.##...#..#....###.#####.##.###...##.##.####...#...##.##.#.##.......#.###...#
###.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#####
""",
    ),
    (
        "R17x99",
        "M",
        "Rectangular Micro QR Code, 17 rows of 99: 0123456789",
        """
#######.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.###
#.....#.#.#.#..##..#.##.#.#.#...#########.###...#.#.####..####.#.####....##.#.#.#..###..###.#.###.#
#.###.#.##..#..######.###.#...#####.#..#...#.##.#####.#..##..#.#....#..#..####...##.##......#.#####
#.###.#.###.#...#####.#......#...###.#.#....####..######.#.....#.#..##.##......###.....#######.###.
#.###.#..#.#.#.#..#...##...######.##..##....###..##.#..#.#..#.....##.##.#..#..####.#.##.###.###.#.#
#.....#..#.#....#.##.#..#.###..###....#..#...#.##...#.#.##..##..#......#.##..#.....##..#.#....#....
#######.#.##...####.#.#####..##...#.....###..###.##.###.#..###.###.#.##.#..###....###..#......##.##
..........##.###..###...##.....#####.#..#..#..##.....#..#.##.##.#######.##..##..###.#####.#.##..##.
##.###..#.##..###..#.#####.#..##.#..##..#.###..###.#...####...##.####..#####..##.#...##.##.##.#.###
.####.#..#.#####...####.#..##..#.#....#######...#.#...##.....#.#..#.#..#.##...#.####..##.##...##.#.
#.#...#..#...##..###...##.#....###.#..######....##.#..#.#..#...#..#.##.#..##.#...##.#..#.....######
..#.##.#..#..#...#..#.#...######..#..##....###..#..##.##.####..#.#.#......#..##.....#..###...####..
##.#.#....##.####.#...###.##.###..#.###....#.##.#######..#..##......##.#..##.#.....##.#..###..#####
.#.##...####...#.#..###.#..##..#.##.#.##.#...#.#..#.#...##..###.#...#.###.#.##.#.#.#.###..##..#...#
##..##..##.#...##.....###...##..####...####...#####.#...#..##.####.#..########.###.###.##.#####.#.#
#.##.##....#.##..#..###.#.###....#.##.#.##.####.#.#..#..#####.########.##.#.#....#...#...##.###...#
###.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#.#.#.###.#.#.#.#.#.#.#.#.#####
""",
    ),
]

# The function patterns of some versions: # dark, - light, F format
# information and . the data.
FUNCTION_PATTERNS = {
    "R7x43": """
#######-#-#-#-#-#-#-###-#-#-#-#-#-#-#-#-###
#-----#-FFFF........#-#............FFFFFF-#
#-###-#-FFFF........###............FFF#####
#-###-#-FFFF.........-.............FFF#---#
#-###-#-FFF.........###............FFF#-#-#
#-----#-FFF.........#-#............FFF#---#
#######-#-#-#-#-#-#-###-#-#-#-#-#-#-#-#####
""",
    "R9x43": """
#######-#-#-#-#-#-#-###-#-#-#-#-#-#-#-#-###
#-----#-FFFF........#-#..................-#
#-###-#-FFFF........###...................#
#-###-#-FFFF.........-.............FFFFFF.-
#-###-#-FFF..........#.............FFF#####
#-----#-FFF..........-.............FFF#---#
#######-............###............FFF#-#-#
--------............#-#............FFF#---#
###-#-#-#-#-#-#-#-#-###-#-#-#-#-#-#-#-#####
""",
    "R11x27": """
#######-#-#-#-#-#-#-#-#-###
#-----#-FFFF.............-#
#-###-#-FFFF..............#
#-###-#-FFFF..............-
#-###-#-FFF...............#
#-----#-FFF........FFFFFF.-
#######-...........FFF#####
--------...........FFF#---#
#..................FFF#-#-#
#-.................FFF#---#
###-#-#-#-#-#-#-#-#-#-#####
""",
    "R13x59": """
#######-#-#-#-#-#-###-#-#-#-#-#-#-#-#-###-#-#-#-#-#-#-#-###
#-----#-FFFF......#-#.................#-#................-#
#-###-#-FFFF......###.................###.................#
#-###-#-FFFF.......-...................-..................-
#-###-#-FFF........#...................#..................#
#-----#-FFF........-...................-..................-
#######-...........#...................#..................#
--------...........-...................-...........FFFFFF.-
#..................#...................#...........FFF#####
-..................-...................-...........FFF#---#
#.................###.................###..........FFF#-#-#
#-................#-#.................#-#..........FFF#---#
###-#-#-#-#-#-#-#-###-#-#-#-#-#-#-#-#-###-#-#-#-#-#-#-#####
""",
}


def blank_symbol(name):
    """
    A symbol of this version with its patterns and the format information, so
    that the modules left over (as ``(row, column)``, which are returned too)
    are those of the codewords and the remainder bits.
    """
    qr = qrcode.RMQRCode(version=name)
    qr._setup_blank()
    qr.setup_type_info(False, 0)
    spare = [
        (row, col)
        for row, modules in enumerate(qr.modules)
        for col, module in enumerate(modules)
        if module is None
    ]
    return qr, spare


def matrix(text):
    return [[char == "#" for char in row] for row in text.split()]


def made(data, version=None, error_correction=M, **kwargs):
    qr = qrcode.RMQRCode(version=version, error_correction=error_correction, **kwargs)
    qr.add_data(data)
    qr.make()
    return qr


def test_versions():
    assert len(rmqr.VERSIONS) == 32
    assert list(rmqr.VERSIONS) == [name for name, *_ in CAPACITIES]
    assert next(iter(rmqr.VERSIONS)) == "R7x43"
    assert list(rmqr.VERSIONS)[-1] == "R17x139"
    for indicator, (name, version) in enumerate(rmqr.VERSIONS.items()):
        assert version.indicator == indicator
        assert version.name == name == f"R{version.height}x{version.width}"
        assert version.height in rmqr.HEIGHTS
        assert version.width in rmqr.ALIGNMENT_COLUMNS
    # Every height with every width, less the two lowest at the narrowest.
    sizes = {(version.height, version.width) for version in rmqr.VERSIONS.values()}
    assert sizes == {
        (height, width)
        for height in rmqr.HEIGHTS
        for width in rmqr.ALIGNMENT_COLUMNS
        if (height, width) not in {(7, 27), (9, 27), (15, 27), (17, 27)}
    }


@pytest.mark.parametrize(("name", "total", "medium", "high"), CAPACITIES)
def test_codewords(name, total, medium, high):
    """
    The codewords of a version are its data and error correction codewords.
    """
    version = rmqr.VERSIONS[name]
    assert version.total == total
    assert version.data == (medium[0], high[0])
    for level, data_count in ((M, medium[0]), (H, high[0])):
        assert rmqr.data_count(version, level) == data_count
        blocks = rmqr.rs_blocks(version, level)
        assert sum(block.total_count for block in blocks) == total
        assert sum(block.data_count for block in blocks) == data_count
        # The same error correction in each block, and enough of it to
        # recover about 15% (M) or 30% (H) of the codewords.
        ec_counts = {block.total_count - block.data_count for block in blocks}
        assert len(ec_counts) == 1
        recovered = sum(block.total_count - block.data_count for block in blocks) // 2
        assert recovered / total >= (0.3 if level == H else 0.15)
        # The shorter blocks first, the others one data codeword longer.
        counts = [block.data_count for block in blocks]
        assert counts == sorted(counts)
        assert counts[-1] - counts[0] <= 1


def test_rs_blocks():
    versions = rmqr.VERSIONS
    # The two which some implementations have wrong.
    assert rmqr.rs_blocks(versions["R13x27"], M) == [RSBlock(21, 12)]
    assert rmqr.rs_blocks(versions["R17x43"], M) == [RSBlock(61, 39)]
    assert rmqr.rs_blocks(versions["R13x139"], M) == [
        RSBlock(55, 35),
        RSBlock(55, 35),
        RSBlock(56, 36),
    ]
    assert rmqr.rs_blocks(versions["R13x99"], H) == [
        RSBlock(37, 11),
        RSBlock(38, 12),
        RSBlock(38, 12),
    ]
    assert (
        rmqr.rs_blocks(versions["R17x139"], H)
        == [RSBlock(38, 12)] * 2 + [RSBlock(39, 13)] * 4
    )


@pytest.mark.parametrize("name", rmqr.VERSIONS)
def test_modules_hold_the_codewords(name):
    """
    The modules which no pattern takes are those of the codewords, and
    fewer than eight remainder bits.
    """
    _, spare = blank_symbol(name)
    assert 0 <= len(spare) - rmqr.VERSIONS[name].total * 8 < 8


@pytest.mark.parametrize(("name", "total", "medium", "high"), CAPACITIES)
def test_capacity(name, total, medium, high):
    """
    Each symbol holds the characters its bits have room for, and no more.
    """
    for level, (data_count, digits, alpha_nums, byte) in ((M, medium), (H, high)):
        version = rmqr.VERSIONS[name]
        for mode, count, text in (
            (MODE_NUMBER, digits, "7"),
            (MODE_ALPHA_NUM, alpha_nums, "A"),
            (MODE_8BIT_BYTE, byte, "a"),
        ):
            # The bits of the mode, the length and the characters.
            bits = {
                MODE_NUMBER: count // 3 * 10 + (0, 4, 7)[count % 3],
                MODE_ALPHA_NUM: count // 2 * 11 + count % 2 * 6,
                MODE_8BIT_BYTE: count * 8,
            }[mode]
            used = 3 + version.mode_sizes[mode] + bits
            assert used <= data_count * 8
            qr = qrcode.RMQRCode(version=name, error_correction=level)
            qr.add_data(text * count)
            qr.make(fit=False)
            assert [chunk.mode for chunk in qr.data_list] == [mode]
            assert len(qr.data_cache) == total
            qr = qrcode.RMQRCode(version=name, error_correction=level)
            qr.add_data(text * (count + 1))
            with pytest.raises(DataOverflowError):
                qr.make(fit=False)


def test_largest_capacity():
    """
    The capacity which the standard gives for R17x139-M (6.1 d).
    """
    name, _, (_, digits, alpha_num, byte), _ = CAPACITIES[-1]
    assert (name, digits, alpha_num, byte) == ("R17x139", 361, 219, 150)
    assert rmqr._MOST_CHARS == 361


@pytest.mark.parametrize("name", DENSO_WAVE)
def test_denso_wave_symbols(name):
    data, expected = DENSO_WAVE[name]
    qr = made(data, name)
    assert qr.get_matrix(border=0) == matrix(expected)
    # Each is the most digits its version holds, which is also the best fit
    # of its height.
    assert made(data, height=qr.modules_height).version == name


@pytest.mark.parametrize(("name", "error_correction", "data", "expected"), ZINT)
def test_zint_symbols(name, error_correction, data, expected):
    qr = made(data, name, error_correction)
    assert qr.symbol_name == f"{name}-{error_correction}"
    assert qr.get_matrix(border=0) == matrix(expected)


@pytest.mark.parametrize("name", FUNCTION_PATTERNS)
def test_function_patterns(name):
    expected = FUNCTION_PATTERNS[name].split()
    qr = qrcode.RMQRCode(version=name)
    qr._setup_blank()
    blank = [row[:] for row in qr.modules]
    qr.setup_type_info(False, 0)
    for row, modules in enumerate(qr.modules):
        for col, module in enumerate(modules):
            if blank[row][col] is not None:
                char = "#" if blank[row][col] else "-"
            else:
                char = "." if module is None else "F"
            assert char == expected[row][col], (row, col)
    assert len(qr.modules) == len(expected)


def test_alignment_columns():
    assert rmqr.ALIGNMENT_COLUMNS == {
        27: (),
        43: (21,),
        59: (19, 39),
        77: (25, 51),
        99: (23, 49, 75),
        139: (27, 55, 83, 111),
    }
    for width, columns in rmqr.ALIGNMENT_COLUMNS.items():
        # The same from either edge.
        assert [width - 1 - col for col in reversed(columns)] == list(columns)
    qr = made("1", "R9x99")
    square = [[True, True, True], [True, False, True], [True, True, True]]
    for col in (23, 49, 75):
        assert [row[col - 1 : col + 2] for row in qr.modules[:3]] == square
        assert [row[col - 1 : col + 2] for row in qr.modules[-3:]] == square
        # The timing pattern between them.
        assert [row[col] for row in qr.modules[3:-3]] == [False, True, False]


def test_function_pattern_hooks():
    qr = qrcode.RMQRCode(version="R11x27")
    qr.add_data("1")
    with (
        mock.patch.object(qr, "setup_position_adjust_pattern") as adjust,
        mock.patch.object(qr, "setup_finder_sub_pattern") as sub_finder,
        mock.patch.object(qr, "setup_corner_finder_patterns") as corners,
    ):
        qr.make()
    adjust.assert_called_once_with()
    sub_finder.assert_called_once_with()
    corners.assert_called_once_with()
    assert qr.setup_type_number(False) is None


def test_format_info_values():
    """
    The first and last of each level, as Zint lists the format information.
    """
    versions = rmqr.VERSIONS
    assert rmqr.BCH_format_info(versions["R7x43"], M) == (129714, 133755)
    assert rmqr.BCH_format_info(versions["R17x139"], M) == (2274, 260139)
    assert rmqr.BCH_format_info(versions["R7x43"], H) == (258919, 942)
    assert rmqr.BCH_format_info(versions["R17x139"], H) == (131383, 127486)
    assert (rmqr.FORMAT_MASK_FINDER, rmqr.FORMAT_MASK_SUB_FINDER) == (129714, 133755)
    seen = set()
    for version in versions.values():
        for level in (M, H):
            finder, sub_finder = rmqr.BCH_format_info(version, level)
            assert finder ^ sub_finder == 129714 ^ 133755
            data = (finder ^ rmqr.FORMAT_MASK_FINDER) >> 12
            assert data == version.indicator | (32 if level == H else 0)
            seen.add(finder)
    assert len(seen) == 64


@pytest.mark.parametrize("error_correction", [M, H])
@pytest.mark.parametrize("name", ["R7x43", "R9x59", "R11x27", "R13x99", "R17x139"])
def test_format_info_placement(name, error_correction):
    qr = made("1", name, error_correction)
    finder, sub_finder = (
        sum(qr.modules[row][col] << i for i, (row, col) in enumerate(places))
        for places in format_info_places(qr)
    )
    assert (finder, sub_finder) == rmqr.BCH_format_info(
        rmqr.VERSIONS[name], error_correction
    )


def format_info_places(qr):
    """
    The modules of each copy of the format information, from the least
    significant bit.
    """
    height, width = len(qr.modules), len(qr.modules[0])
    # Beside the finder pattern: three columns of five, and three more.
    finder = [(1 + row, 8 + col) for col in range(3) for row in range(5)]
    finder += [(1, 11), (2, 11), (3, 11)]
    # Beside the finder sub-pattern, the last three along the top of it.
    sub_finder = [
        (height - 6 + row, width - 8 + col) for col in range(3) for row in range(5)
    ]
    sub_finder += [(height - 6, width - 5 + col) for col in range(3)]
    return finder, sub_finder


def test_format_info_test_mode():
    qr = qrcode.RMQRCode(version="R7x43", error_correction=H)
    qr.add_data("1")
    for test in (False, True):
        qr.makeImpl(test, 0)
        for places in format_info_places(qr):
            modules = [qr.modules[row][col] for row, col in places]
            assert None not in modules
            assert any(modules) != test


def test_data_placement():
    """
    From the bottom right, beside the timing pattern, to the last pair of
    columns at the left edge, which some implementations stop short of.
    """
    qr, spare = blank_symbol("R17x43")
    assert len(spare) == 61 * 8 + 1
    qr.map_data([0xFF] * 61, 0)
    mask = util.mask_func(4)
    light = [place for place in spare if qr.modules[place[0]][place[1]] == mask(*place)]
    # The one remainder bit, which is the last module placed: the top of the
    # second column, as the last pair of columns is filled upwards.
    assert light == [(8, 1)]
    assert [place for place in spare if place[1] < 2] == [
        (row, 1) for row in range(8, 15)
    ]

    # The first codeword goes up the two columns beside the right hand
    # timing pattern, from the module above the finder sub-pattern which the
    # format information leaves.
    qr, _ = blank_symbol("R17x43")
    qr.map_data([0xFF], 0)
    dark = {place for place in spare if qr.modules[place[0]][place[1]] != mask(*place)}
    assert dark == {
        (11, 41),
        (10, 41),
        (10, 40),
        (9, 41),
        (9, 40),
        (8, 41),
        (8, 40),
        (7, 41),
    }


def test_mask():
    assert rmqr.MASK_PATTERN == 4
    qr, spare = blank_symbol("R11x27")
    qr.map_data([], 0)
    for row, col in spare:
        assert qr.modules[row][col] == ((row // 2 + col // 3) % 2 == 0)
    assert qr.best_mask_pattern() == 0


def test_mode_indicators():
    buffer = util.BitBuffer()
    data_list = [QRData("1"), QRData("A"), QRData("a")]
    rmqr.write_data_list(buffer, data_list, rmqr.VERSIONS["R7x43"])
    bits = bit_string(buffer)
    assert bits == (
        "001"
        "0001"
        "0001"  # numeric, of one digit
        "010"
        "001"
        "001010"  # alphanumeric, of one character
        "011"
        "001"
        "01100001"  # byte, of one
    )
    buffer = util.BitBuffer()
    rmqr.write_data_list(buffer, data_list[:1], rmqr.VERSIONS["R17x139"])
    assert len(buffer) == 3 + 9 + 4


def test_padding():
    qr = made("1", "R7x43")
    # 001 0001 0001, the terminator 000 and zeros to the end of the codeword.
    assert qr.data_cache[:6] == [0x22, 0x20, 0xEC, 0x11, 0xEC, 0x11]
    assert len(qr.data_cache) == 13


def test_terminator_cut_short():
    version = rmqr.VERSIONS["R7x43"]
    # 3 + 4 + 17 bits fill the three data codewords, so there is no terminator.
    assert rmqr.create_data(version, H, [QRData("12345")])[:3] == [
        0b00101010,
        0b00111101,
        0b10101101,
    ]
    # 3 + 4 + 14 bits leave room for all of it, and nothing more.
    assert rmqr.create_data(version, H, [QRData("1234")])[:3] == [
        0b00101000,
        0b00111101,
        0b10100000,
    ]
    # 3 + 3 + 16 bits leave two bits of it.
    assert rmqr.create_data(version, H, [QRData("ab")])[:3] == [
        0b01101001,
        0b10000101,
        0b10001000,
    ]
    with pytest.raises(
        DataOverflowError, match=r"Data size \(30 bits\) > size available \(24 bits\)"
    ):
        rmqr.create_data(version, H, [QRData("abc")])


@pytest.mark.parametrize(
    ("data", "kwargs", "name"),
    [
        ("12345", {}, "R11x27"),
        ("12345", {"strategy": "width"}, "R11x27"),
        ("12345", {"height": 13}, "R13x27"),
        ("12345", {"height": 7}, "R7x43"),
        ("12345", {"height": 17, "strategy": "width"}, "R17x43"),
        ("9" * 361, {}, "R17x139"),
        ("9" * 102, {"height": 7}, "R7x139"),
    ],
)
def test_best_fit_options(data, kwargs, name):
    assert made(data, **kwargs).version == name


def test_best_fit_is_smallest():
    """
    No version with a smaller area holds the data of the best fit.
    """
    for count in range(1, 362, 7):
        for level in (M, H):
            data = "7" * count
            try:
                qr = made(data, error_correction=level)
            except DataOverflowError:
                assert level == H
                assert count > 180
                continue
            best = rmqr.VERSIONS[qr.version]
            for version in rmqr.VERSIONS.values():
                if version.height * version.width < best.height * best.width:
                    other = qrcode.RMQRCode(
                        version=version.name, error_correction=level
                    )
                    other.add_data(data)
                    with pytest.raises(DataOverflowError):
                        other.make(fit=False)


def test_best_fit_same_area():
    """
    Of R9x77 and R7x99, which have the same area, the narrower.
    """
    qr = qrcode.RMQRCode(error_correction=H)
    qr.add_data("a" * 11)
    assert qr.best_fit(start="R7x77") == "R9x77"
    assert qr.version == "R9x77"
    qr.strategy = "width"
    assert qr.best_fit(start="r7X77") == "R9x77"


def test_best_fit_start():
    qr = qrcode.RMQRCode()
    qr.add_data("1")
    assert qr.best_fit() == "R11x27"
    # At least as high and as wide.
    assert qr.best_fit(start="R13x43") == "R13x43"
    assert qr.best_fit(start="R9x59") == "R9x59"
    assert qr.version == "R9x59"
    with pytest.raises(ValueError, match="Invalid rMQR version"):
        qr.best_fit(start="R9x27")
    qr.height = 13
    with pytest.raises(ValueError, match="R9x59 doesn't have the height asked for"):
        qr.best_fit(start="R9x59")
    assert qr.best_fit(start="R13x59") == "R13x59"


def test_fit_grows_from_version():
    qr = qrcode.RMQRCode(version="R7x43")
    qr.add_data("7" * 14)
    with pytest.raises(DataOverflowError, match="Code length overflow"):
        qr.make(fit=False)
    qr.make()
    assert qr.version == "R9x43"
    assert (qr.modules_height, qr.modules_count) == (9, 43)


@pytest.mark.parametrize(
    ("data", "kwargs", "match"),
    [
        (
            "9" * 362,
            {},
            (
                r"Data too large for an rMQR code at this error correction level. "
                r"Data size \(1219 bits\) > size available in version R17x139-M "
                r"\(1216 bits\)"
            ),
        ),
        ("9" * 181, {"error_correction": "H"}, r"version R17x139-H \(608 bits\)"),
        (
            "a" * 600,
            {},
            "version R17x139 holds chunks of at most 255 characters, and one has 600",
        ),
        (
            "9" * 103,
            {"height": 7},
            (
                r"an rMQR code of height 7 at this error correction level. Data "
                r"size \(354 bits\) > size available in version R7x139-M \(352 bits\)"
            ),
        ),
    ],
)
def test_overflow(data, kwargs, match):
    qr = qrcode.RMQRCode(**kwargs)
    qr.add_data(data)
    with pytest.raises(DataOverflowError, match=match):
        qr.make()


def test_too_much_data_is_not_split():
    qr = qrcode.RMQRCode()
    qr.add_data("ab12CD" * 100)
    assert len(qr.data_list) == 1
    with pytest.raises(DataOverflowError, match="Data too large for an rMQR code"):
        qr.make()


def test_invalid_mode():
    class Unknown(QRData):
        def __init__(self):
            self.mode = 1 << 6
            self.data = b"1"

    qr = qrcode.RMQRCode()
    qr.add_data(Unknown())
    with pytest.raises(TypeError, match="Invalid mode"):
        qr.make()


def test_mixed_modes():
    qr = made("ABC-DEF 12345678901234567890 lower case")
    assert [chunk.mode for chunk in qr.data_list] == [
        MODE_ALPHA_NUM,
        MODE_NUMBER,
        MODE_8BIT_BYTE,
    ]
    assert b"".join(chunk.data for chunk in qr.data_list) == (
        b"ABC-DEF 12345678901234567890 lower case"
    )


def test_split_depends_on_version():
    """
    The length of a chunk takes more bits in a larger version, so fewer
    chunks are worth it.
    """
    data = "A12345678A"
    qr = qrcode.RMQRCode(version="R7x59")
    qr.add_data(data)
    assert [chunk.mode for chunk in qr.data_list] == [
        MODE_ALPHA_NUM,
        MODE_NUMBER,
        MODE_ALPHA_NUM,
    ]
    qr = qrcode.RMQRCode(version="R17x139")
    qr.add_data(data)
    assert [chunk.mode for chunk in qr.data_list] == [MODE_ALPHA_NUM]
    # With no version, it is split for the largest until one is fitted.
    qr = qrcode.RMQRCode()
    qr.add_data(data)
    assert [chunk.mode for chunk in qr.data_list] == [MODE_ALPHA_NUM]
    qr.height = 7
    assert qr.version == "R7x59"
    assert len(qr.data_list) == 3


def test_not_optimized():
    qr = qrcode.RMQRCode()
    qr.add_data("A12345678A", optimize=False)
    qr.add_data("")
    qr.make()
    assert [chunk.mode for chunk in qr.data_list] == [MODE_ALPHA_NUM]


def test_qrdata_kept():
    qr = qrcode.RMQRCode()
    chunk = QRData("123", mode=MODE_8BIT_BYTE)
    qr.add_data(chunk)
    qr.add_data("456")
    qr.make()
    assert qr.data_list[0] is chunk
    assert [chunk.mode for chunk in qr.data_list] == [MODE_8BIT_BYTE, MODE_NUMBER]


def test_data_list_changed():
    qr = qrcode.RMQRCode()
    qr.add_data("12345")
    qr.data_list = [QRData("ABC")]
    qr.add_data("abc")
    qr.make()
    assert [chunk.data for chunk in qr.data_list] == [b"ABC", b"abc"]


def test_clear():
    qr = made("9" * 100, "R17x139")
    qr.clear()
    assert qr.data_list == []
    assert qr.modules_height == 0
    qr.add_data("1")
    assert qr.version == "R17x139"
    qr = made("9" * 100)
    qr.clear()
    qr.add_data("1")
    assert qr.version == "R11x27"


def test_fit_options_changed():
    """
    The version fitted to the data is fitted again when what it depends on
    changes, but not a version which was asked for.
    """
    qr = made("1" * 14)
    assert qr.symbol_name == "R11x27-M"
    qr.error_correction = "H"
    assert qr.symbol_name == "R13x27-H"
    qr.height = 7
    assert qr.symbol_name == "R7x59-H"
    assert qr.height == 7
    qr.height = None
    qr.strategy = "width"
    assert qr.strategy == "width"
    assert qr.symbol_name == "R13x27-H"
    qr.strategy = "width"
    qr.version = "R15x43"
    qr.error_correction = M
    assert qr.symbol_name == "R15x43-M"
    qr.version = None
    assert qr.symbol_name == "R11x27-M"
    qr.make()
    assert len(qr.modules) == 11


@pytest.mark.parametrize("version", [1, 13.43, ("R", 13, 43), b"R13x43"])
def test_invalid_version_type(version):
    with pytest.raises(TypeError, match="Invalid rMQR version"):
        qrcode.RMQRCode(version=version)


@pytest.mark.parametrize("version", ["", "R7x27", "13x43", "R13x43-M", "M4", "R17x140"])
def test_invalid_version(version):
    with pytest.raises(ValueError, match="Invalid rMQR version"):
        qrcode.RMQRCode(version=version)


def test_version_names():
    assert qrcode.RMQRCode(version="r13x43").version == "R13x43"
    assert qrcode.RMQRCode(version="R13X43").version == "R13x43"
    assert rmqr._check_version("R7x139") == "R7x139"


@pytest.mark.parametrize("error_correction", [L, Q, "L", "Q", "x", True, 1.0, 7, None])
def test_invalid_error_correction(error_correction):
    with pytest.raises(ValueError, match="there is no level L or Q"):
        qrcode.RMQRCode(error_correction=error_correction)


def test_error_correction():
    assert qrcode.RMQRCode().error_correction == M
    assert qrcode.RMQRCode(error_correction="h").error_correction == H
    assert qrcode.RMQRCode(error_correction=H).error_correction == H
    assert qrcode.RMQRCode(error_correction="m").error_correction == M


def test_one_mask_pattern():
    qr = qrcode.RMQRCode()
    assert qr.mask_pattern is None
    qr.mask_pattern = None
    with pytest.raises(ValueError, match="only one mask pattern"):
        qr.mask_pattern = 0
    with pytest.raises(TypeError, match="mask_pattern"):
        qrcode.RMQRCode(mask_pattern=0)


@pytest.mark.parametrize("height", [0, 8, 19, "7", True, 7.5])
def test_invalid_height(height):
    with pytest.raises(ValueError, match="Invalid rMQR height"):
        qrcode.RMQRCode(height=height)


@pytest.mark.parametrize("strategy", [None, "", "Area", "square", "height", 1])
def test_invalid_strategy(strategy):
    with pytest.raises(
        ValueError, match=r"Invalid rMQR strategy .*expected one of 'area', 'width'"
    ):
        qrcode.RMQRCode(strategy=strategy)


def test_version_and_height_must_agree():
    conflict = "rMQR version R9x59 doesn't have the height asked for \\(13\\)"
    with pytest.raises(ValueError, match=conflict):
        qrcode.RMQRCode(version="R9x59", height=13)
    qr = qrcode.RMQRCode(version="R9x59", height=9)
    assert (qr.version, qr.height) == ("R9x59", 9)
    # Neither setter changes anything when it raises.
    with pytest.raises(ValueError, match=conflict):
        qr.height = 13
    assert qr.height == 9
    qr.add_data("1")
    qr.make(fit=False)
    assert qr.version == "R9x59"
    qr = qrcode.RMQRCode(height=13)
    with pytest.raises(ValueError, match=conflict):
        qr.version = "r9x59"
    assert qr.version == "R13x27"
    qr = qrcode.RMQRCode(version="R9x59")
    with pytest.raises(ValueError, match=conflict):
        qr.height = 13
    assert qr.height is None
    qr.height = 9
    qr.height = None
    qr.version = None
    qr.height = 13
    assert qr.version == "R13x27"
    with pytest.raises(ValueError, match=conflict):
        rmqr.make("1", version="R9x59", height=13)


def test_properties():
    qr = qrcode.RMQRCode()
    assert qr.border == 2
    assert qr.height is None
    assert qr.strategy == "area"
    assert qr.modules_height == 0
    assert isinstance(qr, qrcode.QRCode)
    assert not isinstance(qr, qrcode.MicroQRCode)
    with pytest.raises(ValueError, match="Invalid border"):
        qrcode.RMQRCode(border=-1)
    with pytest.raises(ValueError, match="Invalid box size"):
        qrcode.RMQRCode(box_size=0)


def test_other_codes_unchanged():
    """
    A QRCode and a MicroQRCode are still square.
    """
    for qr in (qrcode.QRCode(), qrcode.MicroQRCode()):
        assert qr.modules_height == 0
        qr.add_data("01234567")
        matrix = qr.get_matrix()
        assert qr.modules_height == qr.modules_count == len(qr.modules)
        assert len(matrix) == len(matrix[0]) == qr.modules_count + qr.border * 2
        img = qr.make_image(image_factory="png")
        assert img.modules_height == img.width
        assert img.pixel_height == img.pixel_size


def test_get_matrix():
    qr = made("12345", "R7x43")
    assert qr.get_matrix(border=0) is qr.modules
    code = qr.get_matrix()
    assert len(code) == 7 + 4
    assert {len(row) for row in code} == {43 + 4}
    assert [row[2:-2] for row in code[2:-2]] == qr.modules
    assert not any(code[0] + code[1] + code[-2] + code[-1])
    assert not any(any(row[:2] + row[-2:]) for row in code)
    with pytest.raises(ValueError, match="makes 2043 x 2007 modules"):
        qr.get_matrix(border=1000)


def test_active_with_neighbors():
    qr = made("12345", "R7x43")
    # Past the bottom edge, which a square of the same width wouldn't be.
    assert qr.active_with_neighbors(6, 42) == (
        *(False, True, False),
        *(True, True, False),
        *(False, False, False),
    )
    assert not qr.is_constrained(7, 0)
    assert qr.is_constrained(6, 42)


def test_get_ascii():
    qr = made("12345", "R7x43", border=0)
    lines = qr.get_ascii().splitlines()
    assert len(lines) == 4
    assert {len(line) for line in lines} == {43}
    assert lines[0].startswith("█▀▀▀▀▀█\xa0")
    # The seventh row has nothing beneath it.
    assert set(lines[3]) <= {"▀", "\xa0"}

    qr = made("12345", "R11x27")
    lines = qr.get_ascii().splitlines()
    assert len(lines) == 8
    assert {len(line) for line in lines} == {31}
    assert set(lines[0]) == {"\xa0"}
    # Inverted, the light border is solid, and the half a line beneath its
    # fifteen rows is left dark.
    lines = qr.get_ascii(invert=True).splitlines()
    assert len(lines) == 8
    assert set(lines[0]) == {"█"}
    assert lines[1][:2] == lines[1][-2:] == "██"
    assert set(lines[7]) == {"▀"}


def test_print_ascii_and_tty():
    qr = made("12345", "R7x43")
    out = io.StringIO()
    qr.print_ascii(out=out)
    assert out.getvalue() == qr.get_ascii()

    out = mock.Mock()
    out.isatty.return_value = True
    qr.print_tty(out=out)
    written = "".join(call.args[0] for call in out.write.call_args_list)
    lines = written.splitlines()
    assert len(lines) == 7 + 2
    # Two characters for each module, and for each side of the border.
    spaces = {line.replace("\x1b[1;47m", "").replace("\x1b[40m", "") for line in lines}
    assert spaces == {" " * (43 * 2 + 4) + "\x1b[0m"}

    out = io.StringIO()
    qr.print_ascii(out=mock.Mock(isatty=lambda: True, write=out.write), tty=True)
    assert len(out.getvalue().splitlines()) == 6


def test_text_image():
    qr = made("12345", "R7x43")
    img = qr.make_image(TextImage)
    assert (img.width, img.modules_height) == (43, 7)
    assert str(img) == qr.get_ascii()

    class Small(TextImage):
        max_modules = 47 * 11 - 1

    with pytest.raises(ValueError, match="Text too large: 47 x 11 modules"):
        qr.make_image(Small)
    Small.max_modules += 1
    assert str(qr.make_image(Small)) == qr.get_ascii()


def test_make_image():
    qr = made("12345", "R7x43", box_size=3)
    img = qr.make_image()
    assert img.width == 43
    assert img.modules_height == 7
    assert img.pixel_size == (43 + 2 * 2) * 3
    assert img.pixel_height == (7 + 2 * 2) * 3
    assert img.eye_positions == ((0, 0),)
    stream = io.BytesIO()
    img.save(stream)
    data = stream.getvalue()
    assert data.startswith(b"\x89PNG")
    assert struct.unpack(">II", data[16:24]) == (141, 33)
    # Made first if it hasn't been.
    qr = qrcode.RMQRCode(image_factory="png")
    qr.add_data("12345")
    assert qr.make_image().modules_height == 11


@pytest.mark.parametrize("name", ["R7x43", "R11x27", "R17x139"])
@pytest.mark.parametrize("box_size", [1, 3])
def test_png(name, box_size):
    qr = made("12345", name, box_size=box_size, border=1, image_factory=PngImage)
    version = rmqr.VERSIONS[name]
    color_type, _, rows, _ = read_png(qr.make_image().to_bytes())
    assert color_type == 0
    assert len(rows) == (version.height + 2) * box_size
    assert {len(row) for row in rows} == {(version.width + 2) * box_size}
    for row, modules in enumerate(qr.get_matrix()):
        for col, dark in enumerate(modules):
            assert rows[row * box_size][col * box_size] != dark, (row, col)
            assert rows[(row + 1) * box_size - 1][(col + 1) * box_size - 1] != dark


def test_png_too_large():
    qr = made("12345", "R7x43")

    class Small(PngImage):
        max_pixels = 470 * 110 - 1

    with pytest.raises(ValueError, match="Image too large: 470 x 110 pixels"):
        qr.make_image(Small)
    Small.max_pixels += 1
    assert qr.make_image(Small).pixel_height == 110


def test_png_body_shape():
    """
    Each module takes the shape of its body by its neighbours, those in the
    bottom row having none beneath them.
    """
    qr = made("12345", "R7x43", border=0, image_factory="png")
    rows = list(qr.make_image(body="circle", antialias=False)._coverage())
    assert len(rows) == 70
    for row, modules in enumerate(qr.modules):
        for col, dark in enumerate(modules):
            # A circle leaves the corner of its module light.
            square = dark and row < 7 and col < 7
            assert rows[row * 10][col * 10] == square, (row, col)
            assert rows[row * 10 + 5][col * 10 + 5] == dark, (row, col)
    for body in ("rounded", "vertical-bars", "horizontal-bars"):
        img = qr.make_image(body=body)
        _, _, rows, _ = read_png(img.to_bytes())
        assert (len(rows[0]), len(rows)) == (430, 70)


def test_png_eye_center():
    qr = made("12345", "R9x43", box_size=4, border=0, image_factory="png")
    plain = list(qr.make_image(antialias=False)._coverage())
    styled = list(qr.make_image(eye_center="circle", antialias=False)._coverage())
    # Only the finder pattern differs: nothing beside it or below it.
    edge = 7 * 4
    assert len(styled) == 9 * 4
    assert styled[edge:] == plain[edge:]
    assert [row[edge:] for row in styled] == [row[edge:] for row in plain]
    assert styled != plain


def test_pil():
    pytest.importorskip("PIL.Image")
    qr = made("12345", "R13x27", box_size=3, border=1, image_factory="pil")
    img = qr.make_image()
    assert img.size == (29 * 3, 15 * 3)
    pixels = img.get_image().convert("L")
    for row, modules in enumerate(qr.get_matrix()):
        for col, dark in enumerate(modules):
            assert (pixels.getpixel((col * 3 + 1, row * 3 + 1)) < 128) == dark

    img = qr.make_image(fill_color="#1d3557", back_color=(250, 250, 250))
    assert img.size == (29 * 3, 15 * 3)
    assert img.get_image().getpixel((3, 3)) == (0x1D, 0x35, 0x57)
    assert img.get_image().getpixel((0, 44)) == (250, 250, 250)


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_pil_styled(factory):
    pytest.importorskip("PIL.Image")
    qr = made("12345", "R7x43", border=0)
    mask = SolidFillColorMask(front_color=(120, 0, 40), back_color=(255, 250, 240))
    with warnings.catch_warnings():
        # The "styled-pil" factory is deprecated.
        warnings.simplefilter("ignore", DeprecationWarning)
        img = qr.make_image(factory, body="circle", color_mask=mask)
    assert img.size == (430, 70)
    pixels = img.get_image()
    for row, modules in enumerate(qr.modules):
        for col, dark in enumerate(modules):
            # A circle leaves the corner of its module light.
            square = bool(dark and row < 7 and col < 7)
            corner = pixels.getpixel((col * 10, row * 10))
            assert (corner == (120, 0, 40)) == square, (row, col)
            middle = pixels.getpixel((col * 10 + 5, row * 10 + 5))
            assert (middle == (120, 0, 40)) == bool(dark), (row, col)


@pytest.mark.parametrize("factory", ["pil", "svg", "svg-path"])
def test_eye_center(factory):
    if factory == "pil":
        pytest.importorskip("PIL.Image")
    qr = made("12345", image_factory=factory)
    with mock.patch.object(qr.image_factory, "draw_eye") as draw_eye:
        qr.make_image(eye_center="circle")
    # Once, at the top left of the symbol inside its border.
    draw_eye.assert_called_once()
    assert draw_eye.call_args.args[:2] == (20, 20)


def test_svg():
    qr = made("12345", "R7x43", image_factory=SvgImage)
    img = qr.make_image()
    svg = img.get_image()
    assert svg.get("viewBox") == "0 0 470 110"
    rects = [element for element in svg if element.get("width") == "10"]
    assert len(rects) == sum(map(sum, qr.modules))
    assert max(int(rect.get("y")) for rect in rects) == 80
    assert max(int(rect.get("x")) for rect in rects) == 440
    assert b'viewBox="0 0 470 110"' in img.to_bytes()


def test_svg_body_shape():
    qr = made("12345", "R7x43", image_factory="svg")
    img = qr.make_image(body="circle")
    tags = Counter(str(element.tag).rpartition("}")[2] for element in img.get_image())
    # The 33 dark modules of the one finder pattern stay square.
    dark = sum(map(sum, qr.modules))
    assert tags == {"circle": dark - 33, "rect": 33}


@pytest.mark.parametrize(
    ("body", "direction", "edge"),
    [
        # The bottom of 7 rows, and the right of 43 columns, each inside the
        # 2 modules of border.
        ("vertical-bars", "v", 20 + 7 * 10),
        ("horizontal-bars", "h", 20 + 43 * 10),
    ],
)
@pytest.mark.parametrize("factory", ["svg", "svg-path"])
def test_svg_bars(factory, body, direction, edge):
    """
    A bar ends at the edge of the symbol, which is nearer at the bottom than
    it would be of a square one.
    """
    qr = made("12345", "R7x43", image_factory=factory)
    img = qr.make_image(body=body)
    assert img.get_image().get("viewBox") == "0 0 470 110"
    # From the middle of its first module, the length of the bar, then half a
    # module more for the rounded end.
    ends = [
        float(y if along == "v" else x) + int(length) + 5
        for x, y, along, length in re.findall(
            r"M([\d.]+),([\d.]+)([hv])(\d+)", img.to_bytes().decode()
        )
        if along == direction
    ]
    assert ends
    assert max(ends) == edge


def test_svg_path():
    qr = made("12345", "R11x27", image_factory=SvgPathImage, border=0)
    img = qr.make_image()
    assert img.get_image().get("viewBox") == "0 0 270 110"
    path = img.path.get("d")
    # The outline of the finder pattern comes first, and the outlines cover
    # each dark module once.
    assert path.startswith("M0 0h7v7h-7z")
    assert img.path.get("transform") == "scale(10)"
    filled = [[False] * 27 for _ in range(11)]
    x = y = 0
    start = (0, 0)
    edges = []
    for command, number in _path_commands(path):
        if command in "Mm":
            x, y = (start[0] + number[0], start[1] + number[1])
            start = (x, y)
        elif command == "h":
            x += number[0]
        else:
            # A vertical side flips the modules to its right, row by row. The
            # "z" draws one back to the start when it is above or below.
            end = y + number[0] if command == "v" else start[1]
            edges.extend((row, x) for row in range(min(y, end), max(y, end)))
            x, y = (x, end) if command == "v" else start
    for row, col in edges:
        for c in range(col, 27):
            filled[row][c] = not filled[row][c]
    assert filled == [list(map(bool, row)) for row in qr.modules]
    assert max(row for row, _ in edges) == 10


def _path_commands(path):
    for command, numbers in re.findall(r"([Mmhvz])([-\d ]*)", path):
        yield command, [int(number) for number in numbers.split()]


@pytest.mark.parametrize("option", ["eye", "eye_drawer"])
def test_eye_frame_rejected(option):
    qr = made("12345", image_factory="png")
    with pytest.raises(
        ValueError, match=f"An rMQR Code can't have a styled eye frame \\({option}\\)"
    ):
        qr.make_image(**{option: "rounded"})
    # A square frame is the one it has.
    plain = qr.make_image().to_bytes()
    assert qr.make_image(eye="square").to_bytes() == plain


@pytest.mark.parametrize("option", ["embedded_image", "embedded_image_path"])
@pytest.mark.parametrize("factory", ["png", "svg"])
def test_embedded_image_rejected(factory, option):
    qr = made("12345", error_correction=H, image_factory=factory)
    with pytest.raises(
        ValueError, match=f"can't have an embedded image \\({option}\\)"
    ):
        qr.make_image(**{option: "logo.png"})
    assert qr.make_image(**{option: None}).modules_height == 11


@pytest.mark.parametrize("factory", ["png", "svg", "svg-path"])
def test_color_masks(factory):
    """
    A solid color mask is the colors of any code. A gradient isn't made for
    a rectangle.
    """
    qr = made("12345", image_factory=factory)
    with pytest.raises(
        ValueError,
        match=r"can't have a HorizontalGradiantColorMask: gradients and image "
        r"masks aren't supported yet for an rMQR Code",
    ):
        qr.make_image(color_mask=HorizontalGradiantColorMask())
    mask = SolidFillColorMask(front_color=(120, 0, 40), back_color=(255, 250, 240))
    colored = qr.make_image(color_mask=mask).to_bytes()
    assert (
        colored == qr.make_image(fill_color="#780028", back_color="#fffaf0").to_bytes()
    )
    assert colored != qr.make_image().to_bytes()


def test_color_mask_subclass():
    """
    A subclass of the solid mask is one, so it is accepted.
    """

    class Tinted(SolidFillColorMask):
        pass

    pytest.importorskip("PIL.Image")
    qr = made("12345", image_factory="pil")
    mask = Tinted(front_color=(120, 0, 40), back_color=(255, 250, 240))
    plain = SolidFillColorMask(front_color=(120, 0, 40), back_color=(255, 250, 240))
    colored = qr.make_image(color_mask=mask).to_bytes()
    assert colored == qr.make_image(color_mask=plain).to_bytes()
    assert colored != qr.make_image().to_bytes()


def test_make_shortcut():
    img = rmqr.make("12345", image_factory=TextImage, border=1)
    assert (img.modules_height, img.width) == (11, 27)
    assert img.border == 1
    img = rmqr.make(
        "abc",
        version="R9x59",
        error_correction="H",
        height=9,
        strategy="width",
        optimize=False,
        image_factory="png",
    )
    assert (img.modules_height, img.width) == (9, 59)
    assert img.border == 2
    assert rmqr.make("12345", height=7, image_factory="png").width == 43
    with pytest.raises(TypeError, match="data must not be None"):
        rmqr.make(None)
    assert qrcode.make_rmqr is rmqr.make
    assert "make_rmqr" in qrcode.__all__
    assert "RMQRCode" in qrcode.__all__


@pytest.mark.parametrize(
    ("args", "kwargs", "symbol"),
    [
        (["12345"], {}, "R11x27-M"),
        (
            ["--error-correction=H", "--border=0", "1"],
            {"error_correction": H, "border": 0},
            "R11x27-H",
        ),
    ],
)
@mock.patch("os.isatty", return_value=True)
def test_script(mock_isatty, capfd, args, kwargs, symbol):
    main(["--rmqr", *args])
    qr = qrcode.RMQRCode(**kwargs)
    qr.add_data(args[-1])
    assert qr.symbol_name == symbol
    assert capfd.readouterr().out == qr.get_ascii(tty=True)


def test_script_height_with_micro_is_an_error(capsys):
    with pytest.raises(SystemExit):
        main(["--micro", "--rows=7", "1"])
    assert "--rows is for an rMQR Code" in capsys.readouterr().err


@pytest.mark.parametrize("flag", [[], ["--rmqr"]])
@mock.patch("os.isatty", return_value=True)
def test_script_height_implies_rmqr(mock_isatty, capfd, flag):
    main([*flag, "--rows=9", "1"])
    qr = qrcode.RMQRCode(height=9)
    qr.add_data("1")
    assert capfd.readouterr().out == qr.get_ascii(tty=True)


@mock.patch("os.isatty", return_value=True)
def test_script_height(mock_isatty, capfd):
    main(["--rmqr", "--rows=13", "--border=0", "1"])
    qr = qrcode.RMQRCode(height=13, border=0)
    qr.add_data("1")
    assert qr.symbol_name == "R13x27-M"
    assert capfd.readouterr().out == qr.get_ascii(tty=True)


def test_script_output(tmp_path):
    path = tmp_path / "code.png"
    main(["--rmqr", "--factory=png", f"--output={path}", "12345"])
    assert struct.unpack(">II", path.read_bytes()[16:24]) == (310, 150)
    path = tmp_path / "code.svg"
    main(["--rmqr", "--factory-drawer=circle", f"--output={path}", "12345"])
    assert b'viewBox="0 0 310 150"' in path.read_bytes()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--error-correction=L", "1"], "only error correction levels M and H"),
        (["--mask-pattern=0", "1"], "it has one mask pattern"),
        (["--micro", "1"], "not allowed with argument --rmqr"),
        (["--rows=8", "1"], "argument --rows: invalid choice"),
        (["--rows=7", "9" * 103], "an rMQR code of height 7"),
        (["9" * 362], "Data too large for an rMQR code"),
    ],
)
def test_script_errors(args, message, capsys):
    with pytest.raises(SystemExit):
        main(["--rmqr", *args])
    assert message in capsys.readouterr().err


# Zint 2.16.0: zint -b RMQR --vers 1 --secure 2 -d 点茗 --dump
ZINT_KANJI_R7X43 = """
FE AA AE AA AA E
82 53 7B 60 78 A
BA BA 4E 9F 7F E
BA 6E 53 39 A2 2
BA 3F 4E 56 F2 A
82 FE 8B 86 1A 2
FE AA AE AA AB E
"""


def test_kanji_matches_zint():
    qr = qrcode.RMQRCode(version="R7x43")
    qr.add_data(QRData("点茗", mode=MODE_KANJI))
    qr.make(fit=False)
    expected = [
        f"{int(row.replace(' ', ''), 16):0{len(row.replace(' ', '')) * 4}b}"[:43]
        for row in ZINT_KANJI_R7X43.split("\n")
        if row
    ]
    assert [
        "".join("1" if module else "0" for module in row)
        for row in qr.get_matrix(border=0)
    ] == expected


def test_kanji_bitstream():
    version = rmqr.VERSIONS["R7x43"]
    buffer = util.BitBuffer()
    rmqr.write_data_list(buffer, [QRData("点茗", mode=MODE_KANJI)], version)
    bits = bit_string(buffer)
    # Mode indicator 100, a 2-bit count of 2, then 13 bits a character.
    assert bits[:5] == "100" + "10"
    assert len(bits) == 5 + 2 * 13


def test_kanji_count_overflows():
    # R7x43 counts Kanji in 2 bits, so at most 3 characters.
    qr = qrcode.RMQRCode(version="R7x43")
    qr.add_data(QRData("点" * 4, mode=MODE_KANJI))
    with pytest.raises(DataOverflowError, match="at most 3 characters, and one has 4"):
        qr.make(fit=False)


def test_kanji_best_fit():
    qr = qrcode.RMQRCode()
    qr.add_data(QRData("点茗", mode=MODE_KANJI))
    qr.make()
    # R11x27 (297 modules) is smaller than R7x43 (301).
    assert qr.symbol_name == "R11x27-M"
    assert [chunk.mode for chunk in qr.data_list] == [MODE_KANJI]


def test_digits_are_not_split():
    qr = qrcode.RMQRCode()
    with mock.patch.object(util, "_optimal_chunks", side_effect=AssertionError):
        qr.add_data("1" * 361)
        qr.make()
    assert [(chunk.mode, len(chunk)) for chunk in qr.data_list] == [(MODE_NUMBER, 361)]
    assert qr.symbol_name == "R17x139-M"


def test_split_is_kept():
    """
    The split for a version is made once: best_fit() and then makeImpl()
    use it, until the data changes.
    """
    qr = qrcode.RMQRCode()
    with mock.patch.object(util, "_optimal_chunks", wraps=util._optimal_chunks) as dp:
        qr.add_data("Hello World 12345 abc")
        # For the version with the longest counts, until there is a fit.
        assert dp.call_count == 1
        qr.make()
        splits = dp.call_count
        assert qr._splits
        assert len(qr._splits) == splits
        qr.best_fit()
        qr.make()
        assert dp.call_count == splits
        qr.add_data("more")
        assert qr._splits == {
            (3, *rmqr.VERSIONS["R17x139"].mode_sizes.values()): mock.ANY
        }
        qr.clear()
        assert qr._splits == {}
        # And when something else has set data_list.
        qr.add_data("abc")
        qr.make()
        qr.data_list = [QRData("5")]
        qr.best_fit()
        assert [chunk.data for chunk in qr.data_list] == [b"5"]


def test_too_much_data_is_not_split_for_each_version():
    """
    Versions which can't hold the fewest bits that the data takes are skipped,
    so the data is split for the version which says why it doesn't fit and
    for those which might hold it, not for all the lengths there are.
    """
    sizes = {tuple(version.mode_sizes.values()) for version in rmqr.VERSIONS.values()}
    qr = qrcode.RMQRCode(error_correction="H")
    with mock.patch.object(util, "_optimal_chunks", wraps=util._optimal_chunks) as dp:
        qr.add_data("Hello World 12345 abc " * 4)
        with pytest.raises(
            DataOverflowError, match=r"Data size \(\d+ bits\) > .*R17x139-H"
        ):
            qr.best_fit()
    assert len(sizes) > 4
    assert dp.call_count <= 3


def test_best_fit_overflow_reason_is_of_the_largest():
    # The widest of the height has the most room, when R17x139 isn't there.
    qr = qrcode.RMQRCode(height=9, strategy="width")
    qr.add_data("a" * 62)
    with pytest.raises(
        DataOverflowError, match=r"of height 9 .*in version R9x139-M \(\d+ bits\)"
    ):
        qr.best_fit()


@pytest.mark.parametrize("strategy", ["area", "width"])
def test_fit_can_get_shorter_when_data_is_added(strategy):
    qr = qrcode.RMQRCode(strategy=strategy)
    qr.add_data("a" * 10)
    assert qr.version == "R13x27"
    qr.add_data("a")
    qr.make()
    assert qr.version == "R11x43"
