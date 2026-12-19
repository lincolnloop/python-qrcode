"""Compare PNG rendering with and without custom eyes. Run python -m benchmarks.png_eyes."""

# ruff: noqa: T201
import statistics
import timeit
import tracemalloc

import qrcode
from qrcode.image.pure import PngImage
from qrcode.image.styles.eyes import _eye_rows


def main():
    print("version box renderer  median ms   bytes   peak KiB")
    for version, box in ((3, 10), (5, 30), (15, 10), (40, 10)):
        qr = qrcode.QRCode(version=version, box_size=box)
        qr.add_data("https://github.com/lincolnloop/python-qrcode")
        qr.make()
        for name, factory in (
            ("plain", PngImage),
            ("pil", "pil"),
            ("cold", PngImage),
            ("warm", PngImage),
            ("Pillow", "styled-pil"),
        ):
            options = (
                {}
                if name in {"plain", "pil"}
                else {"eye": "leaf", "eye_center": "squircle"}
            )

            def render(name=name, factory=factory, options=options, qr=qr):
                if name == "cold":
                    _eye_rows.cache_clear()
                return qr.make_image(image_factory=factory, **options).to_bytes()

            try:
                data = render()
            except ImportError:
                continue
            number = 3 if name in {"Pillow", "pil"} else 25
            times = timeit.repeat(render, number=number, repeat=5)
            tracemalloc.start()
            render()
            peak = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
            print(
                f"{version:7} {box:3} {name:8} {statistics.median(times) * 1000 / number:8.3f} {len(data):7} {peak / 1024:10.1f}"
            )


if __name__ == "__main__":
    main()
