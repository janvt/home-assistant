"""Reading the box's pages, without Home Assistant."""

import datetime

import pytest

from custom_components.salt_fiber.box import (
    SaltBoxError,
    arc_hash,
    firmware,
    page_token,
    parse_status,
    parse_uptime,
)
from tests.conftest import LOGIN_PAGE, LOGIN_TOKEN, STATUS_JS


def test_hash_matches_the_boxs_own():
    """A plain MD5 (the first guess) makes the box answer err=1 for the right
    password. The value is ArcMD5('abc') as the box's own page computed it."""
    assert arc_hash("abc") == (
        "1785f0afc73e1998c80269684d23f296150f480f083ba63ce06027e1f5d52dd9"
        "a1f8cbfea5dce73cce019b4466435724dd9cca251d31485f601641e6727020a1"
    )


def test_token_is_read_from_the_saved_login_page():
    """A wrong offset gives a token the box answers with err=3."""
    assert page_token(LOGIN_PAGE) == LOGIN_TOKEN


def test_a_page_without_token_is_an_error_not_an_empty_token():
    with pytest.raises(SaltBoxError):
        page_token("<html>no images</html>")


def test_firmware_version_is_read_for_the_device():
    assert firmware(LOGIN_PAGE) == "v1.01.42a build01"


def test_saved_status_is_read_in_full():
    status = parse_status(STATUS_JS)
    assert status.link is True
    assert status.temperature == 68.312
    assert status.voltage == 3.29
    assert status.bias_current == 11.0
    assert status.tx_power == 4.903
    assert status.rx_power == -14.621
    assert (status.upstream, status.downstream) == ("10G", "10G")
    assert status.mac == "4C:1B:86:00:00:01"
    assert status.uptime == datetime.timedelta(minutes=4, seconds=29)


def test_link_down_when_the_transceiver_sees_no_light():
    """Either side reporting no link counts as down."""
    js = STATUS_JS.replace('{"phy_link":1,"temp"', '{"phy_link":0,"temp"')
    assert parse_status(js).link is False


def test_login_page_instead_of_status_is_an_error():
    """The box serves its login page when the session is gone: that must not
    read as a fiber with no values."""
    with pytest.raises(SaltBoxError):
        parse_status(LOGIN_PAGE)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("00:04:29", datetime.timedelta(minutes=4, seconds=29)),
        # Past a day, unseen so far: hours over 24, or a day count in front.
        ("49:00:01", datetime.timedelta(hours=49, seconds=1)),
        ("2 days 01:00:00", datetime.timedelta(days=2, hours=1)),
        ("", None),
        ("soon", None),
    ],
)
def test_uptime_formats(text, expected):
    assert parse_uptime(text) == expected
