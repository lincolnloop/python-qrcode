import io
import os
import subprocess
import sys
from unittest import mock

import pytest

import qrcode
from qrcode.compat.etree import ET
from qrcode.console_scripts import commas, main
from qrcode.image import pure


def bad_read():
    raise UnicodeDecodeError("utf-8", b"0x80", 0, 1, "invalid start byte")


@mock.patch("os.isatty", return_value=True)
@mock.patch("qrcode.main.QRCode.print_ascii")
def test_isatty(mock_print_ascii, mock_isatty):
    main(["testtext"])
    mock_print_ascii.assert_called_with(tty=True)


@mock.patch("os.isatty", return_value=True)
@mock.patch("sys.stdout.isatty", return_value=True)
def test_piped(mock_stdout_isatty, mock_isatty):
    pytest.importorskip("PIL", reason="Requires PIL")
    main(["testtext"])


@mock.patch("os.isatty", return_value=True)
def test_stdin(mock_isatty):
    with (
        mock.patch("qrcode.main.QRCode.print_ascii") as mock_print_ascii,
        mock.patch("sys.stdin") as mock_stdin,
    ):
        mock_stdin.buffer.read.return_value = "testtext"
        main([])
        assert mock_stdin.buffer.read.called
        mock_print_ascii.assert_called_with(tty=True)


@mock.patch("os.isatty", return_value=True)
def test_stdin_py3_unicodedecodeerror(mock_isatty):
    with (
        mock.patch("qrcode.main.QRCode.print_ascii") as mock_print_ascii,
        mock.patch("sys.stdin") as mock_stdin,
    ):
        mock_stdin.buffer.read.return_value = "testtext"
        mock_stdin.read.side_effect = bad_read
        # sys.stdin.read() will raise an error...
        with pytest.raises(UnicodeDecodeError):
            sys.stdin.read()
        # ... but it won't be used now.
        main([])
        mock_print_ascii.assert_called_with(tty=True)


def test_optimize():
    pytest.importorskip("PIL", reason="Requires PIL")
    main(["testtext", "--optimize", "0"])


@mock.patch("os.isatty", return_value=True)
@mock.patch("qrcode.QRCode")
def test_mask_pattern(mock_qrcode, mock_isatty):
    main(["testtext", "--mask-pattern", "1"])
    assert mock_qrcode.call_args.kwargs["mask_pattern"] == 1


@mock.patch("os.isatty", return_value=True)
@mock.patch("qrcode.QRCode")
def test_mask_pattern_default(mock_qrcode, mock_isatty):
    main(["testtext"])
    assert mock_qrcode.call_args.kwargs["mask_pattern"] is None


def test_mask_pattern_out_of_range(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--mask-pattern", "8"])
    assert "Mask pattern should be in range(8)" in capsys.readouterr()[1]


def test_factory():
    main(["testtext", "--factory", "svg"])


def test_bad_factory():
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "nope"])


def test_factory_not_an_image_factory(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "qrcode.QRCode"])

    assert "Invalid image factory" in capsys.readouterr().err


@mock.patch.object(sys, "argv", ["qr", "testtext", "output"])
def test_sys_argv():
    pytest.importorskip("PIL", reason="Requires PIL")
    main()


def test_output(tmp_path):
    pytest.importorskip("PIL", reason="Requires PIL")
    main(["testtext", "--output", str(tmp_path / "test.png")])


def test_ascii_output(tmp_path):
    # `--ascii` must be honored when writing to a file: the output should be
    # ascii art, not a PNG image (and it does not require PIL). See #428.
    out = tmp_path / "test.txt"
    main(["testtext", "--ascii", "--output", str(out)])
    assert not out.read_bytes().startswith(b"\x89PNG")
    assert "█" in out.read_text(encoding="utf-8")


def test_ascii_output_with_non_utf8_locale(tmp_path):
    # The file encoding must not depend on the locale. A subprocess is needed
    # because the default encoding is fixed when the interpreter starts.
    out = tmp_path / "test.txt"
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    command = [sys.executable, "-m", "qrcode", "testtext", "--ascii", "--output", out]
    subprocess.run(command, env=env, check=True)
    assert "█" in out.read_text(encoding="utf-8")


def test_ascii_redirected_stdout_that_cannot_encode_blocks(tmp_path, monkeypatch):
    # Windows uses the ANSI code page, such as cp1252, for redirected stdout.
    out = tmp_path / "test.txt"
    with out.open("w", encoding="cp1252") as stdout:
        monkeypatch.setattr(sys, "stdout", stdout)
        main(["testtext", "--ascii"])
    assert "█" in out.read_text(encoding="utf-8")


