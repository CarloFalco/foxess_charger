"""Select: work mode (configType "chargingMode"), as in the app's charger settings."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EliteConfigEntry
from .const import WORK_MODES
from .entity import EliteEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: EliteConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(EliteWorkMode(coordinator, pile_id) for pile_id in coordinator.piles)


class EliteWorkMode(EliteEntity, SelectEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = list(WORK_MODES)

    def __init__(self, coordinator, pile_id: str) -> None:
        super().__init__(coordinator, pile_id, "work_mode")

    @property
    def current_option(self) -> str | None:
        return self.pile.work_mode

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set_work_mode(self.pile_id, option)
