"""Shared sizing and scan warning for images placed over the QR code."""

from qrcode.constants import ERROR_CORRECT_H

# The most bytes of a logo or image mask which the PNG and SVG factories read.
MAX_ARTWORK_BYTES = 16 * 1024 * 1024


def validate_ratio(ratio):
    if not 0 < ratio <= 1:
        raise ValueError(
            f"Invalid embedded_image_ratio (was {ratio!r}, expected more than 0 and at most 1)"
        )


def logo_box(size, box_size, ratio):
    """Centre a square with its edges on module boundaries."""
    target = int(size * ratio)
    offset = ((size // 2 - target // 2) // box_size) * box_size
    return offset, size - 2 * offset


def logo_warnings(qr):
    from qrcode.micro import MicroQRCode  # noqa: PLC0415 (it imports the images)

    if isinstance(qr, MicroQRCode):
        # Whatever the level: the format information is by the finder pattern,
        # so in a symbol this small it is under an image in the middle.
        yield (
            "An embedded image is likely to make a Micro QR Code unreadable: "
            "it covers part of the only copy of the format information, "
            "which error correction doesn't restore."
        )
    elif qr.error_correction != ERROR_CORRECT_H:
        yield (
            "Low error correction level with an embedded image might lead "
            "to unreadable QR codes. Use ERROR_CORRECT_H for better results."
        )
