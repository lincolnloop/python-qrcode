import importlib.util
import io
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from importlib import metadata
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

import qrcode
from qrcode.console_scripts import commas, main, make_parser
from qrcode.image import pure
from qrcode.image.svg import SvgPathImage

DOC = Path(__file__).parents[2] / "doc"


class LooseImage(SvgPathImage):
    """A factory of one's own, which doesn't say which options it takes."""

    accepted_options = None


def bad_read():
    raise UnicodeDecodeError("utf-8", b"0x80", 0, 1, "invalid start byte")


def tty_text(data="testtext"):
    qr = qrcode.QRCode()
    qr.add_data(data)
    return qr.get_ascii(tty=True)


@mock.patch("os.isatty", return_value=True)
def test_isatty(mock_isatty, capfd):
    main(["testtext"])
    assert capfd.readouterr().out == tty_text()


@mock.patch("os.isatty", return_value=True)
@mock.patch("sys.stdout.isatty", return_value=True)
def test_piped(mock_stdout_isatty, mock_isatty):
    pytest.importorskip("PIL", reason="Requires PIL")
    main(["testtext"])


@mock.patch("os.isatty", return_value=True)
def test_stdin(mock_isatty, capfd):
    with mock.patch("sys.stdin") as mock_stdin:
        mock_stdin.fileno.side_effect = OSError
        mock_stdin.buffer.read.return_value = b"testtext"
        main([])
        assert mock_stdin.buffer.read.called
    assert capfd.readouterr().out == tty_text()


@mock.patch("os.isatty", return_value=True)
def test_stdin_py3_unicodedecodeerror(mock_isatty, capfd):
    with mock.patch("sys.stdin") as mock_stdin:
        mock_stdin.fileno.side_effect = OSError
        mock_stdin.buffer.read.return_value = b"testtext"
        mock_stdin.read.side_effect = bad_read
        # sys.stdin.read() will raise an error...
        with pytest.raises(UnicodeDecodeError):
            sys.stdin.read()
        # ... but it won't be used now.
        main([])
    assert capfd.readouterr().out == tty_text()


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


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("8", "--mask-pattern=8 is too high: use 0 to 7"),
        ("-1", "expected a whole number of 0 or more, got '-1'"),
        ("x", "expected a whole number of 0 or more, got 'x'"),
    ],
)
def test_mask_pattern_out_of_range(capsys, value, message):
    with pytest.raises(SystemExit):
        main(["testtext", f"--mask-pattern={value}"])
    assert message in capsys.readouterr().err


def test_factory():
    main(["testtext", "--factory", "svg"])


def test_bad_factory():
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "nope"])


def test_factory_not_an_image_factory(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "qrcode.QRCode"])

    assert "--factory=qrcode.QRCode is not an image factory class" in (
        capsys.readouterr().err
    )


@mock.patch.object(sys, "argv", ["qr", "testtext", "--factory=svg"])
def test_sys_argv(capfdbinary):
    main()
    assert b"<svg" in capfdbinary.readouterr().out


def test_more_than_one_data_argument_is_an_error(capsys):
    # Unquoted words would otherwise silently lose all but the first.
    with pytest.raises(SystemExit):
        main(["hello", "world"])
    assert "Got 2 data arguments" in capsys.readouterr().err

    with pytest.raises(SystemExit):
        main(["hello", "--border=1", "world"])
    assert "unrecognized arguments: world" in capsys.readouterr().err


def test_options_on_both_sides_of_the_data(capfdbinary):
    main(["--factory=svg", "testtext", "--border=1"])
    root = ET.fromstring(capfdbinary.readouterr().out)
    size = modules_with_border(1, 10)
    assert root.get("viewBox") == f"0 0 {size} {size}"


def test_no_data_with_stdin_a_terminal_is_an_error(capsys):
    with mock.patch("sys.stdin") as mock_stdin, mock.patch("os.isatty") as isatty:
        isatty.side_effect = lambda fd: fd is mock_stdin.fileno.return_value
        with pytest.raises(SystemExit):
            main([])
        assert not mock_stdin.buffer.read.called
    assert "No data" in capsys.readouterr().err


def test_no_data_and_no_stdin_is_an_error(capsys, monkeypatch):
    # sys.stdin is None under pythonw.
    monkeypatch.setattr(sys, "stdin", None)
    with pytest.raises(SystemExit):
        main(["--factory=svg"])
    assert "No data" in capsys.readouterr().err


