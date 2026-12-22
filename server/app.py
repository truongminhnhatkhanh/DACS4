from __future__ import annotations

import asyncio
import datetime
import queue
import socket
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import messagebox, simpledialog, ttk
from typing import Any, Callable, Optional

from shared.assets import load_pil_image, pil_to_photo_image
from shared.theme import (
    COLORS,
    FONTS,
    apply_ttk_theme,
    bind_tk_lifecycle_cleanup,
    center_window,
    drain_queue_quiet,
    enable_dpi_awareness,
    make_badge,
    make_card,
)
from server.config import env
from server.config.db import get_db_mode
from server.models.adminInspectorModel import (
    get_ai_session_messages_admin,
    get_recent_server_events,
    get_user_full_snapshot,
    list_ai_sessions_admin,
)
from server.models.commentModel import get_all_comments_admin, get_comments_by_post_id
from server.models.postInteractionModel import get_post_reports
from server.models.postModel import get_all_posts_admin, get_post_by_id
from server.models.safetyModel import get_recent_safety_logs
from server.models.userModel import get_all_users_admin
from server.services.geminiClient import is_ai_configured
from server.tcp.tcp_server import HeliTcpServer

AI_P2P_AUDIT_EVENT_TYPES = (
    "AI_MOD_APPROVED",
    "AI_MOD_REJECTED",
    "AI_MOD_CRISIS",
    "AI_COMMENT_REJECTED",
    "P2P_REPORT_CREATED",
    "P2P_DIRECT_ESTABLISHED",
    "P2P_RELAY_FALLBACK",
    "TRACKER_METADATA_CLOSED",
)
_AI_P2P_AUDIT_SET = set(AI_P2P_AUDIT_EVENT_TYPES)
_ALERT_EVENT_TYPES = frozenset({
    "AI_MOD_REJECTED",
    "AI_MOD_CRISIS",
    "AI_COMMENT_REJECTED",
    "REPORT_CREATED",
    "P2P_REPORT_CREATED",
    "SAFETY_ALERT",
    "SUSPEND",
    "KICK",
})
_TCP_ACTION_PREFIXES = (
    ("auth.", "AUTH"),
    ("posts.", "POSTS"),
    ("chat.", "CHAT"),
    ("ai.", "AI"),
)


def _classify_tcp_action_group(action: Optional[str]) -> str:
    """Map a HELI-TCP/1.0 action name into a high-level dashboard category."""
    clean = str(action or "").strip().lower()
    for prefix, group in _TCP_ACTION_PREFIXES:
        if clean.startswith(prefix):
            return group
    return "OTHER"


def _format_uptime(seconds: float) -> str:
    """Format elapsed server uptime seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


def _draw_sparkline(canvas: tk.Canvas, values: list[int], stroke: str) -> None:
    """Render a compact trend polyline inside a KPI card canvas."""
    try:
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        w = max(72, int(canvas.winfo_width() or 78))
        h = max(24, int(canvas.winfo_height() or 28))
        pts = list(values or [0])
        if len(pts) == 1:
            pts = [pts[0], pts[0]]
        max_v = max(1, max(pts))
        coords: list[float] = []
        pad_x, pad_y = 4, 4
        span_x = max(1, w - pad_x * 2)
        span_y = max(1, h - pad_y * 2)
        for idx, val in enumerate(pts):
            x = pad_x + (idx / max(1, len(pts) - 1)) * span_x
            y = (h - pad_y) - (val / max_v) * span_y
            coords.extend((x, y))
        canvas.create_line(*coords, fill=stroke, width=2, smooth=False)
        lx, ly = coords[-2], coords[-1]
        canvas.create_oval(lx - 2.5, ly - 2.5, lx + 2.5, ly + 2.5, fill=stroke, outline="")
    except tk.TclError:
        pass


def _draw_traffic_chart(canvas: tk.Canvas, samples: list[tuple[str, int, int]]) -> None:
    """Draw real-time HELI-TCP packet rate and alert series on a Tk Canvas."""
    try:
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        w = max(360, int(canvas.winfo_width() or 560))
        h = max(150, int(canvas.winfo_height() or 185))
        left, right, top, bottom = 40, w - 16, 16, h - 26
        plot_w = max(10, right - left)
        plot_h = max(10, bottom - top)

        pts = samples or [("--:--:--", 0, 0), ("--:--:--", 0, 0)]
        if len(pts) == 1:
            pts = [pts[0], pts[0]]

        max_val = max(4, max(max(p[1], p[2]) for p in pts))
        for step_idx in range(5):
            val = round(max_val * step_idx / 4)
            y = bottom - (step_idx / 4) * plot_h
            dash_opt = () if step_idx == 0 else (3, 3)
            line_col = COLORS["border"] if step_idx == 0 else "#e2e8f0"
            canvas.create_line(left, y, right, y, fill=line_col, dash=dash_opt)
            canvas.create_text(left - 8, y, text=str(val), anchor="e", font=("Segoe UI", 8), fill=COLORS["text_muted"])

        total_coords: list[float] = []
        alert_coords: list[float] = []
        for idx, (_ts, pkts, alerts) in enumerate(pts):
            x = left + (idx / max(1, len(pts) - 1)) * plot_w
            y_pkt = bottom - (pkts / max_val) * plot_h
            y_alt = bottom - (alerts / max_val) * plot_h
            total_coords.extend((x, y_pkt))
            alert_coords.extend((x, y_alt))

        poly_coords = [left, bottom, *total_coords, right, bottom]
        canvas.create_polygon(*poly_coords, fill=COLORS["primary_soft"], outline="")
        canvas.create_line(*total_coords, fill=COLORS["primary"], width=2.5)
        canvas.create_line(*alert_coords, fill=COLORS["danger"], width=2)

        for idx, (x, y) in enumerate(zip(total_coords[0::2], total_coords[1::2])):
            if idx == len(pts) - 1 or idx % 4 == 0:
                canvas.create_oval(x - 2.5, y - 2.5, x + 2.5, y + 2.5, fill=COLORS["primary_dark"], outline="")

        label_indices = sorted({0, len(pts) // 2, len(pts) - 1})
        for idx in label_indices:
            x = left + (idx / max(1, len(pts) - 1)) * plot_w
            anchor = "w" if idx == 0 else ("e" if idx == len(pts) - 1 else "center")
            canvas.create_text(x, bottom + 13, text=pts[idx][0], anchor=anchor, font=("Segoe UI", 8), fill=COLORS["text_muted"])
    except tk.TclError:
        pass


def _draw_moderation_donut(canvas: tk.Canvas, approved: int, pending: int, rejected: int) -> None:
    """Draw a donut chart summarizing post AI moderation breakdown."""
    try:
        if not canvas.winfo_exists():
            return
        canvas.delete("all")
        w = max(140, int(canvas.winfo_width() or 180))
        h = max(130, int(canvas.winfo_height() or 150))
        size = min(w, h) - 24
        cx, cy = w // 2, h // 2
        r = max(34, size // 2)
        bbox = (cx - r, cy - r, cx + r, cy + r)
        ring_w = 16

        total = approved + pending + rejected
        if total <= 0:
            canvas.create_oval(*bbox, outline=COLORS["border"], width=ring_w)
        else:
            start_deg = 90.0
            segments = (
                (approved, COLORS["primary"]),
                (pending, COLORS["warning"]),
                (rejected, COLORS["danger"]),
            )
            non_zero = [seg for seg in segments if seg[0] > 0]
            if len(non_zero) == 1:
                canvas.create_oval(*bbox, outline=non_zero[0][1], width=ring_w)
            else:
                for count, color in non_zero:
                    extent = -(count / total) * 360.0
                    canvas.create_arc(*bbox, start=start_deg, extent=extent, style="arc", outline=color, width=ring_w)
                    start_deg += extent

        canvas.create_text(cx, cy - 8, text=str(total), font=("Segoe UI", 16, "bold"), fill=COLORS["text"])
        canvas.create_text(cx, cy + 12, text="Bài viết", font=("Segoe UI", 8), fill=COLORS["text_muted"])
    except tk.TclError:
        pass


def _format_p2p_mode_label(mode: Optional[str]) -> str:
    """Format a client connection's P2P mode for Tab 1 display."""
    clean = str(mode or "IDLE").strip().upper()
    if clean == "DIRECT":
        return "🟢 Direct"
    if clean == "RELAY":
        return "🟡 Relay"
    if clean == "NEGOTIATING":
        return "⏳ Đang nối"
    return "IDLE"


def _format_room_transport_label(mode: Optional[str]) -> str:
    """Format an active room's Hybrid P2P transport mode for Tab 2 display."""
    clean = str(mode or "NEGOTIATING").strip().upper()
    if clean == "DIRECT":
        return "🟢 P2P Direct"
    if clean == "RELAY":
        return "🟡 Relay RAM"
    return "⏳ Đang nối"


def _format_ai_classification(post: dict[str, Any]) -> str:
    """Format normalized AI moderation category and severity for Tab 3 posts."""
    cat = post.get("aiCategory") or post.get("ai_category")
    sev = post.get("aiSeverity") or post.get("ai_severity")
    if cat and sev:
        return f"{cat} / {sev}"
    if cat:
        return str(cat)
    if sev:
        return str(sev)
    return "-"


def _is_p2p_report(rep: Optional[dict[str, Any]]) -> bool:
    """Return True when a report targets a P2P chat session rather than a post."""
    if not rep:
        return False
    rtype = str(rep.get("reportType") or rep.get("report_type") or "").strip().upper()
    if rtype:
        return rtype == "P2P_CHAT"
    return not _report_has_post(rep)


def _report_has_post(rep: Optional[dict[str, Any]]) -> bool:
    """Return True when the report references a still-present post ID."""
    if not rep:
        return False
    post_id = rep.get("postId") if "postId" in rep else rep.get("post_id")
    return bool(post_id)


def detect_lan_ips() -> list[str]:
    """Detect local IPv4 LAN addresses suitable for 2-machine TCP connectivity."""
    ips: list[str] = []
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        primary = probe.getsockname()[0]
        probe.close()
        if primary and not primary.startswith("127."):
            ips.append(primary)
    except Exception:
        pass

    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in ips:
                ips.append(ip)
    except Exception:
        pass

    if not ips:
        ips.append("127.0.0.1")
    return ips


