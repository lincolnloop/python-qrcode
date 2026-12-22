# ruff: noqa: INP001
"""
Draw the images for docs/guides/facts.md.

    uv run python doc/facts_images.py
"""

from pathlib import Path

import qrcode

OUT = Path(__file__).parents[1] / "docs/assets/images/facts"
URL = "https://github.com/lincolnloop/python-qrcode"
BORDER = 2

# Anatomy colours: (dark module, light module)
PARTS = {
    "finder": ("#1f5fbf", "#d6e4fa"),
    "timing": ("#d1561b", "#fde3d3"),
    "align": ("#0b8a5a", "#d2f2e3"),
    "format": ("#8b3fc4", "#eee0fa"),
    "level": ("#d6336c", "#fbdbe7"),
    "data": ("#153451", "#ffffff"),
}


def matrix(data, **kwargs):
    qr = qrcode.QRCode(border=0, **kwargs)
    qr.add_data(data)
    qr.make(fit="version" not in kwargs)
    return qr.modules


def path(cells):
    """An SVG path covering the (row, column) cells, a run of cells at a time."""
    parts, run = [], None
    for r, c in sorted(cells):
        if run and run[0] == r and run[1] + run[2] == c:
            run[2] += 1
            continue
        if run:
            parts.append(f"M{run[1]} {run[0]}h{run[2]}v1h-{run[2]}z")
        run = [r, c, 1]
    if run:
        parts.append(f"M{run[1]} {run[0]}h{run[2]}v1h-{run[2]}z")
    return "".join(parts)


def write_code(name, modules, dark="#153451"):
    """A plain code: one path of dark modules on white, with a small border."""
    n = len(modules) + 2 * BORDER
    cells = [
        (r + BORDER, c + BORDER)
        for r, row in enumerate(modules)
        for c, on in enumerate(row)
        if on
    ]
    # Big codes shrink below a pixel a module: let them blur rather than alias.
    crisp = "" if n > 80 else ' shape-rendering="crispEdges"'
    (OUT / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}"{crisp}>'
        f'<rect width="{n}" height="{n}" fill="#fff"/>'
        f'<path fill="{dark}" d="{path(cells)}"/></svg>\n'
    )


def level_cells(n):
    """The two modules holding the error correction level, in both copies."""
    return [(8, 0), (8, 1), (n - 1, 8), (n - 2, 8)]


def part_of(r, c, n):
    if (r, c) in level_cells(n):
        return "level"
    for fr, fc in [(0, 0), (0, n - 7), (n - 7, 0)]:
        if fr - 1 <= r <= fr + 7 and fc - 1 <= c <= fc + 7:
            return "finder"
    if n - 9 <= r <= n - 5 and n - 9 <= c <= n - 5:
        return "align"
    if (r, c) == (n - 8, 8):
        return "format"
    if (r == 8 and (c <= 8 or c >= n - 8)) or (c == 8 and (r <= 8 or r >= n - 7)):
        return "format"
    if r == 6 or c == 6:
        return "timing"
    return "data"


