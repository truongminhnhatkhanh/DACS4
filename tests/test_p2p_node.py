import queue
import socket
import time

from desktop.p2p_node import HeliPeerNode, detect_local_lan_ip
from server.tcp.protocol import recv_frame_sync, send_frame_sync


def test_p2p_node_mutual_hmac_and_direct_chat_exchange():
    q_a, q_b = queue.Queue(), queue.Queue()
    left_b = queue.Queue()

    node_a = HeliPeerNode(on_message=lambda r, m: q_a.put((r, m)), bind_host="127.0.0.1", bind_port=0)
    node_b = HeliPeerNode(
        on_message=lambda r, m: q_b.put((r, m)),
        on_peer_left=lambda r, reason: left_b.put((r, reason)),
        bind_host="127.0.0.1",
        bind_port=0,
    )
    try:
        port_a = node_a.start()
        port_b = node_b.start()
        assert port_a > 0 and port_b > 0

        room_id = "room_test_123"
        secret = "deadbeef" * 8
        node_b.prepare_host_session(room_id, secret, timeout=3.5)

        ok, info = node_a.connect_to_peer(room_id, secret, [{"host": "127.0.0.1", "port": port_b}], total_timeout=2.5)
        assert ok is True, info
        assert node_a.is_connected(room_id) and node_b.is_connected(room_id)

        node_a.send_chat_message(room_id, "Chào bạn qua P2P trực tiếp", "Bạn A", "u_a")
        rid_b, msg_b = q_b.get(timeout=3.0)
        assert rid_b == room_id and msg_b["text"] == "Chào bạn qua P2P trực tiếp"

        node_b.send_chat_message(room_id, "Mình nghe rõ lắm!", "Bạn B", "u_b")
        rid_a, msg_a = q_a.get(timeout=3.0)
        assert rid_a == room_id and msg_a["text"] == "Mình nghe rõ lắm!"

        node_a.send_leave(room_id, "Tạm biệt")
        r_left, reason = left_b.get(timeout=3.0)
        assert r_left == room_id and "Tạm biệt" in reason
    finally:
        node_a.stop()
        node_b.stop()


def test_p2p_node_rejects_bad_hmac_and_reused_nonce():
    msgs_b = []
    node_b = HeliPeerNode(on_message=lambda r, m: msgs_b.append((r, m)), bind_host="127.0.0.1", bind_port=0)
    try:
        port_b = node_b.start()
        node_b.prepare_host_session("room_sec", "real_secret", timeout=3.5)

        with socket.create_connection(("127.0.0.1", port_b), timeout=2.0) as rogue:
            ch = recv_frame_sync(rogue)
            assert ch["type"] == "p2p.challenge"
            send_frame_sync(rogue, {"type": "p2p.auth", "roomId": "room_sec", "nonce": ch["nonce"], "sig": "0" * 64})
            assert recv_frame_sync(rogue) is None  # Host closed unauthorized socket immediately

        # Replay of same expired session / unknown room fails cleanly
        with socket.create_connection(("127.0.0.1", port_b), timeout=2.0) as rogue2:
            send_frame_sync(rogue2, {"type": "p2p.message", "roomId": "room_sec", "text": "spoof"})
            time.sleep(0.1)
        assert msgs_b == []
    finally:
        node_b.stop()


