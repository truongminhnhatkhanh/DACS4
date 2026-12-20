import copy
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import messagebox
import pytest

from desktop.p2p_node import HeliPeerNode
from desktop.tcp_client import HeliTcpClient, TcpClientError
from server.config import db, env
from server.models.adminInspectorModel import get_recent_server_events
from server.models.postInteractionModel import get_post_reports
from server.models.userModel import get_user_by_id
from server.services import aiModerationService, geminiClient


@pytest.fixture
def e2e_env(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(env, "STORE_BACKEND", "json")
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(copy.deepcopy(db.INITIAL_LOCAL_STORE))
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    return store_file


def _pump(tk_root, pred, timeout: float = 8.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        tk_root.update()
        if pred():
            return True
        time.sleep(0.03)
    tk_root.update()
    return bool(pred())


class _HybridPeer:
    """Real HeliTcpClient + real HeliPeerNode peer pairing for full Hybrid P2P E2E tests."""

    def __init__(
        self,
        name: str,
        tmp_path,
        listen_p2p: bool = True,
        advertised_p2p_port: int | None = None,
    ) -> None:
        self.name = name
        self.tcp = HeliTcpClient(
            session_file=tmp_path / f"{name}_session.json",
            cache_dir=tmp_path / f"{name}_cache",
            ping_interval=15.0,
        )
        self.p2p_messages: list[dict] = []
        self.relay_messages: list[dict] = []
        self.tcp_events: queue.Queue = queue.Queue()
        self.peer_left_events: list[tuple[str, str]] = []
        self.status_history: list[str] = []

        self.active_room_id: str | None = None
        self.peer_user_id: str | None = None
        self.topic: str = "Tâm sự"
        self.transport_mode: str | None = None
        self.force_disconnect_event: dict | None = None
        self._lock = threading.Lock()

        self.node = HeliPeerNode(
            on_message=self._on_p2p_message,
            on_peer_left=self._on_p2p_left,
            bind_host="0.0.0.0",
            bind_port=0,
        )
        if listen_p2p:
            port = self.node.start()
        else:
            port = 0
        self.effective_p2p_port = advertised_p2p_port if advertised_p2p_port is not None else port
        self.tcp.set_p2p_endpoint(self.effective_p2p_port, "127.0.0.1" if self.effective_p2p_port else None)
        self.tcp.set_event_callback(self._on_tcp_event)
        self.tcp.set_status_callback(lambda st: self.status_history.append(st))

    def _on_p2p_message(self, room_id: str, msg: dict) -> None:
        with self._lock:
            self.p2p_messages.append({"roomId": room_id, **msg})

    def _on_p2p_left(self, room_id: str, reason: str) -> None:
        with self._lock:
            self.peer_left_events.append((room_id, reason))

    def _on_tcp_event(self, ename: str, data: dict) -> None:
        self.tcp_events.put((ename, data))
        if ename == "chat.match_found" and not data.get("isMockPeer"):
            rid = str(data.get("roomId") or "")
            self.active_room_id = rid
            self.peer_user_id = data.get("peerUserId")
            self.topic = data.get("topic") or "Tâm sự"
            if data.get("p2pFallbackImmediate"):
                self.transport_mode = "RELAY"
                return
            self.transport_mode = "NEGOTIATING"
            p2p_role = data.get("p2pRole")
            secret = str(data.get("p2pSecret") or "")
            endpoints = list(data.get("peerEndpoints") or [])
            if p2p_role == "host":
                if self.node.listen_port > 0:
                    self.node.prepare_host_session(rid, secret, timeout=4.0)

                def _wait_host():
                    deadline = time.monotonic() + 3.5
                    while time.monotonic() < deadline:
                        if self.node.is_connected(rid):
                            self.transport_mode = "DIRECT"
                            if self.tcp.connected:
                                try:
                                    self.tcp.request("chat.p2p.status", {"roomId": rid, "mode": "DIRECT"})
                                except Exception:
                                    pass
                            return
                        if self.transport_mode == "RELAY":
                            return
                        time.sleep(0.05)

                threading.Thread(target=_wait_host, daemon=True).start()
            else:
                def _dial():
                    ok, detail = self.node.connect_to_peer(rid, secret, endpoints, total_timeout=2.2)
                    if ok:
                        self.transport_mode = "DIRECT"
                        if self.tcp.connected:
                            try:
                                self.tcp.request("chat.p2p.status", {"roomId": rid, "mode": "DIRECT"})
                            except Exception:
                                pass
                    else:
                        self.transport_mode = "RELAY"
                        if self.tcp.connected:
                            try:
                                self.tcp.request("chat.p2p.status", {"roomId": rid, "mode": "RELAY", "reason": detail})
                            except Exception:
                                pass

                threading.Thread(target=_dial, daemon=True).start()

        elif ename == "chat.p2p.fallback":
            if data.get("roomId") == self.active_room_id and self.transport_mode != "DIRECT":
                self.transport_mode = "RELAY"

        elif ename == "chat.message_received":
            with self._lock:
                self.relay_messages.append(dict(data))

        elif ename == "client.reconnected":
            if self.transport_mode == "DIRECT" and self.active_room_id and self.node.is_connected(self.active_room_id):
                rid = self.active_room_id
                puid = self.peer_user_id
                topic = self.topic

                def _sync():
                    if puid and self.tcp.connected:
                        try:
                            self.tcp.request(
                                "chat.p2p.sync",
                                self.tcp.build_p2p_payload({"roomId": rid, "peerUserId": puid, "topic": topic}),
                            )
                        except Exception:
                            pass

                threading.Thread(target=_sync, daemon=True).start()

        elif ename == "server.force_disconnect":
            self.force_disconnect_event = dict(data)
            self.node.close_room(notify_peer=True, reason="Phiên kết nối đã bị Admin khóa.")
            self.node.stop()

    def connect_and_register(self, port: int, username: str, anon_name: str) -> dict:
        self.tcp.connect(
            "127.0.0.1",
            port,
            machine_name=f"Machine-{username}",
            p2p_listen_port=self.effective_p2p_port,
            p2p_local_ip="127.0.0.1" if self.effective_p2p_port else None,
        )
        return self.tcp.request(
            "auth.register",
            {"username": username, "password": "password123", "anonymousName": anon_name},
        )

    def drain_events(self) -> list[tuple[str, dict]]:
        out = []
        while True:
            try:
                out.append(self.tcp_events.get_nowait())
            except queue.Empty:
                break
        return out

    def close(self) -> None:
        try:
            self.tcp.disconnect(stop_reconnect=True)
        except Exception:
            pass
        try:
            self.node.stop()
        except Exception:
            pass


def _boot_server_app(tk_root, port: int = 0):
    from desktop.server_app import HeliServerApp

    win = tk.Toplevel(tk_root)
    win.withdraw()
    app = HeliServerApp(win, auto_start=False, default_host="127.0.0.1", default_port=port)
    app.tcp_server.auto_init_db = False
    app.start_server()
    assert _pump(tk_root, lambda: app.tcp_server.running, timeout=5.0)
    return win, app, app.tcp_server.bound_port


def _shutdown_server_app(tk_root, win, app) -> None:
    if app is not None:
        try:
            app.shutdown()
        except Exception:
            pass
    try:
        tk_root.update_idletasks()
    except Exception:
        pass
    if win is not None:
        try:
            win.destroy()
        except Exception:
            pass


def _collect_texts(widget) -> list[str]:
    texts = []
    for ch in widget.winfo_children():
        try:
            txt = ch.cget("text")
            if txt:
                texts.append(str(txt))
        except Exception:
            pass
        texts.extend(_collect_texts(ch))
    return texts


def test_e2e_direct_p2p_survives_tracker_restart_and_resyncs(e2e_env, tmp_path, tk_root, monkeypatch):
    store_file = e2e_env
    srv_win, srv_app, port = _boot_server_app(tk_root, port=0)
    srv_win2 = None
    srv_app2 = None
    peer_a = _HybridPeer("e2e_dir_a", tmp_path, listen_p2p=True)
    peer_b = _HybridPeer("e2e_dir_b", tmp_path, listen_p2p=True)
    try:
        reg_a = peer_a.connect_and_register(port, "e2e_dir_a", "Sóc Direct")
        reg_b = peer_b.connect_and_register(port, "e2e_dir_b", "Cáo Direct")

        # Verify Tab 1 displays P2P Port and Kênh P2P columns
        assert _pump(tk_root, lambda: len(srv_app.tree_clients.get_children()) == 2, timeout=5.0)
        client_cols = list(srv_app.tree_clients["columns"])
        assert "p2pPort" in client_cols and "p2pMode" in client_cols
        assert srv_app.tree_clients.heading("p2pPort", "text") == "P2P Port"
        assert srv_app.tree_clients.heading("p2pMode", "text") == "Kênh P2P"

        # Match A & B into a DIRECT P2P room
        assert peer_a.tcp.request("chat.queue.join", {"topic": "Direct E2E"})["status"] == "waiting"
        assert peer_b.tcp.request("chat.queue.join", {"topic": "Direct E2E"})["status"] == "matched"

        assert _pump(
            tk_root,
            lambda: (
                peer_a.active_room_id is not None
                and peer_a.active_room_id == peer_b.active_room_id
                and peer_a.transport_mode == "DIRECT"
                and peer_b.transport_mode == "DIRECT"
                and peer_a.node.is_connected(peer_a.active_room_id)
                and peer_b.node.is_connected(peer_b.active_room_id)
                and peer_a.active_room_id in srv_app.tcp_server.state.active_rooms
                and srv_app.tcp_server.state.active_rooms[peer_a.active_room_id].transport_mode == "DIRECT"
            ),
            timeout=6.0,
        )
        room_id = peer_a.active_room_id
        assert room_id is not None

        # Exchange Direct P2P messages: 0 bytes retained on Server RAM or store.json
        peer_a.node.send_chat_message(room_id, "Tin nhắn trực tiếp 1", "Sóc Direct", reg_a["userId"])
        peer_b.node.send_chat_message(room_id, "Tin nhắn trực tiếp 2", "Cáo Direct", reg_b["userId"])
        assert _pump(
            tk_root,
            lambda: (
                any(m["text"] == "Tin nhắn trực tiếp 1" for m in peer_b.p2p_messages)
                and any(m["text"] == "Tin nhắn trực tiếp 2" for m in peer_a.p2p_messages)
            ),
            timeout=5.0,
        )
        assert srv_app.tcp_server.state.active_rooms[room_id].messages == []
        store_raw = store_file.read_text(encoding="utf-8")
        assert "Tin nhắn trực tiếp 1" not in store_raw
        assert "Tin nhắn trực tiếp 2" not in store_raw

        # Verify Server Manager top banner + Tab 1 Kênh P2P + Tab 2 Privacy Card & 'Đóng tín hiệu Tracker'
        assert _pump(
            tk_root,
            lambda: "P2P Direct: 1" in srv_app.stats_var.get() and "Relay Live: 0" in srv_app.stats_var.get(),
            timeout=5.0,
        )
        client_rows = [srv_app.tree_clients.item(iid, "values") for iid in srv_app.tree_clients.get_children()]
        assert any(str(peer_a.effective_p2p_port) in [str(v) for v in row] for row in client_rows)
        assert all(any("Direct" in str(v) for v in row) for row in client_rows)

        assert srv_app.tree_rooms.exists(room_id)
        room_vals = [str(v) for v in srv_app.tree_rooms.item(room_id, "values")]
        assert any("P2P Direct" in v for v in room_vals)

        srv_app.tree_rooms.selection_set(room_id)
        srv_app._on_room_select()
        tk_root.update()
        assert srv_app.direct_privacy_card.winfo_manager() == "pack"
        assert srv_app.txt_room_log.winfo_manager() == ""
        assert "0-byte" in "\n".join(_collect_texts(srv_app.direct_privacy_card))
        assert "Đóng tín hiệu Tracker" in str(srv_app.btn_close_room.cget("text"))
        assert str(srv_app.ent_intervene.cget("state")) == "disabled"

        # Stop Tracker completely -> clients must NOT receive force_disconnect or peer_disconnected
        peer_a.drain_events()
        peer_b.drain_events()
        srv_app.stop_server()
        assert _pump(
            tk_root,
            lambda: not srv_app.tcp_server.running and not peer_a.tcp.connected and not peer_b.tcp.connected,
            timeout=6.0,
        )
        ev_a = peer_a.drain_events()
        ev_b = peer_b.drain_events()
        assert any(name == "server.shutting_down" for name, _ in ev_a)
        assert not any(name in ("server.force_disconnect", "chat.peer_disconnected") for name, _ in ev_a)
        assert not any(name in ("server.force_disconnect", "chat.peer_disconnected") for name, _ in ev_b)

        # Exchange P2P messages while Tracker is completely offline
        peer_a.node.send_chat_message(room_id, "Sống khỏe khi Tracker offline", "Sóc Direct", reg_a["userId"])
        assert _pump(
            tk_root,
            lambda: any(m["text"] == "Sống khỏe khi Tracker offline" for m in peer_b.p2p_messages),
            timeout=5.0,
        )

        # Shut down old Server app and start fresh replacement Tracker on SAME port
        _shutdown_server_app(tk_root, srv_win, srv_app)
        srv_win = None
        srv_app = None

        srv_win2, srv_app2, _port2 = _boot_server_app(tk_root, port=port)
        assert _pump(
            tk_root,
            lambda: (
                peer_a.tcp.connected
                and peer_b.tcp.connected
                and room_id in srv_app2.tcp_server.state.active_rooms
                and len(srv_app2.tcp_server.state.active_rooms[room_id].conn_ids) == 2
                and "P2P Direct: 1" in srv_app2.stats_var.get()
            ),
            timeout=10.0,
        )
        assert srv_app2.tcp_server.state.active_rooms[room_id].transport_mode == "DIRECT"
        assert srv_app2.tcp_server.state.active_rooms[room_id].messages == []

        # Admin clicks 'Đóng tín hiệu Tracker' -> removes Tracker metadata without killing Client<->Client P2P
        peer_a.drain_events()
        peer_b.drain_events()
        srv_app2.tree_rooms.selection_set(room_id)
        srv_app2._on_room_select()
        tk_root.update()
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: True)
        srv_app2.btn_close_room.invoke()

        assert _pump(
            tk_root,
            lambda: room_id not in srv_app2.tcp_server.state.active_rooms and not srv_app2.tree_rooms.exists(room_id),
            timeout=5.0,
        )
        assert not any(name in ("chat.peer_disconnected", "server.force_disconnect") for name, _ in peer_a.drain_events())
        assert not any(name in ("chat.peer_disconnected", "server.force_disconnect") for name, _ in peer_b.drain_events())

        # Direct P2P chat STILL works after Tracker metadata closed!
        peer_b.node.send_chat_message(room_id, "Vẫn chat sau khi đóng tín hiệu Tracker", "Cáo Direct", reg_b["userId"])
        assert _pump(
            tk_root,
            lambda: any(m["text"] == "Vẫn chat sau khi đóng tín hiệu Tracker" for m in peer_a.p2p_messages),
            timeout=5.0,
        )
        events = get_recent_server_events(limit=50)
        assert any(e["eventType"] == "TRACKER_METADATA_CLOSED" for e in events)
    finally:
        peer_a.close()
        peer_b.close()
        _shutdown_server_app(tk_root, srv_win2 or srv_win, srv_app2 or srv_app)


def test_e2e_relay_fallback_when_p2p_blocked(e2e_env, tmp_path, tk_root):
    store_file = e2e_env
    srv_win, srv_app, port = _boot_server_app(tk_root, port=0)

    # Create a closed ephemeral TCP port to simulate blocked inbound P2P on Peer A
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tmp_sock:
        tmp_sock.bind(("127.0.0.1", 0))
        dead_port = tmp_sock.getsockname()[1]

    peer_a = _HybridPeer("e2e_rel_a", tmp_path, listen_p2p=False, advertised_p2p_port=dead_port)
    peer_b = _HybridPeer("e2e_rel_b", tmp_path, listen_p2p=True)
    try:
        peer_a.connect_and_register(port, "e2e_rel_a", "Relay A")
        peer_b.connect_and_register(port, "e2e_rel_b", "Relay B")

        t0 = time.perf_counter()
        assert peer_a.tcp.request("chat.queue.join", {"topic": "Relay E2E"})["status"] == "waiting"
        assert peer_b.tcp.request("chat.queue.join", {"topic": "Relay E2E"})["status"] == "matched"

        assert _pump(
            tk_root,
            lambda: (
                peer_a.active_room_id is not None
                and peer_a.transport_mode == "RELAY"
                and peer_b.transport_mode == "RELAY"
                and peer_a.active_room_id in srv_app.tcp_server.state.active_rooms
                and srv_app.tcp_server.state.active_rooms[peer_a.active_room_id].transport_mode == "RELAY"
            ),
            timeout=5.0,
        )
        elapsed = time.perf_counter() - t0
        assert elapsed < 3.5, f"Relay fallback took {elapsed:.2f}s (expected <3.5s)"

        room_id = peer_a.active_room_id
        assert room_id is not None

        # Verify Server UI stats banner & Tab 2 Relay view
        assert _pump(
            tk_root,
            lambda: "Relay Live: 1" in srv_app.stats_var.get() and "P2P Direct: 0" in srv_app.stats_var.get(),
            timeout=5.0,
        )
        room_vals = [str(v) for v in srv_app.tree_rooms.item(room_id, "values")]
        assert any("Relay RAM" in v for v in room_vals)

        srv_app.tree_rooms.selection_set(room_id)
        srv_app._on_room_select()
        tk_root.update()
        assert srv_app.txt_room_log.winfo_manager() == "pack"
        assert srv_app.direct_privacy_card.winfo_manager() == ""
        assert "Đóng phòng Relay" in str(srv_app.btn_close_room.cget("text"))
        assert str(srv_app.ent_intervene.cget("state")) == "normal"

        # Send message via chat.relay.send -> delivered to Peer B and shown in live Server RAM log
        res = peer_a.tcp.request("chat.relay.send", {"roomId": room_id, "text": "Tin nhắn qua Relay khi P2P bị chặn"})
        assert res["message"]["text"] == "Tin nhắn qua Relay khi P2P bị chặn"

        assert _pump(
            tk_root,
            lambda: (
                any(m["text"] == "Tin nhắn qua Relay khi P2P bị chặn" for m in peer_b.relay_messages)
                and "Tin nhắn qua Relay khi P2P bị chặn" in srv_app.txt_room_log.get("1.0", "end")
            ),
            timeout=5.0,
        )

        # Admin intervention works on RELAY room and delivers admin message to peers
        srv_app.ent_intervene.delete(0, "end")
        srv_app.ent_intervene.insert(0, "Admin nhắc nhở phòng Relay")
        srv_app._intervene_selected_room()
        assert _pump(
            tk_root,
            lambda: any(
                m.get("senderRole") == "admin" and "Admin nhắc nhở phòng Relay" in m.get("text", "")
                for m in peer_b.relay_messages
            ),
            timeout=5.0,
        )

        # Leave room -> RAM purged and zero bytes persisted to store.json
        assert peer_a.tcp.request("chat.room.leave")["closed"] is True
        assert _pump(
            tk_root,
            lambda: (
                room_id not in srv_app.tcp_server.state.active_rooms
                and not srv_app.tree_rooms.exists(room_id)
            ),
            timeout=5.0,
        )
        assert srv_app.tcp_server.state.get_room_messages(room_id) == []
        assert "Tin nhắn qua Relay khi P2P bị chặn" not in store_file.read_text(encoding="utf-8")
        assert any(e["eventType"] == "P2P_RELAY_FALLBACK" for e in get_recent_server_events(limit=50))
    finally:
        peer_a.close()
        peer_b.close()
        _shutdown_server_app(tk_root, srv_win, srv_app)


def test_e2e_ai_moderation_and_p2p_report_lockout(e2e_env, tmp_path, tk_root, monkeypatch):
    srv_win, srv_app, port = _boot_server_app(tk_root, port=0)
    peer_a = _HybridPeer("e2e_mod_a", tmp_path, listen_p2p=True)
    peer_b = _HybridPeer("e2e_mod_b", tmp_path, listen_p2p=True)
    try:
        reg_a = peer_a.connect_and_register(port, "e2e_mod_a", "Nạn Nhân A")
        reg_b = peer_b.connect_and_register(port, "e2e_mod_b", "Kẻ Xấu B")
        uid_b = reg_b["userId"]
        saved_tok_b = peer_b.tcp.token

        # 1. Safe post -> APPROVED + SAFE/LOW
        safe_post = peer_a.tcp.request(
            "posts.create",
            {"content": "Hôm nay trời nắng nhẹ rất bình yên", "moodTag": "Bình yên"},
        )["post"]

        # 2. Crisis post -> REJECTED + AI_MOD_CRISIS + SELF_HARM/HIGH
        with pytest.raises(TcpClientError) as exc_crisis:
            peer_a.tcp.request(
                "posts.create",
                {"content": "Mình mệt mỏi quá chỉ muốn tự tử nhảy cầu", "moodTag": "Tuyệt vọng"},
            )
        assert exc_crisis.value.status == 400
        assert "[CRISIS_HOTLINE]" in exc_crisis.value.detail

        # 3. Toxic comment -> REJECTED + AI_COMMENT_REJECTED
        with pytest.raises(TcpClientError) as exc_cmt:
            peer_b.tcp.request(
                "posts.comments.create",
                {"postId": safe_post["id"], "content": "Đồ ngu vcl cút đi"},
            )
        assert exc_cmt.value.status == 400

        # Verify Tab 3 Posts column 'AI Phân loại' & Tab 4 AI Moderation Audit view
        srv_app._refresh_posts_table()
        srv_app._refresh_ai_and_audit_tabs()
        assert _pump(
            tk_root,
            lambda: (
                len(srv_app.tree_posts.get_children()) >= 2
                and len(srv_app.tree_ai_audit.get_children()) >= 3
            ),
            timeout=5.0,
        )
        post_cols = list(srv_app.tree_posts["columns"])
        assert "aiClass" in post_cols
        assert srv_app.tree_posts.heading("aiClass", "text") == "AI Phân loại"
        post_rows = [srv_app.tree_posts.item(iid, "values") for iid in srv_app.tree_posts.get_children()]
        assert any("SAFE / LOW" in [str(v) for v in row] for row in post_rows)
        assert any("SELF_HARM / HIGH" in [str(v) for v in row] for row in post_rows)

        audit_types = {
            srv_app.tree_ai_audit.item(iid, "values")[1]
            for iid in srv_app.tree_ai_audit.get_children()
        }
        assert {"AI_MOD_APPROVED", "AI_MOD_CRISIS", "AI_COMMENT_REJECTED"}.issubset(audit_types)

        # 4. Pair A & B in Direct P2P, exchange abusive message, A submits chat.p2p_report against B
        assert peer_a.tcp.request("chat.queue.join", {"topic": "Report E2E"})["status"] == "waiting"
        assert peer_b.tcp.request("chat.queue.join", {"topic": "Report E2E"})["status"] == "matched"
        assert _pump(
            tk_root,
            lambda: (
                peer_a.active_room_id is not None
                and peer_a.transport_mode == "DIRECT"
                and peer_b.transport_mode == "DIRECT"
                and peer_a.node.is_connected(peer_a.active_room_id)
            ),
            timeout=6.0,
        )
        room_id = peer_a.active_room_id
        assert room_id is not None

        peer_b.node.send_chat_message(room_id, "Chuyển khoản 500k làm nhiệm vụ ngay đi", "Kẻ Xấu B", uid_b)
        assert _pump(
            tk_root,
            lambda: any("500k" in m["text"] for m in peer_a.p2p_messages),
            timeout=5.0,
        )

        rep_res = peer_a.tcp.request(
            "chat.p2p_report",
            {
                "roomId": room_id,
                "targetUserId": uid_b,
                "reason": "Lừa đảo tài chính / Dụ dỗ việc làm",
                "details": "Đối phương dụ chuyển tiền qua P2P Direct",
                "messages": peer_a.p2p_messages[-15:],
            },
        )
        rep_id = rep_res["reportId"]

        assert _pump(
            tk_root,
            lambda: srv_app.tree_reports.exists(rep_id),
            timeout=5.0,
        )
        rep_vals = [str(v) for v in srv_app.tree_reports.item(rep_id, "values")]
        assert any("Chat P2P" in v for v in rep_vals)

        # Select P2P report -> 'Xóa bài vi phạm' is disabled & guarded no-op
        srv_app.tree_reports.selection_set(rep_id)
        srv_app._on_report_select()
        tk_root.update()
        assert str(srv_app.btn_rep_delete_post.cget("state")) == "disabled"

        info_msgs = []
        monkeypatch.setattr(messagebox, "showinfo", lambda title, msg, **kw: info_msgs.append(str(msg)))
        srv_app._resolve_selected_report("RESOLVED", delete_post=True)
        assert any("không có bài viết để xóa" in m for m in info_msgs)
        assert get_post_reports()[0]["status"] == "PENDING"

        # Admin clicks 'Khóa tài khoản' -> resolves report, suspends targetUserId, kicks Peer B, Peer A sees disconnect
        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: True)
        srv_app.btn_rep_suspend.invoke()

        assert _pump(
            tk_root,
            lambda: (
                peer_b.force_disconnect_event is not None
                and peer_b.force_disconnect_event.get("locked") is True
                and not peer_b.tcp.connected
                and len(peer_a.peer_left_events) >= 1
                and get_user_by_id(uid_b)["status"] == "SUSPENDED"
            ),
            timeout=6.0,
        )

        # Suspended Peer B cannot resume TCP session even with prior token (and client wiped its own token)
        assert peer_b.tcp.token is None
        peer_b_retry = _HybridPeer("e2e_mod_b_retry", tmp_path, listen_p2p=False)
        try:
            with pytest.raises(TcpClientError) as exc_locked:
                peer_b_retry.tcp.connect("127.0.0.1", port, token=saved_tok_b)
            assert exc_locked.value.status == 403
        finally:
            peer_b_retry.close()

        # Verify P2P_REPORT_CREATED and REPORT_RESOLVED in Audit logs & report status RESOLVED
        assert _pump(
            tk_root,
            lambda: (
                {"P2P_REPORT_CREATED", "REPORT_RESOLVED"}.issubset(
                    {e["eventType"] for e in get_recent_server_events(limit=80)}
                )
                and any(r["id"] == rep_id and r["status"] == "RESOLVED" for r in get_post_reports())
            ),
            timeout=5.0,
        )
    finally:
        peer_a.close()
        peer_b.close()
        _shutdown_server_app(tk_root, srv_win, srv_app)


