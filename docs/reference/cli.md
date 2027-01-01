<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "cli.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Command Line

Installing `qrcode` adds the `qr` command. Pass data directly or pipe it into `qr`.
{ .qr-intro }

</div>

</div>

```bash
qr [OPTIONS] [data]
```

## Common usage

```bash
qr "https://example.com/"                      # print to the terminal
qr -o code.png "https://example.com/"          # save a PNG
qr -o code.svg "https://example.com/"          # save an SVG
echo "https://example.com/" | qr -o code.png   # read the data from a pipe
```

More for each format:

=== "PNG"

    ```bash
    # Write a PNG (recommended over '>' on Windows PowerShell)
    qr --output=hello.png "Hello world"

    # Custom colors and pixel size: (modules + 2 * border) * box_size
    qr --box-size=20 --border=4 --fill-color="#1d3557" --back-color=transparent --output=large.png "Hello world"

    # Rounded modules without Pillow
    qr --factory=png --body=rounded --output=rounded.png "Hello world"

    # Rounded eyes with round centers, and a logo (error correction defaults to H)
    qr --eye=rounded --eye-center=circle --logo=logo.png --output=branded.png "Hello world"

    # Use the built-in PNG writer even with Pillow installed
    qr --factory=png --output=pure.png "Hello world"
    ```

=== "SVG"

    ```bash
    # Compact single-path SVG (.svg infers --factory=svg-path automatically)
    qr --output=hello.svg "Hello world"

    # Colored SVG with gapped circular modules
    qr --body=gapped-circle --fill-color="#1d3557" --back-color="#f1faee" --output=dots.svg "Hello world"

    # SVG fragment (no XML declaration, ready to inline in HTML)
    qr --factory=svg-fragment "Hello world" > fragment.svg
    ```

=== "Stdin & text"

    ```bash
    # Read from stdin: one trailing newline, as echo adds, is left out
    echo "https://example.com" | qr --output=url.png

    # Save terminal art to a text file (.txt infers --factory=text automatically)
    qr --output=qr.txt "Hello world"

    # Force text output for non-.txt filenames or piped stdout
    qr --text --output=qr.art "Hello world"
    qr --text "Hello world" | cat
    ```

## Where output goes

