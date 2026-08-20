"""Minimal Modbus TCP client for the FoxESS EV Charger.

Uses plain sockets (no pymodbus dependency). One short-lived TCP connection is
opened per request: the charger closes idle connections quickly and only
accepts a very small number of concurrent sockets.
"""
from __future__ import annotations

import logging
import socket
import threading

_LOGGER = logging.getLogger(__name__)

# -- Modbus function codes ---------------------------------------------------
FC_READ_HOLDING   = 0x03   # read R/W and read-only registers
FC_WRITE_SINGLE   = 0x06   # write to write-only registers (0x4000-0x4003)
FC_WRITE_MULTIPLE = 0x10   # write to R/W registers        (0x3000-0x300B)

# -- Write-only register addresses (must use FC 0x06) ------------------------
WRITE_ONLY_REGISTERS = {0x4000, 0x4001, 0x4002, 0x4003}

MBAP_HEADER_LEN = 6        # transaction id (2) + protocol id (2) + length (2)


class FoxESSModbusClient:
    """Blocking Modbus TCP client. Call from an executor thread only."""

    def __init__(self, host: str, port: int, slave_id: int, timeout: float = 5.0) -> None:
        self._host     = host
        self._port     = port
        self._slave_id = slave_id
        self._timeout  = timeout
        self._tid      = 0
        # The charger accepts a single Modbus session at a time, so serialise
        # requests: a write must never interleave with a coordinator poll.
        self._lock     = threading.Lock()

    # -- Internal helpers ----------------------------------------------------

    def _next_tid(self) -> int:
        self._tid = (self._tid + 1) % 0xFFFF
        return self._tid

    @staticmethod
    def _recv_exact(sock: socket.socket, count: int) -> bytes | None:
        """Read exactly `count` bytes, or return None if the peer hangs up."""
        buf = bytearray()
        while len(buf) < count:
            chunk = sock.recv(count - len(buf))
            if not chunk:
                return None
            buf.extend(chunk)
        return bytes(buf)

    def _build_adu(self, pdu: bytes) -> tuple[int, bytes]:
        """Build a full Modbus TCP ADU (MBAP header + PDU)."""
        tid    = self._next_tid()
        length = 1 + len(pdu)          # unit id (1) + PDU
        adu = (
            tid.to_bytes(2, "big")             +   # transaction id
            (0).to_bytes(2, "big")             +   # protocol id
            length.to_bytes(2, "big")          +   # length
            self._slave_id.to_bytes(1, "big")  +   # unit id
            pdu
        )
        return tid, adu

    def _transact(self, pdu: bytes) -> bytes | None:
        """Send a PDU and return the response PDU (function code first)."""
        tid, adu = self._build_adu(pdu)
        try:
            with self._lock, socket.create_connection(
                (self._host, self._port), timeout=self._timeout
            ) as sock:
                sock.settimeout(self._timeout)
                sock.sendall(adu)

                header = self._recv_exact(sock, MBAP_HEADER_LEN)
                if header is None:
                    _LOGGER.error(
                        "Modbus %s:%s - connection closed while reading header",
                        self._host, self._port,
                    )
                    return None

                resp_tid = int.from_bytes(header[0:2], "big")
                length   = int.from_bytes(header[4:6], "big")
                if not 1 <= length <= 260:
                    _LOGGER.error(
                        "Modbus %s:%s - invalid frame length %d",
                        self._host, self._port, length,
                    )
                    return None

                body = self._recv_exact(sock, length)
                if body is None:
                    _LOGGER.error(
                        "Modbus %s:%s - truncated response body",
                        self._host, self._port,
                    )
                    return None

                if resp_tid != tid:
                    _LOGGER.warning(
                        "Modbus %s:%s - transaction id mismatch (sent %d, got %d)",
                        self._host, self._port, tid, resp_tid,
                    )

                return body[1:]        # strip unit id -> PDU
        except OSError as ex:
            _LOGGER.error(
                "Modbus TCP %s:%s - connection error: %s", self._host, self._port, ex
            )
            return None

    @staticmethod
    def _is_exception(pdu: bytes, function_code: int) -> bool:
        return len(pdu) >= 2 and pdu[0] == (function_code | 0x80)

    # -- Public API ----------------------------------------------------------

    def read_registers(self, address: int, count: int) -> list[int] | None:
        """Read `count` holding registers starting at `address` (FC 0x03)."""
        pdu = (
            FC_READ_HOLDING.to_bytes(1, "big") +
            address.to_bytes(2, "big")         +
            count.to_bytes(2, "big")
        )
        response = self._transact(pdu)
        if response is None:
            return None

        if self._is_exception(response, FC_READ_HOLDING):
            _LOGGER.error("Modbus FC03 exception 0x%02X @ 0x%04X", response[1], address)
            return None

        if len(response) < 2:
            _LOGGER.warning("FC03: response too short (%d bytes)", len(response))
            return None

        byte_count = response[1]
        payload    = response[2: 2 + byte_count]
        if len(payload) < byte_count:
            _LOGGER.warning(
                "FC03: incomplete payload (%d of %d bytes)", len(payload), byte_count
            )
            return None

        registers = [
            int.from_bytes(payload[i:i + 2], "big") for i in range(0, byte_count, 2)
        ]
        _LOGGER.debug("FC03 read 0x%04X count=%d -> %s", address, count, registers)
        return registers

    def read_uint32(self, address: int) -> int | None:
        """Read a UINT32 value spread over two consecutive registers."""
        regs = self.read_registers(address, 2)
        if regs and len(regs) >= 2:
            return (regs[0] << 16) | regs[1]
        return None

    def write_holding_register(self, address: int, value: int) -> bool:
        """Write a single register, picking the function code the charger expects.

        R/W registers (0x3000-0x300B)        -> FC 0x10 (write multiple)
        Write-only registers (0x4000-0x4003) -> FC 0x06 (write single)
        """
        value &= 0xFFFF
        if address in WRITE_ONLY_REGISTERS:
            return self._write_single(address, value)
        return self._write_multiple(address, value)

    def test_connection(self) -> bool:
        """Return True if the charger answers a probe read of its status block."""
        return self.read_registers(0x1000, 4) is not None

    # -- Private write helpers -----------------------------------------------

    def _write_single(self, address: int, value: int) -> bool:
        """FC 0x06 - write single register (write-only range 0x4000-0x4003)."""
        pdu = (
            FC_WRITE_SINGLE.to_bytes(1, "big") +
            address.to_bytes(2, "big")         +
            value.to_bytes(2, "big")
        )
        response = self._transact(pdu)
        if response is None:
            return False

        if self._is_exception(response, FC_WRITE_SINGLE):
            _LOGGER.error(
                "FC06 exception 0x%02X @ 0x%04X value=%d", response[1], address, value
            )
            return False

        if len(response) < 5:
            _LOGGER.warning(
                "FC06 write 0x%04X = %d: unexpected response (%d bytes): %s",
                address, value, len(response), response.hex(),
            )
            return False

        _LOGGER.debug("FC06 write 0x%04X = %d OK", address, value)
        return True

    def _write_multiple(self, address: int, value: int) -> bool:
        """FC 0x10 - write multiple registers (R/W range 0x3000-0x300B)."""
        pdu = (
            FC_WRITE_MULTIPLE.to_bytes(1, "big") +
            address.to_bytes(2, "big")           +
            (1).to_bytes(2, "big")               +   # quantity = 1 register
            (2).to_bytes(1, "big")               +   # byte count = 2
            value.to_bytes(2, "big")
        )
        response = self._transact(pdu)
        if response is None:
            return False

        if self._is_exception(response, FC_WRITE_MULTIPLE):
            _LOGGER.error(
                "FC10 exception 0x%02X @ 0x%04X value=%d", response[1], address, value
            )
            return False

        if len(response) < 5:
            _LOGGER.warning(
                "FC10 write 0x%04X = %d: unexpected response (%d bytes): %s",
                address, value, len(response), response.hex(),
            )
            return False

        _LOGGER.debug("FC10 write 0x%04X = %d OK", address, value)
        return True

    def disconnect(self) -> None:
        """No persistent socket is kept - nothing to close."""