def test_factory_drawer_bad_pil(capsys):
    pytest.importorskip("PIL", reason="Requires PIL")
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "pil", "--factory-drawer", "nope"])
    assert "nope factory drawer not found" in capsys.readouterr()[1]


def test_factory_drawer_bad(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "svg", "--factory-drawer", "sobad"])
    assert "sobad factory drawer not found" in capsys.readouterr()[1]


def test_factory_drawer(capfdbinary, tmp_path):
    args = ["testtext", "--factory", "svg", "--factory-drawer", "circle"]
    main(args)
    svg = capfdbinary.readouterr().out
    assert b"<circle" in svg

    out = tmp_path / "test.svg"
    main([*args, "--output", str(out)])
    assert out.read_bytes() == svg


def test_bad_factory_drawer_preserves_output(tmp_path, capsys):
    out = tmp_path / "test.svg"
    out.write_bytes(b"existing")
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=svg", "--factory-drawer=sobad", f"--output={out}"])
    assert "sobad factory drawer not found" in capsys.readouterr().err
    assert out.read_bytes() == b"existing"


def test_commas():
    assert commas([]) == ""
    assert commas(["A"]) == "A"
    assert commas("AB") == "A or B"
    assert commas("ABC") == "A, B or C"
    assert commas("ABC", joiner="and") == "A, B and C"


def test_pymaging_alias_was_removed(tmp_path):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=pymaging", f"--output={tmp_path / 'out'}"])

    assert not hasattr(pure, "PymagingImage")


def modules_with_border(border, box_size):
    qr = qrcode.QRCode()
    qr.add_data("testtext")
    qr.make()
    return (qr.modules_count + border * 2) * box_size


@pytest.mark.parametrize(
    ("args", "box_size", "border"),
    [
        (["--box-size=5"], 5, 4),
        (["--border=1"], 10, 1),
        (["--box-size=3", "--border=0"], 3, 0),
    ],
)
def test_box_size_and_border_size_the_image(tmp_path, args, box_size, border):
    pil_image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    out = tmp_path / "test.png"

    main(["testtext", *args, f"--output={out}"])

    expected = modules_with_border(border, box_size)
    with pil_image.open(out) as img:
        assert img.size == (expected, expected)


def test_box_size_and_border_size_the_svg(capfdbinary):
    main(["testtext", "--factory=svg", "--box-size=5", "--border=1"])

    root = ET.fromstring(capfdbinary.readouterr().out)
    size = modules_with_border(1, 5)
    assert root.get("viewBox") == f"0 0 {size} {size}"


def test_border_applies_to_ascii_output(capsys):
    main(["testtext", "--ascii", "--border=0"])

    qr = qrcode.QRCode(border=0)
    qr.add_data("testtext")
    expected = io.StringIO()
    qr.print_ascii(out=expected)
    assert capsys.readouterr().out == expected.getvalue()


@pytest.mark.parametrize(
    ("option", "message"),
    [
        ("--box-size=0", "Invalid box size"),
        ("--box-size=-3", "Invalid box size"),
        ("--border=-1", "Invalid border"),
    ],
)
def test_invalid_box_size_or_border_is_an_error(capsys, option, message):
    with pytest.raises(SystemExit):
        main(["testtext", option])

    assert message in capsys.readouterr().err


def test_svg_output_infers_svg_path_factory(tmp_path):
    out = tmp_path / "code.SVG"
    main(["testtext", f"--output={out}"])
    root = ET.fromstring(out.read_bytes())
    assert root.tag.endswith("svg")
    assert any(el.tag.endswith("path") for el in root)

    # Drawer alias works with inferred svg-path factory and draws circles (arcs)
    dots = tmp_path / "dots.svg"
    main(["testtext", "--factory-drawer=circle", f"--output={dots}"])
    dots_root = ET.fromstring(dots.read_bytes())
    dots_path = next(el for el in dots_root if el.tag.endswith("path"))
    assert "A" in dots_path.get("d", "")

    # Explicit --factory overrides .svg inference
    rects = tmp_path / "rects.svg"
    main(["testtext", "--factory=svg", f"--output={rects}"])
    rects_root = ET.fromstring(rects.read_bytes())
    assert any(el.tag.endswith("rect") for el in rects_root)
    assert not any(el.tag.endswith("path") for el in rects_root)

    # New svg-fill and svg-path-fill aliases work in CLI
    for alias in ("svg-fill", "svg-path-fill"):
        filled = tmp_path / f"{alias}.svg"
        main(["testtext", f"--factory={alias}", f"--output={filled}"])
        filled_root = ET.fromstring(filled.read_bytes())
        bg = next(
            el
            for el in filled_root
            if el.tag.endswith("rect") and el.get("width") == "100%"
        )
        assert bg.get("fill") == "white"

    # --ascii overrides .svg inference
    ascii_svg = tmp_path / "ascii.svg"
    main(["testtext", "--ascii", f"--output={ascii_svg}"])
    assert "█" in ascii_svg.read_text(encoding="utf-8")


