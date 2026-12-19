# Output Formats

Use `qrcode.make(data)` for PNG. For other formats, set `image_factory` to a shortcut or a [factory class](../reference/api.md#built-in-factories). The same option works with `QRCode()` and `qr.make_image()`.

| Output | Shortcut | When to use it |
| --- | --- | --- |
| [PNG](#png) | `"png"` | [Body shapes and eyes](styling.md) without Pillow |
| PNG, JPEG, WebP, GIF | `"pil"` | Edit images with Pillow |
| [Styled images](styling.md) | `"styled-pil"` | Add shapes, gradients or logos with Pillow |
| [SVG](#svg) | `"svg-path"` | Compact vector graphics |
| SVG rectangles | `"svg"` | Edit individual modules |
| Inline SVG | `"svg-fragment"` | Embed in HTML without an XML declaration |

Use `"svg-path-fill"` or `"svg-fill"` for a white background.

`save()` picks the format from the file name. With Pillow, `img.save("code.jpg")` writes a JPEG; a name with no suffix, or one Pillow doesn't know, gets PNG. A factory which writes one format refuses a name for another, so `PngImage` raises `ValueError` for `"code.pdf"` rather than writing a PNG under that name. Pass `format=` to choose the format yourself: `img.save("code.jpg", format="PNG")`.

## PNG

The default factory is `PngImage` unless Pillow is installed, in which case it’s `PilImage`. Both accept hex colors and RGB or RGBA tuples.

```python
import qrcode

img = qrcode.make(
    "Some data",
    image_factory="png",
    eye="leaf",
    eye_center="squircle",
    fill_color="#1d3557",
    back_color="transparent",
)
img.save("code.png")
```

!!! note "Color names without Pillow"
    `PngImage` natively understands `"black"`, `"white"`, `"transparent"`, `#rgb`/`#rrggbb` hex strings, and `(r, g, b[, a])` tuples. Named CSS colors (like `"darkblue"`) require Pillow.

??? info "PNG compression and batch performance"
    `PngImage` defaults to `compress_level=6` for a balance of speed and file size.
    For batch generation, try `qr.make_image(image_factory="png", compress_level=1)`.
    In benchmarks at `box_size=10`, level 1 roughly halved PNG encoding time but produced
    33–72% larger files. Level 4 offers a middle ground. Level 9 saved
    4–12% compared with level 6 but took 3–6 times as long.
    Level 0 disables compression. All levels produce identical pixels.

### Image dimensions

Use `img.pixel_size` for the full image width. `img.modules_count` (also `img.width`) counts modules inside the border.

```python
img = qrcode.make("Some data")
img.modules_count  # 21 (modules, without border)
img.pixel_size     # 290 (pixels, including border — matches img.size[0] for Pillow)
```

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

### SVG bytes and text

```python
svg_bytes = img.to_bytes()
svg_text = img.to_string(encoding="unicode")
```

## Bytes & HTML

Every image factory provides `to_bytes()` for web responses and `to_data_uri()` for inline `<img src>` or CSS `url()`:

```python
import qrcode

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
