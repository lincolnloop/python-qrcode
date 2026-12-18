# Output Formats

Pick an image factory based on where the QR code will be displayed.

## Choosing a factory

| Factory | Shortcut | Output | Extra deps | Best for |
| --- | --- | --- | --- | --- |
| `PurePngImage` | `"png"` | PNG | None | Small, fast PNGs without installing Pillow (default when Pillow is absent) |
| `PilImage` | `"pil"` | PNG, JPEG, WebP, GIF… | `qrcode[pil]` | Default when Pillow is installed; full Pillow post-processing |
| `StyledPilImage` | `"styled-pil"` | PNG, JPEG, WebP… | `qrcode[pil]` | Rounded shapes, gradients, and center logos ([Styling guide](styling.md)) |
| `SvgPathImage` | `"svg-path"` | Standalone SVG | None | Crisp vector graphics; merges modules into one compact `<path>` |
| `SvgPathFillImage` | `"svg-path-fill"` | Standalone SVG | None | Same as `SvgPathImage`, with a solid white background |
| `SvgImage` / `SvgFillImage` | `"svg"` / `"svg-fill"` | Standalone SVG | None | One `<rect>` per module (or custom SVG drawers) |
| `SvgFragmentImage` | `"svg-fragment"` | SVG fragment | None | Embedding `<svg>` directly inside HTML (no XML declaration) |

Pass either a string shortcut (e.g. `image_factory="svg-path"`) or a factory class from `qrcode.image` to `qrcode.make(..., image_factory=...)`, `QRCode(image_factory=...)`, or `qr.make_image(image_factory=...)`.

---

## PNG (Pure Python & Pillow)

Both `PilImage` and `PurePngImage` accept `fill_color` and `back_color` as color names, hex strings, or RGB/RGBA tuples (`back_color="transparent"` enables alpha):

```python
import qrcode

# Pure Python PNG (zero dependencies)
img = qrcode.make(
    "Some data",
    image_factory="png",
    box_size=10,
    border=4,
    fill_color="#1d3557",
    back_color="transparent",
)
img.save("code.png")
```

!!! note "Color names without Pillow"
    `PurePngImage` natively understands `"black"`, `"white"`, `"transparent"`, `#rgb`/`#rrggbb` hex strings, and `(r, g, b[, a])` tuples. Named CSS colors (like `"darkblue"`) require Pillow.

### Pure Python PNG compression

`PurePngImage` defaults to `compress_level=6` for a balance of speed and file size.
For batch generation, try `qr.make_image(image_factory=PurePngImage, compress_level=1)`.
In benchmarks at `box_size=10`, level 1 roughly halved PNG encoding time but produced
33–72% larger files. Level 4 offers a middle ground. Level 9 saved
4–12% compared with level 6 but took 3–6 times as long.
Level 0 disables compression. All levels produce identical pixels.

### Image dimensions (`pixel_size` vs `modules_count` / `width`)

`img.modules_count` (also available as `img.width`) counts **QR modules** (excluding the border), not pixels. Use `img.pixel_size` for pixel dimensions when pasting or laying out images:

```python
img = qrcode.make("Some data")
img.modules_count  # 21 (modules, without border)
img.pixel_size     # 290 (pixels, including border — matches img.size[0] for Pillow)
```

---

## SVG

`SvgPathImage` is recommended for most SVG output: it traces the outlines of dark regions in a single `<path fill-rule="evenodd">`, producing files ~16× smaller than `SvgImage` with no hairline gaps when zoomed.

```python
import qrcode

img = qrcode.make("Some data", image_factory="svg-path")
img.save("code.svg")
```

### Sizing

SVGs omit fixed `width` and `height` attributes by default so they scale to fit their container via `viewBox`. Pass explicit dimensions when you want a fixed physical size:

```python
img = qrcode.make("Some data", image_factory="svg-path", width="29mm", height="29mm")
```

### Colors & root attributes

All SVG factories accept `fill_color` and `back_color` as CSS color strings (e.g. `"#1d3557"`, `"navy"`, `"transparent"`) or RGB/RGBA tuples:

```python
img = qrcode.make(
    "Some data",
    image_factory="svg-path",
    fill_color="#1d3557",
    back_color="#f1faee",
)
```

Extra string keyword arguments (without underscores) become attributes on the root `<svg>` element. Use `attrib` for reserved or hyphenated names:

```python
img = qrcode.make(
    "Some data",
    image_factory="svg-path",
    attrib={"class": "qr-code", "aria-label": "Scan me"},
)
```

### Exporting as bytes or a string

```python
svg_bytes = img.to_bytes()
svg_text = img.to_string(encoding="unicode")
```

---

## In-memory bytes & HTML (`to_bytes`, `to_data_uri`)

Every image factory provides `to_bytes()` for web responses and `to_data_uri()` for inline `<img src>` or CSS `url()`:

```python
img = qrcode.make("Some data")

# Raw encoded bytes (PNG by default)
png_bytes = img.to_bytes()

# Alternative raster formats require Pillow (qrcode[pil])
webp_bytes = qrcode.make("Some data", image_factory="pil").to_bytes(format="WEBP")

# Inline data URI
html = f'<img src="{img.to_data_uri()}" alt="QR code">'
```

- **PNG data URIs are the smallest** — less than half the size of `SvgPathImage` and a small fraction of `SvgImage`.
- Pillow factories accept `format=` (e.g., `img.to_data_uri(format="WEBP")`).
- Email clients usually block `data:` URIs; attach the image and reference it via `cid:` instead.

---

## Terminal & raw matrix

```python
import qrcode

qr = qrcode.QRCode()
qr.add_data("Some data")

# Unicode half-block string (compact)
text = qr.get_ascii()
qr.print_ascii(invert=True)

# ANSI background colors (requires a TTY)
qr.print_tty()

# Raw 2D list of booleans (includes border; pass border=0 to omit)
matrix = qr.get_matrix()
unbordered = qr.get_matrix(border=0)
```
