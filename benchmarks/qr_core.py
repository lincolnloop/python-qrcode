"""Time QR generation and measure its caches with python -m benchmarks.qr_core.

Use the same script with PYTHONPATH pointing at another checkout to compare
revisions. Times exclude imports and drawing. Cold runs clear the layout and
error correction caches. The memory columns show Python allocations during
a separate cold run, after dropping the QRCode (retained) and at peak.
"""
# ruff: noqa: S311, T201

import gc
import platform
import random
import statistics
import timeit
import tracemalloc

from qrcode import QRCode, main, util


def clear_caches():
    # Include the older blank matrices and module coordinates for comparisons.
    main.precomputed_qr_blanks.clear()
    main._data_placements.clear()
    util._rs_generator.cache_clear()
    for module, name in (
        (main, "_mask_tile"),
        (main, "_mask_changes"),
        (main, "_qr_layout"),
        (util, "_every_module"),
    ):
        cached = getattr(module, name, None)
        if cached is not None:
            cached.cache_clear()


def make(version, data):
    qr = QRCode(version=version)
    qr.add_data(data)
    qr.make(fit=False)


def memory(cases):
    clear_caches()
    gc.collect()
    tracemalloc.start()
    for version, data in cases:
        make(version, data)
    gc.collect()
    held, peak = tracemalloc.get_traced_memory()
    clear_caches()
    gc.collect()
    other = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return f"{(held - other) / 1024:12.1f} {peak / 1024:9.1f}"


def timings(version, data):
    def warm():
        make(version, data)

    def cold():
        clear_caches()
        warm()

    def median_ms(func):
        number = max(3, 70 // version)
        times = timeit.repeat(func, number=number, repeat=5)
        return statistics.median(times) * 1000 / number

    warm()
    return f"{median_ms(warm):8.3f} {median_ms(cold):8.3f}"


if __name__ == "__main__":
    print(f"Python {platform.python_version()}  {main.__file__}")
    print("version  warm ms  cold ms retained KiB  peak KiB")
    for version, length in ((1, 12), (5, 80), (15, 400), (25, 900), (40, 2200)):
        data = random.Random(version).randbytes(length)
        print(f"{version:7} {timings(version, data)} {memory([(version, data)])}")
    print(f"{'1-40':>7} {'':17} {memory([(v, b'abc') for v in range(1, 41)])}")
