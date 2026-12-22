from __future__ import annotations

import datetime
import queue
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any, Callable, Optional

from client.dialogs import (
    MOOD_TAGS,
    open_avatar_picker_dialog,
    open_post_comments_dialog,
    open_post_composer_dialog,
    open_report_p2p_dialog,
    open_report_post_dialog,
    show_ai_moderation_or_crisis_dialog,
    show_recovery_code_dialog,
)
from client.p2p_node import HeliPeerNode, detect_local_lan_ip
from client.tcp_client import HeliTcpClient
from shared.assets import load_pil_image, pil_to_photo_image
from shared.safety_heuristic import heuristic_risk_analysis
from shared.theme import (
    COLORS,
    FONTS,
    ScrollableFrame,
    apply_ttk_theme,
    bind_tk_lifecycle_cleanup,
    center_window,
    drain_queue_quiet,
    enable_dpi_awareness,
    make_badge,
    make_card,
    make_pill_button,
)

GROUNDING_ITEMS = [
    ("5 thứ bạn đang NHÌN thấy xung quanh", "👀"),
    ("4 thứ bạn có thể CHẠM vào ngay lúc này", "✋"),
    ("3 âm thanh bạn đang NGHE thấy", "👂"),
    ("2 mùi hương dịu nhẹ bạn NGỬI thấy", "🌿"),
    ("1 điều tích cực bạn CẢM NHẬN về bản thân", "💛"),
]


