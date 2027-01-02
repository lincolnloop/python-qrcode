import io
import subprocess
import sys
import warnings
from unittest import mock

import pytest

import qrcode
import qrcode.util
from qrcode.exceptions import DataOverflowError
from qrcode.image.base import BaseImage
from qrcode.image.pure import PyPNGImage
from qrcode.micro import MicroQRCode
from qrcode.tests.consts import UNICODE_TEXT
from qrcode.util import MODE_8BIT_BYTE, MODE_ALPHA_NUM, MODE_NUMBER, QRData


def test_basic():
    qr = qrcode.QRCode(version=1)
    qr.add_data("a")
    qr.make(fit=False)


def test_large():
    qr = qrcode.QRCode(version=27)
    qr.add_data("a")
    qr.make(fit=False)


def test_glog_zero_data_with_leading_zeros():
    """Regression test for issue #330: glog(0) ValueError with zero-heavy data."""
    qr = qrcode.QRCode(
        version=6,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
        mask_pattern=0,
    )
    qr.add_data("http://test.com/abc" + "000" * 90)
    qr.make()


def test_glog_zero_binary_data_at_capacity():
    """Regression test for issue #423: glog(0) with binary null bytes at capacity limit."""
    from qrcode.util import MODE_8BIT_BYTE, QRData

    # Version 5 + Q = 60 bytes capacity, data padded with trailing null bytes
    data = (
        b"\x00\x00\x00\x00\x00\x00\x00\x01\x00\x00\x00\x16"
        b"Hello from kakaworld!!" + b"\x00" * 26
    )
    assert len(data) == 60
    qr = qrcode.QRCode(version=5, error_correction=qrcode.constants.ERROR_CORRECT_Q)
    qr.add_data(QRData(data, mode=MODE_8BIT_BYTE))
    qr.make(fit=False)


def test_invalid_version():
    with pytest.raises(ValueError):
        qrcode.QRCode(version=42)


def test_change_version_after_make():
    qr = qrcode.QRCode(version=1, mask_pattern=0)
    qr.add_data("hello")
    qr.make()
    qr.version = 2

    expected = qrcode.QRCode(version=2, mask_pattern=0)
    expected.add_data("hello")
    assert qr.get_matrix() == expected.get_matrix()


def test_invalid_border():
    with pytest.raises(ValueError):
        qrcode.QRCode(border=-1)


@pytest.mark.parametrize("border", [-0.5, -0.1])
def test_negative_fractional_border(border):
    # int() truncates toward zero, so these used to be stored as a border
    # of 0 instead of being rejected like -1.
    with pytest.raises(ValueError, match="Invalid border"):
        qrcode.QRCode(border=border)

    qr = qrcode.QRCode()
    qr.add_data("test")
    with pytest.raises(ValueError, match="Invalid border"):
        qr.get_matrix(border=border)
    qr.border = border
    with pytest.raises(ValueError, match="Invalid border"):
        qr.make_image()


def test_overflow():
    qr = qrcode.QRCode(version=1)
    qr.add_data("abcdefghijklmno")
    with pytest.raises(DataOverflowError):
        qr.make(fit=False)


def test_add_qrdata():
    qr = qrcode.QRCode(version=1)
    data = QRData("a")
    qr.add_data(data)
    qr.make(fit=False)


def test_fit():
    qr = qrcode.QRCode()
    qr.add_data("a")
    qr.make()
    assert qr.version == 1
    qr.add_data("bcdefghijklmno")
    qr.make()
    assert qr.version == 2


def test_mode_number():
    qr = qrcode.QRCode()
    qr.add_data("1234567890123456789012345678901234", optimize=0)
    qr.make()
    assert qr.version == 1
    assert qr.data_list[0].mode == MODE_NUMBER


def test_mode_alpha():
    qr = qrcode.QRCode()
    qr.add_data("ABCDEFGHIJ1234567890", optimize=0)
    qr.make()
    assert qr.version == 1
    assert qr.data_list[0].mode == MODE_ALPHA_NUM


def test_regression_mode_comma():
    qr = qrcode.QRCode()
    qr.add_data(",", optimize=0)
    qr.make()
    assert qr.data_list[0].mode == MODE_8BIT_BYTE


def test_mode_8bit():
    qr = qrcode.QRCode()
    qr.add_data("abcABC" + UNICODE_TEXT, optimize=0)
    qr.make()
    assert qr.version == 1
    assert qr.data_list[0].mode == MODE_8BIT_BYTE


def test_mode_8bit_newline():
    qr = qrcode.QRCode()
    qr.add_data("ABCDEFGHIJ1234567890\n", optimize=0)
    qr.make()
    assert qr.data_list[0].mode == MODE_8BIT_BYTE


def test_make_image_with_wrong_pattern():
    with pytest.raises(TypeError):
        qrcode.QRCode(mask_pattern="string pattern")

    with pytest.raises(ValueError):
        qrcode.QRCode(mask_pattern=-1)

    with pytest.raises(ValueError):
        qrcode.QRCode(mask_pattern=42)


