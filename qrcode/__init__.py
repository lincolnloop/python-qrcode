from qrcode import image
from qrcode.constants import (
    ERROR_CORRECT_H,
    ERROR_CORRECT_L,
    ERROR_CORRECT_M,
    ERROR_CORRECT_Q,
)
from qrcode.exceptions import DataOverflowError
from qrcode.main import QRCode, make
from qrcode.micro import MicroQRCode
from qrcode.micro import make as make_micro
from qrcode.rmqr import RMQRCode
from qrcode.rmqr import make as make_rmqr

__all__ = [
    "ERROR_CORRECT_H",
    "ERROR_CORRECT_L",
    "ERROR_CORRECT_M",
    "ERROR_CORRECT_Q",
    "DataOverflowError",
    "MicroQRCode",
    "QRCode",
    "RMQRCode",
    "image",
    "make",
    "make_micro",
    "make_rmqr",
    "run_example",
]


def run_example(data="http://www.lincolnloop.com", *args, **kwargs):
    """
    Build an example QR Code and display it.

    There's an even easier way than the code here though: just use the ``make``
    shortcut.
    """
    from qrcode.exceptions import ViewerError  # noqa: PLC0415
    from qrcode.image._display import has_display  # noqa: PLC0415

    qr = QRCode(*args, **kwargs)
    qr.add_data(data)
    im = qr.make_image()
    if has_display():
        try:
            im.show()
        except ViewerError:
            pass
        else:
            return
    qr.print_ascii()


if __name__ == "__main__":  # pragma: no cover
    import sys

    run_example(*sys.argv[1:])
