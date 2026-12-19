# Styling & Logos

Style the body and [eyes](#custom-eyes) of PNG and SVG codes with the standard install. Add Pillow for antialiasing, gradients and logos.

=== "pip"

    ```bash
    pip install "qrcode[pil]"
    ```

=== "uv"

    ```bash
    uv add "qrcode[pil]"
    ```

!!! warning "Test your design"
    Keep the contrast high and scan the finished code at its intended size. Use `error_correction="H"` for logos.

## Module shapes

Each small square in a QR code is a *module*. Choose a shape below to see its recipe.

<div class="qr-grid" markdown>

[![](../assets/images/gapped-square.png)Gapped square](gallery.md#gapped-square)

[![](../assets/images/circle.png)Circle](gallery.md#circle)

[![](../assets/images/gapped-circle.png)Gapped circle](gallery.md#gapped-circle)

[![](../assets/images/rounded.png)Rounded](gallery.md#rounded)

[![](../assets/images/vertical-bars.png)Vertical bars](gallery.md#vertical-bars)

[![](../assets/images/horizontal-bars.png)Horizontal bars](gallery.md#horizontal-bars)

</div>

Set `body` to any of the seven names below. The default is `"square"`. Use `image_factory="png"` for 1-bit PNG, `"styled-pil"` for antialiased Pillow output, or any [SVG factory](#svg-shapes). Without an explicit factory, `body` selects styled Pillow when installed and PNG otherwise.

Small modules leave less space for gaps and curves. At one pixel per module, the built-in PNG writer keeps the original squares.

For finer control with Pillow, pass a drawer instance from `qrcode.image.styles.moduledrawers.pil` to `body`.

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

Use `image_factory="png"` for crisp, two-colour eyes without dependencies. At one pixel per module the eyes stay square. For antialiased edges, install Pillow and select `"styled-pil"`. All SVG factories support the same shapes.

Set only `eye_center` to keep the frame square. For a square centre inside a rounded frame, use `eye="rounded", eye_center="square"`.

### Centre-only shapes

Use `eye_center="cushion"`, `eye_center="extra-rounded"` or [`eye_center="circle"`](gallery.md#circular-centre) to soften the centre. Keep the default square frame or set `eye="rounded"` to soften its corners. These shapes are limited to the centre because heavily rounded frames can be harder to scan at an angle.

## Color masks

Use `fill_color` and `back_color` for [plain colors](../index.md#custom-colors). For gradients or image fills, replace both with `color_mask`.

<div class="qr-grid" markdown>

[![](../assets/images/solidfill-mask.png)Solid fill](gallery.md#solid-fill)

[![](../assets/images/styled-gradient.png)Radial gradient](gallery.md#radial-gradient)

[![](../assets/images/square-gradient.png)Square gradient](gallery.md#square-gradient)

[![](../assets/images/horizontal-gradient.png)Horizontal gradient](gallery.md#horizontal-gradient)

[![](../assets/images/vertical-gradient.png)Vertical gradient](gallery.md#vertical-gradient)

[![](../assets/images/image-mask.png)Image mask](gallery.md#image-mask)

</div>

Masks in `qrcode.image.styles.colormasks` accept RGB or RGBA tuples. An RGBA background enables transparency.

| Class | Parameters & defaults |
| --- | --- |
| `SolidFillColorMask` | `back_color=(255, 255, 255)`, `front_color=(0, 0, 0)` |
| `RadialGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `SquareGradiantColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `HorizontalGradiantColorMask` | `back_color=(255, 255, 255)`, `left_color=(0, 0, 0)`, `right_color=(0, 0, 255)` |
| `VerticalGradiantColorMask` | `back_color=(255, 255, 255)`, `top_color=(0, 0, 0)`, `bottom_color=(0, 0, 255)` |
| `ImageColorMask` | `back_color=(255, 255, 255)`, `color_mask_path=None`, `color_mask_image=None` |

!!! note "Spelling"
    Gradient classes keep the original `Gradiant` spelling for compatibility.

## Embedded logos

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

## SVG shapes

All SVG factories, including `"svg-fragment"`, accept the same seven body shapes. Choose a preview for the recipe.

<div class="qr-grid" markdown>

[![](../assets/images/svg-gapped-square.svg)Gapped square](gallery.md#svg-gapped-square)

[![](../assets/images/svg-circle.svg)Circle](gallery.md#svg-circle)

[![](../assets/images/svg-gapped-circle.svg)Gapped circle](gallery.md#svg-gapped-circle)

[![](../assets/images/svg-rounded.svg)Rounded](gallery.md#svg-rounded)

[![](../assets/images/svg-horizontal-bars.svg)Horizontal bars](gallery.md#svg-horizontal-bars)

[![](../assets/images/svg-vertical-bars.svg)Vertical bars](gallery.md#svg-vertical-bars)

</div>

```python
import qrcode

img = qrcode.make(
    "python-qrcode",
    image_factory="svg-path",
    body="gapped-circle",
)
img.save("dots.svg")
```

For custom gaps, pass a drawer from `qrcode.image.styles.moduledrawers.svg` to `body`, for example `SvgPathCircleDrawer(size_ratio=Decimal("0.8"))`.

| Factory family | Drawer classes (`size_ratio: Decimal = Decimal(1)`) |
| --- | --- |
| `SvgImage` / `SvgFillImage` / `SvgFragmentImage` | `SvgSquareDrawer`, `SvgCircleDrawer` |
| `SvgPathImage` / `SvgPathFillImage` | `SvgPathSquareDrawer`, `SvgPathCircleDrawer` |

!!! note "Path merging"
    `SvgPathImage` merges adjacent modules into compact outlines only when both `body` and `eye` use the default `SvgPathSquareDrawer(size_ratio=1)`. Bar styles use a single path per connected run.