def test_p2p_node_status_callbacks_typing_and_close_room():
    status_a = queue.Queue()
    status_b = queue.Queue()
    typing_b = queue.Queue()

    node_a = HeliPeerNode(
        on_status_change=lambda r, st, detail: status_a.put((r, st, detail)),
        bind_host="127.0.0.1",
        bind_port=0,
    )
    node_b = HeliPeerNode(
        on_typing=lambda r, is_t, sender: typing_b.put((r, is_t, sender)),
        on_status_change=lambda r, st, detail: status_b.put((r, st, detail)),
        bind_host="127.0.0.1",
        bind_port=0,
    )
    try:
        port_b = node_b.start()
        assert node_b.listen_port == port_b
        room_id = "room_status_1"
        secret = "s3cr3t_key"
        node_b.prepare_host_session(room_id, secret, timeout=3.5)

        ok, ep = node_a.connect_to_peer(room_id, secret, [{"host": "127.0.0.1", "port": port_b}], total_timeout=2.5)
        assert ok is True
        assert ep == f"127.0.0.1:{port_b}"
        assert node_a.get_remote_endpoint() == f"127.0.0.1:{port_b}"

        ra, sta, da = status_a.get(timeout=2.0)
        assert (ra, sta, da) == (room_id, "CONNECTED", f"127.0.0.1:{port_b}")

        rb, stb, db = status_b.get(timeout=2.0)
        assert rb == room_id and stb == "CONNECTED" and db.startswith("127.0.0.1:")
        assert node_b.get_remote_endpoint() == db

        node_a.send_typing(room_id, True, "Bạn A")
        rt, is_t, sender = typing_b.get(timeout=2.0)
        assert (rt, is_t, sender) == (room_id, True, "Bạn A")

        node_a.close_room(room_id, notify_peer=False)
        assert not node_a.is_connected(room_id)
        assert node_a.get_remote_endpoint() is None

        ra2, sta2, _ = status_a.get(timeout=2.0)
        rb2, stb2, _ = status_b.get(timeout=2.0)
        assert (ra2, sta2) == (room_id, "CLOSED")
        assert (rb2, stb2) == (room_id, "CLOSED")
    finally:
        node_a.stop()
        node_b.stop()


def test_p2p_node_pending_session_expiry_and_endpoint_fallback():
    node_host = HeliPeerNode(bind_host="127.0.0.1", bind_port=0)
    node_cli = HeliPeerNode(bind_host="127.0.0.1", bind_port=0)
    try:
        port_host = node_host.start()
        node_cli.start()

        # Expired pending session must be rejected
        node_host.prepare_host_session("room_exp", "sec_exp", timeout=0.1)
        time.sleep(0.2)
        ok, err = node_cli.connect_to_peer("room_exp", "sec_exp", [{"host": "127.0.0.1", "port": port_host}], total_timeout=1.5)
        assert ok is False
        assert err

        # Unused closed port fails fast, then falls back to second valid candidate
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tmp:
            tmp.bind(("127.0.0.1", 0))
            dead_port = tmp.getsockname()[1]

        node_host.prepare_host_session("room_fb", "sec_fb", timeout=3.5)
        ok2, ep2 = node_cli.connect_to_peer(
            "room_fb",
            "sec_fb",
            [
                {"host": "", "port": 0},
                {"host": "127.0.0.1", "port": dead_port},
                {"host": "127.0.0.1", "port": dead_port},  # duplicate skipped
                {"host": "127.0.0.1", "port": port_host},
            ],
            total_timeout=2.5,
        )
        assert ok2 is True, ep2
        assert ep2 == f"127.0.0.1:{port_host}"
    finally:
        node_cli.stop()
        node_host.stop()


def test_detect_local_lan_ip_returns_str_or_none():
    ip = detect_local_lan_ip()
    assert ip is None or (isinstance(ip, str) and not ip.startswith("127.") and ip != "0.0.0.0")