def test_best_mask_pattern_includes_format_info():
    """Mask evaluation should use the complete symbol per ISO 18004 §7.8.3.1."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L)
    qr.add_data("hello")
    qr.best_fit()
    qr.data_cache = qrcode.util.create_data(
        qr.version, qr.error_correction, qr.data_list
    )
    # The old code zeroed out format info, version info, and the dark module
    # during mask evaluation, which violated the spec and selected mask 2 for
    # this input. With the complete symbol evaluated, the correct mask is 7.
    assert qr.best_mask_pattern() == 7


def test_mask_pattern_of_the_iso_example():
    """Annex I of ISO 18004 encodes "01234567" at version 1-M, with mask 2."""
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M)
    qr.add_data("01234567")
    qr.make()

    assert qr.version == 1
    assert qr.best_mask_pattern() == 2


@pytest.mark.parametrize("version", [1, 7, 40])
def test_both_copies_of_format_word_skip_timing_patterns(version):
    qr = qrcode.QRCode(version=version)
    qr.add_data("123")
    for level in range(4):
        qr.error_correction = level
        for pattern in range(8):
            qr.makeImpl(False, pattern)
            bits = qrcode.util.BCH_type_info((level << 3) | pattern)
            expected = [bool(bits & (1 << i)) for i in range(15)]
            column = [row[8] for row in qr.modules]
            row = qr.modules[8]
            assert column[:6] + column[7:9] + column[-7:] == expected
            assert row[:6] + row[7:8] + row[-8:] == expected[::-1]
            assert column[-8] is True


@pytest.mark.parametrize("version", [1, 2, 7, 32, 40])
@pytest.mark.parametrize("level", range(4))
def test_packed_masks_match_individual_trials(version, level):
    class ModuleByModule(qrcode.QRCode):
        """Subclasses use the original walk so they can move reserved modules."""

    qr = qrcode.QRCode(version=version, error_correction=level)
    reference = ModuleByModule(version=version, error_correction=level)
    qr.add_data("abc123")
    reference.add_data("abc123")
    with mock.patch.object(
        qrcode.util, "_packed_penalty", wraps=qrcode.util._packed_penalty
    ) as penalty:
        best = qr.best_mask_pattern()
    winner = qr.modules
    scores = []
    for pattern in range(8):
        reference.makeImpl(False, pattern)
        assert penalty.call_args_list[pattern].args == (
            qrcode.util._dark_bits(reference.modules),
            len(reference.modules),
        )
        scores.append(qrcode.util.lost_point(reference.modules))
        qr.makeImpl(False, pattern)
        assert qr.modules == reference.modules
        if pattern == best:
            assert winner == reference.modules
    assert best == scores.index(min(scores))


@pytest.mark.parametrize("mask_pattern", [None, 0, 5])
@pytest.mark.parametrize("make_first", [False, True])
def test_best_mask_pattern_preserves_matrix(mask_pattern, make_first):
    """Trying each mask leaves the matrix of the mask the code uses (#455)."""
    qr = qrcode.QRCode(mask_pattern=mask_pattern)
    qr.add_data("01234567")
    if make_first:
        qr.make()

    assert qr.best_mask_pattern() == 2

    expected = qrcode.QRCode(mask_pattern=2 if mask_pattern is None else mask_pattern)
    expected.add_data("01234567")
    assert qr.get_matrix() == expected.get_matrix()


@pytest.mark.parametrize("factory", [qrcode.QRCode, MicroQRCode])
def test_make_reuses_the_trial_of_the_best_mask(factory, monkeypatch):
    """make() keeps the matrix its mask trials made rather than making it again."""
    calls = []
    real = factory.makeImpl
    monkeypatch.setattr(
        factory, "makeImpl", lambda self, *args: calls.append(args) or real(self, *args)
    )
    qr = factory()
    qr.add_data("01234567")
    qr.make()

    # Standard QR unpacks the winner directly. Micro QR tries four matrices.
    assert calls == ([] if factory is qrcode.QRCode else [(False, i) for i in range(4)])
    expected = factory(mask_pattern=qr.best_mask_pattern())
    expected.add_data("01234567")
    assert qr.get_matrix() == expected.get_matrix()


def test_standard_qr_uses_only_packed_layouts():
    from qrcode import main

    main._qr_layout.cache_clear()
    with (
        mock.patch.dict(main.precomputed_qr_blanks, clear=True),
        mock.patch.dict(main._data_placements, clear=True),
    ):
        qr = qrcode.QRCode(version=5, mask_pattern=3)
        qr.add_data("single mask")
        qr.make()
        layout = main._qr_layout(5)
        assert set(layout.masks) == {3}

        qr.mask_pattern = None
        qr.make()
        assert set(layout.masks) == set(range(8))
        assert not main.precomputed_qr_blanks
        assert not main._data_placements


def test_make_remakes_a_mask_which_was_not_the_last_trial():
    """An override of best_mask_pattern() choosing another mask gets that one."""

    class OtherMask(qrcode.QRCode):
        def best_mask_pattern(self):
            return (super().best_mask_pattern() + 1) % 8

    qr = OtherMask()
    qr.add_data("01234567")
    qr.make()

    expected = qrcode.QRCode(mask_pattern=3)
    expected.add_data("01234567")
    assert qr.get_matrix() == expected.get_matrix()


def test_mask_pattern_setter():
    qr = qrcode.QRCode()

    with pytest.raises(TypeError):
        qr.mask_pattern = "string pattern"

    with pytest.raises(ValueError):
        qr.mask_pattern = -1

    with pytest.raises(ValueError):
        qr.mask_pattern = 8


@pytest.mark.parametrize(
    "bad", [-1, 4, 7, 100, 1.9, -0.5, None, True, False, "X", "high", "1", ""]
)
def test_invalid_error_correction(bad):
    with pytest.raises(ValueError, match="Invalid error correction"):
        qrcode.QRCode(error_correction=bad)

    qr = qrcode.QRCode()
    with pytest.raises(ValueError, match="Invalid error correction"):
        qr.error_correction = bad
    assert qr.error_correction == qrcode.constants.ERROR_CORRECT_M


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("L", qrcode.ERROR_CORRECT_L),
        ("l", qrcode.ERROR_CORRECT_L),
        ("M", qrcode.ERROR_CORRECT_M),
        ("m", qrcode.ERROR_CORRECT_M),
        ("Q", qrcode.ERROR_CORRECT_Q),
        ("q", qrcode.ERROR_CORRECT_Q),
        ("H", qrcode.ERROR_CORRECT_H),
        ("h", qrcode.ERROR_CORRECT_H),
    ],
)
def test_string_error_correction(name, expected):
    qr = qrcode.QRCode(error_correction=name)
    assert qr.error_correction == expected

    qr2 = qrcode.QRCode()
    qr2.error_correction = name
    assert qr2.error_correction == expected


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (qrcode.constants.ERROR_CORRECT_L, qrcode.constants.ERROR_CORRECT_H),
        (qrcode.constants.ERROR_CORRECT_H, qrcode.constants.ERROR_CORRECT_L),
    ],
)
def test_change_error_correction_after_make(before, after):
    qr = qrcode.QRCode(error_correction=before, mask_pattern=0)
    qr.add_data("hello" * 10)
    qr.make()
    qr.error_correction = after

    expected = qrcode.QRCode(error_correction=after, mask_pattern=0)
    expected.add_data("hello" * 10)
    assert qr.get_matrix() == expected.get_matrix()
    # Also the version, which was fitted to the data at the old level.
    assert qr.version == expected.version


