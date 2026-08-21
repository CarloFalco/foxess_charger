"""Shared device registry entry for the FoxESS EV Charger."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN, DEVICE_NAME, DEVICE_MANUFACTURER, DEVICE_MODEL


def firmware_version(data: dict[str, Any] | None) -> str | None:
    """Format register 0x1001 (charger firmware) as `major.minor`."""
    raw = (data or {}).get("software_version")
    if not raw:
        return None
    return f"{raw >> 8}.{raw & 0xFF}"


def build_device_info(entry: ConfigEntry, coordinator: Any = None) -> DeviceInfo:
    """Every entity of this integration belongs to one single device."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=DEVICE_NAME,
        manufacturer=DEVICE_MANUFACTURER,
        model=DEVICE_MODEL,
        sw_version=firmware_version(getattr(coordinator, "data", None)),
    )
