# python-qrcode

Pure Python QR code generator. Outputs **PNG**, **SVG**, **data URIs**, and **terminal art** with zero required dependencies — plus styled shapes, gradients, and embedded logos with Pillow.

## Install

A standard install handles PNG, SVG, and terminal output out of the box (Python 3.11+):

=== "pip"

    ```bash
    pip install qrcode
    ```

=== "uv"

    ```bash
    uv add qrcode
    ```

Add the `pil` extra for [Pillow](https://pillow.readthedocs.io/) support (extra image formats, module shapes, gradients, and embedded logos):

=== "pip"

    ```bash
    pip install "qrcode[pil]"
    ```

=== "uv"

    ```bash
    uv add "qrcode[pil]"
    ```

## Quickstart

=== "Python"

    ```python
    import qrcode

    img = qrcode.make("https://github.com/lincolnloop/python-qrcode")
    img.save("qrcode.png")
    ```

=== "CLI"

    ```bash
    # Print to terminal
    qr "https://github.com/lincolnloop/python-qrcode"

    # Write a PNG file
    qr --output=qrcode.png "https://github.com/lincolnloop/python-qrcode"
    ```

<div class="qr-row" markdown>
<figure markdown>
![Basic black and white QR code](assets/images/basic-qr.png)
<figcaption>Default PNG output</figcaption>
</figure>
<figure markdown>
![Colored QR code](assets/images/colored-qr.png)
<figcaption>Custom <code>fill_color</code> &amp; <code>back_color</code></figcaption>
</figure>
</div>

## More control

`qrcode.make()` accepts `QRCode` parameters (`version`, `error_correction`, `box_size`, `border`, `image_factory`, `mask_pattern`, `optimize`) as well as factory options like `fill_color` and `back_color`:

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    error_correction="M",
    box_size=10,
    border=4,
    fill_color="#1d3557",
    back_color="#f1faee",
)
img.save("colored.png")
```

Use `QRCode` directly when you want to append multiple chunks, reuse settings, render terminal art, or inspect the raw matrix:

```python
import qrcode

qr = qrcode.QRCode(
    version=None,  # (1)!
    error_correction="M",
    box_size=10,
    border=4,
)
qr.add_data("https://github.com/lincolnloop/python-qrcode")

img = qr.make_image(fill_color="#1d3557", back_color="#f1faee")
img.save("colored.png")
```

1. `version` is `1`–`40` (version 1 is a 21×21 matrix). Leave as `None` to pick the smallest version that fits your data automatically.

!!! tip "Reusing a `QRCode` instance"
    `add_data()` appends to existing data. Call `qr.clear()` first to generate a fresh code with the same settings.

## Next steps

<div class="grid cards" markdown>

-   :lucide-image: **[Output Formats](guides/output-formats.md)**

    ---

    Choose between pure Python PNG, Pillow, compact SVG paths, HTML data URIs, and terminal output.

-   :lucide-palette: **[Styling & Logos](guides/styling.md)**

    ---

    Customize module shapes, eyes, color gradients, and center logos.

-   :lucide-code-2: **[Python API Reference](reference/api.md)**

    ---

    Parameters, methods, image factories, and extension hooks.

-   :lucide-terminal: **[CLI Reference (`qr`)](reference/cli.md)**

    ---

    All command-line flags and common shell recipes.

</div>
