"""Setup of Salt Fiber: the box's address and admin login."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from custom_components.salt_fiber import make_client
from custom_components.salt_fiber.box import (
    FiberStatus,
    SaltBoxAuthError,
    SaltBoxError,
)
from custom_components.salt_fiber.const import DEFAULT_HOST, DEFAULT_USERNAME, DOMAIN

_LOGGER = logging.getLogger(__name__)
PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def user_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, DEFAULT_HOST)): str,
            vol.Required(
                CONF_USERNAME, default=defaults.get(CONF_USERNAME, DEFAULT_USERNAME)
            ): str,
            vol.Required(CONF_PASSWORD): PASSWORD,
        }
    )


class SaltFiberFlowHandler(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._placeholders = {"host": "", "reason": ""}

    async def _read(self, data: dict[str, Any]) -> tuple[FiberStatus | None, str]:
        """One read of the box with these settings: (status, error key).  The
        box's address and the reason go into the form's error text, as a wrong
        address and someone logged in to the box look the same otherwise."""
        self._placeholders = {"host": data[CONF_HOST], "reason": ""}
        try:
            return await make_client(self.hass, data).async_status(), ""
        except SaltBoxAuthError:
            return None, "invalid_auth"
        except SaltBoxError as err:
            _LOGGER.warning("Salt Fiber Box at %s: %s", data[CONF_HOST], err)
            self._placeholders["reason"] = str(err)
            return None, "cannot_connect"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            status, error = await self._read(user_input)
            if status is not None:
                # The fiber side's MAC: the same box whatever its LAN address.
                await self.async_set_unique_id(
                    (status.mac or user_input[CONF_HOST]).lower()
                )
                self._abort_if_unique_id_configured(updates=user_input)
                return self.async_create_entry(title="Salt Fiber Box", data=user_input)
            errors["base"] = error
        return self.async_show_form(
            step_id="user",
            data_schema=user_schema(user_input or {}),
            errors=errors,
            description_placeholders=self._placeholders,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            data = {**entry.data, **user_input}
            status, error = await self._read(data)
            if status is not None:
                return self.async_update_reload_and_abort(entry, data=data)
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_USERNAME, default=entry.data[CONF_USERNAME]): str,
                    vol.Required(CONF_PASSWORD): PASSWORD,
                }
            ),
            errors=errors,
            description_placeholders=self._placeholders,
        )
