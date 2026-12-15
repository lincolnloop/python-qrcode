"""
Saving a pure Python PNG to a path opens a file, which must also be closed.
"""

import gc
import warnings

import pytest

import qrcode
from qrcode.image.pure import PyPNGImage


def test_saving_to_a_path_closes_the_file(tmp_path):
    pytest.importorskip("png", reason="PyPNG is not installed")
    img = qrcode.make("test", image_factory=PyPNGImage)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        img.save(tmp_path / "qr.png")
        gc.collect()

    assert [w for w in caught if w.category is ResourceWarning] == []
