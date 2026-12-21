"""Config flow: the same e-mail and password used in the Elite Charger app."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig

from .api import HOST_DOMESTIC, HOST_FOREIGN, EliteApiError, EliteAuthError, EliteChargerApi
from .const import CONF_HOST, DOMAIN


def _schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_USERNAME, default=defaults.get(CONF_USERNAME, "")): str,
            vol.Required(CONF_PASSWORD): str,
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, HOST_FOREIGN)): SelectSelector(
                SelectSelectorConfig(options=[HOST_FOREIGN, HOST_DOMESTIC], custom_value=True)
            ),
        }
    )


class EliteChargerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _validate(self, data: Mapping[str, Any]) -> tuple[dict[str, str], int]:
        api = EliteChargerApi(
            async_get_clientsession(self.hass),
            data[CONF_USERNAME],
            data[CONF_PASSWORD],
            data[CONF_HOST],
        )
        try:
            await api.login()
            piles = await api.get_piles()
        except EliteAuthError:
            return {"base": "invalid_auth"}, 0
        except EliteApiError:
            return {"base": "cannot_connect"}, 0
        if not piles["CLD"]:
            return {"base": "no_cloud_chargers"}, 0
        return {}, len(piles["CLD"])

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_USERNAME].strip().lower())
            self._abort_if_unique_id_configured()
            errors, _ = await self._validate(user_input)
            if not errors:
                return self.async_create_entry(
                    title=f"Elite Charger ({user_input[CONF_USERNAME]})", data=user_input
                )
        return self.async_show_form(
            step_id="user", data_schema=_schema(user_input or {}), errors=errors
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            errors, _ = await self._validate(data)
            if not errors:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): str}),
            errors=errors,
        )
