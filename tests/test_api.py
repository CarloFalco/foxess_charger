"""Tests for api.py against a fake cloud that mimics the app's endpoints."""

from __future__ import annotations

import asyncio
import hashlib
import importlib.util
import json
import time
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web

API_PATH = Path(__file__).resolve().parent.parent / "custom_components" / "elite_charger" / "api.py"
_spec = importlib.util.spec_from_file_location("elite_api_test", API_PATH)
api_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api_mod)

# The fake cloud listens on localhost: allow sockets if the HA test plugin is loaded.
pytestmark = pytest.mark.enable_socket

PILE = "ABC123"
GUN = "gun-biz-1"


def ok(data):
    return web.json_response({"code": "0", "errorCode": 200, "msg": "ok", "data": data})


class FakeCloud:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []
        self.ws_received: list[dict] = []
        self.token_valid = True

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/c/app/pub/v0/user/login", self.login)
        app.router.add_post("/c/app/pub/v0/user/refreshToken", self.refresh)
        app.router.add_get("/p/basic/app/v1/piles/list", self.piles)
        app.router.add_get("/p/basic/app/v1/piles/{pile}/about", self.generic({"protocolType": "WM"}))
        app.router.add_post("/p/basic/app/v2/piles/settings", self.generic(None))
        app.router.add_get("/p/operation/v1/orders/createCode/{pile}", self.generic({"orderCode": "777"}))
        app.router.add_post("/p/basic/app/v1/piles/charging/start/{gun}/{order}/{t}", self.generic(None))
        app.router.add_get(
            "/p/operation/app/v1/orders/queryNotFinishLastOne/{gun}", self.generic({"orderCode": "777"})
        )
        app.router.add_post("/p/basic/app/v1/piles/charging/stop/{gun}/{order}", self.generic(None))
        app.router.add_get("/p/instant/pub/v1/messages/{uid}", self.ws)
        return app

    async def _record(self, request: web.Request) -> dict:
        body = await request.text()
        self.calls.append((request.method, request.path_qs, {"headers": dict(request.headers), "body": body}))
        return json.loads(body) if body else {}

    async def login(self, request):
        body = await self._record(request)
        if body["password"] != hashlib.md5(b"secret").hexdigest():
            return web.json_response({"errorCode": 40001, "msg": "bad password", "data": None})
        return ok({"accessToken": "tok1", "refreshToken": "ref1",
                   "expiresTime": int(time.time() * 1000) + 3_600_000, "userType": 10})

    async def refresh(self, request):
        await self._record(request)
        self.token_valid = True
        return ok({"accessToken": "tok2", "refreshToken": "ref2",
                   "expiresTime": int(time.time() * 1000) + 3_600_000})

    async def piles(self, request):
        await self._record(request)
        if not self.token_valid or not request.headers.get("Authorization"):
            return web.Response(status=403)
        return ok({"CLD": [{"pileID": PILE, "pileName": "Garage", "minCurrent": 6, "maxCurrent": 32,
                            "gunList": [{"bizId": GUN, "gunCode": 1}]}], "BLT": []})

    def generic(self, data):
        async def handler(request):
            await self._record(request)
            return ok(data)
        return handler

    async def ws(self, request):
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            payload = json.loads(msg.data)
            self.ws_received.append(payload)
            if payload["command"] == "subscribe":
                await ws.send_str(json.dumps({"bizType": "GUN_STATUS", "pileId": PILE, "status": "CHARGE"}))
                await ws.send_str(json.dumps({"msg": json.dumps(
                    {"bizType": "CHARGING_DATA_SEND", "pileId": PILE, "chargePower": 7.2})}))
        return ws


@pytest.fixture
async def cloud(aiohttp_server):
    fake = FakeCloud()
    server = await aiohttp_server(fake.app())
    return fake, f"127.0.0.1:{server.port}"


async def test_login_headers_and_list(cloud):
    fake, host = cloud
    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, "me@example.com", "secret", host)
        piles = await api.get_piles()
    assert piles["CLD"][0]["pileID"] == PILE
    method, path, req = fake.calls[0]
    assert path == "/c/app/pub/v0/user/login"
    assert json.loads(req["body"]) == {
        "username": "me@example.com",
        "password": hashlib.md5(b"secret").hexdigest(),
        "country": "other",
    }
    headers = fake.calls[1][2]["headers"]
    assert headers["Authorization"] == "tok1"
    assert headers["userSource"] == "MT" and headers["Device"] == "android"
    assert fake.calls[1][1] == "/p/basic/app/v1/piles/list?content="


async def test_bad_password(cloud):
    _, host = cloud
    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, "me", "wrong", host)
        with pytest.raises(api_mod.EliteAuthError):
            await api.login()


async def test_refresh_on_403(cloud):
    fake, host = cloud
    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, "me", "secret", host)
        await api.login()
        fake.token_valid = False
        piles = await api.get_piles()
    assert piles["CLD"]
    assert any(p == "/c/app/pub/v0/user/refreshToken" for _, p, _ in fake.calls)
    assert fake.calls[-1][2]["headers"]["Authorization"] == "tok2"


async def test_start_stop_current(cloud):
    fake, host = cloud
    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, "me", "secret", host)
        order = await api.start_charging(PILE, GUN, "WM")
        await api.stop_charging(GUN)
        await api.set_max_current(PILE, 16)
    paths = [p for _, p, _ in fake.calls]
    assert order == "777"
    assert f"/p/operation/v1/orders/createCode/{PILE}?protocolType=WM" in paths
    assert f"/p/basic/app/v1/piles/charging/start/{GUN}/777/2" in paths
    assert f"/p/basic/app/v1/piles/charging/stop/{GUN}/777" in paths
    body = json.loads(fake.calls[-1][2]["body"])
    assert body["pileId"] == PILE and body["configType"] == "electricCurrent"
    assert body["configValue"] == "16" and body["sendFlag"] is True


async def test_websocket_subscribe_and_dispatch(cloud):
    fake, host = cloud
    got: list[dict] = []
    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, "me", "secret", host)
        ws = api_mod.EliteChargerWebSocket(api, session, [PILE], got.append)
        task = asyncio.create_task(ws.run())
        for _ in range(50):
            if len(got) >= 2:
                break
            await asyncio.sleep(0.05)
        await ws.stop()
        task.cancel()
    assert fake.ws_received[0] == {"command": "subscribe", "payload": {"topic": f"device:{PILE}"}}
    assert got[0]["status"] == "CHARGE"
    assert got[1]["bizType"] == "CHARGING_DATA_SEND" and got[1]["chargePower"] == 7.2


def test_normalize_status():
    n = api_mod.normalize_gun_status
    assert n("CHARGE") == "charge"
    assert n(3) == "charge"
    assert n("-1") == "offline"
    assert n({"code": 1, "desc": "x"}) == "insert_gun"
    assert n("boh") is None and n(None) is None
