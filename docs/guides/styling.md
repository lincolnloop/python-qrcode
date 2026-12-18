# Styling & Logos

Use `StyledPilImage` (requires `qrcode[pil]`) for custom module shapes, eye styles, color gradients, and center logos. SVG factories also support custom module drawers.

!!! warning "Test scannability"
    Stylized QR codes are not guaranteed to work with every scanner. Keep contrast high and use `ERROR_CORRECT_H` whenever embedding a logo.

<div class="qr-row" markdown>
<figure markdown>
![Rounded modules with square eyes](../assets/images/styled-eye-drawer.png)
<figcaption>Custom <code>module_drawer</code> + <code>eye_drawer</code></figcaption>
</figure>
<figure markdown>
![Rounded modules with radial gradient](../assets/images/styled-gradient.png)
<figcaption><code>RadialGradiantColorMask</code></figcaption>
</figure>
<figure markdown>
![QR code with embedded center logo](../assets/images/styled-logo.png)
<figcaption>Embedded center logo</figcaption>
</figure>
</div>

---

## PIL module drawers

Pass `module_drawer=` to `make_image(image_factory=StyledPilImage, ...)`:

```python
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
qr.add_data("https://github.com/lincolnloop/python-qrcode")

img = qr.make_image(
    image_factory=StyledPilImage,
    module_drawer=RoundedModuleDrawer(),
)
img.save("rounded.png")
```

![All seven PIL module drawers](../assets/images/module-drawers.png){ .qr-gallery }

All drawers live in `qrcode.image.styles.moduledrawers.pil`:

| Class | Parameters & defaults |
| --- | --- |
| `SquareModuleDrawer` | *(none)* — default solid squares |
| `GappedSquareModuleDrawer` | `size_ratio=0.8` |
| `CircleModuleDrawer` | *(none)* |
| `GappedCircleModuleDrawer` | `size_ratio=0.9` |
| `RoundedModuleDrawer` | `radius_ratio=1` (`0` = sharp corners, `1` = full round) |
| `VerticalBarsDrawer` | `horizontal_shrink=0.8` |
| `HorizontalBarsDrawer` | `vertical_shrink=0.8` |

### Styling the corner eyes separately

Pass `eye_drawer=` to keep the three finder patterns crisp while styling data modules:

```python
from qrcode.image.styles.moduledrawers.pil import (
    RoundedModuleDrawer,
    SquareModuleDrawer,
)

img = qr.make_image(
    image_factory=StyledPilImage,
    module_drawer=RoundedModuleDrawer(),
    eye_drawer=SquareModuleDrawer(),
    fill_color="#1d3557",
    back_color="white",
)
```

---

## Color masks

For plain two-color styling, pass `fill_color` and `back_color` directly to `StyledPilImage`. For gradients or image fills, pass `color_mask=` instead (don't combine both):

```python
from qrcode.image.styles.colormasks import RadialGradiantColorMask

img = qr.make_image(
    image_factory=StyledPilImage,
    module_drawer=RoundedModuleDrawer(),
    color_mask=RadialGradiantColorMask(
        back_color=(255, 255, 255),
        center_color=(29, 53, 87),
        edge_color=(69, 123, 157),
    ),
)
```

![All six color masks](../assets/images/color-masks.png){ .qr-gallery }

All masks live in `qrcode.image.styles.colormasks` and take RGB or RGBA tuples (an RGBA `back_color` enables transparency):

| Class | Parameters & defaults |
| --- | --- |
| `SolidFillColorMask` | `back_color=(255, 255, 255)`, `front_color=(0, 0, 0)` |
| `RadialGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `SquareGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `HorizontalGradiantColorMask` | `back_color=(255, 255, 255)`, `left_color=(0, 0, 0)`, `right_color=(0, 0, 255)` |
| `VerticalGradiantColorMask` | `back_color=(255, 255, 255)`, `top_color=(0, 0, 0)`, `bottom_color=(0, 0, 255)` |
| `ImageColorMask` | `back_color=(255, 255, 255)`, `color_mask_path=None`, `color_mask_image=None` |

!!! note "Spelling"
    The gradient classes keep their original `Gradiant` spelling for backwards compatibility.

---

## Embedded logos

Center a logo using `embedded_image_path` (file path) or `embedded_image` (an open Pillow `Image`). Rectangular images keep their aspect ratio, with the longest side sized by `embedded_image_ratio` (default `0.25`):

```python
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
qr.add_data("https://github.com/lincolnloop/python-qrcode")

img = qr.make_image(
    image_factory=StyledPilImage,
    module_drawer=RoundedModuleDrawer(),
    embedded_image_path="logo.png",
    embedded_image_ratio=0.25,
)
img.save("with-logo.png")
```

| Option | Default | Description |
| --- | --- | --- |
| `embedded_image_path` | `None` | Path to an image file to center on the QR code |
| `embedded_image` | `None` | Pillow `Image` instance (takes precedence over path) |
| `embedded_image_ratio` | `0.25` | Longest side of the logo as a fraction (`0`–`1`) of QR width |
| `embedded_image_resample` | `Image.Resampling.LANCZOS` | Pillow resampling filter used when resizing the logo |

---

## SVG module drawers

SVG factories accept `module_drawer=` and `eye_drawer=` as either drawer instances from `qrcode.image.styles.moduledrawers.svg` or built-in string aliases (`"circle"`, `"gapped-circle"`, `"gapped-square"`):

```python
from decimal import Decimal
import qrcode
from qrcode.image.svg import SvgPathImage
from qrcode.image.styles.moduledrawers.svg import SvgPathCircleDrawer

qr = qrcode.QRCode(image_factory=SvgPathImage)
qr.add_data("python-qrcode")

# Drawer instance with custom gap
img = qr.make_image(module_drawer=SvgPathCircleDrawer(size_ratio=Decimal("0.8")))

# Or use a built-in alias
img = qr.make_image(module_drawer="gapped-circle")
```

<div class="qr-row" markdown>
<figure markdown>
![SVG square drawer](../assets/images/svg-square.svg)
<figcaption><code>SvgPathSquareDrawer()</code></figcaption>
</figure>
<figure markdown>
![SVG gapped square drawer](../assets/images/svg-gapped-square.svg)
<figcaption><code>"gapped-square"</code></figcaption>
</figure>
<figure markdown>
![SVG circle drawer](../assets/images/svg-circle.svg)
<figcaption><code>"circle"</code></figcaption>
</figure>
<figure markdown>
![SVG gapped circle drawer](../assets/images/svg-gapped-circle.svg)
<figcaption><code>"gapped-circle"</code></figcaption>
</figure>
</div>

| Factory family | Drawer classes (`size_ratio: Decimal = Decimal(1)`) |
| --- | --- |
| `SvgImage` / `SvgFillImage` / `SvgFragmentImage` | `SvgSquareDrawer`, `SvgCircleDrawer` |
| `SvgPathImage` / `SvgPathFillImage` | `SvgPathSquareDrawer`, `SvgPathCircleDrawer` |

!!! note "Path merging"
    `SvgPathImage` merges adjacent modules into compact outlines only when both `module_drawer` and `eye_drawer` use the default `SvgPathSquareDrawer(size_ratio=1)`. Custom drawers emit one subpath per module.
