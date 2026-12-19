# Python API Reference

## `qrcode.make`

```python
qrcode.make(
    data,
    *,
    version: int | None = None,
    error_correction: int | str = ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: type[BaseImage] | str | None = None,
    mask_pattern: int | None = None,
    optimize: bool | int = True,
    **image_kwargs,
) -> BaseImage
```

Creates a `QRCode`, adds `data` and returns the image. Pass image options such as `fill_color` directly to `make()`. `data` cannot be `None`.

## `qrcode.QRCode`

```python
qrcode.QRCode(
    version: int | None = None,
    error_correction: int | str = ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 4,
    image_factory: type[BaseImage] | str | None = None,
    mask_pattern: int | None = None,
)
```

| Parameter | Default | Description |
| --- | --- | --- |
| `version` | `None` | Size from `1` (21×21 modules) to `40` (177×177). `None` auto-fits when `make()` runs. |
| `error_correction` | `ERROR_CORRECT_M` | Error correction level: `"L"`, `"M"`, `"Q"`, `"H"` (case-insensitive) or the `ERROR_CORRECT_*` constants. |
| `box_size` | `10` | Pixels per module (or `viewBox` units for SVG). Must be `> 0`. |
| `border` | `4` | Quiet zone width in modules (`>= 0`; spec minimum is `4`). |
| `image_factory` | `None` | Default factory class or string shortcut (`"png"`, `"pil"`, `"svg"`, `"svg-fill"`, `"svg-fragment"`, `"svg-path"`, `"svg-path-fill"`, `"text"`). Defaults to `PilImage` if Pillow is installed, else `PngImage`. |
| `mask_pattern` | `None` | Pin a specific mask pattern (`0`–`7`). `None` picks the lowest-penalty pattern automatically. |

`version`, `error_correction`, and `mask_pattern` are validated properties and can be updated before calling `make()` / `make_image()`.

### Reuse settings

`add_data()` appends to the current code. Call `clear()` between images to keep the settings and start fresh.

```python
import qrcode

qr = qrcode.QRCode(box_size=8)
for name in ("first", "second"):
    qr.clear()
    qr.add_data(name)
    qr.make_image().save(f"{name}.png")
```

### Methods

| Method | Description |
| --- | --- |
| `add_data(data, optimize=True)` | Append `str`, `bytes`, or `qrcode.util.QRData`. When `optimize` is truthy (default), splits data into optimal numeric/alphanumeric/byte chunks. Pass `0` or `False` for a single chunk. |
| `make(fit=True)` | Compile added data into `self.modules`. When `fit=True` (or `version is None`), calls `best_fit()`. |
| `make_image(image_factory=None, **kwargs)` | Render and return a `BaseImage` wrapper. Automatically calls `make()` if needed. Raises `TypeError` for arguments not accepted by built-in factories. |
| `clear()` | Reset encoded data and modules while keeping configured options (`version`, `error_correction`, `box_size`, `border`, `mask_pattern`, `image_factory`). |
| `best_fit(start=None) -> int` | Compute and set the smallest version (`>= start`) that fits the data. Raises `DataOverflowError` if data exceeds version 40. |
| `best_mask_pattern() -> int` | Evaluate all 8 mask patterns under ISO 18004 penalty rules and return the best index (`0`–`7`). |
| `get_matrix(border=None) -> list[list[bool]]` | Return the full QR code as a 2D list of booleans (`True` = dark). Uses `self.border` by default; pass `border=0` to omit the quiet zone without mutating `self.border`. Raises `ValueError` for more than a million modules, border included. |
| `get_ascii(tty=False, invert=False) -> str` | Return the QR code as Unicode half-block characters. `tty=True` adds ANSI colors (implies `invert=True`). |
| `print_ascii(out=None, tty=False, invert=False)` | Write `get_ascii()` to `out` (defaults to `sys.stdout`). Raises `OSError` if `tty=True` and `out` is not a TTY. |
| `print_tty(out=None)` | Render using ANSI background escape sequences. Requires a TTY. |

## Error correction levels

Pass either a string (`"L"`, `"M"`, `"Q"`, `"H"`, case-insensitive) or a constant from `qrcode` / `qrcode.constants`:

| String | Constant | Recovery capacity |
| --- | --- | --- |
| `"L"` | `ERROR_CORRECT_L` | ~7% |
| `"M"` *(default)* | `ERROR_CORRECT_M` | ~15% |
| `"Q"` | `ERROR_CORRECT_Q` | ~25% |
| `"H"` | `ERROR_CORRECT_H` | ~30% (recommended with embedded logos) |

## Exceptions

| Exception | Base class | When raised |
| --- | --- | --- |
| `qrcode.exceptions.ViewerError` | `RuntimeError` | A PNG or SVG preview could not launch a viewer or find a graphical display. |
| `qrcode.exceptions.DataOverflowError` | `ValueError` | Encoded data does not fit in the requested `version` (with `fit=False`) or exceeds version 40 at the selected error correction level. |

## Image factories & `BaseImage`

All built-in factories inherit from `qrcode.image.base.BaseImage` and are re-exported from `qrcode.image` (with `PilImage` loaded lazily so Pillow remains optional).

### Common attributes & methods

