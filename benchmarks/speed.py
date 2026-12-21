"""Run with just bench to time making a QR Code and drawing it.

Each row is the median of several runs, in milliseconds: ``make`` compiles
the data and picks a mask, and the other columns draw the made code with
each image factory, up to its bytes for the SVG and pure PNG ones. The
``pil-rgb`` column draws in a colour, which needs an RGB image rather than a
one bit one. Pillow's columns are left out without Pillow. Fixed payloads
keep every run's matrix the same.
"""
# ruff: noqa: T201, S311  # Console output and reproducible benchmark data.

import platform
import random
import statistics
import timeit

import qrcode
from qrcode.image.pure import PngImage
from qrcode.image.svg import SvgImage, SvgPathImage

try:
    from qrcode.image.pil import PilImage
except ImportError:
    PilImage = None


def median_ms(func, number):
    return (
        statistics.median(timeit.repeat(func, number=number, repeat=7)) * 1000 / number
    )


def main():
    print(f"Python {platform.python_version()}")
    factories = {"svg": SvgImage, "svg-path": SvgPathImage, "png": PngImage}
    if PilImage is not None:
        factories = {"pil": PilImage, "pil-rgb": PilImage, **factories}
    print("version   make " + "".join(f"{name:>9}" for name in factories))
    for version, length in ((1, 12), (5, 80), (15, 400), (25, 900), (40, 2200)):
        data = random.Random(version).randbytes(length)
        number = max(3, 200 // version)

        def make(data=data, version=version):
            qr = qrcode.QRCode(version=version)
            qr.add_data(data)
            qr.make(fit=False)

        qr = qrcode.QRCode(version=version)
        qr.add_data(data)
        qr.make(fit=False)
        row = f"{version:7} {median_ms(make, number):6.2f}"
        for name, factory in factories.items():
            kwargs = {"fill_color": "navy"} if name == "pil-rgb" else {}

            def draw(qr=qr, factory=factory, kwargs=kwargs):
                img = qr.make_image(image_factory=factory, **kwargs)
                if factory is not PilImage:
                    img.to_bytes()

            row += f" {median_ms(draw, number):8.2f}"
        print(row)


if __name__ == "__main__":
    main()
