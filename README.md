<div align="center">

<a href="https://lincolnloop.github.io/python-qrcode/">
  <img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/mark.svg" width="76" height="76" alt="python-qrcode">
</a>

# python-qrcode

**Generate QR codes in pure Python. No dependencies required.**

Create **PNG**, **SVG**, **data URIs**, and **terminal art** out of the box — with custom module shapes, corner eyes, gradients, image masks, and embedded logos.

<p>
  <a href="https://pypi.org/project/qrcode/"><img src="https://img.shields.io/pypi/v/qrcode?color=006D69&labelColor=153451" alt="PyPI version"></a>
  <a href="https://pypi.org/project/qrcode/"><img src="https://img.shields.io/pypi/pyversions/qrcode?color=006D69&labelColor=153451" alt="Python versions"></a>
  <a href="https://github.com/lincolnloop/python-qrcode/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/qrcode?color=006D69&labelColor=153451" alt="License"></a>
  <a href="https://lincolnloop.github.io/python-qrcode/"><img src="https://img.shields.io/badge/docs-online-006D69?labelColor=153451" alt="Documentation"></a>
</p>

**[Documentation](https://lincolnloop.github.io/python-qrcode/)** · **[Example Gallery](https://lincolnloop.github.io/python-qrcode/guides/gallery/)** · **[How QR Codes Work](https://lincolnloop.github.io/python-qrcode/guides/facts/)** · **[Changelog](https://github.com/lincolnloop/python-qrcode/blob/main/CHANGES.md)** · **[Contributing](https://github.com/lincolnloop/python-qrcode/blob/main/CONTRIBUTING.md)**

</div>

<br>

<div align="center">

| [<img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/basic-qr.png" width="116" alt="Default QR code">](https://lincolnloop.github.io/python-qrcode/#quickstart) | [<img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/colored-qr.png" width="116" alt="Custom colors QR code">](https://lincolnloop.github.io/python-qrcode/#custom-colors) | [<img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/styled.png" width="116" alt="Custom module and eye shapes QR code">](https://lincolnloop.github.io/python-qrcode/guides/styling/#module-shapes) | [<img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/styled-gradient.png" width="116" alt="Gradient QR code">](https://lincolnloop.github.io/python-qrcode/guides/styling/#color-masks) | [<img src="https://raw.githubusercontent.com/lincolnloop/python-qrcode/main/docs/assets/images/styled-logo.png" width="116" alt="Embedded logo QR code">](https://lincolnloop.github.io/python-qrcode/guides/styling/#embedded-logos) |
| :---: | :---: | :---: | :---: | :---: |
| **[Default](https://lincolnloop.github.io/python-qrcode/#quickstart)** | **[Colors](https://lincolnloop.github.io/python-qrcode/#custom-colors)** | **[Shapes](https://lincolnloop.github.io/python-qrcode/guides/styling/#module-shapes)** | **[Gradients](https://lincolnloop.github.io/python-qrcode/guides/styling/#color-masks)** | **[Logos](https://lincolnloop.github.io/python-qrcode/guides/styling/#embedded-logos)** |

</div>

## Install

Requires Python 3.11+. PNG, SVG, and terminal output work without extra packages:

```bash
pip install qrcode
# or with uv
uv add qrcode
```

Install with the `pil` extra for [Pillow](https://pypi.org/project/pillow/) support (extra raster formats, image editing, and custom color masks):

```bash
pip install "qrcode[pil]"
```

## Quickstart

### Python

```python
import qrcode

img = qrcode.make("https://github.com/lincolnloop/python-qrcode")
img.save("qrcode.png")
```

`qrcode.make()` accepts size, error correction, factory, and styling options directly:

```python
import qrcode

# Rounded SVG with custom colors and high error correction
img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    error_correction="H",
    image_factory="svg-path",
    body="rounded",
    fill_color="#1d3557",
    back_color="#f1faee",
)
img.save("qrcode.svg")
```

Use `QRCode` when you need multi-chunk data, reuse, terminal output, or the raw boolean matrix:

```python
import qrcode

qr = qrcode.QRCode(
    error_correction="M",
    box_size=10,
    border=4,
)
qr.add_data("https://github.com/lincolnloop/python-qrcode")

img = qr.make_image(fill_color="black", back_color="white")
img.save("qrcode.png")
```

### Command line

```bash
# Print to the terminal
qr "https://github.com/lincolnloop/python-qrcode"

# Save as PNG or compact SVG (.svg selects svg-path automatically)
qr --output=qrcode.png "https://github.com/lincolnloop/python-qrcode"
qr --output=qrcode.svg --fill-color="#1d3557" "https://github.com/lincolnloop/python-qrcode"
```

## Documentation

Full guides, copy-paste recipes, and API references live in the **[documentation](https://lincolnloop.github.io/python-qrcode/)**:

- **[Example Gallery](https://lincolnloop.github.io/python-qrcode/guides/gallery/)** — copy a design and its Python recipe
- **[Output Formats](https://lincolnloop.github.io/python-qrcode/guides/output-formats/)** — PNG, Pillow, compact SVG paths, HTML `to_data_uri()`, and terminal output
- **[On the Web](https://lincolnloop.github.io/python-qrcode/guides/web/)** — serve codes from Django, Flask, FastAPI and others
- **[Styling & Logos](https://lincolnloop.github.io/python-qrcode/guides/styling/)** — module shapes, corner eyes, gradients, image masks, and center logos
- **[How QR Codes Work](https://lincolnloop.github.io/python-qrcode/guides/facts/)** — finder patterns, versions, data modes, error correction, and masks
- **[Python API Reference](https://lincolnloop.github.io/python-qrcode/reference/api/)** & **[CLI Reference](https://lincolnloop.github.io/python-qrcode/reference/cli/)**
- **[Migration Guide](https://lincolnloop.github.io/python-qrcode/upgrading/)** — upgrading to 9.0
