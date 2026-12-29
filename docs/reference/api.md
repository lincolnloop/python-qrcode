<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "api.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Python API Reference

`qrcode.make()` covers most uses. Reach for `QRCode` to reuse settings, add data in parts or read the matrix.
{ .qr-intro }

</div>

</div>

## Common usage

=== "Save a file"

    ```python
    import qrcode

    img = qrcode.make("https://example.com/")
    img.save("code.png")

    # An SVG, which stays sharp at any size
    img = qrcode.make("https://example.com/", image_factory="svg-path")
    img.save("code.svg")
    ```

=== "Bytes & HTML"

    ```python
    import qrcode

    img = qrcode.make("https://example.com/", image_factory="svg-path-fill")
    body = img.to_bytes()  # for an HTTP response or an upload
    markup = str(img)  # SVG only: to put inline in a page
    src = img.to_data_uri()  # for <img src="...">
    ```

=== "Colors & logo"

    ```python
    import qrcode

    img = qrcode.make(
        "https://example.com/",
        error_correction="H",  # recommended with a logo
        body="rounded",
        eye="rounded",
        fill_color="#1d3557",
        back_color="#f1faee",
        embedded_image_path="logo.png",
    )
    img.save("branded.png")
    ```

=== "Many codes"

    ```python
    import qrcode

    qr = qrcode.QRCode(box_size=8, error_correction="Q")
    for number in range(1, 4):
        qr.clear()
        qr.add_data(f"https://example.com/tickets/{number}/")
        qr.make_image().save(f"ticket-{number}.png")
    ```

