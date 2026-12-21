"""Coordinator: REST polling plus WebSocket push for the Elite Charger cloud."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import (
    EliteApiError,
    EliteAuthError,
    EliteChargerApi,
    EliteChargerWebSocket,
    normalize_gun_status,
    normalize_keys,
)
from .const import (
    DOMAIN,
    SCAN_INTERVAL,
    SESSION_STATES,
    WORK_MODE_CHANGE_STATUSES,
    WORK_MODE_CONTROLLED,
    WORK_MODE_LOCKED,
    WORK_MODES,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class PileState:
    """Everything known about one charger (pile) and its first gun."""

    pile_id: str
    info: dict[str, Any] = field(default_factory=dict)
    about: dict[str, Any] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)
    gun_status: str | None = None
    charging: dict[str, Any] = field(default_factory=dict)
    order_code: str | None = None
    last_order: dict[str, Any] = field(default_factory=dict)
    run_data: dict[str, Any] = field(default_factory=dict)
    # Last raw message per bizType, exactly as received: shown in the diagnostics.
    last_messages: dict[str, Any] = field(default_factory=dict)

    @property
    def gun(self) -> dict[str, Any]:
        guns = self.info.get("gunList") or []
        return guns[0] if guns else {}

    @property
    def gun_biz_id(self) -> str | None:
        return self.gun.get("bizId")

    @property
    def name(self) -> str:
        return self.info.get("pileName") or self.pile_id

    @property
    def work_mode(self) -> str | None:
        """"controlled", "plug_and_play", "locked" or None if unknown."""
        raw = self.settings.get("chargingMode")
        return next((key for key, value in WORK_MODES.items() if value == raw), None)

    @property
    def single_phase(self) -> bool:
        """7 kW chargers: the app shows one voltage/current (max of the phases)."""
        try:
            return int(float(self.info.get("power"))) == 7
        except (TypeError, ValueError):
            return False

    @property
    def protocol_type(self) -> str | None:
        return self.about.get("protocolType") or self.info.get("protocolType")


class EliteChargerCoordinator(DataUpdateCoordinator[dict[str, PileState]]):
    """Polls the pile list/settings and keeps a WebSocket open for live data."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: EliteChargerApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        self.piles: dict[str, PileState] = {}
        self._ws: EliteChargerWebSocket | None = None
        self._ws_task: asyncio.Task | None = None

    # ------------------------------------------------------------- polling
    async def _async_update_data(self) -> dict[str, PileState]:
        try:
            lists = await self.api.get_piles()
            for info in lists["CLD"]:
                pile_id = info.get("pileID")
                if not pile_id:
                    continue
                state = self.piles.setdefault(pile_id, PileState(pile_id))
                state.info = info
                if not state.about:
                    try:
                        state.about = await self.api.get_about(pile_id)
                    except EliteApiError as err:
                        _LOGGER.debug("about %s: %s", pile_id, err)
                try:
                    state.settings = await self.api.get_settings(pile_id)
                except EliteApiError as err:
                    _LOGGER.debug("settings %s: %s", pile_id, err)
                if state.gun_biz_id:
                    try:
                        state.order_code = await self.api.get_unfinished_order(state.gun_biz_id)
                    except EliteApiError as err:
                        _LOGGER.debug("order %s: %s", pile_id, err)
                if state.gun_status is None or not self.websocket_connected:
                    # The list carries the status too ("offline", "charge", ...): use it
                    # until the first push arrives and whenever the WebSocket is down.
                    listed = normalize_gun_status(info.get("status"))
                    if listed:
                        state.gun_status = listed
            if lists["BLT"] and not self.piles:
                _LOGGER.warning(
                    "Le colonnine %s sono solo Bluetooth: non sono raggiungibili dal cloud",
                    [p.get("pileID") for p in lists["BLT"]],
                )
        except EliteAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except EliteApiError as err:
            raise UpdateFailed(str(err)) from err

        self._ensure_websocket()
        return self.piles

    # ----------------------------------------------------------- websocket
    @property
    def websocket_connected(self) -> bool:
        return bool(self._ws and self._ws.connected)

    def _ensure_websocket(self) -> None:
        if self._ws_task is not None and not self._ws_task.done():
            return
        if not self.piles:
            return
        session = async_get_clientsession(self.hass)
        self._ws = EliteChargerWebSocket(self.api, session, list(self.piles), self._on_push)
        self._ws_task = self.config_entry.async_create_background_task(
            self.hass, self._ws.run(), f"{DOMAIN}_websocket"
        )

    async def async_shutdown(self) -> None:
        if self._ws is not None:
            await self._ws.stop()
        if self._ws_task is not None:
            self._ws_task.cancel()
        await super().async_shutdown()

    def _on_push(self, msg: dict[str, Any]) -> None:
        raw = msg
        msg = normalize_keys(raw)  # keys lowercased: "aVoltage" -> "avoltage"
        biz_type = msg.get("biztype")
        pile_id = msg.get("pileid") or msg.get("chargerid")
        state = self.piles.get(pile_id) if pile_id else None
        if state is None and len(self.piles) == 1:
            state = next(iter(self.piles.values()))
        if state is None or not biz_type:
            _LOGGER.debug("WS ignorato: %s", raw)
            return
        _LOGGER.debug("WS %s: %s", biz_type, raw)
        state.last_messages[biz_type] = raw

        if biz_type == "GUN_STATUS":
            status = normalize_gun_status(msg.get("status"))
            if status:
                state.gun_status = status
                if status not in SESSION_STATES:
                    state.charging = {**state.charging, "chargepower": 0.0,
                                      "acurrent": 0.0, "bcurrent": 0.0, "ccurrent": 0.0}
        elif biz_type == "CHARGING_DATA_SEND":
            state.charging = msg
            if msg.get("ordercode"):
                state.order_code = msg["ordercode"]
        elif biz_type == "START_CHARGE_NOTICE":
            if msg.get("ordercode"):
                state.order_code = msg["ordercode"]
        elif biz_type in ("STOP_CHARGE_NOTICE", "STOP_CHARGE"):
            state.order_code = None
        elif biz_type == "PILE_ORDER":
            state.last_order = msg
        elif biz_type == "PILE_STATUS_CHANGE":
            # The meaning of "type" is not documented in the app: keep it raw.
            state.run_data["pile_status_change"] = {
                "type": msg.get("type"),
                "offlineReason": msg.get("offlinereason"),
            }
        elif biz_type == "RUN_DATA":
            for item in msg.get("datalist") or []:
                if not isinstance(item, dict):
                    continue
                item = normalize_keys(item)
                key = item.get("pileunittypebaseenum")
                if isinstance(key, str):
                    state.run_data[key] = item.get("value")
        else:
            return
        self.async_set_updated_data(self.piles)

    # ------------------------------------------------------------- actions
    async def async_start(self, pile_id: str) -> None:
        state = self.piles[pile_id]
        if not state.gun_biz_id:
            raise HomeAssistantError("Pistola della colonnina non trovata")
        mode = state.settings.get("chargingMode")
        if mode and mode != WORK_MODE_CONTROLLED:
            # Same check the charger does: it refuses with NOT_CONTROL_MODEL.
            raise HomeAssistantError(
                f"La colonnina è in modalità '{mode}': l'avvio da remoto funziona solo "
                "in modalità controllata (entità 'Modalità di lavoro' o app Elite Charger)"
            )
        try:
            state.order_code = await self.api.start_charging(
                pile_id, state.gun_biz_id, state.protocol_type
            )
        except EliteApiError as err:
            raise HomeAssistantError(f"Avvio ricarica fallito: {err}") from err
        state.gun_status = "start"
        self.async_set_updated_data(self.piles)

    async def async_stop(self, pile_id: str) -> None:
        state = self.piles[pile_id]
        if not state.gun_biz_id:
            raise HomeAssistantError("Pistola della colonnina non trovata")
        try:
            await self.api.stop_charging(state.gun_biz_id, state.order_code)
        except EliteApiError as err:
            raise HomeAssistantError(f"Arresto ricarica fallito: {err}") from err
        state.order_code = None
        state.gun_status = "stop"
        self.async_set_updated_data(self.piles)

    async def async_set_current(self, pile_id: str, amps: int) -> None:
        state = self.piles[pile_id]
        try:
            await self.api.set_max_current(pile_id, amps)
        except EliteApiError as err:
            raise HomeAssistantError(f"Impostazione corrente fallita: {err}") from err
        state.settings = {**state.settings, "electricCurrent": str(amps)}
        self.async_set_updated_data(self.piles)

    async def async_set_work_mode(self, pile_id: str, option: str) -> None:
        state = self.piles[pile_id]
        value = WORK_MODES[option]
        if value == state.settings.get("chargingMode"):
            return
        # Same rule as the app (UIUtils.workModelState): the work mode can be
        # changed only with the gun free or in fault, or when leaving Locked.
        if (
            state.gun_status not in WORK_MODE_CHANGE_STATUSES
            and state.settings.get("chargingMode") != WORK_MODE_LOCKED
        ):
            raise HomeAssistantError(
                f"Impossibile cambiare modalità con la colonnina in stato '{state.gun_status}': "
                "si può cambiare solo a colonnina libera (auto scollegata)"
            )
        try:
            await self.api.set_setting(pile_id, "chargingMode", value)
        except EliteApiError as err:
            raise HomeAssistantError(f"Cambio modalità fallito: {err}") from err
        state.settings = {**state.settings, "chargingMode": value}
        self.async_set_updated_data(self.piles)