| Member | Description |
| --- | --- |
| `modules_count` | Matrix width in **modules** (excluding border). |
| `width` | Alias for `modules_count` (kept for backwards compatibility). |
| `border` | Quiet zone width in modules. |
| `box_size` | Pixels (or SVG units) per module. |
| `pixel_size` | Total image size in pixels: `(width + 2 * border) * box_size`. |
| `max_pixels` | Class attribute: the most pixels the image may have (`pixel_size` squared) before the factory raises `ValueError`. `89_478_485` for `PngImage` and `PilImage`, `None` (no limit) for the others. Set it on a subclass to change it. |
| `max_modules` | Class attribute of `TextImage`: the most modules the text may have, border included, before it raises `ValueError`. `1_000_000` by default; set it on a subclass to change it, or to `None` for no limit. |
| `show()` | [Preview the image](../guides/output-formats.md#previews) in a desktop viewer or browser. `PilImage` delegates to Pillow and accepts `title=`. `TextImage` prints to `stdout`. |
| `save(stream, format=None)` | Save to a file path or binary stream. Without `format`, a path's suffix picks it (PNG otherwise). `PilImage` also passes Pillow's save options through. `kind=` is a deprecated name for `format`. |
| `to_bytes(**kwargs) -> bytes` | Return the encoded image as `bytes`. Forwards kwargs (such as `format=`) to `save()`. |
| `to_data_uri(**kwargs) -> str` | Return a `data:<mime>;base64,...` URI (`PNG`, `SVG`, `JPEG`, `GIF`, `WEBP`, `TEXT`). Forwards kwargs to `to_bytes()`. |
| `get_image()` | Return the underlying image object (`PIL.Image.Image` for Pillow, `Element` for SVG, `None` for `PngImage`, the text for `TextImage`). |

### Built-in factories

`"png"`, `"pil"` and all SVG factories support [body shapes](../guides/styling.md#module-shapes). Set `body` to `"square"` (default), `"circle"`, `"gapped-square"`, `"gapped-circle"`, `"rounded"`, `"horizontal-bars"` or `"vertical-bars"`. Pillow uses its fast 1-bit mode for plain black and white squares.

PNG, Pillow and SVG accept [solid and gradient color masks](../guides/styling.md#color-masks). Use `color_mask` in place of `fill_color` and `back_color`. SVG and Pillow also support [image masks](../guides/styling.md#image-masks) and [logos](../guides/styling.md#embedded-logos). Custom masks require Pillow.

For PNG, Pillow and SVG images, [custom eyes](../guides/styling.md#custom-eyes) accept `"square"`, `"rounded"`, `"squircle"`, `"leaf"` and `"bevel"` for the frame and centre. `eye` sets both. `eye_center` overrides the centre alone. `"circle"`, `"cushion"` and `"extra-rounded"` are available only through `eye_center` for these markers. Use `body="circle"` for dotted data modules on supported factories.

| Class | Shortcut | Module | Accepted `make_image()` kwargs |
| --- | --- | --- | --- |
| `PngImage` *(alias `PyPNGImage`)* | `"png"` | `qrcode.image.pure` | `color_mask`, `body`, `eye`, `eye_center`, `fill_color`, `back_color`, [`antialias`](../guides/output-formats.md#png) (default `True`), `compress_level` (0–9, default 6) |
| `PilImage` | `"pil"` | `qrcode.image.pil` | `body`, `eye`, `eye_center`, `color_mask`, `fill_color`, `back_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `embedded_image_resample` |
| `SvgFragmentImage` | `"svg-fragment"` | `qrcode.image.svg` | `color_mask`, `body`, `eye`, `eye_center`, `fill_color`, `back_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `attrib`, plus any non-underscore string root SVG attribute (e.g., `width`, `height`, `viewBox`) |
| `SvgImage` / `SvgFillImage` | `"svg"` / `"svg-fill"` | `qrcode.image.svg` | Same as `SvgFragmentImage` |
| `SvgPathImage` / `SvgPathFillImage` | `"svg-path"` / `"svg-path-fill"` | `qrcode.image.svg` | Same as `SvgFragmentImage` |
| `TextImage` | `"text"` | `qrcode.image.text` | [`invert`, `tty`](../guides/output-formats.md#terminal-raw-matrix) |

## Extending `python-qrcode`

- **Custom image factory**: Subclass `BaseImage` and implement `new_image(**kwargs)` and `save(stream, format=None)`, plus `drawrect(row, col)` (unless using `needs_context = True` with `drawrect_context(row, col, qr)`, or `needs_drawrect = False` to render directly from `self.modules`). Set `needs_processing = True` to run `process()` after drawing, and declare `accepted_options = frozenset({...})` to enforce strict kwargs.
- **Custom module drawer**: Subclass `StyledPilQRModuleDrawer` (or `QRModuleDrawer`) and implement `drawrect(box, is_active)`. Set `needs_neighbors = True` to receive an `ActiveWithNeighbors` named tuple (`NW, N, NE, W, me, E, SW, S, SE`) as `is_active`.
- **Custom Pillow color mask**: Subclass `QRColorMask` and implement `get_fg_pixel(image, x, y)` (and optionally `get_bg_pixel`).
