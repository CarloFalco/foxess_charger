"""Number: maximum charging current (configType "electricCurrent")."""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfElectricCurrent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EliteConfigEntry
from .entity import EliteEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: EliteConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(EliteMaxCurrent(coordinator, pile_id) for pile_id in coordinator.piles)


class EliteMaxCurrent(EliteEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.CURRENT
    _attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, pile_id: str) -> None:
        super().__init__(coordinator, pile_id, "max_current")

    @property
    def native_min_value(self) -> float:
        # Same limits as WsHandler.setCurrent: pile minCurrent/maxCurrent, default 10-32 A.
        return float(self.pile.info.get("minCurrent") or 10)

    @property
    def native_max_value(self) -> float:
        return float(self.pile.info.get("maxCurrent") or 32)

    @property
    def native_value(self) -> float | None:
        value = self.pile.settings.get("electricCurrent")
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_current(self.pile_id, int(value))