@pytest.mark.parametrize("pattern", [0, None])
def test_change_mask_pattern_after_make(pattern):
    qr = qrcode.QRCode(mask_pattern=1)
    qr.add_data("hello")
    qr.make()
    qr.mask_pattern = pattern

    expected = qrcode.QRCode(mask_pattern=pattern)
    expected.add_data("hello")
    assert qr.get_matrix() == expected.get_matrix()


def test_qrcode_bad_factory():
    with pytest.raises(ValueError, match="Invalid image factory"):
        qrcode.QRCode(image_factory="not_BaseImage")

    with pytest.raises(TypeError, match="Invalid image factory"):
        qrcode.QRCode(image_factory=dict)


@pytest.mark.parametrize("factory", [dict, object()])
def test_make_image_bad_factory(factory):
    qr = qrcode.QRCode()
    qr.add_data("test")

    with pytest.raises(TypeError, match="Invalid image factory"):
        qr.make_image(image_factory=factory)


def test_make_image_unknown_factory_name():
    qr = qrcode.QRCode()
    qr.add_data("test")

    with pytest.raises(ValueError, match="Invalid image factory"):
        qr.make_image(image_factory="not_BaseImage")


def test_bad_factory_checked_with_optimizations(tmp_path):
    # An assert would be skipped under python -O.
    script = "import qrcode; qrcode.QRCode(image_factory=dict)"
    result = subprocess.run(
        [sys.executable, "-O", "-c", script],
        capture_output=True,
        text=True,
        check=False,
    )

    assert "TypeError: Invalid image factory" in result.stderr


def test_qrcode_factory():
    class MockFactory(BaseImage):
        drawrect = mock.Mock()
        new_image = mock.Mock()
        save = mock.Mock()

    qr = qrcode.QRCode(image_factory=MockFactory)
    qr.add_data(UNICODE_TEXT)
    qr.make_image()
    assert MockFactory.new_image.called
    assert MockFactory.drawrect.called


def test_optimize():
    qr = qrcode.QRCode()
    text = "A1abc12345def1HELLOa"
    qr.add_data(text, optimize=4)
    qr.make()
    # Splitting out the short numeric and alphanumeric runs would cost more
    # in chunk headers than it saves.
    assert [d.mode for d in qr.data_list] == [MODE_8BIT_BYTE]
    assert qr.version == 2


def test_optimize_is_never_larger_than_not_optimizing():
    # The alphanumeric runs either side of the digits used to be split off
    # into byte mode, which made a larger QR code than not optimizing at all.
    text = "A" * 14 + "1" * 20 + "B"
    qr = qrcode.QRCode()
    qr.add_data(text)
    qr.make()
    assert [(d.mode, len(d)) for d in qr.data_list] == [
        (MODE_ALPHA_NUM, 14),
        (MODE_NUMBER, 20),
        (MODE_ALPHA_NUM, 1),
    ]
    assert qr.version == 2

    qr = qrcode.QRCode()
    qr.add_data(text, optimize=0)
    qr.make()
    assert qr.version == 2


def test_optimize_short_data():
    # Data no longer than the old optimize length is split too.
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data("1111111a")
    qr.make()
    assert [d.mode for d in qr.data_list] == [MODE_NUMBER, MODE_8BIT_BYTE]
    assert qr.version == 1


def test_optimize_for_the_version():
    # Split for versions 1 to 9, the seven digit runs would need version 11,
    # but with the longer chunk lengths of version 10 they are better left in
    # the byte chunk, which fits version 10.
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data("a1234567" * 15)
    assert len(qr.data_list) == 30
    qr.make()
    assert qr.version == 10
    assert [(d.mode, len(d)) for d in qr.data_list] == [
        (MODE_8BIT_BYTE, 113),
        (MODE_NUMBER, 7),
    ]


@pytest.mark.parametrize(
    ("factory", "more"),
    [
        (qrcode.QRCode, b"a" * 24),
        (MicroQRCode, b"1234567"),
        (qrcode.RMQRCode, b"a" * 16),
    ],
)
def test_version_refits_when_more_data_is_added(factory, more):
    qr = factory()
    qr.add_data("1")
    previous = qr.version
    qr.add_data(more)

    fresh = factory()
    fresh.add_data("1")
    fresh.add_data(more)
    assert previous != fresh.version
    assert qr.version == fresh.version
    assert qr.get_matrix() == fresh.get_matrix()


@pytest.mark.parametrize("factory", [qrcode.QRCode, MicroQRCode, qrcode.RMQRCode])
def test_version_refits_after_editing_a_chunk(factory):
    chunk = QRData("1")
    qr = factory()
    qr.add_data(chunk)
    small = qr.version

    chunk.data = b"1" * (40 if factory is qrcode.QRCode else 20)
    fresh = factory()
    fresh.add_data(chunk)
    assert fresh.version != small
    assert qr.version == fresh.version

    qr.data_list[:] = [QRData("1")]
    assert qr.version == small


def test_appending_keeps_an_explicit_version():
    qr = qrcode.QRCode(version=1)
    qr.add_data("1")
    qr.make()
    qr.add_data(b"a" * 24)
    assert qr.version == 1
    with pytest.raises(DataOverflowError):
        qr.make(fit=False)


@pytest.mark.parametrize(
    ("factory", "large"),
    [
        (qrcode.QRCode, b"a" * 24),
        (MicroQRCode, b"12345678"),
        (qrcode.RMQRCode, b"a" * 16),
    ],
)
def test_make_can_shrink_after_replacing_data_list(factory, large):
    qr = factory()
    qr.add_data(large)
    qr.make()
    previous = qr.version

    qr.data_list[:] = [QRData("1")]
    qr.make()
    fresh = factory()
    fresh.add_data(QRData("1"))
    assert previous != fresh.version
    assert qr.version == fresh.version
    assert qr.get_matrix() == fresh.get_matrix()


