# python-qrcode

Pure Python QR code generator. Generate **PNG**, **SVG**, **data URIs** and **terminal art** without extra packages. Customize shapes, corner markers and gradients in PNG and SVG. SVG also supports image fills and embedded logos. Add Pillow for the same features in raster output.

**[Documentation](https://lincolnloop.github.io/python-qrcode/)** · **[Changelog](https://github.com/lincolnloop/python-qrcode/blob/main/CHANGES.md)** · **[Contributing](https://github.com/lincolnloop/python-qrcode/blob/main/CONTRIBUTING.md)**

## Install

Requires Python 3.11+. PNG, SVG, and terminal output work out of the box:

```bash
pip install qrcode
```

Install with the `pil` extra for [Pillow](https://pypi.org/project/pillow/) support (extra raster formats, image masks and embedded logos in PNGs):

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

`qrcode.make()` also accepts size, error correction, factory, and image options directly:

```python
import qrcode

# Colored SVG with high error correction
img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    error_correction="H",
    image_factory="svg-path",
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
# Print to terminal
qr "Some text"

# Save as PNG or compact SVG (.svg selects svg-path automatically)
qr --output=test.png "Some text"
qr --output=test.svg --fill-color="#1d3557" "Some text"
```

## Documentation

Full guides and references are in the **[documentation](https://lincolnloop.github.io/python-qrcode/)**:

- [Output Formats](https://lincolnloop.github.io/python-qrcode/guides/output-formats/) — PNG, Pillow, compact SVG paths, HTML `to_data_uri()`, and terminal output
- [Styling & Logos](https://lincolnloop.github.io/python-qrcode/guides/styling/) — module drawers, eye styles, color masks, and center logos
- [Python API Reference](https://lincolnloop.github.io/python-qrcode/reference/api/) & [CLI Reference](https://lincolnloop.github.io/python-qrcode/reference/cli/)
- [Upgrading to 9.0](https://lincolnloop.github.io/python-qrcode/upgrading/)
