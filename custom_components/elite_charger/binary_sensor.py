"""Binary sensors: car plugged in, charging, charger online."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EliteConfigEntry
from .const import PLUGGED_STATES
from .coordinator import PileState
from .entity import EliteEntity


@dataclass(frozen=True, kw_only=True)
class EliteBinaryDescription(BinarySensorEntityDescription):
    value_fn: Callable[[PileState], bool | None]


def _status_in(states: set[str]) -> Callable[[PileState], bool | None]:
    return lambda s: None if s.gun_status is None else s.gun_status in states


BINARY_SENSORS: tuple[EliteBinaryDescription, ...] = (
    EliteBinaryDescription(
        key="plugged",
        device_class=BinarySensorDeviceClass.PLUG,
        value_fn=_status_in(PLUGGED_STATES),
    ),
    EliteBinaryDescription(
        key="charging",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        value_fn=_status_in({"charge"}),
    ),
    EliteBinaryDescription(
        key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda s: None if s.gun_status is None else s.gun_status != "offline",
    ),
    EliteBinaryDescription(
        key="fault",
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_status_in({"fault"}),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: EliteConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        EliteBinarySensor(coordinator, pile_id, desc)
        for pile_id in coordinator.piles
        for desc in BINARY_SENSORS
    )


class EliteBinarySensor(EliteEntity, BinarySensorEntity):
    entity_description: EliteBinaryDescription

    def __init__(self, coordinator, pile_id: str, description: EliteBinaryDescription) -> None:
        super().__init__(coordinator, pile_id, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.pile)
