import os
import subprocess
import sys
from unittest import mock

import pytest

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


def test_factory_drawer_none(capsys):
    pytest.importorskip("PIL", reason="Requires PIL")
    with pytest.raises(SystemExit):
        main(["testtext", "--factory", "pil", "--factory-drawer", "nope"])
    assert "The selected factory has no drawer aliases" in capsys.readouterr()[1]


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


    def test_box_size_and_border_options(self):
        with mock.patch("qrcode.QRCode") as mock_qr:
            mock_qr.return_value.make_image.return_value = mock.Mock()
            main(["--box-size=20", "--border=2", "hello"])
            mock_qr.assert_called_once()
            _, kwargs = mock_qr.call_args
            self.assertEqual(kwargs["box_size"], 20)
            self.assertEqual(kwargs["border"], 2)

    def test_invalid_box_size_or_border_exits(self):
        with self.assertRaises(SystemExit):
            main(["--box-size=0", "hello"])
        with self.assertRaises(SystemExit):
            main(["--border=-1", "hello"])
