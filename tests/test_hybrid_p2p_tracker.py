import asyncio
import copy
import json
import queue
import socket
import threading
import time
import pytest

from server.config import db
from server.models.adminInspectorModel import get_recent_server_events
from server.models.postInteractionModel import get_post_reports
from server.models.postModel import get_post_by_id
from server.services import aiModerationService, geminiClient
from server.tcp.protocol import make_request, recv_frame_sync, send_frame_sync
from server.tcp.server_state import ServerRuntimeState
from server.tcp.tcp_server import HeliTcpServer


class _PeerClient:
    """Real TCP socket peer collecting responses and unsolicited push events."""

    def __init__(self, host: str, port: int):
        self.sock = socket.create_connection((host, port), timeout=5.0)
        self.sock.settimeout(None)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.send_lock = threading.Lock()
        self.pending: dict[str, queue.Queue] = {}
        self.events: queue.Queue = queue.Queue()
        self.closed = False
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def _reader_loop(self) -> None:
        try:
            while not self.closed:
                frame = recv_frame_sync(self.sock)
                if frame is None:
                    break
                if frame.get("type") == "res":
                    q = self.pending.get(frame.get("id"))
                    if q:
                        q.put(frame)
                elif frame.get("type") == "event":
                    self.events.put(frame)
        except Exception:
            pass
        finally:
            self.closed = True

    def request(self, action: str, payload=None, token=None, timeout: float = 10.0) -> dict:
        req = make_request(action, payload or {}, token=token)
        q: queue.Queue = queue.Queue(maxsize=1)
        self.pending[req["id"]] = q
        try:
            send_frame_sync(self.sock, req, lock=self.send_lock)
            return q.get(timeout=timeout)
        finally:
            self.pending.pop(req["id"], None)

    def wait_event(self, event_name: str, timeout: float = 3.0, predicate=None) -> dict:
        deadline = time.time() + timeout
        buffered = []
        try:
            while True:
                remaining = deadline - time.time()
                if remaining <= 0:
                    raise AssertionError(f"Timed out waiting for event '{event_name}'")
                try:
                    evt = self.events.get(timeout=min(0.25, remaining))
                except queue.Empty:
                    continue
                if evt.get("event") == event_name and (predicate is None or predicate(evt)):
                    return evt
                buffered.append(evt)
        finally:
            for item in buffered:
                self.events.put(item)

    def drain_events(self, wait_s: float = 0.25) -> list[dict]:
        time.sleep(wait_s)
        out = []
        while True:
            try:
                out.append(self.events.get_nowait())
            except queue.Empty:
                break
        return out

    def close(self) -> None:
        self.closed = True
        try:
            self.sock.close()
        except Exception:
            pass


def _start_server_thread(store_file, monkeypatch):
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)

    server = HeliTcpServer()
    started = threading.Event()
    holder: dict[str, object] = {}

    def _runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        holder["loop"] = loop

        async def _boot():
            await server.start("127.0.0.1", 0)
            holder["port"] = server.bound_port

        try:
            loop.run_until_complete(_boot())
        except Exception as exc:
            holder["error"] = exc
            started.set()
            loop.close()
            return

        started.set()
        try:
            loop.run_forever()
        finally:
            loop.close()

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    assert started.wait(timeout=10.0), "Timed out waiting for HeliTcpServer thread to start"
    if "error" in holder:
        raise RuntimeError(f"HeliTcpServer failed to boot: {holder['error']}") from holder["error"]

    loop = holder["loop"]
    assert isinstance(loop, asyncio.AbstractEventLoop)

    def run_coro(coro):
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=10.0)

    def shutdown():
        try:
            run_coro(server.stop())
        except Exception:
            pass
        if not loop.is_closed():
            loop.call_soon_threadsafe(loop.stop)
        thread.join(timeout=5.0)

    return server, int(holder["port"]), run_coro, shutdown