def write_anatomy(scheme, ink, line):
    modules = matrix("python-qrcode", version=2)
    n = len(modules)
    size, unit = 300, 300 / (n + 2 * BORDER)
    left, top = 190, 30

    cells = {}
    for r, row in enumerate(modules):
        for c, on in enumerate(row):
            dark, light = PARTS[part_of(r, c, n)]
            cells.setdefault(dark if on else light, []).append((r + BORDER, c + BORDER))

    def at(r, c):
        return left + (c + BORDER + 0.5) * unit, top + (r + BORDER + 0.5) * unit

    # (title, note, side, label y, [(module row, module column), ...])
    callouts = [
        ("Finder pattern", "Found from any angle", "left", 44, [(3, 3)]),
        ("Timing pattern", "Sets the module grid", "left", 124, [(6, 13)]),
        (
            "Error correction level",
            "Two modules, stored twice",
            "left",
            204,
            # Boxes, not points: (top row, left column, rows, columns)
            [(8, 0, 1, 2), (n - 2, 8, 2, 1)],
        ),
        ("Dark module", "Always dark", "left", 300, [(n - 8, 8)]),
        ("Format information", "Mask and checks", "right", 52, [(8, n - 4)]),
        ("Data", "Plus its error correction", "right", 160, [(13, 15)]),
        ("Alignment pattern", "Corrects for curves", "right", 288, [(n - 7, n - 7)]),
    ]
    out = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 360" '
            'font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">'
        ),
        (
            f'<g transform="translate({left} {top}) scale({unit})" '
            'shape-rendering="crispEdges">'
        ),
        f'<rect width="{n + 2 * BORDER}" height="{n + 2 * BORDER}" fill="#fff"/>',
    ]
    out += [f'<path fill="{fill}" d="{path(c)}"/>' for fill, c in cells.items()]
    out.append("</g>")
    for title, note, side, y, points in callouts:
        tx = left - 24 if side == "left" else left + size + 24
        anchor = "end" if side == "left" else "start"
        for point in points:
            if len(point) == 2:
                px, py = at(*point)
                mark = (
                    f'<circle cx="{px}" cy="{py}" r="4.5" fill="#153451" '
                    'stroke="#fff" stroke-width="2"/>'
                )
            else:
                # Outline the modules and point at the box's left edge.
                r, c, rows, cols = point
                bx, by = left + (c + BORDER) * unit, top + (r + BORDER) * unit
                px, py = bx - 2, by + rows * unit / 2
                mark = (
                    f'<rect x="{bx - 2}" y="{by - 2}" width="{cols * unit + 4}" '
                    f'height="{rows * unit + 4}" rx="2" fill="none" stroke="#fff" '
                    'stroke-width="4"/>'
                    f'<rect x="{bx - 2}" y="{by - 2}" width="{cols * unit + 4}" '
                    f'height="{rows * unit + 4}" rx="2" fill="none" '
                    f'stroke="{PARTS["level"][0]}" stroke-width="2"/>'
                )
            out.append(
                f'<polyline points="{tx + (8 if side == "left" else -8)},{y - 4} '
                f'{px},{py}" fill="none" stroke="{line}" stroke-width="1.5"/>' + mark
            )
        out.append(
            f'<text x="{tx}" y="{y}" text-anchor="{anchor}" fill="{ink}" '
            f'font-size="15" font-weight="650">{title}</text>'
            f'<text x="{tx}" y="{y + 19}" text-anchor="{anchor}" fill="{ink}" '
            f'font-size="13" opacity=".72">{note}</text>'
        )
    out.append("</svg>\n")
    (OUT / f"anatomy-{scheme}.svg").write_text("\n".join(out))


def write_corner(level):
    """The top left corner of a code, magnified, with its two level modules."""
    modules = matrix(URL, error_correction=level)
    dark, light = PARTS["level"]
    n = len(modules)
    corner = [
        (r, c)
        for r in range(10)
        for c in range(10)
        if modules[r][c] and (r, c) not in level_cells(n)
    ]
    out = [
        (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="-1 -1 11 11" '
            'shape-rendering="crispEdges">'
        ),
        '<rect x="-1" y="-1" width="11" height="11" fill="#fff"/>',
        f'<path fill="#153451" d="{path(corner)}"/>',
    ]
    for c in (0, 1):
        fill = dark if modules[8][c] else light
        out.append(f'<rect x="{c}" y="8" width="1" height="1" fill="{fill}"/>')
    out.append(
        '<rect x="-.12" y="7.88" width="2.24" height="1.24" fill="none" '
        f'stroke="{dark}" stroke-width=".24" shape-rendering="auto"/></svg>\n'
    )
    (OUT / f"level-{level.lower()}.svg").write_text("".join(out))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()
    write_anatomy("light", "#153451", "#153451")
    write_anatomy("dark", "#e3ebf3", "#92f1dc")
    for version in (1, 10, 25, 40):
        write_code(f"version-{version}", matrix("python-qrcode", version=version))
    for level in "LMQH":
        write_code(f"ec-{level.lower()}", matrix(URL, error_correction=level))
        write_corner(level)
    for pattern in range(8):
        write_code(f"mask-{pattern}", matrix(URL, mask_pattern=pattern))
    write_code("case-lower", matrix("https://example.com/menu/today"))
    write_code("case-upper", matrix("HTTPS://EXAMPLE.COM/MENU/TODAY"))


if __name__ == "__main__":
    main()