@pytest.mark.parametrize("factory", [qrcode.QRCode, MicroQRCode])
def test_mask_trials_use_the_current_data_list(factory):
    qr = factory()
    qr.add_data("1")
    qr.make()
    qr.data_list[0] = QRData("23")

    fresh = factory()
    fresh.add_data(QRData("23"))
    assert qr.best_mask_pattern() == fresh.best_mask_pattern()
    assert qr.get_matrix() == fresh.get_matrix()


@pytest.mark.parametrize("factory", [qrcode.QRCode, MicroQRCode, qrcode.RMQRCode])
@pytest.mark.parametrize("field", ["data", "mode"])
def test_editing_a_chunk_invalidates_cached_codewords(factory, field):
    chunk = QRData("123")
    qr = factory()
    qr.add_data(chunk)
    original = qr.get_matrix()

    if field == "data":
        chunk.data = b"321"
    else:
        chunk.mode = MODE_8BIT_BYTE
    fresh = factory()
    fresh.add_data(QRData(chunk.data, mode=chunk.mode))
    assert original != fresh.get_matrix()
    assert qr.get_matrix() == fresh.get_matrix()
    assert qr.capacity() == fresh.capacity()


def test_edited_optimized_chunk_survives_another_split():
    qr = qrcode.QRCode()
    qr.add_data("abc")
    qr.make()
    qr.data_list[0].data = b"xyz"
    qr.add_data("12345")

    fresh = qrcode.QRCode()
    fresh.add_data(QRData("xyz"))
    fresh.add_data("12345")
    assert qr.get_matrix() == fresh.get_matrix()


def test_data_list_changed_directly():
    qr = qrcode.QRCode()
    qr.add_data("hello")
    qr.data_list.append(QRData("12345"))
    qr.add_data("WORLD")
    qr.make()
    assert [d.data for d in qr.data_list] == [b"hello", b"12345", b"WORLD"]


def _count_splits(monkeypatch):
    calls = []
    optimal_data_chunks = qrcode.util.optimal_data_chunks

    def counting(data, **kwargs):
        calls.append(kwargs["version"])
        return optimal_data_chunks(data, **kwargs)

    monkeypatch.setattr(qrcode.util, "optimal_data_chunks", counting)
    return calls


def test_add_data_splits_each_item_once_per_header_size(monkeypatch):
    calls = _count_splits(monkeypatch)
    qr = qrcode.QRCode()
    items = [f"ID{i:06d}".encode() for i in range(100)]
    for item in items:
        qr.add_data(item)
    assert calls == []
    qr.make()
    assert 10 <= qr.version <= 26
    assert calls == [10] * len(items)
    assert [chunk.data for chunk in qr.data_list] == items


def test_append_after_fitting_uses_requested_header_widths():
    qr = qrcode.QRCode()
    qr.add_data(b"abc123456def")
    qr.add_data(b"x" * 300)
    qr.make()
    assert qr.version >= 10
    assert qr.data_list[0].data == b"abc123456def"
    qr.add_data(b"tail")
    assert [c.data for c in qr.data_list] == [
        b"abc",
        b"123456",
        b"def",
        b"x" * 300,
        b"tail",
    ]
    qr.make()
    assert [c.data for c in qr.data_list] == [b"abc123456def", b"x" * 300, b"tail"]


def test_appending_after_changing_version_resplits_the_prefix():
    qr = qrcode.QRCode(version=9)
    qr.add_data(b"abc123456def")
    qr.version = 10
    qr.add_data(b"tail")
    assert [c.data for c in qr.data_list] == [b"abc123456def", b"tail"]


@pytest.mark.parametrize("factory", [qrcode.QRCode, MicroQRCode, qrcode.RMQRCode])
def test_append_keeps_fixed_chunks_and_detects_edits(factory):
    chunk = QRData(b"1")
    qr = factory()
    qr.add_data(chunk)
    qr.add_data(b"2")
    chunk.data = b"3"
    qr.add_data(b"4")
    assert qr.data_list[0] is chunk
    assert [c.data for c in qr.data_list] == [b"3", b"2", b"4"]
    fresh = factory()
    for value in (b"3", b"2", b"4"):
        fresh.add_data(value)
    assert qr.get_matrix() == fresh.get_matrix()


@pytest.mark.parametrize("refit", [False, True])
def test_append_does_not_share_old_generated_chunks(refit):
    qr = qrcode.QRCode()
    qr.add_data(b"abc123456def")
    if refit:
        qr.add_data(b"x" * 300)
    old = qr.data_list
    if refit:
        qr.make()
        old[0].data = b"edit to the old version"
    qr.add_data(b"tail")
    old[0].data = b"edit after appending"
    assert [c.data for c in qr.data_list[:3]] == [b"abc", b"123456", b"def"]
    assert qr.data_list[-1].data == b"tail"


def test_append_does_not_combine_items_or_rescan_earlier_bytes(monkeypatch):
    qr = qrcode.QRCode()
    qr.add_data(b"one")
    assert qr.data_list[0].data == b"one"
    seen = []
    measure = qrcode.util.fewest_data_bits

    def count(data):
        seen.append(data)
        return measure(data)

    monkeypatch.setattr(qrcode.util, "fewest_data_bits", count)
    qr.add_data(b"two")
    qr.add_data(b"three")
    assert seen == [b"two", b"three"]
    assert [c.data for c in qr.data_list] == [b"one", b"two", b"three"]


def test_best_fit_uses_the_split_of_data_list(monkeypatch):
    calls = _count_splits(monkeypatch)
    qr = qrcode.QRCode()
    qr.add_data("abc123")
    assert qr.data_list[0].data == b"abc"
    assert calls == [1]
    qr.make()
    assert calls == [1]


@pytest.mark.parametrize("version", [None, 10])
def test_best_fit_skips_versions_too_small_for_the_data(monkeypatch, version):
    calls = _count_splits(monkeypatch)
    qr = qrcode.QRCode(
        version=version, error_correction=qrcode.constants.ERROR_CORRECT_L
    )
    qr.add_data("a1b2c3d4" * 300)
    qr.make()

    assert qr.version > 27
    assert calls == [27]


