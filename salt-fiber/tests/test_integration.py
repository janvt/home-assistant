"""The integration in Home Assistant, against the fake box."""

import datetime

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.salt_fiber import connected_since
from custom_components.salt_fiber.const import UPDATE_INTERVAL
from tests.conftest import BASE, BOX_MAC, LOGIN_PAGE, STATUS_JS


async def setup(hass: HomeAssistant, entry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_reads_the_fiber_and_logs_out(hass, box, entry):
    """Staying logged in would lock the owner out of the box's page."""
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get("binary_sensor.salt_fiber_box_fiber_link").state == "on"
    temp = hass.states.get("sensor.salt_fiber_box_transceiver_temperature")
    assert float(temp.state) == 68.312
    assert temp.attributes["unit_of_measurement"] == "°C"
    rx = hass.states.get("sensor.salt_fiber_box_optical_rx_power")
    assert (float(rx.state), rx.attributes["unit_of_measurement"]) == (-14.621, "dBm")
    assert box.logouts == 1
    assert not box.logged_in


async def test_status_is_asked_with_index_token_and_referer(hass, box, entry):
    """The box answers 404 to anything else (found the hard way)."""
    await setup(hass, entry)
    method, url, _, headers = next(
        c for c in box.mock.mock_calls if c[1].path == "/cgi/cgi_pon_status.js"
    )
    assert headers["Referer"] == BASE + "/index.htm"
    assert "SID=c0ffee" in headers["Cookie"]


async def test_connected_since_is_now_minus_uptime(hass, box, entry, freezer):
    freezer.move_to("2026-11-30T14:29:29+00:00")
    await setup(hass, entry)
    since = hass.states.get("sensor.salt_fiber_box_connected_since").state
    assert dt_util.parse_datetime(since) == dt_util.parse_datetime(
        "2026-11-30T14:25:00+00:00"
    )


async def test_a_drop_between_reads_moves_connected_since(
    hass, box, entry, freezer: FrozenDateTimeFactory
):
    """The link is up at both reads, but the box's uptime started again: the
    drop must still show."""
    freezer.move_to("2026-11-30T14:29:29+00:00")
    await setup(hass, entry)
    box.status_js = STATUS_JS.replace('"00:04:29"', '"00:00:20"')
    freezer.tick(UPDATE_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    since = hass.states.get("sensor.salt_fiber_box_connected_since").state
    assert dt_util.parse_datetime(since) == dt_util.parse_datetime(
        "2026-11-30T14:30:09+00:00"
    )


def test_connected_since_does_not_wobble_between_reads():
    """Each read lands a second or two apart; a new state every minute would
    fill the history with false drops."""
    first = datetime.datetime(2026, 11, 30, 14, 25, tzinfo=datetime.UTC)
    now = first + datetime.timedelta(minutes=10, seconds=2)
    assert connected_since(first, now, datetime.timedelta(minutes=10)) == first


async def test_link_down_clears_connected_since(hass, box, entry):
    box.status_js = STATUS_JS.replace('"phy_link":1,"temp"', '"phy_link":0,"temp"')
    await setup(hass, entry)
    assert hass.states.get("binary_sensor.salt_fiber_box_fiber_link").state == "off"
    since = hass.states.get("sensor.salt_fiber_box_connected_since").state
    assert since == "unknown"


async def test_wrong_password_stops_reading_and_asks_again(hass, box, entry):
    """Retrying a wrong password every minute would lock the box (err=7)."""
    box.login_error = "1"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_someone_logged_in_is_a_retry_not_a_new_password(hass, box, entry):
    """err=2 (the owner is on the box's page) must not ask for the password."""
    box.login_error = "2"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert not hass.config_entries.flow.async_progress()


async def test_box_gone_marks_entities_unavailable(hass, box, entry, freezer):
    await setup(hass, entry)
    box.login_error = "3"
    freezer.tick(UPDATE_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    state = hass.states.get("binary_sensor.salt_fiber_box_fiber_link")
    assert state.state == "unavailable"


async def test_firmware_is_a_sensor(hass, box, entry):
    """Salt updates the box without notice: the sensor's history is the only
    record of when an update landed."""
    await setup(hass, entry)
    state = hass.states.get("sensor.salt_fiber_box_firmware")
    assert state.state == "v1.01.42a build01"


async def test_a_firmware_update_shows_without_a_restart(hass, box, entry, freezer):
    """The device's DeviceInfo is read only when the entities are added: a
    new version must still reach the sensor and the device page."""
    await setup(hass, entry)
    box.login_page = LOGIN_PAGE.replace("v1.01.42a build01", "v1.01.43 build02")
    freezer.tick(UPDATE_INTERVAL)
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.salt_fiber_box_firmware").state == (
        "v1.01.43 build02"
    )
    device = dr.async_get(hass).async_get_device_by_identifier(
        ("salt_fiber", BOX_MAC.lower()), entry.entry_id
    )
    assert device.sw_version == "v1.01.43 build02"
