"""Client for the Elite Charger (FoxESS) cloud, rebuilt from the Android app 2.5.18.

This module has no Home Assistant imports, so tools/elite_cli.py can load it on
its own to test the connection outside HA.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import time
import uuid
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

HOST_FOREIGN = "charging.foxesscloud.com"  # app default ("FOREIGN_URL")
HOST_DOMESTIC = "charging.maitian-yun.com"  # China ("DOMESTIC_URL")

APP_VERSION = "2.5.18"
USER_SOURCE = "MT"
SUCCESS_CODE = 200
WS_HEARTBEAT_S = 10  # the app sends {"command":"heartbeat"} every 10 s

# GunStatusEnum (com.mt.iot.enums): code -> key used by the entities
GUN_STATUS_BY_CODE: dict[int, str] = {
    -1: "offline",
    0: "free",
    1: "insert_gun",
    2: "start",
    3: "charge",
    4: "car_pause",
    5: "stop",
    6: "fault",
    7: "pile_pause",
    8: "reservation",
    9: "delay_start",
}
GUN_STATUSES = list(GUN_STATUS_BY_CODE.values())


def normalize_keys(data: dict[str, Any]) -> dict[str, Any]:
    """Lowercase keys without "_"/"-": "aVoltage", "avoltage", "AVoltage", "a_voltage" -> "avoltage".

    The app decodes WebSocket messages with fastjson2, which matches field names
    regardless of case, so the cloud's exact spelling cannot be trusted.
    """
    return {str(k).replace("_", "").replace("-", "").lower(): v for k, v in data.items()}


def normalize_gun_status(value: Any) -> str | None:
    """Accept the enum name ("CHARGE"), its code (3) or a dict {"code": 3}."""
    if value is None:
        return None
    if isinstance(value, dict):
        value = value.get("code", value.get("name"))
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return GUN_STATUS_BY_CODE.get(int(value))
    text = str(value).strip()
    if text.lstrip("-").isdigit():
        return GUN_STATUS_BY_CODE.get(int(text))
    key = text.lower()
    return key if key in GUN_STATUSES else None


class EliteApiError(Exception):
    """The cloud answered with an error."""


class EliteAuthError(EliteApiError):
    """Wrong credentials or the session cannot be renewed."""


class EliteChargerApi:
    """REST client: same endpoints, headers and payloads as the app."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        username: str,
        password: str,
        host: str = HOST_FOREIGN,
    ) -> None:
        self._session = session
        self._username = username
        # The app sends the lowercase MD5 hex of the password (Md5Util.parseStrToMd5L32).
        self._password_md5 = hashlib.md5(password.encode("utf-8")).hexdigest()
        self.host = host
        self._token: str | None = None
        self._refresh_token: str | None = None
        self._expires_at: float = 0.0  # epoch seconds
        self._lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        scheme = "https" if self.host in (HOST_FOREIGN, HOST_DOMESTIC) else "http"
        return f"{scheme}://{self.host}/"

    @property
    def ws_url(self) -> str:
        scheme = "wss" if self.host in (HOST_FOREIGN, HOST_DOMESTIC) else "ws"
        return f"{scheme}://{self.host}/p/instant/pub/v1/messages/{uuid.uuid4()}"

    # ------------------------------------------------------------------ auth
    def _headers(self, auth: bool) -> dict[str, str]:
        headers = {
            "Device": "android",
            "Request-Id": str(int(time.time() * 1000)),
            "Language": "en",
            "Version": APP_VERSION,
            "userSource": USER_SOURCE,
            "Content-Type": "application/json; charset=UTF-8",
        }
        if auth and self._token:
            headers["Authorization"] = self._token
        return headers

    def _store_tokens(self, data: dict[str, Any]) -> None:
        token = data.get("accessToken")
        if not token:
            raise EliteAuthError("Risposta di login senza accessToken")
        self._token = token
        self._refresh_token = data.get("refreshToken") or self._refresh_token
        expires = data.get("expiresTime") or 0
        try:
            expires = float(expires)
        except (TypeError, ValueError):
            expires = 0
        now = time.time()
        if expires > 1e12:  # epoch milliseconds (what the app compares against)
            self._expires_at = expires / 1000
        elif expires > 1e9:  # epoch seconds
            self._expires_at = expires
        elif expires > 0:  # lifetime in seconds
            self._expires_at = now + expires
        else:
            self._expires_at = now + 3600

    async def login(self) -> None:
        body = {
            "username": self._username,
            "password": self._password_md5,
            "country": "other",
        }
        try:
            data = await self._raw("POST", "c/app/pub/v0/user/login", json_body=body, auth=False)
        except EliteApiError as err:
            raise EliteAuthError(str(err)) from err
        self._store_tokens(data or {})

    async def _refresh(self) -> None:
        if self._refresh_token:
            try:
                data = await self._raw(
                    "POST",
                    "c/app/pub/v0/user/refreshToken",
                    json_body={"token": self._refresh_token},
                    auth=False,
                )
                self._store_tokens(data or {})
                return
            except EliteApiError as err:
                _LOGGER.debug("Refresh token fallito (%s), nuovo login", err)
        await self.login()

    async def _ensure_token(self) -> None:
        async with self._lock:
            if not self._token:
                await self.login()
            elif self._expires_at - time.time() <= 30:
                await self._refresh()

    # ---------------------------------------------------------------- transport
    async def _raw(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
        auth: bool = True,
    ) -> Any:
        url = self.base_url + path.lstrip("/")
        try:
            async with self._session.request(
                method,
                url,
                json=json_body,
                params=params,
                headers=self._headers(auth),
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                text = await resp.text()
                if resp.status in (401, 403):
                    raise EliteAuthError(f"HTTP {resp.status}")
                if resp.status >= 400:
                    raise EliteApiError(f"HTTP {resp.status}: {text[:200]}")
        except aiohttp.ClientError as err:
            raise EliteApiError(f"Errore di rete: {err}") from err
        except asyncio.TimeoutError as err:
            raise EliteApiError("Timeout verso il cloud") from err

        try:
            payload = json.loads(text) if text else {}
        except ValueError as err:
            raise EliteApiError(f"Risposta non JSON: {text[:200]}") from err
        if not isinstance(payload, dict) or "errorCode" not in payload:
            return payload
        if payload.get("errorCode") != SUCCESS_CODE:
            raise EliteApiError(
                f"{path}: errorCode={payload.get('errorCode')} msg={payload.get('msg')}"
            )
        return payload.get("data")

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        params: dict[str, Any] | None = None,
    ) -> Any:
        await self._ensure_token()
        try:
            return await self._raw(method, path, json_body=json_body, params=params)
        except EliteAuthError:
            # Same behaviour as TokenInterceptor: on 403 renew the token and retry once.
            async with self._lock:
                await self._refresh()
            return await self._raw(method, path, json_body=json_body, params=params)

    # -------------------------------------------------------------- endpoints
    async def get_piles(self) -> dict[str, list[dict[str, Any]]]:
        """{"CLD": [cloud chargers], "BLT": [Bluetooth-only chargers]}."""
        data = await self.request("GET", "p/basic/app/v1/piles/list", params={"content": ""})
        data = data or {}
        return {"CLD": data.get("CLD") or [], "BLT": data.get("BLT") or []}

    async def get_about(self, pile_id: str) -> dict[str, Any]:
        return await self.request("GET", f"p/basic/app/v1/piles/{pile_id}/about") or {}

    async def get_settings(self, pile_id: str) -> dict[str, Any]:
        return await self.request("GET", f"p/basic/app/v1/piles/{pile_id}/settings") or {}

    async def set_setting(self, pile_id: str, config_type: str, value: Any) -> Any:
        """SetPileParamsPo, as WsHandler.setCurrent does it."""
        body = {
            "id": random.randint(0, 29998),
            "pileId": pile_id,
            "sendFlag": True,
            "configType": config_type,
            "configValue": str(value),
        }
        return await self.request("POST", "p/basic/app/v2/piles/settings", json_body=body)

    async def set_max_current(self, pile_id: str, amps: int) -> Any:
        return await self.set_setting(pile_id, "electricCurrent", int(amps))

    async def get_unfinished_order(self, gun_biz_id: str) -> str | None:
        data = await self.request(
            "GET", f"p/operation/app/v1/orders/queryNotFinishLastOne/{gun_biz_id}"
        )
        code = (data or {}).get("orderCode") if isinstance(data, dict) else None
        return code or None

    async def create_order_code(self, pile_id: str, protocol_type: str | None) -> str:
        params = {"protocolType": protocol_type} if protocol_type else None
        data = await self.request(
            "GET", f"p/operation/v1/orders/createCode/{pile_id}", params=params
        )
        code = (data or {}).get("orderCode") if isinstance(data, dict) else None
        if not code:
            raise EliteApiError("Il cloud non ha restituito un orderCode")
        return code

    async def start_charging(
        self, pile_id: str, gun_biz_id: str, protocol_type: str | None
    ) -> str:
        """createCode, then charging/start with appStartType=2 (as the app does)."""
        order_code = await self.create_order_code(pile_id, protocol_type)
        await self.request(
            "POST", f"p/basic/app/v1/piles/charging/start/{gun_biz_id}/{order_code}/2"
        )
        return order_code

    async def stop_charging(self, gun_biz_id: str, order_code: str | None = None) -> None:
        if not order_code:
            order_code = await self.get_unfinished_order(gun_biz_id)
        if not order_code:
            raise EliteApiError("Nessuna ricarica in corso da fermare")
        await self.request(
            "POST", f"p/basic/app/v1/piles/charging/stop/{gun_biz_id}/{order_code}"
        )