def test_deferred_split_still_uses_requested_version_after_failed_fit():
    qr = qrcode.QRCode(version=10, error_correction="H")
    data = b"abc123456def" + b"x" * 1800
    qr.add_data(data)
    with pytest.raises(DataOverflowError):
        qr.best_fit()
    qr.version = None
    assert [c.data for c in qr.data_list] == [data]
    qr.clear()
    assert qr.data_list == []


def test_data_list_before_fitting_uses_original_version_even_after_capacity():
    qr = qrcode.QRCode()
    data = b"abc123456def" + b"x" * 1800
    qr.add_data(data)
    assert qr.capacity() > 0
    # Neither querying a different size nor setting a new version retroactively
    # changes the split exposed by the preceding add_data().
    qr.version = 27
    assert [c.data for c in qr.data_list] == [b"abc", b"123456", data[9:]]
    qr.make()
    assert [c.data for c in qr.data_list] == [data]


def test_data_list_edits_before_fitting_override_deferred_input():
    qr = qrcode.QRCode()
    qr.add_data(b"abc123456def" + b"x" * 1800)
    qr.data_list[0].data = b"xy"
    del qr.data_list[1:]
    qr.make()
    fresh = qrcode.QRCode()
    fresh.add_data(b"xy")
    assert qr.get_matrix() == fresh.get_matrix()


def test_append_supplied_chunk_watches_edits_after_deferred_input(monkeypatch):
    calls = _count_splits(monkeypatch)
    qr = qrcode.QRCode()
    qr.add_data(b"abc")
    fixed = QRData("12")
    qr.add_data(fixed)
    fixed.data = b"34"
    qr.make()
    assert calls == [1]
    assert qr.data_list[-1] is fixed
    fresh = qrcode.QRCode()
    fresh.add_data(b"abc")
    fresh.add_data(b"34")
    assert qr.get_matrix() == fresh.get_matrix()


def test_best_fit_splits_again_when_data_list_was_changed(monkeypatch):
    calls = _count_splits(monkeypatch)
    qr = qrcode.QRCode()
    qr.add_data("abc123")
    qr.data_list = [QRData(b"abc")]
    qr.make()

    assert calls == [1]
    assert qr.data_list == [qr.data_list[0]]
    assert qr.data_list[0].data == b"abc"


def test_optimize_short():
    qr = qrcode.QRCode()
    text = "A1abc1234567def1HELLOa"
    qr.add_data(text, optimize=7)
    qr.make()
    assert len(qr.data_list) == 3
    assert [d.mode for d in qr.data_list] == [
        MODE_8BIT_BYTE,
        MODE_NUMBER,
        MODE_8BIT_BYTE,
    ]
    assert qr.version == 2


def test_optimize_longer_than_data():
    qr = qrcode.QRCode()
    text = "ABCDEFGHIJK"
    qr.add_data(text, optimize=12)
    assert len(qr.data_list) == 1
    assert qr.data_list[0].mode == MODE_ALPHA_NUM


def test_optimize_size():
    text = "A1abc12345123451234512345def1HELLOHELLOHELLOHELLOa" * 5

    qr = qrcode.QRCode()
    qr.add_data(text)
    qr.make()
    assert qr.version == 10

    qr = qrcode.QRCode()
    qr.add_data(text, optimize=0)
    qr.make()
    assert qr.version == 11


def test_qrdata_repr():
    data = b"hello"
    data_obj = qrcode.util.QRData(data)
    assert repr(data_obj) == repr(data)


def test_print_ascii_stdout():
    qr = qrcode.QRCode()
    with mock.patch("sys.stdout") as fake_stdout:
        fake_stdout.isatty.return_value = None
        with pytest.raises(OSError):
            qr.print_ascii(tty=True)
        assert fake_stdout.isatty.called


def test_print_ascii():
    qr = qrcode.QRCode(border=0)
    f = io.StringIO()
    qr.print_ascii(out=f)
    printed = f.getvalue()
    f.close()
    expected = "\u2588\u2580\u2580\u2580\u2580\u2580\u2588"
    assert printed[: len(expected)] == expected

    f = io.StringIO()
    f.isatty = lambda: True
    qr.print_ascii(out=f, tty=True)
    printed = f.getvalue()
    f.close()
    expected = "\x1b[48;5;232m\x1b[38;5;255m" + "\xa0\u2584\u2584\u2584\u2584\u2584\xa0"
    assert printed[: len(expected)] == expected


@pytest.mark.parametrize(
    ("border", "tty", "invert"),
    [
        (0, False, False),
        (4, False, False),
        (4, False, True),
        (4, True, False),
    ],
)
def test_get_ascii_matches_print_ascii(border, tty, invert):
    qr = qrcode.QRCode(border=border)
    qr.add_data("Some data")

    output = io.StringIO()
    output.isatty = lambda: True
    qr.print_ascii(out=output, tty=tty, invert=invert)

    ascii_qr = qr.get_ascii(tty=tty, invert=invert)

    assert isinstance(ascii_qr, str)
    assert ascii_qr
    assert ascii_qr == output.getvalue()


@pytest.mark.parametrize("code", [qrcode.QRCode, qrcode.RMQRCode])
def test_get_ascii_inverted_without_border(code):
    """The unused lower half of the last line stays empty (#454)."""
    qr = code(border=0)
    qr.add_data("Some data")
    last_line = qr.get_ascii(invert=True).splitlines()[-1]

    # Each character is two rows, and the last row has none below it.
    expected = "".join("\xa0" if dark else "\u2580" for dark in qr.get_matrix()[-1])
    assert last_line == expected


def test_get_ascii_tty_returns_terminal_escape_codes():
    qr = qrcode.QRCode(border=0)
    qr.add_data("Some data")

    ascii_qr = qr.get_ascii(tty=True)

    assert ascii_qr.startswith("\x1b[48;5;232m\x1b[38;5;255m")
    assert ascii_qr.endswith("\x1b[0m\n")


def test_get_ascii_is_stable_across_repeated_calls():
    qr = qrcode.QRCode()
    qr.add_data("Some data")

    first_output = qr.get_ascii()

    assert qr.get_ascii() == first_output


