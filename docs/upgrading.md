# Upgrading to 9.0

Summary of breaking changes and deprecations introduced in `qrcode` 9.0. For the full release history, see [CHANGES.md on GitHub](https://github.com/lincolnloop/python-qrcode/blob/main/CHANGES.md).

## Environment requirements

- **Python 3.11+** is now required (Python 3.10 dropped).
- **`qrcode[pil]` / `qrcode[all]`** now require **Pillow >= 13.0.0**.
- **Tests** are no longer installed in wheels (they remain in source distributions).

---

## Breaking changes

### Pure Python PNG replaces `pypng`

`PurePngImage` (still importable as `PyPNGImage`) now writes PNGs using only the standard library (`zlib` and `struct`).

- The `png` extra is kept for compatibility but installs nothing.
- `PurePngImage` now respects `fill_color` and `back_color` (previously ignored), and adds a `compress_level` option (`0`–`9`, default `6`).
- `img.get_image()` returns `None` instead of a `png.Writer`.
- Removed the `pymaging` CLI factory alias and `PymagingImage` class — use `png` / `PurePngImage`.

### `qrcode.make()` requires `data` and forwards image options

`qrcode.make()` now requires `data` (and rejects `None` instead of encoding `"None"`), accepts `QRCode` parameters explicitly (plus `optimize=True`), and forwards remaining keyword arguments (such as `fill_color`, `back_color`, `width`, `module_drawer`, or `embedded_image_path`) directly to `make_image()`.

### Strict `error_correction` validation and string levels

`error_correction` now accepts case-insensitive `"L"`, `"M"`, `"Q"`, `"H"` alongside the `ERROR_CORRECT_*` integer constants, and rejects booleans, floats, and numeric strings (such as `"0"`–`"3"`) that were previously coerced via `int()`.

### `StyledPilImage` and SVG factories now apply `fill_color` and `back_color`

Code that previously passed `fill_color` or `back_color` to `StyledPilImage` or any SVG factory (where they were previously ignored or added as XML attributes) will now render in those colors. On `StyledPilImage`, passing either alongside `color_mask` raises `ValueError`.

### Unknown factory strings and drawer aliases raise `ValueError`

Passing a built-in factory name (like `"svg-path"`, `"png"`, `"styled-pil"`) to `image_factory=` is now supported; an unrecognized string raises `ValueError` (non-class, non-string values still raise `TypeError`). Unknown `module_drawer` / `eye_drawer` aliases now raise `ValueError` instead of `KeyError`.

### SVG sizing and coordinates

SVGs no longer emit fixed `width` and `height` attributes on `<svg>`, leaving `viewBox` so browsers scale them responsively. Coordinates inside SVGs are now plain numbers (10× the old millimeter values), and `units()` returns `"10"` instead of `"1mm"`.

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

- Check for typos, or for passing `embedded_image` / `module_drawer` without `image_factory=StyledPilImage`.
- SVG factories still forward unknown string kwargs without underscores to root `<svg>` attributes.
- Custom subclasses are not checked unless they declare `accepted_options`.

### Removed deprecations

| Removed in 9.0 | Replacement |
| --- | --- |
| `from qrcode.image.styles.moduledrawers import SquareModuleDrawer` | `from qrcode.image.styles.moduledrawers.pil import SquareModuleDrawer` |
| `embeded_image`, `embeded_image_path`, `embeded_image_ratio`, `embeded_image_resample` | `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `embedded_image_resample` |
| `PymagingImage` / `qr --factory=pymaging` | `PurePngImage` / `qr --factory=png` |

### `BaseImage` is now an abstract base class

Custom factories must implement `new_image()` and `save()`; omitting either now raises `TypeError` on instantiation. `drawrect()` is no longer abstract for factories that draw another way (`needs_context = True` or `needs_drawrect = False`).

### Optimal data segmentation (`optimize`)

Data is now split optimally across numeric, alphanumeric, and byte segments for the target version, and `optimize` defaults to `True`. Many QR codes are smaller and some have different module patterns for the same version. Pass `optimize=0` (or `False`) or explicit `QRData` chunks to preserve single-chunk encoding.