class HeliServerApp:
    """HELI Server Manager Desktop UI embedding the asyncio pure-TCP server."""

    def __init__(
        self,
        root: tk.Tk | tk.Toplevel,
        auto_start: bool = True,
        default_host: str = env.TCP_HOST,
        default_port: int = env.TCP_PORT,
    ) -> None:
        self.root = root
        self.root.title("HELI Server Manager — TCP Control Center")
        self.root.configure(bg=COLORS["bg_app"])
        apply_ttk_theme(self.root)

        self._ui_queue: queue.Queue = queue.Queue()
        self._db_executor = ThreadPoolExecutor(max_workers=2)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None
        self._shutting_down = False
        self._after_id: Optional[str] = None
        self._tick_after_id: Optional[str] = None

        self.tcp_server = HeliTcpServer(on_ui_event=self._enqueue_ui_event, auto_init_db=True)

        self.host_var = tk.StringVar(master=self.root, value=default_host)
        self.port_var = tk.StringVar(master=self.root, value=str(default_port))
        self.status_var = tk.StringVar(master=self.root, value="○ SERVER OFF")
        self.sidebar_state_var = tk.StringVar(master=self.root, value="STOPPED")
        self.uptime_var = tk.StringVar(master=self.root, value="00:00:00")
        self.rate_var = tk.StringVar(master=self.root, value="0 gói/s")
        self.db_status_var = tk.StringVar(master=self.root, value="⏳ Đang kết nối...")
        self.ai_status_var = tk.StringVar(
            master=self.root,
            value=f"● AI: {env.GEMINI_MODEL}" if is_ai_configured else "○ Heuristic Offline",
        )
        self.stats_var = tk.StringVar(
            master=self.root,
            value="Online: 0 | P2P Direct: 0 | Relay Live: 0 | Báo cáo chờ: 0 | Gói TCP: 0",
        )

        self._kpi_vars: dict[str, tk.StringVar] = {
            "online": tk.StringVar(master=self.root, value="0"),
            "direct": tk.StringVar(master=self.root, value="0"),
            "relay": tk.StringVar(master=self.root, value="0"),
            "rooms": tk.StringVar(master=self.root, value="0"),
            "reports": tk.StringVar(master=self.root, value="0"),
            "packets": tk.StringVar(master=self.root, value="0"),
        }
        self._donut_vars: dict[str, tk.StringVar] = {
            "approved": tk.StringVar(master=self.root, value="0"),
            "pending": tk.StringVar(master=self.root, value="0"),
            "rejected": tk.StringVar(master=self.root, value="0"),
            "crisis": tk.StringVar(master=self.root, value="0"),
        }
        self._action_counts: dict[str, int] = {"AUTH": 0, "POSTS": 0, "CHAT": 0, "AI": 0, "OTHER": 0}
        self._action_vars: dict[str, tk.StringVar] = {
            k: tk.StringVar(master=self.root, value="0") for k in self._action_counts
        }
        self._nav_badge_vars: dict[str, tk.StringVar] = {
            "peers": tk.StringVar(master=self.root, value="0"),
            "rooms": tk.StringVar(master=self.root, value="0"),
            "posts": tk.StringVar(master=self.root, value="0"),
            "reports": tk.StringVar(master=self.root, value="0"),
            "users": tk.StringVar(master=self.root, value="0"),
            "packets": tk.StringVar(master=self.root, value="0"),
        }

        self._server_started_at: Optional[float] = None
        self._last_tick_packets: int = 0
        self._sec_alert_counter: int = 0
        self._traffic_samples: list[tuple[str, int, int]] = [
            (datetime.datetime.now().strftime("%H:%M:%S"), 0, 0) for _ in range(8)
        ]
        self._spark_history: dict[str, list[int]] = {
            "online": [0] * 10,
            "rooms": [0] * 10,
            "reports": [0] * 10,
            "rate": [0] * 10,
        }
        self._spark_canvases: dict[str, tk.Canvas] = {}
        self._nav_buttons: dict[str, tk.Button] = {}
        self._views: dict[str, tk.Frame] = {}
        self.active_nav: str = "dashboard"

        self._selected_room_id: Optional[str] = None
        self._posts_cache: list[dict[str, Any]] = []
        self._reports_cache: list[dict[str, Any]] = []
        self._users_cache: list[dict[str, Any]] = []
        self._ai_sessions_cache: list[dict[str, Any]] = []
        self._audit_logs_cache: list[dict[str, Any]] = []
        self._pending_audit_conns: set[str] = set()
        self._photo_cache: dict[Any, Any] = {}
        self._inspector_photos: list[Any] = []

        self._build_ui()
        self._start_asyncio_thread()
        self._after_id = self.root.after(100, self._drain_ui_queue)
        self._tick_after_id = self.root.after(1000, self._tick_dashboard_metrics)
        bind_tk_lifecycle_cleanup(self.root, self)

        if auto_start:
            self.root.after(150, self.start_server)

    # ---- ASYNCIO BRIDGE ----
    def _start_asyncio_thread(self) -> None:
        ready = threading.Event()
        self._loop = asyncio.new_event_loop()

        def _worker():
            assert self._loop is not None
            asyncio.set_event_loop(self._loop)
            ready.set()
            self._loop.run_forever()

        self._loop_thread = threading.Thread(target=_worker, daemon=True)
        self._loop_thread.start()
        ready.wait(timeout=3.0)

    def _run_async(self, coro, on_done=None) -> None:
        if not self._loop or not self._loop.is_running():
            return
        fut = asyncio.run_coroutine_threadsafe(coro, self._loop)
        if on_done:
            def _cb(f):
                try:
                    res = f.result()
                    self._ui_queue.put(("callback", {"fn": on_done, "res": res, "err": None}))
                except Exception as exc:
                    self._ui_queue.put(("callback", {"fn": on_done, "res": None, "err": exc}))
            fut.add_done_callback(_cb)

    def _run_db(self, fn: Callable[[], Any], on_done: Optional[Callable[[Any, Optional[Exception]], None]] = None) -> None:
        if self._shutting_down:
            return

        def _task():
            try:
                res = fn()
                if not self._shutting_down:
                    self._ui_queue.put(("callback", {"fn": on_done, "res": res, "err": None}))
            except Exception as exc:
                if not self._shutting_down:
                    self._ui_queue.put(("callback", {"fn": on_done, "res": None, "err": exc}))

        self._db_executor.submit(_task)

    def _enqueue_ui_event(self, kind: str, data: dict[str, Any]) -> None:
        if not self._shutting_down:
            self._ui_queue.put((kind, data))

    def _handle_ui_event(self, kind: str, data: dict[str, Any], flags: dict[str, bool]) -> None:
        if kind == "callback":
            fn = data["fn"]
            try:
                fn(data["res"], data["err"])
            except Exception:
                pass
        elif kind == "server_started":
            self._server_started_at = time.monotonic()
            self._last_tick_packets = self.tcp_server.total_packets
            self.status_var.set(f"● SERVER ON : {data['port']}")
            self.sidebar_state_var.set("LISTENING")
            self._apply_server_running_ui(True)
            self._update_db_status_badge()
            self._refresh_all_data()
        elif kind == "server_stopped":
            self._server_started_at = None
            self.uptime_var.set("00:00:00")
            self.status_var.set("○ SERVER OFF")
            self.sidebar_state_var.set("STOPPED")
            self._apply_server_running_ui(False)
            flags["clients"] = True
            flags["rooms"] = True
        elif kind in ("client_connected", "client_disconnected"):
            if kind == "client_disconnected":
                self._pending_audit_conns.discard(str(data.get("connId") or ""))
            flags["clients"] = True
            flags["logs"] = True
        elif kind == "client_updated":
            flags["clients"] = True
        elif kind in ("room_opened", "room_closed", "p2p_status_updated"):
            flags["rooms"] = True
            flags["clients"] = True
            flags["logs"] = True
        elif kind == "room_message":
            flags["rooms"] = True
            room_info = data.get("room") or {}
            if room_info.get("roomId") == self._selected_room_id:
                self._render_selected_room_messages()
        elif kind == "posts_updated":
            flags["posts"] = True
            flags["logs"] = True
        elif kind in ("report_created", "reports_updated"):
            if kind == "report_created":
                self._sec_alert_counter += 1
            flags["reports"] = True
            flags["posts"] = True
            flags["logs"] = True
        elif kind == "users_updated":
            flags["users"] = True
            flags["clients"] = True
            flags["logs"] = True
        elif kind in ("ai_chat_turn", "safety_alert", "mood_updated"):
            if kind == "safety_alert":
                self._sec_alert_counter += 1
            flags["logs"] = True
        elif kind == "packet":
            self._append_packet_row(data)
            pkt_dir = data.get("dir")
            pkt_label = str(data.get("label") or "")
            pkt_cid = str(data.get("connId") or "")
            if pkt_dir == "IN":
                grp = _classify_tcp_action_group(pkt_label)
                self._action_counts[grp] = self._action_counts.get(grp, 0) + 1
                self._action_vars[grp].set(str(self._action_counts[grp]))
            if pkt_dir == "IN" and pkt_label in (
                "posts.comments.create",
                "posts.create",
                "posts.update",
                "chat.p2p.status",
                "chat.p2p_report",
            ):
                self._pending_audit_conns.add(pkt_cid)
            elif pkt_dir == "OUT" and pkt_label == "res" and pkt_cid in self._pending_audit_conns:
                self._pending_audit_conns.discard(pkt_cid)
                flags["logs"] = True

    def _drain_ui_queue(self) -> None:
        if self._shutting_down:
            return
        flags = {
            "clients": False,
            "rooms": False,
            "posts": False,
            "reports": False,
            "users": False,
            "logs": False,
        }

        try:
            while True:
                kind, data = self._ui_queue.get_nowait()
                self._handle_ui_event(kind, data, flags)
        except queue.Empty:
            pass

        if flags["clients"]:
            self._refresh_clients_table()
        if flags["rooms"]:
            self._refresh_rooms_list()
        if flags["posts"]:
            self._refresh_posts_table()
        if flags["reports"]:
            self._refresh_reports_table()
        if flags["users"]:
            self._refresh_users_table()
        if flags["logs"]:
            self._refresh_ai_and_audit_tabs()

        self._update_stats_banner()
        if not self._shutting_down:
            try:
                self._after_id = self.root.after(100, self._drain_ui_queue)
            except tk.TclError:
                pass

    # ---- BUILD UI ----
    def _build_ui(self) -> None:
        self._build_header()

        body = tk.Frame(self.root, bg=COLORS["bg_app"])
        body.pack(fill="both", expand=True)

        self._build_sidebar(body)

        self.content_area = tk.Frame(body, bg=COLORS["bg_app"], padx=14, pady=12)
        self.content_area.pack(side="left", fill="both", expand=True)

        self._build_view_dashboard()
        self._build_view_clients()
        self._build_view_rooms()
        self._build_view_posts()
        self._build_view_reports()
        self._build_view_users()
        self._build_view_ai()
        self._build_view_packets()

        self._select_nav("dashboard")
        self._apply_server_running_ui(False)
        self._update_db_status_badge()

    def _build_header(self) -> None:
        header = tk.Frame(
            self.root,
            bg=COLORS["bg_navbar"],
            padx=18,
            pady=10,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        header.pack(fill="x")

        brand_left = tk.Frame(header, bg=COLORS["bg_navbar"])
        brand_left.pack(side="left")
        make_badge(brand_left, "🛡️", "#ffffff", COLORS["primary_dark"], padx=8, pady=4).pack(side="left")
        title_box = tk.Frame(brand_left, bg=COLORS["bg_navbar"])
        title_box.pack(side="left", padx=(8, 0))
        tk.Label(
            title_box,
            text="HELI SERVER CONTROL",
            bg=COLORS["bg_navbar"],
            fg="#064e3b",
            font=FONTS["title"],
        ).pack(anchor="w")
        tk.Label(
            title_box,
            text="Pure TCP Tracker & Hybrid P2P  •  Giao thức HELI-TCP/1.0",
            bg=COLORS["bg_navbar"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 8),
        ).pack(anchor="w")

        right_pills = tk.Frame(header, bg=COLORS["bg_navbar"])
        right_pills.pack(side="right")

        make_pill_btn = tk.Button(
            right_pills,
            text="📊 Tổng quan",
            command=lambda: self._select_nav("dashboard"),
            bg=COLORS["info_soft"],
            fg=COLORS["info"],
            activebackground="#dbeafe",
            activeforeground=COLORS["info"],
            font=FONTS["small_bold"],
            bd=0,
            relief="flat",
            highlightbackground="#bfdbfe",
            highlightthickness=1,
            padx=8,
            pady=3,
            cursor="hand2",
        )
        make_pill_btn.pack(side="left", padx=(0, 6))

        lan_ips = detect_lan_ips()
        lan_text = lan_ips[0] if lan_ips else "127.0.0.1"
        tk.Label(
            right_pills,
            text=f"🌐 LAN: {lan_text}",
            bg=COLORS["bg_app"],
            fg=COLORS["text"],
            font=FONTS["mono"],
            padx=8,
            pady=3,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        ).pack(side="left", padx=(0, 6))

        tk.Label(
            right_pills,
            textvariable=self.db_status_var,
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["small_bold"],
            padx=8,
            pady=3,
            highlightbackground=COLORS["border_mint"],
            highlightthickness=1,
        ).pack(side="left", padx=(0, 6))

        ai_bg = COLORS["primary_soft"] if is_ai_configured else COLORS["bg_subtle"]
        ai_fg = COLORS["primary_dark"] if is_ai_configured else COLORS["text_muted"]
        ai_bd = COLORS["border_mint"] if is_ai_configured else COLORS["border"]
        tk.Label(
            right_pills,
            textvariable=self.ai_status_var,
            bg=ai_bg,
            fg=ai_fg,
            font=FONTS["small_bold"],
            padx=8,
            pady=3,
            highlightbackground=ai_bd,
            highlightthickness=1,
        ).pack(side="left", padx=(0, 6))

        self._header_status_lbl = tk.Label(
            right_pills,
            textvariable=self.status_var,
            bg=COLORS["danger"],
            fg="#ffffff",
            font=FONTS["small_bold"],
            padx=10,
            pady=3,
        )
        self._header_status_lbl.pack(side="left")

    def _build_sidebar(self, parent: tk.Misc) -> None:
        sidebar = tk.Frame(
            parent,
            bg=COLORS["bg_card"],
            width=260,
            padx=10,
            pady=10,
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Control Card
        ctrl = make_card(sidebar, pad=10, bg=COLORS["bg_app"], border_color=COLORS["border"])
        ctrl.pack(fill="x", pady=(0, 10))
        ctrl_top = tk.Frame(ctrl, bg=COLORS["bg_app"])
        ctrl_top.pack(fill="x", pady=(0, 6))
        tk.Label(ctrl_top, text="⚙️ Điều khiển Server", bg=COLORS["bg_app"], fg=COLORS["text"], font=FONTS["small_bold"]).pack(side="left")
        self._sidebar_state_lbl = tk.Label(
            ctrl_top,
            textvariable=self.sidebar_state_var,
            bg=COLORS["bg_app"],
            fg=COLORS["danger"],
            font=("Segoe UI", 8, "bold"),
        )
        self._sidebar_state_lbl.pack(side="right")

        bind_row = tk.Frame(ctrl, bg=COLORS["bg_app"])
        bind_row.pack(fill="x", pady=(0, 8))
        left_b = tk.Frame(bind_row, bg=COLORS["bg_app"])
        left_b.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(left_b, text="Bind Host", bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=("Segoe UI", 8)).pack(anchor="w")
        ttk.Entry(left_b, textvariable=self.host_var, width=14).pack(fill="x")

        right_b = tk.Frame(bind_row, bg=COLORS["bg_app"])
        right_b.pack(side="left")
        tk.Label(right_b, text="TCP Port", bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=("Segoe UI", 8)).pack(anchor="w")
        ttk.Entry(right_b, textvariable=self.port_var, width=7).pack()

        btn_pair = tk.Frame(ctrl, bg=COLORS["bg_app"])
        btn_pair.pack(fill="x", pady=(0, 6))
        self.btn_start = ttk.Button(btn_pair, text="▶ Bật", style="Primary.TButton", command=self.start_server)
        self.btn_start.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.btn_stop = ttk.Button(btn_pair, text="⏹ Tắt", style="Danger.TButton", command=self.stop_server)
        self.btn_stop.pack(side="left", fill="x", expand=True)

        ttk.Button(ctrl, text="↻ Làm mới toàn bộ dữ liệu", style="Secondary.TButton", command=self._refresh_all_data).pack(fill="x")

        # Grouped Navigation Menu
        nav_groups = (
            (
                "ĐIỀU HÀNH & GIÁM SÁT",
                (
                    ("dashboard", "📊 Dashboard Tổng quan", None),
                    ("peers", "🖥️ Peers Online", "peers"),
                    ("rooms", "💬 Phòng Hybrid P2P & Relay", "rooms"),
                ),
            ),
            (
                "KIỂM DUYỆT & TÀI KHOẢN",
                (
                    ("posts", "📝 Bài đăng & Bình luận", "posts"),
                    ("reports", "🚨 Báo cáo Vi phạm", "reports"),
                    ("users", "👥 Tất cả Tài khoản", "users"),
                ),
            ),
            (
                "AI & MẠNG TCP",
                (
                    ("ai", "🤖 AI Audit & Safety Shield", None),
                    ("packets", "📡 Live TCP Packets", "packets"),
                ),
            ),
        )
        nav_wrap = tk.Frame(sidebar, bg=COLORS["bg_card"])
        nav_wrap.pack(fill="both", expand=True)

        for grp_idx, (grp_title, items) in enumerate(nav_groups):
            tk.Label(
                nav_wrap,
                text=grp_title,
                bg=COLORS["bg_card"],
                fg=COLORS["text_muted"],
                font=("Segoe UI", 8, "bold"),
            ).pack(anchor="w", padx=4, pady=(8 if grp_idx > 0 else 2, 3))
            for key, label, badge_key in items:
                row_btn = tk.Frame(nav_wrap, bg=COLORS["bg_card"])
                row_btn.pack(fill="x", pady=1)
                btn = tk.Button(
                    row_btn,
                    text=label,
                    anchor="w",
                    bg=COLORS["bg_card"],
                    fg=COLORS["text"],
                    activebackground=COLORS["primary_soft"],
                    activeforeground=COLORS["primary_dark"],
                    font=FONTS["small_bold"],
                    bd=0,
                    relief="flat",
                    padx=10,
                    pady=6,
                    cursor="hand2",
                    highlightthickness=1,
                    highlightbackground=COLORS["bg_card"],
                    command=lambda k=key: self._select_nav(k),
                )
                btn.pack(side="left", fill="x", expand=True)
                self._nav_buttons[key] = btn
                if badge_key and badge_key in self._nav_badge_vars:
                    badge_bg = COLORS["danger_soft"] if badge_key == "reports" else COLORS["bg_subtle"]
                    badge_fg = COLORS["danger"] if badge_key == "reports" else COLORS["text_muted"]
                    tk.Label(
                        row_btn,
                        textvariable=self._nav_badge_vars[badge_key],
                        bg=badge_bg,
                        fg=badge_fg,
                        font=("Segoe UI", 8, "bold"),
                        padx=6,
                        pady=2,
                    ).pack(side="right", padx=(4, 0))

        # Bottom Live Stats Box
        foot = make_card(sidebar, pad=10, bg=COLORS["bg_app"], border_color=COLORS["border"])
        foot.pack(fill="x", side="bottom", pady=(8, 0))
        tk.Label(foot, text="📈 Thống kê nhanh", bg=COLORS["bg_app"], fg=COLORS["text"], font=FONTS["small_bold"]).pack(anchor="w", pady=(0, 4))
        for label_txt, var, val_fg in (
            ("Uptime:", self.uptime_var, COLORS["text"]),
            ("Tốc độ:", self.rate_var, COLORS["info"]),
            ("Gói TCP:", self._kpi_vars["packets"], COLORS["primary_dark"]),
        ):
            r = tk.Frame(foot, bg=COLORS["bg_app"])
            r.pack(fill="x", pady=1)
            tk.Label(r, text=label_txt, bg=COLORS["bg_app"], fg=COLORS["text_muted"], font=("Segoe UI", 8)).pack(side="left")
            tk.Label(r, textvariable=var, bg=COLORS["bg_app"], fg=val_fg, font=("Segoe UI", 8, "bold")).pack(side="right")
        tk.Label(
            foot,
            textvariable=self.stats_var,
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 7),
            wraplength=235,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

    def _select_nav(self, key: str) -> None:
        if key not in self._views:
            return
        self.active_nav = key
        for vkey, frame in self._views.items():
            if vkey == key:
                if frame.winfo_manager() != "pack":
                    frame.pack(fill="both", expand=True)
            else:
                frame.pack_forget()

        for bkey, btn in self._nav_buttons.items():
            is_active = bkey == key
            btn.configure(
                bg=COLORS["primary_soft"] if is_active else COLORS["bg_card"],
                fg=COLORS["primary_dark"] if is_active else COLORS["text"],
                highlightbackground=COLORS["border_mint"] if is_active else COLORS["bg_card"],
            )

        if key == "dashboard":
            self._redraw_dashboard_charts()

    def _apply_server_running_ui(self, running: bool) -> None:
        try:
            if running:
                self.btn_start.configure(state="disabled")
                self.btn_stop.configure(state="normal")
                self._header_status_lbl.configure(bg=COLORS["primary"], fg="#ffffff")
                self._sidebar_state_lbl.configure(fg=COLORS["primary_dark"])
            else:
                self.btn_start.configure(state="normal")
                self.btn_stop.configure(state="disabled")
                self._header_status_lbl.configure(bg=COLORS["danger"], fg="#ffffff")
                self._sidebar_state_lbl.configure(fg=COLORS["danger"])
        except tk.TclError:
            pass

    def _update_db_status_badge(self) -> None:
        mode = get_db_mode()
        self.db_status_var.set(f"● MySQL: {env.DB_NAME}" if mode == "mysql" else "● JSON Store")

    def _build_view_dashboard(self) -> None:
        view = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["dashboard"] = view

        top_bar = tk.Frame(view, bg=COLORS["bg_app"])
        top_bar.pack(fill="x", pady=(0, 8))
        title_col = tk.Frame(top_bar, bg=COLORS["bg_app"])
        title_col.pack(side="left")
        tk.Label(title_col, text="Tổng quan hoạt động Server & An toàn", bg=COLORS["bg_app"], fg=COLORS["text"], font=FONTS["h1"]).pack(anchor="w")
        tk.Label(
            title_col,
            text="Theo dõi lưu lượng HELI-TCP/1.0, phiên Hybrid P2P và kết quả kiểm duyệt AI theo thời gian thực.",
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
        ).pack(anchor="w")

        act_col = tk.Frame(top_bar, bg=COLORS["bg_app"])
        act_col.pack(side="right")
        ttk.Button(act_col, text="🚨 Mở Báo cáo chờ", style="Warn.TButton", command=lambda: self._select_nav("reports")).pack(side="left", padx=(0, 6))
        ttk.Button(act_col, text="📣 Broadcast toàn Server", style="Primary.TButton", command=self._broadcast_notice).pack(side="left")

        # 4 KPI Cards with Mini Sparklines
        kpi_row = tk.Frame(view, bg=COLORS["bg_app"])
        kpi_row.pack(fill="x", pady=(0, 10))
        kpi_specs = (
            ("online", "Peers Đang Online", "Kết nối Socket TCP", COLORS["primary_soft"], COLORS["border_mint"], COLORS["primary_dark"], COLORS["primary"], "online"),
            ("rooms", "Phòng Hybrid P2P", "Direct 0-byte & Relay RAM", COLORS["bg_card"], COLORS["border"], COLORS["text"], COLORS["primary_dark"], "rooms"),
            ("reports", "Báo cáo Chờ xử lý", "Cần Admin kiểm duyệt", COLORS["danger_soft"], "#fecaca", COLORS["danger"], COLORS["danger"], "reports"),
            ("packets", "Tổng Gói HELI-TCP", "Khung tin đã xử lý", COLORS["info_soft"], "#bfdbfe", COLORS["info"], COLORS["info"], "rate"),
        )
        for idx, (var_key, title, sub, bg_c, bd_c, fg_c, spark_col, spark_key) in enumerate(kpi_specs):
            card = make_card(kpi_row, pad=10, bg=bg_c, border_color=bd_c)
            card.pack(side="left", fill="x", expand=True, padx=(0, 10 if idx < 3 else 0))
            tk.Label(card, text=title, bg=bg_c, fg=COLORS["text_muted"], font=FONTS["small_bold"]).pack(anchor="w")
            mid = tk.Frame(card, bg=bg_c)
            mid.pack(fill="x", pady=(2, 0))
            tk.Label(mid, textvariable=self._kpi_vars[var_key], bg=bg_c, fg=fg_c, font=("Segoe UI", 18, "bold")).pack(side="left")
            sc = tk.Canvas(mid, width=80, height=28, bg=bg_c, highlightthickness=0)
            sc.pack(side="right")
            sc.bind("<Configure>", lambda _e, sk=spark_key, c=sc, col=spark_col: _draw_sparkline(c, self._spark_history.get(sk, [0]), col))
            self._spark_canvases[spark_key] = sc
            tk.Label(card, text=sub, bg=bg_c, fg=COLORS["text_muted"], font=("Segoe UI", 8)).pack(anchor="w")

        # Middle Row: Real-time TCP Traffic + Moderation Donut
        mid_row = tk.Frame(view, bg=COLORS["bg_app"])
        mid_row.pack(fill="both", expand=True, pady=(0, 10))
        mid_row.columnconfigure(0, weight=2)
        mid_row.columnconfigure(1, weight=1)
        mid_row.rowconfigure(0, weight=1)

        chart_card = make_card(mid_row, pad=12, bg=COLORS["bg_card"], border_color=COLORS["border"])
        chart_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        ch_hdr = tk.Frame(chart_card, bg=COLORS["bg_card"])
        ch_hdr.pack(fill="x", pady=(0, 6))
        tk.Label(ch_hdr, text="📈 Lưu lượng gói tin HELI-TCP/1.0 (Real-time)", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(side="left")
        tk.Label(ch_hdr, textvariable=self.rate_var, bg=COLORS["primary_soft"], fg=COLORS["primary_dark"], font=FONTS["small_bold"], padx=8, pady=2).pack(side="right")
        tk.Label(
            chart_card,
            text="Đường xanh: tổng gói TCP mỗi giây  •  Đường đỏ: sự kiện cảnh báo AI / Safety / Báo cáo",
            bg=COLORS["bg_card"],
            fg=COLORS["text_muted"],
            font=("Segoe UI", 8),
        ).pack(anchor="w", pady=(0, 4))
        self.traffic_canvas = tk.Canvas(chart_card, height=130, bg=COLORS["bg_app"], highlightthickness=1, highlightbackground=COLORS["border"])
        self.traffic_canvas.pack(fill="both", expand=True)
        self.traffic_canvas.bind("<Configure>", lambda _e: _draw_traffic_chart(self.traffic_canvas, self._traffic_samples))

        donut_card = make_card(mid_row, pad=10, bg=COLORS["bg_card"], border_color=COLORS["border"])
        donut_card.grid(row=0, column=1, sticky="nsew")
        tk.Label(donut_card, text="⚖️ Phân bố Kiểm duyệt AI", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(anchor="w")
        self.donut_canvas = tk.Canvas(donut_card, height=112, bg=COLORS["bg_card"], highlightthickness=0)
        self.donut_canvas.pack(fill="both", expand=True, pady=(2, 4))
        self.donut_canvas.bind("<Configure>", lambda _e: self._redraw_moderation_donut())

        legend_grid = tk.Frame(donut_card, bg=COLORS["bg_card"])
        legend_grid.pack(fill="x")
        legend_grid.columnconfigure(0, weight=1)
        legend_grid.columnconfigure(1, weight=1)
        for idx, (k, label, bg_c, fg_c) in enumerate((
            ("approved", "● APPROVED", COLORS["primary_soft"], COLORS["primary_dark"]),
            ("pending", "● PENDING", COLORS["warning_soft"], COLORS["warning"]),
            ("rejected", "● REJECTED", COLORS["danger_soft"], COLORS["danger"]),
            ("crisis", "● CRISIS LOG", COLORS["info_soft"], COLORS["info"]),
        )):
            r_idx, c_idx = divmod(idx, 2)
            pill = tk.Frame(legend_grid, bg=bg_c, padx=6, pady=3)
            pill.grid(row=r_idx, column=c_idx, sticky="ew", padx=(0, 4 if c_idx == 0 else 0), pady=2)
            tk.Label(pill, text=label, bg=bg_c, fg=fg_c, font=("Segoe UI", 8, "bold")).pack(side="left")
            tk.Label(pill, textvariable=self._donut_vars[k], bg=bg_c, fg=fg_c, font=("Segoe UI", 8, "bold")).pack(side="right")

        # Bottom Row: Action Breakdown + Latest Alerts
        bot_row = tk.Frame(view, bg=COLORS["bg_app"])
        bot_row.pack(fill="x")
        bot_row.columnconfigure(0, weight=1)
        bot_row.columnconfigure(1, weight=1)

        act_card = make_card(bot_row, pad=10, bg=COLORS["bg_card"], border_color=COLORS["border"])
        act_card.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        tk.Label(act_card, text="🧩 Nhóm Lệnh HELI-TCP/1.0 (IN)", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(anchor="w", pady=(0, 6))
        act_grid = tk.Frame(act_card, bg=COLORS["bg_card"])
        act_grid.pack(fill="x")
        for idx, (akey, albl, bg_c, fg_c) in enumerate((
            ("AUTH", "AUTH", COLORS["bg_app"], COLORS["text"]),
            ("POSTS", "POSTS", COLORS["primary_soft"], COLORS["primary_dark"]),
            ("CHAT", "P2P", COLORS["info_soft"], COLORS["info"]),
            ("AI", "AI", COLORS["warning_soft"], COLORS["warning"]),
            ("OTHER", "MOOD", COLORS["bg_app"], COLORS["text_muted"]),
        )):
            box = tk.Frame(act_grid, bg=bg_c, padx=5, pady=5, highlightbackground=COLORS["border"], highlightthickness=1)
            box.pack(side="left", fill="x", expand=True, padx=(0, 4 if idx < 4 else 0))
            tk.Label(box, text=albl, bg=bg_c, fg=fg_c, font=("Segoe UI", 8, "bold")).pack()
            tk.Label(box, textvariable=self._action_vars[akey], bg=bg_c, fg=fg_c, font=("Segoe UI", 12, "bold")).pack()

        alert_card = make_card(bot_row, pad=10, bg=COLORS["bg_card"], border_color=COLORS["border"])
        alert_card.grid(row=0, column=1, sticky="nsew")
        al_hdr = tk.Frame(alert_card, bg=COLORS["bg_card"])
        al_hdr.pack(fill="x", pady=(0, 4))
        tk.Label(al_hdr, text="🚨 Sự kiện An toàn & Báo cáo gần nhất", bg=COLORS["bg_card"], fg=COLORS["text"], font=FONTS["h2"]).pack(side="left")
        ttk.Button(al_hdr, text="Xem →", style="Secondary.TButton", command=lambda: self._select_nav("reports")).pack(side="right")

        self.tree_dash_alerts = ttk.Treeview(alert_card, columns=("time", "type", "details"), show="headings", height=3)
        for k, lbl, w in [("time", "Giờ", 58), ("type", "Sự kiện", 115), ("details", "Chi tiết", 180)]:
            self.tree_dash_alerts.heading(k, text=lbl)
            self.tree_dash_alerts.column(k, width=w)
        self.tree_dash_alerts.pack(fill="both", expand=True)

    def _build_view_clients(self) -> None:
        tab = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["peers"] = tab

        toolbar = make_card(tab, pad=8)
        toolbar.pack(fill="x", pady=(0, 8))

        ttk.Button(toolbar, text="🔍 Xem dữ liệu Client", style="Info.TButton", command=self._inspect_selected_client).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(toolbar, text="💬 Cảnh báo", style="Primary.TButton", command=self._notice_selected_client).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(toolbar, text="📣 Broadcast", style="Secondary.TButton", command=self._broadcast_notice).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(toolbar, text="🔌 Kick TCP", style="Warn.TButton", command=self._kick_selected_client).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(toolbar, text="🔒 Khóa TK", style="Danger.TButton", command=self._suspend_selected_client).pack(
            side="left"
        )

        cols = (
            "connId",
            "endpoint",
            "machine",
            "username",
            "anon",
            "screen",
            "p2pPort",
            "p2pMode",
            "room",
            "packets",
            "connectedAt",
        )
        table_card = make_card(tab, pad=6)
        table_card.pack(fill="both", expand=True)
        self.tree_clients = ttk.Treeview(table_card, columns=cols, show="headings", selectmode="browse")
        headers = {
            "connId": ("Conn ID", 88),
            "endpoint": ("IP:Port", 135),
            "machine": ("Tên máy", 105),
            "username": ("Username", 100),
            "anon": ("Bút danh", 125),
            "screen": ("Màn hình", 80),
            "p2pPort": ("P2P Port", 72),
            "p2pMode": ("Kênh P2P", 95),
            "room": ("Phòng Chat", 105),
            "packets": ("Gói IN/OUT", 80),
            "connectedAt": ("Kết nối lúc", 80),
        }
        for key, (label, width) in headers.items():
            self.tree_clients.heading(key, text=label)
            self.tree_clients.column(key, width=width, anchor="w")

        vsb = ttk.Scrollbar(table_card, orient="vertical", command=self.tree_clients.yview)
        self.tree_clients.configure(yscrollcommand=vsb.set)
        self.tree_clients.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree_clients.bind("<Double-1>", lambda _e: self._inspect_selected_client())

    def _build_view_rooms(self) -> None:
        tab = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["rooms"] = tab

        note_bar = make_card(tab, pad=8, bg=COLORS["info_soft"], border_color="#bfdbfe")
        note_bar.pack(fill="x", pady=(0, 8))
        tk.Label(
            note_bar,
            text="🔒 Hybrid P2P: Phòng 🟢 P2P Direct đi thẳng Peer↔Peer (0-byte trên Server RAM/DB). Phòng 🟡 Relay RAM chỉ giữ tin nhắn tạm trong RAM để Safety Shield & Admin giám sát — đóng phòng là tự xóa sạch.",
            bg=COLORS["info_soft"],
            fg=COLORS["info"],
            font=FONTS["small_bold"],
            anchor="w",
            wraplength=920,
            justify="left",
        ).pack(fill="x")

        paned = tk.PanedWindow(tab, orient="horizontal", bg=COLORS["bg_app"], sashwidth=6)
        paned.pack(fill="both", expand=True)

        left = make_card(paned, pad=8)
        tk.Label(left, text="Phòng Chat Hybrid P2P & Relay", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w", pady=(0, 6))
        self.tree_rooms = ttk.Treeview(
            left,
            columns=("roomId", "pair", "transport", "msgs", "risk"),
            show="headings",
            selectmode="browse",
        )
        for k, lbl, w in [
            ("roomId", "Phòng", 115),
            ("pair", "Hai máy tham gia", 175),
            ("transport", "Loại", 105),
            ("msgs", "Tin", 44),
            ("risk", "Rủi ro", 70),
        ]:
            self.tree_rooms.heading(k, text=lbl)
            self.tree_rooms.column(k, width=w)
        self.tree_rooms.pack(fill="both", expand=True)
        self.tree_rooms.bind("<<TreeviewSelect>>", lambda _e: self._on_room_select())
        paned.add(left, width=525)

        right = make_card(paned, pad=8)
        self.lbl_room_title = tk.Label(right, text="Chọn một phòng chat đang hoạt động để giám sát", bg=COLORS["bg_card"], font=FONTS["h2"])
        self.lbl_room_title.pack(anchor="w", pady=(0, 6))

        self.room_detail_container = tk.Frame(right, bg=COLORS["bg_card"])
        self.room_detail_container.pack(fill="both", expand=True, pady=(0, 8))

        self.direct_privacy_card = make_card(self.room_detail_container, pad=16, bg=COLORS["primary_soft"], border_color=COLORS["border_mint"])
        tk.Label(
            self.direct_privacy_card,
            text="🟢 Phòng P2P Direct — Quyền riêng tư Tuyệt đối (0-byte Server Retention)",
            bg=COLORS["primary_soft"],
            fg=COLORS["primary_dark"],
            font=FONTS["h2"],
            anchor="w",
        ).pack(anchor="w", pady=(0, 8))
        self.lbl_direct_privacy_info = tk.Label(
            self.direct_privacy_card,
            text=(
                "• Hai client đang kết nối TCP trực tiếp Peer ↔ Peer (HELI-TCP/1.0 + HMAC-SHA256).\n"
                "• 0-byte nội dung tin nhắn đi qua hoặc được lưu trong Server RAM hay Cơ sở dữ liệu.\n"
                "• Safety Shield chạy cục bộ trên thiết bị Client; khi có vi phạm, người dùng gửi Báo cáo Chat P2P tại mục Báo cáo Vi phạm.\n"
                "• Nhấn 'Đóng tín hiệu Tracker' bên dưới để gỡ metadata khỏi Server RAM mà KHÔNG ngắt kết nối P2P giữa hai máy."
            ),
            bg=COLORS["primary_soft"],
            fg=COLORS["text"],
            font=FONTS["body"],
            justify="left",
            wraplength=460,
            anchor="w",
        )
        self.lbl_direct_privacy_info.pack(fill="x", anchor="w")

        self.txt_room_log = tk.Text(
            self.room_detail_container,
            height=10,
            wrap="word",
            state="disabled",
            bg=COLORS["bg_subtle"],
            font=FONTS["body"],
            relief="flat",
            padx=10,
            pady=8,
        )
        self.txt_room_log.tag_configure("warn", foreground=COLORS["warning"], font=FONTS["bold"])
        self.txt_room_log.tag_configure("danger", foreground=COLORS["danger"], font=FONTS["bold"])
        self.txt_room_log.tag_configure("admin", foreground=COLORS["info"], font=FONTS["bold"])
        self.txt_room_log.pack(fill="both", expand=True)

        bottom = tk.Frame(right, bg=COLORS["bg_card"])
        bottom.pack(fill="x")
        self.ent_intervene = ttk.Entry(bottom, state="disabled")
        self.ent_intervene.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.ent_intervene.bind("<Return>", lambda _e: self._intervene_selected_room())
        self.btn_intervene = ttk.Button(
            bottom,
            text="📩 Can thiệp (Admin)",
            style="Primary.TButton",
            command=self._intervene_selected_room,
            state="disabled",
        )
        self.btn_intervene.pack(side="left", padx=(0, 6))
        self.btn_close_room = ttk.Button(
            bottom,
            text="🛑 Đóng phòng Relay",
            style="Danger.TButton",
            command=self._close_selected_room,
            state="disabled",
        )
        self.btn_close_room.pack(side="left")
        paned.add(right)

    def _build_view_posts(self) -> None:
        t_posts = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["posts"] = t_posts

        flt = make_card(t_posts, pad=8)
        flt.pack(fill="x", pady=(0, 6))
        flt_row1 = tk.Frame(flt, bg=COLORS["bg_card"])
        flt_row1.pack(fill="x", pady=(0, 6))
        tk.Label(flt_row1, text="Trạng thái:", bg=COLORS["bg_card"]).pack(side="left")
        self.post_status_flt = ttk.Combobox(flt_row1, values=["Tất cả", "APPROVED", "PENDING", "REJECTED"], width=11, state="readonly")
        self.post_status_flt.set("Tất cả")
        self.post_status_flt.pack(side="left", padx=(4, 8))

        tk.Label(flt_row1, text="Chế độ:", bg=COLORS["bg_card"]).pack(side="left")
        self.post_vis_flt = ttk.Combobox(flt_row1, values=["Tất cả", "Công khai", "Riêng tư"], width=10, state="readonly")
        self.post_vis_flt.set("Tất cả")
        self.post_vis_flt.pack(side="left", padx=(4, 8))

        tk.Label(flt_row1, text="Từ khóa:", bg=COLORS["bg_card"]).pack(side="left")
        self.post_kw_var = tk.StringVar(master=self.root)
        ttk.Entry(flt_row1, textvariable=self.post_kw_var, width=18).pack(side="left", padx=(4, 6))
        ttk.Button(flt_row1, text="Lọc", style="Secondary.TButton", command=self._refresh_posts_table).pack(side="left")

        flt_row2 = tk.Frame(flt, bg=COLORS["bg_card"])
        flt_row2.pack(fill="x")
        ttk.Button(flt_row2, text="✅ Duyệt (APPROVED)", style="Primary.TButton", command=lambda: self._moderate_selected_post("APPROVED")).pack(side="left", padx=(0, 6))
        ttk.Button(flt_row2, text="⛔ Từ chối (REJECTED)", style="Warn.TButton", command=lambda: self._moderate_selected_post("REJECTED")).pack(side="left", padx=(0, 6))
        ttk.Button(flt_row2, text="🗑️ Xóa bài", style="Danger.TButton", command=self._delete_selected_post).pack(side="left")

        paned_p = tk.PanedWindow(t_posts, orient="horizontal", bg=COLORS["bg_app"], sashwidth=6)
        paned_p.pack(fill="both", expand=True)

        p_left = make_card(paned_p, pad=6)
        self.tree_posts = ttk.Treeview(
            p_left,
            columns=("id", "author", "mood", "vis", "status", "aiClass", "reports", "preview"),
            show="headings",
            selectmode="browse",
        )
        for k, lbl, w in [
            ("id", "ID", 64),
            ("author", "Tác giả", 95),
            ("mood", "Cảm xúc", 74),
            ("vis", "Chế độ", 80),
            ("status", "Trạng thái", 80),
            ("aiClass", "AI Phân loại", 105),
            ("reports", "BC", 36),
            ("preview", "Nội dung", 150),
        ]:
            self.tree_posts.heading(k, text=lbl)
            self.tree_posts.column(k, width=w)
        self.tree_posts.pack(fill="both", expand=True)
        self.tree_posts.bind("<<TreeviewSelect>>", lambda _e: self._on_post_select())
        paned_p.add(p_left, width=540)

        p_right = make_card(paned_p, pad=8)
        tk.Label(p_right, text="Chi tiết bài viết & Bình luận", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")
        self.txt_post_detail = tk.Text(p_right, height=6, wrap="word", state="disabled", bg=COLORS["bg_subtle"], relief="flat", padx=8, pady=6)
        self.txt_post_detail.pack(fill="x", pady=6)
        tk.Label(p_right, text="Bình luận (chọn để xóa):", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(anchor="w")
        self.tree_post_comments = ttk.Treeview(p_right, columns=("cid", "author", "content"), show="headings", selectmode="browse", height=6)
        for k, lbl, w in [("cid", "ID", 56), ("author", "Người viết", 90), ("content", "Nội dung", 160)]:
            self.tree_post_comments.heading(k, text=lbl)
            self.tree_post_comments.column(k, width=w)
        self.tree_post_comments.pack(fill="both", expand=True, pady=(4, 6))
        ttk.Button(p_right, text="🗑️ Xóa bình luận đang chọn", style="Danger.TButton", command=self._delete_selected_comment).pack(anchor="e")
        paned_p.add(p_right)

    def _build_view_reports(self) -> None:
        t_rep = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["reports"] = t_rep

        r_bar = make_card(t_rep, pad=8)
        r_bar.pack(fill="x", pady=(0, 6))
        r_row1 = tk.Frame(r_bar, bg=COLORS["bg_card"])
        r_row1.pack(fill="x", pady=(0, 6))
        tk.Label(r_row1, text="Trạng thái:", bg=COLORS["bg_card"]).pack(side="left")
        self.rep_status_flt = ttk.Combobox(r_row1, values=["Tất cả", "PENDING", "REVIEWING", "RESOLVED", "REJECTED"], width=11, state="readonly")
        self.rep_status_flt.set("Tất cả")
        self.rep_status_flt.pack(side="left", padx=(4, 8))

        tk.Label(r_row1, text="Loại:", bg=COLORS["bg_card"]).pack(side="left")
        self.rep_type_flt = ttk.Combobox(r_row1, values=["Tất cả", "📝 Bài viết", "💬 Chat P2P"], width=12, state="readonly")
        self.rep_type_flt.set("Tất cả")
        self.rep_type_flt.pack(side="left", padx=(4, 6))
        self.rep_type_flt.bind("<<ComboboxSelected>>", lambda _e: self._refresh_reports_table())
        ttk.Button(r_row1, text="Lọc", style="Secondary.TButton", command=self._refresh_reports_table).pack(side="left")

        r_row2 = tk.Frame(r_bar, bg=COLORS["bg_card"])
        r_row2.pack(fill="x")
        ttk.Button(r_row2, text="🔄 Đang xem xét", style="Secondary.TButton", command=lambda: self._resolve_selected_report("REVIEWING")).pack(side="left", padx=(0, 4))
        ttk.Button(r_row2, text="✅ Đã xử lý", style="Primary.TButton", command=lambda: self._resolve_selected_report("RESOLVED")).pack(side="left", padx=(0, 4))
        ttk.Button(r_row2, text="❌ Từ chối BC", style="Secondary.TButton", command=lambda: self._resolve_selected_report("REJECTED")).pack(side="left", padx=(0, 4))
        self.btn_rep_delete_post = ttk.Button(
            r_row2,
            text="🗑️ Xóa bài vi phạm",
            style="Warn.TButton",
            command=lambda: self._resolve_selected_report("RESOLVED", delete_post=True),
        )
        self.btn_rep_delete_post.pack(side="left", padx=(0, 4))
        self.btn_rep_suspend = ttk.Button(
            r_row2,
            text="🔒 Khóa tài khoản",
            style="Danger.TButton",
            command=lambda: self._resolve_selected_report("RESOLVED", delete_post=False, suspend_author=True),
        )
        self.btn_rep_suspend.pack(side="left")

        paned_r = tk.PanedWindow(t_rep, orient="horizontal", bg=COLORS["bg_app"], sashwidth=6)
        paned_r.pack(fill="both", expand=True)
        r_left = make_card(paned_r, pad=6)
        self.tree_reports = ttk.Treeview(
            r_left,
            columns=("id", "type", "status", "reason", "reporter", "author", "postPreview"),
            show="headings",
            selectmode="browse",
        )
        for k, lbl, w in [
            ("id", "ID", 60),
            ("type", "Loại", 84),
            ("status", "Trạng thái", 78),
            ("reason", "Lý do vi phạm", 115),
            ("reporter", "Người báo cáo", 92),
            ("author", "Đối tượng", 96),
            ("postPreview", "Nội dung / Chứng cứ", 140),
        ]:
            self.tree_reports.heading(k, text=lbl)
            self.tree_reports.column(k, width=w)
        self.tree_reports.pack(fill="both", expand=True)
        self.tree_reports.bind("<<TreeviewSelect>>", lambda _e: self._on_report_select())
        paned_r.add(r_left, width=520)

        r_right = make_card(paned_r, pad=8)
        tk.Label(r_right, text="Chi tiết báo cáo & Nội dung bị tố cáo", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")
        rep_detail_box = tk.Frame(r_right, bg=COLORS["bg_card"])
        rep_detail_box.pack(fill="both", expand=True, pady=(6, 8))
        rep_detail_sb = ttk.Scrollbar(rep_detail_box, orient="vertical")
        self.txt_report_detail = tk.Text(
            rep_detail_box,
            height=10,
            wrap="word",
            state="disabled",
            bg=COLORS["bg_subtle"],
            relief="flat",
            padx=8,
            pady=6,
            yscrollcommand=rep_detail_sb.set,
        )
        rep_detail_sb.configure(command=self.txt_report_detail.yview)
        self.txt_report_detail.pack(side="left", fill="both", expand=True)
        rep_detail_sb.pack(side="right", fill="y")
        rep_footer = tk.Frame(r_right, bg=COLORS["bg_card"])
        rep_footer.pack(fill="x")
        self.btn_rep_jump_user = ttk.Button(
            rep_footer,
            text="👤 Mở ở Tab User",
            style="Info.TButton",
            command=self._jump_to_reported_user_tab,
            state="disabled",
        )
        self.btn_rep_jump_user.pack(side="left", padx=(0, 6))
        self.btn_rep_inspect_user = ttk.Button(
            rep_footer,
            text="🔍 Xem dữ liệu User",
            style="Secondary.TButton",
            command=self._inspect_reported_user,
            state="disabled",
        )
        self.btn_rep_inspect_user.pack(side="left")
        paned_r.add(r_right)

    def _build_view_users(self) -> None:
        t_users = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["users"] = t_users

        u_bar = make_card(t_users, pad=8)
        u_bar.pack(fill="x", pady=(0, 6))
        u_row1 = tk.Frame(u_bar, bg=COLORS["bg_card"])
        u_row1.pack(fill="x", pady=(0, 6))
        tk.Label(u_row1, text="Tìm user:", bg=COLORS["bg_card"]).pack(side="left")
        self.user_search_var = tk.StringVar(master=self.root)
        ttk.Entry(u_row1, textvariable=self.user_search_var, width=24).pack(side="left", padx=(4, 6))
        ttk.Button(u_row1, text="Tìm", style="Secondary.TButton", command=self._refresh_users_table).pack(side="left")

        u_row2 = tk.Frame(u_bar, bg=COLORS["bg_card"])
        u_row2.pack(fill="x")
        ttk.Button(u_row2, text="🔍 Xem toàn bộ dữ liệu User", style="Info.TButton", command=self._inspect_selected_user_row).pack(side="left", padx=(0, 6))
        ttk.Button(u_row2, text="🔒 Khóa (SUSPEND)", style="Danger.TButton", command=lambda: self._toggle_selected_user_status("SUSPENDED")).pack(side="left", padx=(0, 6))
        ttk.Button(u_row2, text="🔓 Mở khóa (ACTIVE)", style="Primary.TButton", command=lambda: self._toggle_selected_user_status("ACTIVE")).pack(side="left")

        table_card = make_card(t_users, pad=6)
        table_card.pack(fill="both", expand=True)
        self.tree_users = ttk.Treeview(table_card, columns=("id", "username", "anon", "role", "status", "guest", "created"), show="headings", selectmode="browse")
        for k, lbl, w in [("id", "User ID", 130), ("username", "Username", 110), ("anon", "Bút danh", 150), ("role", "Vai trò", 65), ("status", "Trạng thái", 90), ("guest", "Khách", 60), ("created", "Ngày tạo", 140)]:
            self.tree_users.heading(k, text=lbl)
            self.tree_users.column(k, width=w)
        self.tree_users.pack(fill="both", expand=True)
        self.tree_users.bind("<Double-1>", lambda _e: self._inspect_selected_user_row())

    def _build_view_ai(self) -> None:
        tab = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["ai"] = tab

        sub_nb = ttk.Notebook(tab)
        sub_nb.pack(fill="both", expand=True)

        # AI Chats viewer
        t_ai = tk.Frame(sub_nb, bg=COLORS["bg_app"], padx=6, pady=6)
        sub_nb.add(t_ai, text="🤖 Lịch sử Chat với AI (Đã lưu)")
        paned_ai = tk.PanedWindow(t_ai, orient="horizontal", bg=COLORS["bg_app"], sashwidth=6)
        paned_ai.pack(fill="both", expand=True)
        a_left = make_card(paned_ai, pad=6)
        self.tree_ai_sessions = ttk.Treeview(a_left, columns=("sid", "user", "bot", "count", "updated"), show="headings", selectmode="browse")
        for k, lbl, w in [("sid", "Session ID", 110), ("user", "Client", 120), ("bot", "Trợ lý AI", 120), ("count", "Tin", 42), ("updated", "Cập nhật", 120)]:
            self.tree_ai_sessions.heading(k, text=lbl)
            self.tree_ai_sessions.column(k, width=w)
        self.tree_ai_sessions.pack(fill="both", expand=True)
        self.tree_ai_sessions.bind("<<TreeviewSelect>>", lambda _e: self._on_ai_session_select())
        paned_ai.add(a_left, width=520)

        a_right = make_card(paned_ai, pad=8)
        tk.Label(a_right, text="Nội dung hội thoại AI đã lưu", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")
        self.txt_ai_detail = tk.Text(a_right, wrap="word", state="disabled", bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
        self.txt_ai_detail.pack(fill="both", expand=True, pady=(6, 0))
        paned_ai.add(a_right)

        # AI Moderation & P2P Audit sub-view
        t_ai_aud = tk.Frame(sub_nb, bg=COLORS["bg_app"], padx=6, pady=6)
        sub_nb.add(t_ai_aud, text="⚖️ AI Moderation Audit")
        aud_bar = make_card(t_ai_aud, pad=8)
        aud_bar.pack(fill="x", pady=(0, 6))
        tk.Label(aud_bar, text="Lọc sự kiện AI & P2P:", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(side="left")
        self.ai_audit_flt = ttk.Combobox(
            aud_bar,
            values=["Tất cả AI & P2P", *AI_P2P_AUDIT_EVENT_TYPES],
            width=28,
            state="readonly",
        )
        self.ai_audit_flt.set("Tất cả AI & P2P")
        self.ai_audit_flt.pack(side="left", padx=(6, 8))
        self.ai_audit_flt.bind("<<ComboboxSelected>>", lambda _e: self._render_ai_audit_table())
        ttk.Button(aud_bar, text="↻ Làm mới", style="Secondary.TButton", command=self._refresh_ai_and_audit_tabs).pack(side="left")

        self.tree_ai_audit = ttk.Treeview(
            t_ai_aud,
            columns=("time", "type", "user", "ip", "details"),
            show="headings",
        )
        for k, lbl, w in [
            ("time", "Thời gian", 135),
            ("type", "Sự kiện AI / P2P", 165),
            ("user", "Client", 125),
            ("ip", "IP:Port", 125),
            ("details", "Chi tiết kiểm duyệt / Audit", 390),
        ]:
            self.tree_ai_audit.heading(k, text=lbl)
            self.tree_ai_audit.column(k, width=w)
        self.tree_ai_audit.pack(fill="both", expand=True)

        # Safety Shield & Audit
        t_saf = tk.Frame(sub_nb, bg=COLORS["bg_app"], padx=6, pady=6)
        sub_nb.add(t_saf, text="🛡️ Safety Shield & Nhật ký Hệ thống")
        paned_s = tk.PanedWindow(t_saf, orient="vertical", bg=COLORS["bg_app"], sashwidth=6)
        paned_s.pack(fill="both", expand=True)
        s_top = make_card(paned_s, pad=6)
        tk.Label(s_top, text="Cảnh báo Safety Shield gần nhất", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(anchor="w")
        self.tree_safety = ttk.Treeview(s_top, columns=("time", "user", "risk", "issues", "advice"), show="headings")
        for k, lbl, w in [("time", "Thời gian", 125), ("user", "Người dùng", 125), ("risk", "Mức độ", 75), ("issues", "Dấu hiệu", 220), ("advice", "Khuyến nghị", 280)]:
            self.tree_safety.heading(k, text=lbl)
            self.tree_safety.column(k, width=w)
        self.tree_safety.pack(fill="both", expand=True, pady=(4, 0))
        paned_s.add(s_top, height=220)

        s_bot = make_card(paned_s, pad=6)
        s_bot_hdr = tk.Frame(s_bot, bg=COLORS["bg_card"])
        s_bot_hdr.pack(fill="x")
        tk.Label(s_bot_hdr, text="Nhật ký kết nối & quản trị TCP (Audit Logs)", bg=COLORS["bg_card"], font=FONTS["h2"]).pack(side="left")
        self.audit_type_flt = ttk.Combobox(
            s_bot_hdr,
            values=[
                "Tất cả",
                "AI & P2P Audit",
                *AI_P2P_AUDIT_EVENT_TYPES,
                "CONNECT",
                "DISCONNECT",
                "LOGIN",
                "KICK",
                "SUSPEND",
                "ACTIVATE",
                "REPORT_RESOLVED",
                "POST_MODERATED",
            ],
            width=24,
            state="readonly",
        )
        self.audit_type_flt.set("Tất cả")
        self.audit_type_flt.pack(side="right")
        self.audit_type_flt.bind("<<ComboboxSelected>>", lambda _e: self._render_general_audit_table())
        tk.Label(s_bot_hdr, text="Bộ lọc:", bg=COLORS["bg_card"], font=FONTS["small"]).pack(side="right", padx=(0, 6))

        self.tree_audit = ttk.Treeview(s_bot, columns=("time", "type", "ip", "user", "details"), show="headings")
        for k, lbl, w in [("time", "Thời gian", 130), ("type", "Sự kiện", 140), ("ip", "IP:Port", 125), ("user", "Client", 120), ("details", "Chi tiết", 320)]:
            self.tree_audit.heading(k, text=lbl)
            self.tree_audit.column(k, width=w)
        self.tree_audit.pack(fill="both", expand=True, pady=(4, 0))
        paned_s.add(s_bot)

    def _build_view_packets(self) -> None:
        t_pkt = tk.Frame(self.content_area, bg=COLORS["bg_app"])
        self._views["packets"] = t_pkt

        pkt_bar = make_card(t_pkt, pad=8)
        pkt_bar.pack(fill="x", pady=(0, 6))
        tk.Label(pkt_bar, text="Theo dõi trực tiếp các gói tin HELI-TCP/1.0 đi qua Socket TCP", bg=COLORS["bg_card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Button(pkt_bar, text="Xóa log gói tin", style="Secondary.TButton", command=lambda: self.tree_packets.delete(*self.tree_packets.get_children())).pack(side="right")

        table_card = make_card(t_pkt, pad=6)
        table_card.pack(fill="both", expand=True)
        self.tree_packets = ttk.Treeview(table_card, columns=("time", "dir", "endpoint", "connId", "label"), show="headings")
        for k, lbl, w in [("time", "Thời gian", 100), ("dir", "Chiều", 70), ("endpoint", "Client IP:Port", 160), ("connId", "Conn ID", 110), ("label", "Action / Event TCP", 320)]:
            self.tree_packets.heading(k, text=lbl)
            self.tree_packets.column(k, width=w)
        self.tree_packets.pack(fill="both", expand=True)

    # ---- SERVER LIFECYCLE ----
    def start_server(self) -> None:
        if self.tcp_server.running:
            return
        host = self.host_var.get().strip() or "0.0.0.0"
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Lỗi cổng TCP", "TCP Port phải là số nguyên hợp lệ (VD: 9000).", parent=self.root)
            return

        def _done(_res, err):
            if err:
                messagebox.showerror("Không thể khởi động TCP Server", str(err), parent=self.root)

        self._run_async(self.tcp_server.start(host, port), on_done=_done)

    def stop_server(self) -> None:
        if not self.tcp_server.running:
            return
        self._run_async(self.tcp_server.stop())

    def toggle_server(self) -> None:
        if self.tcp_server.running:
            self.stop_server()
        else:
            self.start_server()

    def shutdown(self) -> None:
        if self._shutting_down:
            return
        self._shutting_down = True
        for attr_name in ("_after_id", "_tick_after_id"):
            timer_id = getattr(self, attr_name, None)
            if timer_id is not None:
                try:
                    self.root.after_cancel(timer_id)
                except Exception:
                    pass
                setattr(self, attr_name, None)
        if self._loop and self._loop.is_running():
            if self.tcp_server.running:
                try:
                    asyncio.run_coroutine_threadsafe(self.tcp_server.stop(), self._loop).result(timeout=3.0)
                except Exception:
                    pass
            self._loop.call_soon_threadsafe(self._loop.stop)
        if self._loop_thread and self._loop_thread.is_alive():
            self._loop_thread.join(timeout=2.0)
        if getattr(self, "tcp_server", None) is not None:
            self.tcp_server.on_ui_event = None
        drain_queue_quiet(self._ui_queue)
        for cache_attr in (
            "_posts_cache",
            "_reports_cache",
            "_users_cache",
            "_ai_sessions_cache",
            "_audit_logs_cache",
            "_pending_audit_conns",
            "_photo_cache",
            "_inspector_photos",
            "_kpi_vars",
            "_donut_vars",
            "_action_vars",
            "_nav_badge_vars",
            "_spark_canvases",
            "_nav_buttons",
            "_views",
        ):
            cache = getattr(self, cache_attr, None)
            if cache is not None and hasattr(cache, "clear"):
                cache.clear()
        self._db_executor.shutdown(wait=True, cancel_futures=True)

    # ---- DASHBOARD METRICS & CHARTS ----
    def _tick_dashboard_metrics(self, reschedule: bool = True) -> None:
        if self._shutting_down:
            return
        try:
            if self._server_started_at is not None and self.tcp_server.running:
                self.uptime_var.set(_format_uptime(time.monotonic() - self._server_started_at))
            else:
                self.uptime_var.set("00:00:00")

            total_pkts = self.tcp_server.total_packets
            pkt_delta = max(0, total_pkts - self._last_tick_packets)
            self._last_tick_packets = total_pkts
            alert_delta = self._sec_alert_counter
            self._sec_alert_counter = 0

            self.rate_var.set(f"{pkt_delta} gói/s")
            now_lbl = datetime.datetime.now().strftime("%H:%M:%S")
            self._traffic_samples.append((now_lbl, pkt_delta, alert_delta))
            if len(self._traffic_samples) > 20:
                del self._traffic_samples[:-20]

            online = len(self.tcp_server.state.connections)
            rooms = len(self.tcp_server.state.active_rooms)
            pending_rep = sum(1 for r in self._reports_cache if r.get("status") == "PENDING")
            for skey, sval in (("online", online), ("rooms", rooms), ("reports", pending_rep), ("rate", pkt_delta)):
                hist = self._spark_history[skey]
                hist.append(sval)
                if len(hist) > 16:
                    del hist[:-16]

            self._update_db_status_badge()
            if self.active_nav == "dashboard":
                self._redraw_dashboard_charts()
        except Exception:
            pass

        if reschedule and not self._shutting_down:
            try:
                self._tick_after_id = self.root.after(1000, self._tick_dashboard_metrics)
            except tk.TclError:
                pass

    def _redraw_moderation_donut(self) -> None:
        approved = sum(1 for p in self._posts_cache if (p.get("status") or "") == "APPROVED")
        pending = sum(1 for p in self._posts_cache if (p.get("status") or "") == "PENDING")
        rejected = sum(1 for p in self._posts_cache if (p.get("status") or "") == "REJECTED")
        crisis = sum(1 for ev in self._audit_logs_cache if str(ev.get("eventType") or "") == "AI_MOD_CRISIS")
        self._donut_vars["approved"].set(str(approved))
        self._donut_vars["pending"].set(str(pending))
        self._donut_vars["rejected"].set(str(rejected))
        self._donut_vars["crisis"].set(str(crisis))
        if hasattr(self, "donut_canvas"):
            _draw_moderation_donut(self.donut_canvas, approved, pending, rejected)

    def _redraw_dashboard_charts(self) -> None:
        if hasattr(self, "traffic_canvas"):
            _draw_traffic_chart(self.traffic_canvas, self._traffic_samples)
        self._redraw_moderation_donut()
        spark_colors = {
            "online": COLORS["primary"],
            "rooms": COLORS["primary_dark"],
            "reports": COLORS["danger"],
            "rate": COLORS["info"],
        }
        for skey, canvas in self._spark_canvases.items():
            _draw_sparkline(canvas, self._spark_history.get(skey, [0]), spark_colors.get(skey, COLORS["primary"]))

    # ---- DATA REFRESHERS ----
    def _refresh_all_data(self) -> None:
        self._refresh_clients_table()
        self._refresh_rooms_list()
        self._refresh_posts_table()
        self._refresh_reports_table()
        self._refresh_users_table()
        self._refresh_ai_and_audit_tabs()
        self._update_stats_banner()

    def _update_stats_banner(self) -> None:
        online = len(self.tcp_server.state.connections)
        rooms_snap = self.tcp_server.state.list_active_rooms_snapshot(include_messages=False)
        direct_count = sum(1 for r in rooms_snap if r.get("transportMode") == "DIRECT")
        relay_count = sum(1 for r in rooms_snap if r.get("transportMode") == "RELAY")
        pending_rep = sum(1 for r in self._reports_cache if r.get("status") == "PENDING")
        pkts = self.tcp_server.total_packets
        self.stats_var.set(
            f"Online: {online} | P2P Direct: {direct_count} | Relay Live: {relay_count} | Báo cáo chờ: {pending_rep} | Gói TCP: {pkts}"
        )
        if getattr(self, "_kpi_vars", None):
            try:
                self._kpi_vars["online"].set(str(online))
                self._kpi_vars["direct"].set(str(direct_count))
                self._kpi_vars["relay"].set(str(relay_count))
                self._kpi_vars["rooms"].set(f"{direct_count}D / {relay_count}R")
                self._kpi_vars["reports"].set(str(pending_rep))
                self._kpi_vars["packets"].set(str(pkts))
            except Exception:
                pass
        if getattr(self, "_nav_badge_vars", None):
            try:
                self._nav_badge_vars["peers"].set(str(online))
                self._nav_badge_vars["rooms"].set(str(len(rooms_snap)))
                self._nav_badge_vars["posts"].set(str(len(self._posts_cache)))
                self._nav_badge_vars["reports"].set(f"{pending_rep} chờ" if pending_rep else "0")
                self._nav_badge_vars["users"].set(str(len(self._users_cache)))
                self._nav_badge_vars["packets"].set(str(pkts))
            except Exception:
                pass

    def _refresh_clients_table(self) -> None:
        try:
            sel = self.tree_clients.selection()
            sel_id = sel[0] if sel else None
            self.tree_clients.delete(*self.tree_clients.get_children())
            for c in self.tcp_server.state.list_connections_snapshot():
                ts = datetime.datetime.fromtimestamp(c["connectedAt"]).strftime("%H:%M:%S")
                p2p_port = int(c.get("p2pPort") or 0)
                p2p_port_str = str(p2p_port) if p2p_port > 0 else "-"
                p2p_mode_str = _format_p2p_mode_label(c.get("p2pMode"))
                self.tree_clients.insert(
                    "",
                    "end",
                    iid=c["connId"],
                    values=(
                        c["connId"],
                        c["endpoint"],
                        c["machineName"] or "-",
                        c["username"] or "(Chưa login)",
                        c["anonymousName"],
                        c["activeScreen"],
                        p2p_port_str,
                        p2p_mode_str,
                        c["currentRoomId"] or "-",
                        f"{c['packetsIn']}/{c['packetsOut']}",
                        ts,
                    ),
                )
            if sel_id and self.tree_clients.exists(sel_id):
                self.tree_clients.selection_set(sel_id)
        except tk.TclError:
            pass

    def _apply_room_mode_ui(self, mode: Optional[str]) -> None:
        clean_mode = str(mode or "").strip().upper() if mode else ""
        if clean_mode == "DIRECT":
            self.txt_room_log.pack_forget()
            self._set_text(self.txt_room_log, "")
            if self.direct_privacy_card.winfo_manager() != "pack":
                self.direct_privacy_card.pack(fill="both", expand=True)
            self.ent_intervene.pack_forget()
            self.btn_intervene.pack_forget()
            self.ent_intervene.configure(state="disabled")
            self.btn_intervene.configure(state="disabled")
            self.btn_close_room.configure(text="🔌 Đóng tín hiệu Tracker", style="Warn.TButton", state="normal")
            return

        self.direct_privacy_card.pack_forget()
        if self.txt_room_log.winfo_manager() != "pack":
            self.txt_room_log.pack(fill="both", expand=True)
        if self.ent_intervene.winfo_manager() != "pack":
            self.ent_intervene.pack(side="left", fill="x", expand=True, padx=(0, 6), before=self.btn_close_room)
        if self.btn_intervene.winfo_manager() != "pack":
            self.btn_intervene.pack(side="left", padx=(0, 6), before=self.btn_close_room)

        if clean_mode == "RELAY":
            self.ent_intervene.configure(state="normal")
            self.btn_intervene.configure(state="normal")
            self.btn_close_room.configure(text="🛑 Đóng phòng Relay", style="Danger.TButton", state="normal")
        elif clean_mode == "NEGOTIATING":
            self.ent_intervene.configure(state="disabled")
            self.btn_intervene.configure(state="disabled")
            self.btn_close_room.configure(text="🛑 Đóng phòng", style="Danger.TButton", state="normal")
        else:
            self.ent_intervene.configure(state="disabled")
            self.btn_intervene.configure(state="disabled")
            self.btn_close_room.configure(text="🛑 Đóng phòng Relay", style="Danger.TButton", state="disabled")

    def _refresh_rooms_list(self) -> None:
        try:
            self.tree_rooms.delete(*self.tree_rooms.get_children())
            for r in self.tcp_server.state.list_active_rooms_snapshot(include_messages=False):
                self.tree_rooms.insert(
                    "",
                    "end",
                    iid=r["roomId"],
                    values=(
                        r["roomId"],
                        r["pairLabel"],
                        _format_room_transport_label(r.get("transportMode")),
                        r["messageCount"],
                        r["highestRisk"],
                    ),
                )
            if self._selected_room_id and self.tree_rooms.exists(self._selected_room_id):
                self.tree_rooms.selection_set(self._selected_room_id)
                self._render_selected_room_messages()
            elif self._selected_room_id and not self.tree_rooms.exists(self._selected_room_id):
                self._selected_room_id = None
                self.lbl_room_title.configure(text="Phòng đã đóng hoặc đã gỡ tín hiệu khỏi Server RAM")
                self._set_text(self.txt_room_log, "")
                self._apply_room_mode_ui(None)
            else:
                self._apply_room_mode_ui(None)
        except tk.TclError:
            pass

    def _on_room_select(self) -> None:
        sel = self.tree_rooms.selection()
        if not sel:
            return
        self._selected_room_id = sel[0]
        self._render_selected_room_messages()

    def _render_selected_room_messages(self) -> None:
        if not self._selected_room_id:
            return
        snap = self.tcp_server.state.get_room_snapshot(self._selected_room_id, include_messages=True)
        if not snap:
            return
        mode = str(snap.get("transportMode") or "NEGOTIATING").upper()
        mode_lbl = _format_room_transport_label(mode)
        self.lbl_room_title.configure(text=f"Phòng {snap['roomId']} [{mode_lbl}] — {snap['pairLabel']} ({snap['topic']})")
        self._apply_room_mode_ui(mode)
        if mode == "DIRECT":
            return

        self.txt_room_log.configure(state="normal")
        self.txt_room_log.delete("1.0", "end")
        messages = snap.get("messages", [])
        if mode == "NEGOTIATING" and not messages:
            self.txt_room_log.insert("end", "⏳ Hai máy đang bắt tay thiết lập P2P Direct (chưa chuyển qua Relay)...\n")
        for m in messages:
            t_str = datetime.datetime.fromtimestamp(m["timestamp"] / 1000.0).strftime("%H:%M:%S")
            risk = m.get("riskLevel", "SAFE")
            tag = "admin" if m.get("senderRole") == "admin" else ("danger" if risk == "DANGER" else ("warn" if risk == "WARNING" else ""))
            prefix = f"[{t_str}] {m['sender']}"
            if risk in ("WARNING", "DANGER"):
                prefix += f" [{risk}]"
            self.txt_room_log.insert("end", f"{prefix}: {m['text']}\n", tag or ())
        self.txt_room_log.see("end")
        self.txt_room_log.configure(state="disabled")

    def _refresh_posts_table(self) -> None:
        def _apply(rows, err):
            if err or self._shutting_down:
                return
            try:
                self._posts_cache = rows or []
                st_filter = self.post_status_flt.get()
                vis_filter = self.post_vis_flt.get()
                kw = self.post_kw_var.get().strip().lower()

                self.tree_posts.delete(*self.tree_posts.get_children())
                for p in self._posts_cache:
                    status = p.get("status") or "PENDING"
                    is_priv = bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
                    if st_filter != "Tất cả" and status != st_filter:
                        continue
                    if vis_filter == "Công khai" and is_priv:
                        continue
                    if vis_filter == "Riêng tư" and not is_priv:
                        continue
                    content = str(p.get("content") or "")
                    author = str(p.get("anonymousName") or p.get("anonymous_name") or "Ẩn danh")
                    if kw and kw not in content.lower() and kw not in author.lower():
                        continue
                    vis_label = "🔒 Riêng tư" if is_priv else "🌐 Công khai"
                    ai_label = _format_ai_classification(p)
                    preview = content.replace("\n", " ")[:60]
                    self.tree_posts.insert(
                        "",
                        "end",
                        iid=p["id"],
                        values=(
                            p["id"][:8],
                            author,
                            p.get("moodTag") or "",
                            vis_label,
                            status,
                            ai_label,
                            p.get("reportCount", 0),
                            preview,
                        ),
                    )
                self._update_stats_banner()
                if self.active_nav == "dashboard":
                    self._redraw_moderation_donut()
            except Exception:
                pass

        self._run_db(get_all_posts_admin, _apply)

    def _on_post_select(self) -> None:
        sel = self.tree_posts.selection()
        if not sel:
            return
        post_id = sel[0]
        p = get_post_by_id(post_id)
        if not p:
            return
        is_priv = bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
        ai_label = _format_ai_classification(p)
        detail = (
            f"ID: {p['id']}\n"
            f"Tác giả: {p.get('anonymousName')} (User ID: {p.get('userId')})\n"
            f"Cảm xúc: {p.get('moodTag')}  |  Chế độ: {'🔒 Riêng tư' if is_priv else '🌐 Công khai'}  |  Trạng thái: {p.get('status')}\n"
            f"AI Phân loại: {ai_label}\n"
            f"Lý do từ chối (nếu có): {p.get('rejectionReason') or '-'}\n"
            f"Ảnh đính kèm: {p.get('imageUrl') or 'Không có'}\n"
            f"--------------------------------------------------\n"
            f"{p.get('content')}\n"
        )
        self._set_text(self.txt_post_detail, detail)

        self.tree_post_comments.delete(*self.tree_post_comments.get_children())
        for c in get_comments_by_post_id(post_id):
            self.tree_post_comments.insert(
                "",
                "end",
                iid=c["id"],
                values=(c["id"][:8], c.get("authorName") or "Ẩn danh", str(c.get("content") or "")[:90]),
            )

    @staticmethod
    def _get_report_target_user_id(rep: Optional[dict[str, Any]]) -> Optional[str]:
        if not rep:
            return None
        uid = rep.get("author_id") or rep.get("targetUserId") or rep.get("target_user_id")
        clean = str(uid or "").strip()
        return clean or None

    def _get_selected_report(self) -> Optional[dict[str, Any]]:
        sel = self.tree_reports.selection()
        if not sel:
            return None
        return next((r for r in self._reports_cache if r["id"] == sel[0]), None)

    def _update_report_action_buttons(self, rep: Optional[dict[str, Any]]) -> None:
        disable_delete = bool(rep and (_is_p2p_report(rep) or not _report_has_post(rep)))
        has_target_user = bool(self._get_report_target_user_id(rep))
        try:
            self.btn_rep_delete_post.configure(state="disabled" if disable_delete else "normal")
            user_state = "normal" if has_target_user else "disabled"
            self.btn_rep_jump_user.configure(state=user_state)
            self.btn_rep_inspect_user.configure(state=user_state)
        except tk.TclError:
            pass

    def _refresh_reports_table(self) -> None:
        flt = self.rep_status_flt.get()
        status_arg = None if flt == "Tất cả" else flt
        type_filter = self.rep_type_flt.get()

        def _apply(rows, err):
            if err or self._shutting_down:
                return
            try:
                sel = self.tree_reports.selection()
                sel_id = sel[0] if sel else None
                self._reports_cache = rows or []
                self.tree_reports.delete(*self.tree_reports.get_children())
                for r in self._reports_cache:
                    is_p2p = _is_p2p_report(r)
                    if type_filter == "📝 Bài viết" and is_p2p:
                        continue
                    if type_filter == "💬 Chat P2P" and not is_p2p:
                        continue
                    type_label = "💬 Chat P2P" if is_p2p else "📝 Bài viết"
                    preview = str(r.get("post_content") or "").replace("\n", " ")[:55]
                    self.tree_reports.insert(
                        "",
                        "end",
                        iid=r["id"],
                        values=(
                            r["id"][:8],
                            type_label,
                            r.get("status"),
                            r.get("reason"),
                            r.get("reporter_name"),
                            r.get("author_name"),
                            preview,
                        ),
                    )
                if sel_id and self.tree_reports.exists(sel_id):
                    self.tree_reports.selection_set(sel_id)
                    self._on_report_select()
                else:
                    self._update_report_action_buttons(None)
                self._update_stats_banner()
            except Exception:
                pass

        self._run_db(lambda: get_post_reports(status=status_arg), _apply)

    def _on_report_select(self) -> None:
        sel = self.tree_reports.selection()
        if not sel:
            self._update_report_action_buttons(None)
            return
        rep = next((r for r in self._reports_cache if r["id"] == sel[0]), None)
        if not rep:
            self._update_report_action_buttons(None)
            return
        is_p2p = _is_p2p_report(rep)
        self._update_report_action_buttons(rep)
        type_label = "💬 Chat P2P" if is_p2p else "📝 Bài viết"
        target_line = (
            f"Target User ID: {rep.get('targetUserId') or rep.get('target_user_id') or '-'}"
            if is_p2p
            else f"Post ID: {rep.get('postId') or rep.get('post_id') or '-'}"
        )
        evidence_header = (
            f"CHỨNG CỨ CHAT P2P ĐÍNH KÈM ({target_line}):"
            if is_p2p
            else f"NỘI DUNG BÀI VIẾT BỊ BÁO CÁO ({target_line}):"
        )
        raw_evidence = str(rep.get("post_content") or "").strip()
        if is_p2p:
            if raw_evidence.startswith("[Chứng cứ Chat P2P]"):
                raw_evidence = raw_evidence[len("[Chứng cứ Chat P2P]"):].strip()
            evidence_body = raw_evidence or "(Không có tin nhắn đính kèm)"
        else:
            evidence_parts = [raw_evidence or "(Không có nội dung bài viết)"]
            post_id = rep.get("postId") if "postId" in rep else rep.get("post_id")
            if post_id:
                try:
                    post_obj = get_post_by_id(str(post_id))
                    post_comments = get_comments_by_post_id(str(post_id))
                except Exception:
                    post_obj, post_comments = None, []
                if post_obj:
                    meta_line = (
                        f"\n[Thông tin bài] Trạng thái: {post_obj.get('status') or '-'}"
                        f" | Cảm xúc: {post_obj.get('moodTag') or '-'}"
                        f" | AI: {_format_ai_classification(post_obj)}"
                    )
                    if post_obj.get("imageUrl"):
                        meta_line += f"\nẢnh đính kèm: {post_obj.get('imageUrl')}"
                    evidence_parts.append(meta_line)
                if post_comments:
                    cmt_lines = [f"\n--- BÌNH LUẬN TRÊN BÀI VIẾT ({len(post_comments)}) ---"]
                    for c in post_comments[:25]:
                        ts = str(c.get("createdAt") or c.get("created_at") or "")[:19]
                        author_c = c.get("authorName") or c.get("author_name") or "Ẩn danh"
                        cmt_lines.append(f"• [{ts}] {author_c}: {c.get('content') or ''}")
                    evidence_parts.append("\n".join(cmt_lines))
                elif post_obj:
                    evidence_parts.append("\n--- BÌNH LUẬN TRÊN BÀI VIẾT (0) ---\n(Chưa có bình luận nào)")
            evidence_body = "\n".join(evidence_parts)

        txt = (
            f"Mã báo cáo: {rep['id']}\n"
            f"Loại báo cáo: {type_label}  |  Trạng thái: {rep.get('status')}\n"
            f"Người báo cáo: {rep.get('reporter_name')}\n"
            f"Đối tượng / Tác giả: {rep.get('author_name')} ({target_line})\n"
            f"Lý do: {rep.get('reason')}\n"
            f"Chi tiết thêm: {rep.get('details') or '(Không có)'}\n"
            f"Thời gian: {rep.get('createdAt') or rep.get('created_at')}\n"
            f"--------------------------------------------------\n"
            f"{evidence_header}\n\n"
            f"{evidence_body}\n"
        )
        self._set_text(self.txt_report_detail, txt)

    def _refresh_users_table(self, select_user_id: Optional[str] = None) -> None:
        def _apply(rows, err):
            if err or self._shutting_down:
                return
            try:
                self._users_cache = rows or []
                kw = self.user_search_var.get().strip().lower()
                self.tree_users.delete(*self.tree_users.get_children())
                for u in self._users_cache:
                    uname = str(u.get("username") or "")
                    anon = str(u.get("anonymousName") or u.get("anonymous_name") or "")
                    if kw and kw not in uname.lower() and kw not in anon.lower() and kw not in str(u["id"]).lower():
                        continue
                    self.tree_users.insert(
                        "",
                        "end",
                        iid=u["id"],
                        values=(
                            u["id"],
                            uname or "(Khách)",
                            anon,
                            u.get("role", "user"),
                            u.get("status", "ACTIVE"),
                            "Có" if u.get("isGuest") else "Không",
                            str(u.get("createdAt") or "")[:19],
                        ),
                    )
                if select_user_id and self.tree_users.exists(select_user_id):
                    self.tree_users.selection_set(select_user_id)
                    self.tree_users.focus(select_user_id)
                    self.tree_users.see(select_user_id)
                self._update_stats_banner()
            except Exception:
                pass

        self._run_db(get_all_users_admin, _apply)

    def _populate_audit_tree(
        self,
        tree: ttk.Treeview,
        flt: str,
        all_label: str,
        subset_label: Optional[str],
        iid_prefix: str,
        user_first: bool,
    ) -> None:
        """Render filtered audit log entries into a Tab 4 Treeview."""
        try:
            tree.delete(*tree.get_children())
            for idx, ev in enumerate(self._audit_logs_cache):
                ev_type = str(ev.get("eventType") or "")
                if subset_label and flt == subset_label:
                    if ev_type not in _AI_P2P_AUDIT_SET:
                        continue
                elif flt != all_label and ev_type != flt:
                    continue
                ep = f"{ev.get('ipAddress') or '-'}:{ev.get('port') or ''}".rstrip(":")
                who = ev.get("anonymousName") or ev.get("userId") or "-"
                middle = (who, ep) if user_first else (ep, who)
                tree.insert(
                    "",
                    "end",
                    iid=f"{iid_prefix}_{idx}_{ev.get('id')}",
                    values=(str(ev.get("createdAt") or "")[:19], ev_type, *middle, ev.get("details") or ""),
                )
        except Exception:
            pass

    def _render_ai_audit_table(self) -> None:
        """Refresh the AI Moderation & P2P Audit sub-tab Treeview."""
        self._populate_audit_tree(
            self.tree_ai_audit,
            self.ai_audit_flt.get(),
            all_label="NONE",
            subset_label="Tất cả AI & P2P",
            iid_prefix="aiaud",
            user_first=True,
        )

    def _render_general_audit_table(self) -> None:
        """Refresh the general Audit Logs Treeview in Tab 4."""
        self._populate_audit_tree(
            self.tree_audit,
            self.audit_type_flt.get(),
            all_label="Tất cả",
            subset_label="AI & P2P Audit",
            iid_prefix="aud",
            user_first=False,
        )

    def _refresh_ai_and_audit_tabs(self) -> None:
        def _fetch_all():
            return (
                list_ai_sessions_admin(limit=100),
                get_recent_safety_logs(50),
                get_recent_server_events(120),
            )

        def _apply(res, err):
            if err or self._shutting_down or not res:
                return
            ai_sess, saf_logs, aud_logs = res
            try:
                self._ai_sessions_cache = ai_sess
                self.tree_ai_sessions.delete(*self.tree_ai_sessions.get_children())
                for s in self._ai_sessions_cache:
                    self.tree_ai_sessions.insert(
                        "",
                        "end",
                        iid=s["id"],
                        values=(
                            s["id"],
                            s.get("user_anonymous_name") or s.get("userId"),
                            s.get("botName") or s.get("botId"),
                            s.get("message_count", 0),
                            str(s.get("updatedAt") or "")[:19],
                        ),
                    )

                self.tree_safety.delete(*self.tree_safety.get_children())
                for idx, log in enumerate(saf_logs):
                    issues = ", ".join(log.get("flaggedIssues") or [])
                    self.tree_safety.insert(
                        "",
                        "end",
                        iid=f"saf_{idx}_{log.get('id')}",
                        values=(
                            str(log.get("createdAt") or "")[:19],
                            log.get("anonymousName") or log.get("userId"),
                            log.get("riskLevel"),
                            issues[:80],
                            str(log.get("advice") or "")[:90],
                        ),
                    )

                self._audit_logs_cache = aud_logs or []
                self._render_general_audit_table()
                self._render_ai_audit_table()
                self._render_dash_alerts_table()
                if self.active_nav == "dashboard":
                    self._redraw_moderation_donut()
            except Exception:
                pass

        self._run_db(_fetch_all, _apply)

    def _render_dash_alerts_table(self) -> None:
        if not hasattr(self, "tree_dash_alerts"):
            return
        try:
            self.tree_dash_alerts.delete(*self.tree_dash_alerts.get_children())
            alert_rows = [
                ev for ev in self._audit_logs_cache
                if str(ev.get("eventType") or "") in _ALERT_EVENT_TYPES
            ]
            for idx, ev in enumerate(alert_rows[:5]):
                ts = str(ev.get("createdAt") or "")[11:19]
                self.tree_dash_alerts.insert(
                    "",
                    "end",
                    iid=f"dal_{idx}_{ev.get('id')}",
                    values=(ts, ev.get("eventType"), str(ev.get("details") or "")[:90]),
                )
        except Exception:
            pass

    def _on_ai_session_select(self) -> None:
        sel = self.tree_ai_sessions.selection()
        if not sel:
            return
        msgs = get_ai_session_messages_admin(sel[0], limit=200)
        lines = []
        for m in msgs:
            who = "Client" if m.get("sender") == "user" else "AI Buddy"
            ts = str(m.get("createdAt") or "")[:19]
            lines.append(f"[{ts}] {who}: {m.get('message')}")
        self._set_text(self.txt_ai_detail, "\n\n".join(lines))

    def _append_packet_row(self, data: dict[str, Any]) -> None:
        try:
            children = self.tree_packets.get_children()
            if len(children) > 250:
                self.tree_packets.delete(children[0])
            ts = datetime.datetime.now().strftime("%H:%M:%S")
            self.tree_packets.insert(
                "",
                "end",
                values=(ts, data.get("dir"), data.get("endpoint"), data.get("connId"), data.get("label")),
            )
            last = self.tree_packets.get_children()[-1]
            self.tree_packets.see(last)
        except Exception:
            pass

    # ---- ADMIN CONTROL HANDLERS ----
    def _selected_conn(self) -> Optional[dict[str, Any]]:
        sel = self.tree_clients.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn Client", "Vui lòng chọn một Client trong danh sách đang online.", parent=self.root)
            return None
        conn = self.tcp_server.state.get_connection(sel[0])
        if not conn:
            self._refresh_clients_table()
            return None
        return conn.to_dict()

    def _inspect_selected_client(self) -> None:
        c = self._selected_conn()
        if not c:
            return
        if not c.get("userId"):
            messagebox.showinfo("Khách chưa đăng nhập", f"Socket {c['connId']} ({c['endpoint']}) đang ở màn hình đăng nhập.", parent=self.root)
            return
        live_room = self.tcp_server.state.get_room_snapshot(c["currentRoomId"], include_messages=True) if c.get("currentRoomId") else None
        self._open_user_inspector(c["userId"], conn_info=c, live_room=live_room)

    def _inspect_user_by_id(self, uid: str) -> None:
        cid = self.tcp_server.state.get_conn_id_by_user(uid)
        conn_obj = self.tcp_server.state.get_connection(cid) if cid else None
        live_room = (
            self.tcp_server.state.get_room_snapshot(conn_obj.current_room_id, include_messages=True)
            if conn_obj and conn_obj.current_room_id
            else None
        )
        self._open_user_inspector(uid, conn_info=conn_obj.to_dict() if conn_obj else None, live_room=live_room)

    def _inspect_selected_user_row(self) -> None:
        sel = self.tree_users.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn tài khoản", "Vui lòng chọn một tài khoản trong bảng.", parent=self.root)
            return
        self._inspect_user_by_id(sel[0])

    def _inspect_reported_user(self) -> None:
        rep = self._get_selected_report()
        if not rep:
            messagebox.showinfo("Chưa chọn báo cáo", "Vui lòng chọn một báo cáo vi phạm.", parent=self.root)
            return
        uid = self._get_report_target_user_id(rep)
        if not uid:
            messagebox.showwarning("Không xác định được tài khoản", "Báo cáo này không còn thông tin người bị tố cáo (bài viết hoặc user đã bị xóa).", parent=self.root)
            return
        self._inspect_user_by_id(uid)

    def _jump_to_reported_user_tab(self) -> None:
        rep = self._get_selected_report()
        if not rep:
            messagebox.showinfo("Chưa chọn báo cáo", "Vui lòng chọn một báo cáo vi phạm.", parent=self.root)
            return
        uid = self._get_report_target_user_id(rep)
        if not uid:
            messagebox.showwarning("Không xác định được tài khoản", "Báo cáo này không còn thông tin người bị tố cáo (bài viết hoặc user đã bị xóa).", parent=self.root)
            return
        self.user_search_var.set("")
        self._select_nav("users")
        if self.tree_users.exists(uid):
            self.tree_users.selection_set(uid)
            self.tree_users.focus(uid)
            self.tree_users.see(uid)
        self._refresh_users_table(select_user_id=uid)

    def _open_user_inspector(self, user_id: str, conn_info: Optional[dict[str, Any]], live_room: Optional[dict[str, Any]]) -> None:
        def _fetch_snapshot():
            snap = get_user_full_snapshot(user_id, live_room=live_room)
            if not snap:
                return None
            av_url = snap["user"].get("avatarUrl") or "/images/avatars/avatar_whale.svg"
            av_pil = load_pil_image(av_url, (64, 64), circle=True)
            return snap, av_pil

        def _render_inspector(res, err):
            if err or not res:
                messagebox.showerror("Không tìm thấy", str(err or "Không thể tải dữ liệu của người dùng này."), parent=self.root)
                return
            snap, av_pil = res
            win = tk.Toplevel(self.root)
            u = snap["user"]
            win.title(f"Full Client Inspector — {u.get('anonymousName')} ({u.get('username') or 'Khách'})")
            win.configure(bg=COLORS["bg_app"])
            center_window(win, 880, 620)

            nb = ttk.Notebook(win)
            nb.pack(fill="both", expand=True, padx=10, pady=10)

            # Tab 1: Profile & Live Connection
            t_prof = tk.Frame(nb, bg=COLORS["bg_card"], padx=14, pady=14)
            nb.add(t_prof, text="Hồ sơ & Trạng thái Live")
            av_photo = pil_to_photo_image(av_pil, master=win, cache_key=(u.get("avatarUrl"), (64, 64), True), photo_cache=self._photo_cache)
            if av_photo:
                self._inspector_photos.append(av_photo)
                tk.Label(t_prof, image=av_photo, bg=COLORS["bg_card"]).pack(anchor="w", pady=(0, 8))
            info_txt = tk.Text(t_prof, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
            info_txt.pack(fill="both", expand=True)
            lines = [
                f"User ID: {u.get('id')}",
                f"Username: {u.get('username') or '(Khách ẩn danh)'}",
                f"Bút danh: {u.get('anonymousName')}",
                f"Trạng thái tài khoản: {u.get('status')}  |  Vai trò: {u.get('role')}",
                f"Email khôi phục: {u.get('recoveryEmail') or '(Không có)'}",
                f"Bio: {u.get('bio') or '(Trống)'}",
                f"Tổng bài viết: {len(snap['posts'])}  |  Bình luận: {len(snap['comments'])}  |  Phiên AI: {len(snap['aiSessions'])}",
                "",
                "--- KẾT NỐI TCP TRỰC TIẾP ---",
                f"Đang online: {'Có' if conn_info else 'Không'}",
            ]
            if conn_info:
                lines.append(f"Endpoint: {conn_info['endpoint']}  |  Máy: {conn_info.get('machineName') or '-'}")
                lines.append(f"Màn hình hiện tại: {conn_info.get('activeScreen')}")
                lines.append(
                    f"P2P Port: {conn_info.get('p2pPort') or '-'}  |  P2P Local IP: {conn_info.get('p2pLocalIp') or '-'}  |  Kênh P2P: {conn_info.get('p2pMode') or 'IDLE'}"
                )
            if live_room:
                lines.append(f"\n--- PHÒNG CHAT 1-1 ĐANG MỞ ({live_room.get('transportMode', 'RELAY')}) ---")
                lines.append(f"Phòng: {live_room['roomId']} ({live_room['pairLabel']}) - Risk: {live_room['highestRisk']}")
                if live_room.get("transportMode") == "DIRECT":
                    lines.append("  (Phòng P2P Direct — 0-byte Server Retention, tin nhắn đi thẳng giữa hai máy)")
                else:
                    for m in live_room.get("messages", [])[-15:]:
                        lines.append(f"  {m['sender']}: {m['text']}")
            info_txt.insert("1.0", "\n".join(lines))
            info_txt.configure(state="disabled")

            # Tab 2: All Posts (Public + Private + Rejected)
            t_posts = tk.Frame(nb, bg=COLORS["bg_card"], padx=10, pady=10)
            nb.add(t_posts, text=f"Bài viết ({len(snap['posts'])})")
            txt_p = tk.Text(t_posts, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
            txt_p.pack(fill="both", expand=True)
            post_blocks = []
            for p in snap["posts"]:
                vis = "🔒 RIÊNG TƯ" if (p.get("isPrivate") or p.get("is_private")) else "🌐 CÔNG KHAI"
                post_blocks.append(f"[{p.get('status')}] [{vis}] [{p.get('moodTag')}] ({str(p.get('createdAt'))[:19]})\n{p.get('content')}")
            txt_p.insert("1.0", "\n\n---\n\n".join(post_blocks) or "(Chưa có bài viết nào)")
            txt_p.configure(state="disabled")

            # Tab 3: Saved AI Chats
            t_ai = tk.Frame(nb, bg=COLORS["bg_card"], padx=10, pady=10)
            nb.add(t_ai, text=f"Chat AI đã lưu ({len(snap['aiSessions'])})")
            txt_a = tk.Text(t_ai, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
            txt_a.pack(fill="both", expand=True)
            ai_blocks = []
            for s in snap["aiSessions"]:
                ai_blocks.append(f"=== {s.get('botName')} ({s.get('id')}) ===")
                for m in s.get("messages", []):
                    who = "Client" if m.get("sender") == "user" else "AI"
                    ai_blocks.append(f"  {who}: {m.get('message')}")
            txt_a.insert("1.0", "\n".join(ai_blocks) or "(Chưa có lịch sử chat AI)")
            txt_a.configure(state="disabled")

            # Tab 4: Mood, Challenge, Safety & Notifications
            t_other = tk.Frame(nb, bg=COLORS["bg_card"], padx=10, pady=10)
            nb.add(t_other, text="Mood, Safety & Thông báo")
            txt_o = tk.Text(t_other, wrap="word", bg=COLORS["bg_subtle"], relief="flat", padx=10, pady=8)
            txt_o.pack(fill="both", expand=True)
            other_lines = ["=== NHẬT KÝ CẢM XÚC ==="]
            for ml in snap["moodLogs"]:
                other_lines.append(f"  {str(ml.get('createdAt'))[:10]}: {ml.get('mood')} ({ml.get('intensity')}/5) - {ml.get('note')}")
            other_lines.append(f"\n=== THỬ THÁCH 7 NGÀY ===\n  Đã hoàn thành: {snap['challenge'].get('completedCount', 0)}/7 ngày")
            other_lines.append("\n=== SAFETY SHIELD LOGS ===")
            for sl in snap["safetyLogs"]:
                other_lines.append(f"  [{sl.get('riskLevel')}] {str(sl.get('createdAt'))[:19]}: {sl.get('flaggedIssues')} -> {sl.get('advice')}")
            other_lines.append("\n=== THÔNG BÁO ===")
            for nf in snap["notifications"][:20]:
                other_lines.append(f"  {nf.get('title')}: {nf.get('message')}")
            txt_o.insert("1.0", "\n".join(other_lines))
            txt_o.configure(state="disabled")

        self._run_db(_fetch_snapshot, _render_inspector)

    def _notice_selected_client(self) -> None:
        c = self._selected_conn()
        if not c:
            return
        msg = simpledialog.askstring("Nhắn / Cảnh báo Client", f"Nhập nội dung gửi tới {c['anonymousName']} ({c['endpoint']}):", parent=self.root)
        if msg and msg.strip():
            self._run_async(self.tcp_server.send_admin_notice(c["connId"], "Thông báo từ Server Admin", msg.strip(), severity="warning"))

    def _broadcast_notice(self) -> None:
        msg = simpledialog.askstring("Broadcast toàn Server", "Nhập thông báo gửi tới TẤT CẢ Client đang kết nối:", parent=self.root)
        if msg and msg.strip():
            self._run_async(self.tcp_server.send_admin_notice(None, "Thông báo toàn hệ thống", msg.strip(), severity="info"))

    def _kick_selected_client(self) -> None:
        c = self._selected_conn()
        if not c:
            return
        reason = simpledialog.askstring("Kick Client TCP", f"Lý do ngắt kết nối {c['endpoint']}:", initialvalue="Bạn đã bị ngắt kết nối bởi Quản trị viên.", parent=self.root)
        if reason:
            self._run_async(self.tcp_server.kick_connection(c["connId"], reason.strip(), locked=False))

    def _suspend_selected_client(self) -> None:
        c = self._selected_conn()
        if not c or not c.get("userId"):
            return
        if messagebox.askyesno("Xác nhận khóa tài khoản", f"Khóa tài khoản {c['anonymousName']} và ngắt TCP ngay?", parent=self.root):
            self._run_async(self.tcp_server.suspend_user_and_kick(c["userId"], "Tài khoản đã bị Quản trị viên tạm khóa."))

    def _intervene_selected_room(self) -> None:
        if not self._selected_room_id:
            messagebox.showinfo("Chưa chọn phòng", "Hãy chọn một phòng chat Relay đang mở.", parent=self.root)
            return
        snap = self.tcp_server.state.get_room_snapshot(self._selected_room_id, include_messages=False)
        if not snap or snap.get("transportMode") != "RELAY":
            messagebox.showinfo("Không áp dụng", "Chỉ hỗ trợ can thiệp trực tiếp trên phòng Relay RAM.", parent=self.root)
            return
        text = self.ent_intervene.get().strip()
        if not text:
            return
        self.ent_intervene.delete(0, "end")
        self._run_async(self.tcp_server.intervene_room(self._selected_room_id, text))

    def _close_selected_room(self) -> None:
        if not self._selected_room_id:
            return
        snap = self.tcp_server.state.get_room_snapshot(self._selected_room_id, include_messages=False)
        if not snap:
            return
        if snap.get("transportMode") == "DIRECT":
            if messagebox.askyesno(
                "Đóng tín hiệu Tracker",
                f"Xóa metadata phòng Direct {self._selected_room_id} khỏi Server RAM?\n(Hai client vẫn tiếp tục chat P2P trực tiếp với nhau.)",
                parent=self.root,
            ):
                self._run_async(self.tcp_server.close_tracker_metadata_admin(self._selected_room_id))
            return
        if messagebox.askyesno("Đóng phòng Relay", f"Đóng phòng {self._selected_room_id} và xóa lịch sử RAM ngay?", parent=self.root):
            self._run_async(self.tcp_server.close_room_admin(self._selected_room_id))

    def _moderate_selected_post(self, status: str) -> None:
        sel = self.tree_posts.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn bài", "Vui lòng chọn bài viết trong bảng.", parent=self.root)
            return
        post_id = sel[0]
        reason = None
        if status == "REJECTED":
            reason = simpledialog.askstring("Từ chối bài viết", "Nhập lý do từ chối / ẩn bài:", initialvalue="Nội dung chưa phù hợp quy định cộng đồng.", parent=self.root)
            if reason is None:
                return
        self._run_async(self.tcp_server.moderate_post_and_notify(post_id, status, reason=reason))

    def _delete_selected_post(self) -> None:
        sel = self.tree_posts.selection()
        if not sel:
            return
        if messagebox.askyesno("Xóa bài viết", "Xóa vĩnh viễn bài viết này khỏi hệ thống?", parent=self.root):
            self._run_async(self.tcp_server.delete_post_and_notify(sel[0]))

    def _delete_selected_comment(self) -> None:
        sel = self.tree_post_comments.selection()
        if not sel:
            return
        if messagebox.askyesno("Xóa bình luận", "Xóa bình luận này?", parent=self.root):
            self._run_async(
                self.tcp_server.delete_comment_and_notify(sel[0]),
                on_done=lambda _r, _e: self._on_post_select(),
            )

    def _resolve_selected_report(self, status: str, delete_post: bool = False, suspend_author: bool = False) -> None:
        sel = self.tree_reports.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn báo cáo", "Vui lòng chọn một báo cáo vi phạm.", parent=self.root)
            return
        rep = next((r for r in self._reports_cache if r["id"] == sel[0]), None)
        is_p2p = _is_p2p_report(rep)
        has_post = _report_has_post(rep)
        if delete_post and (is_p2p or not has_post):
            msg = (
                "Báo cáo chat P2P không có bài viết để xóa."
                if is_p2p
                else "Bài viết liên quan đến báo cáo này đã bị xóa trước đó."
            )
            messagebox.showinfo("Không áp dụng", msg, parent=self.root)
            return
        effective_delete_post = bool(delete_post and not is_p2p and has_post)
        if (effective_delete_post or suspend_author) and not messagebox.askyesno(
            "Xác nhận xử lý",
            "Thực hiện hành động xử phạt trên báo cáo này?",
            parent=self.root,
        ):
            return
        self._run_async(
            self.tcp_server.resolve_report_and_notify(
                sel[0],
                status,
                delete_post=effective_delete_post,
                suspend_author=suspend_author,
            )
        )

    def _toggle_selected_user_status(self, new_status: str) -> None:
        sel = self.tree_users.selection()
        if not sel:
            return
        uid = sel[0]
        if new_status == "SUSPENDED":
            self._run_async(self.tcp_server.suspend_user_and_kick(uid, "Tài khoản bị khóa bởi Quản trị viên."))
        else:
            self._run_async(self.tcp_server.activate_user(uid))

    @staticmethod
    def _set_text(widget: tk.Text, value: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")


def main() -> None:
    enable_dpi_awareness()
    root = tk.Tk()
    center_window(root, 1340, 820)
    app = HeliServerApp(root, auto_start=True)

    def _on_close():
        app.shutdown()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
