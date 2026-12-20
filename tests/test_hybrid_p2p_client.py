import copy
import time
import tkinter as tk
from tkinter import messagebox
import pytest

from server.config import db
from server.models.postInteractionModel import get_post_reports
from server.services import aiModerationService, geminiClient


@pytest.fixture
def hybrid_ui_env(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(copy.deepcopy(db.INITIAL_LOCAL_STORE))
    monkeypatch.setattr(geminiClient, "is_ai_configured", False)
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    return store_file


def _pump(tk_root, pred, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        tk_root.update()
        if pred():
            return True
        time.sleep(0.03)
    return pred()


def _collect_widget_texts(widget) -> list[str]:
    texts: list[str] = []
    for child in widget.winfo_children():
        try:
            txt = child.cget("text")
            if txt:
                texts.append(str(txt))
        except Exception:
            pass
        texts.extend(_collect_widget_texts(child))
    return texts


def _boot_server_and_clients(tk_root, tmp_path, count=2, server_port=0):
    from desktop.client_app import HeliClientApp
    from desktop.server_app import HeliServerApp

    srv_win = tk.Toplevel(tk_root)
    srv_win.withdraw()
    srv_app = HeliServerApp(srv_win, auto_start=False, default_host="127.0.0.1", default_port=server_port)
    srv_app.start_server()
    assert _pump(tk_root, lambda: srv_app.tcp_server.running, timeout=5.0)
    port = srv_app.tcp_server.bound_port

    cli_wins = []
    clients = []
    for idx in range(count):
        cwin = tk.Toplevel(tk_root)
        cwin.withdraw()
        cli = HeliClientApp(
            cwin,
            session_file=tmp_path / f"cli_{idx}.json",
            cache_dir=tmp_path / f"cache_{idx}",
            auto_resume=False,
        )
        cli.host_var.set("127.0.0.1")
        cli.port_var.set(str(port))
        cli.connect_to_server()
        assert _pump(tk_root, lambda c=cli: c.tcp.connected, timeout=5.0)
        cli.start_guest_session(show_popup=False)
        assert _pump(tk_root, lambda c=cli: c.current_user is not None, timeout=5.0)
        cli_wins.append(cwin)
        clients.append(cli)

    return srv_win, srv_app, port, cli_wins, clients


def _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients):
    for cli in clients:
        try:
            cli.shutdown()
        except Exception:
            pass
    if srv_app is not None:
        try:
            srv_app.shutdown()
        except Exception:
            pass
    try:
        tk_root.update_idletasks()
    except Exception:
        pass
    for cwin in cli_wins:
        try:
            cwin.destroy()
        except Exception:
            pass
    if srv_win is not None:
        try:
            srv_win.destroy()
        except Exception:
            pass


def _match_pair_direct(tk_root, cli_a, cli_b):
    cli_a.switch_view("chat")
    cli_b.switch_view("chat")
    tk_root.update()
    cli_a._toggle_queue()
    assert _pump(tk_root, lambda: cli_a.in_queue, timeout=3.0)
    cli_b._toggle_queue()

    assert _pump(
        tk_root,
        lambda: (
            cli_a.chat_mode == "peer"
            and cli_b.chat_mode == "peer"
            and cli_a.p2p_transport_mode == "DIRECT"
            and cli_b.p2p_transport_mode == "DIRECT"
            and cli_a.active_room_id is not None
            and cli_a.active_room_id == cli_b.active_room_id
            and cli_a.p2p_node.is_connected(cli_a.active_room_id)
            and cli_b.p2p_node.is_connected(cli_b.active_room_id)
        ),
        timeout=6.0,
    )
    return cli_a.active_room_id


def test_client_peer_closed_readonly_allows_report_and_wipes_on_exit(hybrid_ui_env, tmp_path, tk_root):
    store_file = hybrid_ui_env
    srv_win = None
    srv_app = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, _port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=2)
        cli_a, cli_b = clients

        assert cli_a.p2p_node.listen_port > 0
        assert cli_b.p2p_node.listen_port > 0

        room_id = _match_pair_direct(tk_root, cli_a, cli_b)
        assert "P2P Direct" in cli_a.p2p_badge_var.get()
        assert "P2P Direct" in cli_b.p2p_badge_var.get()

        # Exchange direct 1-1 message (0 bytes retained on Server or disk)
        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "Tin nhắn xúc phạm P2P")
        cli_a._send_chat_message()

        assert _pump(
            tk_root,
            lambda: any("Tin nhắn xúc phạm P2P" in m.get("text", "") for m in cli_b.chat_messages),
            timeout=5.0,
        )
        srv_room = srv_app.tcp_server.state.active_rooms.get(room_id)
        assert srv_room is not None
        assert srv_room.messages == []
        assert "Tin nhắn xúc phạm P2P" not in store_file.read_text(encoding="utf-8")

        # Trigger cli_a._leave_chat() -> cli_b enters read-only post-leave RAM state
        cli_a._leave_chat()
        assert _pump(tk_root, lambda: cli_b.chat_mode == "peer_closed", timeout=5.0)
        assert any("Tin nhắn xúc phạm P2P" in m.get("text", "") for m in cli_b.chat_messages)
        assert str(cli_b.ent_chat.cget("state")) == "disabled"
        assert str(cli_b.btn_chat_send.cget("state")) == "disabled"
        assert cli_b.btn_report_p2p.winfo_manager() == "pack"
        assert cli_b.btn_dismiss_closed.winfo_manager() == "pack"

        # Report remains functional while read-only RAM buffer is active
        rep = cli_b.tcp.request("chat.p2p_report", {
            "roomId": cli_b.closed_room_meta["roomId"],
            "targetUserId": cli_b.closed_room_meta["peerUserId"],
            "reason": "Quấy rối qua P2P",
            "messages": cli_b.chat_messages[-15:],
        })
        assert rep["reportId"]
        rows = get_post_reports()
        assert any(
            r["reportType"] == "P2P_CHAT"
            and "Tin nhắn xúc phạm P2P" in (r.get("postSnapshot") or r.get("post_content") or "")
            for r in rows
        )

        # Explicit close clears Client RAM completely and resets chat state
        cli_b._dismiss_closed_peer_chat()
        assert cli_b.chat_mode is None
        assert cli_b.chat_messages == []
        assert cli_b.closed_room_meta is None
        assert str(cli_b.ent_chat.cget("state")) == "normal"

        # Re-match directly, then simulate Tracker shutdown (stop_server()) during active DIRECT session
        room_id2 = _match_pair_direct(tk_root, cli_a, cli_b)
        assert cli_a.p2p_node.is_connected(room_id2)
        srv_app.stop_server()
        assert _pump(tk_root, lambda: "Mất kết nối" in cli_a.conn_status_var.get(), timeout=6.0)
        assert cli_a.chat_mode == "peer" and cli_a.p2p_node.is_connected(room_id2)
        assert "Tracker Offline" in cli_a.p2p_badge_var.get()

        # Direct P2P chat continues working even with Tracker offline
        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "P2P vẫn sống khi Tracker tắt")
        cli_a._send_chat_message()
        assert _pump(
            tk_root,
            lambda: any("P2P vẫn sống khi Tracker tắt" in m.get("text", "") for m in cli_b.chat_messages),
            timeout=5.0,
        )
    finally:
        _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients)


