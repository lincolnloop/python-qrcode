# ruff: noqa: INP001
"""
Draw the docs' social card: the image a link to them shows in Slack, on
Mastodon and elsewhere, 1200 x 630.

    uv run python doc/social_card.py FONTS

FONTS is a folder with the docs' fonts from Google Fonts, as ``DMSans.ttf``
and ``Fraunces.ttf`` (their variable versions).
"""

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import qrcode
from qrcode.image.svg import _outline_path

OUT = Path(__file__).parents[1] / "docs/assets/images/social-card.png"
URL = "https://lincolnloop.github.io/python-qrcode/"
ADDRESS = "lincolnloop.github.io/python-qrcode"

WIDTH, HEIGHT = 1200, 630
# The light theme's colours (extra.css).
INK = (21, 34, 54)
INK_SOFT = (67, 80, 102)
INK_MUTED = (108, 120, 140)
NAVY = (21, 52, 81)
ACCENT = (0, 109, 105)
TEAL = (91, 224, 198)
CORAL = (217, 93, 57)
# The Styles picture's gradient: a rich teal, bright at the top right and
# deep at the bottom left.
TEAL_GRADIENT = (
    (40, 205, 180),
    (0, 140, 130),
    (0, 82, 88),
)
GREY = (231, 233, 237)
BORDER = (231, 226, 218)
WHITE = (255, 255, 255)

# Shapes are drawn this many times larger, then scaled down to smooth them.
SMOOTH = 4


# Type


def font(fonts: Path, name: str, size: int, **axes: float):
    """A variable font at a size, with its axes (by name) set."""
    face = ImageFont.truetype(fonts / f"{name}.ttf", size)
    values = []
    for axis in face.get_variation_axes():
        label = axis["name"]
        label = label.decode() if isinstance(label, bytes) else label
        values.append(axes.get(label, axis["default"]))
    face.set_variation_by_axes(values)
    return face


# The background


# The glows of the home page's hero (.atelier-hero in extra.css), as CSS
# radial gradients: the size of the ellipse and its centre (as fractions of
# the card), the colour and its opacity at the centre, and where (as a
# fraction of the ellipse) it has faded out.
GLOWS = (
    ((0.60, 0.85), (0.10, 0.08), ACCENT, 0.11, 0.62),
    ((0.50, 0.75), (0.90, 0.10), CORAL, 0.09, 0.58),
    ((0.50, 0.70), (0.52, 1.00), NAVY, 0.06, 0.70),
)
# Stronger than on the page, to show in a small preview.
GLOW_STRENGTH = 1.8


def glow(img: Image.Image, size, centre, color, opacity: float, stop: float):
    """Paint a radial gradient which fades from ``color`` at its centre."""
    rx, ry = round(size[0] * WIDTH), round(size[1] * HEIGHT)
    # Pillow's gradient is 0 at the centre and 255 half way to a corner, at
    # the edge of the circle it fits in.
    falloff = Image.radial_gradient("L").resize((2 * rx, 2 * ry))
    peak = 255 * opacity * GLOW_STRENGTH
    alpha = falloff.point(lambda v: round(peak * max(0.0, 1 - v / 255 / stop)))
    x, y = round(centre[0] * WIDTH) - rx, round(centre[1] * HEIGHT) - ry
    img.paste(color, (x, y, x + 2 * rx, y + 2 * ry), alpha)


