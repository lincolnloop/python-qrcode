# Output Formats

Pick an image factory based on where the QR code will be displayed.

## Choosing a factory

| Factory | Output | Extra deps | Best for |
| --- | --- | --- | --- |
| `PurePngImage` | PNG | None | Small, fast PNGs without installing Pillow (default when Pillow is absent) |
| `PilImage` | PNG, JPEG, WebP, GIF… | `qrcode[pil]` | Default when Pillow is installed; full Pillow post-processing |
| `StyledPilImage` | PNG, JPEG, WebP… | `qrcode[pil]` | Rounded shapes, gradients, and center logos ([Styling guide](styling.md)) |
| `SvgPathImage` | Standalone SVG | None | Crisp vector graphics; merges modules into one compact `<path>` |
| `SvgPathFillImage` | Standalone SVG | None | Same as `SvgPathImage`, with a solid white background |
| `SvgImage` / `SvgFillImage` | Standalone SVG | None | One `<rect>` per module (or custom SVG drawers) |
| `SvgFragmentImage` | SVG fragment | None | Embedding `<svg>` directly inside HTML (no XML declaration) |

Pass any factory to `qrcode.make(..., image_factory=...)` or `QRCode(image_factory=...)`.

---

## PNG (Pure Python & Pillow)

Both `PilImage` and `PurePngImage` accept `fill_color` and `back_color` as color names, hex strings, or RGB/RGBA tuples (`back_color="transparent"` enables alpha):

```python
import qrcode
from qrcode.image.pure import PurePngImage

qr = qrcode.QRCode(box_size=10, border=4)
qr.add_data("Some data")

# Pure Python PNG (zero dependencies)
img = qr.make_image(
    image_factory=PurePngImage,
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

### Image dimensions (`pixel_size` vs `width`)

`img.width` counts **QR modules** (excluding the border), not pixels. Use `img.pixel_size` for pixel dimensions when pasting or laying out images:

```python
img = qrcode.make("Some data")
img.width       # 21 (modules, without border)
img.pixel_size  # 290 (pixels, including border — matches img.size[0] for Pillow)
```

---

## SVG

`SvgPathImage` is recommended for most SVG output: it traces the outlines of dark regions in a single `<path fill-rule="evenodd">`, producing files ~16× smaller than `SvgImage` with no hairline gaps when zoomed.

```python
import qrcode
from qrcode.image.svg import SvgPathImage

img = qrcode.make("Some data", image_factory=SvgPathImage)
img.save("code.svg")
```

### Sizing

SVGs omit fixed `width` and `height` attributes by default so they scale to fit their container via `viewBox`. Pass explicit dimensions when you want a fixed physical size:

```python
qr = qrcode.QRCode(image_factory=SvgPathImage)
qr.add_data("Some data")
img = qr.make_image(width="29mm", height="29mm")
```

### Colors & root attributes

SVG factories ignore `fill_color` and `back_color`. Subclass a factory to change colors:

```python
from qrcode.image.svg import SvgPathImage


class BrandSvg(SvgPathImage):
    QR_PATH_STYLE = {**SvgPathImage.QR_PATH_STYLE, "fill": "#1d3557"}
    background = "#f1faee"


img = qrcode.make("Some data", image_factory=BrandSvg)
```

Extra string keyword arguments (without underscores) become attributes on the root `<svg>` element. Use `attrib` for reserved or hyphenated names:

```python
img = qr.make_image(attrib={"class": "qr-code", "aria-label": "Scan me"})
```

### Exporting as a string

```python
svg_text = img.to_string(encoding="unicode")
```

---

## Web & HTML (`to_data_uri`)

Every image factory provides `to_data_uri()` for inline `<img src>` or CSS `url()`:

```python
img = qrcode.make("Some data")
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

# Raw 2D list of booleans (includes border)
matrix = qr.get_matrix()
```
