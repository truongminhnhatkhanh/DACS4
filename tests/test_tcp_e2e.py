import asyncio
import json
import queue
import socket
import threading
import time
import pytest

from server.config import db
from server.services import aiModerationService, geminiClient
from server.tcp.protocol import make_request, recv_frame_sync, send_frame_sync
from server.tcp.tcp_server import HeliTcpServer


class _TestTcpPeer:
    """Real TCP socket peer collecting responses and async push events on a reader thread."""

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

    def _reader_loop(self):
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

    def request(self, action: str, payload=None, token=None, timeout=10.0) -> dict:
        req = make_request(action, payload or {}, token=token)
        q: queue.Queue = queue.Queue(maxsize=1)
        self.pending[req["id"]] = q
        try:
            send_frame_sync(self.sock, req, lock=self.send_lock)
            return q.get(timeout=timeout)
        finally:
            self.pending.pop(req["id"], None)

    def wait_event(self, event_name: str, timeout: float = 5.0, predicate=None) -> dict:
        deadline = time.time() + timeout
        buffered = []
        try:
            while True:
                remaining = max(0.05, deadline - time.time())
                if time.time() >= deadline:
                    raise AssertionError(f"Timed out waiting for event '{event_name}'")
                evt = self.events.get(timeout=remaining)
                if evt.get("event") == event_name and (predicate is None or predicate(evt)):
                    return evt
                buffered.append(evt)
        finally:
            for item in buffered:
                self.events.put(item)

    def close(self):
        self.closed = True
        try:
            self.sock.close()
        except Exception:
            pass


@pytest.fixture
def live_tcp_server(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))
    # Force deterministic heuristic offline mode during unit/E2E tests
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)

    loop = asyncio.new_event_loop()
    server = HeliTcpServer()
    started = threading.Event()
    port_holder = {}

    def _runner():
        asyncio.set_event_loop(loop)

        async def _boot():
            await server.start("127.0.0.1", 0)
            port_holder["port"] = server.bound_port
            started.set()

        loop.run_until_complete(_boot())
        loop.run_forever()

    thread = threading.Thread(target=_runner, daemon=True)
    thread.start()
    assert started.wait(timeout=5.0)

    def run_coro(coro):
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=5.0)

    yield server, loop, port_holder["port"], store_file, run_coro

    run_coro(server.stop())
    loop.call_soon_threadsafe(loop.stop)
    thread.join(timeout=3.0)