class EliteChargerWebSocket:
    """Live push channel: the app subscribes to topic "device:<pileID>"."""

    def __init__(
        self,
        api: EliteChargerApi,
        session: aiohttp.ClientSession,
        pile_ids: Iterable[str],
        on_message: Callable[[dict[str, Any]], Awaitable[None] | None],
    ) -> None:
        self._api = api
        self._session = session
        self._pile_ids = list(pile_ids)
        self._on_message = on_message
        self._stopped = False
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self.connected = False

    async def stop(self) -> None:
        self._stopped = True
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()

    async def run(self) -> None:
        delay = 3
        while not self._stopped:
            try:
                await self._run_once()
                delay = 3
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - keep reconnecting
                _LOGGER.debug("WebSocket chiuso: %s", err)
            self.connected = False
            if self._stopped:
                break
            await asyncio.sleep(delay)
            delay = min(delay * 2, 120)

    async def _run_once(self) -> None:
        url = self._api.ws_url
        async with self._session.ws_connect(url, heartbeat=30) as ws:
            self._ws = ws
            self.connected = True
            _LOGGER.debug("WebSocket connesso: %s", url)
            for pile_id in self._pile_ids:
                await ws.send_json(
                    {"command": "subscribe", "payload": {"topic": f"device:{pile_id}"}}
                )
            beat = asyncio.create_task(self._heartbeat(ws))
            try:
                async for msg in ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await self._dispatch(msg.data)
                    elif msg.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSED):
                        break
            finally:
                beat.cancel()

    async def _heartbeat(self, ws: aiohttp.ClientWebSocketResponse) -> None:
        while not ws.closed:
            await asyncio.sleep(WS_HEARTBEAT_S)
            await ws.send_json({"command": "heartbeat", "payload": {}})

    async def _dispatch(self, text: str) -> None:
        try:
            data = json.loads(text)
        except ValueError:
            _LOGGER.debug("WS messaggio non JSON: %s", text[:200])
            return
        if not isinstance(data, dict):
            return
        # Some servers wrap the business object in "msg"/"data" as a string.
        if "bizType" not in data:
            for key in ("msg", "data", "payload"):
                inner = data.get(key)
                if isinstance(inner, str):
                    try:
                        inner = json.loads(inner)
                    except ValueError:
                        continue
                if isinstance(inner, dict) and "bizType" in inner:
                    data = inner
                    break
        result = self._on_message(data)
        if asyncio.iscoroutine(result):
            await result
