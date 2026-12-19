"""Scan antialiased PNG eye profiles at half resolution. Requires libzbar.

uv run --isolated --no-project --python 3.13 --with zxing-cpp==3.2.2 --with pillow==13.0.0 --with pyzbar==0.1.9 python -m benchmarks.eye_geometry > eye-geometry.csv

Use the same matrices and transforms as bevel_scans, every 5 degrees from
0 to 90 inclusive. The value is the handle length for squircle and the
fractional corner radius (cut for bevel) otherwise. Success requires the
original payload. Each process restores the production profiles after use.
"""

import csv
import io
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from itertools import product
from unittest.mock import patch

import zxingcpp
from PIL import Image
from pyzbar.pyzbar import ZBarSymbol, decode

import qrcode
from benchmarks.bevel_scans import PAYLOADS
from qrcode.image.styles import eyes

PROFILES = {
    "square": (0,),
    "bevel": (0.12,),
    "leaf": (0.20, 0.25, 0.30, 0.35, 0.40),
    "squircle": (0.85, 0.90, 0.91, 0.95, 1.00),
    "rounded": (0.15, 0.18, 0.20, 0.22, 0.25),
}
ANGLES = range(0, 91, 5)
BOXES = range(4, 17)


@contextmanager
def profile(frame, value):
    # Keep the real style name: leaf's diagonal points depend on it.
    radius, handle = eyes._FRAME_PROFILES[frame]
    geometry = (radius, value) if frame == "squircle" else (value, handle)
    override = {frame: geometry}
    # The raster cache keys include style names but not their parameters.
    eyes._eye_rows.cache_clear()
    try:
        with (
            patch.dict(eyes._FRAME_PROFILES, override),
            patch.dict(eyes._CENTER_PROFILES, override),
        ):
            yield
    finally:
        eyes._eye_rows.cache_clear()


def scan(case):
    box, frame, value = case
    centers = ("matching",) if frame == "square" else ("matching", "square")
    counts = Counter()
    with profile(frame, value):
        for payload in PAYLOADS:
            qr = qrcode.QRCode(image_factory="png", box_size=box, border=4)
            qr.add_data(payload)
            qr.make()
            expected = payload.encode()
            for center in centers:
                raw = qr.make_image(
                    eye=frame, eye_center=None if center == "matching" else "square"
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
                    counts[center, angle, "zbar"] += zbar
                    counts[center, angle, "zxing"] += zxing
                    counts[center, angle, "both"] += zbar and zxing
    return [
        (
            box,
            frame,
            value,
            center,
            angle,
            len(PAYLOADS),
            *(counts[center, angle, name] for name in ("zbar", "zxing", "both")),
        )
        for center, angle in product(centers, ANGLES)
    ]


def main():
    writer = csv.writer(sys.stdout)
    writer.writerow(
        ("box", "frame", "value", "center", "angle", "total", "zbar", "zxing", "both")
    )
    cases = [
        (box, frame, value)
        for box in BOXES
        for frame, values in PROFILES.items()
        for value in values
    ]
    with ProcessPoolExecutor(max_workers=8) as pool:
        for rows in pool.map(scan, cases):
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == "__main__":
    main()