def test_full_two_machine_tcp_workflow(live_tcp_server):
    server, _loop, port, store_file, run_coro = live_tcp_server

    peer_a = _TestTcpPeer("127.0.0.1", port)
    peer_b = _TestTcpPeer("127.0.0.1", port)
    try:
        # 1. Handshake & auth
        assert peer_a.request("system.hello", {"machineName": "PC-A"})["ok"] is True
        assert peer_b.request("system.hello", {"machineName": "PC-B"})["ok"] is True

        reg_a = peer_a.request("auth.register", {"username": "alice_tcp", "password": "secret123", "anonymousName": "Thỏ Trắng"})
        assert reg_a["ok"] is True
        tok_a = reg_a["data"]["token"]
        uid_a = reg_a["data"]["userId"]

        reg_b = peer_b.request("auth.register", {"username": "bob_tcp", "password": "secret123", "anonymousName": "Cáo Nhỏ"})
        assert reg_b["ok"] is True
        tok_b = reg_b["data"]["token"]
        uid_b = reg_b["data"]["userId"]

        # 2. Posts: public + private; B only sees public, Server moderates & manages violation reports
        p_pub = peer_a.request("posts.create", {"content": "Hôm nay trời mưa nhẹ nhàng", "moodTag": "Bình yên", "isPrivate": False}, token=tok_a)
        assert p_pub["ok"] is True
        pub_id = p_pub["data"]["post"]["id"]

        p_priv = peer_a.request("posts.create", {"content": "Nhật ký riêng tư chỉ mình tôi", "moodTag": "Cô đơn", "isPrivate": True}, token=tok_a)
        assert p_priv["ok"] is True
        priv_id = p_priv["data"]["post"]["id"]

        feed_b = peer_b.request("posts.list", {}, token=tok_b)
        feed_ids = {p["id"] for p in feed_b["data"]["posts"]}
        assert pub_id in feed_ids
        assert priv_id not in feed_ids

        # Client B reports Client A's public post
        rep_res = peer_b.request("posts.report", {"postId": pub_id, "reason": "Spam", "details": "Kiểm tra báo cáo"}, token=tok_b)
        assert rep_res["ok"] is True
        rep_id = rep_res["data"]["reportId"]

        # Server moderates post (REJECTED) & resolves report
        mod_res = run_coro(server.moderate_post_and_notify(pub_id, "REJECTED", reason="Nội dung test bị gỡ"))
        assert mod_res["status"] == "REJECTED"
        notif_evt = peer_a.wait_event(
            "notification.new",
            predicate=lambda e: e["data"]["notification"].get("type") == "POST_MODERATED",
        )
        assert "từ chối" in notif_evt["data"]["notification"]["title"].lower()

        rep_done = run_coro(server.resolve_report_and_notify(rep_id, "RESOLVED", delete_post=False, suspend_author=False))
        assert rep_done["status"] == "RESOLVED"

        # 3. AI Buddy chat IS saved in DB and survives reload
        ai_res = peer_a.request("ai.chat", {"message": "Mình đang hơi áp lực đồ án", "mockId": "seeker_mock_heli"}, token=tok_a)
        assert ai_res["ok"] is True and ai_res["data"]["reply"]
        hist_res = peer_a.request("ai.history", {"mockId": "seeker_mock_heli"}, token=tok_a)
        assert len(hist_res["data"]["messages"]) == 2

        # 4. Anonymous 1-to-1 chat over TCP Server: live RAM monitor + Safety Shield + ZERO disk persistence
        assert peer_a.request("chat.queue.join", {"topic": "Áp lực"}, token=tok_a)["ok"] is True
        assert peer_b.request("chat.queue.join", {"topic": "Áp lực"}, token=tok_b)["ok"] is True

        match_a = peer_a.wait_event("chat.match_found")
        match_b = peer_b.wait_event("chat.match_found")
        room_id = match_a["data"]["roomId"]
        assert room_id == match_b["data"]["roomId"]

        # Send normal message and risky scam message
        send1 = peer_a.request("chat.message.send", {"roomId": room_id, "text": "Chào bạn, nghe mình tâm sự nhé"}, token=tok_a)
        assert send1["ok"] is True, send1
        msg_b = peer_b.wait_event("chat.message_received")
        assert msg_b["data"]["text"] == "Chào bạn, nghe mình tâm sự nhé"

        send2 = peer_b.request("chat.message.send", {"roomId": room_id, "text": "Làm nhiệm vụ nạp tiền chuyển khoản đi bạn"}, token=tok_b)
        assert send2["ok"] is True, send2
        msg_a = peer_a.wait_event("chat.message_received")
        assert msg_a["data"]["riskLevel"] in ("WARNING", "DANGER")

        # Server sees live RAM transcript while active
        live_snap = server.state.get_room_snapshot(room_id, include_messages=True)
        assert live_snap is not None
        assert len(live_snap["messages"]) == 2

        # Server intervenes directly inside live chat room
        run_coro(server.intervene_room(room_id, "Admin nhắc nhở: không trao đổi tiền bạc nhé."))
        adm_evt_a = peer_a.wait_event("chat.message_received")
        assert adm_evt_a["data"]["senderRole"] == "admin"

        # Leave room -> RAM messages purged immediately AND zero 1-1 chat messages persisted on disk!
        assert peer_a.request("chat.room.leave", {}, token=tok_a)["ok"] is True
        left_evt = peer_b.wait_event("chat.peer_disconnected")
        assert left_evt["data"]["roomId"] == room_id
        assert server.state.get_room_snapshot(room_id) is None

        store_data = json.loads(store_file.read_text(encoding="utf-8"))
        assert "peerChatMessages" not in store_data
        assert "peer_chat_messages" not in store_data
        # Confirm AI chat IS saved on disk while anonymous 1-1 message text is NOT in store.json
        raw_text = store_file.read_text(encoding="utf-8")
        assert "Mình đang hơi áp lực đồ án" in raw_text
        assert "Chào bạn, nghe mình tâm sự nhé" not in raw_text

        # 5. Media path traversal blocked
        bad_media = peer_a.request("media.fetch", {"path": "../../.env"}, token=tok_a)
        assert bad_media["ok"] is False and bad_media["status"] in (400, 403, 404)

        # 6. Duplicate login supersedes old socket; Server suspend + kick blocks reconnect
        peer_a2 = _TestTcpPeer("127.0.0.1", port)
        try:
            hello2 = peer_a2.request("system.hello", {"token": tok_a, "machineName": "PC-A2"})
            assert hello2["ok"] is True
            kicked_old = peer_a.wait_event("server.force_disconnect")
            assert kicked_old["data"]["locked"] is False

            # Suspend user A from Server -> peer_a2 kicked immediately with locked=True
            run_coro(server.suspend_user_and_kick(uid_a, "Khóa do vi phạm"))
            locked_evt = peer_a2.wait_event("server.force_disconnect")
            assert locked_evt["data"]["locked"] is True

            # Attempting resume with suspended token fails 403
            peer_a3 = _TestTcpPeer("127.0.0.1", port)
            try:
                resumed = peer_a3.request("system.hello", {"token": tok_a})
                assert resumed["ok"] is False and resumed["status"] == 403
            finally:
                peer_a3.close()
        finally:
            peer_a2.close()
    finally:
        peer_a.close()
        peer_b.close()
