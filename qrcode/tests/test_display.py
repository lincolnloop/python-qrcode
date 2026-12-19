import subprocess
from unittest.mock import Mock

import pytest

import qrcode
from qrcode.compat.etree import ET
from qrcode.exceptions import ViewerError
from qrcode.image import _display


@pytest.fixture
def desktop(monkeypatch, tmp_path):
    monkeypatch.setattr(_display, "has_display", lambda: True)
    monkeypatch.setattr(_display.tempfile, "tempdir", str(tmp_path))
    # Capture the timer so the test controls when the viewer finishes loading.
    timer = Mock()
    monkeypatch.setattr(_display.threading, "Timer", timer)
    return timer


@pytest.mark.parametrize("factory", ["png", "svg", "svg-path", "svg-fragment"])
def test_show_keeps_file_for_async_viewer(factory, desktop, monkeypatch):
    launch = Mock()
    monkeypatch.setattr(_display, "_open", launch)
    image = qrcode.make("preview", image_factory=factory, eye="leaf")
    assert image.show() is None
    path = launch.call_args.args[0]
    assert path.suffix == (".png" if factory == "png" else ".svg")
    assert path.read_bytes() == image.to_bytes()
    desktop.return_value.start.assert_called_once()
    expire = desktop.call_args.args[1]
    expire()
    assert not path.exists()


def test_early_exit_cleanup(desktop, monkeypatch):
    register = Mock()
    monkeypatch.setattr(_display.atexit, "register", register)
    monkeypatch.setattr(_display.time, "sleep", Mock())
    launch = Mock()
    monkeypatch.setattr(_display, "_open", launch)
    qrcode.make("test", image_factory="png").show()
    path = launch.call_args.args[0]
    assert path.exists()
    register.call_args.args[0]()
    assert not path.exists()


def test_svg_browser_failure(desktop, monkeypatch, tmp_path):
    browser = Mock(return_value=False)
    monkeypatch.setattr(_display.webbrowser, "open", browser)
    with pytest.raises(ViewerError, match="browser"):
        qrcode.make("preview", image_factory="svg-path-fill").show()
    url = browser.call_args.args[0]
    assert url.startswith("file:")
    assert url.endswith(".svg")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("platform", "command"), [("linux", "xdg-open"), ("darwin", "open")]
)
def test_png_viewer(platform, command, monkeypatch, tmp_path):
    which = Mock(return_value="/usr/bin/" + command)
    run = Mock()
    monkeypatch.setattr(_display.sys, "platform", platform)
    monkeypatch.setattr(_display.shutil, "which", which)
    monkeypatch.setattr(_display.subprocess, "run", run)
    path = tmp_path / "qr preview.png"
    _display._open(path)
    which.assert_called_once_with(command)
    assert run.call_args.args[0] == [which.return_value, str(path)]
    assert run.call_args.kwargs["check"]


def test_windows_viewer(monkeypatch, tmp_path):
    startfile = Mock()
    monkeypatch.setattr(_display.sys, "platform", "win32")
    monkeypatch.setattr(_display.os, "startfile", startfile, raising=False)
    path = tmp_path / "qr.png"
    _display._open(path)
    startfile.assert_called_once_with(path)


@pytest.mark.parametrize("error", [OSError(), subprocess.CalledProcessError(1, "open")])
def test_viewer_failure_and_ascii_fallback(
    desktop, monkeypatch, tmp_path, capsys, error
):
    monkeypatch.setattr(_display, "_open", Mock(side_effect=error))
    with pytest.raises(ViewerError, match="viewer"):
        qrcode.make("preview", image_factory="png").show()
    qrcode.run_example("preview", image_factory="png")
    assert "█" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())


def test_encoding_error_is_not_a_viewer_failure(desktop, monkeypatch, tmp_path):
    image = qrcode.make("preview", image_factory="png")
    monkeypatch.setattr(image, "save", Mock(side_effect=OSError("disk full")))
    with pytest.raises(OSError, match="disk full"):
        image.show()
    assert not list(tmp_path.iterdir())


def test_headless(monkeypatch):
    monkeypatch.setattr(_display.sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    with pytest.raises(ViewerError, match="graphical display"):
        qrcode.make("preview", image_factory="svg").show()
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert _display.has_display()


def test_pillow_show_and_notebook(monkeypatch):
    pil = pytest.importorskip("PIL.Image")
    show = Mock()
    monkeypatch.setattr(pil.Image, "show", show)
    image = qrcode.make("preview", image_factory="pil")
    image.show(title="QR")
    show.assert_called_once_with(title="QR")
    assert image._repr_png_().startswith(b"\x89PNG")


def test_notebook_png():
    image = qrcode.make("preview", image_factory="png", body="rounded")
    assert image._repr_png_() == image.to_bytes()


@pytest.mark.parametrize(
    "factory", ["svg", "svg-path", "svg-fill", "svg-path-fill", "svg-fragment"]
)
def test_notebook_svg(factory):
    image = qrcode.make("preview", image_factory=factory, eye="leaf")
    svg = image._repr_svg_()
    assert isinstance(svg, str)
    assert svg.startswith("<svg")
    assert ET.fromstring(svg).tag == "{http://www.w3.org/2000/svg}svg"
    assert svg == image.to_string(encoding="unicode")