def test_tracker_reconnect_syncs_direct_room_and_clears_relay_only(hybrid_ui_env, tmp_path, tk_root):
    from desktop.server_app import HeliServerApp

    srv_win = None
    srv_app = None
    srv_win2 = None
    srv_app2 = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=2)
        cli_a, cli_b = clients
        room_id = _match_pair_direct(tk_root, cli_a, cli_b)

        # Shutdown first Tracker
        srv_app.stop_server()
        assert _pump(tk_root, lambda: not srv_app.tcp_server.running, timeout=5.0)
        assert _pump(tk_root, lambda: not cli_a.tcp.connected and not cli_b.tcp.connected, timeout=5.0)
        srv_app.shutdown()
        srv_app = None

        # Start replacement Tracker on the SAME port -> clients auto-reconnect & sync DIRECT room
        srv_win2 = tk.Toplevel(tk_root)
        srv_win2.withdraw()
        srv_app2 = HeliServerApp(srv_win2, auto_start=False, default_host="127.0.0.1", default_port=port)
        srv_app2.start_server()
        assert _pump(tk_root, lambda: srv_app2.tcp_server.running, timeout=5.0)

        assert _pump(
            tk_root,
            lambda: (
                cli_a.tcp.connected
                and cli_b.tcp.connected
                and room_id in srv_app2.tcp_server.state.active_rooms
                and len(srv_app2.tcp_server.state.active_rooms[room_id].conn_ids) == 2
            ),
            timeout=10.0,
        )
        assert cli_a.chat_mode == "peer"
        assert cli_a.active_room_id == room_id
        assert cli_a.p2p_node.is_connected(room_id)
        assert srv_app2.tcp_server.state.active_rooms[room_id].transport_mode == "DIRECT"
        assert "Tracker Offline" not in cli_a.p2p_badge_var.get()

        # Verify RELAY room is still cleared on client.reconnected
        cli_b._leave_chat()
        assert _pump(tk_root, lambda: cli_a.chat_mode == "peer_closed", timeout=5.0)
        cli_a._dismiss_closed_peer_chat()

        cli_a.chat_mode = "peer"
        cli_a.active_room_id = "relay_room_1"
        cli_a.p2p_transport_mode = "RELAY"
        cli_a.chat_messages = [{"sender": "Bạn", "senderRole": "me", "text": "Relay temp"}]
        cli_a._handle_server_event("client.reconnected", {"resumed": True})
        assert cli_a.active_room_id is None
        assert cli_a.chat_mode is None
        assert cli_a.chat_messages == []
    finally:
        _teardown_apps(tk_root, srv_win2 or srv_win, srv_app2 or srv_app, cli_wins, clients)
        if srv_win is not None and srv_win2 is not None:
            try:
                srv_win.destroy()
            except Exception:
                pass