@pytest.mark.parametrize("options", [[], ["--text"], ["--output=-"]])
def test_no_stdout_is_an_error(options, capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    with pytest.raises(SystemExit) as exc:
        main(["testtext", *options])
    assert exc.value.code == 2
    assert "No stdout: use --output" in capsys.readouterr().err


def test_version_without_stdout(capsys, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().err.strip()


def test_output_file_without_stdout(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    out = tmp_path / "code.txt"
    main(["testtext", f"--output={out}"])
    assert out.read_bytes() == qrcode.make("testtext", image_factory="text").to_bytes()


def test_lowercase_error_correction(tmp_path):
    out = tmp_path / "code.svg"
    main(["testtext", "--error-correction=h", f"--output={out}"])
    expected = qrcode.make(
        "testtext", error_correction="H", image_factory="svg-path"
    ).to_bytes()
    assert out.read_bytes() == expected


def test_bad_error_correction(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--error-correction=X"])
    assert "invalid choice: 'X'" in capsys.readouterr().err


def test_output_dash_is_stdout(tmp_path, monkeypatch, capfdbinary):
    monkeypatch.chdir(tmp_path)
    main(["testtext", "--factory=svg", "--output=-"])
    assert b"<svg" in capfdbinary.readouterr().out
    assert not (tmp_path / "-").exists()


@pytest.mark.parametrize("name", ["missing/code.png", "."])
def test_unwritable_output_is_an_error(tmp_path, capsys, name):
    out = tmp_path / name
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=png", f"--output={out}"])
    assert f"Can't write {out}" in capsys.readouterr().err


@mock.patch("qrcode.console_scripts._isatty", return_value=True)
def test_binary_output_to_a_terminal_is_an_error(mock_isatty, capfdbinary):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=png"])
    captured = capfdbinary.readouterr()
    assert captured.out == b""
    assert b"Won't write image data to a terminal" in captured.err


@mock.patch("qrcode.console_scripts._isatty", return_value=True)
def test_svg_output_to_a_terminal(mock_isatty, capfdbinary):
    main(["testtext", "--factory=svg"])
    assert b"<svg" in capfdbinary.readouterr().out


def test_unknown_factory_shortcut_lists_the_shortcuts(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=nope"])
    err = capsys.readouterr().err
    assert "Unknown image factory 'nope'" in err
    assert "svg-path" in err


def test_errors_show_a_short_usage(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--box-size=0"])
    err = capsys.readouterr().err
    assert err.startswith("usage: qr [options] [--] [data]\nqr: error: ")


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


def test_text_to_stringio():
    with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
        main(["--text", "testtext"])
    qr = qrcode.QRCode()
    qr.add_data("testtext")
    assert out.getvalue() == qr.get_ascii()


@pytest.mark.parametrize("factory", ["svg", "svg-path", "svg-fragment"])
def test_svg_to_stringio(factory):
    with mock.patch("sys.stdout", new_callable=io.StringIO) as out:
        main([f"--factory={factory}", "testtext"])
    img = qrcode.make("testtext", image_factory=factory)
    assert out.getvalue() == img.to_bytes().decode()


@pytest.mark.parametrize("factory", ["text", "svg"])
def test_redirected_stdout_with_only_write_and_flush(factory):
    out = io.StringIO()
    stream = SimpleNamespace(write=out.write, flush=out.flush)
    with mock.patch("sys.stdout", stream):
        main([f"--factory={factory}", "testtext"])
    img = qrcode.make("testtext", image_factory=factory)
    assert out.getvalue() == img.to_bytes().decode()


def test_png_to_stringio(capsys):
    with (
        mock.patch("sys.stdout", new_callable=io.StringIO) as out,
        pytest.raises(SystemExit),
    ):
        main(["--factory=png", "testtext"])
    assert out.getvalue() == ""
    assert "Can't write image data to a text stream" in capsys.readouterr().err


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
    assert "Unknown --body=nope for --factory=pil: use circle," in (
        capsys.readouterr().err
    )


def test_factory_drawer_bad(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "svg", "--factory-drawer", "sobad"])
    assert "Unknown --body=sobad for --factory=svg" in capsys.readouterr().err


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
    assert "Unknown --body=sobad" in capsys.readouterr().err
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
        ("--box-size=0", "--box-size: expected a whole number of 1 or more"),
        ("--box-size=-3", "--box-size: expected a whole number of 1 or more"),
        ("--border=-1", "--border: expected a whole number of 0 or more"),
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
        "circle, gapped-circle, gapped-square, horizontal-bars, rounded, soft, square or vertical-bars"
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
    assert (
        "the png factory doesn't write PDF files. Use another file name or factory."
    ) in capsys.readouterr().err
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


def test_renamed_options_keep_their_old_names(tmp_path):
    old = tmp_path / "old.svg"
    new = tmp_path / "new.svg"
    main(["testtext", "--factory-drawer=circle", "--optimize=0", f"--output={old}"])
    main(["testtext", "--body=circle", "--no-optimize", "-o", str(new)])
    assert old.read_bytes() == new.read_bytes()

    old = tmp_path / "old.art"
    new = tmp_path / "new.art"
    main(["testtext", "--ascii", f"--output={old}"])
    main(["testtext", "--text", f"--output={new}"])
    assert old.read_bytes() == new.read_bytes()
    assert "█" in new.read_text(encoding="utf-8")


def test_renamed_options_are_hidden_from_the_help():
    help_text = make_parser().format_help()
    for old in ("--factory-drawer", "--ascii", "--optimize "):
        assert old not in help_text
    for new in ("--body", "--text", "--no-optimize", "-o", "--output"):
        assert new in help_text


def test_text_with_another_factory_is_an_error(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--text", "--factory=svg"])
    assert "--text can't be used with --factory=svg" in capsys.readouterr().err


def test_text_with_the_text_factory_ignores_the_suffix(tmp_path):
    out = tmp_path / "code.png"
    main(["testtext", "--text", "--factory=text", f"--output={out}"])
    qr = qrcode.QRCode()
    qr.add_data("testtext")
    assert out.read_text(encoding="utf-8") == qr.get_ascii()


def test_svg_suffix_the_factory_cannot_write(tmp_path, capsys):
    pytest.importorskip("PIL", reason="Requires PIL")
    out = tmp_path / "code.svg"
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=pil", f"--output={out}"])
    assert (
        "the pil factory doesn't write SVG files. Leave out --factory, or use an "
        "SVG one such as svg-path."
    ) in capsys.readouterr().err


def test_txt_suffix_the_factory_cannot_write(tmp_path, capsys):
    out = tmp_path / "code.txt"
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=svg", f"--output={out}"])
    assert "doesn't write TEXT files. Leave out --factory." in capsys.readouterr().err


def test_default_factory_is_named_in_errors(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--body=nope", "--output=code.jpg"])
    name = "pil" if importlib.util.find_spec("PIL") else "png"
    assert f"Unknown --body=nope for --factory={name}" in capsys.readouterr().err


def test_png_factory_is_named_for_a_png(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--body=nope", "--output=code.png"])
    assert "Unknown --body=nope for --factory=png" in capsys.readouterr().err


def test_inferred_factory_is_named_in_errors(capsys, tmp_path):
    with pytest.raises(SystemExit):
        main(["testtext", "--body=nope", f"--output={tmp_path / 'code.svg'}"])
    assert "for --factory=svg-path" in capsys.readouterr().err


def test_factory_which_does_not_list_its_options(capfdbinary):
    main(["testtext", f"--factory={__name__}.LooseImage", "--fill-color=red"])
    assert b'fill="red"' in capfdbinary.readouterr().out


def test_manpage_is_current():
    # The --body help names pil only when Pillow is there, as for just man.
    pytest.importorskip("PIL", reason="Requires PIL")
    script = DOC / "make_manpage.py"
    if not script.exists():  # pragma: no cover
        pytest.skip("No doc folder, as in an installed package")
    spec = importlib.util.spec_from_file_location("make_manpage", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    current = (DOC / "qr.1").read_text(encoding="utf-8")
    # The release hook sets the date and version in the .TH line.
    page = module.manpage(make_parser(), module.title_of(current))
    assert current == page, "doc/qr.1 is out of date: run just man"
    assert "\\-\\-rows" in page
    assert "factory\\-drawer" not in page


def test_qr_version_is_kept(tmp_path):
    out = tmp_path / "code.svg"
    main(["testtext", "--qr-version=5", f"--output={out}"])
    qr = qrcode.QRCode(version=5, image_factory="svg-path")
    qr.add_data("testtext")
    qr.make(fit=False)
    assert out.read_bytes() == qr.make_image().to_bytes()


@pytest.mark.parametrize(
    ("version", "cls", "kwargs"),
    [
        ("M3", qrcode.MicroQRCode, {"version": 3}),
        ("m3", qrcode.MicroQRCode, {"version": 3}),
        ("r13x43", qrcode.RMQRCode, {"version": "R13x43"}),
    ],
)
def test_qr_version_picks_the_kind_of_code(tmp_path, version, cls, kwargs):
    out = tmp_path / "code.svg"
    main(["1", f"--qr-version={version}", f"--output={out}"])
    qr = cls(image_factory="svg-path", **kwargs)
    qr.add_data("1")
    assert out.read_bytes() == qr.make_image().to_bytes()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--qr-version=41"], "--qr-version=41 isn't a version: use 1 to 40"),
        (["--qr-version=0"], "--qr-version=0 isn't a version: use 1 to 40"),
        (["--qr-version=banana"], "use 1 to 40, M1 to M4, or an rMQR version"),
        (["--micro", "--qr-version=5"], "isn't a Micro QR version: use M1 to M4"),
        (["--rmqr", "--qr-version=M2"], "is a Micro QR version, not --rmqr"),
        (["--rmqr", "--qr-version=3"], "isn't an rMQR version: give its name"),
        (["--micro", "--qr-version=R7x43"], "is an rMQR version, not --micro"),
        (["--rows=9", "--qr-version=R9x43"], "Give --rows or --qr-version"),
        (["--qr-version=1", "x" * 60], "The data doesn't fit --qr-version=1: "),
        (["--qr-version=M1", "abc"], "doesn't fit --qr-version=M1: Micro QR"),
    ],
)
def test_qr_version_errors(capsys, args, message):
    if len(args) == 1:
        args = [*args, "testtext"]
    with pytest.raises(SystemExit):
        main(args)
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("version", "level", "message"),
    [
        (1, "L", "M1 only detects errors"),
        (1, "M", "M1 only detects errors"),
        (1, "Q", "M1 only detects errors"),
        (1, "H", "M1 only detects errors"),
        (2, "Q", "M2 has no error correction level Q: use L or M"),
        (2, "H", "M2 has no error correction level H: use L or M"),
        (3, "Q", "M3 has no error correction level Q: use L or M"),
        (3, "H", "M3 has no error correction level H: use L or M"),
        (4, "H", "no error correction level H: use L, M or Q"),
    ],
)
def test_level_which_a_micro_qr_version_lacks(capsys, version, level, message):
    with pytest.raises(SystemExit):
        main(["1", f"--qr-version=M{version}", f"--error-correction={level}"])
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(("version", "level"), [(2, "M"), (3, "M"), (4, "Q")])
def test_highest_level_of_a_micro_qr_version(tmp_path, version, level):
    out = tmp_path / "code.svg"
    args = [f"--qr-version=M{version}", f"--error-correction={level}"]
    main(["1", *args, f"--output={out}"])
    qr = qrcode.MicroQRCode(
        version=version, error_correction=level, image_factory="svg-path"
    )
    qr.add_data("1")
    assert out.read_bytes() == qr.make_image().to_bytes()


def test_eye_styles(tmp_path):
    out = tmp_path / "code.svg"
    main(["testtext", "--eye=rounded", "--eye-center=circle", f"--output={out}"])
    expected = qrcode.make(
        "testtext", image_factory="svg-path", eye="rounded", eye_center="circle"
    ).to_bytes()
    assert out.read_bytes() == expected


def test_micro_eye_center(tmp_path):
    out = tmp_path / "code.svg"
    main(["1", "--micro", "--eye-center=circle", f"--output={out}"])
    qr = qrcode.MicroQRCode(image_factory="svg-path")
    qr.add_data("1")
    assert out.read_bytes() == qr.make_image(eye_center="circle").to_bytes()


@pytest.mark.parametrize("kind", ["--micro", "--rmqr"])
def test_eye_frame_of_a_small_code_is_an_error(capsys, kind):
    with pytest.raises(SystemExit):
        main(["1", kind, "--eye=rounded"])
    assert f"--eye can't be used with {kind}" in capsys.readouterr().err


@pytest.mark.parametrize("option", ["--eye=rounded", "--logo=logo.png"])
def test_text_factory_has_no_eyes_or_logo(capsys, option):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=text", option])
    name = option.split("=")[0]
    assert f"--factory=text doesn't take {name}" in capsys.readouterr().err


@pytest.mark.parametrize("destination", ["flag", "suffix", "terminal"])
def test_logo_does_not_change_implicit_text_output(
    capfd, monkeypatch, tmp_path, destination
):
    # Thirty digits fit a version 1 code at the default level M, but not at H.
    args = ["--qr-version=1", "0123456789" * 3]
    output_file = None
    if destination == "flag":
        args.append("--text")
    elif destination == "suffix":
        output_file = tmp_path / "code.txt"
        args.append(f"--output={output_file}")
    else:
        monkeypatch.setattr(os, "isatty", lambda _fd: True)

    main(args)
    without_logo = capfd.readouterr()
    expected = output_file.read_bytes() if output_file else without_logo.out

    main([*args, f"--logo={tmp_path / 'missing.png'}"])
    with_logo = capfd.readouterr()
    result = output_file.read_bytes() if output_file else with_logo.out
    assert result == expected
    assert not with_logo.err


@pytest.fixture
def logo(tmp_path):
    path = tmp_path / "logo.png"
    qrcode.make("logo", image_factory="png").save(path)
    return path


def test_logo_defaults_to_level_h(tmp_path, logo, capsys):
    out = tmp_path / "code.svg"
    main(["testtext", f"--logo={logo}", f"--output={out}"])
    expected = qrcode.make(
        "testtext",
        image_factory="svg-path",
        error_correction="H",
        embedded_image_path=str(logo),
    ).to_bytes()
    assert out.read_bytes() == expected
    assert not capsys.readouterr().err


def test_logo_warnings_are_the_scripts_own(tmp_path, logo, capsys):
    out = tmp_path / "code.svg"
    main(["testtext", f"--logo={logo}", "--error-correction=L", f"--output={out}"])
    err = capsys.readouterr().err
    assert err.startswith("qr: warning: Low error correction level")
    assert "warnings.warn" not in err


def test_logo_on_an_rmqr_code_is_an_error(capsys, logo):
    with pytest.raises(SystemExit):
        main(["1", "--rmqr", f"--logo={logo}"])
    assert "--logo can't be used with --rmqr" in capsys.readouterr().err


def test_missing_logo_is_an_error(tmp_path, capsys):
    missing = tmp_path / "missing.png"
    with pytest.raises(SystemExit):
        main(["testtext", f"--logo={missing}", f"--output={tmp_path / 'x.svg'}"])
    assert f"Can't read --logo={missing}: " in capsys.readouterr().err


def test_invert(capsys):
    main(["testtext", "--text", "--invert"])
    qr = qrcode.QRCode()
    qr.add_data("testtext")
    assert capsys.readouterr().out == qr.get_ascii(invert=True)


def test_invert_is_only_for_text(capsys):
    with pytest.raises(SystemExit):
        main(["testtext", "--factory=png", "--invert"])
    assert "--factory=png doesn't take --invert" in capsys.readouterr().err


def test_a_png_is_written_without_pillow(tmp_path):
    # The built-in writer is quicker, and makes the same picture as Pillow.
    out = tmp_path / "code.png"
    main(["testtext", "--fill-color=#1d3557", f"--output={out}"])
    expected = qrcode.make(
        "testtext", fill_color="#1d3557", image_factory=pure.PngImage
    ).to_bytes()
    assert out.read_bytes() == expected


def test_stdout_is_a_png_written_without_pillow(capfdbinary):
    with mock.patch("qrcode.console_scripts._stdout_is_tty", return_value=False):
        main(["testtext"])
    expected = qrcode.make("testtext", image_factory=pure.PngImage).to_bytes()
    assert capfdbinary.readouterr().out == expected


def test_pillow_writes_a_png_the_built_in_writer_cannot(tmp_path):
    # A colour with an alpha in hex is one which only Pillow reads.
    pytest.importorskip("PIL", reason="Requires PIL")
    out = tmp_path / "code.png"
    main(["testtext", "--fill-color=#1d355780", f"--output={out}"])
    expected = qrcode.make("testtext", fill_color="#1d355780").to_bytes()
    assert out.read_bytes() == expected


def test_pillow_reads_a_logo_which_is_not_a_png(tmp_path):
    Image = pytest.importorskip("PIL.Image", reason="Requires PIL")
    logo = tmp_path / "logo.jpg"
    Image.new("RGB", (20, 20), "red").save(logo)
    out = tmp_path / "code.png"
    main(["testtext", f"--logo={logo}", f"--output={out}"])
    expected = qrcode.make(
        "testtext", embedded_image_path=str(logo), error_correction="H"
    ).to_bytes()
    assert out.read_bytes() == expected


def test_a_colour_only_pillow_reads_is_an_error_without_it(capsys, tmp_path):
    if importlib.util.find_spec("PIL"):
        pytest.skip("Pillow reads the colour")
    with pytest.raises(SystemExit):
        main(["testtext", "--fill-color=#1d355780", f"--output={tmp_path / 'a.png'}"])
    assert "Invalid color '#1d355780'" in capsys.readouterr().err


def test_an_explicit_png_factory_does_not_fall_back(capsys, tmp_path):
    with pytest.raises(SystemExit):
        main(
            [
                "testtext",
                "--factory=png",
                "--fill-color=#1d355780",
                f"--output={tmp_path / 'a.png'}",
            ]
        )
    assert "Invalid color '#1d355780'" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("piped", "data"),
    [
        (b"testtext\n", b"testtext"),
        (b"testtext\r\n", b"testtext"),
        (b"testtext\n\n", b"testtext\n"),
        (b"testtext\r", b"testtext\r"),
        (b"testtext", b"testtext"),
    ],
)
def test_stdin_loses_one_trailing_newline(capfdbinary, piped, data):
    with mock.patch("sys.stdin") as mock_stdin:
        mock_stdin.fileno.side_effect = OSError
        mock_stdin.buffer.read.return_value = piped
        main(["--factory=svg"])
    expected = qrcode.make(data, image_factory="svg").to_bytes()
    assert capfdbinary.readouterr().out == expected


@pytest.mark.parametrize(
    ("stdin", "argument"),
    [
        (io.StringIO("中文\r\n"), "中文"),
        (io.StringIO("\udcff\n"), "\udcff"),
        (io.BytesIO(b"\xff\n\n"), "\udcff\n"),
        (io.TextIOWrapper(io.BytesIO(b"\xff\n"), encoding="utf-8"), "\udcff"),
    ],
)
def test_stdin_matches_data_argument(capsys, stdin, argument):
    with mock.patch("sys.stdin", stdin):
        main(["--text"])
    output = capsys.readouterr().out
    main(["--text", argument])
    assert output == capsys.readouterr().out


def test_data_argument_keeps_its_newline(capfdbinary):
    main(["testtext\n", "--factory=svg"])
    expected = qrcode.make(b"testtext\n", image_factory="svg").to_bytes()
    assert capfdbinary.readouterr().out == expected


def test_logo_ratio(tmp_path, logo):
    out = tmp_path / "code.svg"
    main(["testtext", f"--logo={logo}", "--logo-ratio=0.2", f"--output={out}"])
    expected = qrcode.make(
        "testtext",
        image_factory="svg-path",
        error_correction="H",
        embedded_image_path=str(logo),
        embedded_image_ratio=0.2,
    ).to_bytes()
    assert out.read_bytes() == expected


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--logo-ratio=0.3"], "--logo-ratio is for --logo"),
        (["--logo-ratio=0"], "expected a number more than 0 and at most 1, got '0'"),
        (["--logo-ratio=1.5"], "got '1.5'"),
        (["--logo-ratio=big"], "got 'big'"),
    ],
)
def test_logo_ratio_errors(capsys, args, message):
    with pytest.raises(SystemExit):
        main(["testtext", *args])
    assert message in capsys.readouterr().err


def test_options_for_the_default_factory(tmp_path):
    pytest.importorskip("PIL", reason="Requires PIL")
    out = tmp_path / "code.jpg"
    main(["testtext", "--fill-color=#1d3557", f"--output={out}"])
    assert out.read_bytes()[:3] == b"\xff\xd8\xff"


@pytest.mark.parametrize("installed", [True, False])
def test_version(installed, monkeypatch, capsys):
    def version(name):
        if not installed:
            raise metadata.PackageNotFoundError(name)
        return "1.2.3"

    monkeypatch.setattr(metadata, "version", version)
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert capsys.readouterr().out == ("1.2.3\n" if installed else "unknown\n")


def test_version_is_only_looked_up_when_asked(monkeypatch, tmp_path):
    def version(name):
        raise AssertionError("looked up the version")

    monkeypatch.setattr(metadata, "version", version)
    main(["test", f"--output={tmp_path / 'code.png'}"])
