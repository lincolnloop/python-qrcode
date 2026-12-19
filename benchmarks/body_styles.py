"""Run python -m benchmarks.body_styles with Pillow installed.

Measure median cost to render and encode a prepared matrix, excluding QR
encoding. Use benchmarks.eye_scans --body to check scan reliability separately.
"""

# ruff: noqa: T201
import platform
from statistics import median
from timeit import repeat

import qrcode
from qrcode.image.styles.body import BODY_SHAPES


def main():
    print(platform.python_version())
    print("version factory body ms bytes")
    for version in (4, 15):
        qr = qrcode.QRCode(version=version, box_size=10)
        qr.add_data("https://github.com/lincolnloop/python-qrcode")
        qr.make(fit=False)
        for factory in ("png", "styled-pil", "svg-path", "svg"):
            for style in BODY_SHAPES:

                def render(qr=qr, factory=factory, style=style):
                    return qr.make_image(image_factory=factory, body=style).to_bytes()

                data = render()
                number = 5 if version == 4 else 1
                ms = median(repeat(render, number=number, repeat=5)) * 1000 / number
                print(version, factory, style, f"{ms:.3f}", len(data))


if __name__ == "__main__":
    main()
