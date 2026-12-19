# Styling & Logos

PNG, Pillow and [SVG](output-formats.md#svg) share the same `body`, `eye` and `eye_center` shapes. PNG and SVG include [gradients](#color-masks) with the standard install. Add [Pillow](#pillow-features) for image fills and logos.

!!! warning "Test your design"
    Keep the contrast high and scan the finished code at its intended size and angle. Square eyes are the safest choice, especially when the code may be rotated. Use `error_correction="H"` for logos.

## Module shapes

Each small square in a QR code is a *module*. Set `body` to change its shape. The default is `"square"`. Choose a preview for the recipe.

<div class="qr-grid" markdown>

[![](../assets/images/gapped-square.png)Gapped square](gallery.md#gapped-square)

[![](../assets/images/circle.png)Circle](gallery.md#circle)

[![](../assets/images/gapped-circle.png)Gapped circle](gallery.md#gapped-circle)

[![](../assets/images/rounded.png)Rounded](gallery.md#rounded)

[![](../assets/images/vertical-bars.png)Vertical bars](gallery.md#vertical-bars)

[![](../assets/images/horizontal-bars.png)Horizontal bars](gallery.md#horizontal-bars)

</div>

For SVG, set `image_factory="svg-path"` and save as `.svg`. For PNG, the default is `"pil"` when Pillow is installed and `"png"` otherwise. Both smooth curved edges automatically. For [two-colour output](output-formats.md#png), use `image_factory="png", antialias=False`. At one pixel per module the built-in PNG writer keeps the body and eyes square.

??? tip "Fine-tune gaps and corners"
    With Pillow, pass a drawer from `qrcode.image.styles.moduledrawers.pil` to `body`. For SVG, see [custom gaps](output-formats.md#custom-gaps).

    | Alias | Class | Parameters & defaults |
    | --- | --- | --- |
    | `"square"` | `SquareModuleDrawer` | *(none)* — default solid squares |
    | `"gapped-square"` | `GappedSquareModuleDrawer` | `size_ratio=0.8` |
    | `"circle"` | `CircleModuleDrawer` | *(none)* |
    | `"gapped-circle"` | `GappedCircleModuleDrawer` | `size_ratio=0.8` |
    | `"rounded"` | `RoundedModuleDrawer` | `radius_ratio=1` (`0` = sharp corners, `1` = full round) |
    | `"vertical-bars"` | `VerticalBarsDrawer` | `horizontal_shrink=0.8` |
    | `"horizontal-bars"` | `HorizontalBarsDrawer` | `vertical_shrink=0.8` |

## Custom eyes

The three corner markers are called *eyes*. They stay square when you change `body`. Set `eye` once to style both the frame and centre. Use `eye_center` only when you want a different centre.

<div class="qr-grid qr-eyes" markdown>

[![](../assets/images/eye-rounded.png)Rounded](gallery.md#rounded-eyes)

[![](../assets/images/eye-squircle.png)Squircle](gallery.md#squircle-eyes)

[![](../assets/images/eye-leaf.png)Leaf](gallery.md#leaf-eyes)

[![](../assets/images/eye-bevel.png)Bevel](gallery.md#bevel-eyes)

</div>

Mix the frame and centre shapes or use `"square"` for either part. For example, [leaf frames with squircle centres](gallery.md#mixed-svg-eyes) use `eye="leaf"` and `eye_center="squircle"`. Leaf frames turn to point towards each outer corner.

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    body="rounded",
    eye="leaf",
    eye_center="squircle",
)
img.save("styled.png")
```

![Full QR code with rounded modules, leaf frames and squircle centres](../assets/images/styled.png)

</div>

Set only `eye_center` to keep the frame square. For a square centre inside a rounded frame, use `eye="rounded", eye_center="square"`.

### Centre-only shapes

Use `eye_center="cushion"`, `eye_center="extra-rounded"` or [`eye_center="circle"`](gallery.md#circular-centre) to soften the centre. Keep the default square frame or set `eye="rounded"` to soften its corners. These shapes are limited to the centre because heavily rounded frames can be harder to scan at an angle.

## Color masks

Use `fill_color` and `back_color` for [plain colors](../index.md#custom-colors). For gradients, replace both with `color_mask`. The gradient spans the whole QR code, including its eyes.

```python
import qrcode
from qrcode.image.styles.colormasks import HorizontalGradiantColorMask

img = qrcode.make(
    "Hello",
    image_factory="svg-path",
    body="rounded",
    color_mask=HorizontalGradiantColorMask(
        left_color=(29, 53, 87),
        right_color=(10, 123, 119),
    ),
)
img.save("gradient.svg")
```

For PNG, change `image_factory` to `"png"` and save as `gradient.png`. Choose a preview for its recipe.

<div class="qr-grid" markdown>

[![](../assets/images/solidfill-mask.png)Solid fill](gallery.md#solid-fill)

[![](../assets/images/styled-gradient.png)Radial gradient](gallery.md#radial-gradient)

[![](../assets/images/square-gradient.png)Square gradient](gallery.md#square-gradient)

[![](../assets/images/horizontal-gradient.png)Horizontal gradient](gallery.md#horizontal-gradient)

[![](../assets/images/vertical-gradient.png)Vertical gradient](gallery.md#vertical-gradient)

</div>

Masks in `qrcode.image.styles.colormasks` accept RGB or RGBA tuples. An RGBA background enables transparency.

| Class | Parameters & defaults |
| --- | --- |
| `SolidFillColorMask` | `back_color=(255, 255, 255)`, `front_color=(0, 0, 0)` |
| `RadialGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `SquareGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `HorizontalGradiantColorMask` | `back_color=(255, 255, 255)`, `left_color=(0, 0, 0)`, `right_color=(0, 0, 255)` |
| `VerticalGradiantColorMask` | `back_color=(255, 255, 255)`, `top_color=(0, 0, 0)`, `bottom_color=(0, 0, 255)` |

!!! note "Spelling"
    Gradient classes keep the original `Gradiant` spelling for compatibility.

## Pillow features

Install Pillow to fill modules with an image or embed a logo.

=== "pip"

    ```bash
    pip install "qrcode[pil]"
    ```

=== "uv"

    ```bash
    uv add "qrcode[pil]"
    ```

### Image masks

For an [image fill](gallery.md#image-mask), pass `ImageColorMask` as `color_mask`. Supply `color_mask_path` or a Pillow image as `color_mask_image`. The background defaults to white.

### Embedded logos

Save the [sample logo](../assets/images/logo.png) as `logo.png` or use your own. The logo keeps its proportions and spans a quarter of the QR code by default.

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

| Option | Default | Description |
| --- | --- | --- |
| `embedded_image_path` | `None` | Path to an image file to center on the QR code |
| `embedded_image` | `None` | Pillow `Image` instance (takes precedence over path) |
| `embedded_image_ratio` | `0.25` | Longest side of the logo as a fraction (`0`–`1`) of QR width |
| `embedded_image_resample` | `Image.Resampling.LANCZOS` | Pillow resampling filter used when resizing the logo |
