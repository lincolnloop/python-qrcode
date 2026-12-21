"""Compare bevel cuts in antialiased PNGs at half resolution.

uv run --isolated --no-project --python 3.13 --with zxing-cpp==3.2.2 --with pillow==13.0.0 --with pyzbar==0.1.9 python -m benchmarks.bevel_scans

Requires libzbar. CSV rows count exact payload matches across 12 synthetic
captures. Frame cuts apply to both edges of the outer ring. Compare a square
centre, a matching centre, and the original 18% centre independently.
"""

import csv
import io
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from unittest.mock import patch

import zxingcpp
from PIL import Image
from pyzbar.pyzbar import ZBarSymbol, decode

import qrcode
from qrcode.image.styles import eyes

CUTS = (0, 8, 10, 12, 15, 18)
ANGLES = (35, 40, 42, 43, 44, 45, 46, 47, 48, 50, 55)
PAYLOADS = [
    "https://example.com/p/" + sha256(str(i).encode()).hexdigest()[:11]
    for i in range(12)
]


def scan(box):
    # Use unique profile names so cached eye bitmaps cannot cross test cases.
    profiles = {f"cut{cut}": (cut / 100, 0) for cut in CUTS if cut}
    names = {cut: f"cut{cut}" if cut else "square" for cut in CUTS}
    counts = Counter()
    cases = [(frame, center) for frame in CUTS for center in sorted({0, frame, 18})]
    with (
        patch.dict(eyes._FRAME_PROFILES, profiles),
        patch.dict(eyes._CENTER_PROFILES, profiles),
    ):
        for payload in PAYLOADS:
            qr = qrcode.QRCode(image_factory="png", box_size=box, border=4)
            qr.add_data(payload)
            qr.make()
            expected = payload.encode()
            for frame, center in cases:
                raw = qr.make_image(
                    eye=names[frame], eye_center=names[center]
                ).to_bytes()
                image = Image.open(io.BytesIO(raw)).convert("L")
                small = image.resize((image.width // 2,) * 2, Image.Resampling.LANCZOS)
                for angle in ANGLES:
                    capture = small.rotate(
                        angle, Image.Resampling.BICUBIC, expand=True, fillcolor=255
                    )
                    zbar = any(
                        hit.data == expected
                        for hit in decode(capture, symbols=[ZBarSymbol.QRCODE])
                    )
                    zxing = any(
                        hit.bytes == expected
                        for hit in zxingcpp.read_barcodes(
                            capture, formats=zxingcpp.BarcodeFormat.QRCode
                        )
                    )
                    key = frame, center, angle
                    counts[key, "zbar"] += zbar
                    counts[key, "zxing"] += zxing
                    counts[key, "both"] += zbar and zxing
    return [
        (
            box,
            frame,
            center,
            angle,
            len(PAYLOADS),
            *(
                counts[(frame, center, angle), decoder]
                for decoder in ("zbar", "zxing", "both")
            ),
        )
        for frame, center in cases
        for angle in ANGLES
    ]


def main():
    writer = csv.writer(sys.stdout)
    writer.writerow(
        ("box", "frame", "center", "angle", "total", "zbar", "zxing", "both")
    )
    with ProcessPoolExecutor(max_workers=5) as pool:
        for rows in pool.map(scan, range(4, 17)):
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