@pytest.mark.parametrize("border", [0, 4])
def test_get_ascii_dimensions(border):
    qr = qrcode.QRCode(border=border)
    qr.add_data("Some data")

    lines = qr.get_ascii().splitlines()
    output_width = qr.modules_count + border * 2

    assert len(lines) == (output_width + 1) // 2
    assert all(len(line) == output_width for line in lines)


def test_print_tty_stdout():
    qr = qrcode.QRCode()
    with mock.patch("sys.stdout") as fake_stdout:
        fake_stdout.isatty.return_value = None
        with pytest.raises(OSError, match="Not a tty"):
            qr.print_tty()
        assert fake_stdout.isatty.called


def test_print_tty():
    qr = qrcode.QRCode()
    f = io.StringIO()
    f.isatty = lambda: True
    qr.print_tty(out=f)
    printed = f.getvalue()
    f.close()
    BOLD_WHITE_BG = "\x1b[1;47m"
    BLACK_BG = "\x1b[40m"
    WHITE_BLOCK = BOLD_WHITE_BG + "  " + BLACK_BG
    EOL = "\x1b[0m\n"
    expected = BOLD_WHITE_BG + "  " * 23 + EOL + WHITE_BLOCK + "  " * 7 + WHITE_BLOCK
    assert printed[: len(expected)] == expected


def test_get_matrix():
    qr = qrcode.QRCode(border=0)
    qr.add_data("1")
    assert qr.get_matrix() == qr.modules


def test_borderless_matrix_is_independent():
    qr = qrcode.QRCode()
    qr.add_data("example")
    matrix = qr.get_matrix(border=0)
    original = matrix[0][0]
    matrix[0][0] = not original

    assert qr.get_matrix(border=0)[0][0] == original


def test_get_matrix_border():
    qr = qrcode.QRCode(border=1)
    qr.add_data("1")
    matrix = [row[1:-1] for row in qr.get_matrix()[1:-1]]
    assert matrix == qr.modules


def test_get_matrix_explicit_border():
    qr = qrcode.QRCode(border=4)
    qr.add_data("1")

    assert qr.get_matrix(border=0) == qr.modules
    matrix = qr.get_matrix(border=2)
    assert [row[2:-2] for row in matrix[2:-2]] == qr.modules
    # Padding is all False and rows are not aliased.
    assert matrix[0] == [False] * len(matrix[0])
    assert matrix[1] == [False] * len(matrix[1])
    assert matrix[0] is not matrix[1]
    assert all(
        row[:2] == [False, False] and row[-2:] == [False, False] for row in matrix
    )
    # Does not mutate self.border.
    assert qr.border == 4

    with pytest.raises(ValueError, match="Invalid border value"):
        qr.get_matrix(border=-1)


def test_get_matrix_border_rows_not_aliased():
    # With border > 1, each border row must be a distinct list object so that
    # mutating one row does not corrupt the others.
    qr = qrcode.QRCode(border=4)
    qr.add_data("1")
    matrix = qr.get_matrix()
    border = qr.border
    top_rows = matrix[:border]
    bottom_rows = matrix[-border:]
    # Every pair of top border rows must be distinct objects.
    for i in range(border):
        for j in range(i + 1, border):
            assert top_rows[i] is not top_rows[j], (
                f"Top border rows {i} and {j} are the same object (aliased)"
            )
    # Every pair of bottom border rows must be distinct objects.
    for i in range(border):
        for j in range(i + 1, border):
            assert bottom_rows[i] is not bottom_rows[j], (
                f"Bottom border rows {i} and {j} are the same object (aliased)"
            )
    # All border rows must contain only False values.
    for row in top_rows + bottom_rows:
        assert row == [False] * len(row)


def test_negative_size_at_construction():
    with pytest.raises(ValueError):
        qrcode.QRCode(box_size=-1)


def test_negative_size_at_usage():
    qr = qrcode.QRCode()
    qr.box_size = -1
    with pytest.raises(ValueError):
        qr.make_image()


def test_negative_border_at_usage():
    qr = qrcode.QRCode()
    qr.add_data("test")
    qr.border = -1
    with pytest.raises(ValueError, match="Invalid border"):
        qr.make_image()
    with pytest.raises(ValueError, match="Invalid border"):
        qr.get_matrix()


def test_make_image_falls_back_to_pure_png_when_pil_missing(monkeypatch):
    """Regression test for issue #379: fallback to PyPNGImage when PIL is missing."""
    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)

    img = qrcode.make("test")
    assert isinstance(img, PyPNGImage)
    img.save(io.BytesIO())


def test_map_data_leaves_modules_that_are_set():
    class Reserving(qrcode.QRCode):
        def setup_type_info(self, test, mask_pattern):
            super().setup_type_info(test, mask_pattern)
            self.modules[12][12] = "reserved"

    plain = qrcode.QRCode(version=1, mask_pattern=0)
    plain.add_data("test")
    plain.make(fit=False)
    qr = Reserving(version=1, mask_pattern=0)
    qr.add_data("test")
    qr.make(fit=False)

    assert qr.modules[12][12] == "reserved"
    assert [row[20] for row in qr.modules] == [row[20] for row in plain.modules]
    assert qr.modules != plain.modules
    assert all(module is not None for row in qr.modules for module in row)


def test_map_data_again_changes_nothing():
    qr = qrcode.QRCode(version=1, mask_pattern=0)
    qr.add_data("test")
    qr.make(fit=False)
    modules = [row[:] for row in qr.modules]

    qr.map_data([0xFF] * 26, 1)

    assert qr.modules == modules


def test_map_data_ignores_data_that_does_not_fit():
    qr = qrcode.QRCode(version=1, mask_pattern=0)
    qr.add_data("test")
    qr.make(fit=False)
    modules = qr.modules

    qr.data_cache += [0xFF]
    qr.makeImpl(False, 0)

    assert qr.modules == modules


def test_map_data_uses_the_low_bits_of_each_codeword():
    qr = qrcode.QRCode(version=1, mask_pattern=0)
    qr.add_data("test")
    qr.make(fit=False)
    modules = qr.modules

    qr.data_cache = [codeword + 0x100 for codeword in qr.data_cache]
    qr.makeImpl(False, 0)

    assert qr.modules == modules


