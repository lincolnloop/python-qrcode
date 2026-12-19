# python-qrcode

Generate QR codes in pure Python. No dependencies required.
{ .qr-intro }

<div class="qr-grid qr-showcase" markdown>

[![](assets/images/basic-qr.png)Default](#quickstart)

[![](assets/images/colored-qr.png)Colors](#custom-colors)

[![](assets/images/rounded.png)Rounded](guides/styling.md#module-shapes)

[![](assets/images/styled-gradient.png)Gradient](guides/styling.md#color-masks)

[![](assets/images/styled-logo.png)Logo](guides/styling.md#embedded-logos)

</div>

## Install

Requires Python 3.11+.

=== "pip"

    ```bash
    pip install qrcode
    ```

=== "uv"

    ```bash
    uv add qrcode
    ```

## Quickstart

=== "Python"

    ```python
    import qrcode

    img = qrcode.make("https://github.com/lincolnloop/python-qrcode")
    img.save("qrcode.png")
    ```

=== "Command line"

    ```bash
    # Print to the terminal
    qr "https://github.com/lincolnloop/python-qrcode"

    # Save a PNG
    qr --output=qrcode.png "https://github.com/lincolnloop/python-qrcode"
    ```

## Custom colors

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    fill_color="#1d3557",
    back_color="#f1faee",
)
img.save("colored.png")
```

![Navy QR code on pale green](assets/images/colored-qr.png)

</div>

## Explore

- [Example gallery](guides/gallery.md) — copy a design and its Python recipe.
- [Output formats](guides/output-formats.md) — save a PNG or SVG, embed a data URI or print to the terminal.
- [Styling & logos](guides/styling.md) — add shapes and gradients, then use SVG or Pillow for image masks and logos.
- [Python API](reference/api.md) — use `QRCode` to combine data, reuse settings or inspect the matrix.
- [Command line](reference/cli.md) — pipe data into `qr` and save the result.