def test_server_app_ui_moderation_guards_and_audit_filters(e2e_env, tmp_path, tk_root, monkeypatch):
    from server.models.adminInspectorModel import log_server_event
    from server.models.postInteractionModel import report_p2p_chat, report_post
    from server.models.postModel import create_post
    from server.models.userModel import create_user

    srv_win, srv_app, _port = _boot_server_app(tk_root, port=0)
    try:
        create_user("u_auth_ui", "Tác Giả UI", username="u_auth_ui")
        create_user("u_rep_ui", "Người Báo UI", username="u_rep_ui")
        create_user("u_bad_ui", "Peer Xấu UI", username="u_bad_ui")

        # Legacy post without AI metadata + newly classified post
        create_post("post_legacy_ui", "u_auth_ui", "Buồn bã", "Bài viết cũ trước nâng cấp", status="APPROVED")
        create_post(
            "post_ai_ui",
            "u_auth_ui",
            "Giận dữ",
            "Bài bị từ chối bởi AI",
            status="REJECTED",
            ai_category="PROFANITY",
            ai_severity="MEDIUM",
        )
        rep_post = report_post("rep_post_ui", "post_legacy_ui", "u_rep_ui", "Spam")
        rep_p2p = report_p2p_chat("rep_p2p_ui", "u_rep_ui", "u_bad_ui", "Quấy rối P2P", "Peer Xấu UI: chửi bới")

        log_server_event("AI_MOD_APPROVED", user_id="u_auth_ui", details="Approved post")
        log_server_event("AI_MOD_REJECTED", user_id="u_auth_ui", details="Rejected post")
        log_server_event("AI_MOD_CRISIS", user_id="u_auth_ui", details="Crisis detected")
        log_server_event("AI_COMMENT_REJECTED", user_id="u_bad_ui", details="Rejected comment")
        log_server_event("P2P_REPORT_CREATED", user_id="u_rep_ui", details="P2P report created")

        srv_app._refresh_all_data()
        assert _pump(
            tk_root,
            lambda: (
                srv_app.tree_posts.exists("post_legacy_ui")
                and srv_app.tree_posts.exists("post_ai_ui")
                and srv_app.tree_reports.exists(rep_post["id"])
                and srv_app.tree_reports.exists(rep_p2p["id"])
                and len(srv_app.tree_ai_audit.get_children()) >= 5
            ),
            timeout=5.0,
        )

        # Legacy post shows '-' and AI post shows 'PROFANITY / MEDIUM'
        legacy_vals = [str(v) for v in srv_app.tree_posts.item("post_legacy_ui", "values")]
        ai_vals = [str(v) for v in srv_app.tree_posts.item("post_ai_ui", "values")]
        assert legacy_vals[5] == "-"
        assert ai_vals[5] == "PROFANITY / MEDIUM"

        srv_app.tree_posts.selection_set("post_ai_ui")
        srv_app._on_post_select()
        assert "AI Phân loại: PROFANITY / MEDIUM" in srv_app.txt_post_detail.get("1.0", "end")

        # Report table distinguishes POST vs P2P_CHAT and toggles 'Xóa bài vi phạm' button state
        assert srv_app.tree_reports.item(rep_post["id"], "values")[1] == "📝 Bài viết"
        assert srv_app.tree_reports.item(rep_p2p["id"], "values")[1] == "💬 Chat P2P"

        srv_app.tree_reports.selection_set(rep_post["id"])
        srv_app._on_report_select()
        assert str(srv_app.btn_rep_delete_post.cget("state")) == "normal"

        srv_app.tree_reports.selection_set(rep_p2p["id"])
        srv_app._on_report_select()
        assert str(srv_app.btn_rep_delete_post.cget("state")) == "disabled"

        # Tab 4 AI Moderation Audit filter narrows cleanly by exact event type
        for ev_type in ("AI_MOD_APPROVED", "AI_MOD_REJECTED", "AI_MOD_CRISIS", "AI_COMMENT_REJECTED", "P2P_REPORT_CREATED"):
            srv_app.ai_audit_flt.set(ev_type)
            srv_app._render_ai_audit_table()
            children = srv_app.tree_ai_audit.get_children()
            assert len(children) >= 1
            assert all(srv_app.tree_ai_audit.item(cid, "values")[1] == ev_type for cid in children)
    finally:
        _shutdown_server_app(tk_root, srv_win, srv_app)


