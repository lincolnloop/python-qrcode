<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "small-codes.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# Micro QR & rMQR

Two smaller relatives of the QR code for labels with little room: Micro QR is a small square, and rMQR is a strip. Both are made like a `QRCode`, with `MicroQRCode` and `RMQRCode`.
{ .qr-intro }

</div>

</div>

![A Micro QR Code above an rMQR Code](../assets/images/small-codes.png){ width="205" }

| | QR Code | Micro QR | rMQR |
| --- | --- | --- | --- |
| Shape | Square, 21 to 177 modules a side | Square, 11 to 17 a side | 7 to 17 rows by 27 to 139 columns |
| Finder patterns | Three | One | One, with a smaller one in the far corner |
| Quiet zone | 4 modules | 2 | 2 |
| Most data | 7,089 digits or 2,953 bytes | 35 digits or 15 bytes | 361 digits or 150 bytes |
| Error correction | L, M, Q, H | L, M, Q (M1 only detects errors) | M, H |

Choose Micro QR when a small square fits and the data is short, such as a part number or a serial. Choose rMQR for a long, low space, such as the edge of a ticket, a test tube or a label on a cable.

!!! warning "Check your scanners"
    Many phone camera apps read only regular QR codes. Test that the scanners that will read your labels support Micro QR or rMQR before you print them.

## Micro QR

```python
import qrcode

img = qrcode.make_micro("01234567")
img.save("micro.png")
```

![Micro QR Code](../assets/images/micro-qr.png)

With no `version`, it uses the smallest of the four versions, M1 to M4, that fits the data. With no `error_correction`, it uses the lowest level that version has, so short numbers can use M1, which detects errors but can't correct them. Pass `error_correction="M"` or `"Q"` for more protection, which rules out the versions without that level.

```python
qr = qrcode.MicroQRCode(error_correction="M")
qr.add_data("A1-2048")
qr.make()
print(qr.symbol_name)  # M3-M
```

M1 holds only digits and M2 no bytes, so letters and text need M2 or larger. The [API reference](../reference/api.md#qrcodemicroqrcode) lists what each version holds.

## rMQR

```python
import qrcode

img = qrcode.make_rmqr("https://github.com/lincolnloop/python-qrcode", height=11)
img.save("rmqr.png")
```

![rMQR Code](../assets/images/rmqr.png)

Its 32 versions are named by their rows and columns: `"R7x43"` is 7 rows of 43 modules. With no `version`, it uses the one with the smallest area that fits the data. To fit a label of a fixed height, pass `height` (`7`, `9`, `11`, `13`, `15` or `17`) and it uses the narrowest version of that height. Without a `height`, `strategy="width"` picks the narrowest version of any height rather than the smallest.

```python
qr = qrcode.RMQRCode(height=7)
qr.add_data("LOT 4471-B")
qr.make()
print(qr.symbol_name)  # R7x59-M
print(qr.modules_height, qr.modules_count)  # 7 59
```

The level is `"M"` (the default) or `"H"`, which holds about half as much. The [API reference](../reference/api.md#qrcodermqrcode) lists what each version holds.

## Styling

Module shapes (`body`), colors and center shapes (`eye_center`) work as they do on a [QR code](styling.md), and every output format draws them, including SVG and the terminal. Some options are refused with `ValueError`:

- `eye` and `eye_drawer`: scanners find both codes by the outline of their one finder pattern, so it keeps its square frame.
- Embedded logos, on rMQR: a logo would cover most of the rows of a symbol this low. On Micro QR a logo is allowed, but it warns whatever the level, since it covers part of the only copy of the format information.
- Gradients and image masks, on rMQR, for now. Use `fill_color` and `back_color`.

```python
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

img = qrcode.make_rmqr(
    "LOT 4471-B",
    image_factory="pil",
    body=RoundedModuleDrawer(),
    fill_color=(21, 52, 81),
)
```

## Command line

```bash
qr --micro "01234567" > micro.png
qr --rmqr --height=7 "LOT 4471-B" > rmqr.png
```

See [Command Line](../reference/cli.md) for `--error-correction` and the other options.