def test_direct_local_safety_shield_and_fallback_to_relay(hybrid_ui_env, tmp_path, tk_root, monkeypatch):
    srv_win = None
    srv_app = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, _port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=2)
        cli_a, cli_b = clients
        room_id = _match_pair_direct(tk_root, cli_a, cli_b)

        # Ensure Server relay or ai.safety_shield is never called for DIRECT local Safety Shield
        orig_req = cli_b.tcp.request
        called_actions = []

        def _spy_req(action, payload=None, timeout=15.0, skip_token_sync=False):
            called_actions.append(action)
            return orig_req(action, payload, timeout=timeout, skip_token_sync=skip_token_sync)

        monkeypatch.setattr(cli_b.tcp, "request", _spy_req)

        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "Sang campuchia việc nhẹ lương cao bao xe nhé")
        cli_a._send_chat_message()

        assert _pump(
            tk_root,
            lambda: (
                any("campuchia" in m.get("text", "").lower() for m in cli_b.chat_messages)
                and cli_b.safety_banner.winfo_manager() == "pack"
            ),
            timeout=5.0,
        )
        banner_txt = str(cli_b.lbl_safety_banner.cget("text"))
        assert "DANGER" in banner_txt
        assert "111" in banner_txt and "1900 6006" in banner_txt
        assert "ai.safety_shield" not in called_actions
        assert "chat.relay.send" not in called_actions

        # Leave and test immediate Relay fallback via p2pFallbackImmediate
        cli_a._leave_chat()
        assert _pump(tk_root, lambda: cli_b.chat_mode == "peer_closed", timeout=5.0)
        cli_b._dismiss_closed_peer_chat()

        # Simulate peer with p2p_node stopped / unreachable -> fallback to RELAY
        cli_b.p2p_node.stop()
        cli_b.tcp.set_p2p_endpoint(0, None)
        cli_a.p2p_node.stop()
        cli_a.tcp.set_p2p_endpoint(0, None)

        cli_a.switch_view("chat")
        cli_b.switch_view("chat")
        cli_a._toggle_queue()
        assert _pump(tk_root, lambda: cli_a.in_queue, timeout=3.0)
        cli_b._toggle_queue()

        assert _pump(
            tk_root,
            lambda: (
                cli_a.chat_mode == "peer"
                and cli_b.chat_mode == "peer"
                and cli_a.p2p_transport_mode == "RELAY"
                and cli_b.p2p_transport_mode == "RELAY"
            ),
            timeout=5.0,
        )
        assert "P2P Relay" in cli_a.p2p_badge_var.get()

        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "Tin nhắn qua Relay fallback")
        cli_a._send_chat_message()
        assert _pump(
            tk_root,
            lambda: any("Tin nhắn qua Relay fallback" in m.get("text", "") for m in cli_b.chat_messages),
            timeout=5.0,
        )
    finally:
        _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients)


