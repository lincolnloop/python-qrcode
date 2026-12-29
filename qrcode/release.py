"""
This file provides zest.releaser entrypoints using when releasing new
qrcode versions.
"""

import datetime as dt
import re
from pathlib import Path


def update_manpage(data):
    """
    Update the version in the manpage document.
    """
    if data["name"] != "qrcode":
        return

    base_dir = Path(__file__).parent.parent.resolve()
    filename = base_dir / "doc" / "qr.1"

    with filename.open("r") as f:
        lines = f.readlines()

    changed = False
    for i, line in enumerate(lines):
        if not line.startswith(".TH "):
            continue
        parts = re.split(r'"([^"]*)"', line)
        if len(parts) < 5:
            continue
        changed = parts[3] != data["new_version"]
        if changed:
            # Update version
            parts[3] = data["new_version"]
            # Update date
            today = dt.datetime.now(tz=dt.UTC)
            parts[1] = f"{today.day} {today:%b %Y}"
            lines[i] = '"'.join(parts)
        break

    if changed:
        with filename.open("w") as f:
            for line in lines:
                f.write(line)
