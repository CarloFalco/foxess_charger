#!/usr/bin/env python3
"""Read-only Modbus TCP probe for a FoxESS EV charger.

Run it from any machine on the same network as the wallbox to check that the
charger answers Modbus TCP *before* installing the integration. It only reads:
nothing is ever written to the device.

    python tools/test_modbus.py 192.168.1.50
    python tools/test_modbus.py 192.168.1.50 --port 502 --slave-id 1
"""
from __future__ import annotations

import argparse
import socket
import sys

STATUS_MAP = {
    0: "idle", 1: "connected", 2: "ready", 3: "charging", 4: "paused",
    5: "finished", 6: "fault", 7: "reserved", 8: "locked",
}


def recv_exact(sock: socket.socket, count: int) -> bytes | None:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            return None
        buf.extend(chunk)
    return bytes(buf)


def read_registers(host: str, port: int, slave_id: int, address: int,
                   count: int, timeout: float) -> list[int]:
    """Read holding registers with FC 0x03. Raises RuntimeError on failure."""
    pdu = b"\x03" + address.to_bytes(2, "big") + count.to_bytes(2, "big")
    adu = (
        (1).to_bytes(2, "big")            # transaction id
        + (0).to_bytes(2, "big")          # protocol id
        + (1 + len(pdu)).to_bytes(2, "big")
        + slave_id.to_bytes(1, "big")
        + pdu
    )

    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(adu)

        header = recv_exact(sock, 6)
        if header is None:
            raise RuntimeError("connessione chiusa dal dispositivo senza risposta")
        length = int.from_bytes(header[4:6], "big")

        body = recv_exact(sock, length)
        if body is None:
            raise RuntimeError("risposta troncata")

    response = body[1:]
    if response and response[0] == 0x83:
        raise RuntimeError(f"eccezione Modbus 0x{response[1]:02X} @ 0x{address:04X}")
    if len(response) < 2:
        raise RuntimeError(f"risposta troppo corta: {response.hex()}")

    byte_count = response[1]
    payload = response[2: 2 + byte_count]
    return [int.from_bytes(payload[i:i + 2], "big") for i in range(0, byte_count, 2)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("host", help="indirizzo IP della wallbox")
    ap.add_argument("--port", type=int, default=1502, help="porta Modbus TCP (default: 1502)")
    ap.add_argument("--slave-id", type=int, default=1, help="Modbus slave id (default: 1)")
    ap.add_argument("--timeout", type=float, default=5.0, help="timeout in secondi (default: 5)")
    args = ap.parse_args()

    print(f"Connessione a {args.host}:{args.port} (slave id {args.slave_id}) ...\n")

    try:
        regs = read_registers(args.host, args.port, args.slave_id, 0x1000, 22, args.timeout)
    except (OSError, RuntimeError) as err:
        print(f"[FALLITO] {err}\n")
        print("Cosa provare:")
        print("  * se hai usato 1502, riprova con --port 502 (e viceversa)")
        print("  * verifica che il PC sia sulla stessa rete/VLAN della wallbox")
        print("  * controlla che il Modbus TCP sia abilitato sul firmware della colonnina")
        return 1

    print("[OK] la wallbox risponde a Modbus TCP.\n")
    print(f"  Versione firmware   : {regs[1] >> 8}.{regs[1] & 0xFF}")
    print(f"  Stato               : {STATUS_MAP.get(regs[3], 'sconosciuto')} ({regs[3]})")
    print(f"  Cavo collegato (CC) : {'si' if regs[5] == 1 else 'no'}")
    print(f"  Temperatura presa   : {regs[6] * 0.1 - 50:.1f} C")
    print(f"  Temperatura ambiente: {regs[7] * 0.1 - 50:.1f} C")
    print(f"  Tensione L1/L2/L3   : {regs[8] * 0.1:.1f} / {regs[9] * 0.1:.1f} / {regs[10] * 0.1:.1f} V")
    print(f"  Corrente L1/L2/L3   : {regs[11] * 0.1:.1f} / {regs[12] * 0.1:.1f} / {regs[13] * 0.1:.1f} A")
    print(f"  Potenza attiva      : {regs[14] * 0.1:.2f} kW")
    print(f"  Blocco cavo         : {'bloccato' if regs[15] else 'sbloccato'}")
    print(f"  Codice allarme      : {regs[21]}")
    print("\nRegistri grezzi 0x1000-0x1015:")
    for i, value in enumerate(regs):
        print(f"  0x{0x1000 + i:04X} = {value:5d}  (0x{value:04X})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
