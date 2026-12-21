"""Switch: start/stop the charging session (same calls as the app's button)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EliteConfigEntry
from .const import SESSION_STATES
from .entity import EliteEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: EliteConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(EliteChargingSwitch(coordinator, pile_id) for pile_id in coordinator.piles)


class EliteChargingSwitch(EliteEntity, SwitchEntity):
    def __init__(self, coordinator, pile_id: str) -> None:
        super().__init__(coordinator, pile_id, "charging_session")

    @property
    def is_on(self) -> bool | None:
        status = self.pile.gun_status
        if status is None:
            return bool(self.pile.order_code)
        return status in SESSION_STATES

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_start(self.pile_id)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_stop(self.pile_id)