def test_deleted_post_report_stays_classified_as_post_and_guards_delete(e2e_env, tk_root, monkeypatch):
    """A POST report whose postId became None (MySQL ON DELETE SET NULL) remains classified as POST."""
    from server.models.postInteractionModel import report_post
    from server.models.postModel import create_post, delete_post
    from server.models.userModel import create_user

    srv_win, srv_app, _port = _boot_server_app(tk_root, port=0)
    try:
        create_user("u_auth_del", "Tác Giả Cũ", username="u_auth_del")
        create_user("u_rep_del", "Người Báo Cũ", username="u_rep_del")
        create_post("post_will_del", "u_auth_del", "Lo âu", "Nội dung bài cũ đã xóa", status="APPROVED")
        rep = report_post("rep_del_post", "post_will_del", "u_rep_del", "Spam", details="Bài đã bị xóa trước đó")

        # Simulate MySQL FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE SET NULL with preserved snapshot
        delete_post("post_will_del")
        store = db.get_local_store()
        key = "postReports" if "postReports" in store else "post_reports"
        stored_rep = next(r for r in store[key] if r["id"] == rep["id"])
        stored_rep["postId"] = None
        stored_rep["post_id"] = None
        stored_rep["postSnapshot"] = "Nội dung bài cũ đã xóa"
        stored_rep["post_snapshot"] = "Nội dung bài cũ đã xóa"
        stored_rep["reportType"] = "POST"
        stored_rep["report_type"] = "POST"
        db.save_local_store(store)

        # Filtering specifically by '📝 Bài viết' MUST still include this report
        srv_app.rep_type_flt.set("📝 Bài viết")
        srv_app._refresh_reports_table()
        assert _pump(
            tk_root,
            lambda: srv_app.tree_reports.exists(rep["id"]),
            timeout=5.0,
        )

        assert srv_app.tree_reports.item(rep["id"], "values")[1] == "📝 Bài viết"

        srv_app.tree_reports.selection_set(rep["id"])
        srv_app._on_report_select()

        # Cannot delete an already-deleted post, and detail pane must show post snapshot (not P2P chat evidence)
        assert str(srv_app.btn_rep_delete_post.cget("state")) == "disabled"
        detail_txt = srv_app.txt_report_detail.get("1.0", "end")
        assert "CHỨNG CỨ CHAT P2P ĐÍNH KÈM" not in detail_txt
        assert "NỘI DUNG BÀI VIẾT BỊ BÁO CÁO" in detail_txt
        assert "Nội dung bài cũ đã xóa" in detail_txt

        # Direct call to _resolve_selected_report(..., delete_post=True) must safely no-op with clear info dialog
        info_calls = []
        monkeypatch.setattr(messagebox, "showinfo", lambda title, msg, **kw: info_calls.append((title, msg)))
        monkeypatch.setattr(
            messagebox,
            "askyesno",
            lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("Should not confirm deleted post")),
        )
        srv_app._resolve_selected_report("RESOLVED", delete_post=True)

        assert info_calls == [("Không áp dụng", "Bài viết liên quan đến báo cáo này đã bị xóa trước đó.")]
        reports_now = get_post_reports()
        assert any(r["id"] == rep["id"] and r["status"] == "PENDING" for r in reports_now)
    finally:
        _shutdown_server_app(tk_root, srv_win, srv_app)

