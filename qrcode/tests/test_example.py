import sys
from unittest import mock

import pytest

from qrcode import run_example


def test_example(monkeypatch):
    monkeypatch.setattr("qrcode.image._display.has_display", lambda: True)
    pytest.importorskip("PIL", reason="Requires PIL")
    with mock.patch("PIL.Image.Image.show") as mock_show:
        run_example()
        mock_show.assert_called_with()


def test_example_falls_back_to_ascii_without_pil(monkeypatch, capsys):
    monkeypatch.setattr("qrcode.image._display.has_display", lambda: False)
    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)

    run_example("test")
    assert "\u2588" in capsys.readouterr().out