def test_force_disconnect_closes_p2p_and_dialogs_handle_crisis_and_p2p_report(
    hybrid_ui_env, tmp_path, tk_root, monkeypatch
):
    from desktop.client_dialogs import open_report_p2p_dialog, show_ai_moderation_or_crisis_dialog

    srv_win = None
    srv_app = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, _port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=2)
        cli_a, cli_b = clients

        # Test crisis dialog & non-crisis moderation dialog
        crisis_win = show_ai_moderation_or_crisis_dialog(
            tk_root,
            "[CRISIS_HOTLINE] Hệ thống phát hiện dấu hiệu tự hại. Liên hệ 111 hoặc 1900 6006.",
        )
        tk_root.update()
        crisis_texts = "\n".join(_collect_widget_texts(crisis_win))
        assert "111" in crisis_texts
        assert "1900 6006" in crisis_texts
        crisis_win.destroy()

        mod_win = show_ai_moderation_or_crisis_dialog(
            tk_root,
            "Nội dung chứa ngôn từ công kích không phù hợp.",
        )
        tk_root.update()
        mod_texts = "\n".join(_collect_widget_texts(mod_win))
        assert "ngôn từ công kích" in mod_texts
        mod_win.destroy()

        # Match A <-> B directly, test open_report_p2p_dialog and force_disconnect cleanup
        room_id = _match_pair_direct(tk_root, cli_a, cli_b)
        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "Bằng chứng P2P từ dialog")
        cli_a._send_chat_message()
        assert _pump(
            tk_root,
            lambda: any("Bằng chứng P2P từ dialog" in m.get("text", "") for m in cli_b.chat_messages),
            timeout=5.0,
        )

        # Suppress messagebox during force_disconnect & dialog submission checks
        monkeypatch.setattr(messagebox, "showwarning", lambda *a, **kw: None)
        monkeypatch.setattr(messagebox, "showinfo", lambda *a, **kw: None)

        # Kick A from Server -> A's p2p_node closes room immediately and B transitions to peer_closed
        cid_a = srv_app.tcp_server.state.get_conn_id_by_user(cli_a.current_user["userId"])
        srv_app._run_async(srv_app.tcp_server.kick_connection(cid_a, "Vi phạm test", locked=True))
        assert _pump(tk_root, lambda: cli_a.current_user is None and not cli_a.p2p_node.is_connected(), timeout=5.0)
        assert _pump(tk_root, lambda: cli_b.chat_mode == "peer_closed", timeout=5.0)

        submitted = {}
        rep_win = open_report_p2p_dialog(
            cli_wins[1],
            cli_b.tcp,
            cli_b._run_bg,
            cli_b.closed_room_meta["roomId"],
            cli_b.closed_room_meta["peerUserId"],
            cli_b.closed_room_meta["peerName"],
            list(cli_b.chat_messages),
            on_submitted=lambda res: submitted.update(res),
        )
        tk_root.update()
        rep_win._submit_report()
        assert _pump(tk_root, lambda: bool(submitted.get("reportId")), timeout=5.0)
    finally:
        _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients)