In a terminal, `qr` prints Unicode blocks. Redirect output or use `--output` to write a file; `qr` won't write PNG or other binary image data to a terminal. The output filename's suffix picks the format: `.svg` writes SVG, `.txt` writes Unicode text, and with Pillow `.jpg`, `.webp`, `.gif` and so on write those formats. Redirected `stdout`, or a filename with no suffix (or one Pillow doesn't recognize), writes PNG; a suffix naming a format the selected factory can't write is an error.

## Options

<div class="option-table" markdown>

| Option | Description |
| --- | --- |
| `--factory=FACTORY` | Image factory shortcut (`pil`, `png`, `svg`, `svg-fill`, `svg-fragment`, `svg-path`, `svg-path-fill`, `text`) or full Python import path. Defaults to `pil` with Pillow installed, else `png`; to `text` in a terminal, with `--text` or for a `.txt` file; and to `svg-path` for a `.svg` file. |
| `--body=SHAPE`<br><small>Default: `square`</small> | [Body shape](../guides/styling.md#module-shapes) for `png`, `pil`, or any SVG factory: `square`, `circle`, `gapped-circle`, `gapped-square`, `rounded`, `soft`, `vertical-bars`, or `horizontal-bars`. Ignored for implicit text output (TTY, `--text`, `.txt`); rejected with `--factory=text`. |
| `--eye=STYLE`<br><small>Default: `square`</small> | [Eye](../guides/styling.md) frame style: `square`, `rounded`, `soft`, `squircle`, `leaf` or `bevel`. The center follows it unless `--eye-center` is given. An error with `--micro` or `--rmqr`, whose frames scanners find by their outline. |
| `--eye-center=STYLE`<br><small>Default: same as `--eye`</small> | Eye center style: any `--eye` style, or `circle`, `cushion` or `extra-rounded`. |
| `--alignment=STYLE`<br><small>Default: same as `--eye`</small> | [Alignment pattern](../guides/styling.md#alignment-patterns) style: any `--eye` style, or `body` to draw them with the data modules. An error with `--rmqr`, apart from `body`. |
| `--logo=PATH` | Put an image (PNG, or any format Pillow reads) in the middle of the code. Error correction defaults to `H`. An error with `--rmqr`. Ignored for implicit text output (TTY, `--text`, `.txt`); rejected with `--factory=text`. |
| `--logo-ratio=RATIO`<br><small>Default: `0.25`</small> | The logo's width as a fraction of the code's, without the border: more than `0`, at most `1`. A larger logo is harder to read. |
| `--micro` | Make a Micro QR Code (versions M1 to M4), which holds at most 35 digits or 15 bytes. The error correction level defaults to the lowest of the smallest version which fits (there is no `H`), the border to `2`, and the mask patterns are `0`–`3`. |
| `--rmqr` | Make an rMQR Code (Rectangular Micro QR Code), a strip from 7 to 17 modules high: the version with the smallest area which fits the data, which is at most 361 digits or 150 bytes. The error correction level is `M` or `H`, the border defaults to `2`, and there is one mask pattern. |
| `--rows=ROWS`<br><small>Default: any</small> | Make an rMQR Code with this many rows of modules (`7`, `9`, `11`, `13`, `15` or `17`): the smallest version of that height which fits the data. Implies `--rmqr`; an error with `--micro`. |
| `--qr-version=VERSION`<br><small>Default: smallest which fits</small> | Make this version rather than fitting one to the data: `1`–`40`, `M1`–`M4` for a Micro QR Code (implies `--micro`), or an rMQR version name such as `R13x43` (implies `--rmqr`). Data which doesn't fit is an error. |
| `--error-correction=LEVEL`<br><small>Default: `M`</small> | Error correction level, in either case: `L` (7%), `M` (15%), `Q` (25%), `H` (30%). A Micro QR Code has no `H`, and an rMQR Code only `M` and `H`. Defaults to `H` with `--logo`, and to the lowest the version has with `--micro`. |
| `--box-size=SIZE`<br><small>Default: `10`</small> | Module size in pixels (or SVG `viewBox` units). Ignored for text output. |
| `--border=BOXES`<br><small>Default: `4`</small> | Border thickness in modules (spec minimum is `4`, or `2` for a Micro QR Code or an rMQR Code). Defaults to `2` with `--micro` or `--rmqr`. |
| `--mask-pattern=PATTERN`<br><small>Default: best-scoring</small> | Pin mask pattern `0`–`7` (`0`–`3` with `--micro`) instead of choosing the best-scoring pattern. An rMQR Code has only one, so this is an error with `--rmqr`. |
| `--fill-color=COLOR`<br><small>Default: set by the factory</small> | Foreground color for the QR modules (e.g. `black`, `#1d3557`). Ignored for implicit text output (TTY, `--text`, `.txt`); rejected with `--factory=text`. |
| `--back-color=COLOR`<br><small>Default: set by the factory</small> | Background color (e.g. `white`, `transparent`, `#f1faee`). Ignored for implicit text output (TTY, `--text`, `.txt`); rejected with `--factory=text`. |
| `--eye-color=COLOR`<br><small>Default: same as the rest</small> | An opaque color for the large corner squares, the eyes. Ignored for implicit text output (TTY, `--text`, `.txt`); rejected with `--factory=text`. |
| `--no-optimize` | Encode data as a single chunk rather than optimal numeric/alphanumeric/byte chunks. |
| `--text` | Write Unicode block art even when `stdout` is redirected or `--output` is set, whatever its suffix. An error with any `--factory` but `text`. |
| `--invert` | Swap the solid and empty blocks of text output, for light text on a dark background. Terminal output is always light on dark. |
| `-o PATH`<br>`--output=PATH`<br><small>Default: `stdout`</small> | Write output directly to a file instead of `stdout` (`-` is `stdout`). A `.svg` suffix selects `svg-path`, and a `.txt` suffix `text`, automatically unless `--factory` or `--text` is given. With Pillow, other suffixes pick that format; a suffix the factory can't write is an error. |
| `--version` | Print installed `qrcode` version and exit. |
| `-h`<br>`--help` | Show help message and exit. |

</div>

The 8.x names `--factory-drawer`, `--ascii` and `--optimize=0` still work, but are left out of the help. The source repository's `doc/qr.1` is a `qr(1)` man page of the same options, made from them with `just man`. pip doesn't install it, but a package for a system can.

## Data and options from elsewhere

Give the data as one argument, quoted if it has spaces (`qr "hello world"`), or pipe it in. Piped data loses one trailing newline (`\n` or `\r\n`), such as `echo` adds; to encode one, give the data as an argument. Put `--` before data which a script passes on, or pipe the data in. Data which starts with a dash is otherwise read as an option, such as `--output`:

```bash
qr --output=code.png -- "$data"
printf '%s' "$data" | qr --output=code.png
```

`--factory` imports the module of a full path, so only give it a path which you trust. `python -m qrcode` also finds modules in the current directory, as `python -m` always does, so use `qr` in a directory whose files you don't trust.
