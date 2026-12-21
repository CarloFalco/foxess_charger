"""Base entity: one HA device per charger."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import EliteChargerCoordinator, PileState


class EliteEntity(CoordinatorEntity[EliteChargerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: EliteChargerCoordinator, pile_id: str, key: str) -> None:
        super().__init__(coordinator)
        self.pile_id = pile_id
        self._attr_unique_id = f"{pile_id}_{key}"
        self._attr_translation_key = key
        state = self.pile
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, pile_id)},
            name=state.name,
            manufacturer="FoxESS",
            model=state.about.get("model") or state.info.get("model"),
            serial_number=state.about.get("pileSn") or state.info.get("deviceSN"),
            sw_version=state.about.get("versionCode") or state.info.get("pileVersion"),
        )

    @property
    def pile(self) -> PileState:
        return self.coordinator.piles[self.pile_id]

    @property
    def available(self) -> bool:
        return super().available and self.pile_id in self.coordinator.piles
