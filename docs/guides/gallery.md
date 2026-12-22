<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "gallery.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Example Gallery

Pick a design and copy its Python recipe. Each example encodes the same URL and works without extra packages.
{ .qr-intro }

</div>

</div>

For the logo examples, save the [sample logo](../assets/images/logo.png) as `logo.png` or use your own PNG. Click any print to inspect its recipe in the Studio Loupe, or copy the Python code directly.

<div class="atelier-filter" role="tablist" aria-label="Filter gallery by category">
  <button type="button" class="atelier-filter__btn is-active" data-gallery-filter="all" aria-selected="true">All <span class="atelier-filter__count">22</span></button>
  <button type="button" class="atelier-filter__btn" data-gallery-filter="basics" aria-selected="false">Basics <span class="atelier-filter__count">2</span></button>
  <button type="button" class="atelier-filter__btn" data-gallery-filter="shapes" aria-selected="false">Shapes <span class="atelier-filter__count">6</span></button>
  <button type="button" class="atelier-filter__btn" data-gallery-filter="eyes" aria-selected="false">Custom eyes <span class="atelier-filter__count">6</span></button>
  <button type="button" class="atelier-filter__btn" data-gallery-filter="logos" aria-selected="false">Logos <span class="atelier-filter__count">1</span></button>
  <button type="button" class="atelier-filter__btn" data-gallery-filter="masks" aria-selected="false">Color masks <span class="atelier-filter__count">7</span></button>
</div>

<section class="atelier-exhibit-group" data-category="basics" markdown>

## Basics

<div class="atelier-gallery atelier-gallery--duo" markdown>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Default QR code](../assets/images/basic-qr.png)

</div>

### Default

<p class="atelier-exhibit__meta">PNG · <code>qrcode.make()</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode

img = qrcode.make("https://github.com/lincolnloop/python-qrcode")
img.save("basic-qr.png")
```

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Custom colors QR code](../assets/images/colored-qr.png)

</div>

### Custom colors

<p class="atelier-exhibit__meta">PNG · <code>fill_color</code> + <code>back_color</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    fill_color="#006d69",
    back_color="#e6f7f3",
)
img.save("colored-qr.png")
```

</details>

</article>

</div>

</section>

<section class="atelier-exhibit-group" data-category="shapes" markdown>

## Shapes

The built-in PNG writer smooths edges automatically. Set `antialias=False` for crisp, two-color output. For [SVG](output-formats.md#svg), use `"svg-path-fill"` and save as `.svg`. Keep the same `body`, `eye` and `eye_center` values.

<div class="atelier-gallery" markdown>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Gapped square QR code](../assets/images/gapped-square.png)

</div>

### Gapped square

<p class="atelier-exhibit__meta">PNG · <code>body="gapped-square"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Circle QR code](../assets/images/circle.png)

</div>

### Circle

<p class="atelier-exhibit__meta">PNG · <code>body="circle"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Gapped circle QR code](../assets/images/gapped-circle.png)

</div>

### Gapped circle

<p class="atelier-exhibit__meta">PNG · <code>body="gapped-circle"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Rounded QR code](../assets/images/rounded.png)

</div>

### Rounded

<p class="atelier-exhibit__meta">PNG · <code>body="rounded"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Vertical bars QR code](../assets/images/vertical-bars.png)

</div>

### Vertical bars

<p class="atelier-exhibit__meta">PNG · <code>body="vertical-bars"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Horizontal bars QR code](../assets/images/horizontal-bars.png)

</div>

### Horizontal bars

<p class="atelier-exhibit__meta">PNG · <code>body="horizontal-bars"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

</div>

</section>

<section class="atelier-exhibit-group" data-category="eyes" markdown>

## Custom eyes

The center matches the frame unless you set `eye_center`. Try a [circular center](#circular-center) with a rounded frame — or mix a leaf frame with a squircle center in SVG. Each corner inset shows the magnified eye geometry.

<div class="atelier-gallery" markdown>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![QR code with rounded eyes](../assets/images/eyes-rounded.png)
![Rounded eye closeup](../assets/images/eye-rounded.png){ .atelier-exhibit__inset }

</div>

### Rounded eyes

<p class="atelier-exhibit__meta">PNG · <code>eye="rounded"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![QR code with squircle eyes](../assets/images/eyes-squircle.png)
![Squircle eye closeup](../assets/images/eye-squircle.png){ .atelier-exhibit__inset }

</div>

### Squircle eyes

<p class="atelier-exhibit__meta">PNG · <code>eye="squircle"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![QR code with leaf eyes](../assets/images/eyes-leaf.png)
![Leaf eye closeup](../assets/images/eye-leaf.png){ .atelier-exhibit__inset }

</div>

### Leaf eyes

<p class="atelier-exhibit__meta">PNG · <code>eye="leaf"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![QR code with bevel eyes](../assets/images/eyes-bevel.png)
![Bevel eye closeup](../assets/images/eye-bevel.png){ .atelier-exhibit__inset }

</div>

### Bevel eyes

<p class="atelier-exhibit__meta">PNG · <code>eye="bevel"</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Circular center on a complete QR code](../assets/images/eyes-round-center.png)

</div>

### Circular center

<p class="atelier-exhibit__meta">PNG · <code>eye="rounded"</code> + <code>eye_center="circle"</code></p>

<p class="atelier-exhibit__note">Swap <code>"circle"</code> for <code>"cushion"</code> or <code>"extra-rounded"</code> for gentler variations.</p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Leaf frames with squircle centers](../assets/images/eyes-mixed.svg)

</div>

