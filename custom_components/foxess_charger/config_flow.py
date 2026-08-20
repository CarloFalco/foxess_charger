"""Config flow for FoxESS EV Charger."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .const import (
    DOMAIN, CONF_HOST, CONF_PORT, CONF_SLAVE_ID,
    DEFAULT_PORT, DEFAULT_SLAVE_ID, DEFAULT_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .modbus_client import FoxESSModbusClient

_LOGGER = logging.getLogger(__name__)


class FoxESSChargerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup of a charger."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            await self.async_set_unique_id(
                f"{user_input[CONF_HOST]}-{user_input[CONF_SLAVE_ID]}"
            )
            self._abort_if_unique_id_configured()

            client = FoxESSModbusClient(
                user_input[CONF_HOST],
                user_input[CONF_PORT],
                user_input[CONF_SLAVE_ID],
            )
            try:
                reachable = await self.hass.async_add_executor_job(client.test_connection)
            except Exception:  # noqa: BLE001 - surfaced to the user as "unknown"
                _LOGGER.exception("Unexpected error while probing the charger")
                errors["base"] = "unknown"
            else:
                if not reachable:
                    errors["base"] = "cannot_connect"

            if not errors:
                return self.async_create_entry(
                    title=f"FoxESS Charger ({user_input[CONF_HOST]})",
                    data={
                        CONF_HOST:     user_input[CONF_HOST],
                        CONF_PORT:     user_input[CONF_PORT],
                        CONF_SLAVE_ID: user_input[CONF_SLAVE_ID],
                    },
                    options={"scan_interval": DEFAULT_SCAN_INTERVAL},
                )

        suggested = user_input or {}
        return self.async_show_form(
            step_id="user",
            errors=errors,
            data_schema=vol.Schema({
                vol.Required(
                    CONF_HOST, default=suggested.get(CONF_HOST, vol.UNDEFINED)
                ): str,
                vol.Required(
                    CONF_PORT, default=suggested.get(CONF_PORT, DEFAULT_PORT)
                ): int,
                vol.Required(
                    CONF_SLAVE_ID, default=suggested.get(CONF_SLAVE_ID, DEFAULT_SLAVE_ID)
                ): int,
            }),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry) -> OptionsFlow:
        return FoxESSChargerOptionsFlow()


class FoxESSChargerOptionsFlow(OptionsFlow):
    """Let the user change the polling interval after setup."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current_interval = self.config_entry.options.get(
            "scan_interval", DEFAULT_SCAN_INTERVAL
        )

        if user_input is not None:
            interval = user_input.get("scan_interval", DEFAULT_SCAN_INTERVAL)
            if interval < MIN_SCAN_INTERVAL:
                errors["base"] = "scan_interval_too_low"
            else:
                return self.async_create_entry(data={"scan_interval": interval})
            current_interval = interval

        return self.async_show_form(
            step_id="init",
            errors=errors,
            data_schema=vol.Schema({
                vol.Required("scan_interval", default=current_interval): int,
            }),
        )
