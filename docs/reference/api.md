# Python API Reference

## `qrcode.make`

```python
qrcode.make(data=None, **kwargs) -> BaseImage
```

Shortcut that constructs a `QRCode(**kwargs)`, calls `add_data(data)`, and returns `make_image()`.

---

## `qrcode.QRCode`

```python
qrcode.QRCode(
    version: int | None = None,
    error_correction: int = ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: type[BaseImage] | None = None,
    mask_pattern: int | None = None,
)
```

| Parameter | Default | Description |
| --- | --- | --- |
| `version` | `None` | Size from `1` (21×21 modules) to `40` (177×177). `None` auto-fits when `make()` runs. |
| `error_correction` | `ERROR_CORRECT_M` | Error correction level constant (see below). |
| `box_size` | `10` | Pixels per module (or `viewBox` units for SVG). Must be `> 0`. |
| `border` | `4` | Quiet zone width in modules (`>= 0`; spec minimum is `4`). |
| `image_factory` | `None` | Default factory class for `make_image()`. Defaults to `PilImage` if Pillow is installed, else `PurePngImage`. |
| `mask_pattern` | `None` | Pin a specific mask pattern (`0`–`7`). `None` picks the lowest-penalty pattern automatically. |

`version`, `error_correction`, and `mask_pattern` are validated properties and can be updated before calling `make()` / `make_image()`.

### Methods

| Method | Description |
| --- | --- |
| `add_data(data, optimize=True)` | Append `str`, `bytes`, or `qrcode.util.QRData`. When `optimize` is truthy (default), splits data into optimal numeric/alphanumeric/byte chunks. Pass `0` or `False` for a single chunk. |
| `make(fit=True)` | Compile added data into `self.modules`. When `fit=True` (or `version is None`), calls `best_fit()`. |
| `make_image(image_factory=None, **kwargs)` | Render and return a `BaseImage` wrapper. Automatically calls `make()` if needed. Raises `TypeError` for arguments not accepted by built-in factories. |
| `clear()` | Reset encoded data and modules while keeping configured options (`version`, `error_correction`, `box_size`, `border`, `mask_pattern`, `image_factory`). |
| `best_fit(start=None) -> int` | Compute and set the smallest version (`>= start`) that fits the data. Raises `DataOverflowError` if data exceeds version 40. |
| `best_mask_pattern() -> int` | Evaluate all 8 mask patterns under ISO 18004 penalty rules and return the best index (`0`–`7`). |
| `get_matrix() -> list[list[bool]]` | Return the full QR code (including `border`) as a 2D list of booleans (`True` = dark). |
| `get_ascii(tty=False, invert=False) -> str` | Return the QR code as Unicode half-block characters. `tty=True` adds ANSI colors (implies `invert=True`). |
| `print_ascii(out=None, tty=False, invert=False)` | Write `get_ascii()` to `out` (defaults to `sys.stdout`). Raises `OSError` if `tty=True` and `out` is not a TTY. |
| `print_tty(out=None)` | Render using ANSI background escape sequences. Requires a TTY. |

---

## Error correction constants

Available on both `qrcode` and `qrcode.constants`:

| Constant | Recovery capacity |
| --- | --- |
| `ERROR_CORRECT_L` | ~7% |
| `ERROR_CORRECT_M` *(default)* | ~15% |
| `ERROR_CORRECT_Q` | ~25% |
| `ERROR_CORRECT_H` | ~30% (recommended with embedded logos) |

---

## Exceptions

| Exception | Base class | When raised |
| --- | --- | --- |
| `qrcode.exceptions.DataOverflowError` | `ValueError` | Encoded data does not fit in version 40 at the selected error correction level. |

---

## Image factories & `BaseImage`

All built-in factories inherit from `qrcode.image.base.BaseImage`.

### Common attributes & methods

| Member | Description |
| --- | --- |
| `width` | Matrix width in **modules** (excluding border). |
| `border` | Quiet zone width in modules. |
| `box_size` | Pixels (or SVG units) per module. |
| `pixel_size` | Total image size in pixels: `(width + 2 * border) * box_size`. |
| `save(stream, kind=None)` | Save to a file path or binary stream. `PilImage` / `StyledPilImage` also accept Pillow `format=` and format kwargs. |
| `to_data_uri(**kwargs) -> str` | Return a `data:<mime>;base64,...` URI (`PNG`, `SVG`, `JPEG`, `GIF`, `WEBP`). Forwards kwargs to `save()`. |
| `get_image()` | Return the underlying image object (`PIL.Image.Image` for Pillow, `Element` for SVG, `None` for `PurePngImage`). |

### Built-in factories

| Class | Module | Accepted `make_image()` kwargs |
| --- | --- | --- |
| `PurePngImage` *(alias `PyPNGImage`)* | `qrcode.image.pure` | `fill_color`, `back_color`, `compress_level` (0–9, default 6) |
| `PilImage` | `qrcode.image.pil` | `fill_color`, `back_color` |
| `StyledPilImage` | `qrcode.image.styledpil` | `module_drawer`, `eye_drawer`, `color_mask`, `fill_color`, `back_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `embedded_image_resample` |
| `SvgFragmentImage` | `qrcode.image.svg` | `module_drawer`, `eye_drawer`, `attrib`, plus any non-underscore string root SVG attribute (e.g., `width`, `height`, `viewBox`) |
| `SvgImage` / `SvgFillImage` | `qrcode.image.svg` | Same as `SvgFragmentImage` |
| `SvgPathImage` / `SvgPathFillImage` | `qrcode.image.svg` | Same as `SvgFragmentImage` |

---

## Extending `python-qrcode`

- **Custom image factory**: Subclass `BaseImage` and implement `new_image(**kwargs)` and `save(stream, kind=None)`, plus `drawrect(row, col)` (unless using `needs_context = True` with `drawrect_context(row, col, qr)`, or `needs_drawrect = False` to render directly from `self.modules`). Set `needs_processing = True` to run `process()` after drawing, and declare `accepted_options = frozenset({...})` to enforce strict kwargs.
- **Custom module drawer**: Subclass `StyledPilQRModuleDrawer` (or `QRModuleDrawer`) and implement `drawrect(box, is_active)`. Set `needs_neighbors = True` to receive an `ActiveWithNeighbors` named tuple (`NW, N, NE, W, me, E, SW, S, SE`) as `is_active`.
- **Custom color mask**: Subclass `QRColorMask` and implement `get_fg_pixel(image, x, y)` (and optionally `get_bg_pixel`).
