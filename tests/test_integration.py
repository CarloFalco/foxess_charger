"""Home Assistant tests: config flow, entities, push updates and commands."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.exceptions import HomeAssistantError  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.elite_charger.api import EliteAuthError  # noqa: E402
from custom_components.elite_charger.const import CONF_HOST, DOMAIN  # noqa: E402

PILE = "ABC123"
API = "custom_components.elite_charger.api.EliteChargerApi"
PILES = {
    "CLD": [{"pileID": PILE, "pileName": "Garage", "minCurrent": 6, "maxCurrent": 32,
             "model": "A7300", "gunList": [{"bizId": "gun-1", "gunCode": 1}]}],
    "BLT": [],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
def api():
    async def idle(self):
        await asyncio.Event().wait()

    with (
        patch(f"{API}.login", AsyncMock()),
        patch(f"{API}.get_piles", AsyncMock(return_value=PILES)),
        patch(f"{API}.get_about", AsyncMock(return_value={"protocolType": "WM", "versionCode": "1.2"})),
        patch(f"{API}.get_settings", AsyncMock(return_value={"electricCurrent": "16"})),
        patch(f"{API}.get_unfinished_order", AsyncMock(return_value=None)),
        patch(f"{API}.start_charging", AsyncMock(return_value="555")) as start,
        patch(f"{API}.stop_charging", AsyncMock()) as stop,
        patch(f"{API}.set_max_current", AsyncMock()) as current,
        patch("custom_components.elite_charger.api.EliteChargerWebSocket.run", idle),
    ):
        yield {"start": start, "stop": stop, "current": current}


async def test_config_flow(hass: HomeAssistant, api) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()


async def test_config_flow_bad_auth(hass: HomeAssistant) -> None:
    with patch(f"{API}.login", AsyncMock(side_effect=EliteAuthError("no"))):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "me", CONF_PASSWORD: "bad", CONF_HOST: "charging.foxesscloud.com"},
        )
    assert result["errors"] == {"base": "invalid_auth"}


async def test_entities_push_and_commands(hass: HomeAssistant, api) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="me@example.com",
        data={CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("number.garage_maximum_current").state == "16.0"
    assert hass.states.get("switch.garage_charging").state == "off"

    coordinator = entry.runtime_data
    coordinator._on_push({"bizType": "GUN_STATUS", "pileId": PILE, "status": "CHARGE"})
    coordinator._on_push({"bizType": "CHARGING_DATA_SEND", "pileId": PILE, "chargePower": 7.1,
                          "chargeElectricity": 3.25, "chargeTime": 42, "aVoltage": 231.0,
                          "bVoltage": -1, "aCurrent": 30.5, "orderCode": "555"})
    await hass.async_block_till_done()

    assert hass.states.get("sensor.garage_status").state == "charge"
    assert hass.states.get("sensor.garage_power").state == "7.1"
    assert hass.states.get("sensor.garage_session_energy").state == "3.25"
    assert hass.states.get("sensor.garage_voltage_l1").state == "231.0"
    assert hass.states.get("sensor.garage_voltage_l2").state == "unknown"
    assert hass.states.get("binary_sensor.garage_charging").state == "on"
    assert hass.states.get("switch.garage_charging").state == "on"

    await hass.services.async_call(
        "number", "set_value", {"entity_id": "number.garage_maximum_current", "value": 10}, blocking=True
    )
    api["current"].assert_awaited_once_with(PILE, 10)

    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.garage_charging"}, blocking=True
    )
    api["stop"].assert_awaited_once_with("gun-1", "555")
    assert hass.states.get("switch.garage_charging").state == "off"

    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.garage_charging"}, blocking=True
    )
    api["start"].assert_awaited_once_with(PILE, "gun-1", "WM")

    coordinator._on_push({"bizType": "GUN_STATUS", "pileId": PILE, "status": 1})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.garage_power").state == "0.0"
    assert hass.states.get("binary_sensor.garage_vehicle_plugged_in").state == "on"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_status_from_list_when_websocket_down(hass: HomeAssistant, api) -> None:
    piles = {"CLD": [{**PILES["CLD"][0], "status": "offline"}], "BLT": []}
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="me@example.com",
        data={CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    entry.add_to_hass(hass)
    with patch(f"{API}.get_piles", AsyncMock(return_value=piles)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.garage_status").state == "offline"
        assert hass.states.get("binary_sensor.garage_online").state == "off"

        # The WebSocket (idle in tests) never connects: the next poll follows the list.
        piles["CLD"][0]["status"] = "free"
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get("sensor.garage_status").state == "free"
        assert hass.states.get("binary_sensor.garage_online").state == "on"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_diagnostics_redacted(hass: HomeAssistant, api) -> None:
    from custom_components.elite_charger.diagnostics import (  # noqa: PLC0415
        async_get_config_entry_diagnostics,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="me@example.com",
        data={CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["integration_version"] == "0.1.3"
    assert diag["entry"][CONF_PASSWORD] == "**REDACTED**"
    assert diag["entry"][CONF_USERNAME] == "**REDACTED**"
    assert diag["piles"][0]["pile_id"] == "**REDACTED**"
    assert diag["piles"][0]["settings"] == {"electricCurrent": "16"}

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_single_phase_and_key_spelling(hass: HomeAssistant, api) -> None:
    """7 kW charger, cloud message with lowercase field names (as fastjson2 accepts)."""
    piles = {"CLD": [{**PILES["CLD"][0], "power": 7}], "BLT": []}
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="me@example.com",
        data={CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    entry.add_to_hass(hass)
    with patch(f"{API}.get_piles", AsyncMock(return_value=piles)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert hass.states.get("sensor.garage_voltage_l1") is None
    assert hass.states.get("sensor.garage_current_l1") is None

    coordinator = entry.runtime_data
    coordinator._on_push({"bizType": "GUN_STATUS", "pileId": PILE, "status": "CHARGE"})
    coordinator._on_push({"bizType": "CHARGING_DATA_SEND", "pileId": PILE, "chargePower": 2.96,
                          "chargeElectricity": 0.58, "chargeTime": 11,
                          "avoltage": 229.4, "bvoltage": -1, "cvoltage": -1,
                          "ACurrent": 12.9, "b_current": -1, "ccurrent": -1, "ordercode": "556"})
    await hass.async_block_till_done()

    assert hass.states.get("sensor.garage_voltage").state == "229.4"
    assert hass.states.get("sensor.garage_current").state == "12.9"
    assert hass.states.get("sensor.garage_power").state == "2.96"
    assert coordinator.piles[PILE].order_code == "556"
    assert coordinator.piles[PILE].last_messages["CHARGING_DATA_SEND"]["avoltage"] == 229.4

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_work_mode_blocks_remote_start(hass: HomeAssistant, api) -> None:
    """In Plug and Play the charger refuses remote start ("Note in controlled mode")."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="me@example.com",
        data={CONF_USERNAME: "me@example.com", CONF_PASSWORD: "pw", CONF_HOST: "charging.foxesscloud.com"},
    )
    entry.add_to_hass(hass)
    settings = {"electricCurrent": "16", "chargingMode": "DirectCharging"}
    with (
        patch(f"{API}.get_settings", AsyncMock(return_value=settings)),
        patch(f"{API}.set_setting", AsyncMock()) as set_setting,
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("select.garage_work_mode").state == "plug_and_play"
        coordinator = entry.runtime_data

        # Car plugged in: the app greys the work mode out, so does HA.
        coordinator._on_push({"bizType": "GUN_STATUS", "pileId": PILE, "status": "INSERT_GUN"})
        with pytest.raises(HomeAssistantError, match="colonnina libera"):
            await hass.services.async_call(
                "select", "select_option",
                {"entity_id": "select.garage_work_mode", "option": "controlled"}, blocking=True,
            )
        set_setting.assert_not_awaited()
        coordinator._on_push({"bizType": "GUN_STATUS", "pileId": PILE, "status": "FREE"})

        with pytest.raises(HomeAssistantError, match="modalità controllata"):
            await hass.services.async_call(
                "switch", "turn_on", {"entity_id": "switch.garage_charging"}, blocking=True
            )
        api["start"].assert_not_awaited()

        await hass.services.async_call(
            "select", "select_option",
            {"entity_id": "select.garage_work_mode", "option": "controlled"}, blocking=True,
        )
        set_setting.assert_awaited_once_with(PILE, "chargingMode", "Controlled")
        assert hass.states.get("select.garage_work_mode").state == "controlled"

        await hass.services.async_call(
            "switch", "turn_on", {"entity_id": "switch.garage_charging"}, blocking=True
        )
        api["start"].assert_awaited_once()

    assert await hass.config_entries.async_unload(entry.entry_id)
