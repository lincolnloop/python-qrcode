# CLI Reference (`qr`)

Installing `qrcode` provides the `qr` command-line tool.

```bash
qr [OPTIONS] [data]
```

Data can be passed as a positional argument or piped via `stdin`.

- **Interactive terminal (`stdout` is a TTY)**: renders Unicode block art directly to the terminal.
- **Redirected / piped or `--output`**: writes an image (PNG by default).

---

## Options

| Option | Default | Description |
| --- | --- | --- |
| `--factory=FACTORY` | `pil` or `png` | Image factory shortcut (`pil`, `png`, `svg`, `svg-fragment`, `svg-path`) or full Python import path. |
| `--factory-drawer=DRAWER` | *(factory default)* | Alternate drawer alias for factories that support them. For `svg` and `svg-path`: `circle`, `gapped-circle`, `gapped-square`. |
| `--error-correction=LEVEL` | `M` | Error correction level: `L` (7%), `M` (15%), `Q` (25%), `H` (30%). |
| `--box-size=SIZE` | `10` | Module size in pixels (or SVG `viewBox` units). Ignored for terminal output. |
| `--border=BOXES` | `4` | Border thickness in modules (spec minimum is `4`). |
| `--mask-pattern=PATTERN` | *(auto)* | Pin mask pattern `0`–`7` instead of choosing the lowest-penalty pattern. |
| `--optimize=OPTIMIZE` | *(on)* | Pass `0` to encode data as a single chunk rather than optimal numeric/alphanumeric/byte chunks. Any non-zero integer enables optimization. |
| `--ascii` | `false` | Force Unicode ASCII output even when `stdout` is redirected or `--output` is set. |
| `--output=PATH` | `stdout` | Write output directly to a file instead of `stdout`. |
| `--version` | — | Print installed `qrcode` version and exit. |
| `-h`, `--help` | — | Show help message and exit. |

---

## Recipes

=== "PNG"

    ```bash
    # Write a PNG (recommended over '>' on Windows PowerShell)
    qr --output=hello.png "Hello world"

    # Custom pixel size: (modules + 2 * border) * box_size
    qr --box-size=20 --border=2 --output=large.png "Hello world"

    # Force pure Python PNG even when Pillow is installed
    qr --factory=png --output=pure.png "Hello world"
    ```

=== "SVG"

    ```bash
    # Compact single-path SVG (recommended)
    qr --factory=svg-path --output=hello.svg "Hello world"

    # Styled SVG with gapped circular modules
    qr --factory=svg-path --factory-drawer=gapped-circle --output=dots.svg "Hello world"

    # SVG fragment (no XML declaration, ready to inline in HTML)
    qr --factory=svg-fragment "Hello world" > fragment.svg
    ```

=== "Stdin & ASCII"

    ```bash
    # Read from stdin
    echo -n "https://example.com" | qr --output=url.png

    # Save terminal art to a text file
    qr --ascii --output=qr.txt "Hello world"
    ```
