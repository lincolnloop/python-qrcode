from __future__ import annotations

from pathlib import Path

import pytest


def test_no_deprecated_license_classifier():
    """
    Test that pyproject.toml does not declare a deprecated License classifier.

    Regression test for:

        Deprecated license classifier in project metadata
        https://github.com/lincolnloop/python-qrcode/issues/434
    """
    tomllib = pytest.importorskip("tomllib")
    pyproject_path = Path(__file__).resolve().parents[3] / "pyproject.toml"
    if not pyproject_path.exists():
        pytest.skip("Not running from a source checkout")
    with pyproject_path.open("rb") as f:
        data = tomllib.load(f)

    project = data["project"]
    assert project["license"] == {"text": "BSD-3-Clause"}
    assert not any(
        classifier.startswith("License ::")
        for classifier in project.get("classifiers", [])
    )
