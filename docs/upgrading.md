<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "upgrading.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Migration Guide

</div>

</div>

## Upgrading to 9.0

Use Python 3.11+ and Pillow 13.0.0+ for `qrcode[pil]` or `qrcode[all]`. Wheels no longer include tests. Source distributions still do.

| Before | After |
| --- | --- |
| `image_factory="styled-pil"` | `image_factory="pil"` |
| `qrcode.image.styledpil.StyledPilImage` | `qrcode.image.pil.PilImage` |
| `module_drawer=drawer` | `body=drawer` |
| `eye_drawer=drawer` | `eye=drawer` |
| `img.save(stream, kind="PNG")` | `img.save(stream, format="PNG")` |
| `qrcode.make(None)` | `qrcode.make("None")` to encode the literal text |
| `error_correction="0"` | `error_correction="M"` |
| `embeded_image_path="logo.png"` | `embedded_image_path="logo.png"` |
| `qr --factory=pymaging` | `qr --factory=png` |
| `qr --factory-drawer=circle` | `qr --body=circle` |
| `qr --ascii` | `qr --text` |
| `qr --optimize=0` | `qr --no-optimize` |
| `except KeyError` for unknown drawers | `except ValueError` |
| `RadialGradiantColorMask` (and `Square`, `Horizontal`, `Vertical`) | `RadialGradientColorMask` (and so on) |
| `img.to_string()` (SVG) | `str(img)` or `img.to_bytes()` |

`PilImage` now handles plain and styled images. The deprecated `StyledPilImage` class and `"styled-pil"` shortcut still work and retain RGB output for plain codes. With `"pil"`, plain black and white codes use 1-bit output. Call `img.convert("RGB")` if you need RGB pixels.

An opaque RGBA background, such as `(255, 255, 255, 255)` in a color mask, now gives an `RGB` image rather than `RGBA`, which can be saved as a JPEG. Call `img.convert("RGBA")` before you make parts of it transparent. A custom mask which returns translucent colors from `get_fg_pixel()` needs a background which isn't opaque to keep them, as the alpha is otherwise ignored.

Accessing `.height` on `PilImage` or `StyledPilImage` now emits a `UserWarning` because `.height` returns pixels from Pillow while `.width` returns QR modules. Use `img.pixel_size`, `img.size`, or `img.get_image().height` instead.

