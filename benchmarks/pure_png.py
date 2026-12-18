"""Run with just bench-png to measure PNG encoding time, size and peak memory.

PurePngImage uses a 16 KiB history window (wbits=14) and memLevel=6.
With the Up filter, repeated scanlines are mostly zeros, so many useful
matches are nearby. A larger window costs memory even for small QR codes.

In a separate comparison with zlib 1.3.1 at compression level 6, these
settings reduced median peak traced memory by 54% versus zlib's defaults
(wbits=15, memLevel=8). Median PNG size grew by 0.8% and median encoding
time changed by less than 1%. A fixed window also kept the code simple.

Peak memory covers allocations traced during one separate to_bytes() call,
including the output PNG. Matrix construction is excluded from both measures.
"""
# ruff: noqa: T201, S311  # Console output and reproducible benchmark data.

import platform
import random
import statistics
import timeit
import tracemalloc
import zlib

import qrcode
from qrcode.image.pure import PurePngImage


def main():
    print(f"Python {platform.python_version()}, zlib {zlib.ZLIB_RUNTIME_VERSION}")
    print("version  box  level  median (ms)    bytes  peak (KiB)")
    # Fixed payloads keep the matrix identical across compression levels and runs.
    for version, length, boxes in (
        (1, 12, (10,)),
        (5, 80, (10, 30)),
        (15, 400, (10,)),
        (40, 2200, (1, 10)),
    ):
        qr = qrcode.QRCode(version=version)
        qr.add_data(random.Random(30).randbytes(length))
        qr.make()
        for box in boxes:
            qr.box_size = box
            for level in (0, 1, 4, 6, 9):
                img = qr.make_image(image_factory=PurePngImage, compress_level=level)
                number = max(3, 100 // version)
                samples = timeit.repeat(img.to_bytes, number=number, repeat=5)
                ms = statistics.median(samples) * 1000 / number

                tracemalloc.start()
                try:
                    data = img.to_bytes()
                    _, peak = tracemalloc.get_traced_memory()
                finally:
                    tracemalloc.stop()
                print(
                    f"{version:7} {box:4} {level:6} {ms:12.3f}"
                    f" {len(data):8} {peak / 1024:11.1f}"
                )


if __name__ == "__main__":
    main()
