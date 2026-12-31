import base64
import io
import re

import pytest

import qrcode
from qrcode.console_scripts import main
from qrcode.image.text import TextImage


def make_qr(data="text", **kwargs):
    qr = qrcode.QRCode(**kwargs)
    qr.add_data(data)
    return qr


@pytest.mark.parametrize("factory", [TextImage, "text", "TEXT"])
def test_factory_matches_get_ascii(factory):
    qr = make_qr()
    img = qr.make_image(factory)
    assert isinstance(img, TextImage)
    assert str(img) == qr.get_ascii()
    assert str(img) == img.get_image()


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"invert": True}, {"invert": True}),
        ({"tty": True}, {"tty": True}),
        ({"tty": True, "invert": False}, {"tty": True}),
    ],
)
def test_options_match_get_ascii(options, expected):
    qr = make_qr()
    assert str(qr.make_image(TextImage, **options)) == qr.get_ascii(**expected)


@pytest.mark.parametrize("code", [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode])
def test_borderless_tty_paints_the_last_row(code):
    qr = code(border=0)
    qr.add_data("12345")
    last = qr.get_ascii(tty=True).splitlines()[-1]

    # Paint every upper half, including dark modules on light terminals.
    # Leave the unused lower halves in the terminal's own background.
    assert last.endswith("\x1b[0m")
    runs = re.findall(r"\x1b\[38;5;(232|255)m(▀+)", last)
    assert "".join(f"\x1b[38;5;{color}m{blocks}" for color, blocks in runs) == last[:-4]
    assert [
        color == "232" for color, blocks in runs for _ in blocks
    ] == qr.get_matrix()[-1]


def test_lines_are_half_as_many_as_rows():
    qr = make_qr(border=2)
    lines = str(qr.make_image("text")).splitlines()
    size = qr.modules_count + 4
    assert len(lines) == (size + 1) // 2
    assert {len(line) for line in lines} == {size}


@pytest.mark.parametrize("option", ["invert", "tty"])
def test_options_must_be_booleans(option):
    with pytest.raises(TypeError, match=f"{option} must be a boolean"):
        make_qr().make_image(TextImage, **{option: 1})


def test_rejects_image_options():
    with pytest.raises(TypeError, match="unexpected arguments: fill_color"):
        make_qr().make_image(TextImage, fill_color="red")


def test_to_bytes_is_utf8():
    img = make_qr().make_image(TextImage)
    assert img.to_bytes() == str(img).encode("utf-8")
    assert img.to_bytes(format="text") == img.to_bytes()


def test_save_to_path_and_streams(tmp_path):
    img = make_qr().make_image(TextImage)
    path = tmp_path / "code.txt"
    img.save(path)
    assert path.read_bytes() == img.to_bytes()
    img.save(str(tmp_path / "plain"))
    assert (tmp_path / "plain").read_bytes() == img.to_bytes()

    binary = io.BytesIO()
    img.save(binary)
    assert binary.getvalue() == img.to_bytes()

    text = io.StringIO()
    img.save(text)
    assert text.getvalue() == str(img)


def test_save_rejects_an_image_suffix(tmp_path):
    img = make_qr().make_image(TextImage)
    with pytest.raises(ValueError, match="only writes TEXT"):
        img.save(tmp_path / "code.png")
    img.save(tmp_path / "code.png", format="TEXT")
    assert (tmp_path / "code.png").read_bytes() == img.to_bytes()
    with pytest.raises(ValueError, match="Cannot set TextImage type to PNG"):
        img.to_bytes(format="PNG")


def test_image_factories_reject_a_txt_suffix(tmp_path):
    with pytest.raises(ValueError, match="Cannot save as TEXT"):
        qrcode.make("text", image_factory="png").save(tmp_path / "code.txt")


def test_data_uri():
    img = make_qr().make_image(TextImage)
    prefix = "data:text/plain;charset=utf-8;base64,"
    uri = img.to_data_uri()
    assert uri.startswith(prefix)
    assert base64.b64decode(uri.removeprefix(prefix)) == img.to_bytes()


def test_show_prints(capsys):
    img = make_qr().make_image(TextImage)
    img.show()
    assert capsys.readouterr().out == str(img)


def test_cli_factory_text(capsys):
    main(["text", "--factory=text"])
    assert capsys.readouterr().out == make_qr().get_ascii()


def test_cli_factory_text_rejects_colors(capsys):
    with pytest.raises(SystemExit):
        main(["text", "--factory=text", "--fill-color=red"])
    assert "--factory=text doesn't take --fill-color" in capsys.readouterr().err


def test_cli_txt_suffix_writes_text(tmp_path):
    out = tmp_path / "code.TXT"
    main(["text", f"--output={out}", "--fill-color=red", "--factory-drawer=circle"])
    assert out.read_text(encoding="utf-8") == make_qr().get_ascii()


def test_cli_factory_text_to_an_image_suffix_is_an_error(tmp_path, capsys):
    with pytest.raises(SystemExit):
        main(["text", "--factory=text", f"--output={tmp_path / 'code.png'}"])
    assert "the text factory doesn't write PNG files" in capsys.readouterr().err


def test_cli_factory_text_has_no_drawers(capsys):
    with pytest.raises(SystemExit):
        main(["text", "--factory=text", "--factory-drawer=circle"])
    assert "--factory=text doesn't take --body" in capsys.readouterr().err