def test_p2p_node_outbound_callback_ordering_connected_before_message_and_closed():
    import hashlib
    import hmac
    import threading

    events: list[tuple] = []
    events_lock = threading.Lock()
    done_ev = threading.Event()

    def record(*item):
        with events_lock:
            events.append(item)
            if item[0] == "status" and item[2] == "CLOSED":
                done_ev.set()

    room_id = "room_order_1"
    secret = "order_secret_123"

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    srv_port = srv.getsockname()[1]

    def fake_host():
        conn, _ = srv.accept()
        try:
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            send_frame_sync(conn, {"type": "p2p.challenge", "nonce": "abc123"})
            auth = recv_frame_sync(conn)
            expected = hmac.new(
                secret.encode("utf-8"),
                f"{room_id}:abc123".encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            assert auth["sig"] == expected
            # Immediately send p2p.ready, p2p.message, p2p.leave and close socket
            send_frame_sync(conn, {"type": "p2p.ready", "roomId": room_id})
            send_frame_sync(
                conn,
                {
                    "type": "p2p.message",
                    "id": "m1",
                    "roomId": room_id,
                    "senderId": "u_host",
                    "sender": "Host",
                    "text": "Instant hello",
                    "timestamp": 123456,
                },
            )
            send_frame_sync(conn, {"type": "p2p.leave", "roomId": room_id, "reason": "Instant bye"})
        finally:
            conn.close()

    t_host = threading.Thread(target=fake_host, daemon=True)
    t_host.start()

    def on_status(r, st, d):
        if st == "CONNECTED":
            time.sleep(0.02)
        record("status", r, st, d)

    node_a = HeliPeerNode(
        on_message=lambda r, m: record("message", r, m["text"]),
        on_peer_left=lambda r, reason: record("peer_left", r, reason),
        on_status_change=on_status,
        bind_host="127.0.0.1",
        bind_port=0,
    )
    try:
        ok, ep = node_a.connect_to_peer(room_id, secret, [{"host": "127.0.0.1", "port": srv_port}], total_timeout=2.5)
        assert ok is True, ep
        assert done_ev.wait(timeout=3.0)
        with events_lock:
            snapshot = list(events)

        assert snapshot[0][:3] == ("status", room_id, "CONNECTED"), snapshot
        assert ("message", room_id, "Instant hello") in snapshot
        assert ("peer_left", room_id, "Instant bye") in snapshot
        assert snapshot[-1][:3] == ("status", room_id, "CLOSED"), snapshot
        msg_idx = snapshot.index(("message", room_id, "Instant hello"))
        left_idx = snapshot.index(("peer_left", room_id, "Instant bye"))
        assert 0 < msg_idx < left_idx < len(snapshot) - 1
    finally:
        node_a.stop()
        srv.close()
        t_host.join(timeout=2.0)


def test_p2p_node_reactivating_same_room_suppresses_spurious_peer_left():
    left_a = queue.Queue()
    status_a = queue.Queue()
    q_a = queue.Queue()
    q_b2 = queue.Queue()

    node_a = HeliPeerNode(
        on_message=lambda r, m: q_a.put((r, m)),
        on_peer_left=lambda r, reason: left_a.put((r, reason)),
        on_status_change=lambda r, st, d: status_a.put((r, st, d)),
        bind_host="127.0.0.1",
        bind_port=0,
    )
    node_b1 = HeliPeerNode(bind_host="127.0.0.1", bind_port=0)
    node_b2 = HeliPeerNode(on_message=lambda r, m: q_b2.put((r, m)), bind_host="127.0.0.1", bind_port=0)

    try:
        port_b1 = node_b1.start()
        port_b2 = node_b2.start()
        room_id = "room_rebind"
        sec1 = "secret_one"
        sec2 = "secret_two"

        node_b1.prepare_host_session(room_id, sec1, timeout=3.5)
        ok1, _ = node_a.connect_to_peer(room_id, sec1, [{"host": "127.0.0.1", "port": port_b1}], total_timeout=2.5)
        assert ok1 is True
        assert status_a.get(timeout=2.0)[:2] == (room_id, "CONNECTED")

        # Re-activate same room_id against node_b2
        node_b2.prepare_host_session(room_id, sec2, timeout=3.5)
        ok2, _ = node_a.connect_to_peer(room_id, sec2, [{"host": "127.0.0.1", "port": port_b2}], total_timeout=2.5)
        assert ok2 is True
        assert status_a.get(timeout=2.0)[:2] == (room_id, "CLOSED")
        assert status_a.get(timeout=2.0)[:2] == (room_id, "CONNECTED")

        # Give superseded reader thread time to exit
        time.sleep(0.15)
        assert left_a.empty()
        assert node_a.is_connected(room_id)

        # Chat still works on replacement connection and real leave still fires once
        node_a.send_chat_message(room_id, "After rebind", "A", "u_a")
        rid_b2, msg_b2 = q_b2.get(timeout=2.0)
        assert rid_b2 == room_id and msg_b2["text"] == "After rebind"

        node_b2.send_leave(room_id, "Real departure")
        assert left_a.get(timeout=2.0) == (room_id, "Real departure")
    finally:
        node_a.stop()
        node_b1.stop()
        node_b2.stop()