| To… | Use |
| --- | --- |
| Make a code in one call | [`qrcode.make()`](#qrcodemake) |
| Change the size in pixels, or the border | `box_size` and `border`, on [`make()` or `QRCode`](#qrcodeqrcode) |
| Choose PNG, SVG or text | [`image_factory`](#built-in-factories) |
| Change the colors and shapes, or add a logo | [`make_image()` options](#built-in-factories), which `make()` takes too |
| Serve a code from a web app | [`to_bytes()`, `to_data_uri()`](#common-methods) and the [web guide](../guides/web.md) |
| Print to a terminal | [`print_ascii()`](#methods) |
| Read the modules yourself | [`get_matrix()`](#methods) |
| Check how much data fits | [`capacity()`](#capacity) |
| Survive more damage | [`error_correction`](#error-correction-levels) |
| Make a smaller symbol | [`MicroQRCode`](#qrcodemicroqrcode) or [`RMQRCode`](#qrcodermqrcode) |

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

<div class="option-table" markdown>

| Parameter | Description |
| --- | --- |
| `version`<br><small>Default: `None`</small> | Size from `1` (21×21 modules) to `40` (177×177). `None` auto-fits when `make()` runs. |
| `error_correction`<br><small>Default: `ERROR_CORRECT_M`</small> | Error correction level: `"L"`, `"M"`, `"Q"`, `"H"` (case-insensitive) or the `ERROR_CORRECT_*` constants. |
| `box_size`<br><small>Default: `10`</small> | Pixels per module (or `viewBox` units for SVG). Must be `> 0`. |
| `border`<br><small>Default: `4`</small> | Quiet zone width in modules (`>= 0`; spec minimum is `4`). |
| `image_factory`<br><small>Default: `None`</small> | Default factory class or string shortcut (`"png"`, `"pil"`, `"svg"`, `"svg-fill"`, `"svg-fragment"`, `"svg-path"`, `"svg-path-fill"`, `"text"`). Defaults to `PilImage` if Pillow is installed, else `PngImage`. |
| `mask_pattern`<br><small>Default: `None`</small> | Pin a specific mask pattern (`0`–`7`). `None` picks the lowest-penalty pattern automatically. |

</div>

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

<div class="method-list" markdown>

`add_data(data, optimize=True)`
:   Append `str`, `bytes` (or a `bytearray` or `memoryview`), or `qrcode.util.QRData`. Anything else is added as its `str()`. When `optimize` is truthy (default), splits data into optimal numeric/alphanumeric/byte chunks. Pass `0` or `False` for a single chunk.

`make(fit=True)`
:   Compile added data into `self.modules`. When `fit=True` (or `version is None`), calls `best_fit()`.

`make_image(image_factory=None, **kwargs)`
:   Render and return a `BaseImage` wrapper. Automatically calls `make()` if needed. Raises `TypeError` for arguments not accepted by built-in factories.

`clear()`
:   Reset encoded data and modules while keeping configured options (`version`, `error_correction`, `box_size`, `border`, `mask_pattern`, `image_factory`).

`best_fit(start=None) -> int`
:   Compute and set the smallest version (`>= start`) that fits the data. Raises `DataOverflowError` if data exceeds version 40.

`capacity(mode=util.MODE_8BIT_BYTE, version=None) -> int`
:   How much more data fits. See [Capacity](#capacity).

`best_mask_pattern() -> int`
:   Evaluate all 8 mask patterns under ISO 18004 penalty rules and return the best index (`0`–`7`).

`get_matrix(border=None) -> list[list[bool]]`
:   Return the full QR code as a 2D list of booleans (`True` = dark). Uses `self.border` by default; pass `border=0` to omit the quiet zone without mutating `self.border`. Raises `ValueError` for more than a million modules, border included.

`get_ascii(tty=False, invert=False) -> str`
:   Return the QR code as Unicode half-block characters. `tty=True` adds ANSI colors (implies `invert=True`).

`print_ascii(out=None, tty=False, invert=False)`
:   Write `get_ascii()` to `out` (defaults to `sys.stdout`). Raises `OSError` if `tty=True` and `out` is not a TTY.

`print_tty(out=None)`
:   Render using ANSI background escape sequences. Requires a TTY.

</div>

### Capacity

`capacity()` tells you how much more fits after what you have already added, so you can cut up data which is too big for one code:

```python
qr = qrcode.QRCode(version=10, error_correction="M")
qr.add_data("1/3|")  # your own header
part = data[: qr.capacity()]  # data is bytes
qr.add_data(part)
qr.make(fit=False)
```

- It counts bytes, so measure a `str` by its UTF-8 length. For other counts pass `mode=` `util.MODE_NUMBER`, `util.MODE_ALPHA_NUM` or `util.MODE_KANJI`. Kanji are only that compact when added as `util.QRData(text, mode=util.MODE_KANJI)`; a plain `str` is stored as UTF-8 bytes.
- It is what will fit whatever the data is, added in one `add_data()` call (each further call can take a few more bits). Bytes with runs of digits or of uppercase can be stored more compactly, so more of them may fit.
- It counts in the `version` argument (a name such as `"R13x43"` for rMQR), else the version the code was given, else the largest. The version which `make()` chooses for the data doesn't count.
- For a code given no version, `qr.capacity(version=qr.best_fit())` is the room left before the code gets bigger. `best_fit()` sets the version, so for a code which was given one, use `qr.capacity()`.
- It is `0` if what has been added doesn't fit.

`make()` moves to a bigger version when the data outgrows the one you gave; `make(fit=False)` keeps the current version and raises `DataOverflowError` instead. With no version given, use `make()`. `MicroQRCode` and `RMQRCode` have `capacity()` too.

## `qrcode.MicroQRCode`

```python
qrcode.MicroQRCode(
    version: int | None = None,
    error_correction: int | str | None = None,
    box_size: int = 10,
    border: int = 2,
    image_factory: type[BaseImage] | str | None = None,
    mask_pattern: int | None = None,
)
```

A [Micro QR Code](../guides/small-codes.md), made with the same methods as a `QRCode`. `qrcode.make_micro(data, **options)` is the shortcut, as `qrcode.make()` is for a QR Code.

<div class="option-table" markdown>

| Parameter | Description |
| --- | --- |
| `version`<br><small>Default: `None`</small> | `1` to `4`, for M1 (11×11 modules) to M4 (17×17). `None` uses the smallest which fits the data. |
| `error_correction`<br><small>Default: `None`</small> | `None` for the lowest level of the version used, or `"L"`, `"M"` or `"Q"`, which rules out the versions without that level. There is no `"H"`. |
| `border`<br><small>Default: `2`</small> | Quiet zone width in modules (spec minimum is `2`). |
| `mask_pattern`<br><small>Default: `None`</small> | Pin a mask pattern (`0`–`3`). `None` picks the best-scoring one. |

</div>

`symbol_name` is the version and level of the symbol, such as `"M1"` or `"M3-L"`.

| Symbol | Digits | Alphanumeric | Bytes | Error correction |
| --- | --- | --- | --- | --- |
| M1 | 5 | – | – | Detects errors only |
| M2 | 10 | 6 | – | L, M |
| M3 | 23 | 14 | 9 | L, M |
| M4 | 35 | 21 | 15 | L, M, Q |

The capacities are at the lowest level. More data than the symbol holds raises `DataOverflowError`.

`body`, colors (`eye_color` too) and `eye_center` style a Micro QR Code as they do a QR Code. `eye` raises `ValueError`, because scanners find a Micro QR Code by the outline of its one finder pattern. An embedded logo warns whatever the level: in a symbol this small it covers part of the only copy of the format information.

## `qrcode.RMQRCode`

```python
qrcode.RMQRCode(
    version: str | None = None,
    error_correction: int | str = ERROR_CORRECT_M,
    box_size: int = 10,
    border: int = 2,
    image_factory: type[BaseImage] | str | None = None,
    *,
    height: int | None = None,
    strategy: str = "area",
)
```

An [rMQR Code](../guides/small-codes.md) (Rectangular Micro QR Code), made with the same methods as a `QRCode`. `qrcode.make_rmqr(data, **options)` is the shortcut, as `qrcode.make()` is for a QR Code.

<div class="option-table" markdown>

| Parameter | Description |
| --- | --- |
| `version`<br><small>Default: `None`</small> | The name of one of the 32 versions, from `"R7x43"` (7 rows of 43 modules) to `"R17x139"`. `None` uses the best fit for the data. With a `height` as well, the version must have that height or `ValueError` is raised. |
| `error_correction`<br><small>Default: `ERROR_CORRECT_M`</small> | `"M"` or `"H"`, or the constants for them. There is no `"L"` or `"Q"`. |
| `border`<br><small>Default: `2`</small> | Quiet zone width in modules (spec minimum is `2`). |
| `height`<br><small>Default: `None`</small> | The rows of the version fitted to the data: `7`, `9`, `11`, `13`, `15` or `17`. `None` allows any, and is the way to fill a strip or label of a fixed height. It must agree with the height of a `version` which is asked for, or `ValueError` is raised, on construction and when either is set. |
| `strategy`<br><small>Default: `"area"`</small> | What the version fitted to the data has the least of: `"area"` or `"width"`. |

</div>

There is one mask pattern, so no `mask_pattern`. `version` is the name of the version, and `symbol_name` adds the level, such as `"R13x43-M"`. The matrix has `modules_height` rows of `modules_count` columns, and an image has `pixel_height` as well as `pixel_size`, its width.

The most digits and the most bytes each version holds at level M:

| Rows | 27 wide | 43 wide | 59 wide | 77 wide | 99 wide | 139 wide |
| --- | --- | --- | --- | --- | --- | --- |
| 7 | – | 12 / 5 | 26 / 11 | 45 / 19 | 64 / 27 | 102 / 42 |
| 9 | – | 26 / 11 | 47 / 20 | 71 / 30 | 97 / 40 | 147 / 61 |
| 11 | 14 / 6 | 42 / 18 | 71 / 30 | 100 / 41 | 133 / 55 | 198 / 82 |
| 13 | 26 / 11 | 62 / 26 | 88 / 36 | 124 / 51 | 171 / 71 | 251 / 104 |
| 15 | – | 76 / 31 | 112 / 46 | 157 / 65 | 207 / 86 | 301 / 125 |
| 17 | – | 90 / 37 | 131 / 54 | 183 / 76 | 236 / 98 | 361 / 150 |

Level H holds about half as much. More data than the symbol holds raises `DataOverflowError`.

`body`, `fill_color`, `back_color`, `eye_color` and `eye_center` style an rMQR Code as they do a QR Code, in every image factory. `eye` raises `ValueError`, because scanners find an rMQR Code by the outline of its one finder pattern. Gradients, image masks and embedded images aren't supported yet for an rMQR Code and raise `ValueError` too; a subclass of `SolidFillColorMask` is accepted.

`rmqr.VERSIONS` maps the names of the versions to `rmqr.Version` tuples. Their `name`, `height` and `width` are public; the other fields are the tables of the standard, internal and liable to change.

## `qrcode.run_example`

```python
qrcode.run_example(data="http://www.lincolnloop.com", *args, **kwargs)
```

Builds a `QRCode(*args, **kwargs)`, adds `data`, and displays the resulting image with `show()` when a graphical display is available, falling back to `print_ascii()` on headless systems or when `show()` raises `ViewerError`.

## Error correction levels

Pass either a string (`"L"`, `"M"`, `"Q"`, `"H"`, case-insensitive) or a constant from `qrcode` / `qrcode.constants`:

| String | Constant | Recovery capacity |
| --- | --- | --- |
| `"L"` | `ERROR_CORRECT_L` | ~7% |
| `"M"` *(default)* | `ERROR_CORRECT_M` | ~15% |
| `"Q"` | `ERROR_CORRECT_Q` | ~25% |
| `"H"` | `ERROR_CORRECT_H` | ~30% (recommended with embedded logos) |

## Exceptions

<div class="method-list" markdown>

`qrcode.exceptions.ViewerError`
:   A `RuntimeError`, raised when `BaseImage.show()` (`PngImage`, SVG, or custom factories) could not find a graphical display, failed to launch a viewer, or was called on a factory with an unsupported `kind`. Not raised by `PilImage.show()`, which delegates to Pillow.

`qrcode.DataOverflowError`
:   A `ValueError`, also importable from `qrcode.exceptions`, raised when the encoded data does not fit in the requested `version` (with `fit=False`) or exceeds version 40 at the selected error correction level.

</div>

## Image factories & `BaseImage`

All built-in factories inherit from `qrcode.image.base.BaseImage` and are re-exported from `qrcode.image` (with `PilImage` loaded lazily so Pillow remains optional).

### Common attributes

<div class="method-list" markdown>

`modules_count`
:   Matrix width in **modules** (excluding border).

`width`
:   Alias for `modules_count` (kept for backwards compatibility).

`border`
:   Quiet zone width in modules.

`box_size`
:   Pixels (or SVG units) per module.

`pixel_size`
:   Total image size in pixels: `(width + 2 * border) * box_size`.

`max_pixels`
:   Class attribute: the most pixels the image may have (`pixel_size` squared) before the factory raises `ValueError`. `89_478_485` for `PngImage` and `PilImage`, `None` (no limit) for the others. Set it on a subclass to change it.

`max_modules`
:   Class attribute of `TextImage`: the most modules the text may have, border included, before it raises `ValueError`. `1_000_000` by default; set it on a subclass to change it, or to `None` for no limit.

</div>

### Common methods

<div class="method-list" markdown>

`show()`
:   [Preview the image](../guides/output-formats.md#previews) in a desktop viewer or browser. `BaseImage.show()` (`PngImage`, SVG, and custom factories) raises `ViewerError` on missing display/viewer or unsupported `kind`. `PilImage.show()` delegates to Pillow (accepts `title=`, does not raise `ViewerError`). `TextImage.show()` prints to `stdout`.

`save(stream, format=None)`
:   Save to a file path or binary stream (`TextImage.save()` also accepts text streams such as `io.StringIO` or `sys.stdout`). Without `format`, a path's suffix picks the format, falling back to the factory's `kind` (`PNG`, `SVG`, `TEXT`). A suffix naming a format the factory can't write raises `ValueError`. `PilImage` also passes Pillow's save options through. `kind=` is a deprecated name for `format`.

`to_bytes(**kwargs) -> bytes`
:   Return the encoded image as `bytes`. Forwards kwargs (such as `format=`) to `save()`.

`to_data_uri(**kwargs) -> str`
:   Return a `data:<mime>;base64,...` URI (`PNG`, `SVG`, `JPEG`, `GIF`, `WEBP`, `TEXT`). Forwards kwargs to `to_bytes()`.

`get_image()`
:   Return the underlying image object (`PIL.Image.Image` for Pillow, `Element` for SVG, `None` for `PngImage`, the text for `TextImage`).

</div>

### Built-in factories

`"png"`, `"pil"` and all SVG factories support [body shapes](../guides/styling.md#module-shapes). Set `body` to `"square"` (default), `"circle"`, `"gapped-square"`, `"gapped-circle"`, `"rounded"`, `"soft"`, `"horizontal-bars"` or `"vertical-bars"`. `PngImage` accepts only string aliases for `body`, `eye`, and `eye_center`, whereas `PilImage` and SVG factories also accept module drawer instances for `body` and `eye`. Pillow uses its fast 1-bit mode for plain black and white squares.

PNG, Pillow and SVG accept [solid and gradient color masks](../guides/styling.md#color-masks). Use `color_mask` in place of `fill_color` and `back_color` — combining a non-`None` `color_mask` with `fill_color` or `back_color` raises `ValueError` (`color_mask=None` is treated as no color mask). All three support [image masks](../guides/styling.md#image-masks) and [logos](../guides/styling.md#embedded-logos). See [supported artwork](../guides/styling.md#artwork-for-masks-and-logos) for input formats and limits. Custom masks require Pillow.

For PNG, Pillow and SVG images, [custom eyes](../guides/styling.md#custom-eyes) accept `"square"`, `"rounded"`, `"soft"`, `"squircle"`, `"leaf"` and `"bevel"` for the frame and center. `eye` sets both. `eye_center` overrides the center alone and requires a named `eye` style (or `eye=None`, not a drawer instance). `"circle"`, `"cushion"` and `"extra-rounded"` are available only through `eye_center` for these markers. Use `body="circle"` for dotted data modules on supported factories.

[Alignment patterns](../guides/styling.md#alignment-patterns) follow `eye` and `eye_center`. `alignment` styles them separately with `"square"`, `"rounded"`, `"soft"`, `"squircle"`, `"leaf"` or `"bevel"`, or `"body"` to draw them with the data modules. An rMQR Code raises `ValueError` for a style other than `"body"`.

[`eye_color`](../guides/styling.md#eye-color) paints the eyes in one opaque color, over `fill_color` or a `color_mask`. A translucent or transparent color raises `ValueError`.

`PilImage` delegates unknown attribute lookups (such as `.size`, `.mode`, `.convert()`, and `.resize()`) to its underlying `PIL.Image.Image`. Accessing `.height` emits a `UserWarning` because `.height` returns pixels from Pillow while `.width` returns QR modules; use `img.pixel_size`, `img.size`, or `img.get_image().height` instead.

| Class | Shortcut | Module | Accepted `make_image()` kwargs |
| --- | --- | --- | --- |
| `PngImage` *(alias `PyPNGImage`)* | `"png"` | `qrcode.image.pure` | `color_mask`, `body`, `eye`, `eye_center`, `alignment`, `fill_color`, `back_color`, `eye_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, [`antialias`](../guides/output-formats.md#png) (default `True`), `compress_level` (0–9, default 6) |
| `PilImage` | `"pil"` | `qrcode.image.pil` | `body`, `eye`, `eye_center`, `alignment`, `color_mask`, `fill_color`, `back_color`, `eye_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `embedded_image_resample` |
| `SvgFragmentImage` | `"svg-fragment"` | `qrcode.image.svg` | `color_mask`, `body`, `eye`, `eye_center`, `alignment`, `fill_color`, `back_color`, `eye_color`, `embedded_image`, `embedded_image_path`, `embedded_image_ratio`, `attrib`, plus any non-underscore string root SVG attribute with a valid XML name (e.g., `width`, `height`, `viewBox`) |
| `SvgImage` / `SvgFillImage` | `"svg"` / `"svg-fill"` | `qrcode.image.svg` | Same as `SvgFragmentImage` |
| `SvgPathImage` / `SvgPathFillImage` | `"svg-path"` / `"svg-path-fill"` | `qrcode.image.svg` | Same as `SvgFragmentImage` |
| `TextImage` | `"text"` | `qrcode.image.text` | [`invert`, `tty`](../guides/output-formats.md#terminal-raw-matrix) |

## Extending `python-qrcode`

- **Custom image factory**: Subclass `BaseImage` (or `BaseImageWithDrawer` to support module/eye drawers) and implement `new_image(**kwargs)` and `save(stream, format=None)`, plus `drawrect(row, col)` (unless using `needs_context = True` with `drawrect_context(row, col, qr)`, or `needs_drawrect = False` to render directly from `self.modules`).
  - Set `kind` (default format string, e.g. `"PNG"`, `"SVG"`, `"TEXT"`) and `allowed_kinds` (tuple of accepted format names) so `check_kind()`, `check_path_kind()`, `to_data_uri()`, and `show()` know what formats the factory supports.
  - Set `needs_processing = True` to run `process()` after drawing, and declare `accepted_options = frozenset({...})` to enforce strict kwargs.
  - Override `warnings_for(qr)` to yield warning messages that `make_image()` emits about the image (for example, low error correction with a logo).
  - On `BaseImageWithDrawer` subclasses, implement `draw_eye(x, y, contours)` to render whole-eye shapes from `EyeDrawer`.
- **Custom module drawer**: Subclass `StyledPilQRModuleDrawer` (or `QRModuleDrawer`) and implement `drawrect(box, is_active)`. Set `needs_neighbors = True` to receive an `ActiveWithNeighbors` named tuple (`NW, N, NE, W, me, E, SW, S, SE`) as `is_active`.
- **Custom Pillow color mask**: Subclass `QRColorMask` and implement `get_fg_pixel(image, x, y)` (and optionally `get_bg_pixel`).
