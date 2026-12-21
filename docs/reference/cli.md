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

In a terminal, `qr` prints Unicode blocks. Redirect output or use `--output` to write a file. The output filename's suffix picks the format: `.svg` writes SVG, `.txt` writes Unicode text, and with Pillow `.jpg`, `.webp`, `.gif` and so on write those formats. Redirected `stdout`, or a filename with no suffix (or one Pillow doesn't recognize), writes PNG; a suffix naming a format the selected factory can't write is an error.

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--factory=FACTORY` | `pil` or `png` *(`text` for TTY `stdout`, `--ascii`, or `.txt` `--output`; `svg-path` for `.svg` `--output`)* | Image factory shortcut (`pil`, `png`, `svg`, `svg-fill`, `svg-fragment`, `svg-path`, `svg-path-fill`, `text`) or full Python import path. |
| `--factory-drawer=DRAWER` | `square` | [Body shape](../guides/styling.md#module-shapes) for `png`, `pil`, or any SVG factory: `square`, `circle`, `gapped-circle`, `gapped-square`, `rounded`, `vertical-bars`, or `horizontal-bars`. Ignored for implicit text output (TTY, `--ascii`, `.txt`); rejected with `--factory=text`. |
| `--micro` | `false` | Make a Micro QR Code (versions M1 to M4), which holds at most 35 digits or 15 bytes. The error correction level defaults to the lowest of the smallest version which fits (there is no `H`), the border to `2`, and the mask patterns are `0`–`3`. |
| `--rmqr` | `false` | Make an rMQR Code (Rectangular Micro QR Code), a strip from 7 to 17 modules high: the version with the smallest area which fits the data, which is at most 361 digits or 150 bytes. The error correction level is `M` or `H`, the border defaults to `2`, and there is one mask pattern. |
| `--height=ROWS` | *(any)* | With `--rmqr`, the rows of modules (`7`, `9`, `11`, `13`, `15` or `17`) of the version, which is then the smallest of that height which fits the data. An error without `--rmqr`. |
| `--error-correction=LEVEL` | `M` *(the lowest the version has, with `--micro`)* | Error correction level: `L` (7%), `M` (15%), `Q` (25%), `H` (30%). A Micro QR Code has no `H`, and an rMQR Code only `M` and `H`. |
| `--box-size=SIZE` | `10` | Module size in pixels (or SVG `viewBox` units). Ignored for text output. |
| `--border=BOXES` | `4` *(`2` with `--micro` or `--rmqr`)* | Border thickness in modules (spec minimum is `4`, or `2` for a Micro QR Code or an rMQR Code). |
| `--mask-pattern=PATTERN` | *(auto)* | Pin mask pattern `0`–`7` (`0`–`3` with `--micro`) instead of choosing the best-scoring pattern. An rMQR Code has only one, so this is an error with `--rmqr`. |
| `--fill-color=COLOR` | *(factory default)* | Foreground color for the QR modules (e.g. `black`, `#1d3557`). Ignored for implicit text output (TTY, `--ascii`, `.txt`); rejected with `--factory=text`. |
| `--back-color=COLOR` | *(factory default)* | Background color (e.g. `white`, `transparent`, `#f1faee`). Ignored for implicit text output (TTY, `--ascii`, `.txt`); rejected with `--factory=text`. |
| `--optimize=OPTIMIZE` | *(on)* | Pass `0` to encode data as a single chunk rather than optimal numeric/alphanumeric/byte chunks. Any non-zero integer enables optimization. |
| `--ascii` | `false` | Force Unicode block output even when `stdout` is redirected or `--output` is set (ignored if `--factory` is explicitly specified). |
| `--output=PATH` | `stdout` | Write output directly to a file instead of `stdout`. A `.svg` suffix selects `svg-path`, and a `.txt` suffix `text`, automatically unless `--factory` or `--ascii` is given. With Pillow, other suffixes pick that format; a suffix the factory can't write is an error. |
| `--version` | — | Print installed `qrcode` version and exit. |
| `-h`, `--help` | — | Show help message and exit. |

## Data and options from elsewhere

Put `--` before data which a script passes on, or pipe the data in. Data which starts with a dash is otherwise read as an option, such as `--output`:

```bash
qr --output=code.png -- "$data"
printf '%s' "$data" | qr --output=code.png
```

`--factory` imports the module of a full path, so only give it a path which you trust. `python -m qrcode` also finds modules in the current directory, as `python -m` always does, so use `qr` in a directory whose files you don't trust.

## Recipes

=== "PNG"

    ```bash
    # Write a PNG (recommended over '>' on Windows PowerShell)
    qr --output=hello.png "Hello world"

    # Custom colors and pixel size: (modules + 2 * border) * box_size
    qr --box-size=20 --border=4 --fill-color="#1d3557" --back-color=transparent --output=large.png "Hello world"

    # Rounded modules without Pillow
    qr --factory=png --factory-drawer=rounded --output=rounded.png "Hello world"

    # Use the built-in PNG writer even with Pillow installed
    qr --factory=png --output=pure.png "Hello world"
    ```

=== "SVG"

    ```bash
    # Compact single-path SVG (.svg infers --factory=svg-path automatically)
    qr --output=hello.svg "Hello world"

    # Colored SVG with gapped circular modules
    qr --factory-drawer=gapped-circle --fill-color="#1d3557" --back-color="#f1faee" --output=dots.svg "Hello world"

    # SVG fragment (no XML declaration, ready to inline in HTML)
    qr --factory=svg-fragment "Hello world" > fragment.svg
    ```

=== "Stdin & ASCII"

    ```bash
    # Read from stdin
    echo -n "https://example.com" | qr --output=url.png

    # Save terminal art to a text file (.txt infers --factory=text automatically)
    qr --output=qr.txt "Hello world"

    # Force text output for non-.txt filenames or piped stdout
    qr --ascii --output=qr.art "Hello world"
    qr --ascii "Hello world" | cat
    ```
