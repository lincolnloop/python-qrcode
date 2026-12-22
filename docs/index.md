<div class="atelier-hero" markdown>

<div class="atelier-hero__lockup" markdown>

![python-qrcode logo](assets/images/mark.svg){ .atelier-hero__mark }

<div class="atelier-hero__copy" markdown>

# python-qrcode

Generate QR codes in pure Python. No dependencies required.
{ .qr-intro }

</div>

</div>

<div class="atelier-actions" markdown>

[Explore gallery](guides/gallery.md){ .atelier-btn .atelier-btn--primary }
[Quickstart](#quickstart){ .atelier-btn .atelier-btn--ghost }

</div>

<div class="qr-grid qr-showcase" markdown>

[![](assets/images/basic-qr.png)Default](#quickstart)

[![](assets/images/styled-gradient.png)Colors](guides/styling.md#color-masks)

[![](assets/images/styled.png)Shapes](guides/styling.md#module-shapes)

[![](assets/images/styled-logo.png)Logos](guides/styling.md#embedded-logos)

[![](assets/images/small-codes.png)Micro & rMQR](guides/small-codes.md)

</div>

</div>

## Install

Requires Python 3.11+.

<div class="atelier-panel" markdown>

=== "pip"

    ```bash
    pip install qrcode
    ```

=== "uv"

    ```bash
    uv add qrcode
    ```

</div>

## Quickstart

<div class="atelier-panel" markdown>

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

</div>

## Custom colors

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    fill_color="#006d69",
    back_color="#e6f7f3",
)
img.save("colored.png")
```

![Teal QR code on soft mint](assets/images/colored-qr.png)

</div>

## Explore

<div class="atelier-bento" markdown>

<div class="atelier-bento__card atelier-bento__card--featured" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "gallery.svg"
</div>

### [Example gallery](guides/gallery.md)

Copy a design and its Python recipe — shapes, corner eyes, gradients, image masks, and embedded logos.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "formats.svg"
</div>

### [Output formats](guides/output-formats.md)

Save a PNG or SVG, embed a data URI, or print to the terminal.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "web.svg"
</div>

### [On the web](guides/web.md)

Serve codes from Django, Flask, FastAPI, or any other framework.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "styling.svg"
</div>

### [Styling & logos](guides/styling.md)

Add shapes, gradients, image masks, and logos to PNG or SVG codes.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "small-codes.svg"
</div>

### [Micro QR & rMQR](guides/small-codes.md)

Fit small labels with a Micro QR square or a strip of rMQR.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "facts.svg"
</div>

### [How QR codes work](guides/facts.md)

Explore finder patterns, data modes, masks, error correction, and why styled codes still scan.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "api.svg"
</div>

### [Python API](reference/api.md)

Use `QRCode` to combine data, reuse settings, or inspect the matrix.

</div>

<div class="atelier-bento__card" markdown>

<div class="atelier-art atelier-bento__art" aria-hidden="true">
--8<-- "cli.svg"
</div>

### [Command line](reference/cli.md)

Pipe data into `qr` and save the result.

</div>

</div>
