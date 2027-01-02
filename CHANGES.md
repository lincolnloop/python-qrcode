# Changelog

## 9.0rc5 (unreleased)


**Changed:**

- Standard QR Codes take less time and memory to make. In benchmarks with
  binary data and automatic mask selection, generating the matrix with a
  cached layout was about 5 times as fast as in 9.0rc4 for version 1 and
  14 times as fast for version 40. The matrices are the same.

- Adding data in several calls to `add_data()` is faster, especially for
  mixed text. The encoder can skip splitting the data for versions too
  small to hold it. You can still read or edit `data_list` before fitting.

- Codes with a square body and named eyes or alignment patterns, or an
  `eye_color`, are made faster by the Pillow and SVG factories, as the squares
  are drawn all at once. (volkan-creator in [#483], nihad-ibrahimov in [#489]
  and Chris Beaven, for [#481])

- `SvgPathImage` and `SvgPathFillImage` merge the squares of a code with named
  eyes or alignment patterns too, which makes files about a fifth of the size.
  The path is then in modules, with a `transform`, as it is for plain squares.

- The Pillow factory draws rounded, circle, bar and gapped bodies about three
  times as fast, from whole rows rather than a module at a time. The pictures
  are the same. Custom drawers look up the neighbours of a module faster too.
  (Carlos Sant'Anna in [#496] and Chris Beaven, for [#482])

- A styled or coloured code made with Pillow is saved as a PNG with a palette if
  it has at most 30 colours, as most do without a gradient or a detailed logo.
  Saving one is up to four times as fast, and the file up to two thirds smaller.
  One with more colours, but only greys, is saved in greyscale. `get_image()`
  still returns an `RGB` or `RGBA` image, but a saved file opens in Pillow with
  the mode `P` or `L`. (Vanilla99 in [#486] and Chris Beaven, for [#482])

- Gradients and image masks are applied many times faster by the Pillow factory:
  a version 40 code takes about 0.2 seconds or less rather than about 4. The
  pictures are the same, but for a channel which is equal in both colours of a
  gradient. Rounding no longer makes it a level darker in places.

- The SVG factories draw styled bodies several times as fast, from whole rows
  rather than a module at a time, and write the markup faster. The built-in
  `png` factory draws them a little faster too. The files are the same.

- The built-in `png` factory makes codes with an `eye_color` and square modules
  several times as fast, and the files are a fraction of the size. The pictures
  are the same. (james8464 in [#509] and Chris Beaven)

- The built-in `png` factory makes gradients with square modules about two to
  seven times as fast at the default box size, and saves them with a palette
  rather than as RGB, unless they need more than 256 colours. The files are
  smaller, and smaller again for horizontal and square gradients, as repeats are
  found from further back. Rounded and other smooth shapes are up to twice as
  fast on large codes. The Pillow factory makes large radial gradients about 1.5
  times as fast. The pictures are the same.

- The Pillow factory needs less memory for large codes. Plain codes no longer
  hold two images at once, and colours are applied to a strip of the image at a
  time. The pictures are the same.

- Text output, such as `str(img)`, `print_ascii()` and `qr` in a terminal, is
  made several times as fast, from a pair of rows at a time. The text is the
  same. `print_tty()` writes whole rows too, which is nearly twice as fast.
  (james8464 in [#508])

- `embedded_image_ratio` is a fraction of the width of the code, as documented,
  rather than of the whole image. A larger border used to make the logo
  larger, until it covered too much of the code to be read. With the default
  border, logos are now a little smaller: 7 modules rather than 9 across a
  version 1 code. (leocarboo in [#484])


**Fixed:**

- With Pillow, a code with an opaque RGBA background, such as `"#ffffffff"`,
  is `RGB`, so it can be saved as a JPEG. This goes for colour masks too, which
  gave an `RGBA` image in 8.x. Convert the image to `RGBA` to make parts of it
  transparent afterwards. (goshrum in [#507])

- `version` is worked out again when it is read after a chunk in `data_list` was
  edited or replaced, rather than being too small until the next render.
  (404rez in [#485])

- `qr` says to use `--output` when there is no stdout to write to, as under
  `pythonw`, rather than failing with a traceback. (vamshi10296 in [#494])

- `qr --version` no longer fails with a traceback when there is no stdout.

- `get_ascii(tty=True)` and `qr` draw the last row of a code without a border on
  a light terminal too. Its dark modules were the colour of the terminal.
  (tryu-ai in [#493])

- Named eyes and SVG bars are also drawn in the right place by a subclass which
  overrides `pixel_box()` and calls the drawers itself in `drawrect_context()`.

- A negative fractional border, such as `border=-0.5`, raises `ValueError`
  like `border=-1`, instead of being silently treated as a border of 0.
  (Saifullah Fayyaz in [#492])

- The SVG factories take colours made of whole numbers of any type, such as
  those from numpy, as the `png` and Pillow factories do. So do the SVG and
  `png` factories for the colours of a colour mask.
  (Volkan Tuncay in [#488] and waw666waw666 in [#495])

- With Pillow, a code with an opaque RGBA fill, such as `"#1d3557ff"`, is `RGB`,
  so it can be saved as a JPEG. (ECHOQWETVG in [#487])

- With Pillow, image colour masks blend transparent and translucent pixels with
  the background, as the `png` factory does, rather than showing the colour
  behind them. (cangercat in [#490])

- Overriding `drawrect_context()` in a `PilImage` subclass, say to leave modules
  out, has an effect for plain black or coloured codes too, as it does in a
  subclass of the deprecated `StyledPilImage`.

- With Pillow, gapped squares are drawn at the size a subclass gives them by
  overriding `pixel_box()`, as in 8.x, rather than always at the full box size.
  So are circles, rounded modules and bars, which never were.
  (Reported by 123yoshi in [#466])


## 9.0rc4 (29 December 2026)


**Fixed:**

- With Pillow, palette, GIF and tRNS logos keep their transparency, and `LA`
  and `PA` logos no longer raise `ValueError: images do not match`. Palette and
  1-bit logos now follow `embedded_image_resample`. (M-Colley in [#461])

- With Pillow, a code with a transparent logo can be saved as a JPEG, rather
  than raising `OSError`. The image is now `RGB`, not `RGBA`, unless the colours
  of the code are themselves transparent. (Reported by M-Colley in [#460])

- 16-bit greyscale logos and image colour masks are scaled to 8 bits by the
  Pillow factory, rather than coming out almost entirely white. So are those
  passed to the `png` factory as a Pillow image.

- Saving to a suffix which Pillow reads but can't write, such as `.psd`, raises
  the documented `ValueError` rather than a `KeyError`.

- Whatever a `PilImage` subclass draws in its `__init__` is kept. Plain black
  codes, and large ones in colour, were drawn over it.

- The path data of `SvgPathImage` and `SvgPathFillImage` draws the same picture
  with the non-zero fill rule as with the even-odd one, so code which reuses it
  with its own styling, such as qrbill, makes codes which can be scanned again.
  The files are 4 to 12% larger than in 9.0rc3. (Reported by Geoff Jiang in
  [#472], fix by M-Colley and Chris Beaven)

- `make_image()` and `get_matrix()` raise `ValueError` for a `border` which was
  set to a negative number after the code was constructed. Most images had the
  edges of the code cut off, and the matrix had no border.
  (Jelly-RayTian in [#468])

- The SVG `horizontal-bars` and `vertical-bars` bodies draw the modules straight
  after an alignment pattern, which were left out unless the pattern was drawn
  with the body too. Bars now reach the alignment patterns they touch.
  (marco8154 in [#462])

- `bytearray` and `memoryview` data is encoded as its bytes, like `bytes`,
  rather than as text such as `bytearray(b'...')`. (marco8154 in [#463])

- A plain black and white `PilImage` can be saved as DDS, EPS, JPEG 2000, QOI
  and SGI, rather than raising an error. (marco8154 in [#464])

- The SVG factories take Pillow logos and image colour masks in the modes which
  can't be written as a PNG, such as `PA`, `YCbCr` and `F`, rather than raising
  `OSError`. (marco8154 in [#465])

- Overriding `drawrect_context()` in an `SvgPathImage` subclass, say to leave
  modules out, has an effect again, and so does overriding `pixel_box()` in a
  subclass of `SvgPathImage`, `SvgImage` or `PilImage`. Such a subclass has each
  module drawn by itself, as in 8.2. (123yoshi in [#466])

- Named eyes, and the SVG `horizontal-bars` and `vertical-bars` bodies, are drawn
  in the right place by a subclass which overrides `pixel_box()`. The eyes were
  left out, and bars were lost, when it moved the modules up or to the left, even
  by a pixel, or by a whole module either way.

- A `QRCode` subclass which overrides how the finder, alignment or timing
  patterns are set no longer changes the other codes made after it. Its own
  codes always get its patterns, whichever code of that version is made first.
  (KrishnDhola in [#467])

- The `pil` and `png` factories turn a logo or image colour mask read from a file
  the way up which its EXIF orientation says, rather than leaving a photo on its
  side. (tm-droid in [#474], for `pil`)

- `qr` with a Micro QR version which lacks the `--error-correction` level asked
  for, such as `--qr-version=M2 --error-correction=Q`, gives an error, not a
  traceback. (estevecastells in [#471])

- `qr --logo` no longer raises the error correction level to H for text output,
  which has no logo. Data which only fits at the default level was an error.
  (Chorispora in [#475])

- `qr` can read its data from an `io.StringIO` or `io.BytesIO` as `sys.stdin`,
  rather than raising `AttributeError`. (gujiuji-1 in [#476])

- Text and SVG output from `qr` can be captured with a `sys.stdout` which has
  only `write()` and `flush()`, rather than raising `AttributeError`.
  (vamshi10296 in [#478])

- Data added or changed after a code was made, or after its `version` was read,
  is fitted afresh. The code could keep a size which was too small or larger
  than needed, or go on returning the old matrix. This starts again from the
  `version` the code was given, so a code which had grown past it no longer fits
  more data with `make(fit=False)`. (juliuspfaff in [#469])

- With Pillow, a colour mask with a translucent foreground colour keeps its
  transparency when the background is opaque, or when only the end of a gradient
  is translucent. The image is then `RGBA`, which can't be saved as a JPEG.
  (cosmoh8sgrass in [#470])

- Changing the matrix from `get_matrix()` never changes the code. Without a
  border, it was the matrix of the code itself. (volkan-creator in [#477])

- The `png` factory raises `ValueError` for a colour which isn't made of whole
  numbers, such as `(1.5, 0, 0)`, rather than a `TypeError` which didn't say
  which colour was wrong. (rafixbo in [#479])

- Data is no longer drawn over an alignment pattern, or anything else, which a
  subclass of `QRCode`, `MicroQRCode` or `RMQRCode` moves sideways. Making such
  a code usually raised a `TypeError`. ([#480])

- On Windows, saving an SVG to a path gives the same file as `to_bytes()`,
  rather than one with a `\r\n` line ending.

**Other changes:**

- Rounded and soft bodies, and bars, are drawn up to 30% faster by the `pil` and
  SVG factories.


## 9.0rc3 (23 December 2026)

**Backwards incompatible changes:**

- SVG images are always made with the standard library's `xml.etree`. They used
  `lxml` if it happened to be installed, which was no faster, and gave slightly
  different files. Code which adds `lxml` elements to `img.get_image()` needs to
  make them with `xml.etree.ElementTree`. The `qrcode.compat` package is gone.

- Removed `qrcode.constants.PIL_AVAILABLE`, which qrcode no longer used. Use
  `importlib.util.find_spec("PIL") is not None`.

**New features:**

- `DataOverflowError` can be imported from `qrcode`.

**Deprecated:**

- The misspelled `Gradiant` color masks. Use `RadialGradientColorMask`,
  `SquareGradientColorMask`, `HorizontalGradientColorMask` and
  `VerticalGradientColorMask`. The old names still work, with a
  `DeprecationWarning`.

**Fixed:**

- `qr --text` can be captured with an `io.StringIO` as `sys.stdout`, rather than
  raising `TypeError`. (fsamod in [#458])

- SVG output from `qr` can be captured the same way, and PNG output, which
  isn't text, gives a clear error rather than an `AttributeError`.


## 9.0rc2 (22 December 2026)

**Backwards incompatible changes:**

- Alignment patterns, the small squares which codes of version 2 and up have,
  are now styled like the eyes rather than drawn with the `body` shape, so with
  the default eyes they stay solid squares. Pass `alignment="body"` (or
  `qr --alignment=body`) for the old look. `alignment` also takes the eye frame
  shapes (`"square"`, `"rounded"`, `"soft"`, `"squircle"`, `"leaf"` and
  `"bevel"`). A custom factory with its own `draw_eye()` is now called for
  these 5×5 patterns too.

**New features:**

- `eye_color` (and `qr --eye-color`) paints the eyes, the large corner squares,
  in an opaque colour of their own, over a `fill_color` or a `color_mask`.
  Alignment patterns keep the colour of the rest of the code. It works with
  PNG, Pillow and SVG images.
- `QRCode.capacity()` tells you how much more data fits, so data too big for one
  code can be cut up without catching `DataOverflowError`. `MicroQRCode` and
  `RMQRCode` have it too.

**Other changes:**

- `make(fit=False)` no longer overflows, or wastes room, by splitting the data
  for a different version from the one it is making.

- The `qr` script no longer fails when qrcode is run from source without being
  installed, where `--version` prints `unknown`. The version is only looked up
  when asked for, so every other run is a little quicker.

- Plain `PilImage` output is drawn in one go rather than a square for each
  module: three to eight times faster in black and white, and up to two and
  a half times faster in colour for a large code. The pixels are the same.
  A subclass which overrides `drawrect()` still has it called for each
  module.

- `SvgImage` is three to four times as fast, and `SvgPathImage` up to two and
  a half times, with the same markup. Square modules are added in one go, and
  without lxml an image which has only plain elements is written without
  `xml.etree`'s slower general writer.

- `make()` no longer places the data again for the mask its trials picked,
  which takes a few percent off.

- The `qr` script writes a PNG (a `.png` file, or to stdout) with the built-in
  `png` factory even when Pillow is installed, unless `--factory` is given.
  It makes the same picture, and the script is around a third quicker for a
  small code (it doesn't load Pillow) and up to twice as quick for a large
  one in colour. Pillow still writes a PNG with a colour or a logo which only
  it reads, such as a `#rrggbbaa` colour or a JPEG logo, and other formats.

- `just bench` times making codes and drawing them with each image factory.


## 9.0rc1 (21 December 2026)

**Backwards incompatible changes:**

- Circular frames and dotted eye drawers are rejected because they can
  prevent scanning. Use `eye_center="circle"` for a round center or
  `body="circle"` for dotted data modules.

- PNG output without Pillow no longer needs `pypng`: `PngImage` (still
  importable as `PyPNGImage`) writes the PNG itself with `zlib`. It now uses
  `fill_color` and `back_color`, which it ignored before. The new
  `compress_level` option sets the zlib compression level (0–9, default 6).
  `get_image()` returns `None` rather than a `png.Writer`. The `png` extra is
  kept but installs nothing.

- `StyledPilImage` and all SVG factories now use `fill_color` and `back_color`
  (CSS color strings or RGB/RGBA tuples), which they previously ignored, so
  code which passed them will now produce a colored image. On Pillow
  (`PilImage` and `StyledPilImage`), PNG, and SVG factories, passing either
  along with a non-`None` `color_mask` raises a `ValueError`.

- `qrcode.make()` now requires `data` (and raises `TypeError` for `None` rather
  than encoding `"None"`), takes `QRCode` parameters and `optimize` explicitly,
  and forwards all other keyword arguments to `make_image()`.

- `error_correction` now accepts `"L"`, `"M"`, `"Q"`, `"H"` (case-insensitive)
  in addition to the `ERROR_CORRECT_*` integer constants, and no longer coerces
  booleans, floats, or numeric strings via `int()`.

- `image_factory` now accepts built-in string shortcuts (`"png"`, `"pil"`,
  `"svg"`, `"svg-fill"`, `"svg-fragment"`, `"svg-path"`, `"svg-path-fill"`,
  `"text"`). An unrecognized string raises `ValueError`; non-string,
  non-`BaseImage` values raise `TypeError` (rather than `AssertionError`, which
  `python -O` skipped).

- Passing an unknown string alias to `body` or `eye` now raises
  `ValueError` listing the valid aliases rather than `KeyError`.

- `PngImage.save()` now validates `format` (raising `ValueError` for
  unsupported formats) and accepts any `os.PathLike`.

- Dropped support for Python 3.10, which is end-of-life. Python 3.11 or later is
  now required.

- The `pil` and `all` extras now require Pillow 13.0.0 or later, as earlier
  versions have known security vulnerabilities.

- SVG images no longer have a fixed size. The `width` and `height` attributes
  were removed from the `<svg>` tag, leaving the `viewBox`, so a browser now
  scales the code to fill the space it is in. For a fixed size, pass them
  yourself:

  ```python
  qr.make_image(width="29mm", height="29mm")
  ```

  To get the same size as 8.3 whatever the data, set it on the finished image:

  ```python
  img = qr.make_image()
  size = f"{img.pixel_size / 10}mm"
  img.get_image().set("width", size)
  img.get_image().set("height", size)
  ```

- Coordinates inside SVG images are now plain numbers, ten times those of the
  old millimeter values, and `units()` returns `"10"` where it returned `"1mm"`.
  Check custom SVG drawers, and any CSS or code which relies on the old values.

- Importing a PIL drawer from `qrcode.image.styles.moduledrawers` is no longer
  supported. Update your code to import directly from the `pil` module instead:

  ```python
  from qrcode.image.styles.moduledrawers import SquareModuleDrawer  # Old
  from qrcode.image.styles.moduledrawers.pil import SquareModuleDrawer  # New
  ```

- The misspelled arguments `embeded_image`, `embeded_image_path`,
  `embeded_image_ratio` and `embeded_image_resample` were removed from
  `QRCode.make_image`, `PilImage`, and `StyledPilImage`. They raise
  `TypeError`, also in subclasses. Use the `embedded_` spelling:

  ```python
  qr = QRCode()
  qr.make_image(embeded_image=..., embeded_image_path=...)  # Old
  qr.make_image(embedded_image=..., embedded_image_path=...)  # New

  PilImage(..., embeded_image=..., embeded_image_path=...)  # Old
  PilImage(..., embedded_image=..., embedded_image_path=...)  # New
  ```

- `make_image()` now raises `TypeError` for arguments the image factory does not
  take, which used to be silently ignored or to fail when saving. Check for
  misspelled names and options unsupported by the chosen factory. For SVG factories, other arguments still set
  attributes on the root element, but their names may not contain an underscore
  and their values must be strings. Your own subclasses of the built-in
  factories are not checked. ([#333])

- Removed the `pymaging` factory alias of the `qr` script and the
  `PymagingImage` class. Use `qr --factory png` or `PngImage`.

- The tests are no longer installed with the package. They are still included in
  the source distribution.

- `save()` takes the image format from a file name's suffix when no `format`
  is given. With Pillow, `img.save("code.jpg")` writes a
  JPEG rather than a PNG named `code.jpg`, and `qr --output code.jpg` does the
  same; no suffix, or one Pillow doesn't know, still gives PNG. A suffix naming
  a format the factory can't write, such as `"code.pdf"` for `PngImage` or
  SVG factories, or `"code.svg"` for Pillow, raises `ValueError` rather than
  writing the wrong format under that name. Pass `format=` to keep the old
  behavior.

- `qr --factory-drawer` (now `--body`) with `--output` is now an error when the
  factory has no drawers, as it already was without `--output`. ([#449])

- `qr` reads its options with `argparse` rather than `optparse`, and turns
  down input it used to accept or act on oddly:

  - More than one data argument is an error, where every word but the first
    was dropped. Quote data with spaces: `qr "hello world"`.
  - With no data argument and stdin a terminal, `qr` exits with an error
    rather than waiting for input with no prompt.
  - Data from stdin loses one trailing newline (`\n` or `\r\n`), so
    `echo "$url" | qr` encodes the URL alone. Give the data as an argument to
    encode a newline at the end.
  - It won't write PNG or other binary image data to a terminal: use
    `--output` or redirect stdout. SVG and text are still printed.
  - `--micro` with `--rmqr` gives argparse's error for options which can't be
    used together, and errors show a one-line usage rather than the whole
    description.
  - `--text` (`--ascii`) with a `--factory` other than `text` is an error,
    where it was ignored.
  - The errors name the `qr` options rather than the library's arguments:
    `--box-size`, `--border` and `--mask-pattern` are checked by the script,
    as are the error correction levels and mask patterns a Micro QR or rMQR
    Code has, and the options a factory takes.

- `BaseImage` is now an abstract base class, so a factory which doesn't define
  `new_image()` and `save()` raises `TypeError` when it is made, rather than
  quietly making an image it can't save. `drawrect()` is no longer abstract, as
  a factory which draws in another way doesn't need it.

- Removed code which nothing used: the `qrcode.LUT` module (the error
  correction polynomials are worked out once each and kept instead),
  `BitBuffer.get()`, and the `transform` argument of
  `BaseImage.check_kind()`.

- PNG and Pillow images have a largest size, so that a `box_size` or `border`
  from untrusted input can't use up the memory. An image of more pixels than
  the factory's `max_pixels` raises `ValueError`. The default is 89,478,485
  (about 9,459 pixels square), the most that Pillow opens without a
  decompression bomb warning. For a larger image, set `max_pixels` on a
  subclass of the factory (`None` for no limit), or use an SVG factory, which
  has no limit.

- Text output and `get_matrix()` raise `ValueError` for more than a million
  modules, border included, which is a border of more than 411 around the
  largest QR code. The time and memory they take grow with the square of
  the border. For more text, set `max_modules` on a subclass of `TextImage`
  (`None` for no limit).

- `embedded_image_ratio` must be more than 0 and at most 1, and raises
  `ValueError` otherwise. A larger ratio used to scale the logo past the
  edges of the code, taking the memory of a much larger image.

**Deprecated:**

- `StyledPilImage` and the `"styled-pil"` factory shortcut. Use `PilImage`
  (`"pil"`), which now supports body shapes, eyes, color masks, and logos
  while keeping the fast 1-bit path for plain black and white codes.
  `StyledPilImage` and `"styled-pil"` remain available with a
  `DeprecationWarning` and retain their RGB default for plain codes.

- Use `body` and `eye` in place of `module_drawer` and `eye_drawer`.

- The `kind` argument of `save()`, `to_bytes()` and `to_data_uri()`. Use
  `format`, which every built-in factory now takes, as the second positional
  argument too: `img.save(stream, "PNG")` or `img.save(stream, format="PNG")`.
  `kind` still works, with a `DeprecationWarning`, and giving both with
  different values raises `ValueError`. The `kind` class attribute, a factory's
  default format, is unchanged.

- `to_string()` on SVG images. Use `str(img)` for the markup as text, or
  `to_bytes()` for the encoded document (with its XML declaration, for
  `SvgImage`). It still works, with a `DeprecationWarning`.

**Added:**

- `qr --output=-` writes to stdout, rather than to a file named `-`, `-o` is
  short for `--output`, and `qr --error-correction` takes a lowercase level too.

- `qr --qr-version` makes a given version rather than the smallest which fits:
  `1` to `40`, `M1` to `M4` (a Micro QR Code) or an rMQR name such as `R13x43`.
  `qr --eye` and `--eye-center` style the finder patterns, `qr --logo` puts an
  image in the middle (with error correction H unless another is given, and
  `--logo-ratio` for its size), and
  `qr --invert` swaps the blocks of text output. Warnings, such as that a logo
  may make the code hard to read, are shown as `qr: warning: ...`.

- `qr --body`, `qr --text` and `qr --no-optimize`, the new names of
  `--factory-drawer`, `--ascii` and `--optimize=0`. The old names still work,
  but are left out of the help.

- The `qr(1)` man page in `doc/qr.1` is made from the script's options
  (`just man`), with a test which fails when it is out of date.

- `body="soft"` draws modules as squares with slightly rounded exposed corners
  (`RoundedModuleDrawer(radius_ratio=0.5)` with Pillow), and `eye="soft"` gives
  the eyes matching corners. It works on PNG, Pillow and SVG images and as
  `qr --body=soft`.

- Micro QR Code (versions M1 to M4): `qrcode.MicroQRCode` is made in the same
  way as a `QRCode`, with `version` from 1 to 4, `error_correction` of `None`
  (the lowest level of the version used), L, M or Q, mask patterns 0 to 3 and
  a border of 2. `qrcode.make_micro()` is the shortcut, and `qr --micro` makes
  one from the command line. Module shapes (`body`) and `eye_center` style
  one as they do a QR Code, but not `eye`: scanners find a Micro QR Code by
  the outline of its one finder pattern.

- rMQR Code (Rectangular Micro QR Code, ISO/IEC 23941): `qrcode.RMQRCode` is
  made in the same way as a `QRCode`, with `version` the name of one of the 32
  versions (`"R7x43"` to `"R17x139"`), `error_correction` of M or H and a
  border of 2. With no version it fits the one with the smallest area to the
  data, or the least `"width"` with `strategy`, and `height` keeps it to
  versions of that many rows (a `version` of another height raises
  `ValueError`). `qrcode.make_rmqr()` is the
  shortcut, and `qr --rmqr` makes one from the command line (`--rows`
  sets its height). Every image
  factory draws the rectangle: a `QRCode` has `modules_height` and an image
  `modules_height` and `pixel_height` for its rows, which are the same as its
  columns for every other code. Module shapes (`body`), colors and
  `eye_center` style one, but `eye`, gradients, image masks and embedded
  images raise `ValueError`. Of `rmqr.VERSIONS`, only the `name`, `height` and
  `width` of each version are public.

- Kanji mode, for QR, Micro QR (M3 and M4) and rMQR Codes: add
  `QRData(data, mode=qrcode.util.MODE_KANJI)` with a `str` (encoded as Shift
  JIS) or Shift JIS bytes. Each character takes 13 bits rather than byte
  mode's 16. Kanji mode is never chosen automatically.

- PNG and all SVG factories accept `color_mask` for solid fills and horizontal,
  vertical, radial and square gradients without Pillow. A subclass of one of
  these masks works too, if it doesn't override how the mask paints.
- The built-in PNG writer accepts PNG artwork for logos and `ImageColorMask`
  without Pillow, including interlaced and 16-bit sources. It also takes a
  Pillow image. Images with artwork use 8-bit RGB or RGBA output.
- All SVG factories embed PNG, JPEG and SVG artwork as a centered logo or
  `ImageColorMask` without Pillow. Use a self-contained file for SVG artwork.

- The built-in PNG writer smooths body shapes and eyes by default without
  Pillow. Antialiased PNGs use 4 bits per pixel. Plain squares stay 1-bit.
  Use `image_factory="png", antialias=False` for the original two-color output.

- All seven `body` styles work with the built-in PNG writer, Pillow
  (`PilImage`), and all SVG factories, including fragments. SVG bars use one
  path per run. Pillow now centers gapped circles and defaults to the same 80%
  diameter as SVG. Use `GappedCircleModuleDrawer(size_ratio=0.9)` for the old
  size.

- Style whole finder patterns on PNG, Pillow and SVG images with
  `eye` and `eye_center`. Choose square, rounded, soft, squircle, leaf or bevel.
  The center matches the frame by default and also supports circle, cushion
  and extra-rounded.

- `--box-size`, `--border`, `--fill-color`, and `--back-color` options of the
  `qr` command, automatic `svg-path` selection for `.svg` `--output` files, and
  `svg-fill` and `svg-path-fill` factory aliases. (ashishdhillon
  in [#451], closes [#114])
- A `TextImage` factory (`"text"`) for the Unicode half-block output of
  `get_ascii()`, which it now renders, with `invert` and `tty` options. It
  saves UTF-8 text, so `to_bytes()` and `save("qr.txt")` work, and the `qr`
  command uses it for terminal output and `--text`, and picks it for a `.txt`
  `--output`. Other factories now refuse to save to a `.txt` path.
- `to_bytes()` and `to_data_uri()` on `BaseImage` (available on all image
  factories), plus `modules_count` on `BaseImage`.
- `qrcode.image` re-exports of built-in image factories (with lazy loading for
  `PilImage`). The `pil` factory now supports body shapes, eyes, color masks
  and logos while keeping the fast 1-bit path for plain black and white codes.
- `QRCode.get_matrix(border=...)` optional border parameter without mutating
  `self.border`.
- `qrcode/py.typed` PEP 561 marker and public type annotations.
- `warnings_for(qr)` on an image factory, for warnings which `make_image()`
  gives about the image, such as that it may be hard to read. PNG, Pillow and SVG
  factories warn when embedding a logo below error correction level H.
- `UserWarning` when accessing `.height` on `PilImage` or `StyledPilImage`
  (since `.height` returns pixels while `.width` returns QR modules).
- The built-in PNG and SVG factories now support `show()` and inline notebook
  previews without Pillow. `qrcode.run_example()` falls back to `print_ascii()`
  on headless systems or when a viewer reports a launch failure.

**Changed:**

- `qr --ascii --output` writes UTF-8 with LF line endings on all platforms
  (it wrote CRLF on Windows).

- Data is now split into numeric, alphanumeric and byte chunks in the way that
  takes the fewest bits, for the version it ends up in, rather than by looking
  for runs of at least 20 characters. Many codes come out smaller, and none
  larger; some come out the same size with different data chunks, and so look
  different. `optimize` (`--no-optimize` for the `qr` command) still turns this off
  when `0`. Any other number turns it on, as it no longer sets a minimum run
  length, and its default is now `True`. Pass `optimize=0` or your own `QRData`
  chunks to keep a particular encoding.

- `SvgPathImage` and `SvgPathFillImage` output is much smaller, about a seventh
  of the size for a typical code. The path now draws the outlines of the dark
  areas rather than a square for each module, in units of one module with a
  `transform="scale(...)"` for the `box_size`, and is filled with
  `fill-rule="evenodd"` whatever `QR_PATH_STYLE` says. The picture is the same,
  but the markup is not, so update anything which compares the SVG text or
  reads the path data. Module drawers other than the default
  `SvgPathSquareDrawer` still draw each module.

- Making a QR code is several times faster (around four times for a small code,
  and five to seven for the largest). This alone does not change the codes
  produced.

- An embedded image with an error correction level below `ERROR_CORRECT_H` now
  gives a warning instead of raising `ValueError`, as such codes are often still
  readable. (maribedran in [#418])

- `qrcode.util.lost_point()` now raises an error for a matrix holding anything
  other than `True`, `False`, `1` or `0`, where it used to return a meaningless
  score.

- `BitBuffer.put()` no longer calls `put_bit()` for each bit, so a subclass
  which overrides `put_bit()` should override `put()` too.

**Fixed:**

- `qr --output` to a missing folder or a directory gives an error, not a
  traceback.

- `qr` no longer fails to start under Cygwin, where it imported colorama, which
  is only installed on Windows. On Windows it now uses colorama's
  `just_fix_windows_console()`, so colorama 0.4.6 or later is required.

- Choosing the mask pattern now scores a 1:1:3:1:1 pattern once, as ISO/IEC
  18004 does, rather than twice when it has light modules on both sides, and
  counts the area past the edge of the symbol as light. Some codes now get a
  different mask pattern, and so look different, but are no more or less
  readable. Pass `mask_pattern` to `QRCode` to keep a particular one.
- Changing `error_correction` after `make()` now gives the code for the new
  level, rather than keeping the old level's data and version beside the new
  level's format bits.
- Optimizing data could make a larger code than not optimizing it, as runs of
  alphanumeric characters shorter than 20 beside digits were encoded as bytes.
  `"A" * 14 + "1" * 20 + "B"` gave version 3 instead of 2.
- An `error_correction` that isn't one of the `ERROR_CORRECT_*` constants now
  raises `ValueError`. `-1` used to hang `make()`, and other numbers gave an
  `IndexError`.
- Data which is too large for any QR code is turned down without splitting
  or encoding it first, which took time and memory in proportion to its size.
  The `DataOverflowError` then gives the least bits the data could take
  ("at least 80000 bits") rather than the exact number.
- SVG factories raise `ValueError` for a `tag`, an argument name or an
  `attrib` key which isn't an XML name. Without lxml such a name was written
  as it was given, so markup in one became markup in the image.
- Calling `best_mask_pattern()` left the matrix of the last mask it tried, so
  the next `get_matrix()` or image used that mask rather than the one chosen
  or set. This affected Micro QR Codes too. (mlu007 in [#455])
- Inverted text output with `border=0` ended in a solid stripe, as the unused
  lower half of its last line was drawn. (Wang Qifeng in [#454])

## 8.3.1 (17 December 2026)

- Fix changing `mask_pattern` after `make()` keeping the old code. (starkbbk in
  [#450])
- Fix `qr` ignoring `--factory-drawer` when writing to a file with `--output`.
  (aevumworks in [#449])
- Fix gradient color masks crashing with a transparent background.
- Fix copying a `PilImage` or `StyledPilImage` with `copy.copy()`, which
  recursed until it raised `RecursionError`.

## 8.3 (16 December 2026)

**Upgrade notes:**

- Dropped support for Python 3.9. Python 3.10 or later is now required. (hugovk
  in [#420])
- The same data may now produce a different looking code than 8.2 did, as mask
  evaluation now includes format info, version info, and the dark module per
  ISO 18004 §7.8.3.1. (Jaimeetxebarria in [#389])
- SVG output no longer uses the `svg:` prefix on any element, so fragments now
  start with a plain `<svg xmlns="...">`. The elements of the in-memory tree are
  no longer namespace-qualified, so search them by plain tag name, such as
  `rect`.
- The `tag_qname` attribute was removed from the SVG module drawers.
- With colors other than black on white, `SolidFillColorMask` subclasses which
  override `get_fg_pixel` no longer have it called.
- Embedded images now keep their aspect ratio instead of being stretched to a
  square. (Arjun220905 in [#446])
- `DataOverflowError` is now a subclass of `ValueError`.
- The hardcoded `id` attribute was removed from SVG elements, as it caused
  conflicts when embedding multiple QR codes in one document. (m000 in [#385])
- The misspelled `embeded_*` parameters, and importing PIL drawers from
  `qrcode.image.styles.moduledrawers`, still work but now emit deprecation
  warnings. Both will be removed in v9.0. (benjnicholls in [#349])

**Added:**

- `QRCode.get_ascii()` to return ASCII QR codes as strings. (NixMelon in [#437])
- `GappedCircleModuleDrawer` (PIL) to render QR code modules as non-contiguous
  circles. (BenwestGate in [#373])
- Running as a Python module:
  `python -m qrcode --output qrcode.png "hello world"` (stefansjs in [#400])
- `--mask-pattern` option for the `qr` script. (ChrisJr404 in [#433])

**Fixed:**

- Oversized data raised `ValueError: Invalid version (was 41, ...)` instead of
  `DataOverflowError`. The error now has a message, and the `qr` script exits
  with it instead of a traceback. (nssmd in [#425])
- `ValueError: glog(0)` when encoding zero-heavy data. ([#330])
- Thread safety issue in `bisect_left` usage. ([#421])
- Invalid characters in alphanumeric mode were silently mis-encoded; they now
  raise `ValueError`. (nssmd in [#425])
- A stale QR matrix after changing `version`. (malawadd in [#448])
- `QRCode.clear()` not fully resetting the instance. It now also forgets a
  version fitted to earlier data, while keeping one you set. (m000 in [#411])
- `get_matrix()` border rows sharing a single list. (binggao1230 in [#429])
- `make_image()` and `qr` raising `ModuleNotFoundError` when Pillow is not
  installed. (M-Colley in [#444])
- Saving a pure Python PNG to a `pathlib.Path`. (shguild in [#438])
- Image color masks crashing with non RGB images. (longint2 in [#447])
- `SolidFillColorMask` crashing with a transparent background, and color masks
  producing a blank image with a black background.
- Circles disappearing from path based SVG output with a small `size_ratio`.
  (bug-origin in [#442])
- SVG output not displaying when inlined in HTML, due to an `<svg:` prefix.
  (bartTC in [#412])
- `qr --ascii` being ignored with `--output`, which wrote a PNG instead.
  (apoorvdarshan in [#430], [#428])
- `UnicodeEncodeError` from `qr --ascii` when stdout or the locale can't encode
  the block characters, such as redirected output on Windows.

**Other:**

- `StyledPilImage` now warns that it ignores `fill_color` and `back_color`.
  ([#324])
- Faster `SolidFillColorMask`. (heitor in [#397])
- Migrated to PEP 621 `[project]` metadata. (hroncok in [#399])
- Added Python 3.14 support, and development now uses `uv` and `just`. (hugovk
  in [#420])
- Ruff rules and a code cleanup. (bartTC in [#408])
- Improved test coverage. (akx in [#315])

## 8.2 (01 May 2025)

- Optimize QRColorMask apply_mask method for enhanced performance
- Fix typos on StyledPilImage `embeded_*` parameters. The old parameters with
  the typos are still accepted for backward compatibility.

## 8.1 (02 April 2025)

- Added support for Python 3.13.

## 8.0 (27 September 2024)

- Added support for Python 3.11 and 3.12.
- Drop support for Python <=3.8.
- Change local development setup to use [Poetry](https://python-poetry.org).
- Testsuite and code quality checks are done through Github Actions.
- Code quality and formatting utilises [ruff](https://astral.sh/ruff).
- Removed `typing_extensions` as a dependency, as it's no longer required with
  having Python 3.9+ as a requirement.
- Only allow high error correction rate (`qrcode.ERROR_CORRECT_H`) when
  generating QR codes with embedded images to ensure content is readable.

## 7.4.2 (6 February 2023)

- Allow `pypng` factory to allow for saving to a string (like
  `qr.save("some_file.png")`) in addition to file-like objects.

## 7.4.1 (3 February 2023)

- Fix bad over-optimization in v7.4 that broke large QR codes. Thanks to
  mattiasj-axis!

## 7.4 (1 February 2023)

- Restructure the factory drawers, allowing different shapes in SVG image
  factories as well.
- Add a `--factory-drawer` option to the `qr` console script.
- Optimize the output for the `SVGPathImage` factory (more than 30% reduction in
  file sizes).
- Add a `pypng` image factory as a pure Python PNG solution. If `pillow` is
  *not* installed, then this becomes the default factory.
- The `pymaging` image factory has been removed, but its factory shortcut and
  the actual PymagingImage factory class now just link to the PyPNGImage
  factory.

## 7.3.1 (1 October 2021)

- Improvements for embedded image.

## 7.3 (19 August 2021)

- Skip color mask if QR is black and white

## 7.2 (19 July 2021)

- Add Styled PIL image factory, allowing different color masks and shapes in QR
  codes
- Small performance improvement
- Add check for border size parameter

## 7.1 (1 July 2021)

- Add `--ascii` parameter to command line interface allowing to output ascii
  when stdout is piped
- Add `--output` parameter to command line interface to specify output file
- Accept RGB tuples in `fill_color` and `back_color`
- Add `to_string` method to SVG images
- Replace inline styles with SVG attributes to avoid CSP issues
- Add Python 3.10 to supported versions

## 7.0 (29 June 2021)

- Drop Python < 3.6 support.

## 6.1 (14 January 2019)

- Fix short chunks of data not being optimized to the correct mode.
- Tests fixed for Python 3

## 6.0 (23 March 2018)

- Fix optimize length being ignored in `QRCode.add_data`.
- Better calculation of the best mask pattern and related optimizations. Big
  thanks to cryptogun!

## 5.3 (18 May 2016)

- Fix incomplete block table for QR version 15. Thanks Rodrigo Queiro for the
  report and Jacob Welsh for the investigation and fix.
- Avoid unnecessary dependency for non MS platforms, thanks to Noah Vesely.
- Make `BaseImage.get_image()` actually work.

## 5.2 (25 Jan 2016)

- Add `--error-correction` option to qr script.
- Fix script piping to stdout in Python 3 and reading non-UTF-8 characters in
  Python 3.
- Fix script piping in Windows.
- Add some useful behind-the-curtain methods for tinkerers.
- Fix terminal output when using Python 2.6
- Fix terminal output to display correctly on MS command line.

## 5.2.1

- Small fix to terminal output in Python 3 (and fix tests)

## 5.2.2

- Revert some terminal changes from 5.2 that broke Python 3's real life tty code
  generation and introduce a better way from Jacob Welsh.

## 5.1 (22 Oct 2014)

- Make `qr` script work in Windows. Thanks Ionel Cristian Mărieș
- Fixed `print_ascii` function in Python 3.
- Out-of-bounds code version numbers are handled more consistently with a
  `ValueError`.
- Much better test coverage (now only officially supporting Python 2.6+)

## 5.0 (17 Jun 2014)

- Speed optimizations.
- Change the output when using the `qr` script to use ASCII rather than just
  colors, better using the terminal real estate.
- Fix a bug in passing bytecode data directly when in Python 3.
- Substantial speed optimizations to best-fit algorithm (thanks Jacob Welsh!).
- Introduce a `print_ascii` method and use it as the default for the `qr` script
  rather than `print_tty`.

## 5.0.1

- Update version numbers correctly.

## 4.0 (4 Sep 2013)

- Made qrcode work on Python 2.4 - Thanks tcely. Note: officially, qrcode only
  supports 2.5+.
- Support pure-python PNG generation (via pymaging) for Python 2.6+ -- thanks
  Adam Wisniewski!
- SVG image generation now supports alternate sizing (the default box size of
  10 -- 1mm per rectangle).
- SVG path image generation allows cleaner SVG output by combining all QR rects
  into a single path. Thank you, Viktor Stískala.
- Added some extra simple SVG factories that fill the background white.

## 4.0.1

- Fix the pymaging backend not able to save the image to a buffer. Thanks ilj!

## 4.0.2

- Fix incorrect regex causing a comma to be considered part of the alphanumeric
  set.
- Switch to using setuptools for setup.py.

## 4.0.3

- Fix bad QR code generation due to the regex comma fix in version 4.0.2.

## 4.0.4

- Bad version number for previous hotfix release.

## 3.1 (12 Aug 2013)

- Important fixes for incorrect matches of the alphanumeric encoding mode.
  Previously, the pattern would match if a single line was alphanumeric only
  (even if others weren't). Also, the two characters `{` and `}` had snuck in as
  valid characters. Thanks to Eran Tromer for the report and fix.
- Optimized chunking -- if the parts of the data stream can be encoded more
  efficiently, the data will be split into chunks of the most efficient modes.

## 3.1.1

- Update change log to contain version 3.1 changes. :P
- Give the `qr` script an `--optimize` argument to control the chunk
  optimization setting.

## 3.0 (25 Jun 2013)

- Python 3 support.
- Add `QRCode.get_matrix`, an easy way to get the matrix array of a QR code
  including the border. Thanks Hugh Rawlinson.
- Add in a workaround so that Python 2.6 users can use SVG generation (they must
  install `lxml`).
- Some initial tests! And tox support (`pip install tox`) for testing across
  Python platforms.

## 2.7 (5 Mar 2013)

- Fix incorrect termination padding.

## 2.6 (2 Apr 2013)

- Fix the first four columns incorrectly shifted by one. Thanks to Josep
  Gómez-Suay for the report and fix.
- Fix strings within 4 bits of the QR version limit being incorrectly
  terminated. Thanks to zhjie231 for the report.

## 2.5 (12 Mar 2013)

- The PilImage wrapper is more transparent - you can use any methods or
  attributes available to the underlying PIL Image instance.
- Fixed the first column of the QR Code coming up empty! Thanks to BecoKo.

## 2.5.1

- Fix installation error on Windows.

## 2.4 (23 Apr 2012)

- Use a pluggable backend system for generating images, thanks to Branko Čibej!
  Comes with PIL and SVG backends built in.

## 2.4.1

- Fix a packaging issue

## 2.4.2

- Added a `show` method to the PIL image wrapper so the `run_example` function
  actually works.

## 2.3 (29 Jan 2012)

- When adding data, auto-select the more efficient encoding methods for numbers
  and alphanumeric data (KANJI still not supported).

## 2.3.1

- Encode unicode to utf-8 bytestrings when adding data to a QRCode.

## 2.2 (18 Jan 2012)

- Fixed tty output to work on both white and black backgrounds.
- Added `border` parameter to allow customizing of the number of boxes used to
  create the border of the QR code

## 2.1 (17 Jan 2012)

- Added a `qr` script which can be used to output a qr code to the tty using
  background colors, or to a file via a pipe.

[#114]: https://github.com/lincolnloop/python-qrcode/issues/114
[#315]: https://github.com/lincolnloop/python-qrcode/pull/315
[#324]: https://github.com/lincolnloop/python-qrcode/issues/324
[#330]: https://github.com/lincolnloop/python-qrcode/issues/330
[#333]: https://github.com/lincolnloop/python-qrcode/issues/333
[#349]: https://github.com/lincolnloop/python-qrcode/pull/349
[#373]: https://github.com/lincolnloop/python-qrcode/pull/373
[#385]: https://github.com/lincolnloop/python-qrcode/pull/385
[#389]: https://github.com/lincolnloop/python-qrcode/pull/389
[#397]: https://github.com/lincolnloop/python-qrcode/pull/397
[#399]: https://github.com/lincolnloop/python-qrcode/pull/399
[#400]: https://github.com/lincolnloop/python-qrcode/pull/400
[#408]: https://github.com/lincolnloop/python-qrcode/pull/408
[#411]: https://github.com/lincolnloop/python-qrcode/pull/411
[#412]: https://github.com/lincolnloop/python-qrcode/pull/412
[#418]: https://github.com/lincolnloop/python-qrcode/pull/418
[#420]: https://github.com/lincolnloop/python-qrcode/pull/420
[#421]: https://github.com/lincolnloop/python-qrcode/issues/421
[#425]: https://github.com/lincolnloop/python-qrcode/pull/425
[#428]: https://github.com/lincolnloop/python-qrcode/issues/428
[#429]: https://github.com/lincolnloop/python-qrcode/pull/429
[#430]: https://github.com/lincolnloop/python-qrcode/pull/430
[#433]: https://github.com/lincolnloop/python-qrcode/pull/433
[#437]: https://github.com/lincolnloop/python-qrcode/pull/437
[#438]: https://github.com/lincolnloop/python-qrcode/pull/438
[#442]: https://github.com/lincolnloop/python-qrcode/pull/442
[#444]: https://github.com/lincolnloop/python-qrcode/pull/444
[#446]: https://github.com/lincolnloop/python-qrcode/pull/446
[#447]: https://github.com/lincolnloop/python-qrcode/pull/447
[#448]: https://github.com/lincolnloop/python-qrcode/pull/448
[#449]: https://github.com/lincolnloop/python-qrcode/pull/449
[#450]: https://github.com/lincolnloop/python-qrcode/pull/450
[#451]: https://github.com/lincolnloop/python-qrcode/pull/451
[#454]: https://github.com/lincolnloop/python-qrcode/pull/454
[#455]: https://github.com/lincolnloop/python-qrcode/pull/455
[#458]: https://github.com/lincolnloop/python-qrcode/pull/458
[#460]: https://github.com/lincolnloop/python-qrcode/issues/460
[#461]: https://github.com/lincolnloop/python-qrcode/pull/461
[#462]: https://github.com/lincolnloop/python-qrcode/pull/462
[#463]: https://github.com/lincolnloop/python-qrcode/pull/463
[#464]: https://github.com/lincolnloop/python-qrcode/pull/464
[#465]: https://github.com/lincolnloop/python-qrcode/pull/465
[#466]: https://github.com/lincolnloop/python-qrcode/pull/466
[#467]: https://github.com/lincolnloop/python-qrcode/pull/467
[#468]: https://github.com/lincolnloop/python-qrcode/pull/468
[#469]: https://github.com/lincolnloop/python-qrcode/pull/469
[#470]: https://github.com/lincolnloop/python-qrcode/pull/470
[#471]: https://github.com/lincolnloop/python-qrcode/pull/471
[#472]: https://github.com/lincolnloop/python-qrcode/issues/472
[#474]: https://github.com/lincolnloop/python-qrcode/pull/474
[#475]: https://github.com/lincolnloop/python-qrcode/pull/475
[#476]: https://github.com/lincolnloop/python-qrcode/pull/476
[#477]: https://github.com/lincolnloop/python-qrcode/pull/477
[#478]: https://github.com/lincolnloop/python-qrcode/pull/478
[#479]: https://github.com/lincolnloop/python-qrcode/pull/479
[#480]: https://github.com/lincolnloop/python-qrcode/issues/480
[#481]: https://github.com/lincolnloop/python-qrcode/issues/481
[#482]: https://github.com/lincolnloop/python-qrcode/issues/482
[#483]: https://github.com/lincolnloop/python-qrcode/pull/483
[#484]: https://github.com/lincolnloop/python-qrcode/pull/484
[#485]: https://github.com/lincolnloop/python-qrcode/pull/485
[#486]: https://github.com/lincolnloop/python-qrcode/pull/486
[#487]: https://github.com/lincolnloop/python-qrcode/pull/487
[#488]: https://github.com/lincolnloop/python-qrcode/pull/488
[#489]: https://github.com/lincolnloop/python-qrcode/pull/489
[#490]: https://github.com/lincolnloop/python-qrcode/pull/490
[#492]: https://github.com/lincolnloop/python-qrcode/pull/492
[#493]: https://github.com/lincolnloop/python-qrcode/pull/493
[#494]: https://github.com/lincolnloop/python-qrcode/pull/494
[#495]: https://github.com/lincolnloop/python-qrcode/pull/495
[#496]: https://github.com/lincolnloop/python-qrcode/pull/496
[#507]: https://github.com/lincolnloop/python-qrcode/pull/507
[#508]: https://github.com/lincolnloop/python-qrcode/pull/508
[#509]: https://github.com/lincolnloop/python-qrcode/pull/509