def test_cli_fill_and_back_colors(tmp_path):
    svg_out = tmp_path / "colored.svg"
    main(
        [
            "testtext",
            "--fill-color=#1d3557",
            "--back-color=#f1faee",
            f"--output={svg_out}",
        ]
    )
    root = ET.fromstring(svg_out.read_bytes())
    path = next(el for el in root if el.tag.endswith("path"))
    bg = next(
        el for el in root if el.tag.endswith("rect") and el.get("width") == "100%"
    )
    assert path.get("fill") == "#1d3557"
    assert bg.get("fill") == "#f1faee"

    png_out = tmp_path / "colored.png"
    main(
        [
            "testtext",
            "--factory=png",
            "--fill-color=#1d3557",
            "--back-color=transparent",
            f"--output={png_out}",
        ]
    )
    png_bytes = png_out.read_bytes()
    assert png_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    # Palette has background (white) then foreground (#1d3557); tRNS has alpha (0, 255).
    assert b"PLTE\xff\xff\xff\x1d\x35\x57" in png_bytes
    assert b"tRNS\x00\xff" in png_bytes


@pytest.mark.parametrize("bad_color", ["not-a-color", "#11  22"])
def test_cli_invalid_color_preserves_output(tmp_path, capsys, bad_color):
    out = tmp_path / "existing.png"
    out.write_bytes(b"existing")
    with pytest.raises(SystemExit):
        main(
            [
                "testtext",
                "--factory=png",
                f"--fill-color={bad_color}",
                f"--output={out}",
            ]
        )
    assert capsys.readouterr().err
    assert out.read_bytes() == b"existing"


def test_cli_pil_factory_and_drawer(tmp_path):
    pytest.importorskip("PIL", reason="Requires PIL")
    out = tmp_path / "styled.png"
    main(
        [
            "testtext",
            "--factory=pil",
            "--factory-drawer=rounded",
            "--fill-color=#1d3557",
            f"--output={out}",
        ]
    )
    assert out.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.parametrize("factory", ["pil", "styled-pil"])
def test_cli_pil_factory_missing_pil_is_clean_error(monkeypatch, capsys, factory):
    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)
    monkeypatch.delitem(sys.modules, "qrcode.image.styledpil", raising=False)

    with pytest.raises(SystemExit):
        main(["testtext", f"--factory={factory}"])
    assert "qrcode[pil]" in capsys.readouterr().err


def test_cli_missing_custom_factory_attr_is_clean_error(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=qrcode.image.svg.NoSuchClass"])
    assert "NoSuchClass" in capsys.readouterr().err


def test_cli_drawer_help_is_sorted():
    from qrcode.console_scripts import get_drawer_help

    help_text = get_drawer_help()
    assert help_text.startswith(("For pil, png, ", "For png, "))
    assert "styled-pil" not in help_text
    assert "svg, svg-fill, svg-fragment, svg-path and svg-path-fill" in help_text
    assert help_text.endswith(
        "circle, gapped-circle, gapped-square, horizontal-bars, rounded, square or vertical-bars"
    )


def test_output_format_from_suffix(tmp_path):
    Image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    out = tmp_path / "code.jpg"
    main(["testtext", f"--output={out}"])
    with Image.open(out) as saved:
        assert saved.format == "JPEG"


def test_output_suffix_the_factory_cannot_write(tmp_path, capsys):
    out = tmp_path / "code.pdf"
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=png", f"--output={out}"])
    assert "PngImage only writes PNG" in capsys.readouterr().err
    assert not out.exists()


def test_double_dash_ends_the_options(tmp_path):
    # For a script which passes on data it didn't write: qr -- "$data"
    out = tmp_path / "code.svg"
    other = tmp_path / "other.svg"
    data = f"--output={other}"
    main([f"--output={out}", "--", data])

    assert not other.exists()
    expected = qrcode.make(data, image_factory="svg-path").to_bytes()
    assert out.read_bytes() == expected
