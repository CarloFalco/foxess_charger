"""Test the Elite Charger cloud without Home Assistant.

    pip install aiohttp
    python tools/elite_cli.py list
    python tools/elite_cli.py watch            # live WebSocket messages
    python tools/elite_cli.py current 16       # max current, amps
    python tools/elite_cli.py start | stop

Credentials come from ELITE_USER / ELITE_PASSWORD, or are asked for.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import importlib.util
import json
import logging
import os
import sys
from pathlib import Path

import aiohttp

API_PATH = Path(__file__).resolve().parent.parent / "custom_components" / "elite_charger" / "api.py"
_spec = importlib.util.spec_from_file_location("elite_api", API_PATH)
api_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api_mod)


def dump(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("command", choices=["list", "watch", "current", "start", "stop"])
    parser.add_argument("value", nargs="?", help="amps for 'current'")
    parser.add_argument("--pile", help="pileID (default: the first cloud charger)")
    parser.add_argument("--host", default=api_mod.HOST_FOREIGN)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO)

    user = os.environ.get("ELITE_USER") or input("E-mail: ")
    password = os.environ.get("ELITE_PASSWORD") or getpass.getpass("Password: ")

    async with aiohttp.ClientSession() as session:
        api = api_mod.EliteChargerApi(session, user, password, args.host)
        await api.login()
        print("Login OK")
        piles = await api.get_piles()
        cloud = piles["CLD"]
        if args.command == "list":
            dump(piles)
            for pile in cloud:
                pid = pile["pileID"]
                print(f"\n--- {pid}: about ---")
                dump(await api.get_about(pid))
                print(f"--- {pid}: settings ---")
                dump(await api.get_settings(pid))
            return 0

        if not cloud:
            print("Nessuna colonnina cloud (CLD) su questo account. BLT:", [p.get("pileID") for p in piles["BLT"]])
            return 1
        pile = next((p for p in cloud if p["pileID"] == args.pile), cloud[0]) if args.pile else cloud[0]
        pid = pile["pileID"]
        gun = (pile.get("gunList") or [{}])[0]
        print(f"Colonnina {pid} ({pile.get('pileName')}), pistola bizId={gun.get('bizId')}")

        if args.command == "watch":
            def on_msg(msg):
                print(json.dumps(msg, ensure_ascii=False))
            ws = api_mod.EliteChargerWebSocket(api, session, [pid], on_msg)
            print("In ascolto (Ctrl+C per uscire)...")
            await ws.run()
        elif args.command == "current":
            if not args.value:
                parser.error("indica gli ampere, es. 'current 16'")
            dump(await api.set_max_current(pid, int(args.value)))
        elif args.command == "start":
            about = await api.get_about(pid)
            dump({"orderCode": await api.start_charging(pid, gun["bizId"], about.get("protocolType"))})
        elif args.command == "stop":
            await api.stop_charging(gun["bizId"])
            print("Stop inviato")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except KeyboardInterrupt:
        pass