@pytest.mark.parametrize("missing", ["new_image", "save"])
def test_factory_must_implement_abstract_methods(missing):
    methods = {"new_image": lambda self, **kwargs: None, "save": lambda self, s: None}
    del methods[missing]
    factory = type("Factory", (BaseImage,), methods)

    with pytest.raises(TypeError, match=missing):
        factory(1, 21, 1, qrcode_modules=[])


def test_factory_does_not_need_drawrect():
    class Factory(BaseImage):
        needs_drawrect = False

        def new_image(self, **kwargs):
            return None

        def save(self, stream, kind=None):
            stream.write(b"saved")

    qr = qrcode.QRCode(image_factory=Factory)
    qr.add_data("test")
    stream = io.BytesIO()
    qr.make_image().save(stream)
    assert stream.getvalue() == b"saved"


def test_factory_warnings_for():
    class Factory(PyPNGImage):
        def warnings_for(self, qr):
            return [f"version {qr.version}"]

    qr = qrcode.QRCode(version=2)
    qr.add_data("test")

    with pytest.warns(UserWarning, match="version 2") as warned:
        qr.make_image(image_factory=Factory)
    # Reported at the caller of make_image(), however deep the factory is.
    assert warned[0].filename == __file__


def test_core_does_not_warn_about_other_factories_options():
    class Factory(PyPNGImage):
        accepted_options = frozenset({"embedded_image"})

        def new_image(self, embedded_image=None, **kwargs):
            return super().new_image(**kwargs)

    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    qr.add_data("test")

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        qr.make_image(image_factory=Factory, embedded_image="logo")


def test_data_is_split_again_after_it_did_not_fit():
    # The ranges of versions which best_fit() tries and gives up on must not
    # be taken for a data_list changed directly, which is never split again.
    data = "a1234567" * 260
    qr = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_H)
    qr.add_data(data)
    with pytest.raises(DataOverflowError):
        qr.make()

    qr.error_correction = qrcode.ERROR_CORRECT_L
    qr.make()

    fresh = qrcode.QRCode(error_correction=qrcode.ERROR_CORRECT_L)
    fresh.add_data(data)
    fresh.make()
    assert qr.version == fresh.version
    assert [(d.mode, len(d)) for d in qr.data_list] == [
        (d.mode, len(d)) for d in fresh.data_list
    ]
    assert len(qr.data_list) < len(data) // 8


def test_best_fit_keeps_the_data_list_it_reuses():
    qr = qrcode.QRCode()
    qr.add_data("abc")
    chunks = qr.data_list

    qr.make()

    assert qr.data_list is chunks


def test_setup_methods_use_modules_count():
    # As 8.2 did, rather than the size of the matrix, which a subclass might
    # make larger.
    qr = qrcode.QRCode(version=1)
    qr.modules_count = 21
    qr.modules = [[None] * 23 for _ in range(23)]

    qr.setup_type_info(False, 0)
    qr.setup_timing_pattern()
    qr.setup_position_probe_pattern(qr.modules_count - 7, 0)

    assert qr.modules[8][22] is None
    assert qr.modules[22][8] is None
    assert qr.modules[6][14] is None
    assert qr.modules[22][0] is None


def test_make_forwards_image_kwargs_and_qrcode_options():
    img = qrcode.make(
        "https://example.com",
        version=5,
        error_correction="H",
        box_size=5,
        border=2,
        mask_pattern=3,
        image_factory=PyPNGImage,
        fill_color="#1d3557",
        back_color="#f1faee",
        compress_level=1,
    )
    assert isinstance(img, PyPNGImage)
    assert img.width == 5 * 4 + 17
    assert img.box_size == 5
    assert img.border == 2
    assert img.fill_color == (29, 53, 87, 255)
    assert img.back_color == (241, 250, 238, 255)
    assert img.compress_level == 1

    other_mask = qrcode.make(
        "https://example.com",
        version=5,
        error_correction="H",
        box_size=5,
        border=2,
        mask_pattern=4,
        image_factory=PyPNGImage,
    )
    assert img.modules != other_mask.modules


def test_make_optimize_option():
    text = "A1abc12345123451234512345def1HELLOHELLOHELLOHELLOa" * 5
    default = qrcode.make(text, image_factory=PyPNGImage)
    optimized = qrcode.make(text, image_factory=PyPNGImage, optimize=True)
    single_chunk = qrcode.make(text, image_factory=PyPNGImage, optimize=False)
    assert default.modules == optimized.modules
    assert optimized.width < single_chunk.width


def test_make_rejects_none_and_missing_data():
    with pytest.raises(TypeError):
        qrcode.make()
    with pytest.raises(TypeError, match="data must not be None"):
        qrcode.make(None)


def test_make_warning_points_at_caller():
    class Factory(PyPNGImage):
        def warnings_for(self, qr):
            return [f"version {qr.version}"]

    with pytest.warns(UserWarning, match="version 1") as warned:
        qrcode.make("test", image_factory=Factory)
    assert warned[0].filename == __file__


@pytest.mark.parametrize(
    ("name", "expected_cls"),
    [
        ("png", qrcode.image.PngImage),
        ("PNG", qrcode.image.PngImage),
        ("svg", qrcode.image.SvgImage),
        ("svg-fill", qrcode.image.SvgFillImage),
        ("svg-fragment", qrcode.image.SvgFragmentImage),
        ("svg-path", qrcode.image.SvgPathImage),
        ("svg-path-fill", qrcode.image.SvgPathFillImage),
    ],
)
def test_string_image_factory_aliases(name, expected_cls):
    qr = qrcode.QRCode(image_factory=name)
    assert qr.image_factory is expected_cls
    img = qrcode.make("test", image_factory=name)
    assert isinstance(img, expected_cls)


def test_string_image_factory_on_make_image_and_attribute():
    qr = qrcode.QRCode()
    qr.add_data("test")
    assert isinstance(
        qr.make_image(image_factory="svg-path"), qrcode.image.SvgPathImage
    )

    qr.image_factory = "png"
    assert isinstance(qr.make_image(), qrcode.image.PngImage)


