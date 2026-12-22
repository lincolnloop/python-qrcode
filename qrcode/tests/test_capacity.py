import pytest

import qrcode
from qrcode import util
from qrcode.exceptions import DataOverflowError
from qrcode.rmqr import VERSIONS as RMQR_VERSIONS

# A character of each mode which counts them by the byte.
CHARS = {
    util.MODE_NUMBER: b"7",
    util.MODE_ALPHA_NUM: b"A",
    util.MODE_8BIT_BYTE: b"\xff",
}


def of_mode(mode, count):
    if mode == util.MODE_KANJI:
        return util.QRData("\u6f22" * count, mode=mode)
    return util.QRData(CHARS[mode] * count, mode=mode)


def fits(qr, *items) -> bool:
    """Whether the items fit in the version which the code was given."""
    for item in items:
        qr.add_data(item)
    try:
        qr.make(fit=False)
    except DataOverflowError:
        return False
    return True


def assert_holds_exactly(make_qr, mode, *already):
    """The capacity of the mode fits after ``already``, and no more does."""

    def qr():
        result = make_qr()
        for item in already:
            result.add_data(item)
        return result

    count = qr().capacity(mode)
    if count:
        assert fits(qr(), of_mode(mode, count))
    assert not fits(qr(), of_mode(mode, count + 1))


@pytest.mark.parametrize("mode", [*CHARS, util.MODE_KANJI])
@pytest.mark.parametrize("level", ["L", "M", "Q", "H"])
@pytest.mark.parametrize("version", [1, 9, 10, 26, 27, 40])
def test_qr_code_holds_exactly_its_capacity(version, level, mode):
    assert_holds_exactly(
        lambda: qrcode.QRCode(version=version, error_correction=level), mode
    )


@pytest.mark.parametrize("version", range(1, 41))
def test_room_left_after_the_data_added(version):
    assert_holds_exactly(
        lambda: qrcode.QRCode(version=version), util.MODE_8BIT_BYTE, "1/3|"
    )


@pytest.mark.parametrize("version", RMQR_VERSIONS)
@pytest.mark.parametrize("level", ["M", "H"])
def test_rmqr_holds_exactly_its_capacity(version, level):
    for mode in [*CHARS, util.MODE_KANJI]:
        assert_holds_exactly(
            lambda: qrcode.RMQRCode(version=version, error_correction=level), mode
        )


@pytest.mark.parametrize(
    ("version", "level"),
    [(1, None), (2, "L"), (2, "M"), (3, "L"), (3, "M"), (4, "L"), (4, "Q")],
)
def test_micro_qr_holds_exactly_its_capacity(version, level):
    def make_qr():
        return qrcode.MicroQRCode(version=version, error_correction=level)

    assert_holds_exactly(make_qr, util.MODE_NUMBER)
    if version >= 2:
        assert_holds_exactly(make_qr, util.MODE_ALPHA_NUM)
    if version >= 3:
        assert_holds_exactly(make_qr, util.MODE_8BIT_BYTE)
        assert_holds_exactly(make_qr, util.MODE_KANJI)


# Text which is split differently for different versions.
MIXED = ("ab12345CD" * 200)[:221]


def test_bytes_are_counted_by_default():
    assert qrcode.QRCode(version=1).capacity() == 14


def test_with_no_version_it_is_the_largest():
    assert qrcode.QRCode(error_correction="L").capacity() == 2953
    assert qrcode.MicroQRCode().capacity(util.MODE_NUMBER) == 35


def test_version_argument_wins_over_the_version_of_the_code():
    qr = qrcode.QRCode(version=20)

    assert qr.capacity(version=1) == 14
    assert qr.version == 20


def test_fitting_the_data_does_not_change_the_version_counted():
    qr = qrcode.QRCode(error_correction="L")
    qr.add_data("hello")
    before = qr.capacity()

    qr.make()

    assert qr.version == 1
    assert qr.capacity() == before


