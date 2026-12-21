"""Desktop previews for the built-in PNG and SVG writers."""

import atexit
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from contextlib import ExitStack, suppress
from pathlib import Path

from qrcode.exceptions import ViewerError


def has_display() -> bool:
    return sys.platform in {"win32", "darwin"} or bool(
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    )


def _open(path: Path) -> None:
    if path.suffix == ".svg":
        if not webbrowser.open(path.as_uri()):
            raise ViewerError("No browser available to display the SVG.")
    elif sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    else:
        command = "open" if sys.platform == "darwin" else "xdg-open"
        viewer = shutil.which(command)
        if not viewer:
            raise ViewerError(f"No PNG viewer available ({command} not found).")
        subprocess.run(  # noqa: S603
            [viewer, str(path)], check=True, stderr=subprocess.DEVNULL
        )


def _remove(path: Path) -> None:
    with suppress(OSError):
        path.unlink(missing_ok=True)


def _schedule_cleanup(path: Path) -> None:
    # Desktop launchers can return before the viewer has read the file.
    # Allow short scripts a grace period, and bound file lifetime in a REPL.
    ready = time.monotonic() + 2

    def on_exit():
        time.sleep(max(0, ready - time.monotonic()))
        _remove(path)

    def expire():
        _remove(path)
        atexit.unregister(on_exit)

    atexit.register(on_exit)
    timer = threading.Timer(60, expire)
    timer.daemon = True
    timer.start()


def show(image) -> None:
    if image.kind not in {"PNG", "SVG"}:
        raise ViewerError(f"No preview available for {image.kind}.")
    if not has_display():
        raise ViewerError("No graphical display available. Use save() or to_bytes().")

    with ExitStack() as cleanup:
        suffix = "." + image.kind.lower()
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as file:
            path = Path(file.name)
            cleanup.callback(_remove, path)
            image.save(file)
        try:
            _open(path)
        except (OSError, subprocess.CalledProcessError, webbrowser.Error) as exc:
            raise ViewerError(f"Could not open a viewer for {image.kind}.") from exc
        _schedule_cleanup(path)
        cleanup.pop_all()
