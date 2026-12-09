"""Lifecycle of Salt Fiber."""

from __future__ import annotations

import datetime
import logging
from dataclasses import dataclass

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from custom_components.salt_fiber.box import (
    FiberStatus,
    SaltBoxAuthError,
    SaltBoxClient,
    SaltBoxError,
)
from custom_components.salt_fiber.const import (
    DOMAIN,
    SINCE_TOLERANCE,
    UPDATE_INTERVAL,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]

type SaltFiberConfigEntry = ConfigEntry[SaltFiberCoordinator]


@dataclass(frozen=True)
class FiberData:
    status: FiberStatus
    # When the fiber connection last came up: now minus the box's uptime,
    # held steady between reads (see SINCE_TOLERANCE).
    connected_since: datetime.datetime | None
    # As the box's login page shows it, e.g. "v1.01.42a build01".  Salt
    # updates the box remotely, without notice: this is how we see one land.
    firmware: str | None = None


def make_client(hass: HomeAssistant, data: dict) -> SaltBoxClient:
    # Its own session without a cookie jar: the client keeps the box's session
    # cookie itself, and it must not mix with other integrations' cookies.
    session = async_create_clientsession(hass, cookie_jar=aiohttp.DummyCookieJar())
    return SaltBoxClient(
        session, data[CONF_HOST], data[CONF_USERNAME], data[CONF_PASSWORD]
    )


def connected_since(
    previous: datetime.datetime | None,
    now: datetime.datetime,
    uptime: datetime.timedelta | None,
) -> datetime.datetime | None:
    """When the fiber came up, keeping the previous value unless the box's
    uptime starts again (a drop) or drifts past SINCE_TOLERANCE."""
    if uptime is None:
        return None
    since = (now - uptime).replace(microsecond=0)
    if previous is not None and abs(since - previous) < SINCE_TOLERANCE:
        return previous
    return since


class SaltFiberCoordinator(DataUpdateCoordinator[FiberData]):
    def __init__(
        self, hass: HomeAssistant, entry: SaltFiberConfigEntry, client: SaltBoxClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> FiberData:
        try:
            status = await self.client.async_status()
        except SaltBoxAuthError as err:
            # Stops polling until the password is fixed, so that the box does
            # not lock itself after five wrong ones.
            raise ConfigEntryAuthFailed(str(err)) from err
        except SaltBoxError as err:
            raise UpdateFailed(str(err)) from err
        firmware = self.client.firmware
        self._update_device_firmware(firmware)
        if not status.link:
            return FiberData(status, None, firmware)
        previous = self.data.connected_since if self.data else None
        return FiberData(
            status,
            connected_since(previous, dt_util.utcnow(), status.uptime),
            firmware,
        )

    def _update_device_firmware(self, firmware: str | None) -> None:
        """Keep the device's firmware current: its DeviceInfo is only read
        when the entities are added, so an update while Home Assistant runs
        would otherwise show only after a restart."""
        if firmware is None:
            return
        registry = dr.async_get(self.hass)
        entry = self.config_entry
        device = registry.async_get_device_by_identifier(
            (DOMAIN, entry.unique_id or entry.entry_id), entry.entry_id
        )
        if device is not None and device.sw_version != firmware:
            registry.async_update_device(device.id, sw_version=firmware)


async def async_setup_entry(hass: HomeAssistant, entry: SaltFiberConfigEntry) -> bool:
    coordinator = SaltFiberCoordinator(hass, entry, make_client(hass, entry.data))
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SaltFiberConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
