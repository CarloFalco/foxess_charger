"""Sensors: gun status and live charging data."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfPower,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import EliteConfigEntry
from .api import GUN_STATUSES
from .coordinator import PileState
from .entity import EliteEntity


def _num(key: str) -> Callable[[PileState], Any]:
    def get(state: PileState) -> Any:
        value = state.charging.get(key)
        if value is None:
            return None
        try:
            value = float(value)
        except (TypeError, ValueError):
            return None
        return None if value < 0 else value  # the app hides negative (absent) phases

    return get


@dataclass(frozen=True, kw_only=True)
class EliteSensorDescription(SensorEntityDescription):
    value_fn: Callable[[PileState], Any]


SENSORS: tuple[EliteSensorDescription, ...] = (
    EliteSensorDescription(
        key="status",
        device_class=SensorDeviceClass.ENUM,
        options=GUN_STATUSES,
        value_fn=lambda s: s.gun_status,
    ),
    EliteSensorDescription(
        key="power",
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.KILO_WATT,
        suggested_display_precision=2,
        value_fn=_num("chargePower"),
    ),
    EliteSensorDescription(
        key="session_energy",
        device_class=SensorDeviceClass.ENERGY,
        state_class=SensorStateClass.TOTAL_INCREASING,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=_num("chargeElectricity"),
    ),
    EliteSensorDescription(
        key="session_duration",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        value_fn=_num("chargeTime"),
    ),
    *(
        EliteSensorDescription(
            key=f"voltage_{phase}",
            device_class=SensorDeviceClass.VOLTAGE,
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=UnitOfElectricPotential.VOLT,
            suggested_display_precision=1,
            value_fn=_num(f"{src}Voltage"),
        )
        for phase, src in (("l1", "a"), ("l2", "b"), ("l3", "c"))
    ),
    *(
        EliteSensorDescription(
            key=f"current_{phase}",
            device_class=SensorDeviceClass.CURRENT,
            state_class=SensorStateClass.MEASUREMENT,
            native_unit_of_measurement=UnitOfElectricCurrent.AMPERE,
            suggested_display_precision=1,
            value_fn=_num(f"{src}Current"),
        )
        for phase, src in (("l1", "a"), ("l2", "b"), ("l3", "c"))
    ),
    EliteSensorDescription(
        key="order_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.order_code,
    ),
    EliteSensorDescription(
        key="last_session_energy",
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=2,
        value_fn=lambda s: s.last_order.get("electricity"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: EliteConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        EliteSensor(coordinator, pile_id, desc)
        for pile_id in coordinator.piles
        for desc in SENSORS
    )


class EliteSensor(EliteEntity, SensorEntity):
    entity_description: EliteSensorDescription

    def __init__(self, coordinator, pile_id: str, description: EliteSensorDescription) -> None:
        super().__init__(coordinator, pile_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.pile)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key != "status":
            return None
        pile = self.pile
        return {
            "pile_id": pile.pile_id,
            "cloud_status": pile.info.get("status"),
            "work_mode": pile.info.get("workMode"),
            "network": pile.info.get("joinNetworkType"),
            "charging_mode": pile.settings.get("chargingMode"),
            "websocket": self.coordinator.websocket_connected,
        }
