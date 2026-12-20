import asyncio
import base64
import inspect
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
import pytest

from server.config import db
from server.models import aiChatModel, postInteractionModel, postModel, userModel
from server.services import aiModerationService, geminiClient
from server.tcp import handlers
from server.tcp.protocol import make_request, recv_frame_sync, send_frame_sync
from server.tcp.server_state import ServerRuntimeState
from server.tcp.tcp_server import HeliTcpServer


@pytest.fixture
def env_setup(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    srv_images = tmp_path / "srv_images"
    srv_images.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(handlers, "STATIC_IMAGES_DIR", srv_images.resolve())
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)

    loop = asyncio.new_event_loop()
    server = HeliTcpServer()
    started = threading.Event()

    def _runner():
        asyncio.set_event_loop(loop)
        loop.run_until_complete(server.start("127.0.0.1", 0))
        started.set()
        loop.run_forever()

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    assert started.wait(timeout=5.0)

    def run_coro(coro):
        return asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=5.0)

    yield server, server.bound_port, tmp_path, srv_images, run_coro

    run_coro(server.stop())
    loop.call_soon_threadsafe(loop.stop)
    t.join(timeout=3.0)


def _req(host, port, action, payload=None, token=None):
    import socket

    s = socket.create_connection((host, port), timeout=5.0)
    try:
        send_frame_sync(s, make_request(action, payload or {}, token=token))
        return recv_frame_sync(s)
    finally:
        s.close()


def test_c2_i1_i7_mysql_schema_and_ai_history_parity():
    db_src = Path("server/config/db.py").read_text(encoding="utf-8")
    sql_src = Path("database.sql").read_text(encoding="utf-8")
    assert "content TEXT NULL" in db_src
    assert "subTasks TEXT" in sql_src
    assert "ON DELETE SET NULL" in db_src
    assert "ON DELETE SET NULL" in sql_src

    ai_src = inspect.getsource(aiChatModel.get_ai_chat_history)
    assert "ORDER BY createdAt DESC" in ai_src


def test_c5_i5_server_state_locking_and_rebind():
    state = ServerRuntimeState()
    assert hasattr(state, "_lock")
    state.register_connection("c1", "127.0.0.1", 1001, writer=object())
    state.bind_user("c1", {"userId": "u1", "anonymousName": "U1"})
    state.set_seeker("c1")
    room = state.create_room(["c1"])
    # Re-binding same connection to a different user must clean up u1 and room
    state.bind_user("c1", {"userId": "u2", "anonymousName": "U2"})
    assert state.get_conn_id_by_user("u1") is None
    assert "c1" not in state.active_seekers
    assert room.room_id not in state.active_rooms

    # Concurrent snapshot reads during mutations must never raise RuntimeError
    errors = []

    def mutator():
        try:
            for i in range(100):
                cid = f"cx_{i}"
                state.register_connection(cid, "127.0.0.1", 2000 + i, writer=object())
                state.bind_user(cid, {"userId": f"ux_{i}", "anonymousName": f"N{i}"})
                r = state.create_room([cid])
                state.append_room_message(r.room_id, f"ux_{i}", f"N{i}", "hi")
                state.unbind_connection(cid)
        except Exception as exc:
            errors.append(exc)

    def reader():
        try:
            for _ in range(100):
                state.list_connections_snapshot()
                state.list_active_rooms_snapshot(include_messages=True)
        except Exception as exc:
            errors.append(exc)

    t1 = threading.Thread(target=mutator)
    t2 = threading.Thread(target=reader)
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)
    assert not errors


