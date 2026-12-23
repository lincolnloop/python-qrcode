"""Embed image data without decoding pixels or inserting source XML in the QR."""

import base64
import io
import uuid
import xml.etree.ElementTree as ET
from xml.parsers import expat

from qrcode.image.styles.embedded import MAX_ARTWORK_BYTES, eight_bit

# The modes in which Pillow can write a PNG.
_PNG_MODES = {"1", "L", "LA", "P", "RGB", "RGBA", "I;16", "I;16B"}


def _is_svg(data):
    # Recognize the root even with a BOM, XML declaration or leading comments.
    root = None

    def start(name, attrs):
        nonlocal root
        if root is None:
            root = name

    parser = expat.ParserCreate(namespace_separator=" ")
    parser.StartElementHandler = start
    try:
        parser.Parse(data, True)
    except expat.ExpatError:
        return False
    return root in ("svg", "http://www.w3.org/2000/svg svg")


def image_uri(image, path):
    if image is None and hasattr(path, "read"):
        image = path
    if image is None:
        with open(path, "rb") as source:  # noqa: PTH123 (support bytes paths)
            data = source.read(MAX_ARTWORK_BYTES + 1)
    elif isinstance(image, (bytes, bytearray, memoryview)):
        data = bytes(image)
    elif hasattr(image, "read"):
        if getattr(image, "seekable", lambda: False)():
            position = image.tell()
            try:
                image.seek(0)
                data = image.read(MAX_ARTWORK_BYTES + 1)
            finally:
                image.seek(position)
        else:
            data = image.read(MAX_ARTWORK_BYTES + 1)
    elif hasattr(image, "save"):
        # Pillow objects can supply the PNG encoding themselves.
        buffer = io.BytesIO()
        mode = getattr(image, "mode", None)
        if (
            isinstance(mode, str)
            and mode not in _PNG_MODES
            and hasattr(image, "convert")
        ):
            alpha = getattr(image, "has_transparency_data", False)
            image = eight_bit(image).convert("RGBA" if alpha else "RGB")
        image.save(buffer, format="PNG")
        data = buffer.getvalue()
    else:
        raise TypeError(
            "Expected encoded image bytes, a binary stream or a Pillow image"
        )
    if not isinstance(data, bytes):
        raise TypeError("Expected a binary image stream")
    if len(data) > MAX_ARTWORK_BYTES:
        raise ValueError(
            "Image too large to embed (more than 16 MiB). Use a smaller image."
        )
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif _is_svg(data):
        mime = "image/svg+xml"
    else:
        raise ValueError("Expected a PNG, JPEG or SVG image")
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def add_image(parent, uri, size, offset=0, *, stretch=False):
    return ET.SubElement(
        parent,
        "image",
        x=str(offset),
        y=str(offset),
        width=str(size),
        height=str(size),
        preserveAspectRatio="none" if stretch else "xMidYMid meet",
        href=uri,
    )


def image_fill(svg, mask, size):
    name = "qr-" + uuid.uuid4().hex
    defs = ET.SubElement(svg, "defs", fill="none")
    pattern = ET.SubElement(
        defs,
        "pattern",
        id=name,
        patternUnits="userSpaceOnUse",
        width=str(size),
        height=str(size),
    )
    uri = image_uri(mask.color_mask_image, mask.color_mask_path)
    add_image(pattern, uri, size, stretch=True)
    return f"url(#{name})"