def test_room_before_the_code_grows():
    qr = qrcode.QRCode()
    qr.add_data("https://example.com/")
    version = qr.best_fit()

    qr.add_data("a" * qr.capacity(version=version))

    assert qr.best_fit() == version
    qr.add_data("a")
    assert qr.best_fit() == version + 1


# The second is more than the chunk's length field can say.
@pytest.mark.parametrize("length", [100, 300])
def test_nothing_left_when_the_data_is_already_too_much(length):
    qr = qrcode.QRCode(version=1)
    qr.add_data("a" * length)

    assert qr.capacity() == 0


def test_does_not_change_the_code():
    qr = qrcode.QRCode()
    qr.add_data("HELLO")
    qr.make()
    before = qr.get_matrix()

    qr.capacity(version=30)

    assert qr.get_matrix() == before


@pytest.mark.parametrize("cls", [qrcode.QRCode, qrcode.RMQRCode, qrcode.MicroQRCode])
def test_unknown_mode(cls):
    with pytest.raises(TypeError, match="Invalid mode"):
        cls().capacity(3)


def test_invalid_version():
    with pytest.raises(ValueError, match="Invalid version"):
        qrcode.QRCode().capacity(version=41)


def test_micro_qr_mode_which_the_version_lacks():
    assert qrcode.MicroQRCode(version=1).capacity() == 0


def test_micro_qr_data_which_the_version_cannot_hold():
    qr = qrcode.MicroQRCode()
    qr.add_data("a")

    assert qr.capacity(util.MODE_NUMBER, version=1) == 0


def test_micro_qr_level_which_the_version_lacks():
    with pytest.raises(ValueError, match="no error correction level"):
        qrcode.MicroQRCode(error_correction="Q").capacity(version=2)


@pytest.mark.parametrize("height", [None, 7, 13])
def test_rmqr_with_no_version_is_the_largest_of_the_height(height):
    count = qrcode.RMQRCode(height=height).capacity()

    qr = qrcode.RMQRCode(height=height)
    qr.add_data(b"a" * count)
    qr.make()
    qr.add_data(b"a")
    with pytest.raises(DataOverflowError):
        qr.make()


def test_rmqr_version_argument():
    qr = qrcode.RMQRCode()

    assert qr.capacity(version="r7x43") == qrcode.RMQRCode(version="R7x43").capacity()


def test_rmqr_version_of_another_height():
    with pytest.raises(ValueError):
        qrcode.RMQRCode(height=7).capacity(version="R13x43")


def test_room_before_the_code_grows_with_make_fit_false():
    qr = qrcode.QRCode()
    qr.add_data(MIXED)
    version = qr.best_fit()

    qr.add_data(b"a" * qr.capacity(version=version))
    qr.make(fit=False)

    assert qr.version == version


@pytest.mark.parametrize("cls", [qrcode.QRCode, qrcode.MicroQRCode])
def test_fits_through_make_with_no_version(cls):
    qr = cls()
    qr.add_data("ab12")

    qr.add_data(b"a" * qr.capacity())
    qr.make()

    qr.add_data(b"a")
    with pytest.raises(DataOverflowError):
        qr.make()


@pytest.mark.parametrize("optimize", [True, False])
def test_room_left_after_mixed_data(optimize):
    def qr():
        result = qrcode.QRCode(version=12)
        result.add_data(MIXED, optimize=optimize)
        return result

    count = qr().capacity()

    assert fits(qr(), b"\xff" * count)
    assert not fits(qr(), b"\xff" * (count + 1))


def test_follows_changes_to_the_code():
    qr = qrcode.QRCode(version=1, error_correction="L")
    qr.add_data("hello")
    assert qr.capacity() == 11

    qr.error_correction = "H"
    assert qr.capacity() == 1

    qr.data_list = []
    assert qr.capacity() == 7

    qr.add_data("hello")
    qr.clear()
    assert qr.capacity() == 7
