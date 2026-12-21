"""Run python -m benchmarks.png_antialias with optional Pillow.

Time rendering and encoding from prepared matrices, excluding QR encoding.
Compare decoding separately with python -m benchmarks.eye_scans --antialias.
"""

# ruff: noqa: T201
import platform
from statistics import median
from timeit import repeat

import qrcode
from qrcode.image.styles.body import BODY_SHAPES

STYLES = {
    **{name: {"body": name} for name in BODY_SHAPES},
    "eyes": {"eye": "leaf", "eye_center": "squircle"},
    "mixed": {"body": "rounded", "eye": "leaf", "eye_center": "squircle"},
}


def main():
    print(platform.python_version())
    print("version renderer style ms bytes")
    for version in (4, 15, 40):
        qr = qrcode.QRCode(version=version, box_size=10)
        qr.add_data("https://github.com/lincolnloop/python-qrcode")
        qr.make(fit=False)
        for renderer, settings in (
            ("sharp", {"image_factory": "png", "antialias": False}),
            ("smooth", {"image_factory": "png"}),
            ("pil", {"image_factory": "pil"}),
        ):
            for name, style in STYLES.items():

                def render(qr=qr, settings=settings, style=style):
                    return qr.make_image(**settings, **style).to_bytes()

                try:
                    data = render()
                except ImportError:
                    if renderer == "pil":
                        break
                    raise
                number = 5 if version == 4 else 1
                ms = median(repeat(render, number=number, repeat=5)) * 1000 / number
                print(version, renderer, name, f"{ms:.3f}", len(data), flush=True)


if __name__ == "__main__":
    main()
