"""Compare finder or body styles on identical matrices with ZBar and ZXing-C++.

Run from the repository root with libzbar and rsvg-convert installed:
uv run --isolated --no-project --python 3.13 --with zxing-cpp==3.2.2 --with pillow==13.0.0 --with pyzbar==0.1.9 python -m benchmarks.eye_scans

Add --body to compare all body styles with square eyes.
Each capture is a synthetic grayscale image. Success requires an exact payload
match. Rates describe these transforms, not camera performance.
"""

# ruff: noqa: T201, S603
import argparse
import io
import shutil
import subprocess
from collections import Counter
from hashlib import sha256

import zxingcpp
from PIL import Image, ImageFilter
from pyzbar.pyzbar import ZBarSymbol, decode

import qrcode
from qrcode.image.styles.body import BODY_SHAPES

FRAMES = ("rounded", "squircle", "leaf", "bevel")
STYLES = {
    "square": {},
    **{style: {"eye": style} for style in FRAMES},
    **{f"{style}-square": {"eye": style, "eye_center": "square"} for style in FRAMES},
    **{
        f"square-{style}": {"eye_center": style}
        for style in (*FRAMES, "circle", "cushion", "extra-rounded")
    },
    "rounded-circle": {"eye": "rounded", "eye_center": "circle"},
}


def captures(image):
    yield "clean", image
    small = image.resize((image.width // 2,) * 2, Image.Resampling.LANCZOS)
    yield "small", small
    yield "blur", small.filter(ImageFilter.GaussianBlur(0.8))
    for angle in (5, 12, 25, 45):
        yield (
            f"{angle}deg",
            small.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor=255),
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--body", action="store_true", help="compare body styles")
    args = parser.parse_args()
    styles = {name: {"body": name} for name in BODY_SHAPES} if args.body else STYLES
    factories = ["png", "styled-pil", "svg-path-fill"]
    if args.body:
        factories.append("svg-fill")
    rsvg = shutil.which("rsvg-convert")
    if not rsvg:
        raise SystemExit("Install rsvg-convert to rasterize SVGs")
    for factory in factories:
        counts = Counter()
        for i in range(12):
            data = "https://example.com/p/" + sha256(str(i).encode()).hexdigest()[:11]
            qr = qrcode.QRCode(box_size=10, border=4)
            qr.add_data(data)
            qr.make()
            for name, options in styles.items():
                raw = qr.make_image(image_factory=factory, **options).to_bytes()
                if factory.startswith("svg"):
                    raw = subprocess.check_output([rsvg], input=raw)
                image = Image.open(io.BytesIO(raw)).convert("L")
                for condition, capture in captures(image):
                    zbar = any(
                        hit.data == data.encode()
                        for hit in decode(capture, symbols=[ZBarSymbol.QRCODE])
                    )
                    zxing = any(
                        hit.bytes == data.encode()
                        for hit in zxingcpp.read_barcodes(
                            capture, formats=zxingcpp.BarcodeFormat.QRCode
                        )
                    )
                    counts[name, condition, "total"] += 1
                    counts[name, condition, "zbar"] += zbar
                    counts[name, condition, "zxing"] += zxing
                    counts[name, condition, "both"] += zbar and zxing
        conditions = list(dict.fromkeys(key[1] for key in counts))
        print(factory, "decoder", *conditions, "sum")
        for name in styles:
            for decoder in ("total", "zbar", "zxing", "both"):
                values = [counts[name, condition, decoder] for condition in conditions]
                print(name, decoder, *values, sum(values))


if __name__ == "__main__":
    main()