def test_pil_factory_alias_without_pil_raises_helpful_error(monkeypatch):
    monkeypatch.setitem(sys.modules, "PIL", None)
    monkeypatch.delitem(sys.modules, "qrcode.image.pil", raising=False)
    monkeypatch.delitem(sys.modules, "qrcode.image.styledpil", raising=False)

    with pytest.raises(ImportError, match=r"qrcode\[pil\]"):
        qrcode.make("test", image_factory="pil")

    assert isinstance(qrcode.make("test", body="rounded"), qrcode.image.PngImage)

    with pytest.raises(ImportError, match=r"qrcode\[pil\]"):
        qrcode.make("test", body="rounded", embedded_image_resample=1)

    with pytest.raises(ImportError, match=r"qrcode\[pil\]"):
        _ = qrcode.image.PilImage


def test_qrcode_image_unknown_attribute():
    assert {"PilImage", "StyledPilImage", "SvgPathImage"} <= set(dir(qrcode.image))
    assert "PilImage" not in qrcode.image.__all__
    assert "StyledPilImage" not in qrcode.image.__all__
    with pytest.raises(AttributeError, match="NoSuchFactory"):
        _ = qrcode.image.NoSuchFactory


def test_best_mask_pattern_first_of_equal_penalties():
    qr = qrcode.QRCode()
    qr.add_data("1")
    with mock.patch.object(qrcode.util, "_packed_penalty", return_value=7):
        assert qr.best_mask_pattern() == 0
    penalties = iter([5, 3, 3, 9, 1, 1, 8, 8])
    with mock.patch.object(
        qrcode.util, "_packed_penalty", side_effect=lambda *_: next(penalties)
    ):
        assert qr.best_mask_pattern() == 4


@pytest.mark.parametrize(
    "factory", [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode]
)
@pytest.mark.parametrize("fit", [True, False, None])
def test_changed_data_list_invalidates_codewords(factory, fit):
    qr = factory()
    qr.add_data("123")
    qr.make()
    if fit is None:
        qr.data_list[:] = [QRData("456")]
    else:
        qr.data_list = [QRData("456")]
        qr.make(fit=fit)
    fresh = factory()
    fresh.add_data("456")
    assert qr.get_matrix() == fresh.get_matrix()


@pytest.mark.parametrize(
    "factory", [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode]
)
def test_best_fit_measures_custom_chunk(factory):
    class ExtraBits(QRData):
        def write(self, buffer):
            super().write(buffer)
            buffer.put(0, 200)

    qr = factory()
    qr.add_data(ExtraBits("1"))
    if factory is qrcode.MicroQRCode:
        with pytest.raises(DataOverflowError):
            qr.best_fit()
    else:
        qr.make()
        assert qr.version != (1 if factory is qrcode.QRCode else "R11x27")


@pytest.mark.parametrize(
    "factory", [qrcode.QRCode, qrcode.MicroQRCode, qrcode.RMQRCode]
)
def test_best_fit_only_measures_builtin_chunks(factory):
    qr = factory()
    qr.add_data("123")
    qr.add_data("AB")
    qr.add_data("a")
    qr.add_data(QRData("点", mode=qrcode.util.MODE_KANJI))
    with mock.patch.object(QRData, "write", side_effect=AssertionError):
        qr.best_fit()
    qr.make(fit=False)


@pytest.mark.parametrize("subclass_first", [True, False])
def test_overridden_patterns_are_not_shared(subclass_first):
    class LightTiming(qrcode.QRCode):
        def setup_timing_pattern(self):
            super().setup_timing_pattern()
            self.modules[6][8] = False

    factories = [LightTiming, qrcode.QRCode]
    if not subclass_first:
        factories.reverse()
    with mock.patch.dict("qrcode.main.precomputed_qr_blanks", clear=True):
        dark = {}
        for factory in factories:
            qr = factory(version=1)
            qr.add_data("a")
            dark[factory] = qr.get_matrix(border=0)[6][8]

    assert dark == {LightTiming: False, qrcode.QRCode: True}


def test_alignment_pattern_moved_sideways():
    """Data goes around it, though each row has as much room as usual."""

    class Moved(qrcode.QRCode):
        def setup_position_adjust_pattern(self):
            # Centred on column 14, rather than column 18.
            for row in range(-2, 3):
                for col in range(-2, 3):
                    dark = max(abs(row), abs(col)) != 1
                    self.modules[18 + row][14 + col] = dark

    qr = Moved(version=2)
    qr.add_data("hello")
    matrix = qr.get_matrix(border=0)

    assert [row[12:17] for row in matrix[16:21]] == [
        [True, True, True, True, True],
        [True, False, False, False, True],
        [True, False, True, False, True],
        [True, False, False, False, True],
        [True, True, True, True, True],
    ]
    assert not any(None in row for row in matrix)


@pytest.mark.parametrize(
    ("factory", "version"), [(MicroQRCode, 4), (qrcode.RMQRCode, "R11x43")]
)
def test_module_moved_sideways(factory, version):
    class Moved(factory):
        def setup_position_probe_pattern(self, row, col):
            super().setup_position_probe_pattern(row, col)
            # Part of the separator, and a data module.
            self.modules[1][7] = None
            self.modules[1][13] = moved

    # Whichever the data would have been, one of these is different.
    for moved in (True, False):
        qr = Moved(version=version)
        qr.add_data("1")
        matrix = qr.get_matrix(border=0)
        assert matrix[1][13] is moved
        assert not any(None in row for row in matrix)


@pytest.mark.parametrize(
    ("factory", "version"),
    [(qrcode.QRCode, 1), (MicroQRCode, 1), (qrcode.RMQRCode, "R7x43")],
)
def test_active_with_neighbors(factory, version):
    qr = factory(version=version)
    qr.add_data("123")
    qr.make()

    # The matrix with a border has a light module past each edge.
    matrix = qr.get_matrix(border=1)
    for row in range(qr.modules_height):
        for col in range(qr.modules_count):
            nine = [
                matrix[r][c] for r in range(row, row + 3) for c in range(col, col + 3)
            ]
            assert list(qr.active_with_neighbors(row, col)) == nine