class HeliClientApp:
    """HELI Client Desktop application communicating strictly over HELI-TCP/1.0."""

    def __init__(
        self,
        root: tk.Tk | tk.Toplevel,
        session_file: Optional[Path] = None,
        cache_dir: Optional[Path] = None,
        auto_resume: bool = True,
    ) -> None:
        self.root = root
        self.root.title("HELI — Chia sẻ Tâm sự & Hỗ trợ Tâm lý (TCP Desktop)")
        self.root.configure(bg=COLORS["bg_app"])
        apply_ttk_theme(self.root)

        self._ui_queue: queue.Queue = queue.Queue()
        self._executor = ThreadPoolExecutor(max_workers=4)
        self._shutting_down = False
        self._after_id: Optional[str] = None

        self.p2p_local_ip: Optional[str] = detect_local_lan_ip()
        self.p2p_node = HeliPeerNode(
            on_message=lambda room_id, msg: self._enqueue_p2p_event("p2p.message", {"roomId": room_id, "message": msg}),
            on_typing=lambda room_id, is_typing, sender: self._enqueue_p2p_event("p2p.typing", {"roomId": room_id, "isTyping": is_typing, "sender": sender}),
            on_peer_left=lambda room_id, reason: self._enqueue_p2p_event("p2p.leave", {"roomId": room_id, "reason": reason}),
            on_status_change=lambda room_id, status, detail: self._enqueue_p2p_event("p2p.status", {"roomId": room_id, "status": status, "detail": detail}),
            bind_host="0.0.0.0",
            bind_port=0,
        )
        try:
            self.p2p_node.start()
        except OSError:
            pass

        self.tcp = HeliTcpClient(session_file=session_file, cache_dir=cache_dir)
        self.tcp.set_p2p_endpoint(self.p2p_node.listen_port, self.p2p_local_ip)
        self.tcp.set_event_callback(self._on_tcp_event)
        self.tcp.set_status_callback(lambda st: self._ui_queue.put(("status", {"status": st})))

        saved = self.tcp.load_session()
        self.host_var = tk.StringVar(master=self.root, value=saved["host"])
        self.port_var = tk.StringVar(master=self.root, value=str(saved["port"]))
        self.conn_status_var = tk.StringVar(master=self.root, value="Chưa kết nối TCP")

        self.current_user: Optional[dict[str, Any]] = None
        self.current_view: str = "feed"
        self.unread_count: int = 0

        # Feed state
        self.feed_page: int = 1
        self.feed_total_pages: int = 1
        self.feed_mood_var = tk.StringVar(master=self.root, value="Tất cả")
        self.feed_kw_var = tk.StringVar(master=self.root, value="")
        self._photo_cache: dict[Any, Any] = {}
        self._photo_refs: list[Any] = []

        # Chat state (RAM-only for 1-to-1; persisted for AI)
        self.chat_mode: Optional[str] = None  # "peer" | "peer_closed" | "ai"
        self.active_room_id: Optional[str] = None
        self.active_mock_id: Optional[str] = None
        self.active_peer_name: str = ""
        self.active_peer_user_id: Optional[str] = None
        self.active_topic: str = ""
        self.p2p_transport_mode: Optional[str] = None  # "DIRECT" | "RELAY" | "NEGOTIATING"
        self.p2p_remote_endpoint: Optional[str] = None
        self.closed_room_meta: Optional[dict[str, Any]] = None
        self.p2p_badge_var = tk.StringVar(master=self.root, value="")
        self._p2p_handshake_gen: int = 0
        self._p2p_host_events: dict[str, threading.Event] = {}
        self._p2p_prepared_lock = threading.Lock()
        self._p2p_prepared_rooms: set[str] = set()
        self._p2p_typing_sent: bool = False
        self._active_safety_alert: Optional[tuple[str, str, bool]] = None
        self.chat_messages: list[dict[str, Any]] = []
        self.is_seeker_active: bool = False
        self.in_queue: bool = False

        # Relax state
        self._breath_running = False
        self._breath_after_id: Optional[str] = None
        self._breath_tick = 0

        self._container = tk.Frame(self.root, bg=COLORS["bg_app"])
        self._container.pack(fill="both", expand=True)

        self._build_auth_gate()
        self._after_id = self.root.after(80, self._drain_ui_queue)
        bind_tk_lifecycle_cleanup(self.root, self)

        if auto_resume and saved.get("token"):
            self.root.after(200, lambda: self.connect_to_server(resume_token=saved["token"]))

    # ---- THREADING & UI QUEUE ----
    def _with_p2p_endpoint(self, payload: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        port = int(self.p2p_node.listen_port or 0)
        self.tcp.set_p2p_endpoint(port, self.p2p_local_ip)
        out = dict(payload or {})
        out["p2pListenPort"] = port
        if self.p2p_local_ip:
            out["p2pLocalIp"] = self.p2p_local_ip
        return out

    def _enqueue_p2p_event(self, kind_name: str, data: dict[str, Any]) -> None:
        if not self._shutting_down:
            self._ui_queue.put(("p2p", {"name": kind_name, "data": data}))

    def _on_tcp_event(self, name: str, data: dict[str, Any]) -> None:
        if self._shutting_down:
            return
        # Enqueue TCP event first so chat.match_found precedes any inbound p2p.* events in _ui_queue FIFO order.
        self._ui_queue.put(("event", {"name": name, "data": data}))
        if (
            name == "chat.match_found"
            and isinstance(data, dict)
            and not data.get("isMockPeer")
            and not data.get("p2pFallbackImmediate")
            and data.get("p2pRole") == "host"
            and data.get("roomId")
            and data.get("p2pSecret")
        ):
            rid = str(data["roomId"])
            with self._p2p_prepared_lock:
                already = rid in self._p2p_prepared_rooms
                if not already:
                    self._p2p_prepared_rooms.add(rid)
            if not already:
                try:
                    self.p2p_node.prepare_host_session(rid, str(data["p2pSecret"]), timeout=4.0)
                except Exception:
                    pass

    def _run_bg(self, fn: Callable[[], Any], on_done: Optional[Callable[[Any, Optional[Exception]], None]] = None) -> None:
        if self._shutting_down:
            return

        def _task():
            try:
                res = fn()
                if not self._shutting_down:
                    self._ui_queue.put(("cb", {"fn": on_done, "res": res, "err": None}))
            except Exception as exc:
                if not self._shutting_down:
                    self._ui_queue.put(("cb", {"fn": on_done, "res": None, "err": exc}))

        self._executor.submit(_task)

    def _drain_ui_queue(self) -> None:
        if self._shutting_down:
            return
        try:
            while True:
                kind, payload = self._ui_queue.get_nowait()
                if kind == "cb":
                    fn = payload["fn"]
                    if fn:
                        try:
                            fn(payload["res"], payload["err"])
                        except Exception:
                            pass
                elif kind == "status":
                    self._handle_conn_status(payload["status"])
                elif kind == "event":
                    self._handle_server_event(payload["name"], payload["data"])
                elif kind == "p2p":
                    self._handle_p2p_event(payload["name"], payload["data"])
        except queue.Empty:
            pass

        if not self._shutting_down:
            try:
                self._after_id = self.root.after(80, self._drain_ui_queue)
            except tk.TclError:
                pass

    def _handle_conn_status(self, st: str) -> None:
        if st == "connected":
            lat = f" ({self.tcp.last_latency_ms} ms)" if self.tcp.last_latency_ms is not None else ""
            self.conn_status_var.set(f"🟢 Đã kết nối TCP {self.tcp.host}:{self.tcp.port}{lat}")
        elif st == "reconnecting":
            self.conn_status_var.set(f"🟡 Mất kết nối Tracker — Đang thử kết nối lại {self.tcp.host}:{self.tcp.port}...")
        else:
            self.conn_status_var.set("🔴 Chưa kết nối TCP Server")
        self._update_p2p_badge_ui()

    def _handle_server_event(self, ename: str, data: dict[str, Any]) -> None:
        if ename == "server.notice":
            title = data.get("title") or "Thông báo từ Server"
            msg = data.get("message") or ""
            messagebox.showinfo(f"📢 {title}", msg, parent=self.root)
            if self.current_user and self.current_view == "notifications":
                self._load_notifications()
            self._refresh_unread_badge()
            return

        if ename == "server.shutting_down":
            self.conn_status_var.set(f"🟡 Mất kết nối Tracker — Đang thử kết nối lại {self.tcp.host}:{self.tcp.port}...")
            self._update_p2p_badge_ui()
            return

        if ename == "server.force_disconnect":
            reason = data.get("reason") or "Kết nối đã bị đóng bởi Máy chủ."
            locked = bool(data.get("locked"))
            self._reset_session_state()
            messagebox.showwarning("Ngắt kết nối từ Server", reason, parent=self.root)
            self._build_auth_gate()
            if locked:
                self.conn_status_var.set("🔒 Tài khoản đã bị tạm khóa")
            return

        if ename == "client.reconnected":
            if (
                self.chat_mode == "peer"
                and self.p2p_transport_mode == "DIRECT"
                and self.active_room_id
                and self.p2p_node.is_connected(self.active_room_id)
            ):
                self._update_p2p_badge_ui()
                room_id = self.active_room_id
                peer_uid = self.active_peer_user_id
                topic = self.active_topic or "Tâm sự 1-1"
                if peer_uid:
                    sync_payload = self._with_p2p_endpoint(
                        {"roomId": room_id, "peerUserId": peer_uid, "topic": topic, "p2pMode": "DIRECT"}
                    )
                    self._run_bg(lambda p=sync_payload: self.tcp.request("chat.p2p.sync", p))
            elif self.chat_mode == "peer":
                self._clear_chat_runtime_state()
                if self.current_view == "chat":
                    self._render_chat_panel()
                    self._load_seekers()
            self._refresh_unread_badge()
            return

        if ename == "notification.new":
            self.unread_count += 1
            self._update_notif_badge_ui()
            if self.current_view == "notifications":
                self._load_notifications()
            return

        if ename == "feed.new_post" and self.current_view == "feed":
            self._load_feed()
            return

        if ename == "seekers.updated" and self.current_view == "chat":
            self._load_seekers()
            return

        if ename == "chat.incoming_request":
            req_cid = data.get("requesterConnId")
            req_name = data.get("requesterName", "Người bạn ẩn danh")
            mood = data.get("moodTag", "Tâm sự")
            ok = messagebox.askyesno(
                "💬 Lời mời trò chuyện 1-1",
                f"{req_name} (Chủ đề: {mood}) muốn kết nối tâm sự cùng bạn qua TCP.\n\nBạn có đồng ý không?",
                parent=self.root,
            )
            resp_payload = self._with_p2p_endpoint({"requesterConnId": req_cid, "accept": ok})
            self._run_bg(lambda p=resp_payload: self.tcp.request("chat.request.respond", p))
            return

        if ename == "chat.request_declined":
            messagebox.showinfo("Lời mời bị từ chối", data.get("message") or "Đối phương chưa sẵn sàng.", parent=self.root)
            return

        if ename == "chat.match_found":
            self.in_queue = False
            self.is_seeker_active = False
            if self.chat_mode == "peer_closed":
                self._dismiss_closed_peer_chat(render=False, notify_tracker=False)
            new_room_id = data.get("roomId")
            if self.active_room_id and self.active_room_id != new_room_id:
                self.p2p_node.close_room(self.active_room_id, notify_peer=False)

            self.active_room_id = new_room_id
            self.active_peer_name = data.get("peerName") or "Người bạn ẩn danh"
            self.active_peer_user_id = data.get("peerUserId")
            self.active_topic = data.get("topic") or "Tâm sự 1-1"
            self.closed_room_meta = None
            self._active_safety_alert = None
            if data.get("isMockPeer"):
                self._open_ai_buddy(data.get("mockId") or "seeker_mock_heli", self.active_peer_name)
            else:
                self.chat_mode = "peer"
                self.active_mock_id = None
                self.chat_messages = []
                self.p2p_remote_endpoint = None
                self._p2p_typing_sent = False
                self._start_hybrid_p2p_negotiation(data)
            return

        if ename == "chat.p2p.fallback":
            if self.chat_mode == "peer" and data.get("roomId") == self.active_room_id:
                if self.p2p_transport_mode != "DIRECT" or not self.p2p_node.is_connected(self.active_room_id):
                    room_id = str(self.active_room_id)
                    self.p2p_node.close_room(room_id, notify_peer=False)
                    ev = self._p2p_host_events.get(room_id)
                    if ev:
                        ev.set()
                    if self.p2p_transport_mode != "RELAY":
                        self.p2p_transport_mode = "RELAY"
                        self._update_p2p_badge_ui()
                        self._append_system_chat_line(
                            f"🟡 {data.get('reason') or 'Đã chuyển sang kênh Relay RAM-Only.'}"
                        )
            return

        if ename == "chat.message_received":
            if self.chat_mode == "peer" and data.get("roomId") == self.active_room_id:
                self.chat_messages.append(data)
                self._render_chat_messages()
                if data.get("riskLevel") in ("WARNING", "DANGER"):
                    self._show_safety_banner(data.get("riskLevel"), data.get("safetyAdvice") or "", bool(data.get("emergencyAlert")))
            return

        if ename == "chat.typing":
            if self.chat_mode == "peer" and data.get("roomId") == self.active_room_id and hasattr(self, "lbl_typing"):
                self.lbl_typing.configure(text=f"{data.get('sender')} đang nhập..." if data.get("isTyping") else "")
            return

        if ename == "chat.peer_disconnected":
            rid = data.get("roomId")
            if self.chat_mode == "peer_closed" and self.closed_room_meta and rid == self.closed_room_meta.get("roomId"):
                return
            if self.chat_mode == "peer" and rid == self.active_room_id:
                msg = data.get("message") or "Đối phương đã rời khỏi cuộc trò chuyện."
                self._enter_peer_closed_state(str(rid), msg)

    def _start_hybrid_p2p_negotiation(self, match_data: dict[str, Any]) -> None:
        room_id = str(match_data.get("roomId") or "")
        fallback_immediate = bool(match_data.get("p2pFallbackImmediate"))
        p2p_role = str(match_data.get("p2pRole") or "initiator")
        p2p_secret = str(match_data.get("p2pSecret") or "")
        endpoints = list(match_data.get("peerEndpoints") or [])

        self._p2p_handshake_gen += 1
        hs_gen = self._p2p_handshake_gen

        if fallback_immediate or not p2p_secret:
            self.p2p_transport_mode = "RELAY"
            if self.current_view != "chat":
                self.switch_view("chat")
            self._render_chat_panel()
            self._append_system_chat_line(
                f"🟡 Đã kết nối phòng chat Relay RAM-Only với {self.active_peer_name}. Đóng phòng là tự xóa!"
            )
            return

        self.p2p_transport_mode = "NEGOTIATING"
        if p2p_role == "host":
            ev = self._p2p_host_events.setdefault(room_id, threading.Event())
            with self._p2p_prepared_lock:
                already = room_id in self._p2p_prepared_rooms
                if not already:
                    self._p2p_prepared_rooms.add(room_id)
            if not already and not self.p2p_node.is_connected(room_id):
                try:
                    self.p2p_node.prepare_host_session(room_id, p2p_secret, timeout=4.0)
                except Exception:
                    pass
            if self.p2p_node.is_connected(room_id):
                ev.set()

        if self.current_view != "chat":
            self.switch_view("chat")
        self._render_chat_panel()
        self._append_system_chat_line(
            f"⏳ Đang thiết lập kênh P2P Direct trực tiếp với {self.active_peer_name}..."
        )

        def _negotiate() -> tuple[bool, str]:
            if p2p_role == "host":
                ev_wait = self._p2p_host_events.get(room_id)
                deadline = time.monotonic() + 3.5
                while time.monotonic() < deadline:
                    if self._shutting_down or self._p2p_handshake_gen != hs_gen or self.chat_mode != "peer":
                        return False, "Cancelled"
                    if self.p2p_node.is_connected(room_id):
                        ep = self.p2p_node.get_remote_endpoint() or ""
                        if self.tcp.connected:
                            try:
                                self.tcp.request("chat.p2p.status", {"roomId": room_id, "mode": "DIRECT"})
                            except Exception:
                                pass
                        return True, ep
                    if self.p2p_transport_mode == "RELAY":
                        return False, "Chuyển sang kênh Relay"
                    if ev_wait is not None:
                        ev_wait.wait(timeout=0.08)
                    else:
                        time.sleep(0.05)
                if self.p2p_node.is_connected(room_id):
                    ep = self.p2p_node.get_remote_endpoint() or ""
                    if self.tcp.connected:
                        try:
                            self.tcp.request("chat.p2p.status", {"roomId": room_id, "mode": "DIRECT"})
                        except Exception:
                            pass
                    return True, ep
                reason = "Hết thời gian chờ kết nối P2P trực tiếp"
                if (
                    self.tcp.connected
                    and not self._shutting_down
                    and self._p2p_handshake_gen == hs_gen
                    and self.chat_mode == "peer"
                ):
                    try:
                        self.tcp.request("chat.p2p.status", {"roomId": room_id, "mode": "RELAY", "reason": reason})
                    except Exception:
                        pass
                return False, reason

            t_start = time.monotonic()
            ok, detail = self.p2p_node.connect_to_peer(room_id, p2p_secret, endpoints, total_timeout=2.5)
            if not ok and not self._shutting_down and self._p2p_handshake_gen == hs_gen:
                elapsed = time.monotonic() - t_start
                if elapsed < 1.2:
                    time.sleep(0.15)
                    rem = max(0.5, 2.5 - (time.monotonic() - t_start))
                    ok, detail = self.p2p_node.connect_to_peer(room_id, p2p_secret, endpoints, total_timeout=rem)
            if ok:
                if self.tcp.connected:
                    try:
                        self.tcp.request("chat.p2p.status", {"roomId": room_id, "mode": "DIRECT"})
                    except Exception:
                        pass
                return True, detail
            if self.tcp.connected and not self._shutting_down and self._p2p_handshake_gen == hs_gen:
                try:
                    self.tcp.request("chat.p2p.status", {"roomId": room_id, "mode": "RELAY", "reason": detail})
                except Exception:
                    pass
            return False, detail

        def _done(res: Optional[tuple[bool, str]], err: Optional[Exception]) -> None:
            if (
                self._shutting_down
                or self._p2p_handshake_gen != hs_gen
                or self.chat_mode != "peer"
                or self.active_room_id != room_id
            ):
                return
            ok, detail = res if (res and not err) else (False, str(err or "Lỗi kết nối P2P"))
            if ok:
                self.p2p_transport_mode = "DIRECT"
                self.p2p_remote_endpoint = detail
                self._update_p2p_badge_ui()
                self._append_system_chat_line(
                    f"🔒 Đã thiết lập kênh P2P Direct ({detail}) — 0-byte Server Retention!"
                )
            elif self.p2p_transport_mode != "DIRECT":
                self.p2p_transport_mode = "RELAY"
                self._update_p2p_badge_ui()
                self._append_system_chat_line(
                    f"🟡 Không thể kết nối P2P trực tiếp ({detail}) — Đã chuyển sang kênh Relay RAM-Only."
                )

        self._run_bg(_negotiate, _done)

    def _handle_p2p_event(self, ename: str, data: dict[str, Any]) -> None:
        room_id = data.get("roomId")
        if ename == "p2p.status":
            status = data.get("status")
            detail = str(data.get("detail") or "")
            if status == "CONNECTED" and room_id:
                ev = self._p2p_host_events.get(str(room_id))
                if ev:
                    ev.set()
                if self.chat_mode == "peer" and self.active_room_id == room_id:
                    self.p2p_transport_mode = "DIRECT"
                    self.p2p_remote_endpoint = detail
                    self._update_p2p_badge_ui()
            elif status == "CLOSED" and room_id:
                self._p2p_host_events.pop(str(room_id), None)
                with self._p2p_prepared_lock:
                    self._p2p_prepared_rooms.discard(str(room_id))
                if self.active_room_id == room_id:
                    self.p2p_remote_endpoint = None
            return

        if ename == "p2p.message":
            if self.chat_mode == "peer" and room_id == self.active_room_id:
                msg = dict(data.get("message") or {})
                if self.p2p_transport_mode != "DIRECT":
                    self.p2p_transport_mode = "DIRECT"
                    self._update_p2p_badge_ui()
                self.chat_messages.append(msg)
                self._render_chat_messages()
                sender_label = msg.get("sender") or self.active_peer_name or "Đối phương"
                self._apply_local_safety_shield(sender_label, msg.get("text", ""))
            return

        if ename == "p2p.typing":
            if self.chat_mode == "peer" and room_id == self.active_room_id and hasattr(self, "lbl_typing"):
                try:
                    if self.lbl_typing.winfo_exists():
                        self.lbl_typing.configure(text=f"{data.get('sender')} đang nhập..." if data.get("isTyping") else "")
                except tk.TclError:
                    pass
            return

        if ename == "p2p.leave":
            ev = self._p2p_host_events.get(str(room_id))
            if ev:
                ev.set()
            if self.chat_mode == "peer" and room_id == self.active_room_id:
                reason = str(data.get("reason") or "Đối phương đã rời khỏi cuộc trò chuyện P2P.")
                self._enter_peer_closed_state(str(room_id), reason)

    def _apply_local_safety_shield(self, sender_label: str, text: str) -> None:
        safety = heuristic_risk_analysis(f"{sender_label}: {text}")
        if safety.get("risk_level") in ("WARNING", "DANGER"):
            self._show_safety_banner(
                safety["risk_level"],
                safety.get("advice") or "",
                bool(safety.get("emergency_alert")),
            )

    def _enter_peer_closed_state(self, room_id: str, reason: str) -> None:
        if self.chat_mode != "peer" or self.active_room_id != room_id:
            return
        self.p2p_node.close_room(room_id, notify_peer=False)
        self.closed_room_meta = {
            "roomId": room_id,
            "peerUserId": self.active_peer_user_id or "",
            "peerName": self.active_peer_name or "Đối phương",
            "transportMode": self.p2p_transport_mode or "DIRECT",
        }
        self.active_room_id = None
        self.chat_mode = "peer_closed"
        self.p2p_remote_endpoint = None
        self._p2p_typing_sent = False
        self.chat_messages.append({
            "sender": "Hệ thống",
            "senderRole": "sys",
            "text": f"🚪 {reason} Bạn có thể bấm '🚩 Báo cáo vi phạm' hoặc '🧹 Xóa & Thoát' để xóa sạch lịch sử khỏi RAM.",
        })
        if self.current_view == "chat":
            self._render_chat_panel()
            if self.tcp.connected:
                self._load_seekers()

    def _clear_chat_runtime_state(self) -> None:
        self.chat_mode = None
        self.active_room_id = None
        self.active_mock_id = None
        self.active_peer_name = ""
        self.active_peer_user_id = None
        self.active_topic = ""
        self.p2p_transport_mode = None
        self.p2p_remote_endpoint = None
        self.closed_room_meta = None
        self._p2p_typing_sent = False
        self._active_safety_alert = None
        self.chat_messages.clear()
        self.p2p_badge_var.set("")

    def _dismiss_closed_peer_chat(self, render: bool = True, notify_tracker: bool = True) -> None:
        had_room = bool(self.closed_room_meta and self.closed_room_meta.get("roomId"))
        self._clear_chat_runtime_state()
        if notify_tracker and had_room and self.tcp.connected and not self._shutting_down:
            self._run_bg(lambda: self.tcp.request("chat.room.leave") if self.tcp.connected else None)
        if render and self.current_view == "chat":
            self._render_chat_panel()
            if self.tcp.connected:
                self._load_seekers()

    # ---- CONNECTION HELPERS ----
    def connect_to_server(
        self,
        resume_token: Optional[str] = None,
        after_connect: Optional[Callable[[], None]] = None,
    ) -> None:
        host = self.host_var.get().strip() or "127.0.0.1"
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Lỗi Port", "Cổng TCP phải là số nguyên (VD: 9000).", parent=self.root)
            return

        self.conn_status_var.set(f"🟡 Đang kết nối tới {host}:{port}...")

        def _done(res, err):
            if err:
                self.conn_status_var.set("🔴 Kết nối thất bại")
                messagebox.showerror("Không thể kết nối TCP Server", f"Không kết nối được {host}:{port}.\nChi tiết: {err}", parent=self.root)
                return
            self._handle_conn_status("connected")
            if (res or {}).get("resumed") and (res or {}).get("user"):
                self._enter_workspace(res["user"])
            elif after_connect:
                after_connect()

        self.tcp.set_p2p_endpoint(self.p2p_node.listen_port, self.p2p_local_ip)
        self._run_bg(
            lambda: self.tcp.connect(
                host,
                port,
                token=resume_token,
                p2p_listen_port=self.p2p_node.listen_port,
                p2p_local_ip=self.p2p_local_ip,
            ),
            _done,
        )

    def _ping_server(self) -> None:
        if not self.tcp.connected:
            self.connect_to_server(after_connect=self._ping_server)
            return

        def _done(ms, err):
            if err:
                messagebox.showerror("Ping thất bại", str(err), parent=self.root)
            else:
                self._handle_conn_status("connected")
                messagebox.showinfo("TCP Ping OK", f"Máy chủ {self.tcp.host}:{self.tcp.port} phản hồi trong {ms} ms.", parent=self.root)

        self._run_bg(lambda: self.tcp.ping_now(), _done)

    def _ensure_connected_then(self, fn: Callable[[], None]) -> None:
        if self.tcp.connected:
            fn()
        else:
            self.connect_to_server(after_connect=fn)

    # ---- STAGE 1: AUTH GATE ----
    def _clear_container(self) -> None:
        self._stop_breathing()
        for w in self._container.winfo_children():
            w.destroy()

    def _build_auth_gate(self) -> None:
        self._clear_container()

        # Top clean white navbar
        conn_bar = tk.Frame(
            self._container,
            bg=COLORS["bg_navbar"],
            padx=24,
            pady=12,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        conn_bar.pack(fill="x")

        brand_row = tk.Frame(conn_bar, bg=COLORS["bg_navbar"])
        brand_row.pack(side="left")
        make_badge(brand_row, "🌱 HELI", "#ffffff", COLORS["primary_dark"], padx=10, pady=4).pack(side="left")
        tk.Label(
            brand_row,
            text="  Không gian Chia sẻ & Lắng nghe Ẩn danh (Desktop TCP/P2P)",
            bg=COLORS["bg_navbar"],
            fg=COLORS["text_muted"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(6, 0))

        status_pill = tk.Label(
            conn_bar,
            textvariable=self.conn_status_var,
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small_bold"],
            padx=12,
            pady=4,
            highlightbackground=COLORS["border_mint"],
            highlightthickness=1,
        )
        status_pill.pack(side="right")

        wrapper = tk.Frame(self._container, bg=COLORS["bg_app"])
        wrapper.pack(fill="both", expand=True)

        box = make_card(wrapper, pad=24, border_color=COLORS["border"])
        box.place(relx=0.5, rely=0.5, anchor="center", width=680)

        # Welcome header inside card
        hero_hdr = tk.Frame(box, bg=COLORS["primary_soft"], padx=14, pady=12, highlightbackground=COLORS["border_mint"], highlightthickness=1)
        hero_hdr.pack(fill="x", pady=(0, 14))
        tk.Label(
            hero_hdr,
            text="Chào mừng trở lại với HELI",
            bg=COLORS["primary_soft"],
            fg="#064e3b",
            font=FONTS["title"],
        ).pack(anchor="w")
        tk.Label(
            hero_hdr,
            text="Kết nối tới HELI Tracker Server qua TCP thuần (HELI-TCP/1.0) để đồng bộ Bảng tin, AI Buddy và đàm phán P2P LAN.",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small"],
            wraplength=540,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        # Server IP / Port config bar
        tk.Label(box, text="1. Máy chủ TCP Tracker", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["bold"]).pack(anchor="w")
        srv_row = tk.Frame(box, bg=COLORS["bg_app"], padx=10, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
        srv_row.pack(fill="x", pady=(4, 14))
        tk.Label(srv_row, text="IP / Host:", bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(srv_row, textvariable=self.host_var, width=18).pack(side="left", padx=(6, 10))
        tk.Label(srv_row, text="Port:", bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(srv_row, textvariable=self.port_var, width=7).pack(side="left", padx=(6, 10))
        ttk.Button(srv_row, text="Kết nối", style="Primary.TButton", command=self.connect_to_server).pack(side="left", padx=(0, 6))
        ttk.Button(srv_row, text="Ping", style="Secondary.TButton", command=self._ping_server).pack(side="left")

        tk.Label(box, text="2. Tài khoản ẩn danh", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["bold"]).pack(anchor="w", pady=(0, 6))

        # Custom full-width pill tab switcher (prevents ttk.Notebook tab truncation)
        tab_bar = tk.Frame(box, bg=COLORS["bg_subtle"], padx=4, pady=4)
        tab_bar.pack(fill="x", pady=(0, 12))

        tab_content = tk.Frame(box, bg=COLORS["bg_card"])
        tab_content.pack(fill="both", expand=True)

        auth_frames: dict[str, tk.Frame] = {}
        auth_btns: dict[str, tk.Button] = {}

        def _select_auth_tab(tab_key: str) -> None:
            for k, f in auth_frames.items():
                if k == tab_key:
                    f.pack(fill="both", expand=True)
                else:
                    f.pack_forget()
            for k, b in auth_btns.items():
                if k == tab_key:
                    b.configure(
                        bg="#ffffff",
                        fg=COLORS["primary_dark"],
                        font=FONTS["small_bold"],
                        highlightbackground=COLORS["border_mint"],
                    )
                else:
                    b.configure(
                        bg=COLORS["bg_subtle"],
                        fg=COLORS["text_muted"],
                        font=FONTS["small"],
                        highlightbackground=COLORS["bg_subtle"],
                    )

        for key, label in [
            ("login", "Đăng nhập"),
            ("register", "Đăng ký"),
            ("guest", "Khách (Vào nhanh)"),
            ("recover", "Khôi phục"),
        ]:
            btn = make_pill_button(
                tab_bar,
                label,
                command=lambda k=key: _select_auth_tab(k),
                bg=COLORS["bg_subtle"],
                fg=COLORS["text_muted"],
                active_bg="#ffffff",
                border_color=COLORS["bg_subtle"],
                font=FONTS["small"],
                padx=8,
                pady=6,
            )
            btn.pack(side="left", fill="x", expand=True, padx=2)
            auth_btns[key] = btn

        # Tab 1: Login
        t_login = tk.Frame(tab_content, bg=COLORS["bg_card"], pady=4)
        auth_frames["login"] = t_login
        l_user = tk.StringVar()
        l_pass = tk.StringVar()
        tk.Label(t_login, text="Tên đăng nhập:", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(t_login, textvariable=l_user).pack(fill="x", pady=(3, 10))
        tk.Label(t_login, text="Mật khẩu:", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        e_lpw = ttk.Entry(t_login, textvariable=l_pass, show="*")
        e_lpw.pack(fill="x", pady=(3, 14))

        def _do_login():
            def _send():
                self._run_bg(
                    lambda: self.tcp.request("auth.login", {"username": l_user.get().strip(), "password": l_pass.get()}),
                    lambda res, err: (
                        messagebox.showerror("Đăng nhập thất bại", str(err), parent=self.root)
                        if err
                        else self._enter_workspace(res)
                    ),
                )
            self._ensure_connected_then(_send)

        e_lpw.bind("<Return>", lambda _e: _do_login())
        ttk.Button(t_login, text="Đăng nhập vào HELI", style="Primary.TButton", command=_do_login).pack(fill="x", pady=(2, 0))

        # Tab 2: Register
        t_reg = tk.Frame(tab_content, bg=COLORS["bg_card"], pady=2)
        auth_frames["register"] = t_reg
        r_user, r_pass, r_anon, r_email = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
        for lbl, var, hide in [
            ("Tên đăng nhập (3-30 ký tự):", r_user, False),
            ("Mật khẩu (>=6 ký tự):", r_pass, True),
            ("Bút danh ẩn danh (tùy chọn):", r_anon, False),
            ("Email khôi phục (tùy chọn):", r_email, False),
        ]:
            tk.Label(t_reg, text=lbl, bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(t_reg, textvariable=var, show="*" if hide else "").pack(fill="x", pady=(2, 6))

        def _do_register():
            def _send():
                self._run_bg(
                    lambda: self.tcp.request(
                        "auth.register",
                        {
                            "username": r_user.get().strip(),
                            "password": r_pass.get(),
                            "anonymousName": r_anon.get().strip() or None,
                            "recoveryEmail": r_email.get().strip() or None,
                        },
                    ),
                    lambda res, err: (
                        messagebox.showerror("Đăng ký thất bại", str(err), parent=self.root)
                        if err
                        else (show_recovery_code_dialog(self.root, res.get("recoveryCode", "")), self._enter_workspace(res))
                    ),
                )
            self._ensure_connected_then(_send)

        ttk.Button(t_reg, text="Tạo tài khoản ẩn danh", style="Primary.TButton", command=_do_register).pack(fill="x", pady=(6, 0))

        # Tab 3: Guest
        t_guest = tk.Frame(tab_content, bg=COLORS["bg_card"], pady=8)
        auth_frames["guest"] = t_guest
        guest_info = tk.Frame(t_guest, bg=COLORS["bg_app"], padx=14, pady=12, highlightbackground=COLORS["border"], highlightthickness=1)
        guest_info.pack(fill="x", pady=(0, 14))
        tk.Label(guest_info, text="🛡️ Truy cập nhanh không cần khai báo danh tính", bg=COLORS["bg_app"], fg=COLORS["text"], font=FONTS["bold"]).pack(anchor="w")
        tk.Label(
            guest_info,
            text="• Cấp bút danh ẩn danh ngẫu nhiên và Mã khôi phục O(1) riêng tư.\n• Không yêu cầu email thật hay số điện thoại.\n• Hỗ trợ đầy đủ Bảng tin, Theo dõi Cảm xúc và Chat 1-1 P2P.",
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            justify="left",
        ).pack(anchor="w", pady=(4, 0))
        ttk.Button(t_guest, text="✨ Bắt đầu phiên Khách ẩn danh", style="Primary.TButton", command=lambda: self.start_guest_session(show_popup=True)).pack(fill="x")

        # Tab 4: Recover
        t_rec = tk.Frame(tab_content, bg=COLORS["bg_card"], pady=2)
        auth_frames["recover"] = t_rec
        rec_code, rec_email, rec_pwd, rec_new_pwd = tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar()
        tk.Label(t_rec, text="Mã khôi phục O(1) (ưu tiên):", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(t_rec, textvariable=rec_code).pack(fill="x", pady=(2, 6))
        tk.Label(t_rec, text="Đặt mật khẩu mới nếu dùng Mã khôi phục (tùy chọn):", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(t_rec, textvariable=rec_new_pwd, show="*").pack(fill="x", pady=(2, 6))
        tk.Label(t_rec, text="Hoặc Email đã liên kết + Mật khẩu hiện tại:", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(t_rec, textvariable=rec_email).pack(fill="x", pady=(2, 4))
        ttk.Entry(t_rec, textvariable=rec_pwd, show="*").pack(fill="x", pady=(2, 10))

        def _do_recover():
            def _send():
                self._run_bg(
                    lambda: self.tcp.request(
                        "auth.recover",
                        {
                            "recoveryCode": rec_code.get().strip() or None,
                            "newPassword": rec_new_pwd.get() or None,
                            "email": rec_email.get().strip() or None,
                            "password": rec_pwd.get() or None,
                        },
                    ),
                    lambda res, err: (
                        messagebox.showerror("Khôi phục thất bại", str(err), parent=self.root)
                        if err
                        else self._enter_workspace(res)
                    ),
                )
            self._ensure_connected_then(_send)

        ttk.Button(t_rec, text="🔑 Khôi phục tài khoản", style="Info.TButton", command=_do_recover).pack(fill="x")

        _select_auth_tab("login")

    def start_guest_session(self, show_popup: bool = True) -> None:
        def _send():
            self._run_bg(
                lambda: self.tcp.request("auth.anonymous_session"),
                lambda res, err: (
                    messagebox.showerror("Lỗi", str(err), parent=self.root)
                    if err
                    else (
                        show_recovery_code_dialog(self.root, res.get("recoveryCode", "")) if show_popup else None,
                        self._enter_workspace(res),
                    )
                ),
            )

        self._ensure_connected_then(_send)

    # ---- STAGE 2: WORKSPACE ----
    def _enter_workspace(self, user_data: dict[str, Any]) -> None:
        self.current_user = user_data
        self._build_workspace()
        self.switch_view("feed")
        self._refresh_unread_badge()

    def _build_workspace(self) -> None:
        self._clear_container()

        # Modern Top Horizontal White Navbar (matches Web aesthetic)
        self.navbar = tk.Frame(
            self._container,
            bg=COLORS["bg_navbar"],
            height=62,
            padx=20,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        self.navbar.pack(side="top", fill="x")
        self.navbar.pack_propagate(False)

        # Left Brand
        brand_btn = tk.Frame(self.navbar, bg=COLORS["bg_navbar"], cursor="hand2")
        brand_btn.pack(side="left")
        logo_pill = make_badge(brand_btn, "🌱", "#ffffff", COLORS["primary_dark"], padx=8, pady=4)
        logo_pill.configure(font=("Segoe UI", 11, "bold"), cursor="hand2")
        logo_pill.pack(side="left")
        lbl_brand = tk.Label(
            brand_btn,
            text="HELI",
            bg=COLORS["bg_navbar"],
            fg="#064e3b",
            font=("Segoe UI", 15, "bold"),
            cursor="hand2",
        )
        lbl_brand.pack(side="left", padx=(6, 12))
        for w in (brand_btn, logo_pill, lbl_brand):
            w.bind("<Button-1>", lambda _e: self.switch_view("feed"))

        # Center Nav Pills
        nav_bar = tk.Frame(self.navbar, bg=COLORS["bg_navbar"])
        nav_bar.pack(side="left", padx=(4, 0))

        self.nav_buttons: dict[str, tk.Button] = {}
        nav_items = [
            ("feed", "🌿 Bảng tin"),
            ("chat", "💬 Chat 1-1 & AI"),
            ("mood", "📊 Cảm xúc"),
            ("relax", "🧘 Thư giãn"),
            ("saved", "🔖 Đã lưu"),
        ]
        for key, label in nav_items:
            btn = make_pill_button(
                nav_bar,
                label,
                command=lambda k=key: self.switch_view(k),
                bg=COLORS["bg_navbar"],
                fg="#475569",
                active_bg=COLORS["primary_soft"],
                border_color=COLORS["bg_navbar"],
                font=FONTS["small_bold"],
                padx=12,
                pady=6,
            )
            btn.pack(side="left", padx=3)
            self.nav_buttons[key] = btn

        # Right Action Cluster: Logout | Profile | User Pill | Notif
        right_nav = tk.Frame(self.navbar, bg=COLORS["bg_navbar"])
        right_nav.pack(side="right")

        make_pill_button(
            right_nav,
            "Đăng xuất",
            command=self._logout,
            bg=COLORS["bg_subtle"],
            fg=COLORS["text_muted"],
            active_bg=COLORS["border"],
            border_color=COLORS["border"],
            font=FONTS["small_bold"],
            padx=10,
            pady=5,
        ).pack(side="right", padx=(6, 0))

        btn_prof = make_pill_button(
            right_nav,
            "👤 Hồ sơ",
            command=lambda: self.switch_view("profile"),
            bg=COLORS["bg_navbar"],
            fg="#475569",
            active_bg=COLORS["primary_soft"],
            border_color=COLORS["border"],
            font=FONTS["small_bold"],
            padx=10,
            pady=5,
        )
        btn_prof.pack(side="right", padx=(6, 0))
        self.nav_buttons["profile"] = btn_prof

        # User avatar + name pill (click opens profile)
        u_pill = tk.Frame(
            right_nav,
            bg=COLORS["bg_app"],
            padx=8,
            pady=3,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            cursor="hand2",
        )
        u_pill.pack(side="right", padx=(6, 0))
        self.lbl_side_avatar = tk.Label(u_pill, bg=COLORS["bg_app"], cursor="hand2")
        self.lbl_side_avatar.pack(side="left", padx=(0, 6))
        self.lbl_side_name = tk.Label(
            u_pill,
            text=(self.current_user or {}).get("anonymousName", "Ẩn danh"),
            bg=COLORS["bg_app"],
            fg=COLORS["text"],
            font=FONTS["small_bold"],
            cursor="hand2",
        )
        self.lbl_side_name.pack(side="left")
        for w in (u_pill, self.lbl_side_avatar, self.lbl_side_name):
            w.bind("<Button-1>", lambda _e: self.switch_view("profile"))
        self._load_sidebar_avatar()

        btn_notif = make_pill_button(
            right_nav,
            "🔔 Thông báo",
            command=lambda: self.switch_view("notifications"),
            bg=COLORS["bg_navbar"],
            fg="#475569",
            active_bg=COLORS["primary_soft"],
            border_color=COLORS["border"],
            font=FONTS["small_bold"],
            padx=10,
            pady=5,
        )
        btn_notif.pack(side="right", padx=(6, 0))
        self.nav_buttons["notifications"] = btn_notif

        # Slim bottom status strip for live TCP / P2P state
        status_footer = tk.Frame(
            self._container,
            bg=COLORS["bg_navbar"],
            padx=20,
            pady=5,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        status_footer.pack(side="bottom", fill="x")
        tk.Label(
            status_footer,
            textvariable=self.conn_status_var,
            bg=COLORS["bg_navbar"],
            fg=COLORS["primary_dark"],
            font=FONTS["small_bold"],
        ).pack(side="left")
        p2p_ep = f"{self.p2p_local_ip or '127.0.0.1'}:{self.p2p_node.listen_port}"
        tk.Label(
            status_footer,
            text=f"HELI-TCP/1.0  •  P2P Direct Endpoint: {p2p_ep}",
            bg=COLORS["bg_navbar"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
        ).pack(side="right")

        # Main content area
        self.main_area = tk.Frame(self._container, bg=COLORS["bg_app"])
        self.main_area.pack(side="top", fill="both", expand=True)

    def _reset_session_state(self) -> None:
        self.p2p_node.close_room(notify_peer=True, reason="Phiên kết nối đã đóng.")
        self._p2p_handshake_gen += 1
        self._p2p_host_events.clear()
        with self._p2p_prepared_lock:
            self._p2p_prepared_rooms.clear()
        self.current_user = None
        self.current_view = "feed"
        self.unread_count = 0
        self.feed_page = 1
        self.feed_total_pages = 1
        self.feed_mood_var.set("Tất cả")
        self.feed_kw_var.set("")
        self._clear_chat_runtime_state()
        self.is_seeker_active = False
        self.in_queue = False

    def _load_sidebar_avatar(self) -> None:
        if not self.current_user:
            return
        av_url = self.current_user.get("avatarUrl") or "/images/avatars/avatar_whale.svg"
        self._run_bg(
            lambda: load_pil_image(av_url, (28, 28), tcp_client=self.tcp, circle=True),
            lambda pil_img, _e: self._apply_sidebar_avatar(pil_img, av_url),
        )

    def _apply_sidebar_avatar(self, pil_img, asset_url: str = "") -> None:
        if pil_img and hasattr(self, "lbl_side_avatar") and self.lbl_side_avatar.winfo_exists():
            ph = pil_to_photo_image(pil_img, master=self.root, cache_key=(asset_url, (28, 28), True), photo_cache=self._photo_cache)
            if ph:
                self._photo_refs.append(ph)
                self.lbl_side_avatar.configure(image=ph)

    def _update_notif_badge_ui(self) -> None:
        btn = self.nav_buttons.get("notifications")
        if btn:
            try:
                btn.configure(text=f"🔔 Thông báo ({self.unread_count})" if self.unread_count > 0 else "🔔 Thông báo")
            except tk.TclError:
                pass

    def _refresh_unread_badge(self) -> None:
        if not self.current_user or not self.tcp.connected:
            return
        self._run_bg(
            lambda: self.tcp.request("notifications.list", {"limit": 10}),
            lambda res, err: (
                setattr(self, "unread_count", int((res or {}).get("unreadCount", 0))) or self._update_notif_badge_ui()
                if not err
                else None
            ),
        )

    def switch_view(self, view_key: str) -> None:
        if self.chat_mode == "peer_closed" and view_key != "chat":
            self._dismiss_closed_peer_chat(render=False, notify_tracker=True)
        self.current_view = view_key
        self._stop_breathing()
        for k, btn in self.nav_buttons.items():
            is_active = k == view_key
            default_border = COLORS["border"] if k in ("profile", "notifications") else COLORS["bg_navbar"]
            btn.configure(
                bg=COLORS["primary_soft"] if is_active else COLORS["bg_navbar"],
                fg=COLORS["primary_dark"] if is_active else "#475569",
                highlightbackground=COLORS["border_mint"] if is_active else default_border,
            )
        for w in self.main_area.winfo_children():
            w.destroy()

        if self.tcp.connected:
            self._run_bg(lambda: self.tcp.request("telemetry.screen", {"screen": view_key}))

        if view_key == "feed":
            self._build_view_feed()
        elif view_key == "chat":
            self._build_view_chat()
        elif view_key == "mood":
            self._build_view_mood()
        elif view_key == "relax":
            self._build_view_relax()
        elif view_key == "saved":
            self._build_view_saved()
        elif view_key == "notifications":
            self._build_view_notifications()
        elif view_key == "profile":
            self._build_view_profile()

    def _logout(self) -> None:
        self._run_bg(
            lambda: self.tcp.request("auth.logout") if self.tcp.connected else None,
            lambda _r, _e: (
                self._reset_session_state(),
                self._build_auth_gate(),
            ),
        )

    # ---- VIEW 1: FEED ----
    def _build_view_feed(self) -> None:
        shell = tk.Frame(self.main_area, bg=COLORS["bg_app"])
        shell.pack(fill="both", expand=True, padx=24, pady=16)

        # Right Insights Column (345px fixed width, Web sidebar style)
        right_col = tk.Frame(shell, bg=COLORS["bg_app"], width=345)
        right_col.pack(side="right", fill="y", padx=(18, 0))
        right_col.pack_propagate(False)

        self.mood_pulse_card = make_card(right_col, pad=14, border_color=COLORS["border"])
        self.mood_pulse_card.pack(fill="x", pady=(0, 12))
        tk.Label(
            self.mood_pulse_card,
            text="🌿 Nhịp cảm xúc cộng đồng",
            bg=COLORS["bg_card"],
            fg=COLORS["text"],
            font=FONTS["h2"],
        ).pack(anchor="w")
        tk.Label(
            self.mood_pulse_card,
            text="Thống kê phân bố tâm trạng từ các bài chia sẻ công khai.",
            bg=COLORS["bg_card"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            wraplength=305,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        self.mood_pulse_body = tk.Frame(self.mood_pulse_card, bg=COLORS["bg_card"])
        self.mood_pulse_body.pack(fill="x")

        self.top_empathy_card = make_card(right_col, pad=14, border_color=COLORS["border"])
        self.top_empathy_card.pack(fill="x", pady=(0, 12))
        tk.Label(
            self.top_empathy_card,
            text="💛 Được đồng cảm nhiều",
            bg=COLORS["bg_card"],
            fg=COLORS["text"],
            font=FONTS["h2"],
        ).pack(anchor="w", pady=(0, 6))
        self.top_empathy_body = tk.Frame(self.top_empathy_card, bg=COLORS["bg_card"])
        self.top_empathy_body.pack(fill="x")

        tip_card = make_card(right_col, pad=14, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
        tip_card.pack(fill="x")
        tk.Label(tip_card, text="🎧 Cần người lắng nghe ngay?", bg=COLORS["primary_soft"], fg="#064e3b", font=FONTS["bold"]).pack(anchor="w")
        tk.Label(
            tip_card,
            text="Kết nối 1-1 TCP P2P trực tiếp không lưu máy chủ hoặc tâm sự cùng Trợ lý AI.",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small"],
            wraplength=305,
            justify="left",
        ).pack(anchor="w", pady=(3, 8))
        make_pill_button(
            tip_card,
            "Mở Chat 1-1 & AI ➤",
            command=lambda: self.switch_view("chat"),
            bg=COLORS["primary_dark"],
            fg="#ffffff",
            active_bg="#047857",
            border_color=COLORS["primary_dark"],
            font=FONTS["small_bold"],
            padx=12,
            pady=5,
        ).pack(anchor="w")

        # Left Main Feed Column
        left_col = tk.Frame(shell, bg=COLORS["bg_app"])
        left_col.pack(side="left", fill="both", expand=True)

        # Mint Hero Banner
        hero = make_card(left_col, pad=16, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
        hero.pack(fill="x", pady=(0, 12))
        hero_top = tk.Frame(hero, bg=COLORS["primary_soft"])
        hero_top.pack(fill="x")
        hero_txt = tk.Frame(hero_top, bg=COLORS["primary_soft"])
        hero_txt.pack(side="left", fill="x", expand=True)
        make_badge(
            hero_txt,
            "CHIA SẺ KHÔNG GIAN AN TOÀN  •  TCP/P2P",
            COLORS["primary_dark"],
            "#d1fae5",
            border_color=COLORS["border_mint"],
        ).pack(anchor="w", pady=(0, 6))
        tk.Label(
            hero_txt,
            text="Hôm nay bạn cảm thấy thế nào?",
            bg=COLORS["primary_soft"],
            fg="#064e3b",
            font=FONTS["hero"],
        ).pack(anchor="w")
        tk.Label(
            hero_txt,
            text="Hãy viết ra suy nghĩ của bạn. Nội dung luôn được ẩn danh và bảo vệ bởi AI kiểm duyệt đa tầng.",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small"],
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        hero_cta = tk.Frame(hero_top, bg=COLORS["primary_soft"])
        hero_cta.pack(side="right", padx=(12, 0), anchor="center")
        ttk.Button(
            hero_cta,
            text="✨ Chia sẻ tâm sự mới",
            style="Primary.TButton",
            command=lambda: open_post_composer_dialog(self.root, self.tcp, self._run_bg, on_saved=lambda _r: self._load_feed()),
        ).pack(fill="x")

        # Mood Pill Filter + Keyword Search Bar
        flt_card = make_card(left_col, pad=10, border_color=COLORS["border"])
        flt_card.pack(fill="x", pady=(0, 10))

        pills_row = tk.Frame(flt_card, bg=COLORS["bg_card"])
        pills_row.pack(fill="x", pady=(0, 8))
        self._feed_mood_pills: dict[str, tk.Button] = {}
        quick_moods = ["Tất cả", *MOOD_TAGS[:6]]
        for m_name in quick_moods:
            is_sel = self.feed_mood_var.get() == m_name
            pill = make_pill_button(
                pills_row,
                m_name,
                command=lambda mn=m_name: self._select_feed_mood(mn),
                bg=COLORS["primary_soft"] if is_sel else COLORS["bg_app"],
                fg=COLORS["primary_dark"] if is_sel else COLORS["text_muted"],
                active_bg=COLORS["primary_soft"],
                border_color=COLORS["border_mint"] if is_sel else COLORS["border"],
                font=FONTS["small_bold"],
                padx=10,
                pady=4,
            )
            pill.pack(side="left", padx=(0, 5))
            self._feed_mood_pills[m_name] = pill

        search_row = tk.Frame(flt_card, bg=COLORS["bg_card"])
        search_row.pack(fill="x")
        cb = ttk.Combobox(search_row, textvariable=self.feed_mood_var, values=["Tất cả", *MOOD_TAGS], state="readonly", width=13)
        cb.pack(side="left", padx=(0, 8))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._select_feed_mood(self.feed_mood_var.get()))

        ent_kw = ttk.Entry(search_row, textvariable=self.feed_kw_var, width=28)
        ent_kw.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ent_kw.bind("<Return>", lambda _e: (setattr(self, "feed_page", 1), self._load_feed()))
        ttk.Button(search_row, text="Tìm kiếm", style="Secondary.TButton", command=lambda: (setattr(self, "feed_page", 1), self._load_feed())).pack(side="left", padx=(0, 12))

        pag = tk.Frame(search_row, bg=COLORS["bg_card"])
        pag.pack(side="right")
        self.lbl_feed_page = tk.Label(pag, text="Trang 1/1", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small_bold"])
        ttk.Button(pag, text="← Trước", style="Secondary.TButton", command=lambda: self._change_feed_page(-1)).pack(side="left", padx=2)
        self.lbl_feed_page.pack(side="left", padx=6)
        ttk.Button(pag, text="Sau →", style="Secondary.TButton", command=lambda: self._change_feed_page(1)).pack(side="left", padx=2)

        self.feed_scroll = ScrollableFrame(left_col, bg=COLORS["bg_app"])
        self.feed_scroll.pack(fill="both", expand=True)
        self._load_feed()

    def _select_feed_mood(self, mood_name: str) -> None:
        self.feed_mood_var.set(mood_name)
        self.feed_page = 1
        for m_key, btn in getattr(self, "_feed_mood_pills", {}).items():
            try:
                is_sel = m_key == mood_name
                btn.configure(
                    bg=COLORS["primary_soft"] if is_sel else COLORS["bg_app"],
                    fg=COLORS["primary_dark"] if is_sel else COLORS["text_muted"],
                    highlightbackground=COLORS["border_mint"] if is_sel else COLORS["border"],
                )
            except tk.TclError:
                pass
        self._load_feed()

    def _change_feed_page(self, delta: int) -> None:
        nxt = max(1, min(self.feed_total_pages, self.feed_page + delta))
        if nxt != self.feed_page:
            self.feed_page = nxt
            self._load_feed()

    def _load_feed(self) -> None:
        feed_payload = {
            "moodTag": self.feed_mood_var.get(),
            "keyword": self.feed_kw_var.get().strip() or None,
            "page": self.feed_page,
            "limit": 8,
        }
        self._run_bg(
            lambda p=feed_payload: self.tcp.request("posts.list", p),
            self._render_feed,
        )

    def _render_feed(self, res: Optional[dict[str, Any]], err: Optional[Exception]) -> None:
        if self.current_view != "feed" or not hasattr(self, "feed_scroll") or not self.feed_scroll.winfo_exists():
            return
        if err:
            messagebox.showerror("Lỗi tải bảng tin", str(err), parent=self.root)
            return
        data = res or {}
        posts = data.get("posts", [])
        self.feed_total_pages = int(data.get("totalPages", 1) or 1)
        self.lbl_feed_page.configure(text=f"Trang {data.get('page', 1)}/{self.feed_total_pages}")

        for w in self.feed_scroll.inner.winfo_children():
            w.destroy()
        self._render_post_list(self.feed_scroll.inner, posts, refresh_fn=self._load_feed)
        self._render_feed_insights(posts)

    def _render_feed_insights(self, posts: list[dict[str, Any]]) -> None:
        if not hasattr(self, "mood_pulse_body") or not self.mood_pulse_body.winfo_exists():
            return
        for w in self.mood_pulse_body.winfo_children():
            w.destroy()
        counts: dict[str, int] = {}
        for p in posts:
            tag = str(p.get("moodTag") or "Bình yên")
            counts[tag] = counts.get(tag, 0) + 1
        total = max(1, sum(counts.values()))
        palette = [COLORS["primary"], COLORS["info"], COLORS["warning"], "#10b981"]
        items = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:4]
        if not items:
            items = [("Bình yên", 0), ("Lo âu", 0)]
        for idx, (tag, cnt) in enumerate(items):
            pct = int(round((cnt / total) * 100)) if posts else 0
            row = tk.Frame(self.mood_pulse_body, bg=COLORS["bg_card"])
            row.pack(fill="x", pady=4)
            lbl_r = tk.Frame(row, bg=COLORS["bg_card"])
            lbl_r.pack(fill="x")
            tk.Label(lbl_r, text=tag, bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["small_bold"]).pack(side="left")
            tk.Label(lbl_r, text=f"{cnt} bài ({pct}%)", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"]).pack(side="right")
            track = tk.Frame(row, bg=COLORS["bg_subtle"], height=6)
            track.pack(fill="x", pady=(3, 0))
            track.pack_propagate(False)
            fill_w = max(8, int(290 * pct / 100)) if pct > 0 else 0
            if fill_w > 0:
                tk.Frame(track, bg=palette[idx % len(palette)], width=fill_w, height=6).pack(side="left", fill="y")

        if hasattr(self, "top_empathy_body") and self.top_empathy_body.winfo_exists():
            for w in self.top_empathy_body.winfo_children():
                w.destroy()
            ranked = sorted(posts, key=lambda p: int(p.get("likeCount") or p.get("like_count") or 0), reverse=True)[:3]
            if not ranked:
                tk.Label(self.top_empathy_body, text="Chưa có dữ liệu nổi bật.", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"]).pack(anchor="w")
                return
            for rp in ranked:
                likes = int(rp.get("likeCount") or rp.get("like_count") or 0)
                snippet = str(rp.get("content") or "").replace("\n", " ").strip()
                if len(snippet) > 62:
                    snippet = snippet[:59] + "..."
                item = tk.Frame(self.top_empathy_body, bg=COLORS["bg_app"], padx=8, pady=6, highlightbackground=COLORS["border"], highlightthickness=1)
                item.pack(fill="x", pady=3)
                tk.Label(item, text=f"{rp.get('anonymousName', 'Ẩn danh')}  •  ❤️ {likes}", bg=COLORS["bg_app"], fg=COLORS["primary_dark"], font=FONTS["small_bold"]).pack(anchor="w")
                tk.Label(item, text=snippet, bg=COLORS["bg_app"], fg=COLORS["text"], font=FONTS["small"], wraplength=290, justify="left").pack(anchor="w", pady=(2, 0))

    def _render_post_list(self, container: tk.Frame, posts: list[dict[str, Any]], refresh_fn: Callable[[], None], show_status: bool = False) -> None:
        if not posts:
            empty = make_card(container, pad=28, border_color=COLORS["border"])
            empty.pack(fill="x", pady=12)
            tk.Label(empty, text="Chưa có bài viết nào phù hợp bộ lọc.", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["h2"]).pack()
            return

        uid = (self.current_user or {}).get("userId")
        for post in posts:
            card = make_card(container, pad=16, border_color=COLORS["border"])
            card.pack(fill="x", pady=(0, 10))

            top = tk.Frame(card, bg=COLORS["bg_card"])
            top.pack(fill="x")
            av_lbl = tk.Label(top, bg=COLORS["bg_card"])
            av_lbl.pack(side="left", padx=(0, 10))
            av_url = post.get("avatarUrl") or "/images/avatars/avatar_whale.svg"
            self._run_bg(
                lambda u=av_url: load_pil_image(u, (38, 38), tcp_client=self.tcp, circle=True),
                lambda pil_img, _e, lbl=av_lbl, u=av_url: self._safe_set_image(lbl, pil_img, cache_key=(u, (38, 38), True)),
            )

            meta = tk.Frame(top, bg=COLORS["bg_card"])
            meta.pack(side="left", fill="x", expand=True)
            tk.Label(meta, text=post.get("anonymousName") or "Ẩn danh", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["bold"]).pack(anchor="w")
            tk.Label(meta, text=str(post.get("createdAt") or "")[:19].replace("T", " "), bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"]).pack(anchor="w")

            if post.get("moodTag"):
                make_badge(top, post["moodTag"], COLORS["primary_dark"], COLORS["primary_soft"], border_color=COLORS["border_mint"]).pack(side="right", padx=3)
            if post.get("isPrivate") or post.get("is_private"):
                make_badge(top, "🔒 Chỉ mình tôi", COLORS["info"], COLORS["info_soft"], border_color="#bfdbfe").pack(side="right", padx=3)
            if show_status and post.get("status"):
                st = post["status"]
                fg_s = COLORS["danger"] if st == "REJECTED" else COLORS["primary_dark"]
                bg_s = COLORS["danger_soft"] if st == "REJECTED" else COLORS["primary_soft"]
                make_badge(top, st, fg_s, bg_s).pack(side="right", padx=3)

            tk.Label(card, text=post.get("content", ""), bg=COLORS["bg_card"], fg=COLORS["text"], wraplength=660, justify="left", font=FONTS["body"]).pack(anchor="w", pady=(12, 8))

            if post.get("status") == "REJECTED" and post.get("rejectionReason"):
                tk.Label(card, text=f"⚠️ Lý do từ chối: {post['rejectionReason']}", bg=COLORS["danger_soft"], fg=COLORS["danger"], padx=10, pady=6, wraplength=640, justify="left", font=FONTS["small_bold"]).pack(fill="x", pady=(0, 8))

            img_url = post.get("imageUrl")
            if img_url:
                img_lbl = tk.Label(card, bg=COLORS["bg_card"])
                img_lbl.pack(anchor="w", pady=(2, 10))
                self._run_bg(
                    lambda iu=img_url: load_pil_image(iu, (380, 205), tcp_client=self.tcp),
                    lambda pil_img, _e, lbl=img_lbl, iu=img_url: self._safe_set_image(lbl, pil_img, cache_key=(iu, (380, 205), False)),
                )

            tk.Frame(card, bg=COLORS["bg_subtle"], height=1).pack(fill="x", pady=(4, 8))
            act = tk.Frame(card, bg=COLORS["bg_card"])
            act.pack(fill="x")
            liked = bool(post.get("userHasLiked") or post.get("user_has_liked"))
            saved = bool(post.get("userHasSaved") or post.get("user_has_saved"))
            like_cnt = int(post.get("likeCount") or post.get("like_count") or 0)
            cmt_cnt = int(post.get("commentCount") or post.get("comment_count") or 0)

            make_pill_button(
                act,
                f"{'❤️' if liked else '🤍'} {like_cnt} Đồng cảm",
                command=lambda pid=post["id"]: self._run_bg(lambda: self.tcp.request("posts.like", {"postId": pid}), lambda _r, _e: refresh_fn()),
                bg=COLORS["danger_soft"] if liked else COLORS["bg_app"],
                fg=COLORS["danger"] if liked else COLORS["text"],
                border_color="#fecaca" if liked else COLORS["border"],
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 6))

            make_pill_button(
                act,
                f"💬 {cmt_cnt} Bình luận",
                command=lambda pid=post["id"]: open_post_comments_dialog(self.root, self.tcp, self._run_bg, pid, uid or "", on_changed=refresh_fn),
                bg=COLORS["bg_app"],
                fg=COLORS["text"],
                border_color=COLORS["border"],
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 6))

            make_pill_button(
                act,
                "🔖 Đã lưu" if saved else "🔖 Lưu",
                command=lambda pid=post["id"]: self._run_bg(lambda: self.tcp.request("posts.save", {"postId": pid}), lambda _r, _e: refresh_fn()),
                bg=COLORS["primary_soft"] if saved else COLORS["bg_app"],
                fg=COLORS["primary_dark"] if saved else COLORS["text"],
                border_color=COLORS["border_mint"] if saved else COLORS["border"],
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 6))

            is_owner = (post.get("userId") or post.get("user_id")) == uid
            if is_owner:
                make_pill_button(
                    act,
                    "✏️ Sửa",
                    command=lambda p=post: open_post_composer_dialog(self.root, self.tcp, self._run_bg, existing_post=p, on_saved=lambda _r: refresh_fn()),
                    bg=COLORS["bg_app"],
                    fg=COLORS["text"],
                    border_color=COLORS["border"],
                    padx=10,
                    pady=4,
                ).pack(side="right", padx=3)
                make_pill_button(
                    act,
                    "🗑️ Xóa",
                    command=lambda pid=post["id"]: self._delete_own_post(pid, refresh_fn),
                    bg=COLORS["danger_soft"],
                    fg=COLORS["danger"],
                    active_bg="#fee2e2",
                    border_color="#fecaca",
                    padx=10,
                    pady=4,
                ).pack(side="right", padx=3)
            else:
                make_pill_button(
                    act,
                    "🚩 Báo cáo",
                    command=lambda pid=post["id"]: open_report_post_dialog(self.root, self.tcp, self._run_bg, pid),
                    bg=COLORS["bg_app"],
                    fg=COLORS["text_muted"],
                    border_color=COLORS["border"],
                    padx=10,
                    pady=4,
                ).pack(side="right")

    def _delete_own_post(self, post_id: str, refresh_fn: Callable[[], None]) -> None:
        if messagebox.askyesno("Xóa bài viết", "Bạn chắc chắn muốn xóa bài viết này?", parent=self.root):
            self._run_bg(lambda: self.tcp.request("posts.delete", {"postId": post_id}), lambda _r, _e: refresh_fn())

    def _safe_set_image(self, label: tk.Label, pil_img, cache_key: Optional[tuple[Any, ...]] = None) -> None:
        if pil_img is None:
            return
        try:
            if not label.winfo_exists():
                return
            photo = pil_to_photo_image(pil_img, master=self.root, cache_key=cache_key, photo_cache=self._photo_cache)
            if photo is not None:
                if len(self._photo_refs) > 250:
                    self._photo_refs.clear()
                self._photo_refs.append(photo)
                label.configure(image=photo)
        except tk.TclError:
            pass

    # ---- VIEW 2: CHAT 1-1 TCP + AI BUDDY + SAFETY SHIELD ----
    def _build_view_chat(self) -> None:
        paned = tk.PanedWindow(self.main_area, orient="horizontal", bg=COLORS["bg_app"], sashwidth=8)
        paned.pack(fill="both", expand=True, padx=20, pady=16)

        left = make_card(paned, pad=14, border_color=COLORS["border"])
        tk.Label(left, text="🎧 Kết nối Lắng nghe & AI", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h1"]).pack(anchor="w")
        tk.Label(
            left,
            text="Chat 1-1 P2P trực tiếp LAN • 0-byte lưu máy chủ",
            bg=COLORS["bg_card"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            wraplength=355,
            justify="left",
        ).pack(anchor="w", pady=(2, 10))

        self.btn_queue = ttk.Button(left, text="🎲 Ghép đôi ngẫu nhiên", style="Info.TButton", command=self._toggle_queue)
        self.btn_queue.pack(fill="x", pady=(0, 6))
        self.btn_seeker = ttk.Button(left, text="🟢 Bật 'Sẵn sàng lắng nghe'", style="Primary.TButton", command=self._toggle_seeker)
        self.btn_seeker.pack(fill="x", pady=(0, 10))

        cfg_box = tk.Frame(left, bg=COLORS["bg_app"], padx=10, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
        cfg_box.pack(fill="x", pady=(0, 10))
        tk.Label(cfg_box, text="Chủ đề & Ghi chú kết nối:", bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=FONTS["small_bold"]).pack(anchor="w")
        self.seeker_mood_var = tk.StringVar(master=self.root, value="Lắng nghe")
        self.seeker_note_var = tk.StringVar(master=self.root, value="Sẵn sàng lắng nghe tâm sự của bạn...")
        ttk.Combobox(cfg_box, textvariable=self.seeker_mood_var, values=["Lắng nghe", *MOOD_TAGS], state="readonly").pack(fill="x", pady=(4, 5))
        ttk.Entry(cfg_box, textvariable=self.seeker_note_var).pack(fill="x")

        tk.Label(left, text="Người lắng nghe & Trợ lý AI trực tuyến:", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["small_bold"]).pack(anchor="w", pady=(0, 4))
        self.seekers_scroll = ScrollableFrame(left, bg=COLORS["bg_card"])
        self.seekers_scroll.pack(fill="both", expand=True)
        paned.add(left, width=400)

        right = make_card(paned, pad=14, border_color=COLORS["border"])
        self.chat_header = tk.Frame(right, bg=COLORS["bg_card"])
        self.chat_header.pack(fill="x", pady=(0, 8))
        head_left = tk.Frame(self.chat_header, bg=COLORS["bg_card"])
        head_left.pack(side="left", fill="x", expand=True)
        self.lbl_chat_title = tk.Label(head_left, text="Chọn người lắng nghe hoặc Trợ lý AI bên trái", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h1"], anchor="w")
        self.lbl_chat_title.pack(anchor="w")
        self.lbl_p2p_badge = make_badge(head_left, "", COLORS["primary_dark"], COLORS["primary_soft"], border_color=COLORS["border_mint"])
        self.lbl_p2p_badge.configure(textvariable=self.p2p_badge_var)

        self.btn_leave_chat = ttk.Button(self.chat_header, text="🚪 Rời phòng", style="Danger.TButton", command=self._leave_chat)
        self.btn_safety = ttk.Button(self.chat_header, text="🛡️ AI Safety Shield", style="Warn.TButton", command=self._run_safety_shield)
        self.btn_report_p2p = ttk.Button(self.chat_header, text="🚩 Báo cáo vi phạm", style="Warn.TButton", command=self._open_p2p_report_dialog)
        self.btn_dismiss_closed = ttk.Button(self.chat_header, text="🧹 Xóa & Thoát", style="Danger.TButton", command=self._dismiss_closed_peer_chat)

        # Transport diagnostic bar
        self.diag_bar = tk.Frame(right, bg=COLORS["bg_app"], padx=10, pady=6, highlightbackground=COLORS["border"], highlightthickness=1)
        self.diag_bar.pack(fill="x", pady=(0, 8))
        self.lbl_diag_info = tk.Label(
            self.diag_bar,
            text="Kênh truyền: Chờ chọn phòng  |  Kiến trúc: Hybrid P2P TCP + Tracker Server",
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["small_bold"],
            anchor="w",
        )
        self.lbl_diag_info.pack(fill="x")

        self.safety_banner = tk.Frame(right, bg=COLORS["danger_soft"], padx=12, pady=8, highlightbackground="#fecaca", highlightthickness=1)
        self.lbl_safety_banner = tk.Label(self.safety_banner, text="", bg=COLORS["danger_soft"], fg=COLORS["danger"], wraplength=620, justify="left", font=FONTS["small_bold"])
        self.lbl_safety_banner.pack(fill="x")

        # Styled Bubble Message Area
        self.chat_scroll = ScrollableFrame(right, bg=COLORS["bg_app"])
        self.chat_scroll.pack(fill="both", expand=True, pady=(0, 6))

        self.lbl_typing = tk.Label(right, text="", bg=COLORS["bg_card"], fg=COLORS["primary_dark"], font=FONTS["small_bold"])
        self.lbl_typing.pack(anchor="w")

        inp = tk.Frame(right, bg=COLORS["bg_app"], padx=8, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
        inp.pack(fill="x", pady=(4, 0))
        self.ent_chat = ttk.Entry(inp)
        self.ent_chat.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.ent_chat.bind("<Return>", lambda _e: self._send_chat_message())
        self.ent_chat.bind("<KeyRelease>", self._on_chat_key_release)
        self.btn_chat_send = ttk.Button(inp, text="Gửi ➤", style="Primary.TButton", command=self._send_chat_message)
        self.btn_chat_send.pack(side="left")

        paned.add(right)
        self._load_seekers()
        self._render_chat_panel()

    def _load_seekers(self) -> None:
        self._run_bg(
            lambda: self.tcp.request("chat.seekers.list"),
            self._render_seekers_list,
        )

    def _render_seekers_list(self, res: Optional[dict[str, Any]], err: Optional[Exception]) -> None:
        if self.current_view != "chat" or not hasattr(self, "seekers_scroll") or not self.seekers_scroll.winfo_exists():
            return
        if err:
            return
        data = res or {}
        self.is_seeker_active = bool(data.get("isMySeekerActive"))
        self.btn_seeker.configure(
            text="🔴 Tắt 'Sẵn sàng lắng nghe'" if self.is_seeker_active else "🟢 Bật 'Sẵn sàng lắng nghe'",
            style="Danger.TButton" if self.is_seeker_active else "Primary.TButton",
        )
        for w in self.seekers_scroll.inner.winfo_children():
            w.destroy()

        bot_themes = [
            ("#ecfdf5", "#a7f3d0", COLORS["primary_dark"], "#d1fae5"),
            ("#eff6ff", "#bfdbfe", COLORS["info"], "#dbeafe"),
            ("#fffbeb", "#fde68a", COLORS["warning"], "#fef3c7"),
        ]
        bot_idx = 0
        for s in data.get("seekers", []):
            is_bot = bool(s.get("isBot"))
            if is_bot:
                bg_c, bd_c, fg_c, pill_bg = bot_themes[bot_idx % len(bot_themes)]
                bot_idx += 1
            else:
                bg_c, bd_c, fg_c, pill_bg = COLORS["bg_app"], COLORS["border"], COLORS["text"], "#d1fae5"

            card = make_card(self.seekers_scroll.inner, pad=10, bg=bg_c, border_color=bd_c)
            card.pack(fill="x", pady=4)
            head = tk.Frame(card, bg=bg_c)
            head.pack(fill="x")
            tk.Label(head, text=s.get("anonymousName", "Ẩn danh"), bg=bg_c, fg=COLORS["text"], font=FONTS["bold"]).pack(side="left")
            if is_bot:
                make_badge(head, "AI • Lưu LS", fg_c, pill_bg).pack(side="right")
            else:
                p_badge = "🟢 P2P Direct" if s.get("p2pReady") else "🟡 Relay"
                p_fg = COLORS["primary_dark"] if s.get("p2pReady") else COLORS["warning"]
                p_bg = COLORS["primary_soft"] if s.get("p2pReady") else COLORS["warning_soft"]
                make_badge(head, p_badge, p_fg, p_bg).pack(side="right")

            tk.Label(
                card,
                text=f"[{s.get('moodTag', 'Lắng nghe')}] {s.get('note', '')}",
                bg=bg_c,
                fg=COLORS["text_muted"],
                font=FONTS["small"],
                wraplength=335,
                justify="left",
            ).pack(anchor="w", pady=(4, 6))

            if is_bot:
                make_pill_button(
                    card,
                    "💬 Tâm sự cùng AI ➤",
                    command=lambda sk=s: self._open_ai_buddy(sk["id"], sk["anonymousName"]),
                    bg=fg_c,
                    fg="#ffffff",
                    active_bg=fg_c,
                    border_color=fg_c,
                    padx=10,
                    pady=4,
                ).pack(anchor="e")
            else:
                make_pill_button(
                    card,
                    "🔗 Kết nối 1-1 P2P ➤",
                    command=lambda cid=s["connId"]: self._request_peer_chat(cid),
                    bg=COLORS["info"],
                    fg="#ffffff",
                    active_bg="#1d4ed8",
                    border_color=COLORS["info"],
                    padx=10,
                    pady=4,
                ).pack(anchor="e")

    def _toggle_seeker(self) -> None:
        if self.is_seeker_active:
            self._run_bg(lambda: self.tcp.request("chat.seeker.unregister"), lambda _r, _e: self._load_seekers())
        else:
            seeker_payload = self._with_p2p_endpoint({
                "moodTag": self.seeker_mood_var.get(),
                "note": self.seeker_note_var.get(),
            })
            self._run_bg(
                lambda p=seeker_payload: self.tcp.request("chat.seeker.register", p),
                lambda _r, _e: self._load_seekers(),
            )

    def _toggle_queue(self) -> None:
        if self.in_queue:
            self.in_queue = False
            self.btn_queue.configure(text="🎲 Ghép đôi ngẫu nhiên")
            self._run_bg(lambda: self.tcp.request("chat.queue.leave"))
        else:
            self.in_queue = True
            self.btn_queue.configure(text="⏳ Đang tìm... (Bấm để hủy)")
            queue_payload = self._with_p2p_endpoint({"topic": self.seeker_mood_var.get()})
            self._run_bg(
                lambda p=queue_payload: self.tcp.request("chat.queue.join", p),
                lambda res, err: (
                    setattr(self, "in_queue", False) or self.btn_queue.configure(text="🎲 Ghép đôi ngẫu nhiên")
                    if err
                    else None
                ),
            )

    def _request_peer_chat(self, target_conn_id: str) -> None:
        def _done(res, err):
            if err:
                messagebox.showerror("Không thể kết nối", str(err), parent=self.root)
            elif (res or {}).get("status") == "pending":
                self._append_system_chat_line(f"⏳ Đã gửi lời mời tới {res.get('targetName')}, đang chờ chấp nhận...")

        req_payload = self._with_p2p_endpoint({"targetId": target_conn_id, "topic": self.seeker_mood_var.get()})
        self._run_bg(
            lambda p=req_payload: self.tcp.request("chat.request.send", p),
            _done,
        )

    def _open_ai_buddy(self, mock_id: str, bot_name: str) -> None:
        if self.chat_mode == "peer_closed":
            self._dismiss_closed_peer_chat(render=False, notify_tracker=True)
        if self.active_room_id:
            self.p2p_node.close_room(self.active_room_id, notify_peer=True, reason="Đối phương đã chuyển sang trò chuyện cùng AI.")
            if self.tcp.connected:
                self._run_bg(lambda: self.tcp.request("chat.room.leave"))
            self.active_room_id = None
        self.chat_mode = "ai"
        self.active_mock_id = mock_id
        self.active_peer_name = bot_name
        self.active_peer_user_id = None
        self.active_topic = ""
        self.p2p_transport_mode = None
        self.p2p_remote_endpoint = None
        self.closed_room_meta = None
        self._active_safety_alert = None
        self.chat_messages = []
        if self.current_view != "chat":
            self.switch_view("chat")
        self._render_chat_panel()

        def _loaded(res, err):
            if err:
                return
            saved = (res or {}).get("messages", [])
            if saved:
                self.chat_messages = [
                    {
                        "sender": "Bạn" if m.get("sender") == "user" else bot_name,
                        "senderRole": "me" if m.get("sender") == "user" else "ai",
                        "text": m.get("message", ""),
                    }
                    for m in saved
                ]
                self._render_chat_messages()
            else:
                self._run_bg(
                    lambda: self.tcp.request("ai.greet", {"mockId": mock_id}),
                    lambda gr, ge: (
                        self.chat_messages.append({"sender": bot_name, "senderRole": "ai", "text": (gr or {}).get("greeting", "Chào bạn!")}) or self._render_chat_messages()
                        if not ge
                        else None
                    ),
                )

        self._run_bg(lambda: self.tcp.request("ai.history", {"mockId": mock_id}), _loaded)

    def _update_p2p_badge_ui(self) -> None:
        text = ""
        fg = COLORS["primary_dark"]
        bg = COLORS["primary_soft"]
        if self.chat_mode == "peer" and self.active_room_id:
            if self.p2p_transport_mode == "DIRECT":
                if self.tcp.connected:
                    text = "🟢 P2P Direct"
                else:
                    text = "🟢 P2P Direct (Tracker Offline — Chat tiếp tục)"
                fg = COLORS["primary_dark"]
                bg = COLORS["primary_soft"]
            elif self.p2p_transport_mode == "RELAY":
                text = "🟡 P2P Relay"
                fg = COLORS["warning"]
                bg = COLORS["warning_soft"]
            else:
                text = "⏳ Đang đàm phán P2P..."
                fg = COLORS["info"]
                bg = COLORS["info_soft"]
        elif self.chat_mode == "peer_closed":
            text = "🔒 Phòng đã đóng (Chỉ đọc RAM)"
            fg = COLORS["danger"]
            bg = COLORS["danger_soft"]

        self.p2p_badge_var.set(text)
        if self.current_view == "chat" and hasattr(self, "lbl_p2p_badge"):
            try:
                if not self.lbl_p2p_badge.winfo_exists():
                    return
                if text:
                    self.lbl_p2p_badge.configure(fg=fg, bg=bg)
                    if self.lbl_p2p_badge.winfo_manager() != "pack":
                        self.lbl_p2p_badge.pack(anchor="w", pady=(4, 0))
                else:
                    self.lbl_p2p_badge.pack_forget()
                if hasattr(self, "lbl_diag_info") and self.lbl_diag_info.winfo_exists():
                    if self.chat_mode == "peer" and self.active_room_id:
                        ep = self.p2p_remote_endpoint or "Đang trao đổi IP/Port..."
                        mode_s = self.p2p_transport_mode or "NEGOTIATING"
                        self.lbl_diag_info.configure(
                            text=f"Phòng: {self.active_room_id}  |  Vận chuyển: {mode_s}  |  Endpoint: {ep}  |  Lưu trữ: 0-byte RAM-Only"
                        )
                    elif self.chat_mode == "ai" and self.active_mock_id:
                        self.lbl_diag_info.configure(
                            text=f"Trợ lý AI: {self.active_peer_name}  |  Kênh: HELI-TCP/1.0  |  Lưu trữ: MySQL / store.json (Có lịch sử)"
                        )
                    elif self.chat_mode == "peer_closed":
                        self.lbl_diag_info.configure(
                            text="Trạng thái: Phòng đã đóng  |  Lịch sử chỉ lưu tạm trên RAM để hỗ trợ Báo cáo vi phạm"
                        )
                    else:
                        self.lbl_diag_info.configure(
                            text="Kênh truyền: Chờ chọn phòng  |  Kiến trúc: Hybrid P2P TCP + Tracker Server"
                        )
            except tk.TclError:
                pass

    def _render_chat_panel(self) -> None:
        if self.current_view != "chat" or not hasattr(self, "lbl_chat_title") or not self.lbl_chat_title.winfo_exists():
            self._update_p2p_badge_ui()
            return
        self.btn_seeker.configure(
            text="🔴 Tắt 'Sẵn sàng lắng nghe'" if self.is_seeker_active else "🟢 Bật 'Sẵn sàng lắng nghe'",
            style="Danger.TButton" if self.is_seeker_active else "Primary.TButton",
        )
        self.btn_queue.configure(text="⏳ Đang tìm... (Bấm để hủy)" if self.in_queue else "🎲 Ghép đôi ngẫu nhiên")
        if self.chat_mode not in ("peer", "peer_closed"):
            self._active_safety_alert = None
            self.safety_banner.pack_forget()
        elif self._active_safety_alert is not None:
            risk, advice, emergency = self._active_safety_alert
            self._show_safety_banner(risk, advice, emergency)
        for btn in (self.btn_safety, self.btn_leave_chat, self.btn_report_p2p, self.btn_dismiss_closed):
            btn.pack_forget()

        if self.chat_mode == "peer" and self.active_room_id:
            self.lbl_chat_title.configure(text=f"💬 {self.active_peer_name}  •  0-byte RAM-Only")
            self.btn_safety.pack(side="right", padx=(0, 6))
            self.btn_leave_chat.pack(side="right")
            self.ent_chat.configure(state="normal")
            self.btn_chat_send.configure(state="normal")
        elif self.chat_mode == "peer_closed" and self.closed_room_meta:
            peer_n = self.closed_room_meta.get("peerName") or self.active_peer_name or "Đối phương"
            self.lbl_chat_title.configure(text=f"💬 {peer_n}  •  Phòng đã đóng (Chỉ đọc RAM)")
            self.btn_report_p2p.pack(side="right", padx=(0, 6))
            self.btn_dismiss_closed.pack(side="right")
            self.ent_chat.configure(state="disabled")
            self.btn_chat_send.configure(state="disabled")
        elif self.chat_mode == "ai" and self.active_mock_id:
            self.lbl_chat_title.configure(text=f"🤖 {self.active_peer_name}  •  Lịch sử được lưu")
            self.btn_safety.pack(side="right", padx=(0, 6))
            self.ent_chat.configure(state="normal")
            self.btn_chat_send.configure(state="normal")
        else:
            self.lbl_chat_title.configure(text="Chọn người lắng nghe hoặc Trợ lý AI bên trái để bắt đầu")
            self.ent_chat.configure(state="normal")
            self.btn_chat_send.configure(state="normal")
        self._update_p2p_badge_ui()
        self._render_chat_messages()

    def _on_chat_key_release(self, _event=None) -> None:
        if self.chat_mode != "peer" or not self.active_room_id:
            return
        if self.p2p_transport_mode == "DIRECT" and self.p2p_node.is_connected(self.active_room_id):
            is_typing = bool(self.ent_chat.get().strip())
            if is_typing != self._p2p_typing_sent:
                self._p2p_typing_sent = is_typing
                my_name = (self.current_user or {}).get("anonymousName") or "Ẩn danh"
                self.p2p_node.send_typing(self.active_room_id, is_typing, my_name)

    def _append_system_chat_line(self, text: str) -> None:
        self.chat_messages.append({"sender": "Hệ thống", "senderRole": "sys", "text": text})
        self._render_chat_messages()

    def _render_chat_messages(self) -> None:
        if self.current_view != "chat" or not hasattr(self, "chat_scroll") or not self.chat_scroll.winfo_exists():
            return
        inner = self.chat_scroll.inner
        for w in inner.winfo_children():
            w.destroy()

        if not self.chat_messages:
            empty = make_card(inner, pad=18, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
            empty.pack(fill="x", padx=28, pady=32)
            tk.Label(
                empty,
                text="🔒 Không gian trò chuyện riêng tư & bảo mật",
                bg=COLORS["primary_soft"],
                fg="#064e3b",
                font=FONTS["h2"],
            ).pack()
            tk.Label(
                empty,
                text="• Chọn 'Ghép đôi ngẫu nhiên' hoặc nhấn 'Kết nối 1-1 P2P' ở cột trái để kết nối TCP Peer-to-Peer trực tiếp.\n• Hoặc chọn một Trợ lý AI Buddy để trò chuyện và lưu lại nhật ký đồng hành.",
                bg=COLORS["primary_soft"],
                fg=COLORS["primary_dark"],
                font=FONTS["small"],
                wraplength=540,
                justify="center",
            ).pack(pady=(6, 0))
            return

        my_id = (self.current_user or {}).get("userId")
        for m in self.chat_messages:
            role = m.get("senderRole")
            text = str(m.get("text") or "")
            row = tk.Frame(inner, bg=COLORS["bg_app"], padx=10, pady=4)
            row.pack(fill="x")

            if role == "sys":
                pill = tk.Frame(
                    row,
                    bg=COLORS["primary_soft"],
                    padx=12,
                    pady=6,
                    highlightbackground=COLORS["border_mint"],
                    highlightthickness=1,
                )
                pill.pack(anchor="center")
                tk.Label(
                    pill,
                    text=text,
                    bg=COLORS["primary_soft"],
                    fg=COLORS["primary_dark"],
                    font=FONTS["small_bold"],
                    wraplength=540,
                    justify="center",
                ).pack()
            elif role == "admin":
                adm = tk.Frame(
                    row,
                    bg=COLORS["danger_soft"],
                    padx=14,
                    pady=8,
                    highlightbackground="#fecaca",
                    highlightthickness=1,
                )
                adm.pack(fill="x", padx=24)
                tk.Label(adm, text="🛡️ THÔNG BÁO TỪ QUẢN TRỊ VIÊN", bg=COLORS["danger_soft"], fg=COLORS["danger"], font=FONTS["small_bold"]).pack(anchor="w")
                tk.Label(adm, text=text, bg=COLORS["danger_soft"], fg=COLORS["text"], font=FONTS["body"], wraplength=540, justify="left").pack(anchor="w", pady=(2, 0))
            elif role == "me" or m.get("senderId") == my_id or m.get("sender") == "Bạn":
                bub = tk.Frame(
                    row,
                    bg=COLORS["primary_dark"],
                    padx=13,
                    pady=8,
                    highlightbackground=COLORS["primary_dark"],
                    highlightthickness=1,
                )
                bub.pack(side="right", anchor="e", padx=(80, 0))
                tk.Label(bub, text="Bạn", bg=COLORS["primary_dark"], fg="#d1fae5", font=("Segoe UI", 8, "bold")).pack(anchor="e")
                tk.Label(bub, text=text, bg=COLORS["primary_dark"], fg="#ffffff", font=FONTS["body"], wraplength=480, justify="left").pack(anchor="w", pady=(1, 0))
            else:
                sender_label = m.get("sender") or self.active_peer_name or "Đối phương"
                bub = tk.Frame(
                    row,
                    bg=COLORS["bg_card"],
                    padx=13,
                    pady=8,
                    highlightbackground=COLORS["border"],
                    highlightthickness=1,
                )
                bub.pack(side="left", anchor="w", padx=(0, 80))
                tk.Label(bub, text=sender_label, bg=COLORS["bg_card"], fg=COLORS["primary_dark"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
                tk.Label(bub, text=text, bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["body"], wraplength=480, justify="left").pack(anchor="w", pady=(1, 0))

        self.chat_scroll.scroll_to_bottom()

    def _send_chat_message(self) -> None:
        if self.chat_mode == "peer_closed":
            return
        text = self.ent_chat.get().strip()
        if not text:
            return
        if self.chat_mode == "peer" and self.active_room_id:
            room_id = self.active_room_id
            my_id = str((self.current_user or {}).get("userId") or "")
            my_name = str((self.current_user or {}).get("anonymousName") or "Bạn")

            if self.p2p_node.is_connected(room_id):
                self.ent_chat.delete(0, "end")
                if self._p2p_typing_sent:
                    self._p2p_typing_sent = False
                    self.p2p_node.send_typing(room_id, False, my_name)
                if self.p2p_transport_mode != "DIRECT":
                    self.p2p_transport_mode = "DIRECT"
                    self._update_p2p_badge_ui()
                try:
                    sent_msg = self.p2p_node.send_chat_message(room_id, text, my_name, my_id)
                except (OSError, RuntimeError) as exc:
                    self._append_system_chat_line(f"⚠️ Không thể gửi tin P2P trực tiếp: {exc}")
                    return
                self.chat_messages.append({**sent_msg, "senderRole": "me"})
                self._render_chat_messages()
                self._apply_local_safety_shield(my_name, text)
                return

            if self.p2p_transport_mode == "NEGOTIATING":
                self._append_system_chat_line("⏳ Đang thiết lập kênh P2P, vui lòng chờ giây lát...")
                return

            if self.p2p_transport_mode == "DIRECT":
                self._append_system_chat_line("⚠️ Kết nối P2P trực tiếp đã ngắt.")
                return

            self.ent_chat.delete(0, "end")
            self.chat_messages.append({
                "sender": my_name,
                "senderId": my_id,
                "senderRole": "me",
                "text": text,
                "timestamp": int(time.time() * 1000),
            })
            self._render_chat_messages()

            def _sent(res, err):
                if err:
                    self._append_system_chat_line(f"⚠️ Không gửi được: {err}")
                    return
                msg = (res or {}).get("message") or {}
                if msg.get("riskLevel") in ("WARNING", "DANGER"):
                    safety = heuristic_risk_analysis(f"{my_name}: {text}")
                    advice = (
                        safety.get("advice")
                        if safety.get("risk_level") in ("WARNING", "DANGER")
                        else "Phát hiện nội dung có dấu hiệu rủi ro, lừa đảo hoặc ngôn từ thù ghét! Hãy cẩn trọng."
                    )
                    self._show_safety_banner(msg["riskLevel"], advice, bool(safety.get("emergency_alert")) or msg["riskLevel"] == "DANGER")

            self._run_bg(lambda: self.tcp.request("chat.relay.send", {"roomId": room_id, "text": text}), _sent)

        elif self.chat_mode == "ai" and self.active_mock_id:
            self.ent_chat.delete(0, "end")
            self.chat_messages.append({"sender": "Bạn", "senderRole": "me", "text": text})
            self._render_chat_messages()
            mock_id = self.active_mock_id
            bot_name = self.active_peer_name

            def _replied(res, err):
                if err:
                    self._append_system_chat_line(f"⚠️ Lỗi AI: {err}")
                    return
                self.chat_messages.append({"sender": bot_name, "senderRole": "ai", "text": (res or {}).get("reply", "")})
                self._render_chat_messages()

            self._run_bg(lambda: self.tcp.request("ai.chat", {"message": text, "mockId": mock_id, "peerName": bot_name}, timeout=30.0), _replied)
        else:
            messagebox.showinfo("Chưa vào phòng chat", "Hãy chọn người lắng nghe, ghép đôi ngẫu nhiên, hoặc chọn Trợ lý AI.", parent=self.root)

    def _leave_chat(self) -> None:
        if self.chat_mode == "peer_closed":
            self._dismiss_closed_peer_chat()
            return
        if not self.active_room_id:
            return
        room_id = self.active_room_id
        self._p2p_handshake_gen += 1
        self.p2p_node.close_room(room_id, notify_peer=True, reason="Đối phương đã rời khỏi cuộc trò chuyện P2P.")
        self._clear_chat_runtime_state()
        if self.current_view == "chat":
            self._render_chat_panel()

        if self.tcp.connected:
            self._run_bg(
                lambda: self.tcp.request("chat.room.leave"),
                lambda _r, _e: self._load_seekers() if self.current_view == "chat" and self.tcp.connected else None,
            )

    def _open_p2p_report_dialog(self) -> None:
        meta = self.closed_room_meta or {}
        target_uid = str(meta.get("peerUserId") or self.active_peer_user_id or "").strip()
        if not target_uid:
            messagebox.showwarning("Không thể báo cáo", "Không xác định được mã người dùng đối phương.", parent=self.root)
            return
        if not self.tcp.connected:
            messagebox.showwarning("Chưa kết nối Tracker", "Đang mất kết nối tới Tracker Server. Vui lòng chờ kết nối lại rồi gửi báo cáo.", parent=self.root)
            return
        open_report_p2p_dialog(
            self.root,
            self.tcp,
            self._run_bg,
            meta.get("roomId") or self.active_room_id,
            target_uid,
            str(meta.get("peerName") or self.active_peer_name or "Đối phương"),
            list(self.chat_messages),
            on_submitted=lambda _res: self._append_system_chat_line("🚩 Đã gửi báo cáo vi phạm cho Quản trị viên.") if self.current_view == "chat" else None,
        )

    def _display_safety_shield_result(self, r: dict[str, Any], source_label: str = "AI Safety Shield") -> None:
        risk = r.get("risk_level", "SAFE")
        advice = r.get("advice", "")
        issues = "\n• ".join(r.get("flagged_issues") or [])
        if risk in ("WARNING", "DANGER"):
            self._show_safety_banner(risk, advice, bool(r.get("emergency_alert")))
        extra = "\n\n📞 Tổng đài Quốc gia: 111  |  Đường dây nóng Ngày Mai: 1900 6006" if r.get("emergency_alert") else ""
        messagebox.showinfo(f"🛡️ Kết quả {source_label}: {risk}", f"Dấu hiệu:\n• {issues}\n\nLời khuyên:\n{advice}{extra}", parent=self.root)

    def _run_safety_shield(self) -> None:
        msgs = [{"sender": m.get("sender", "User"), "text": m.get("text", "")} for m in self.chat_messages if m.get("senderRole") != "sys"]
        if not msgs:
            messagebox.showinfo("Chưa có tin nhắn", "Hãy trò chuyện trước khi quét AI Safety Shield.", parent=self.root)
            return

        if (
            self.chat_mode in ("peer", "peer_closed")
            and (self.p2p_transport_mode == "DIRECT" or not self.tcp.connected)
        ):
            formatted = "\n".join(f"{m['sender']}: {m['text']}" for m in msgs[-15:])
            self._display_safety_shield_result(heuristic_risk_analysis(formatted), source_label="Safety Shield (Local)")
            return

        def _done(res, err):
            if err:
                messagebox.showerror("Lỗi Safety Shield", str(err), parent=self.root)
                return
            self._display_safety_shield_result((res or {}).get("result") or {}, source_label="AI Safety Shield")

        self._run_bg(lambda: self.tcp.request("ai.safety_shield", {"messages": msgs}, timeout=25.0), _done)

    def _show_safety_banner(self, risk: str, advice: str, emergency: bool) -> None:
        self._active_safety_alert = (risk, advice, bool(emergency))
        if self.current_view != "chat" or not hasattr(self, "safety_banner"):
            return
        hotline = "  |  📞 KHẨN CẤP: 111 hoặc 1900 6006" if emergency else ""
        self.lbl_safety_banner.configure(text=f"🛡️ SAFETY SHIELD [{risk}]: {advice}{hotline}")
        self.safety_banner.pack(fill="x", before=self.chat_scroll, pady=(0, 6))

    # ---- VIEW 3: MOOD & 7-DAY CHALLENGE ----
    def _build_view_mood(self) -> None:
        sf = ScrollableFrame(self.main_area, bg=COLORS["bg_app"])
        sf.pack(fill="both", expand=True, padx=24, pady=16)

        hero = make_card(sf.inner, pad=16, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
        hero.pack(fill="x", pady=(0, 12))
        tk.Label(hero, text="📊 Theo dõi Cảm xúc & Thử thách 7 ngày", bg=COLORS["primary_soft"], fg="#064e3b", font=FONTS["hero"]).pack(anchor="w")
        tk.Label(
            hero,
            text="Ghi nhận cảm xúc mỗi ngày để AI phân tích xu hướng tinh thần và đồng hành qua thử thách tự chăm sóc.",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small"],
        ).pack(anchor="w", pady=(2, 0))

        # 4 KPI Summary Cards
        kpi_row = tk.Frame(sf.inner, bg=COLORS["bg_app"])
        kpi_row.pack(fill="x", pady=(0, 12))
        kpi_vars: dict[str, tk.StringVar] = {}
        kpi_specs = [
            ("dominant", "Cảm xúc chủ đạo", COLORS["primary_soft"], COLORS["border_mint"], COLORS["primary_dark"]),
            ("avg", "Điểm trung bình", COLORS["info_soft"], "#bfdbfe", COLORS["info"]),
            ("days", "Tổng ngày ghi nhận", COLORS["warning_soft"], "#fde68a", COLORS["warning"]),
            ("chal", "Tiến độ thử thách", COLORS["bg_card"], COLORS["border"], COLORS["text"]),
        ]
        for idx, (k, title, bg_c, bd_c, fg_c) in enumerate(kpi_specs):
            v = tk.StringVar(master=self.root, value="—")
            kpi_vars[k] = v
            c = make_card(kpi_row, pad=12, bg=bg_c, border_color=bd_c)
            c.pack(side="left", fill="x", expand=True, padx=(0, 10 if idx < 3 else 0))
            tk.Label(c, text=title, bg=bg_c, fg=COLORS["text_muted"], font=FONTS["small_bold"]).pack(anchor="w")
            tk.Label(c, textvariable=v, bg=bg_c, fg=fg_c, font=FONTS["h1"]).pack(anchor="w", pady=(3, 0))

        # Check-in card
        checkin = make_card(sf.inner, pad=16, border_color=COLORS["border"])
        checkin.pack(fill="x", pady=(0, 12))
        tk.Label(checkin, text="Check-in tâm trạng hôm nay", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(anchor="w")

        row = tk.Frame(checkin, bg=COLORS["bg_card"], pady=8)
        row.pack(fill="x")
        m_var = tk.StringVar(value=MOOD_TAGS[4])
        i_var = tk.IntVar(value=3)
        n_var = tk.StringVar()
        ttk.Combobox(row, textvariable=m_var, values=MOOD_TAGS, state="readonly", width=14).pack(side="left", padx=(0, 10))
        tk.Label(row, text="Cường độ (1-5):", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Spinbox(row, from_=1, to=5, textvariable=i_var, width=4).pack(side="left", padx=(4, 10))
        ttk.Entry(row, textvariable=n_var, width=36).pack(side="left", fill="x", expand=True, padx=(0, 8))

        def _save_mood():
            self._run_bg(
                lambda: self.tcp.request("mood.checkin", {"mood": m_var.get(), "intensity": i_var.get(), "note": n_var.get()}, timeout=25.0),
                lambda res, err: (
                    messagebox.showerror("Lỗi", str(err), parent=self.root)
                    if err
                    else (messagebox.showinfo("Thành công", (res or {}).get("message", "Đã lưu."), parent=self.root), _load_mood_all())
                ),
            )

        ttk.Button(row, text="💾 Lưu hôm nay", style="Primary.TButton", command=_save_mood).pack(side="left")

        stats_card = make_card(sf.inner, pad=16, border_color=COLORS["border"])
        stats_card.pack(fill="x", pady=(0, 12))
        tk.Label(stats_card, text="📈 Biểu đồ cảm xúc gần đây & Phân tích AI", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(anchor="w")
        lbl_advice = tk.Label(stats_card, text="Đang tải thống kê...", bg=COLORS["primary_soft"], fg=COLORS["primary_dark"], padx=12, pady=8, wraplength=820, justify="left", font=FONTS["small_bold"])
        lbl_advice.pack(fill="x", pady=(8, 10))
        chart_canvas = tk.Canvas(stats_card, height=180, bg="#ffffff", highlightthickness=0)
        chart_canvas.pack(fill="x")

        chal_card = make_card(sf.inner, pad=16, border_color=COLORS["border"])
        chal_card.pack(fill="x")
        tk.Label(chal_card, text="🌱 Thử thách 7 ngày Tự chăm sóc bản thân", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(anchor="w", pady=(0, 8))
        chal_box = tk.Frame(chal_card, bg=COLORS["bg_card"])
        chal_box.pack(fill="x")

        def _load_mood_all():
            def _got_stats(res, err):
                if err or self.current_view != "mood" or not lbl_advice.winfo_exists() or not chart_canvas.winfo_exists():
                    return
                st = (res or {}).get("stats") or {}
                kpi_vars["dominant"].set(f"{st.get('dominantEmoji', '')} {st.get('dominantMood', 'Bình yên')}")
                kpi_vars["avg"].set(f"{st.get('averageScore', 0)} / 5")
                kpi_vars["days"].set(f"{st.get('totalLogs', 0)} ngày")
                lbl_advice.configure(text=f"💡 AI Đồng hành: {st.get('advice', '')}")
                chart_canvas.delete("all")
                chart_canvas.update_idletasks()
                cw = max(620, chart_canvas.winfo_width() or 760)
                base_y = 148
                for lv in range(1, 6):
                    gy = base_y - lv * 24
                    chart_canvas.create_line(36, gy, cw - 20, gy, fill=COLORS["bg_subtle"], dash=(3, 3))
                    chart_canvas.create_text(18, gy, text=str(lv), font=FONTS["small"], fill=COLORS["text_muted"])
                chart_canvas.create_line(36, base_y, cw - 20, base_y, fill=COLORS["border"])
                days = st.get("recentDays", [])
                step = max(72, (cw - 80) // max(1, len(days)))
                for idx, d in enumerate(days):
                    x0 = 48 + idx * step
                    score = int(d.get("score") or 1)
                    h = score * 24
                    bar_col = COLORS["primary"] if score >= 3 else COLORS["warning"]
                    chart_canvas.create_rectangle(x0, base_y - h, x0 + 44, base_y, fill=bar_col, outline="")
                    chart_canvas.create_text(x0 + 22, base_y + 14, text=str(d.get("date", ""))[5:], font=FONTS["small"], fill=COLORS["text_muted"])
                    chart_canvas.create_text(x0 + 22, base_y - h - 10, text=f"{score}/5", font=FONTS["small_bold"], fill=COLORS["text"])

            def _got_chal(res, err):
                if err or self.current_view != "mood" or not chal_box.winfo_exists():
                    return
                for w in chal_box.winfo_children():
                    w.destroy()
                ch = (res or {}).get("challenge") or {}
                tasks = ch.get("tasks", [])
                done_days = sum(1 for d in tasks if d.get("isCompleted"))
                kpi_vars["chal"].set(f"{done_days} / {len(tasks) or 7} ngày")
                for day in tasks:
                    day_num = day.get("day")
                    is_done = bool(day.get("isCompleted"))
                    bg_d = COLORS["primary_soft"] if is_done else COLORS["bg_app"]
                    bd_d = COLORS["border_mint"] if is_done else COLORS["border"]
                    dframe = tk.Frame(chal_box, bg=bg_d, padx=12, pady=10, highlightbackground=bd_d, highlightthickness=1)
                    dframe.pack(fill="x", pady=4)
                    done_mark = "✅" if is_done else "⬜"
                    tk.Label(dframe, text=f"{done_mark} Ngày {day_num}: {day.get('title')}", bg=bg_d, fg=COLORS["text"], font=FONTS["bold"]).pack(anchor="w")
                    for sub in day.get("subTasks", []):
                        s_done = bool(sub.get("isCompleted"))
                        ttk.Button(
                            dframe,
                            text=f"{'☑' if s_done else '☐'} {sub.get('title')}",
                            style="Secondary.TButton",
                            command=lambda di=day_num, sid=sub["id"]: self._run_bg(
                                lambda: self.tcp.request("mood.challenge.toggle", {"dayIndex": di, "subTaskId": sid, "allowFuture": True}),
                                lambda _r, e: messagebox.showerror("Không thể cập nhật", str(e), parent=self.root) if e else _load_mood_all(),
                            ),
                        ).pack(anchor="w", padx=16, pady=2)

            self._run_bg(lambda: self.tcp.request("mood.stats"), _got_stats)
            self._run_bg(lambda: self.tcp.request("mood.challenge.list"), _got_chal)

        _load_mood_all()

    # ---- VIEW 4: RELAX ----
    def _build_view_relax(self) -> None:
        body = ScrollableFrame(self.main_area, bg=COLORS["bg_app"])
        body.pack(fill="both", expand=True, padx=24, pady=16)

        hero = make_card(body.inner, pad=16, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
        hero.pack(fill="x", pady=(0, 12))
        tk.Label(hero, text="🧘 Không gian Thư giãn & Hít thở 4-7-8", bg=COLORS["primary_soft"], fg="#064e3b", font=FONTS["hero"]).pack(anchor="w")
        tk.Label(
            hero,
            text="Chậm lại một nhịp để điều hòa nhịp tim và đưa tâm trí trở về hiện tại.",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small"],
        ).pack(anchor="w", pady=(2, 0))

        cols = tk.Frame(body.inner, bg=COLORS["bg_app"])
        cols.pack(fill="both", expand=True)

        bcard = make_card(cols, pad=20, border_color=COLORS["border"])
        bcard.pack(side="left", fill="both", expand=True, padx=(0, 12))
        tk.Label(bcard, text="Bài tập thở 4-7-8", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h1"]).pack()
        tk.Label(bcard, text="Hít vào 4s  •  Giữ hơi 7s  •  Thở ra 8s", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"]).pack(pady=(2, 6))
        self.breath_canvas = tk.Canvas(bcard, width=280, height=240, bg=COLORS["bg_card"], highlightthickness=0)
        self.breath_canvas.pack(pady=8)
        self.breath_canvas.create_oval(30, 10, 250, 230, fill="#f0fdf4", outline=COLORS["border_mint"], width=2)
        self._breath_orb = self.breath_canvas.create_oval(80, 60, 200, 180, fill=COLORS["primary_soft"], outline=COLORS["primary"], width=3)
        self._breath_txt = self.breath_canvas.create_text(140, 120, text="Sẵn sàng", font=FONTS["h2"], fill=COLORS["primary_dark"])

        brow = tk.Frame(bcard, bg=COLORS["bg_card"])
        brow.pack(pady=(4, 0))
        ttk.Button(brow, text="▶ Bắt đầu thở 4-7-8", style="Primary.TButton", command=self._start_breathing).pack(side="left", padx=4)
        ttk.Button(brow, text="⏹ Dừng", style="Secondary.TButton", command=self._stop_breathing).pack(side="left", padx=4)

        gcard = make_card(cols, pad=20, border_color=COLORS["border"])
        gcard.pack(side="left", fill="both", expand=True)
        tk.Label(gcard, text="🌿 Kỹ thuật tiếp đất 5-4-3-2-1", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h1"]).pack(anchor="w")
        tk.Label(gcard, text="Đánh dấu từng giác quan để giảm lo âu tức thì:", bg=COLORS["bg_card"], fg=COLORS["text_muted"], font=FONTS["small"]).pack(anchor="w", pady=(2, 10))
        for text, icon in GROUNDING_ITEMS:
            v = tk.BooleanVar(master=gcard, value=False)
            row = tk.Frame(gcard, bg=COLORS["bg_app"], padx=10, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
            row.pack(fill="x", pady=4)
            ttk.Checkbutton(row, text=f"{icon}  {text}", variable=v).pack(anchor="w")

    def _start_breathing(self) -> None:
        if self._breath_running:
            return
        self._breath_running = True
        self._breath_tick = 0
        self._step_breathing()

    def _stop_breathing(self) -> None:
        self._breath_running = False
        if self._breath_after_id:
            try:
                self.root.after_cancel(self._breath_after_id)
            except Exception:
                pass
            self._breath_after_id = None

    def _step_breathing(self) -> None:
        if not self._breath_running or self.current_view != "relax":
            return
        sec = self._breath_tick % 19
        if sec < 4:
            phase = f"Hít vào\n({4 - sec}s)"
            r = 50 + int(((sec + 1) / 4) * 38)
        elif sec < 11:
            phase = f"Giữ hơi\n({11 - sec}s)"
            r = 88
        else:
            phase = f"Thở ra\n({19 - sec}s)"
            r = 88 - int(((sec - 10) / 8) * 38)
        try:
            self.breath_canvas.coords(self._breath_orb, 140 - r, 120 - r, 140 + r, 120 + r)
            self.breath_canvas.itemconfigure(self._breath_txt, text=phase)
            self._breath_tick += 1
            self._breath_after_id = self.root.after(1000, self._step_breathing)
        except tk.TclError:
            self._breath_running = False

    # ---- VIEW 5: SAVED & MY POSTS ----
    def _build_view_saved(self) -> None:
        hdr = tk.Frame(self.main_area, bg=COLORS["bg_card"], padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="🔖 Bài viết Đã lưu & Tâm sự của tôi", bg=COLORS["bg_card"], font=FONTS["title"]).pack(side="left")

        nb = ttk.Notebook(self.main_area)
        nb.pack(fill="both", expand=True, padx=16, pady=12)

        t_saved = tk.Frame(nb, bg=COLORS["bg_app"])
        t_mine = tk.Frame(nb, bg=COLORS["bg_app"])
        nb.add(t_saved, text="🔖 Đã lưu")
        nb.add(t_mine, text="✍️ Bài của tôi (bao gồm Riêng tư & Bị từ chối)")

        s_scroll = ScrollableFrame(t_saved)
        s_scroll.pack(fill="both", expand=True)
        m_scroll = ScrollableFrame(t_mine)
        m_scroll.pack(fill="both", expand=True)

        def _reload():
            self._run_bg(
                lambda: self.tcp.request("posts.saved"),
                lambda res, err: self._fill_subposts(s_scroll.inner, (res or {}).get("posts", []), _reload, show_status=False) if not err else None,
            )
            self._run_bg(
                lambda: self.tcp.request("posts.mine"),
                lambda res, err: self._fill_subposts(m_scroll.inner, (res or {}).get("posts", []), _reload, show_status=True) if not err else None,
            )

        _reload()

    def _fill_subposts(self, parent: tk.Frame, posts: list[dict[str, Any]], reload_fn: Callable[[], None], show_status: bool) -> None:
        if self.current_view != "saved" or not parent.winfo_exists():
            return
        try:
            for w in parent.winfo_children():
                w.destroy()
            self._render_post_list(parent, posts, refresh_fn=reload_fn, show_status=show_status)
        except tk.TclError:
            pass

    # ---- VIEW 6: NOTIFICATIONS ----
    def _build_view_notifications(self) -> None:
        hdr = tk.Frame(self.main_area, bg=COLORS["bg_card"], padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="🔔 Thông báo của bạn", bg=COLORS["bg_card"], font=FONTS["title"]).pack(side="left")
        ttk.Button(
            hdr,
            text="✓ Đánh dấu đọc tất cả",
            style="Primary.TButton",
            command=lambda: self._run_bg(lambda: self.tcp.request("notifications.read_all"), lambda _r, _e: self._load_notifications()),
        ).pack(side="right")

        self.notif_scroll = ScrollableFrame(self.main_area)
        self.notif_scroll.pack(fill="both", expand=True, padx=16, pady=12)
        self._load_notifications()

    def _load_notifications(self) -> None:
        self._run_bg(lambda: self.tcp.request("notifications.list", {"limit": 50}), self._render_notifications)

    def _render_notifications(self, res: Optional[dict[str, Any]], err: Optional[Exception]) -> None:
        if self.current_view != "notifications" or not hasattr(self, "notif_scroll") or not self.notif_scroll.winfo_exists():
            return
        if err:
            return
        data = res or {}
        self.unread_count = int(data.get("unreadCount", 0))
        self._update_notif_badge_ui()

        for w in self.notif_scroll.inner.winfo_children():
            w.destroy()
        notifs = data.get("notifications", [])
        if not notifs:
            tk.Label(self.notif_scroll.inner, text="Chưa có thông báo nào.", bg=COLORS["bg_app"], fg=COLORS["text_muted"]).pack(pady=40)
            return

        for nf in notifs:
            is_read = bool(nf.get("isRead") or nf.get("is_read"))
            card = make_card(self.notif_scroll.inner, pad=10, bg=COLORS["bg_card"] if is_read else COLORS["primary_soft"])
            card.pack(fill="x", pady=4)
            head = tk.Frame(card, bg=card["bg"])
            head.pack(fill="x")
            tk.Label(head, text=nf.get("title", "Thông báo"), bg=card["bg"], font=FONTS["bold"]).pack(side="left")
            if not is_read:
                ttk.Button(
                    head,
                    text="Đã đọc",
                    style="Secondary.TButton",
                    command=lambda nid=nf["id"]: self._run_bg(lambda: self.tcp.request("notifications.read", {"notifId": nid}), lambda _r, _e: self._load_notifications()),
                ).pack(side="right")
            tk.Label(card, text=nf.get("message", ""), bg=card["bg"], wraplength=700, justify="left").pack(anchor="w", pady=(4, 0))

    # ---- VIEW 7: PROFILE ----
    def _build_view_profile(self) -> None:
        hdr = tk.Frame(self.main_area, bg=COLORS["bg_card"], padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="👤 Hồ sơ & Bảo mật tài khoản", bg=COLORS["bg_card"], font=FONTS["title"]).pack(side="left")

        sf = ScrollableFrame(self.main_area)
        sf.pack(fill="both", expand=True, padx=16, pady=12)

        card = make_card(sf.inner, pad=16)
        card.pack(fill="x", pady=(0, 12))

        u = self.current_user or {}
        anon_var = tk.StringVar(value=u.get("anonymousName", ""))
        bio_var = tk.StringVar(value=u.get("bio") or "")
        email_var = tk.StringVar(value=u.get("recoveryEmail") or "")
        avatar_var = tk.StringVar(value=u.get("avatarUrl") or "/images/avatars/avatar_whale.svg")

        av_row = tk.Frame(card, bg=COLORS["bg_card"])
        av_row.pack(fill="x", pady=(0, 10))
        lbl_av = tk.Label(av_row, bg=COLORS["bg_card"])
        lbl_av.pack(side="left", padx=(0, 12))
        self._run_bg(
            lambda: load_pil_image(avatar_var.get(), (64, 64), tcp_client=self.tcp, circle=True),
            lambda pil_img, _e: self._safe_set_image(lbl_av, pil_img, cache_key=(avatar_var.get(), (64, 64), True)),
        )

        def _pick_av():
            def _picked(new_url: str):
                if new_url:
                    avatar_var.set(new_url)
                    self._run_bg(
                        lambda: load_pil_image(new_url, (64, 64), tcp_client=self.tcp, circle=True),
                        lambda pil_img, _e: self._safe_set_image(lbl_av, pil_img, cache_key=(new_url, (64, 64), True)),
                    )
            open_avatar_picker_dialog(self.root, self.tcp, self._run_bg, _picked)

        ttk.Button(av_row, text="🖼️ Đổi Avatar (18 mẫu / Tải ảnh)", style="Info.TButton", command=_pick_av).pack(side="left")

        for lbl, var in [("Bút danh ẩn danh:", anon_var), ("Tiểu sử (Bio):", bio_var), ("Email khôi phục:", email_var)]:
            tk.Label(card, text=lbl, bg=COLORS["bg_card"]).pack(anchor="w")
            ttk.Entry(card, textvariable=var).pack(fill="x", pady=(2, 8))

        def _save_prof():
            def _done(res, err):
                if err:
                    messagebox.showerror("Lỗi cập nhật", str(err), parent=self.root)
                    return
                self.current_user = (res or {}).get("user") or self.current_user
                self.lbl_side_name.configure(text=(self.current_user or {}).get("anonymousName", ""))
                self._load_sidebar_avatar()
                messagebox.showinfo("Thành công", "Đã cập nhật hồ sơ.", parent=self.root)

            self._run_bg(
                lambda: self.tcp.request(
                    "user.profile.update",
                    {
                        "anonymousName": anon_var.get().strip(),
                        "bio": bio_var.get().strip(),
                        "recoveryEmail": email_var.get().strip(),
                        "avatarUrl": avatar_var.get(),
                    },
                ),
                _done,
            )

        ttk.Button(card, text="💾 Lưu thay đổi hồ sơ", style="Primary.TButton", command=_save_prof).pack(anchor="e")

        sec = make_card(sf.inner, pad=16)
        sec.pack(fill="x")
        tk.Label(sec, text="🔐 Bảo mật & Mã khôi phục", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w", pady=(0, 8))

        cur_pw, new_pw = tk.StringVar(), tk.StringVar()
        tk.Label(sec, text="Mật khẩu hiện tại:", bg=COLORS["bg_card"]).pack(anchor="w")
        ttk.Entry(sec, textvariable=cur_pw, show="*").pack(fill="x", pady=(2, 6))
        tk.Label(sec, text="Mật khẩu mới (>=6 ký tự):", bg=COLORS["bg_card"]).pack(anchor="w")
        ttk.Entry(sec, textvariable=new_pw, show="*").pack(fill="x", pady=(2, 8))

        brow = tk.Frame(sec, bg=COLORS["bg_card"])
        brow.pack(fill="x")
        ttk.Button(
            brow,
            text="Đổi mật khẩu",
            style="Secondary.TButton",
            command=lambda: self._run_bg(
                lambda: self.tcp.request("user.password.change", {"currentPassword": cur_pw.get(), "newPassword": new_pw.get()}),
                lambda res, err: messagebox.showerror("Lỗi", str(err), parent=self.root) if err else messagebox.showinfo("Thành công", (res or {}).get("message", "OK"), parent=self.root),
            ),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(
            brow,
            text="🔑 Tạo lại Mã khôi phục O(1)",
            style="Info.TButton",
            command=lambda: self._run_bg(
                lambda: self.tcp.request("user.recovery.regenerate"),
                lambda res, err: show_recovery_code_dialog(self.root, (res or {}).get("recoveryCode", "")) if not err else messagebox.showerror("Lỗi", str(err), parent=self.root),
            ),
        ).pack(side="left", padx=(0, 6))

        ttk.Button(brow, text="🗑️ Xóa tài khoản", style="Danger.TButton", command=self._delete_account).pack(side="right")

    def _delete_account(self) -> None:
        if messagebox.askyesno("Xác nhận xóa tài khoản", "Bạn chắc chắn muốn đóng vĩnh viễn tài khoản này?", parent=self.root):
            self._run_bg(
                lambda: self.tcp.request("user.account.delete"),
                lambda _r, _e: (self._reset_session_state(), self._build_auth_gate()),
            )

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        self._stop_breathing()
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        if getattr(self, "p2p_node", None) is not None:
            self.p2p_node.on_message = None
            self.p2p_node.on_typing = None
            self.p2p_node.on_peer_left = None
            self.p2p_node.on_status_change = None
            try:
                self.p2p_node.stop()
            except Exception:
                pass
        if getattr(self, "tcp", None) is not None:
            self.tcp.set_event_callback(None)
            self.tcp.set_status_callback(None)
            self.tcp.disconnect(stop_reconnect=True)
        drain_queue_quiet(self._ui_queue)
        self._photo_cache.clear()
        self._photo_refs.clear()
        self.chat_messages.clear()
        self._executor.shutdown(wait=False, cancel_futures=True)


def main() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    center_window(root, 1240, 780)
    app = HeliClientApp(root, auto_resume=True)

    def _on_close():
        app.shutdown()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