def test_seeker_request_respond_p2p_and_dismiss_via_navigation(hybrid_ui_env, tmp_path, tk_root, monkeypatch):
    srv_win = None
    srv_app = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, _port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=2)
        cli_a, cli_b = clients

        cli_a.switch_view("chat")
        cli_b.switch_view("chat")
        tk_root.update()

        # Seeker registration sends p2pListenPort without leaking raw IP in chat.seekers.list
        cli_a._toggle_seeker()
        assert _pump(tk_root, lambda: cli_a.is_seeker_active, timeout=3.0)

        listed = cli_b.tcp.request("chat.seekers.list")
        seeker_a = next(s for s in listed["seekers"] if s.get("userId") == cli_a.current_user["userId"])
        assert seeker_a["p2pReady"] is True
        for forbidden in ("ip", "port", "p2pPort", "p2pLocalIp", "peerEndpoints"):
            assert forbidden not in seeker_a

        monkeypatch.setattr(messagebox, "askyesno", lambda *a, **kw: True)
        cli_b._request_peer_chat(seeker_a["connId"])

        assert _pump(
            tk_root,
            lambda: (
                cli_a.chat_mode == "peer"
                and cli_b.chat_mode == "peer"
                and cli_a.p2p_transport_mode == "DIRECT"
                and cli_b.p2p_transport_mode == "DIRECT"
                and cli_a.p2p_node.is_connected(cli_a.active_room_id)
            ),
            timeout=6.0,
        )

        cli_a.ent_chat.delete(0, "end")
        cli_a.ent_chat.insert(0, "Xin chào qua Seeker P2P")
        cli_a._send_chat_message()
        assert _pump(
            tk_root,
            lambda: any("Xin chào qua Seeker P2P" in m.get("text", "") for m in cli_b.chat_messages),
            timeout=5.0,
        )

        cli_a._leave_chat()
        assert _pump(tk_root, lambda: cli_b.chat_mode == "peer_closed", timeout=5.0)

        # Switching view away from chat wipes read-only peer_closed RAM cleanly
        cli_b.switch_view("feed")
        assert cli_b.chat_mode is None
        assert cli_b.chat_messages == []
        assert cli_b.closed_room_meta is None
    finally:
        _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients)


def test_composer_and_comment_dialogs_wire_crisis_moderation_popup(hybrid_ui_env, tmp_path, tk_root, monkeypatch):
    from desktop import client_dialogs

    srv_win = None
    srv_app = None
    cli_wins = []
    clients = []
    try:
        srv_win, srv_app, _port, cli_wins, clients = _boot_server_and_clients(tk_root, tmp_path, count=1)
        cli = clients[0]

        safe_post = cli.tcp.request("posts.create", {"content": "Hôm nay trời rất dịu êm", "moodTag": "Bình yên"})["post"]

        captured_errors = []
        orig_dialog = client_dialogs.show_ai_moderation_or_crisis_dialog

        def _spy_dialog(parent, error_msg, title="Nội dung chưa được duyệt"):
            captured_errors.append(str(error_msg))
            win = orig_dialog(parent, error_msg, title=title)
            win.destroy()
            return win

        monkeypatch.setattr(client_dialogs, "show_ai_moderation_or_crisis_dialog", _spy_dialog)

        # 1. Post composer crisis rejection triggers crisis dialog
        client_dialogs.open_post_composer_dialog(cli_wins[0], cli.tcp, cli._run_bg)
        tk_root.update()
        comp_win = next(w for w in cli_wins[0].winfo_children() if isinstance(w, tk.Toplevel))

        def _find_widget(parent, cls):
            for ch in parent.winfo_children():
                if isinstance(ch, cls):
                    return ch
                found = _find_widget(ch, cls)
                if found is not None:
                    return found
            return None

        from tkinter import ttk
        txt_box = _find_widget(comp_win, tk.Text)
        assert txt_box is not None
        txt_box.insert("1.0", "Mình tuyệt vọng quá muốn tự tử cho xong")

        def _find_button_by_text(parent, needle):
            for ch in parent.winfo_children():
                if isinstance(ch, ttk.Button) and needle in str(ch.cget("text")):
                    return ch
                found = _find_button_by_text(ch, needle)
                if found is not None:
                    return found
            return None

        submit_btn = _find_button_by_text(comp_win, "Chia sẻ tâm sự")
        assert submit_btn is not None
        submit_btn.invoke()
        assert _pump(tk_root, lambda: len(captured_errors) == 1, timeout=5.0)
        assert "[CRISIS_HOTLINE]" in captured_errors[0]
        assert "111" in captured_errors[0] and "1900 6006" in captured_errors[0]
        comp_win.destroy()

        # 2. Comment dialog toxic rejection triggers AI moderation dialog
        client_dialogs.open_post_comments_dialog(
            cli_wins[0],
            cli.tcp,
            cli._run_bg,
            safe_post["id"],
            cli.current_user["userId"],
        )
        assert _pump(
            tk_root,
            lambda: any(
                isinstance(w, tk.Toplevel) and _find_button_by_text(w, "Gửi") is not None
                for w in cli_wins[0].winfo_children()
            ),
            timeout=5.0,
        )
        cmt_win = next(w for w in cli_wins[0].winfo_children() if isinstance(w, tk.Toplevel))
        ent_cmt = _find_widget(cmt_win, ttk.Entry)
        send_btn = _find_button_by_text(cmt_win, "Gửi")
        assert ent_cmt is not None and send_btn is not None
        ent_cmt.insert(0, "Đồ ngu vcl")
        send_btn.invoke()
        assert _pump(tk_root, lambda: len(captured_errors) == 2, timeout=5.0)
        cmt_win.destroy()
    finally:
        _teardown_apps(tk_root, srv_win, srv_app, cli_wins, clients)