### Mixed SVG eyes

<p class="atelier-exhibit__meta">SVG · <code>eye="leaf"</code> + <code>eye_center="squircle"</code></p>

<p class="atelier-exhibit__note">Vector output with mixed frame and center shapes — no extra dependencies.</p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

</div>

</section>

<section class="atelier-exhibit-group" data-category="logos" markdown>

## Logos

<div class="atelier-gallery atelier-gallery--spotlights" markdown>

<article class="atelier-exhibit atelier-exhibit--spotlight" markdown>

<div class="atelier-exhibit__stage" markdown>

![Center logo QR code](../assets/images/styled-logo.png)

</div>

<div class="atelier-exhibit__info" markdown>

### Center logo

<p class="atelier-exhibit__meta">PNG · <code>error_correction="H"</code> + <code>embedded_image_path</code></p>

Save the [sample logo](../assets/images/logo.png) as `logo.png` or use your own PNG. High error correction keeps the code scannable with a centered mark.

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>View recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy Python</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    error_correction="H",
    body="rounded",
    fill_color="#1d3557",
    embedded_image_path="logo.png",
)
img.save("styled-logo.png")
```

</details>

</div>

</article>

</div>

</section>

<section class="atelier-exhibit-group" data-category="masks" markdown>

## Color masks

Use these recipes with `"png"`, `"pil"` or any SVG factory. For [SVG output](styling.md#color-masks), set `image_factory="svg-path"` and save as `.svg`.

<div class="atelier-gallery" markdown>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Solid fill QR code](../assets/images/solidfill-mask.png)

</div>

### Solid fill

<p class="atelier-exhibit__meta">PNG · <code>SolidFillColorMask</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Radial gradient QR code](../assets/images/styled-gradient.png)

</div>

### Radial gradient

<p class="atelier-exhibit__meta">PNG · <code>RadialGradientColorMask</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode
from qrcode.image.styles.colormasks import RadialGradientColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=RadialGradientColorMask(
        center_color=(21, 52, 81),
        edge_color=(217, 72, 43),
    ),
)
img.save("styled-gradient.png")
```

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Square gradient QR code](../assets/images/square-gradient.png)

</div>

### Square gradient

<p class="atelier-exhibit__meta">PNG · <code>SquareGradientColorMask</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode
from qrcode.image.styles.colormasks import SquareGradientColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=SquareGradientColorMask(
        center_color=(21, 52, 81),
        edge_color=(217, 72, 43),
    ),
)
img.save("square-gradient.png")
```

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Horizontal gradient QR code](../assets/images/horizontal-gradient.png)

</div>

### Horizontal gradient

<p class="atelier-exhibit__meta">PNG · <code>HorizontalGradientColorMask</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode
from qrcode.image.styles.colormasks import HorizontalGradientColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=HorizontalGradientColorMask(
        left_color=(21, 52, 81),
        right_color=(217, 72, 43),
    ),
)
img.save("horizontal-gradient.png")
```

</details>

</article>

<article class="atelier-exhibit" markdown>

<div class="atelier-exhibit__stage" markdown>

![Vertical gradient QR code](../assets/images/vertical-gradient.png)

</div>

### Vertical gradient

<p class="atelier-exhibit__meta">PNG · <code>VerticalGradientColorMask</code></p>

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>Recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode
from qrcode.image.styles.colormasks import VerticalGradientColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=VerticalGradientColorMask(
        top_color=(21, 52, 81),
        bottom_color=(217, 72, 43),
    ),
)
img.save("vertical-gradient.png")
```

</details>

</article>

</div>

<div class="atelier-gallery atelier-gallery--spotlights" markdown>

<article class="atelier-exhibit atelier-exhibit--spotlight" markdown>

<div class="atelier-exhibit__stage" markdown>

![Blue and teal waves across a QR code with a center logo](../assets/images/masked-logo.svg)

</div>

<div class="atelier-exhibit__info" markdown>

### SVG image mask and logo

<p class="atelier-exhibit__meta">SVG · <code>ImageColorMask</code> + <code>embedded_image_path</code></p>

Save [the wave pattern](../assets/images/waves.svg) as `waves.svg` and the [sample logo](../assets/images/logo.png) as `logo.png`. The finished SVG embeds both images.

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>View recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy Python</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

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

</details>

</div>

</article>

<article class="atelier-exhibit atelier-exhibit--spotlight" markdown>

<div class="atelier-exhibit__stage" markdown>

![Blue and teal waves across rounded QR modules](../assets/images/image-mask.png)

</div>

<div class="atelier-exhibit__info" markdown>

### Image mask

<p class="atelier-exhibit__meta">PNG · <code>ImageColorMask</code></p>

Save the [PNG wave pattern](../assets/images/waves.png) as `waves.png`. Choose a dark image so the lightest parts still contrast with the background.

<div class="atelier-exhibit__actions">
  <button type="button" class="atelier-exhibit__btn atelier-exhibit__btn--primary" data-exhibit-inspect>View recipe</button>
  <button type="button" class="atelier-exhibit__btn" data-exhibit-copy>Copy Python</button>
</div>

<details class="atelier-exhibit__code" markdown>
<summary>Python recipe</summary>

```python
import qrcode
from qrcode.image.styles.colormasks import ImageColorMask

img = qrcode.make(
    "https://github.com/lincolnloop/python-qrcode",
    image_factory="png",
    body="rounded",
    color_mask=ImageColorMask(color_mask_path="waves.png"),
)
img.save("image-mask.png")
```

</details>

</div>

</article>

</div>

</section>
