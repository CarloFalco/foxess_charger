"""Diagnostics support for the FoxESS EV Charger.

Adds the "Download diagnostics" button to the integration page. The JSON it
produces states which version of this integration is actually running, which
makes it the most reliable way to answer "what have I got installed?".
"""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, CONF_HOST

REDACTED = "**REDACTED**"

# The host is a local address and the RFID card id identifies a person's tag:
# neither belongs in a file the user is about to attach to a public issue.
ENTRY_REDACT = {CONF_HOST}
DATA_REDACT = {"rfid_card"}


def _redact(data: dict[str, Any], keys: set[str]) -> dict[str, Any]:
    return {k: (REDACTED if k in keys else v) for k, v in data.items()}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    stored = hass.data[DOMAIN][entry.entry_id]
    coordinator = stored["coordinator"]

    return {
        "integration_version": stored.get("version"),
        "entry": {
            "data": _redact(dict(entry.data), ENTRY_REDACT),
            "options": dict(entry.options),
        },
        "coordinator": {
            "last_update_success": coordinator.last_update_success,
            "update_interval": str(coordinator.update_interval),
            "data": _redact(coordinator.data or {}, DATA_REDACT),
        },
    }