The old styling keywords still work with a deprecation warning. Use `eye` for the entire marker and `eye_center` only for a different center. [See the eye gallery](guides/gallery.md#custom-eyes). Note that on Pillow and SVG factories, the deprecated string form `eye_drawer="rounded"` (and other drawer aliases) keeps per-module styling inside the finder pattern, whereas `eye="rounded"` draws a single whole-eye shape; pass a drawer instance (e.g. `eye=RoundedModuleDrawer()`) if you explicitly want per-module eye styling.

Circular frames and dotted eyes are unsupported, including through `eye_drawer` or a circle drawer instance. Remove the eye option for a square frame, or use [`eye_center="circle"`](guides/gallery.md#circular-center) for a round center. `body="circle"` still draws dots in the data area.

[Alignment patterns](guides/styling.md#alignment-patterns) are now drawn like the eyes, so a code with a styled body keeps them as solid squares. Pass `alignment="body"` for the 8.x look.

All [body shapes](guides/styling.md#module-shapes) work on PNG, Pillow and SVG. Pillow now centers gapped circles and uses the same default diameter as SVG (80% of a module, previously 90%). For the previous diameter, pass `GappedCircleModuleDrawer(size_ratio=0.9)`.

Logos are sized from the width of the code, no longer counting the border, so they come out a little smaller and a wider border doesn't make them larger. For a size close to before, pass a larger `embedded_image_ratio`: `0.35` rather than the default `0.25` for a version 1 code with the default border, and less of an increase for larger codes.

## Breaking changes

### `save()` format inference and `format=` argument

- `save()` now infers the format from the filename suffix when `format` is not given. With Pillow, `img.save("code.jpg")` writes a JPEG instead of a PNG named `code.jpg` (a path with no suffix, or an unrecognized suffix, still defaults to PNG).
- Saving to a suffix naming a format the factory cannot write raises `ValueError` instead of silently writing another format under that name — for example, `"code.pdf"` or `"code.txt"` on `PngImage` or SVG factories, `"code.svg"` or `"code.txt"` on `PilImage`, or `"code.png"` on `TextImage`. Pass `format=` explicitly to override the suffix.
- `PngImage.save()` now validates `format` (raising `ValueError` for unsupported formats) and accepts any `os.PathLike`.
- The `kind=` parameter of `save()`, `to_bytes()`, and `to_data_uri()` is deprecated in favor of `format=` (which also works as the second positional argument). Passing both `kind=` and `format=` with different values raises `ValueError`.

### Built-in PNG writer replaces `pypng`

`PngImage` (still importable as `PyPNGImage`) now writes PNGs using only the standard library (`zlib` and `struct`).

- The `png` extra is kept for compatibility but installs nothing.
- `PngImage` now respects `fill_color` and `back_color` (previously ignored), and adds a `compress_level` option (`0`–`9`, default `6`).
- `img.get_image()` returns `None` instead of a `png.Writer`.
- Removed the `pymaging` CLI factory alias and `PymagingImage` class — use `png` / `PngImage`.

### `qrcode.make()` requires `data` and forwards image options

Pass a value other than `None` as `data`. You can now pass `QRCode` parameters, `optimize` (default `True`) and image options directly to `qrcode.make()`.

### Error correction

Use `"L"`, `"M"`, `"Q"` or `"H"` (case-insensitive) or an `ERROR_CORRECT_*` integer constant. Booleans, floats and numeric strings now raise an error.

### `StyledPilImage` and SVG factories now apply `fill_color` and `back_color`

Code that previously passed `fill_color` or `back_color` to `StyledPilImage` or any SVG factory (where they were previously ignored or added as XML attributes) will now render in those colors. Passing either alongside a non-`None` `color_mask` raises `ValueError` on PNG, SVG and Pillow.

### Unknown factory strings and drawer aliases raise `ValueError`

Passing a built-in factory name (like `"svg-path"`, `"png"`, `"pil"`) to `image_factory=` is now supported; an unrecognized string raises `ValueError` (non-class, non-string values still raise `TypeError`). Unknown `body` / `eye` aliases now raise `ValueError` instead of `KeyError`.

### SVG sizing, coordinates, and XML name validation

SVGs no longer emit fixed `width` and `height` attributes on `<svg>`, leaving `viewBox` so browsers scale them responsively. Coordinates inside SVGs are now plain numbers (10× the old millimeter values), and `units()` returns `"10"` instead of `"1mm"`.

SVG factories now also raise `ValueError` if a `tag`, root attribute keyword name, or `attrib` key is not a valid XML name.

SVGs are always made with the standard library's `xml.etree`, even if `lxml` is installed. If you add elements to `img.get_image()`, make them with `xml.etree.ElementTree` rather than `lxml`.

To keep a fixed size:

```python
# Explicit size
img = qr.make_image(width="29mm", height="29mm")

# Exact 8.3 sizing regardless of data length
img = qr.make_image()
size = f"{img.pixel_size / 10}mm"
img.get_image().set("width", size)
img.get_image().set("height", size)
```

### Strict `make_image()` keyword arguments

`make_image()` now raises `TypeError` for unrecognized keyword arguments on built-in factories (previously ignored or failing later on `save()`).

- Check for typos and confirm that the [selected factory](reference/api.md#built-in-factories) supports each option.
- SVG factories still forward unknown string kwargs without underscores to root `<svg>` attributes.
- Custom subclasses are not checked unless they declare `accepted_options`.

### CLI changes

- `qr --factory-drawer` (now `--body`) combined with `--output` now exits with an error when the selected factory has no drawer aliases (matching its behavior without `--output`).
- Data piped into `qr` loses one trailing newline, so `echo "$url" | qr` no longer encodes the newline. Give the data as an argument to keep one.
- `qr hello world` is an error: quote data with spaces. With no data and stdin a terminal, `qr` exits with an error rather than waiting.
- `qr` won't write PNG or other binary image data to a terminal: use `--output` or redirect stdout.
- `qr --text` (or `--ascii`) with a `--factory` other than `text` is an error, where `--text` was ignored.
- `--box-size`, `--border` and `--mask-pattern` are checked by the script, and the errors name the options, so scripts which match the old error messages need updating.
- `qr --ascii --output` now writes UTF-8 with LF line endings on all platforms (previously CRLF on Windows).

### Removed deprecations and unused symbols

| Removed in 9.0 | Replacement |
| --- | --- |
| `from qrcode.image.styles.moduledrawers import SquareModuleDrawer` | `from qrcode.image.styles.moduledrawers.pil import SquareModuleDrawer` |
| `embeded_image`, `embeded_image_path`, `embeded_image_ratio`, `embeded_image_resample` | `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `embedded_image_resample` |
| `PymagingImage` / `qr --factory=pymaging` | `PngImage` / `qr --factory=png` |
| `qrcode.LUT` module | *(internal; error-correction polynomials are computed and cached on demand)* |
| `qrcode.compat.etree` | `xml.etree.ElementTree` |
| `qrcode.constants.PIL_AVAILABLE` | `importlib.util.find_spec("PIL") is not None` |
| `BitBuffer.get()` | *(internal unused helper)* |
| `BaseImage.check_kind(transform=...)` | *(unused parameter)* |

### Largest raster image

`PngImage` and `PilImage` raise `ValueError` for an image of more than `max_pixels` pixels: 89,478,485 by default, about 9,459 pixels square. Set `max_pixels` on a subclass for [a larger image](guides/output-formats.md#image-dimensions), or use SVG. `embedded_image_ratio` must be more than 0 and at most 1.

Text output (`TextImage`, `get_ascii()`, `print_ascii()`) and `get_matrix()` raise `ValueError` for more than a million modules, border included: a border of more than 411 around the largest code.

### `BaseImage` is now an abstract base class

Custom factories must implement `new_image()` and `save()`; omitting either now raises `TypeError` on instantiation. `drawrect()` is no longer abstract for factories that draw another way (`needs_context = True` or `needs_drawrect = False`).

### Optimal data segmentation (`optimize`)

Data is now split optimally across numeric, alphanumeric, and byte segments for the target version, and `optimize` defaults to `True`. Many QR codes are smaller and some have different module patterns for the same version. Pass `optimize=0` (or `False`) or explicit `QRData` chunks to preserve single-chunk encoding.

See the [full release history](https://github.com/lincolnloop/python-qrcode/blob/main/CHANGES.md).
