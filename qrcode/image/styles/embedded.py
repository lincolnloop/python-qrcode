"""Shared sizing and scan warning for images placed over the QR code."""

# The most bytes of a logo or image mask which the PNG and SVG factories read.
MAX_ARTWORK_BYTES = 16 * 1024 * 1024


def validate_ratio(ratio):
    if not 0 < ratio <= 1:
        raise ValueError(
            f"Invalid embedded_image_ratio (was {ratio!r}, expected more than 0 and at most 1)"
        )


def eight_bit(image):
    """
    Scale a 16-bit grey Pillow image to 8 bits, and return any other as it is.

    Pillow's own conversion clips every level above 255 to white.
    """
    if not image.mode.startswith("I;16"):
        return image
    grey = image.convert("I").point(lambda v: v * (1 / 257) + 0.5).convert("L")
    transparent = grey.info.get("transparency")
    if transparent is not None:
        grey.info["transparency"] = (transparent + 128) // 257
    return grey


def logo_box(size, box_size, ratio):
    """Centre a square with its edges on module boundaries."""
    target = int(size * ratio)
    offset = ((size // 2 - target // 2) // box_size) * box_size
    return offset, size - 2 * offset


def logo_warnings(qr):
    yield from qr._logo_warnings()