def background() -> Image.Image:
    """The hero's background: white, with its glows and a grid of dots."""
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    for args in GLOWS:
        glow(img, *args)
    dots = Image.new("L", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(dots)
    for y in range(3, HEIGHT, 24):
        for x in range(3, WIDTH, 24):
            draw.ellipse((x - 1.5, y - 1.5, x + 1.5, y + 1.5), fill=round(255 * 0.08))
    img.paste(ACCENT, (0, 0), dots)
    return img


# Shapes


def fit(img: Image.Image, size) -> Image.Image:
    if isinstance(size, int):
        size = (size, size)
    return img.resize(size, Image.Resampling.LANCZOS)


def rounded(img: Image.Image, box, radius: int, fill, outline=None, width=2):
    """A smooth rounded rectangle, with an outline ``width`` wide."""
    x0, y0, x1, y1 = (round(v) for v in box)
    w, h = x1 - x0, y1 - y0

    def mask(inset):
        big = Image.new("L", (w * SMOOTH, h * SMOOTH))
        ImageDraw.Draw(big).rounded_rectangle(
            (
                inset * SMOOTH,
                inset * SMOOTH,
                (w - inset) * SMOOTH - 1,
                (h - inset) * SMOOTH - 1,
            ),
            radius=max(0, radius - inset) * SMOOTH,
            fill=255,
        )
        return fit(big, (w, h))

    if outline:
        img.paste(outline, (x0, y0), mask(0))
        img.paste(fill, (x0, y0), mask(width))
    else:
        img.paste(fill, (x0, y0), mask(0))


def shadow(img: Image.Image, box, radius: int, drop=14, blur=22, strength=60):
    x0, y0, x1, y1 = box
    layer = Image.new("L", img.size)
    ImageDraw.Draw(layer).rounded_rectangle(
        (x0, y0 + drop, x1, y1 + drop), radius=radius, fill=strength
    )
    img.paste(INK, (0, 0), layer.filter(ImageFilter.GaussianBlur(blur)))


def mark(size: int) -> Image.Image:
    """The mark, drawn as the SVG is: a navy tile with finder outlines."""
    big = size * SMOOTH * 2
    unit = big / 32
    tile = Image.new("RGBA", (big, big))
    draw = ImageDraw.Draw(tile)
    draw.rounded_rectangle((0, 0, big - 1, big - 1), radius=3.5 * unit, fill=NAVY)
    half = 1.5 * unit
    for x, y in ((5.5, 5.5), (19.5, 5.5), (5.5, 19.5)):
        draw.rectangle(
            (
                x * unit - half,
                y * unit - half,
                (x + 7) * unit + half,
                (y + 7) * unit + half,
            ),
            outline=WHITE,
            width=round(3 * unit),
        )
    for x, y in ((18, 18), (23, 23)):
        draw.rectangle((x * unit, y * unit, (x + 5) * unit, (y + 5) * unit), fill=TEAL)
    return fit(tile, size)


# Codes, drawn by this library


def made(data=URL, factory=qrcode.QRCode, **kwargs):
    qr = factory(border=0, **kwargs)
    qr.add_data(data)
    qr.make()
    return qr


DOCS = made(error_correction="M")


def draw_code(qr, box: int, **style) -> Image.Image:
    qr.box_size = box
    style.setdefault("fill_color", NAVY)
    style.setdefault("back_color", WHITE)
    return qr.make_image(**style).get_image().convert("RGB")


def busiest(n: int) -> tuple[int, int]:
    """The top left of an ``n`` x ``n`` patch of the data about half dark."""
    modules = DOCS.modules
    count = len(modules)
    best = None
    for row in range(8, count - 8 - n):
        for col in range(8, count - 8 - n):
            lines = [modules[row + i][col : col + n] for i in range(n)]
            rows = [sum(line) for line in lines]
            cols = [sum(line) for line in zip(*lines, strict=True)]
            if min(rows + cols) < 1 or max(rows + cols) == n:
                continue
            score = -abs(sum(rows) - n * n / 2)
            if best is None or score > best[0]:
                best = (score, (row, col))
    return best[1]


def close_up(size, n: int, **style) -> Image.Image:
    """A close-up of ``n`` x ``n`` modules of the docs' code in a style."""
    row, col = busiest(n)
    box = 40
    img = draw_code(DOCS, box, **style)
    crop = (col * box, row * box, (col + n) * box, (row + n) * box)
    return fit(img.crop(crop), size)


def recolor(img: Image.Image, stops) -> Image.Image:
    """
    Colour the dark of a black and white image with a diagonal gradient
    through ``stops``, from the top right to the bottom left.
    """
    w, h = img.size
    ramp = Image.linear_gradient("L").rotate(-45, expand=True)
    inner = round(256 / 2**0.5)
    ramp = ramp.crop(
        (
            (ramp.width - inner) // 2,
            (ramp.height - inner) // 2,
            (ramp.width + inner) // 2,
            (ramp.height + inner) // 2,
        )
    ).resize((w, h))
    # A table for each of red, green and blue, mixing the stops on each side.
    bands = ([], [], [])
    for step in range(256):
        at = step / 255 * (len(stops) - 1)
        i = min(int(at), len(stops) - 2)
        t = at - i
        for band, a, b in zip(bands, stops[i], stops[i + 1], strict=True):
            band.append(round(a + (b - a) * t))
    colors = Image.merge("RGB", [ramp.point(band) for band in bands])
    out = Image.new("RGB", (w, h), WHITE)
    out.paste(colors, (0, 0), img.convert("L").point(lambda v: 255 - v))
    return out


# The pictures beside the features


def png_icon(size: int) -> Image.Image:
    """Square modules, close up."""
    return close_up(size, 4, body="square")


def svg_icon(size: int) -> Image.Image:
    """The outline SvgPathImage draws for a few modules, with its corners."""
    modules = [[True, True, False], [True, False, False], [True, True, True]]
    # Follow the path's moves and lines to the corners of each outline.
    outlines, x, y = [], 0, 0
    path = _outline_path(modules, 0)
    for op, a, b in re.findall(r"([Mmhvz])(-?\d*)(?: (-?\d+))?", path):
        if op in "Mm":
            x, y = (int(a), int(b)) if op == "M" else (x + int(a), y + int(b))
            outlines.append([(x, y)])
        elif op == "h":
            x += int(a)
            outlines[-1].append((x, y))
        elif op == "v":
            y += int(a)
            outlines[-1].append((x, y))
        else:
            x, y = outlines[-1][0]
    big = size * SMOOTH
    unit = big / 3.8
    offset = 0.4 * unit
    img = Image.new("RGB", (big, big), WHITE)
    draw = ImageDraw.Draw(img)
    node = 0.2 * unit
    for points in outlines:
        corners = [(offset + px * unit, offset + py * unit) for px, py in points]
        draw.polygon(corners, fill=GREY)
        draw.line(
            [*corners, corners[0]],
            fill=INK_SOFT,
            width=round(0.16 * unit),
            joint="curve",
        )
        for cx, cy in corners:
            draw.rectangle(
                (cx - node, cy - node, cx + node, cy + node),
                fill=WHITE,
                outline=INK,
                width=round(0.09 * unit),
            )
    return fit(img, size)


def styles_icon(size: int) -> Image.Image:
    """The top left corner, with a leaf eye, rounded modules and a gradient."""
    box = 40
    corner = draw_code(DOCS, box, body="rounded", eye="leaf", fill_color=(0, 0, 0))
    corner = corner.crop((0, 0, 9 * box, 9 * box))
    return fit(recolor(corner, TEAL_GRADIENT), size)


def micro_icon(size: int) -> Image.Image:
    return fit(draw_code(made("01234567", qrcode.MicroQRCode), 12), size)


def rmqr_icon(height: int) -> Image.Image:
    qr = made("PYTHON", qrcode.RMQRCode, height=7)
    width = round(qr.modules_count * height / qr.modules_height)
    return fit(draw_code(qr, 12), (width, height))


def unwhite(img: Image.Image) -> Image.Image:
    """
    Make the white of a picture clear, so it sits on the background: each
    pixel as little opaque as it can be and still look the same on white.
    """
    out = []
    for pixel in img.convert("RGB").get_flattened_data():
        alpha = 255 - min(pixel)
        if not alpha:
            out.append((0, 0, 0, 0))
            continue
        color = (round(255 - (255 - c) * 255 / alpha) for c in pixel)
        out.append((*color, alpha))
    clear = Image.new("RGBA", img.size)
    clear.putdata(out)
    return clear


GAP = 12


def feature_width(icon, label, face) -> int:
    text = ImageDraw.Draw(Image.new("RGB", (1, 1))).textlength(label, font=face)
    return icon.width + GAP + round(text)


def feature(img: Image.Image, x: int, y: int, height: int, icon, label, face) -> int:
    """A picture and its label, returning their width."""
    picture = unwhite(icon)
    img.paste(picture, (x, y + (height - icon.height) // 2), picture)
    ImageDraw.Draw(img).text(
        (x + icon.width + GAP, y + height // 2),
        label,
        font=face,
        fill=INK,
        anchor="lm",
    )
    return feature_width(icon, label, face)


# The card


def card(fonts: Path) -> Image.Image:
    """
    The mark and title centred across the top, over a band of the tagline,
    the features and the address beside the code, centred as one.
    """
    img = background()
    draw = ImageDraw.Draw(img)
    edge = 60

    # The mark centred on the whole name, from the top of its "h" to the
    # foot of its "p".
    points = 90
    title = font(fonts, "Fraunces", points, Weight=500, SOFT=45, opsz=144)
    mark_size = round(points * 0.98)
    gap = round(points * 0.28)
    name_width = draw.textlength("python-qrcode", font=title)
    _, ink_top, _, ink_bottom = draw.textbbox(
        (0, 0), "python-qrcode", font=title, anchor="ls"
    )
    baseline = edge + mark_size // 2 - (ink_top + ink_bottom) // 2
    x = round((WIDTH - (mark_size + gap + name_width)) / 2)
    img.paste(m := mark(mark_size), (x, edge), m)
    draw.text(
        (x + mark_size + gap, baseline),
        "python-qrcode",
        font=title,
        fill=INK,
        anchor="ls",
    )
    title_bottom = max(edge + mark_size, baseline + ink_bottom)

    # The band: the words beside the code, its top and foot level with theirs.
    y0 = title_bottom + 46
    mat = HEIGHT - edge - y0
    gutter = 72
    height = 58
    face = font(fonts, "DMSans", 27, Weight=600, opsz=27)
    rows = (
        (
            (png_icon(42), "PNG"),
            (svg_icon(42), "SVG"),
            (styles_icon(44), "Styles"),
        ),
        ((micro_icon(39), "Micro QR"), (rmqr_icon(26), "rMQR")),
    )
    spacing, row_spacing = 40, 22
    tagline = font(fonts, "DMSans", 44, Weight=500, opsz=40)
    column = max(
        *(
            sum(feature_width(icon, label, face) for icon, label in row)
            + spacing * (len(row) - 1)
            for row in rows
        ),
        round(draw.textlength("Generate QR codes", font=tagline)),
    )
    left = (WIDTH - (column + gutter + mat)) // 2

    # The tagline a little below the top of the code, the address's baseline
    # level with its foot, and the features half way between.
    line, cap, drop = 56, 31, 22
    for i, text in enumerate(("Generate QR codes", "in pure Python.")):
        draw.text(
            (left, y0 + drop + cap + i * line),
            text,
            font=tagline,
            fill=INK_SOFT,
            anchor="ls",
        )
    words_bottom = y0 + drop + cap + line + 10
    footer = font(fonts, "DMSans", 28, Weight=500, opsz=28)
    draw.text((left, y0 + mat), ADDRESS, font=footer, fill=INK_MUTED, anchor="ls")
    footer_top = y0 + mat - 21
    features = 2 * height + row_spacing
    y = round(words_bottom + (footer_top - words_bottom - features) / 2)
    for row in rows:
        x = left
        for icon, label in row:
            x += feature(img, x, y, height, icon, label, face) + spacing
        y += height + row_spacing

    # The code on a white mat with a soft shadow.
    x0, pad = left + column + gutter, 30
    box = (x0, y0, x0 + mat, y0 + mat)
    shadow(img, box, 28)
    rounded(img, box, 28, WHITE, outline=BORDER)
    code = draw_code(DOCS, 24, body="soft", eye="rounded")
    img.paste(fit(code, mat - 2 * pad), (x0 + pad, y0 + pad))
    return img


if __name__ == "__main__":
    card(Path(sys.argv[1])).save(OUT, optimize=True)
    print(f"Wrote {OUT}")  # noqa: T201
