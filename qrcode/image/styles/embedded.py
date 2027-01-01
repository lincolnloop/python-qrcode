"""Shared sizing and scan warning for images placed over the QR code."""

from contextlib import suppress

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


def upright(image):
    """
    Turn a photo opened with Pillow the way up which its EXIF data says.
    """
    from PIL import ImageOps  # noqa: PLC0415

    # Outside the suppress(), so that an image which can't be read still raises.
    image.load()
    # Pillow raises all sorts of errors for corrupt EXIF data, which is no reason
    # to refuse the image. Some come after it has been turned in place.
    with suppress(Exception):
        ImageOps.exif_transpose(image, in_place=True)
    return image


def logo_box(size, box_size, ratio, border):
    """
    Centre a square with its edges on module boundaries.

    The ratio is of the code itself, so the border doesn't make the logo larger.
    """
    target = int((size - 2 * border * box_size) * ratio)
    offset = ((size // 2 - target // 2) // box_size) * box_size
    return offset, size - 2 * offset


def logo_warnings(qr):
    yield from qr._logo_warnings()
