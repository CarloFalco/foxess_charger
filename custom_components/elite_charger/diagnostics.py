"""Diagnostics download: what the cloud returned, with personal data redacted."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from . import EliteConfigEntry
from .const import DOMAIN

TO_REDACT = {
    CONF_PASSWORD,
    CONF_USERNAME,
    "pile_id",
    "pileID",
    "pileId",
    "pileSn",
    "deviceSN",
    "mac",
    "wifiMac",
    "owner",
    "chargerId",
    "orderCode",
    "ordercode",
    "pileid",
    "chargerid",
    "order_code",
    "cardNo",
    "accessToken",
    "refreshToken",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: EliteConfigEntry
) -> dict[str, Any]:
    coordinator = entry.runtime_data
    integration = await async_get_integration(hass, DOMAIN)
    return {
        "integration_version": str(integration.version),
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "last_update_success": coordinator.last_update_success,
        "websocket_connected": coordinator.websocket_connected,
        "piles": [
            async_redact_data(asdict(state), TO_REDACT)
            for state in coordinator.piles.values()
        ],
    }
