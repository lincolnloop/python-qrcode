<div class="atelier-page-head" markdown>

<div class="atelier-art atelier-page-head__art" aria-hidden="true">
--8<-- "facts.svg"
</div>

<div class="atelier-page-head__copy" markdown>

# How QR Codes Work

Every square in a QR code has a job. This page shows what each part does and what python-qrcode decides for you. All the pictures and numbers on it come from the library itself.
{ .qr-intro }

</div>

</div>

![The parts of a version 2 QR code](../assets/images/facts/anatomy-light.svg#only-light){ .qrf-anatomy }
![The parts of a version 2 QR code](../assets/images/facts/anatomy-dark.svg#only-dark){ .qrf-anatomy }

Denso Wave invented QR codes in 1994 to track car parts on Toyota's production lines. "QR" stands for "Quick Response", because they were designed to be read fast.

## Finding the code

<div class="qrf-split" markdown>

<div class="qrf-ratio" aria-label="Dark and light runs in a 1, 1, 3, 1, 1 ratio">
<span style="--n:1"></span><span class="light" style="--n:1"></span><span style="--n:3"></span><span class="light" style="--n:1"></span><span style="--n:1"></span>
<b style="--n:1">1</b><b style="--n:1">1</b><b style="--n:3">3</b><b style="--n:1">1</b><b style="--n:1">1</b>
</div>

<div markdown>

A line through the middle of a finder pattern, in any direction, crosses dark and light runs in a **1 : 1 : 3 : 1 : 1** ratio. Scanners look for that ratio to find the code at any angle and size.

There are only three finders. The empty fourth corner tells the scanner which way up the code is.

</div>

</div>

The spec also asks for a blank margin, the *quiet zone*, at least 4 modules wide. It shows the scanner where the code ends. That's why `border=4` is the default.

## Forty sizes

A code's size is its *version*. Version 1 is 21 × 21 modules, and each version adds 4 modules to each side. These four are drawn at the same module size:

<div class="qrf-scale qrf-sizes">
<figure style="--n:25"><img src="../assets/images/facts/version-1.svg" alt="Version 1 code"><figcaption><b>1</b><small>21 × 21</small></figcaption></figure>
<figure style="--n:61"><img src="../assets/images/facts/version-10.svg" alt="Version 10 code"><figcaption><b>10</b><small>57 × 57</small></figcaption></figure>
<figure style="--n:121"><img src="../assets/images/facts/version-25.svg" alt="Version 25 code"><figcaption><b>25</b><small>117 × 117</small></figcaption></figure>
<figure style="--n:181"><img src="../assets/images/facts/version-40.svg" alt="Version 40 code"><figcaption><b>40</b><small>177 × 177</small></figcaption></figure>
</div>

python-qrcode picks the smallest version your data fits in. Version 40 holds the most:

<div class="qrf-bars">
<div class="qrf-bar" style="--w:100%"><span>Digits</span><i></i><b>7,089</b></div>
<div class="qrf-bar" style="--w:60.6%"><span>Uppercase and digits</span><i></i><b>4,296</b></div>
<div class="qrf-bar" style="--w:41.7%"><span>Any bytes</span><i></i><b>2,953</b></div>
</div>

These are character counts at error correction level L. More than that raises `DataOverflowError`.

```python
import qrcode

qr = qrcode.QRCode()
qr.add_data("https://github.com/lincolnloop/python-qrcode")
qr.make()
print(qr.version, qr.modules_count)  # 4 33
```

## Fewer bits per character

The fewer characters a mode allows, the fewer bits each character takes:

<div class="qrf-bars">
<div class="qrf-bar" style="--w:25.6%"><span>Numeric <small>0–9</small></span><i></i><b>3⅓</b></div>
<div class="qrf-bar" style="--w:42.3%"><span>Alphanumeric <small>0–9 A–Z space $%*+-./:</small></span><i></i><b>5½</b></div>
<div class="qrf-bar" style="--w:61.5%"><span>Byte <small>anything</small></span><i></i><b>8</b></div>
<div class="qrf-bar" style="--w:100%"><span>Kanji <small>Shift JIS</small></span><i></i><b>13</b></div>
</div>

Kanji's 13 bits are for a character that would take 16 bits in byte mode.

### Shouting saves space

Alphanumeric mode has no lowercase letters, so the same URL in uppercase makes a smaller code:

<div class="qrf-scale qrf-pair">
<figure style="--n:33"><img src="../assets/images/facts/case-lower.svg" alt="Lowercase URL, version 3"><figcaption><b>Version 3</b><code>https://example.com/menu/today</code></figcaption></figure>
<figure style="--n:29"><img src="../assets/images/facts/case-upper.svg" alt="Uppercase URL, version 2"><figcaption><b>Version 2</b><code>HTTPS://EXAMPLE.COM/MENU/TODAY</code></figcaption></figure>
</div>

The scheme and domain of a URL aren't case-sensitive, but the path can be. Check that your server accepts the uppercase path first.

### Switching modes mid-code

One code can change modes partway through. python-qrcode splits your data wherever that saves bits. Here's `Tracking: 9400111899223334445566` measured against the room in a version 2 code:

<div class="qrf-bits" style="--max:268">
<div class="qrf-limit" style="--at:224"><span>Version 2 holds 224 bits</span></div>
<div class="qrf-track"><span class="byte" style="--b:92"><code>Tracking: </code>byte, 92 bits</span><span class="num" style="--b:88">digits as numeric, 88 bits</span></div>
<div class="qrf-track"><span class="byte over" style="--b:268">all as byte, 268 bits: needs version 3</span></div>
</div>

Each segment's bits include a 4-bit mode and its length. Pass `optimize=False` to `add_data()` to keep everything in one chunk.

## Surviving damage

QR codes use Reed–Solomon error correction, the same family of codes used on CDs and by the Voyager probes. You choose how much of the code goes to recovery data. Same URL, same module size:

<div class="qrf-scale qrf-levels">
<figure style="--n:33"><img src="../assets/images/facts/ec-l.svg" alt="Level L, version 3"><figcaption><b>L</b><i style="--p:7"></i>7% recoverable</figcaption></figure>
<figure style="--n:37"><img src="../assets/images/facts/ec-m.svg" alt="Level M, version 4"><figcaption><b>M</b><i style="--p:15"></i>15%, the default</figcaption></figure>
<figure style="--n:37"><img src="../assets/images/facts/ec-q.svg" alt="Level Q, version 4"><figcaption><b>Q</b><i style="--p:25"></i>25%</figcaption></figure>
<figure style="--n:41"><img src="../assets/images/facts/ec-h.svg" alt="Level H, version 5"><figcaption><b>H</b><i style="--p:30"></i>30%</figcaption></figure>
</div>

```python
img = qrcode.make("https://github.com/lincolnloop/python-qrcode", error_correction="H")
```

### Two modules name the level

The scanner learns the level from just two modules, in row 8 under the top left finder. The same pair is copied beside the bottom left finder. They read the same whatever the data or mask:

<div class="qrf-scale qrf-corners">
<figure style="--n:1"><img src="../assets/images/facts/level-l.svg" alt="Level L: both modules dark"><figcaption><b>L</b>Dark, dark</figcaption></figure>
<figure style="--n:1"><img src="../assets/images/facts/level-m.svg" alt="Level M: dark then light"><figcaption><b>M</b>Dark, light</figcaption></figure>
<figure style="--n:1"><img src="../assets/images/facts/level-q.svg" alt="Level Q: light then dark"><figcaption><b>Q</b>Light, dark</figcaption></figure>
<figure style="--n:1"><img src="../assets/images/facts/level-h.svg" alt="Level H: both modules light"><figcaption><b>H</b>Light, light</figcaption></figure>
</div>

In the spec M is `00` and L is `01`. The 15 bits of format information are XORed with a fixed pattern before they're drawn, so they can never be all light, and that flips L and M to the pairs above. The other 13 bits hold the mask number and a check code, so a scanner reads all 15 together and can fix a damaged module.

Error correction is what lets a [logo](styling.md#embedded-logos) cover the middle of a code: the scanner treats the hidden modules as damage and rebuilds them. Use level `H` and keep the logo small, since everything the logo covers is recovery that dirt, glare or a crease can't use.

## Eight masks, one winner

Data can happen to form solid blocks or shapes that look like a finder, and both confuse scanners. So the encoder flips modules with one of 8 fixed *mask patterns*, and the scanner flips them back.

python-qrcode tries all 8 and scores each with the spec's penalty rules. The lowest score wins:

<div class="qrf-masks">
<figure style="--s:1639"><img src="../assets/images/facts/mask-0.svg" alt="Mask 0"><figcaption>Mask 0<i></i><b>1,639</b></figcaption></figure>
<figure style="--s:1630"><img src="../assets/images/facts/mask-1.svg" alt="Mask 1"><figcaption>Mask 1<i></i><b>1,630</b></figcaption></figure>
<figure style="--s:1446"><img src="../assets/images/facts/mask-2.svg" alt="Mask 2"><figcaption>Mask 2<i></i><b>1,446</b></figcaption></figure>
<figure style="--s:1495"><img src="../assets/images/facts/mask-3.svg" alt="Mask 3"><figcaption>Mask 3<i></i><b>1,495</b></figcaption></figure>
<figure class="win" style="--s:1425"><img src="../assets/images/facts/mask-4.svg" alt="Mask 4, chosen"><figcaption>Mask 4, chosen<i></i><b>1,425</b></figcaption></figure>
<figure style="--s:1536"><img src="../assets/images/facts/mask-5.svg" alt="Mask 5"><figcaption>Mask 5<i></i><b>1,536</b></figcaption></figure>
<figure style="--s:1496"><img src="../assets/images/facts/mask-6.svg" alt="Mask 6"><figcaption>Mask 6<i></i><b>1,496</b></figcaption></figure>
<figure style="--s:1540"><img src="../assets/images/facts/mask-7.svg" alt="Mask 7"><figcaption>Mask 7<i></i><b>1,540</b></figcaption></figure>
</div>

The mask number is stored in the format information, twice, so one damaged copy doesn't stop the scan. To force a mask, pass `mask_pattern`:

```python
img = qrcode.make("https://github.com/lincolnloop/python-qrcode", mask_pattern=0)
```

## Why styled codes still scan

A scanner reads each module from near its center, so the shape of a module matters much less than its color. That's why [round and gapped modules](styling.md#module-shapes) work.

Contrast matters more than color. Dark modules on a light background are safest. Light-on-dark codes, low-contrast pairs and busy image backgrounds fail on some scanners, so try styled codes on a few phones before you print them.

## Smaller relatives

Micro QR is a cut-down format for tiny labels. It has one finder pattern instead of three and needs a quiet zone of only 2 modules. Its four sizes, M1 to M4, run from 11×11 to 17×17 modules. M4 holds at most 35 digits or 15 bytes, and there's no level H. python-qrcode makes it with `MicroQRCode`:

```python
import qrcode

qr = qrcode.MicroQRCode()
qr.add_data("01234567")
img = qr.make_image()
```

From the command line, pass `--micro`.

rMQR (Rectangular Micro QR) is a strip for narrow spaces, such as the edge of a ticket or a label on a cable. It has one finder pattern, a smaller one in the opposite corner, and the same quiet zone of 2 modules. Its 32 sizes run from 7 to 17 modules high and 27 to 139 wide, each named by its rows and columns: R7x43 is 7 rows of 43. The largest, R17x139, holds at most 361 digits or 150 bytes. There are only two error correction levels, M and H. python-qrcode makes it with `RMQRCode`, which picks the size with the smallest area unless you give it a `version` or a `height`:

```python
import qrcode

qr = qrcode.RMQRCode(height=7)
qr.add_data("01234567")
img = qr.make_image()
```

From the command line, pass `--rmqr`.
