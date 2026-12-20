import asyncio
import json
import socket
import struct
import threading
import uuid
from typing import Any, Optional

PROTOCOL_VERSION = "HELI-TCP/1.0"
HEADER_STRUCT = struct.Struct("!I")
MAX_FRAME_BYTES = 16 * 1024 * 1024  # 16 MB


class ProtocolError(Exception):
    """Raised when a HELI-TCP/1.0 frame header or JSON payload is invalid."""


def make_request(
    action: str,
    payload: Optional[dict[str, Any]] = None,
    token: Optional[str] = None,
    req_id: Optional[str] = None,
) -> dict[str, Any]:
    """Build a standard Client -> Server TCP request envelope."""
    return {
        "type": "req",
        "id": req_id or str(uuid.uuid4()),
        "action": action,
        "token": token,
        "payload": payload if payload is not None else {},
    }


def make_response(
    req_id: str,
    ok: bool = True,
    status: int = 200,
    data: Optional[dict[str, Any]] = None,
    error: Optional[str] = None,
) -> dict[str, Any]:
    """Build a standard Server -> Client TCP response envelope."""
    return {
        "type": "res",
        "id": req_id,
        "ok": bool(ok),
        "status": int(status),
        "data": data if data is not None else {},
        "error": error,
    }


def make_event(event: str, data: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Build a standard Server -> Client unsolicited push event envelope."""
    return {
        "type": "event",
        "event": event,
        "data": data if data is not None else {},
    }


def encode_frame(payload: dict[str, Any]) -> bytes:
    """Serialize a dictionary envelope into a 4-byte length-prefixed UTF-8 JSON frame."""
    if not isinstance(payload, dict):
        raise ProtocolError("Frame payload must be a JSON object.")
    try:
        raw = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f"Cannot serialize frame payload: {exc}") from exc

    length = len(raw)
    if length == 0 or length > MAX_FRAME_BYTES:
        raise ProtocolError(f"Frame size {length} exceeds allowed limit ({MAX_FRAME_BYTES} bytes).")
    return HEADER_STRUCT.pack(length) + raw


def decode_payload(raw: bytes) -> dict[str, Any]:
    """Decode UTF-8 JSON bytes into a dictionary envelope."""
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError(f"Invalid UTF-8/JSON frame payload: {exc}") from exc
    if not isinstance(obj, dict):
        raise ProtocolError("Decoded TCP frame must be a JSON object.")
    return obj


def _validate_frame_length(length: int) -> None:
    if length == 0 or length > MAX_FRAME_BYTES:
        raise ProtocolError(f"Invalid frame length header: {length} (max {MAX_FRAME_BYTES}).")


async def read_frame_async(reader: asyncio.StreamReader) -> Optional[dict[str, Any]]:
    """Read one complete frame from an asyncio StreamReader, returning None on clean EOF."""
    try:
        header = await reader.readexactly(HEADER_STRUCT.size)
    except asyncio.IncompleteReadError as exc:
        if not exc.partial:
            return None
        raise ProtocolError("Truncated frame length header before EOF.") from exc

    (length,) = HEADER_STRUCT.unpack(header)
    _validate_frame_length(length)

    try:
        raw = await reader.readexactly(length)
    except asyncio.IncompleteReadError as exc:
        raise ProtocolError("Truncated frame payload before EOF.") from exc

    return decode_payload(raw)


async def write_frame_async(writer: asyncio.StreamWriter, payload: dict[str, Any]) -> None:
    """Write one complete frame to an asyncio StreamWriter and drain."""
    frame = encode_frame(payload)
    writer.write(frame)
    await writer.drain()


def _recv_exact_sync(sock: socket.socket, n: int, allow_clean_eof: bool = False) -> Optional[bytes]:
    chunks: list[bytes] = []
    received = 0
    while received < n:
        chunk = sock.recv(n - received)
        if not chunk:
            if allow_clean_eof and received == 0:
                return None
            raise ProtocolError("Unexpected socket EOF while reading frame.")
        chunks.append(chunk)
        received += len(chunk)
    return b"".join(chunks)


def recv_frame_sync(sock: socket.socket) -> Optional[dict[str, Any]]:
    """Read one complete frame from a blocking TCP socket, returning None on clean EOF."""
    header = _recv_exact_sync(sock, HEADER_STRUCT.size, allow_clean_eof=True)
    if header is None:
        return None
    (length,) = HEADER_STRUCT.unpack(header)
    _validate_frame_length(length)
    raw = _recv_exact_sync(sock, length, allow_clean_eof=False)
    assert raw is not None
    return decode_payload(raw)


def send_frame_sync(
    sock: socket.socket,
    payload: dict[str, Any],
    lock: Optional[threading.Lock] = None,
) -> None:
    """Write one complete frame to a blocking TCP socket safely."""
    frame = encode_frame(payload)
    if lock is not None:
        with lock:
            sock.sendall(frame)
    else:
        sock.sendall(frame)