def test_c6_i2_i3_i4_i5_i6_security_auth_media_and_mock_rooms(env_setup):
    server, port, tmp_path, srv_images, run_coro = env_setup
    from desktop.assets import load_pil_image, resolve_preset_png_path
    from desktop.tcp_client import HeliTcpClient, TcpClientError

    # I2: resolve_preset_png_path must reject path traversal
    assert resolve_preset_png_path("/images/../../.env") is None
    # C4: load_pil_image works cleanly off main thread returning PIL.Image.Image
    pil_fox = load_pil_image("/images/avatars/avatar_fox.svg", (32, 32), circle=True)
    assert pil_fox is not None and pil_fox.size == (32, 32)

    cli_a = HeliTcpClient(session_file=tmp_path / "a.json", cache_dir=tmp_path / "ca")
    cli_b = HeliTcpClient(session_file=tmp_path / "b.json", cache_dir=tmp_path / "cb")
    try:
        cli_a.connect("127.0.0.1", port)
        cli_b.connect("127.0.0.1", port)
        ra = cli_a.request("auth.register", {"username": "alice_sec", "password": "password123"})
        rb = cli_b.request("auth.register", {"username": "bob_sec", "password": "password123"})
        tok_a, tok_b = ra["token"], rb["token"]

        # C6a: Private & rejected post IDOR blocked
        priv = cli_a.request("posts.create", {"content": "Nhật ký riêng tư", "isPrivate": True})["post"]
        pub = cli_a.request("posts.create", {"content": "Bài công khai ban đầu", "isPrivate": False})["post"]
        for action in ("posts.save", "posts.like", "posts.comments.create"):
            with pytest.raises(TcpClientError) as ei:
                cli_b.request(action, {"postId": priv["id"], "content": "x"})
            assert ei.value.status == 403

        # If Bob saved public post and Admin later rejects it, Bob's saved list omits it
        cli_b.request("posts.save", {"postId": pub["id"]})
        assert any(p["id"] == pub["id"] for p in cli_b.request("posts.saved")["posts"])
        run_coro(server.moderate_post_and_notify(pub["id"], "REJECTED", reason="Vi phạm"))
        assert not any(p["id"] == pub["id"] for p in cli_b.request("posts.saved")["posts"])

        # C6b: Unsolicited chat.request.respond cannot hijack Alice into a room
        cid_a = server.state.get_conn_id_by_user(ra["userId"])
        with pytest.raises(TcpClientError) as ei2:
            cli_b.request("chat.request.respond", {"requesterConnId": cid_a, "accept": True})
        assert ei2.value.status in (403, 404)

        # C6c: Guest email-only takeover blocked
        cli_g = HeliTcpClient(session_file=tmp_path / "g.json", cache_dir=tmp_path / "cg")
        try:
            cli_g.connect("127.0.0.1", port)
            cli_g.request("auth.anonymous_session")
            cli_g.request("user.profile.update", {"recoveryEmail": "guest@example.com"})
            unauth_rec = _req("127.0.0.1", port, "auth.recover", {"email": "guest@example.com"})
            assert unauth_rec["ok"] is False and unauth_rec["status"] == 403
            with pytest.raises(TcpClientError) as ei3:
                cli_b.request("auth.recover", {"email": "guest@example.com"})
            assert ei3.value.status in (400, 403)
        finally:
            cli_g.disconnect()

        # I2: Invalid upload bytes / extension rejected, unauthenticated media.fetch rejected
        bad_b64 = base64.b64encode(b"not an image payload").decode("ascii")
        with pytest.raises(TcpClientError) as ei4:
            cli_a.request("posts.upload_image", {"filename": "evil.exe", "data_b64": bad_b64})
        assert ei4.value.status == 400
        with pytest.raises(TcpClientError) as ei5:
            cli_a.request("posts.upload_image", {"filename": "fake.png", "data_b64": bad_b64})
        assert ei5.value.status == 400

        (srv_images / "uploads").mkdir(parents=True, exist_ok=True)
        (srv_images / "uploads" / "secret.txt").write_text("top-secret", encoding="utf-8")
        unauth_media = _req("127.0.0.1", port, "media.fetch", {"path": "/images/uploads/secret.txt"})
        assert unauth_media["ok"] is False and unauth_media["status"] == 401
        with pytest.raises(TcpClientError) as ei6:
            cli_a.request("media.fetch", {"path": "/images/uploads/secret.txt"})
        assert ei6.value.status == 403

        # I4: Mock AI seeker request does NOT leave a lingering ActiveRoom blocking human chat
        cli_a.request("chat.request.send", {"targetId": "seeker_mock_heli"})
        assert len(server.state.active_rooms) == 0

        # I3: write_lock exists on ClientConnection
        assert hasattr(server.state.get_connection(cid_a), "write_lock")

        # I6: delete_comment_and_notify exists on HeliTcpServer
        assert hasattr(server, "delete_comment_and_notify")

        # C3: Failed system.hello inside connect() leaves client disconnected & closes socket
        run_coro(server.suspend_user_and_kick(ra["userId"], "Khóa test"))
        time.sleep(0.1)
        cli_fail = HeliTcpClient(session_file=tmp_path / "f.json", cache_dir=tmp_path / "cf")
        with pytest.raises(TcpClientError):
            cli_fail.connect("127.0.0.1", port, token=tok_a)
        assert cli_fail.connected is False
        assert cli_fail._sock is None
    finally:
        cli_a.disconnect()
        cli_b.disconnect()


def test_c1_c4_i5_client_challenge_render_and_session_reset(env_setup, tk_root):
    from desktop.client_app import HeliClientApp

    _server, port, tmp_path, _srv_images, _run_coro = env_setup
    win = tk.Toplevel(tk_root)
    win.withdraw()
    app = None
    try:
        app = HeliClientApp(win, session_file=tmp_path / "cli.json", cache_dir=tmp_path / "cache", auto_resume=False)
        app.host_var.set("127.0.0.1")
        app.port_var.set(str(port))
        app.connect_to_server()
        deadline = time.time() + 5.0
        while not app.tcp.connected and time.time() < deadline:
            tk_root.update()
            time.sleep(0.05)

        app.start_guest_session(show_popup=False)
        deadline2 = time.time() + 5.0
        while not app.current_user and time.time() < deadline2:
            tk_root.update()
            time.sleep(0.05)

        # C1: Switch to mood view and wait for 7-Day Challenge buttons ("Ngày 1:" ...) to render
        app.switch_view("mood")
        deadline3 = time.time() + 5.0
        found_day1 = False
        while time.time() < deadline3:
            tk_root.update()
            texts = []
            def _walk(w):
                for ch in w.winfo_children():
                    try:
                        texts.append(str(ch.cget("text")))
                    except Exception:
                        pass
                    _walk(ch)
            _walk(app.main_area)
            if any("Ngày 1:" in t for t in texts):
                found_day1 = True
                break
            time.sleep(0.05)
        assert found_day1 is True

        # I5: Simulate client.reconnected clears stale peer room
        app.chat_mode = "peer"
        app.active_room_id = "room_old"
        app._handle_server_event("client.reconnected", {"resumed": True})
        assert app.active_room_id is None
        assert app.chat_mode is None

        # I5: _reset_session_state clears chat/seeker/queue/unread
        app.chat_mode = "ai"
        app.active_mock_id = "seeker_mock_heli"
        app.is_seeker_active = True
        app.in_queue = True
        app.unread_count = 5
        app._reset_session_state()
        assert app.chat_mode is None
        assert app.active_mock_id is None
        assert app.is_seeker_active is False
        assert app.in_queue is False
        assert app.unread_count == 0
    finally:
        if app is not None:
            app.shutdown()
        try:
            win.destroy()
        except Exception:
            pass
