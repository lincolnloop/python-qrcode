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
    if qr.error_correction != ERROR_CORRECT_H:
        yield (
            "Low error correction level with an embedded image might lead "
            "to unreadable QR codes. Use ERROR_CORRECT_H for better results."
        )
