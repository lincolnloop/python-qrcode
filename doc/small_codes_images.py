# ruff: noqa: INP001
"""
Draw the Micro QR and rMQR images for the docs.

    uv run python doc/small_codes_images.py
"""

from pathlib import Path

from PIL import Image

import qrcode

OUT = Path(__file__).parents[1] / "docs/assets/images"
URL = "https://github.com/lincolnloop/python-qrcode"
NAVY = (21, 52, 81)
WHITE = (255, 255, 255)


def draw(qr, box):
    qr.box_size = box
    return qr.make_image(fill_color=NAVY, back_color=WHITE).get_image()


def micro(data, **kwargs):
    qr = qrcode.MicroQRCode(**kwargs)
    qr.add_data(data)
    qr.make()
    return qr


def rmqr(data, **kwargs):
    qr = qrcode.RMQRCode(**kwargs)
    qr.add_data(data)
    qr.make()
    return qr


def tile():
    """The home page tile: a Micro QR Code above an rMQR strip, 410 square."""
    size = 410
    canvas = Image.new("RGB", (size, size), WHITE)
    top = draw(micro("01234567"), 14)  # M2: (13 + 4) * 14 = 238
    strip = draw(rmqr("PYTHON-QRCODE", height=7), 6)  # R7x59: (59 + 4) * 6 = 378
    gap = 18
    y = (size - top.height - gap - strip.height) // 2
    canvas.paste(top, ((size - top.width) // 2, y))
    canvas.paste(strip, ((size - strip.width) // 2, y + top.height + gap))
    canvas.save(OUT / "small-codes.png", optimize=True)


def main():
    tile()
    draw(micro("01234567"), 10).save(OUT / "micro-qr.png", optimize=True)
    draw(rmqr(URL, height=11), 6).save(OUT / "rmqr.png", optimize=True)


if __name__ == "__main__":
    main()
