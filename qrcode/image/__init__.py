from __future__ import annotations

import importlib
from typing import TYPE_CHECKING

from qrcode.image.base import BaseImage, BaseImageWithDrawer
from qrcode.image.pure import PngImage, PyPNGImage
from qrcode.image.text import TextImage

if TYPE_CHECKING:
    from qrcode.image.pil import PilImage as PilImage
    from qrcode.image.styledpil import StyledPilImage as StyledPilImage
    from qrcode.image.svg import (
        SvgFillImage,
        SvgFragmentImage,
        SvgImage,
        SvgPathFillImage,
        SvgPathImage,
    )

FACTORIES: dict[str, str] = {
    "pil": "qrcode.image.pil.PilImage",
    "png": "qrcode.image.pure.PngImage",
    "styled-pil": "qrcode.image.styledpil.StyledPilImage",
    "svg": "qrcode.image.svg.SvgImage",
    "svg-fill": "qrcode.image.svg.SvgFillImage",
    "svg-fragment": "qrcode.image.svg.SvgFragmentImage",
    "svg-path": "qrcode.image.svg.SvgPathImage",
    "svg-path-fill": "qrcode.image.svg.SvgPathFillImage",
    "text": "qrcode.image.text.TextImage",
}

_LAZY_EXPORTS: dict[str, str] = {
    "PilImage": "qrcode.image.pil",
    "StyledPilImage": "qrcode.image.styledpil",
    "SvgFillImage": "qrcode.image.svg",
    "SvgFragmentImage": "qrcode.image.svg",
    "SvgImage": "qrcode.image.svg",
    "SvgPathFillImage": "qrcode.image.svg",
    "SvgPathImage": "qrcode.image.svg",
}

__all__ = [
    "FACTORIES",
    "BaseImage",
    "BaseImageWithDrawer",
    "PngImage",
    "PyPNGImage",
    "SvgFillImage",
    "SvgFragmentImage",
    "SvgImage",
    "SvgPathFillImage",
    "SvgPathImage",
    "TextImage",
    "resolve_factory",
]


def _import_factory(module_name: str, attr_name: str, label: str):
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        if exc.name == "PIL" or (exc.name or "").startswith("PIL."):
            raise ImportError(
                f"{label} requires Pillow; install 'qrcode[pil]'."
            ) from exc
        raise  # pragma: no cover
    return getattr(module, attr_name)


def resolve_factory(image_factory: type[BaseImage] | str) -> type[BaseImage]:
    """
    Resolve a factory class or built-in string alias to a ``BaseImage`` subclass.
    """
    if isinstance(image_factory, str):
        key = image_factory.lower()
        path = FACTORIES.get(key)
        if path is None:
            valid = ", ".join(sorted(FACTORIES))
            raise ValueError(
                f"Invalid image factory {image_factory!r}: expected a subclass of "
                f"qrcode.image.base.BaseImage or one of {valid}"
            )
        module_name, cls_name = path.rsplit(".", 1)
        return _import_factory(module_name, cls_name, f"The {key!r} image factory")
    # Not an assert, which python -O would skip.
    if not (isinstance(image_factory, type) and issubclass(image_factory, BaseImage)):
        raise TypeError(
            f"Invalid image factory (was {image_factory!r}, expected a "
            "subclass of qrcode.image.base.BaseImage)"
        )
    return image_factory


def __getattr__(name: str):
    module_name = _LAZY_EXPORTS.get(name)
    if module_name is not None:
        return _import_factory(module_name, name, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_LAZY_EXPORTS))
