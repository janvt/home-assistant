"""Setting up the box from the UI."""

import aiohttp
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType

from custom_components.salt_fiber.const import DOMAIN
from tests.conftest import BOX_MAC, HOST, PASSWORD, USERNAME

GOOD = {"host": HOST, "username": USERNAME, "password": PASSWORD}


async def start(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )


async def test_setup_reads_the_box_before_saving(hass, box):
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], GOOD)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == GOOD
    assert result["result"].unique_id == BOX_MAC.lower()
    # The check read, then the entry's first read: each logs out again.
    assert box.logouts >= 1
    assert not box.logged_in


async def test_wrong_password_is_shown_not_saved(hass, box):
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**GOOD, "password": "wrong"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}


async def test_box_not_answering_is_shown(hass, box):
    box.login_error = "2"
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], GOOD)
    assert result["errors"] == {"base": "cannot_connect"}
    assert result["description_placeholders"] == {
        "host": HOST,
        "reason": "someone else is logged in to the box",
    }


async def test_wrong_address_names_the_address(hass, aioclient_mock):
    """A wrong address (30 Nov 2026: the suggested 192.168.1.1) looked the same
    as any other failure; the form must say which address it tried."""
    aioclient_mock.get(
        "http://10.0.0.99/login.htm", exc=aiohttp.ClientConnectionError()
    )
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**GOOD, "host": "10.0.0.99"}
    )
    assert result["errors"] == {"base": "cannot_connect"}
    placeholders = result["description_placeholders"]
    assert placeholders["host"] == "10.0.0.99"
    assert "no answer from http://10.0.0.99" in placeholders["reason"]


async def test_same_box_twice_is_refused(hass, box, entry):
    result = await start(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], GOOD)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_saves_the_new_password(hass, box, entry):
    hass.config_entries.async_update_entry(entry, data={**GOOD, "password": "old"})
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"username": USERNAME, "password": PASSWORD}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["password"] == PASSWORD