@pytest.fixture
def tracker_env(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(copy.deepcopy(db.INITIAL_LOCAL_STORE))

    server, port, run_coro, shutdown = _start_server_thread(store_file, monkeypatch)
    yield server, port, store_file, run_coro, monkeypatch
    shutdown()


def _register_peer(port: int, username: str, anon_name: str, p2p_port: int = 0, local_ip: str = None):
    peer = _PeerClient("127.0.0.1", port)
    hello_payload = {"machineName": f"PC-{username}"}
    if p2p_port:
        hello_payload["p2pListenPort"] = p2p_port
    if local_ip:
        hello_payload["p2pLocalIp"] = local_ip
    assert peer.request("system.hello", hello_payload)["ok"] is True
    reg = peer.request(
        "auth.register",
        {"username": username, "password": "password123", "anonymousName": anon_name},
    )
    assert reg["ok"] is True
    return peer, reg["data"]["token"], reg["data"]["userId"]


def test_server_state_p2p_fields_and_secret_redaction():
    state = ServerRuntimeState()
    c1 = state.register_connection("c1", "127.0.0.1", 50001, writer=object())
    c2 = state.register_connection("c2", "192.168.1.55", 50002, writer=object())
    state.bind_user("c1", {"userId": "u1", "anonymousName": "Peer Một"})
    state.bind_user("c2", {"userId": "u2", "anonymousName": "Peer Hai"})

    assert c1.p2p_port == 0
    assert c1.p2p_mode == "IDLE"
    c1_dict = c1.to_dict()
    assert c1_dict["p2pPort"] == 0
    assert c1_dict["p2pLocalIp"] is None
    assert c1_dict["p2pMode"] == "IDLE"

    state.set_p2p_endpoint("c1", 55101, local_ip="10.0.0.5")
    state.set_p2p_endpoint("c2", 55102, local_ip="192.168.1.55")
    eps_c2 = state.build_peer_endpoints("c2")
    assert eps_c2 == [{"host": "192.168.1.55", "port": 55102}]
    eps_c1 = state.build_peer_endpoints("c1")
    assert eps_c1 == [{"host": "127.0.0.1", "port": 55101}, {"host": "10.0.0.5", "port": 55101}]

    room = state.create_room(["c1", "c2"], topic="Tâm sự")
    assert room.transport_mode == "NEGOTIATING"
    assert len(room.p2p_secret) == 64
    assert c1.p2p_mode == "NEGOTIATING"
    assert c2.p2p_mode == "NEGOTIATING"

    snap = room.to_snapshot(include_messages=True)
    assert "p2p_secret" not in snap
    assert "p2pSecret" not in snap
    assert snap["transportMode"] == "NEGOTIATING"

    state.append_room_message(room.room_id, "u1", "Peer Một", "temp msg")
    state.set_room_transport_mode(room.room_id, "DIRECT")
    assert room.transport_mode == "DIRECT"
    assert room.messages == []
    assert c1.p2p_mode == "DIRECT"

    closed_meta = state.close_tracker_metadata(room.room_id)
    assert closed_meta is not None
    assert room.room_id not in state.active_rooms
    assert "notifyConnIds" not in closed_meta
    assert c1.current_room_id is None and c2.current_room_id is None
    assert c1.p2p_mode == "IDLE" and c2.p2p_mode == "IDLE"


def test_seekers_list_no_raw_ip_and_match_found_delivers_p2p_bundle(tracker_env):
    server, port, _store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, uid_a = _register_peer(port, "seeker_a", "Sóc Nâu", p2p_port=56001, local_ip="192.168.10.2")
    peer_b, tok_b, uid_b = _register_peer(port, "seeker_b", "Gấu Trúc", p2p_port=0)
    peer_c, tok_c, _uid_c = _register_peer(port, "observer_c", "Quan Sát")
    try:
        # Standalone endpoint update works too
        ep_res = peer_b.request("chat.p2p.endpoint", {"p2pListenPort": 56002, "p2pLocalIp": "192.168.10.3"}, token=tok_b)
        assert ep_res["ok"] is True
        assert ep_res["data"]["p2pReady"] is True

        reg_s = peer_a.request(
            "chat.seeker.register",
            {"moodTag": "Chia sẻ", "note": "Sẵn sàng lắng nghe"},
            token=tok_a,
        )
        assert reg_s["ok"] is True

        listed = peer_b.request("chat.seekers.list", {}, token=tok_b)
        assert listed["ok"] is True
        seeker_a_entry = next(s for s in listed["data"]["seekers"] if s.get("userId") == uid_a)
        assert seeker_a_entry["p2pReady"] is True
        for forbidden_key in ("ip", "port", "p2pPort", "p2pLocalIp", "peerEndpoints"):
            assert forbidden_key not in seeker_a_entry

        # Request & respond delivers p2pSecret and peerEndpoints strictly to matched pair
        req_res = peer_b.request("chat.request.send", {"targetId": seeker_a_entry["connId"]}, token=tok_b)
        assert req_res["ok"] is True
        inc = peer_a.wait_event("chat.incoming_request")
        assert "peerEndpoints" not in inc["data"]
        assert "p2pSecret" not in inc["data"]

        resp_res = peer_a.request(
            "chat.request.respond",
            {"requesterConnId": inc["data"]["requesterConnId"], "accept": True},
            token=tok_a,
        )
        assert resp_res["ok"] is True

        m_a = peer_a.wait_event("chat.match_found")
        m_b = peer_b.wait_event("chat.match_found")
        assert m_a["data"]["p2pSecret"] == m_b["data"]["p2pSecret"]
        assert len(m_a["data"]["p2pSecret"]) == 64
        assert {m_a["data"]["p2pRole"], m_b["data"]["p2pRole"]} == {"host", "initiator"}
        assert m_a["data"]["peerUserId"] == uid_b
        assert m_b["data"]["peerUserId"] == uid_a
        assert m_a["data"]["p2pFallbackImmediate"] is False
        assert m_b["data"]["p2pFallbackImmediate"] is False
        assert any(ep["port"] == 56002 for ep in m_a["data"]["peerEndpoints"])
        assert any(ep["port"] == 56001 for ep in m_b["data"]["peerEndpoints"])

        # Observer C received no match or endpoints
        obs_events = peer_c.drain_events(0.15)
        assert not any(e["event"] == "chat.match_found" for e in obs_events)

        # Leave room and verify one-sided p2pReady in queue assigns valid p2p_port > 0 as host
        assert peer_a.request("chat.room.leave", {}, token=tok_a)["ok"] is True
        peer_b.wait_event("chat.peer_disconnected")

        peer_d, tok_d, _uid_d = _register_peer(port, "headless_d", "Không P2P Port", p2p_port=0)
        try:
            assert peer_d.request("chat.queue.join", {"topic": "Tâm sự"}, token=tok_d)["ok"] is True
            assert peer_a.request("chat.queue.join", {"topic": "Tâm sự"}, token=tok_a)["ok"] is True
            m_d2 = peer_d.wait_event("chat.match_found")
            m_a2 = peer_a.wait_event("chat.match_found")
            assert m_a2["data"]["p2pRole"] == "host"
            assert m_d2["data"]["p2pRole"] == "initiator"
            assert m_d2["data"]["p2pFallbackImmediate"] is False
            assert any(ep["port"] == 56001 for ep in m_d2["data"]["peerEndpoints"])
        finally:
            peer_d.close()
    finally:
        peer_a.close()
        peer_b.close()
        peer_c.close()


def test_direct_room_suppresses_tracker_drop_and_resyncs(tracker_env):
    server, port, store_file, run_coro, monkeypatch = tracker_env
    peer_a, tok_a, uid_a = _register_peer(port, "dir_a", "Bạn A", p2p_port=57001, local_ip="127.0.0.1")
    peer_b, tok_b, uid_b = _register_peer(port, "dir_b", "Bạn B", p2p_port=57002, local_ip="127.0.0.1")
    try:
        assert peer_a.request("chat.queue.join", {"topic": "Direct"}, token=tok_a)["ok"] is True
        assert peer_b.request("chat.queue.join", {"topic": "Direct"}, token=tok_b)["ok"] is True
        m_a = peer_a.wait_event("chat.match_found")
        m_b = peer_b.wait_event("chat.match_found")
        room_id = m_a["data"]["roomId"]
        assert room_id == m_b["data"]["roomId"]

        st_res = peer_a.request("chat.p2p.status", {"roomId": room_id, "mode": "DIRECT"}, token=tok_a)
        assert st_res["ok"] is True
        assert server.state.active_rooms[room_id].transport_mode == "DIRECT"
        assert server.state.active_rooms[room_id].messages == []

        # Relay send is blocked while room is DIRECT
        blocked_relay = peer_a.request("chat.relay.send", {"roomId": room_id, "text": "Should fail"}, token=tok_a)
        assert blocked_relay["ok"] is False

        # Drop Peer A's Tracker socket -> Peer B must NOT get chat.peer_disconnected
        peer_a.close()
        b_events = peer_b.drain_events(0.3)
        assert not any(e["event"] == "chat.peer_disconnected" for e in b_events)
        assert room_id in server.state.active_rooms

        # Stopping Tracker sends server.shutting_down, NEVER server.force_disconnect or chat.peer_disconnected
        run_coro(server.stop())
        shut_evt = peer_b.wait_event("server.shutting_down", timeout=3.0)
        assert "tạm dừng" in shut_evt["data"]["reason"].lower() or "khởi động lại" in shut_evt["data"]["reason"].lower()
        b_after_stop = peer_b.drain_events(0.25)
        assert not any(e["event"] == "server.force_disconnect" for e in b_after_stop)
        assert not any(e["event"] == "chat.peer_disconnected" for e in b_after_stop)
    finally:
        peer_a.close()
        peer_b.close()

    # Restart a fresh Tracker server and sync DIRECT room metadata back via chat.p2p.sync
    new_server, new_port, new_run_coro, new_shutdown = _start_server_thread(store_file, monkeypatch)
    peer_a2 = _PeerClient("127.0.0.1", new_port)
    peer_b2 = _PeerClient("127.0.0.1", new_port)
    peer_c2, tok_c2, _uid_c2 = _register_peer(new_port, "intruder_c", "Kẻ Lạ")
    try:
        assert peer_a2.request("system.hello", {"token": tok_a, "p2pListenPort": 57001})["ok"] is True
        assert peer_b2.request("system.hello", {"token": tok_b, "p2pListenPort": 57002})["ok"] is True

        sync_a = peer_a2.request("chat.p2p.sync", {"roomId": room_id, "peerUserId": uid_b, "topic": "Direct"}, token=tok_a)
        assert sync_a["ok"] is True
        sync_b = peer_b2.request("chat.p2p.sync", {"roomId": room_id, "peerUserId": uid_a, "topic": "Direct"}, token=tok_b)
        assert sync_b["ok"] is True

        restored = new_server.state.active_rooms.get(room_id)
        assert restored is not None
        assert restored.transport_mode == "DIRECT"
        assert restored.messages == []
        assert len(restored.conn_ids) == 2

        # Third user cannot hijack synced DIRECT room
        hijack = peer_c2.request("chat.p2p.sync", {"roomId": room_id, "peerUserId": uid_a}, token=tok_c2)
        assert hijack["ok"] is False and hijack["status"] == 403

        # Admin close_tracker_metadata_admin removes metadata without chat.peer_disconnected
        assert new_run_coro(new_server.close_tracker_metadata_admin(room_id)) is True
        assert room_id not in new_server.state.active_rooms
        assert not any(e["event"] == "chat.peer_disconnected" for e in peer_a2.drain_events(0.2))
        assert not any(e["event"] == "chat.peer_disconnected" for e in peer_b2.drain_events(0.2))

        # Verify audit events include P2P_DIRECT_ESTABLISHED
        events = get_recent_server_events(limit=50)
        assert any(e["eventType"] == "P2P_DIRECT_ESTABLISHED" for e in events)
    finally:
        peer_a2.close()
        peer_b2.close()
        peer_c2.close()
        new_shutdown()


def test_p2p_relay_fallback_and_send(tracker_env):
    server, port, store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, _uid_a = _register_peer(port, "rel_a", "Relay A", p2p_port=58001)
    peer_b, tok_b, _uid_b = _register_peer(port, "rel_b", "Relay B", p2p_port=58002)
    try:
        assert peer_a.request("chat.queue.join", {"topic": "Relay"}, token=tok_a)["ok"] is True
        assert peer_b.request("chat.queue.join", {"topic": "Relay"}, token=tok_b)["ok"] is True
        m_a = peer_a.wait_event("chat.match_found")
        peer_b.wait_event("chat.match_found")
        room_id = m_a["data"]["roomId"]

        fb = peer_a.request(
            "chat.p2p.status",
            {"roomId": room_id, "mode": "RELAY", "reason": "Connect timeout"},
            token=tok_a,
        )
        assert fb["ok"] is True
        fb_evt = peer_b.wait_event("chat.p2p.fallback")
        assert fb_evt["data"]["roomId"] == room_id
        assert fb_evt["data"]["mode"] == "RELAY"

        send_res = peer_a.request("chat.relay.send", {"roomId": room_id, "text": "Tin nhắn qua Relay"}, token=tok_a)
        assert send_res["ok"] is True
        recv_b = peer_b.wait_event("chat.message_received")
        assert recv_b["data"]["text"] == "Tin nhắn qua Relay"

        # Leave room purges RAM and never writes chat to disk
        assert peer_a.request("chat.room.leave", {}, token=tok_a)["ok"] is True
        peer_b.wait_event("chat.peer_disconnected")
        assert room_id not in server.state.active_rooms
        assert "Tin nhắn qua Relay" not in store_file.read_text(encoding="utf-8")

        events = get_recent_server_events(limit=50)
        assert any(e["eventType"] == "P2P_RELAY_FALLBACK" for e in events)
    finally:
        peer_a.close()
        peer_b.close()


def test_p2p_report_validation(tracker_env):
    _server, port, _store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, uid_a = _register_peer(port, "rep_a", "Nạn Nhân")
    peer_b, _tok_b, uid_b = _register_peer(port, "rep_b", "Đối Tượng Xấu")
    try:
        # Missing reason -> 400
        bad_reason = peer_a.request(
            "chat.p2p_report",
            {"roomId": "room_x", "targetUserId": uid_b, "reason": "   ", "messages": []},
            token=tok_a,
        )
        assert bad_reason["ok"] is False and bad_reason["status"] == 400

        # Self report -> 400
        self_rep = peer_a.request(
            "chat.p2p_report",
            {"roomId": "room_x", "targetUserId": uid_a, "reason": "Tự báo cáo"},
            token=tok_a,
        )
        assert self_rep["ok"] is False and self_rep["status"] == 400

        # Unknown target user -> 404
        unknown_rep = peer_a.request(
            "chat.p2p_report",
            {"roomId": "room_x", "targetUserId": "nonexistent-user-id", "reason": "Quấy rối"},
            token=tok_a,
        )
        assert unknown_rep["ok"] is False and unknown_rep["status"] == 404

        # Valid report with 20 messages and >1000 char text
        long_text = "X" * 1500
        msgs = [{"sender": "Đối Tượng Xấu", "text": f"msg_{i}", "timestamp": 1700000000000 + i * 1000} for i in range(19)]
        msgs.append({"sender": "Đối Tượng Xấu", "text": long_text, "timestamp": 1700000020000})

        ok_rep = peer_a.request(
            "chat.p2p_report",
            {
                "roomId": "room_p2p_99",
                "targetUserId": uid_b,
                "reason": "Lừa đảo và xúc phạm qua P2P",
                "details": "Xảy ra trong phòng chat trực tiếp",
                "messages": msgs,
            },
            token=tok_a,
        )
        assert ok_rep["ok"] is True
        report_id = ok_rep["data"]["reportId"]
        assert report_id

        rows = get_post_reports()
        row = next(r for r in rows if r["id"] == report_id)
        assert row["reportType"] == "P2P_CHAT"
        assert row["targetUserId"] == uid_b
        snap = row["postSnapshot"] or row["post_content"]
        assert "msg_0" not in snap
        assert "msg_4" not in snap
        assert "msg_5" in snap
        assert "msg_18" in snap
        # Last message capped at 1000 chars
        assert ("X" * 1001) not in snap

        events = get_recent_server_events(limit=50)
        assert any(e["eventType"] == "P2P_REPORT_CREATED" for e in events)
    finally:
        peer_a.close()
        peer_b.close()


def test_ai_moderation_audit_logs_and_crisis_errors(tracker_env):
    _server, port, _store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, _uid_a = _register_peer(port, "mod_a", "Tác Giả")
    try:
        # 1. Safe post -> APPROVED + AI_MOD_APPROVED + aiCategory/aiSeverity
        safe_res = peer_a.request(
            "posts.create",
            {"content": "Hôm nay mình đi dạo công viên thấy nhẹ lòng hơn", "moodTag": "Bình yên"},
            token=tok_a,
        )
        assert safe_res["ok"] is True
        safe_post = safe_res["data"]["post"]
        assert safe_post["aiCategory"] == "SAFE"
        assert safe_post["aiSeverity"] == "LOW"

        # 2. Toxic post -> REJECTED + AI_MOD_REJECTED + aiCategory/aiSeverity stored
        bad_res = peer_a.request(
            "posts.create",
            {"content": "Đồ ngu vcl cút đi", "moodTag": "Giận dữ"},
            token=tok_a,
        )
        assert bad_res["ok"] is False and bad_res["status"] == 400
        my_posts = peer_a.request("posts.mine", {}, token=tok_a)["data"]["posts"]
        rej_post = next(p for p in my_posts if p["status"] == "REJECTED")
        assert rej_post["aiCategory"] in ("PROFANITY", "HARASSMENT")
        assert rej_post["aiSeverity"] in ("MEDIUM", "HIGH")

        # 3. Crisis post -> REJECTED + [CRISIS_HOTLINE] + 111 + 1900 6006 + AI_MOD_CRISIS
        crisis_res = peer_a.request(
            "posts.create",
            {"content": "Mình mệt mỏi quá chỉ muốn tự tử nhảy cầu cho xong", "moodTag": "Tuyệt vọng"},
            token=tok_a,
        )
        assert crisis_res["ok"] is False and crisis_res["status"] == 400
        assert "[CRISIS_HOTLINE]" in crisis_res["error"]
        assert "111" in crisis_res["error"] and "1900 6006" in crisis_res["error"]
        my_posts2 = peer_a.request("posts.mine", {}, token=tok_a)["data"]["posts"]
        crisis_post = next(p for p in my_posts2 if p.get("aiCategory") == "SELF_HARM")
        assert crisis_post["status"] == "REJECTED"
        assert crisis_post["aiSeverity"] == "HIGH"

        # 4. Updating safe post to toxic is blocked & logged; updating rejected post to safe approves & updates AI fields
        bad_edit = peer_a.request(
            "posts.update",
            {"postId": safe_post["id"], "content": "Đồ ngu óc chó"},
            token=tok_a,
        )
        assert bad_edit["ok"] is False and bad_edit["status"] == 400
        assert get_post_by_id(safe_post["id"])["content"] == safe_post["content"]

        good_edit = peer_a.request(
            "posts.update",
            {"postId": rej_post["id"], "content": "Mình đã bình tĩnh lại và muốn chia sẻ nhẹ nhàng hơn"},
            token=tok_a,
        )
        assert good_edit["ok"] is True
        assert good_edit["data"]["post"]["status"] == "APPROVED"
        assert good_edit["data"]["post"]["aiCategory"] == "SAFE"

        # 5. Comment rejection logs AI_COMMENT_REJECTED (and crisis comment returns [CRISIS_HOTLINE])
        bad_cmt = peer_a.request(
            "posts.comments.create",
            {"postId": safe_post["id"], "content": "Đồ ngu vcl"},
            token=tok_a,
        )
        assert bad_cmt["ok"] is False and bad_cmt["status"] == 400

        crisis_cmt = peer_a.request(
            "posts.comments.create",
            {"postId": safe_post["id"], "content": "Tôi muốn tự tử ngay hôm nay"},
            token=tok_a,
        )
        assert crisis_cmt["ok"] is False and crisis_cmt["status"] == 400
        assert "[CRISIS_HOTLINE]" in crisis_cmt["error"]
        assert "111" in crisis_cmt["error"] and "1900 6006" in crisis_cmt["error"]

        audit_types = {e["eventType"] for e in get_recent_server_events(limit=100)}
        assert "AI_MOD_APPROVED" in audit_types
        assert "AI_MOD_REJECTED" in audit_types
        assert "AI_MOD_CRISIS" in audit_types
        assert "AI_COMMENT_REJECTED" in audit_types
    finally:
        peer_a.close()


def test_headless_peers_immediate_relay_fallback(tracker_env):
    server, port, _store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, _uid_a = _register_peer(port, "hl_a", "Headless A", p2p_port=0)
    peer_b, tok_b, _uid_b = _register_peer(port, "hl_b", "Headless B", p2p_port=0)
    try:
        assert peer_a.request("chat.queue.join", {"topic": "Headless"}, token=tok_a)["ok"] is True
        res_b = peer_b.request("chat.queue.join", {"topic": "Headless"}, token=tok_b)
        assert res_b["ok"] is True
        assert res_b["data"]["transportMode"] == "RELAY"

        m_a = peer_a.wait_event("chat.match_found")
        m_b = peer_b.wait_event("chat.match_found")
        assert m_a["data"]["p2pFallbackImmediate"] is True
        assert m_b["data"]["p2pFallbackImmediate"] is True
        assert m_a["data"]["peerEndpoints"] == []
        assert m_b["data"]["peerEndpoints"] == []

        room_id = m_a["data"]["roomId"]
        assert server.state.active_rooms[room_id].transport_mode == "RELAY"

        send_ok = peer_a.request("chat.message.send", {"roomId": room_id, "text": "Relay works immediately"}, token=tok_a)
        assert send_ok["ok"] is True
        recv_b = peer_b.wait_event("chat.message_received")
        assert recv_b["data"]["text"] == "Relay works immediately"
    finally:
        peer_a.close()
        peer_b.close()


def test_direct_room_logout_suppresses_peer_disconnected(tracker_env):
    server, port, _store_file, _run_coro, _mp = tracker_env
    peer_a, tok_a, _uid_a = _register_peer(port, "log_a", "Logout A", p2p_port=59001)
    peer_b, tok_b, _uid_b = _register_peer(port, "log_b", "Logout B", p2p_port=59002)
    try:
        assert peer_a.request("chat.queue.join", {"topic": "DirectLogout"}, token=tok_a)["ok"] is True
        assert peer_b.request("chat.queue.join", {"topic": "DirectLogout"}, token=tok_b)["ok"] is True
        m_a = peer_a.wait_event("chat.match_found")
        peer_b.wait_event("chat.match_found")
        room_id = m_a["data"]["roomId"]

        assert peer_a.request("chat.p2p.status", {"roomId": room_id, "mode": "DIRECT"}, token=tok_a)["ok"] is True
        assert peer_a.request("auth.logout", {}, token=tok_a)["ok"] is True

        # Partner B must NOT get chat.peer_disconnected when A logs out during DIRECT mode
        assert not any(e["event"] == "chat.peer_disconnected" for e in peer_b.drain_events(0.25))
        assert room_id in server.state.active_rooms

        # Once B also logs out, room conn_ids empties and room is silently removed
        assert peer_b.request("auth.logout", {}, token=tok_b)["ok"] is True
        assert room_id not in server.state.active_rooms
    finally:
        peer_a.close()
        peer_b.close()


def test_posts_create_truncates_long_rejection_reason_for_db(tracker_env):
    from server.tcp import handlers

    _server, port, _store_file, _run_coro, monkeypatch = tracker_env
    peer_a, tok_a, _uid_a = _register_peer(port, "long_rej_a", "Tác Giả Dài")
    long_reason_body = "Nội dung phản ánh tâm trạng bế tắc kéo dài " + ("A" * 260)

    async def _mock_long_crisis(_content: str):
        return {
            "approved": False,
            "is_toxic": True,
            "category": "SELF_HARM",
            "severity": "HIGH",
            "crisis_detected": True,
            "reason": long_reason_body,
            "comfort_message": "",
            "hotlines": {"child_women": "111", "suicide_prevention": "1900 6006"},
        }

    monkeypatch.setattr(handlers, "inspect_and_comfort", _mock_long_crisis)
    try:
        res = peer_a.request(
            "posts.create",
            {"content": "Nội dung kiểm tra cắt lý do dài", "moodTag": "Buồn"},
            token=tok_a,
        )
        assert res["ok"] is False and res["status"] == 400
        assert "[CRISIS_HOTLINE]" in res["error"]
        assert long_reason_body in res["error"]
        assert "111" in res["error"] and "1900 6006" in res["error"]

        my_posts = peer_a.request("posts.mine", {}, token=tok_a)["data"]["posts"]
        assert len(my_posts) == 1
        stored = my_posts[0]
        assert stored["status"] == "REJECTED"
        assert stored["aiCategory"] == "SELF_HARM"
        assert stored["aiSeverity"] == "HIGH"
        assert len(stored["rejectionReason"]) == 250
        assert len(stored["rejectionReason"]) <= 255

        audit_types = {e["eventType"] for e in get_recent_server_events(limit=50)}
        assert "AI_MOD_CRISIS" in audit_types
    finally:
        peer_a.close()
