import asyncio
import socket
import struct
import threading
import pytest

from server.config import env
from server.tcp.protocol import (
    MAX_FRAME_BYTES,
    ProtocolError,
    encode_frame,
    make_event,
    make_request,
    make_response,
    read_frame_async,
    recv_frame_sync,
    send_frame_sync,
    write_frame_async,
)


def test_env_exposes_tcp_host_and_port():
    assert isinstance(env.TCP_HOST, str)
    assert env.TCP_HOST
    assert isinstance(env.TCP_PORT, int)
    assert env.TCP_PORT == 9000 or env.TCP_PORT > 0


def test_envelope_builders():
    req = make_request("posts.list", {"page": 1}, token="tok", req_id="r1")
    assert req == {
        "type": "req",
        "id": "r1",
        "action": "posts.list",
        "token": "tok",
        "payload": {"page": 1},
    }

    res = make_response("r1", ok=False, status=403, error="Bị khóa")
    assert res == {
        "type": "res",
        "id": "r1",
        "ok": False,
        "status": 403,
        "data": {},
        "error": "Bị khóa",
    }

    evt = make_event("server.notice", {"title": "Thông báo"})
    assert evt == {
        "type": "event",
        "event": "server.notice",
        "data": {"title": "Thông báo"},
    }


def test_encode_frame_rejects_oversized_payload():
    big = {"data": "x" * (MAX_FRAME_BYTES + 10)}
    with pytest.raises(ProtocolError):
        encode_frame(big)


def test_async_fragmented_reads_and_coalesced_frames():
    async def run():
        received = []

        async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
            while True:
                msg = await read_frame_async(reader)
                if msg is None:
                    break
                received.append(msg)
                await write_frame_async(writer, make_response(msg["id"], data={"echo": msg["payload"]}))
            writer.close()
            await writer.wait_closed()

        server = await asyncio.start_server(handle, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]

        async with server:
            r, w = await asyncio.open_connection("127.0.0.1", port)
            f1 = encode_frame(make_request("system.ping", {"n": 1}, req_id="id1"))
            f2 = encode_frame(make_request("system.ping", {"n": 2}, req_id="id2"))
            combined = f1 + f2
            # Send 3 bytes at a time to force fragmentation and coalescing together
            for i in range(0, len(combined), 3):
                w.write(combined[i : i + 3])
                await w.drain()
                await asyncio.sleep(0.001)

            res1 = await read_frame_async(r)
            res2 = await read_frame_async(r)
            w.close()
            await w.wait_closed()
            return received, res1, res2

    received, res1, res2 = asyncio.run(run())
    assert [m["id"] for m in received] == ["id1", "id2"]
    assert res1["id"] == "id1" and res1["data"]["echo"] == {"n": 1}
    assert res2["id"] == "id2" and res2["data"]["echo"] == {"n": 2}


def test_sync_socket_roundtrip_and_oversized_header_error():
    s_srv, s_cli = socket.socketpair()
    try:
        lock = threading.Lock()
        msg1 = make_request("auth.login", {"username": "Ánh Trăng 💙"}, req_id="u1")
        msg2 = make_event("chat.message_received", {"text": "Xin chào"})
        send_frame_sync(s_cli, msg1, lock=lock)
        send_frame_sync(s_cli, msg2, lock=lock)

        assert recv_frame_sync(s_srv) == msg1
        assert recv_frame_sync(s_srv) == msg2

        # Send bogus oversized header
        s_cli.sendall(struct.pack("!I", MAX_FRAME_BYTES + 1))
        with pytest.raises(ProtocolError):
            recv_frame_sync(s_srv)

        # Clean EOF returns None
        s_cli.close()
        assert recv_frame_sync(s_srv) is None
    finally:
        s_srv.close()
        try:
            s_cli.close()
        except Exception:
            pass
