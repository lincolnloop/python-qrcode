<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "styling.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Styling & Logos

PNG, Pillow and [SVG](output-formats.md#svg) share the same `body`, `eye` and `eye_center` shapes. The standard install includes [gradients](#color-masks), [image masks](#image-masks) and [logos](#embedded-logos) for both PNG and SVG.
{ .qr-intro }

</div>

</div>

!!! warning "Test your design"
    Keep the contrast high and scan the finished code at its intended size and angle. Square eyes are the safest choice, especially when the code may be rotated. Use `error_correction="H"` for logos.

## Module shapes

Each small square in a QR code is a *module*. Set `body` to change its shape: `"square"` (default), `"gapped-square"`, `"circle"`, `"gapped-circle"`, `"rounded"`, `"soft"` (squares with slightly rounded corners), `"vertical-bars"`, or `"horizontal-bars"`.

```python
import qrcode

img = qrcode.make("https://github.com/lincolnloop/python-qrcode", body="rounded")
img.save("rounded.png")
```

Choose a preview for its full recipe.

<div class="qr-grid" markdown>

[![](../assets/images/gapped-square.png)Gapped square](gallery.md#gapped-square)

[![](../assets/images/circle.png)Circle](gallery.md#circle)

[![](../assets/images/gapped-circle.png)Gapped circle](gallery.md#gapped-circle)

[![](../assets/images/rounded.png)Rounded](gallery.md#rounded)

[![](../assets/images/vertical-bars.png)Vertical bars](gallery.md#vertical-bars)

[![](../assets/images/horizontal-bars.png)Horizontal bars](gallery.md#horizontal-bars)

</div>

For SVG, set `image_factory="svg-path"` and save as `.svg`. For PNG, the default is `"pil"` when Pillow is installed and `"png"` otherwise. Both smooth curved edges automatically. For [two-color output](output-formats.md#png), use `image_factory="png", antialias=False`. At one pixel per module the built-in PNG writer keeps the body and eyes square.

??? tip "Fine-tune gaps and corners"
    With Pillow, pass a drawer from `qrcode.image.styles.moduledrawers.pil` to `body`. For SVG, see [custom gaps](output-formats.md#custom-gaps).

    | Alias | Class | Parameters & defaults |
    | --- | --- | --- |
    | `"square"` | `SquareModuleDrawer` | *(none)* — default solid squares |
    | `"gapped-square"` | `GappedSquareModuleDrawer` | `size_ratio=0.8` |
    | `"circle"` | `CircleModuleDrawer` | *(none)* |
    | `"gapped-circle"` | `GappedCircleModuleDrawer` | `size_ratio=0.8` |
    | `"rounded"` | `RoundedModuleDrawer` | `radius_ratio=1` (`0` = sharp corners, `1` = full round) |
    | `"soft"` | `RoundedModuleDrawer` | `radius_ratio=0.5` |
    | `"vertical-bars"` | `VerticalBarsDrawer` | `horizontal_shrink=0.8` |
    | `"horizontal-bars"` | `HorizontalBarsDrawer` | `vertical_shrink=0.8` |

## Custom eyes

The three corner markers are called *eyes*. They stay square when you change `body`. Set `eye` once to style both the frame and center. Besides the shapes below, `eye="soft"` gives square eyes with slightly rounded corners, to match `body="soft"`. Use `eye_center` only when you want a different center.

<div class="qr-grid qr-eyes" markdown>

[![](../assets/images/eye-rounded.png)Rounded](gallery.md#rounded-eyes)

[![](../assets/images/eye-squircle.png)Squircle](gallery.md#squircle-eyes)

[![](../assets/images/eye-leaf.png)Leaf](gallery.md#leaf-eyes)

[![](../assets/images/eye-bevel.png)Bevel](gallery.md#bevel-eyes)

</div>

Mix the frame and center shapes or use `"square"` for either part. For example, [leaf frames with squircle centers](gallery.md#mixed-svg-eyes) use `eye="leaf"` and `eye_center="squircle"`. Leaf frames turn to point towards each outer corner.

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

![Full QR code with rounded modules, leaf frames and squircle centers](../assets/images/styled.png)

</div>

Set only `eye_center` to keep the frame square. For a square center inside a rounded frame, use `eye="rounded", eye_center="square"`.

### Center-only shapes

Use `eye_center="cushion"` (a softly pillowed square), `eye_center="extra-rounded"` (heavily rounded corners), or [`eye_center="circle"`](gallery.md#circular-center) to soften the center. Keep the default square frame or set `eye="rounded"` to soften its corners. These shapes are limited to the center because heavily rounded frames can be harder to scan at an angle.

## Alignment patterns

Codes of version 2 and up also have smaller squares, the *alignment patterns*, which help a scanner correct for tilt and curve: one near the bottom right corner, and more as the code grows. They're styled like the eyes, so they stay square when you change `body`, and `eye` and `eye_center` change them too. A leaf is turned like the top left eye, with its points towards the top left and bottom right.

Set `alignment` to style them separately, with `"square"`, `"rounded"`, `"soft"`, `"squircle"`, `"leaf"` or `"bevel"`. Use `alignment="body"` to draw them with the data modules:

```python
img = qrcode.make("https://github.com/lincolnloop/python-qrcode", body="circle", alignment="body")
```

rMQR codes don't support this yet: their alignment patterns are drawn with the `body` shape.

## Eye color

Set `eye_color` to give the eyes a color of their own: the three large corner squares, or the only one on a [Micro QR or rMQR Code](small-codes.md). It works with `fill_color` and with a [color mask](#color-masks):

```python
img = qrcode.make("https://github.com/lincolnloop/python-qrcode", fill_color="#1d3557", eye_color="#c1121f")
```

The color must be opaque: a translucent or transparent one raises `ValueError`. The light parts of the eyes keep the background color, and alignment patterns keep the color of the rest of the code. Keep the eyes about as dark as the body: scanners find a code by them, and pale ones are read less reliably.

## Color masks

Use `fill_color` and `back_color` for [plain colors](../index.md#custom-colors). For gradients, replace both with `color_mask` — combining a `color_mask` with `fill_color` or `back_color` raises `ValueError`. The gradient spans the whole QR code, including its eyes, unless they have an [`eye_color`](#eye-color).

```python
import qrcode
from qrcode.image.styles.colormasks import HorizontalGradientColorMask

img = qrcode.make(
    "Hello",
    image_factory="svg-path",
    body="rounded",
    color_mask=HorizontalGradientColorMask(
        left_color=(21, 52, 81),
        right_color=(217, 72, 43),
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

Masks in `qrcode.image.styles.colormasks` accept RGB or RGBA tuples. The image has an alpha channel only if one of the colors isn't opaque.

| Class | Parameters & defaults |
| --- | --- |
| `SolidFillColorMask` | `back_color=(255, 255, 255)`, `front_color=(0, 0, 0)` |
| `RadialGradientColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `SquareGradientColorMask` | `back_color=(255, 255, 255)`, `center_color=(0, 0, 0)`, `edge_color=(0, 0, 255)` |
| `HorizontalGradientColorMask` | `back_color=(255, 255, 255)`, `left_color=(0, 0, 0)`, `right_color=(0, 0, 255)` |
| `VerticalGradientColorMask` | `back_color=(255, 255, 255)`, `top_color=(0, 0, 0)`, `bottom_color=(0, 0, 255)` |

!!! note "Spelling"
    Before 9.0 these classes were spelled `Gradiant`, as in `RadialGradiantColorMask`. The old names still work, with a `DeprecationWarning`.

## Image masks

An image mask fills the dark modules and eyes with one picture stretched across the code. Choose a dark image so even the lightest parts contrast with the background. See the [SVG example](gallery.md#svg-image-mask-and-logo) or the [PNG recipe](gallery.md#image-mask).

Pass `ImageColorMask(color_mask_path="waves.png")` as `color_mask`. The background defaults to white. For an image in memory, use `color_mask_image` instead.

### Artwork for masks and logos

Choose a factory based on the artwork you have. Pass a file path with `color_mask_path` or `embedded_image_path`. For in-memory artwork, use `color_mask_image` or `embedded_image`.

| Factory | Artwork files | In memory |
| --- | --- | --- |
| `"png"` | PNG | Encoded PNG bytes, a binary stream or a Pillow image |
| SVG factories | PNG, JPEG or self-contained SVG | Encoded bytes, a binary stream or a Pillow image |
| [`"pil"`](#pillow-features) | Formats Pillow can open | Pillow image |

The built-in PNG reader supports grayscale, indexed, RGB and alpha images, including interlaced PNGs. It rounds 16-bit channels to 8 bits after checking transparency. Each source image can be up to 16 MiB and 1,048,576 pixels (1024 × 1024), with neither side longer than 16,384 pixels; anything larger raises `ValueError`. That goes for a Pillow image too, so resize a larger one first. For faster rendering, use artwork close to the size it will appear in the code.

The `"pil"` factory and the built-in PNG reader turn a photo the way up which its EXIF orientation says. A Pillow image is used as it is, so turn that first with `ImageOps.exif_transpose()`.

SVG embeds the original file as a data URI, so it has no limit on pixels, only the 16 MiB one. Include all resources in the artwork because the writer doesn't fetch linked files.

## Embedded logos

Save the [sample logo](../assets/images/logo.png) as `logo.png` or use your own. The logo keeps its proportions. Its longest side spans about a quarter of the QR code by default, with the logo box aligned to module boundaries.

<div class="qr-recipe" markdown>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="svg-path-fill",
    error_correction="H",
    body="rounded",
    fill_color="#1d3557",
    embedded_image_path="logo.png",
)
img.save("styled-logo.svg")
```

![Center logo QR code](../assets/images/styled-logo.svg)

</div>

| Option | Default | Description |
| --- | --- | --- |
| `embedded_image_path` | `None` | Path to an image file to center on the QR code |
| `embedded_image` | `None` | [In-memory artwork](#artwork-for-masks-and-logos). Takes precedence over the path. |
| `embedded_image_ratio` | `0.25` | Longest side of the logo as a fraction of the width of the code without its border, greater than 0 and at most 1 |
| `embedded_image_resample` | `Image.Resampling.LANCZOS` | Pillow only. The built-in PNG writer uses bilinear resizing. SVG scales the original artwork in the viewer. |

## Pillow features

Install Pillow to use JPEG artwork in PNG output, choose a logo resampling filter or write custom color masks. Select `image_factory="pil"` or let the default factory pick Pillow.

=== "pip"

    ```bash
    pip install "qrcode[pil]"
    ```

=== "uv"

    ```bash
    uv add "qrcode[pil]"
    ```
