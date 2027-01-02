<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "formats.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Output Formats

Use `qrcode.make(data)` for PNG. For other formats, set `image_factory` to a shortcut or a [factory class](../reference/api.md#built-in-factories). The same option works with `QRCode()` and `qr.make_image()`.
{ .qr-intro }

</div>

</div>

| Output | Shortcut | When to use it |
| --- | --- | --- |
| [PNG](#png) | `"png"` | [Shapes, gradients, image masks and logos](styling.md) without Pillow |
| PNG, JPEG, WebP, GIF | `"pil"` | Edit with Pillow or use artwork in other raster formats |
| [SVG](#svg) | `"svg-path"` | Compact vector graphics |
| SVG rectangles | `"svg"` | Edit individual modules |
| [Inline SVG](web.md) | `"svg-path-fill"` | Embed in HTML with `str(img)`, on a white background |
| SVG rectangles, no XML declaration | `"svg-fragment"` | Add individual modules to another SVG or XML document |
| [Unicode text](#terminal-raw-matrix) | `"text"` | Terminal display and UTF-8 `.txt` files |

Use `"svg-path-fill"` or `"svg-fill"` for a white background.

`save()` picks the format from the file name. With Pillow, `img.save("code.jpg")` writes a JPEG; a name with no suffix, or an unrecognized suffix, gets PNG. However, Pillow still raises `ValueError` for known non-Pillow formats like `.svg` and `.txt` rather than silently writing a PNG. Single-format factories (`PngImage`, SVG, `TextImage`) likewise refuse a suffix naming another format, so `PngImage` raises `ValueError` for `"code.pdf"`. Pass `format=` to choose the format yourself: `img.save("code.jpg", format="PNG")`.

## Previews

Call `show()` from a desktop session to open a PNG in the system viewer or an SVG in the browser.

```python
import qrcode

img = qrcode.make("Hello", image_factory="svg-path-fill", eye="leaf")
img.show()
```

In Jupyter, put `img` on the last line of a cell to display PNG, Pillow, and SVG images inline (this also works on a remote notebook server). `TextImage` prints to `stdout` on `show()` and does not define a Jupyter `_repr_*_` hook (use `print(img)` in a notebook).

The built-in PNG and SVG factories use temporary files for desktop previews; use `save()` for a lasting copy. `BaseImage.show()` (used by `PngImage`, SVG, and custom factories) raises `qrcode.exceptions.ViewerError` if there is no graphical display, the viewer fails to launch, or the factory's `kind` is unsupported. `PilImage.show()` delegates directly to Pillow's viewer and does not raise `ViewerError`.

## PNG

The default factory is `PngImage` unless Pillow is installed, in which case it’s `PilImage`. Both smooth custom shapes and accept hex colors and RGB or RGBA tuples.

With `PilImage`, a code in color or with a style is saved with a palette if it has at most 30 colors, counting the shades which smooth its edges. That covers most codes without a gradient or a detailed logo, and is smaller and faster to write. With more colors, one with only black, white and grays is saved in grayscale, and any other in RGB or RGBA. `get_image()` still returns an RGB or RGBA image. To work with the colors of a saved file in Pillow, convert it first: `Image.open("code.png").convert("RGB")`. Files with metadata, or saved with Pillow options other than `compress_level`, `compress_type`, `dpi` and `optimize`, keep the mode of the image.

For solid colors, the built-in `"png"` writer keeps plain squares at 1 bit per pixel. For curves and fractional gaps, it samples a 4 × 4 grid per pixel and stores 16 shades in a 4-bit PNG. This also works with transparent backgrounds. Set `antialias=False` for smaller, two-color files or processes such as engraving. An [`eye_color`](styling.md#eye-color) different from the fill adds its own shades, in an 8-bit PNG, or a 2-bit one if nothing is smoothed.

[Image masks](styling.md#image-masks) and [logos](styling.md#embedded-logos) use RGB or RGBA with 8 bits per channel. So do [gradients](styling.md#color-masks), unless they have at most 256 colors, as most do with square modules: those use a palette. Select `image_factory="png"` to use the built-in reader for PNG artwork even when Pillow is installed.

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

PNG and Pillow images of more than `max_pixels` pixels (89,478,485 by default, about 9,459 pixels square) raise `ValueError`, so that a `box_size` or `border` from untrusted input can't use up the memory. For a larger image, set the limit on a subclass, or use SVG, which has none:

```python
from qrcode.image.pure import PngImage

class LargePngImage(PngImage):
    max_pixels = 400_000_000  # or None for no limit

img = qrcode.make("Some data", box_size=500, image_factory=LargePngImage)
```

## SVG

Use `"svg-path"` for compact SVG output. All SVG factories support the same [body shapes and eyes](styling.md#module-shapes) and [gradients](styling.md#color-masks) as PNG and Pillow. SVG gradients stay vector-based when resized. All SVG factories can [embed logos and image masks](styling.md#image-masks) without Pillow.

```python
import qrcode

img = qrcode.make("Some data", image_factory="svg-path")
img.save("code.svg")
```

With full-size square modules and square eyes, `SvgPathImage` merges adjacent dark modules into outlines in a single `<path fill-rule="evenodd">`. This avoids hairline gaps when zooming. The path data (`img.path.get("d")`) can be reused elsewhere with either fill rule. Horizontal and vertical bars use one continuous outline per run.

### Custom gaps

For a custom gap, pass a drawer to `body`. The `size_ratio` defaults to `Decimal(1)` for a full-size module. This example draws circles at 90% of the module width.

```python
from decimal import Decimal

import qrcode
from qrcode.image.styles.moduledrawers.svg import SvgPathCircleDrawer

img = qrcode.make(
    "Some data",
    image_factory="svg-path-fill",
    body=SvgPathCircleDrawer(size_ratio=Decimal("0.9")),
)
img.save("dots.svg")
```

| Factory | Square drawer | Circle drawer |
| --- | --- | --- |
| `"svg-path"`, `"svg-path-fill"` | `SvgPathSquareDrawer` | `SvgPathCircleDrawer` |
| `"svg"`, `"svg-fill"`, `"svg-fragment"` | `SvgSquareDrawer` | `SvgCircleDrawer` |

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

Extra string keyword arguments (without underscores) become attributes on the root `<svg>` element. Use `attrib` for reserved or hyphenated names. Tag, attribute, and `attrib` keys must be valid XML names (invalid names raise `ValueError`):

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
svg_text = str(img)  # without the XML declaration
```

## Bytes & HTML

Every image factory provides `to_bytes()` for web responses and `to_data_uri()` for inline `<img src>` or CSS `url()`. See [On the Web](web.md) for Django, Flask and FastAPI examples.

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
- Email clients usually block `data:` URIs; [attach the image](web.md#email) and reference it via `cid:` instead.

## Terminal & raw matrix

`TextImage` (`image_factory="text"`) renders Unicode half-block characters (two module rows per text line). `box_size` is ignored because each module is half a character. Use `str(img)` to get the text, `tty=True` to include ANSI colors (which implies `invert=True`), and `save()`, `to_bytes()`, or `to_data_uri()` for UTF-8 files, bytes, or `data:text/plain;charset=utf-8;base64,...` URIs. `save()` also accepts text streams such as `io.StringIO` or `sys.stdout`.

```python
import qrcode

qr = qrcode.QRCode()
qr.add_data("Some data")

# Unicode half-block string (compact)
text = qr.get_ascii()
qr.print_ascii(invert=True)

# The same text from the "text" image factory
img = qr.make_image("text", invert=True)
text = str(img)
utf8_bytes = img.to_bytes()
data_uri = img.to_data_uri()
img.save("qr.txt")  # UTF-8

# ANSI-colored half-blocks (implies invert=True)
tty_img = qr.make_image("text", tty=True)
tty_img.show()  # prints to stdout

# ANSI background colors (requires a TTY)
qr.print_tty()

# Raw 2D list of booleans (includes border; pass border=0 to omit)
matrix = qr.get_matrix()
unbordered = qr.get_matrix(border=0)
```

`TextImage` (and thus `get_ascii()` and `print_ascii()`) and `get_matrix()` raise `ValueError` for more than a million modules, border included. Subclass `TextImage` and set `max_modules` to adjust or disable the limit for text output.
