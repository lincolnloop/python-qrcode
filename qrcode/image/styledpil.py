"""Compatibility entry point for the former styled Pillow factory."""

import warnings

from qrcode.image.base import _external_stacklevel
from qrcode.image.pil import PilImage


class StyledPilImage(PilImage):
    """Deprecated. Use PilImage for both plain and styled output."""

    # Keep RGB output and drawer hooks even for unstyled legacy calls.
    needs_context = True
    needs_processing = True

    def __init__(self, *args, **kwargs):
        warnings.warn(
            'StyledPilImage ("styled-pil") is deprecated. Use PilImage ("pil") instead.',
            DeprecationWarning,
            stacklevel=_external_stacklevel(),
        )
        super().__init__(*args, **kwargs)
