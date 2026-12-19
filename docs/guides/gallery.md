# Example Gallery

Pick a design and copy its Python recipe. Each example encodes the same URL.

Shapes and gradients work without extra packages. For image masks and logos, use [SVG](#svg-image-mask-and-logo) or install [Pillow](styling.md#pillow-features) for PNG. Save the [sample logo](../assets/images/logo.png) as `logo.png` or use your own image.

## Basics

### Default

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make("https://github.com/lincolnloop/python-qrcode")
img.save("basic-qr.png")
```

![Default QR code](../assets/images/basic-qr.png)

</div>

### Custom colors

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    fill_color="#1d3557",
    back_color="#f1faee",
)
img.save("colored-qr.png")
```

![Custom colors QR code](../assets/images/colored-qr.png)

</div>

## Shapes

The built-in PNG writer smooths edges automatically. Set `antialias=False` for crisp, two-color output. For [SVG](output-formats.md#svg), use `"svg-path-fill"` and save as `.svg`. Keep the same `body`, `eye` and `eye_center` values.

### Gapped square

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="gapped-square",
    fill_color="#1d3557",
)
img.save("gapped-square.png")
```

![Gapped square QR code](../assets/images/gapped-square.png)

</div>

### Circle

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="circle",
    fill_color="#1d3557",
)
img.save("circle.png")
```

![Circle QR code](../assets/images/circle.png)

</div>

### Gapped circle

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="gapped-circle",
    fill_color="#1d3557",
)
img.save("gapped-circle.png")
```

![Gapped circle QR code](../assets/images/gapped-circle.png)

</div>

### Rounded

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    fill_color="#1d3557",
)
img.save("rounded.png")
```

![Rounded QR code](../assets/images/rounded.png)

</div>

### Vertical bars

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="vertical-bars",
    fill_color="#1d3557",
)
img.save("vertical-bars.png")
```

![Vertical bars QR code](../assets/images/vertical-bars.png)

</div>

### Horizontal bars

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="horizontal-bars",
    fill_color="#1d3557",
)
img.save("horizontal-bars.png")
```

![Horizontal bars QR code](../assets/images/horizontal-bars.png)

</div>

## Custom eyes

Choose a corner marker for its PNG recipe. The center matches the frame unless you set `eye_center`. Try a [circular center](#circular-center) with a rounded frame. These examples need no extra packages.

<div class="qr-grid qr-eyes" markdown>

[![](../assets/images/eye-rounded.png)Rounded](#rounded-eyes)

[![](../assets/images/eye-squircle.png)Squircle](#squircle-eyes)

[![](../assets/images/eye-leaf.png)Leaf](#leaf-eyes)

[![](../assets/images/eye-bevel.png)Bevel](#bevel-eyes)

</div>

### Rounded eyes

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    eye="rounded",
    fill_color="#1d3557",
)
img.save("eyes-rounded.png")
```

![QR code with rounded eyes](../assets/images/eyes-rounded.png)

</div>

### Squircle eyes

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    eye="squircle",
    fill_color="#1d3557",
)
img.save("eyes-squircle.png")
```

![QR code with squircle eyes](../assets/images/eyes-squircle.png)

</div>

### Leaf eyes

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    eye="leaf",
    fill_color="#1d3557",
)
img.save("eyes-leaf.png")
```

![QR code with leaf eyes](../assets/images/eyes-leaf.png)

</div>

### Bevel eyes

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    eye="bevel",
    fill_color="#1d3557",
)
img.save("eyes-bevel.png")
```

![QR code with bevel eyes](../assets/images/eyes-bevel.png)

</div>

### Circular center

A rounded frame keeps the corners easy for scanners to locate while pairing cleanly with a circular center — a reliable alternative to fully circular frames. You can also swap `"circle"` for `"cushion"` (a softly pillowed square) or `"extra-rounded"` (heavily rounded corners) for gentler variations.

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    eye="rounded",
    eye_center="circle",
    fill_color="#1d3557",
)
img.save("eyes-round-center.png")
```

![Circular center on a complete QR code](../assets/images/eyes-round-center.png)

</div>

### Mixed SVG eyes

Combine a leaf frame with a squircle center. SVG needs no extra dependencies.

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="svg-path-fill",
    eye="leaf",
    eye_center="squircle",
    fill_color="#1d3557",
)
img.save("eyes-mixed.svg")
```

![Leaf frames with squircle centers](../assets/images/eyes-mixed.svg)

</div>

## Color masks

Use these recipes with `"png"`, `"pil"` or any SVG factory. For [SVG output](styling.md#color-masks), set `image_factory="svg-path"` and save as `.svg`.

### Solid fill

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import SolidFillColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=SolidFillColorMask(
        front_color=(29, 53, 87),
    ),
)
img.save("solidfill-mask.png")
```

![Solid fill QR code](../assets/images/solidfill-mask.png)

</div>

### Radial gradient

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import RadialGradiantColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=RadialGradiantColorMask(
        center_color=(29, 53, 87),
        edge_color=(10, 123, 119),
    ),
)
img.save("styled-gradient.png")
```

![Radial gradient QR code](../assets/images/styled-gradient.png)

</div>

### Square gradient

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import SquareGradiantColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=SquareGradiantColorMask(
        center_color=(29, 53, 87),
        edge_color=(10, 123, 119),
    ),
)
img.save("square-gradient.png")
```

![Square gradient QR code](../assets/images/square-gradient.png)

</div>

### Horizontal gradient

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import HorizontalGradiantColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=HorizontalGradiantColorMask(
        left_color=(29, 53, 87),
        right_color=(10, 123, 119),
    ),
)
img.save("horizontal-gradient.png")
```

![Horizontal gradient QR code](../assets/images/horizontal-gradient.png)

</div>

### Vertical gradient

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import VerticalGradiantColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=VerticalGradiantColorMask(
        top_color=(29, 53, 87),
        bottom_color=(10, 123, 119),
    ),
)
img.save("vertical-gradient.png")
```

![Vertical gradient QR code](../assets/images/vertical-gradient.png)

</div>

### SVG image mask and logo

Save [the wave pattern](../assets/images/waves.svg) as `waves.svg` and the [sample logo](../assets/images/logo.png) as `logo.png`. The finished SVG embeds both images.

<div class="qr-recipe" markdown>

```python
import qrcode
from qrcode.image.styles.colormasks import ImageColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="svg-path",
    error_correction="H",
    body="rounded",
    color_mask=ImageColorMask(color_mask_path="waves.svg"),
    embedded_image_path="logo.png",
)
img.save("masked-logo.svg")
```

![Blue and teal waves across a QR code with a center logo](../assets/images/masked-logo.svg)

</div>

### Image mask

<div class="qr-recipe" markdown>

```python
import qrcode
from PIL import Image, ImageOps
from qrcode.image.styles.colormasks import ImageColorMask

# Keep even the lightest parts of the mask dark enough to scan.
mask = ImageOps.colorize(
    Image.open("logo.png").convert("L"),
    black="#153451",
    white="#00746f",
)

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    body="rounded",
    color_mask=ImageColorMask(
        color_mask_image=mask,
    ),
)
img.save("image-mask.png")
```

![Image mask QR code](../assets/images/image-mask.png)

</div>

## Logos

### Center logo

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    error_correction="H",
    body="rounded",
    fill_color="#1d3557",
    embedded_image_path="logo.png",
)
img.save("styled-logo.png")
```

![Center logo QR code](../assets/images/styled-logo.png)

</div>