def test_on_tcp_event_host_fifo_order_preserves_immediate_inbound_p2p_message(hybrid_ui_env, tmp_path, tk_root, monkeypatch):
    from desktop.client_app import HeliClientApp

    cwin = tk.Toplevel(tk_root)
    cwin.withdraw()
    cli = None
    try:
        cli = HeliClientApp(
            cwin,
            session_file=tmp_path / "cli_fifo.json",
            cache_dir=tmp_path / "cache_fifo",
            auto_resume=False,
        )
        cli._enter_workspace({"userId": "u1", "anonymousName": "Chủ Nhà"})
        cli.switch_view("chat")
        cli._drain_ui_queue()
        tk_root.update()

        room_id = "room_race_fifo"
        orig_prepare = cli.p2p_node.prepare_host_session
        observed = {"match_queued_before_prepare": False}

        def _hook_prepare(rid, secret, timeout=3.5):
            # chat.match_found MUST already be queued before prepare_host_session exposes the session
            observed["match_queued_before_prepare"] = not cli._ui_queue.empty()
            orig_prepare(rid, secret, timeout=timeout)
            # Simulate immediate inbound P2P handshake + message arriving from remote initiator before _on_tcp_event returns
            cli._enqueue_p2p_event(
                "p2p.status",
                {"roomId": rid, "status": "CONNECTED", "detail": "127.0.0.1:55555"},
            )
            cli._enqueue_p2p_event(
                "p2p.message",
                {
                    "roomId": rid,
                    "message": {
                        "id": "m_early_1",
                        "roomId": rid,
                        "senderId": "peer_u2",
                        "sender": "Peer Nhanh",
                        "text": "Tin đến ngay lập tức",
                        "timestamp": 1700000000000,
                    },
                },
            )

        monkeypatch.setattr(cli.p2p_node, "prepare_host_session", _hook_prepare)

        cli._on_tcp_event(
            "chat.match_found",
            {
                "roomId": room_id,
                "role": "peer",
                "p2pRole": "host",
                "p2pSecret": "a" * 64,
                "peerEndpoints": [],
                "peerUserId": "peer_u2",
                "peerName": "Peer Nhanh",
                "topic": "Tâm sự",
                "isMockPeer": False,
                "p2pFallbackImmediate": False,
            },
        )
        cli._drain_ui_queue()

        assert observed["match_queued_before_prepare"] is True
        assert cli.chat_mode == "peer"
        assert cli.active_room_id == room_id
        assert any(m.get("text") == "Tin đến ngay lập tức" for m in cli.chat_messages)
    finally:
        if cli is not None:
            cli.shutdown()
        try:
            cwin.destroy()
        except Exception:
            pass
