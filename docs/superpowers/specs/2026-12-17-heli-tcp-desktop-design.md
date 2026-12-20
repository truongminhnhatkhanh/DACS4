# HELI Desktop Client–Server (TCP) — Design Specification

**Date:** 2026-12-17  
**Project:** HELI — Anonymous Mental Wellness & Safety Platform (`D:\DACS4`)  
**Status:** Draft — Pending Builder Check & User Approval  

---

## 1. Intent & Why

The project (`DACS4`) must move away from a browser-based `localhost:5000` web interface and WebRTC P2P Zero-Storage architecture to satisfy course/capstone requirements:

1. **Pure Desktop UI (No Web / No Localhost Browser):** Both the Server operator and Clients run native Python Desktop applications instead of FastAPI/Jinja2 HTML pages opened in a browser.
2. **2-Machine IP Connectivity over TCP:** Client machines connect to the Server machine by `IP:Port` (LAN Wi-Fi/Ethernet, VPN such as Radmin/ZeroTier, or `127.0.0.1` when testing locally on one machine) using **pure TCP sockets** as the transport protocol.
3. **Full Server Visibility & Client Management (Level 1 — Application Scope):**
   - **Anonymous 1-to-1 Chat (`chat.*`) is RAM-Only (Not Saved to Disk/DB):** All 1-to-1 chat messages flow through the **TCP Server** in volatile RAM so the Server Desktop can monitor active rooms live, run Safety Shield, intervene, or close rooms — **but 1-to-1 chat messages are NEVER saved to MySQL or `store.json` (`0 bytes` stored on disk)** and wipe cleanly when the room closes (`chat ẩn danh thì k lưu lại`).
   - **AI Buddy Chat (`ai.*`) IS Persisted:** Client conversations with AI Buddy (`aiChatSessions`, `aiChatMessages`) are saved in the database so clients retain their AI history and Server Desktop can inspect them.
   - **Full Server Management:** Server Desktop accesses every connected client (IP:Port, account identity, active screen, live active 1-to-1 room), manages **all violation reports (`postReports`)**, manages **all posts (`posts` — public, private, pending, approved, rejected) & comments**, views AI chats, mood logs, Safety Shield logs, and can kick, suspend/activate accounts, send direct warnings, or broadcast notices over TCP.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Single-port pure TCP protocol (`HELI-TCP/1.0`)**: One `asyncio` TCP server port (default `9000`) handles all requests, responses, media transfers, real-time 1-to-1 chat routing, matchmaking, notifications, telemetry, and server admin commands.
- **Two standalone Desktop apps**:
  - `desktop/server_app.py`: **HELI Server Manager** — starts/stops the TCP server on LAN IP, displays live connected clients, live 1-to-1 chat monitor & intervention, full per-client data inspector, content/report moderation, AI/Safety/Mood logs, and a live TCP packet inspector for network defense demos.
  - `desktop/client_app.py`: **HELI Desktop Client** — connects to Server `IP:Port`, supports full auth (login, register, anonymous guest, O(1) HMAC-SHA256 recovery code) and all HELI user features (Feed + private diary + image upload/presets, Chat 1-to-1 + Seeker list + Random queue + AI Buddy + Safety Shield, Mood Tracker + 7-Day Challenge, Relax breathing exercises, Saved & My Posts, Notifications & Profile).
- **Reuse existing domain core**: Keep `server/config/env.py`, `server/config/db.py` (MySQL 8.0 + `store.json` local fallback), `server/models/*`, and `server/services/*` (Google Gemini + Heuristic moderation & Safety Shield).
- **Zero fragile setup on second demo machine**: Built on Python 3.13 standard library `tkinter`/`ttk`, `asyncio`, `socket`, `struct`, `json`, plus `Pillow` (`PIL`, already installed) and existing `requirements.txt` dependencies.

### Non-Goals
- **No OS/machine-level remote access (Level 2 excluded):** The server does **not** browse client local drives, capture client desktop screenshots, read OS CPU/RAM/processes, or execute OS shell commands on the client machine. Visibility is strictly scoped to all HELI application data and TCP session telemetry.
- **No browser/localhost UI in Desktop mode:** FastAPI/Jinja2 HTML templates and WebRTC (`HeliPeerChat`) are not used by the Desktop apps. (Existing `server/routes/` and `server/templates/` may remain untouched in the repo so legacy references don't break, unless explicitly cleaned up later.)

### Anti-Goals
- **No persistent storage of anonymous 1-to-1 chats:** Unlike AI chats (which are persisted), anonymous 1-to-1 messages must never be written to MySQL or `store.json`; they live strictly in TCP Server RAM during an active room and are discarded when the room closes.
- **No heavy GUI toolkits or native C/Cairo DLL dependencies:** Do not introduce `PySide6`, `PyQt6`, `aiortc`, or `cairosvg` that risk failing installation on a demo laptop.

---

## 3. Constraints & Decisions

### Considered Approaches
1. **Approach 1 (Selected): Pure Single-Port TCP Socket (`HELI-TCP/1.0`) + Two Desktop Apps (`tkinter` + `Pillow`)**
   - *How it works:* Replace HTTP/Socket.IO/WebRTC with a length-prefixed JSON-over-TCP framing protocol on port `9000`. Reuse `server/config/`, `server/models/`, and `server/services/` directly inside TCP action handlers.
   - *Trade-offs:* Requires translating HTTP route logic into TCP action handlers and transferring images over TCP (base64 chunks + client cache), plus pre-rendering the 38 preset `.svg` assets to `.png` for `tkinter`/`Pillow`. In exchange, only **1 TCP port** needs to cross Windows Firewall between 2 machines, packet inspection in Wireshark/Server Inspector is crystal clear for the networking course, and there is zero HTTP/web runtime.
2. **Approach 2 (Rejected): Hybrid HTTP LAN (`FastAPI:5000`) + TCP Socket (`9000`)**
   - *Trade-offs:* Keeps `server/routes/*.py` as REST endpoints over LAN HTTP while adding a TCP socket for chat/admin. Rejected because running two ports complicates firewall demo setup across 2 machines and retains an HTTP web server core.
3. **Approach 3 (Rejected): Desktop Webview wrapping `localhost:5000`**
   - *Rejected:* Directly violates the requirements ("no localhost web interface", "redo over TCP", "server accesses everything").

### Builder-Facing Technology Calls (Made Here)
- **Desktop GUI Toolkit:** `tkinter` + `ttk` + `Pillow` (built-in / already installed in Python 3.13.14; custom clean emerald/slate theme matching HELI's visual identity without requiring `customtkinter`).
- **Default TCP Port:** `9000` (configurable in Server UI and `HELI_TCP_PORT` env var).
- **Preset SVG Assets Strategy:** Because `tkinter`/`Pillow` cannot natively rasterize complex SVG gradients/paths (`rain_night.svg`, `avatar_fox.svg`) without `cairosvg` (not installed), build-time pre-generated PNG copies of the 18 preset avatars and 20 preset post illustrations will be stored in `server/static/images/desktop_png/avatars/` and `server/static/images/desktop_png/posts/` (e.g., `avatar_fox.png` mapped cleanly from `/images/avatars/avatar_fox.svg`). Uploaded user images (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`) are rendered directly by `Pillow` and fetched across machines via TCP `media.fetch`.

---

## 4. Network Protocol Specification (`HELI-TCP/1.0`)

### 4.1 Transport & Framing
- **Socket:** IPv4 TCP (`AF_INET`, `SOCK_STREAM`), `TCP_NODELAY = 1` enabled on both server-accepted sockets and client sockets so chat messages flush immediately.
- **Wire Frame Format:**
  ```text
  +------------------------+--------------------------------------+
  | 4 bytes (uint32 BE)    | N bytes (UTF-8 JSON payload)         |
  | struct.pack("!I", N)   | {"type": ..., ...}                   |
  +------------------------+--------------------------------------+
  ```
- **Frame Size Limit:** `MAX_FRAME_BYTES = 16 * 1024 * 1024` (16 MB) to accommodate base64-encoded image uploads up to 10 MB while rejecting malformed/corrupt headers immediately.
- **Fragmentation / Coalescing Safety:** Server uses `asyncio.StreamReader.readexactly(4)` then `readexactly(length)`. Client uses a dedicated `recv_exact(sock, n)` loop on a background reader thread, with a `threading.Lock` guarding all `sock.sendall(...)` writes so concurrent heartbeat + request + chat writes never interleave frames.

### 4.2 Envelope Types
1. **Request (Client → Server):**
   ```json
   {
     "type": "req",
     "id": "uuid-v4-string",
     "action": "posts.create",
     "token": "jwt-or-null",
     "payload": {}
   }
   ```
2. **Response (Server → Client):**
   ```json
   {
     "type": "res",
     "id": "matching-uuid-v4-string",
     "ok": true,
     "status": 200,
     "data": {},
     "error": null
   }
   ```
3. **Push Event (Server → Client):**
   ```json
   {
     "type": "event",
     "event": "chat.message_received",
     "data": {}
   }
   ```

- **Connection Lifecycle & Session Uniqueness (Builder Call):**
  - On TCP connect, Server assigns `conn_id` (`conn_<8hex>`), records `(peer_ip, peer_port)` from `writer.get_extra_info("peername")`, logs a `CONNECT` event, and awaits `system.hello` or auth requests.
  - Client sends `system.hello` (`client_version`, `machine_name`, optional saved `token` for session resume) immediately after connecting. If a valid `token` is provided and the user is `ACTIVE`, Server restores the authenticated session onto `conn_id` (and rejects with `403` if `SUSPENDED` / `DELETED`).
  - **Single active connection per `user_id`:** When a `user_id` authenticates (via `auth.login`, `auth.register`, `auth.recover`, or `system.hello(token)`), any prior live `conn_id` held by that same `user_id` is cleanly superseded (`server.force_disconnect` with `reason="Tài khoản đã đăng nhập từ phiên kết nối mới"`, `locked=false`), preventing ghost sockets and duplicate event routing.
  - **Immediate room teardown on disconnect:** Unexpected TCP drops or heartbeat timeouts (`>45s` silent) immediately clean up active seekers, waiting queue entries, and any `ACTIVE` 1-to-1 room (`closedBy="disconnect"`, emitting `chat.peer_disconnected` to the partner) so disconnect behavior is deterministic during 2-machine demos.
  - **Heartbeat:** Client sends `system.ping` every `15s` when idle; Server responds `{"pong": true, "serverTime": ...}` and updates `last_seen`. Server checks idle connections every `15s`.
  - **Rate Limiting:** Reuse rate-limit rules per `conn_id` / `user_id` (auth actions max 20/min, post/comment actions max 15/min, AI actions max 30/min) returning `status: 429`.

### 4.4 Action Catalogue
| Namespace | Actions | Notes |
|---|---|---|
| `system` | `system.hello`, `system.ping` | Handshake (`machine_name`, optional `token` resume), heartbeat |
| `auth` | `auth.register`, `auth.login`, `auth.anonymous_session`, `auth.recover`, `auth.logout`, `auth.me` | Returns JWT `token`, user object, and `recoveryCode` on register/guest. `auth.recover` supports `recoveryCode` (O(1) login + optional `newPassword` reset) or `email + existing password` matching `authRoutes.py` |
| `user` | `user.profile.get`, `user.profile.update`, `user.password.change`, `user.recovery.regenerate`, `user.account.delete`, `user.avatar.presets`, `user.avatar.upload` | `upload` accepts `{filename, data_b64}` (max 5 MB decoded) |
| `media` | `media.fetch` | `{path}` -> returns `{path, mime, data_b64}` from `server/static/images/` (path-traversal guarded) |
| `posts` | `posts.list`, `posts.mine`, `posts.saved`, `posts.get`, `posts.create`, `posts.update`, `posts.delete`, `posts.like`, `posts.save`, `posts.report`, `posts.comments.create`, `posts.comments.delete`, `posts.presets`, `posts.upload_image` | `posts.create` runs `inspect_and_comfort`, generates AI comfort comment & notifications; `upload_image` max 10 MB |
| `chat` | `chat.seekers.list`, `chat.seeker.register`, `chat.seeker.unregister`, `chat.queue.join`, `chat.queue.leave`, `chat.request.send`, `chat.request.respond`, `chat.message.send`, `chat.room.history`, `chat.room.leave`, `chat.typing` | **All 1-to-1 chat messages pass through TCP Server in RAM only** (never persisted to disk/DB), run `heuristic_risk_analysis`, relay to peer, and mirror live to Server Desktop while the room is `ACTIVE`. `chat.room.history` returns the in-memory transcript of the caller's currently `ACTIVE` room only and disappears on close |
| `ai` | `ai.greet`, `ai.history`, `ai.chat`, `ai.safety_shield` | Uses `BOT_PERSONAS`, Gemini + fallback, persists `aiChatSessions`/`aiChatMessages` & `safetyShieldLogs` |
| `mood` | `mood.today`, `mood.checkin`, `mood.history`, `mood.stats`, `mood.challenge.list`, `mood.challenge.toggle` | Reuses `moodModel` + `challengeModel` |
| `notifications` | `notifications.list`, `notifications.read`, `notifications.read_all` | Plus server-pushed `notification.new` on replies/likes/AI/admin notices |
| `telemetry` | `telemetry.screen` | `{screen: "feed"|"chat"|"mood"|"relax"|"saved"|"profile"}` updates Server live view |

### 4.5 Server Push Events (`type: "event"`)
- `chat.incoming_request`, `chat.request_pending`, `chat.request_rejected`, `chat.request_declined`, `chat.match_found`, `chat.message_received`, `chat.peer_disconnected`, `chat.room_closed_by_server`, `chat.typing`
- `seekers.updated`, `feed.new_post`, `notification.new`
- `server.notice` (`{title, message, severity: "info"|"warning"|"danger", fromAdmin: true}`) — pops up alert on target client(s).
- `server.force_disconnect` (`{reason, locked: bool}`) — client immediately closes socket, clears token if `locked=true`, returns to Connection/Login screen, and displays `reason`.

---

## 5. Ephemeral RAM Chat & Persistent Storage (`server/models/` + `server/config/db.py`)

To satisfy both *"chat ẩn danh thì k lưu lại"* and *"client chat với AI được lưu lại, server quản lý báo cáo vi phạm, và server quản lý các bài đăng"*:

### 5.1 Volatile RAM State for Anonymous 1-to-1 Chat (`server/tcp/server_state.py`)
- Active 1-to-1 chat rooms (`active_rooms`) and their live messages (`room_messages_ram[room_id]`) exist **strictly in TCP Server RAM** while the room is open (`ACTIVE`).
- When a message arrives via `chat.message.send`:
  - Server runs `heuristic_risk_analysis` on the message in RAM (flagging `WARNING` / `DANGER`; if `DANGER` or `WARNING`, logs an anonymized Safety Shield alert event to `safetyShieldLogs` without archiving the full chat transcript).
  - Appends message to `room_messages_ram[room_id]` (capped ring buffer e.g. last 200 messages of the live session) so Server Desktop's Live Chat Monitor displays the ongoing conversation and both peers can sync via `chat.room.history` while active.
  - Emits `chat.message_received` to the partner AND triggers UI callback to Server Desktop Live Chat Monitor.
- The moment the room ends (`chat.room.leave`, client TCP disconnect, kick, or admin close), `room_messages_ram.pop(room_id, None)` and `active_rooms.pop(room_id, None)` **immediately purge all 1-to-1 chat messages from RAM**. Zero 1-to-1 messages are ever written to MySQL or `store.json`.

### 5.2 Persistent Database Tables / Collections (`server/config/db.py` & `server/models/`)
- **Persisted (reusing existing MySQL tables & `store.json`):**
  - `users`, `posts`, `comments`, `postLikes`, `savedPosts`, `postReports`, `aiChatSessions`, `aiChatMessages`, `moodLogs`, `challengeLogs`, `safetyShieldLogs`, `notifications`.
- **Optional Lightweight Audit Table (`serverAuditLogs` / `server_audit_logs`):**
  - Records TCP server events (`CONNECT`, `DISCONNECT`, `LOGIN`, `KICK`, `SUSPEND`, `ACTIVATE`, `NOTICE`, `REPORT_RESOLVED`, `POST_MODERATED`, `SAFETY_ALERT`) with `connId`, `ipAddress`, `port`, `userId`, `anonymousName`, `details`, `createdAt` — never storing anonymous 1-to-1 message contents.
- **New Server Admin Aggregation Helpers (`server/models/adminInspectorModel.py`):**
  - `get_user_full_snapshot(user_id)` — aggregates persisted user profile, **all** posts (including `is_private = True`, `PENDING`, `APPROVED`, `REJECTED`), comments, AI chat sessions & messages, mood logs, 7-day challenge progress, Safety Shield logs, notifications, plus any *currently live* RAM 1-to-1 room status from `server_state` (without persisting chat text).
  - `approve_or_reject_post_admin(post_id, status, reason)` — allows Server Desktop to approve, reject, or delete any post (`APPROVED`/`PENDING`/`REJECTED`).
  - `list_reports_enriched(status=None)` & `resolve_report_admin(report_id, status, resolved_by, delete_post=False, suspend_author=False)` — full violation report management workflow on Server Desktop.

### 5.3 Concurrency Safety
- `HeliTcpServer` runs in an `asyncio` event loop on a dedicated background thread inside `HeliServerApp`.
- Because `PyMySQL` and `store.json` (`_store_lock` RLock) are synchronous blocking calls, all DB model calls inside async TCP handlers run via `await asyncio.to_thread(...)` so one slow query or Gemini API call never stalls heartbeats or other clients' TCP frames.
- `HeliServerApp` (`tkinter` main thread) communicates with the `asyncio` TCP server loop via:
  - `loop.call_soon_threadsafe(...)` / `asyncio.run_coroutine_threadsafe(..., loop)` for Admin actions (Kick, Lock, Send Notice, Broadcast, Intervene Chat, Stop Server).
  - A thread-safe `queue.Queue` drained every `100ms` by `root.after(100, ...)` for live UI updates (client connect/disconnect, live message stream, packet log, safety alert badge).

---

## 6. Desktop Application Specifications

### 6.1 HELI Server Manager Desktop (`desktop/server_app.py`)
- **Top Control Bar:**
  - Displays auto-detected LAN IPv4 addresses (so the operator knows immediately which IP to type on Machine 2, e.g. `192.168.1.15`) + Bind Host (`0.0.0.0`) + Port (`9000`) + Start/Stop Server button + Status badge (`RUNNING` / `STOPPED`) + Live counters (`Clients Online`, `Phòng Chat Active`, `Cảnh báo Safety`, `Gói TCP`).
- **Tab 1 — Clients Online & Điều khiển (Live Connections):**
  - Treeview listing every live TCP connection: `Conn ID`, `IP:Port`, `Trạng thái Auth`, `Username`, `Bút danh`, `Màn hình hiện tại`, `Phòng Chat`, `Kết nối lúc`, `Ping cuối`.
  - Action panel for selected client (plus Broadcast button):
    - **Xem toàn bộ dữ liệu Client (Full Inspector):** Opens dedicated inspector window with tabs: *Hồ sơ*, *Bài viết (kể cả Riêng tư)*, *Chat 1-1*, *Chat AI*, *Mood & Challenge*, *Safety Shield & Thông báo*.
    - **Nhắn / Cảnh báo trực tiếp:** Sends `server.notice` modal/toast directly to that client's Desktop.
    - **Ngắt kết nối (Kick TCP):** Sends `server.force_disconnect` and closes socket immediately.
    - **Khóa / Mở khóa tài khoản:** Updates DB status (`SUSPENDED`/`ACTIVE`) + kicks live sockets immediately.
    - **Broadcast toàn Server:** Sends `server.notice` to every online TCP client.
- **Tab 2 — Giám sát Chat 1-1 Trực tiếp (RAM-Only Live Chat Monitor):**
  - Left pane: List of currently `ACTIVE` 1-to-1 rooms in TCP Server RAM (`Room ID`, `User A ↔ User B`, `Topic`, `Safety Alert Badge`). Once a room closes, its messages are purged from RAM and removed from the monitor (`chat ẩn danh thì k lưu lại`).
  - Right pane: Live scrolling transcript of the active session with sender, timestamp, and highlighted `WARNING`/`DANGER` flags.
  - Bottom controls: Admin can type a message and click **Can thiệp phòng chat** (delivered in real time to both clients as `[Quản trị viên Hệ thống]`) or **Đóng phòng chat**.
- **Tab 3 — Quản lý Bài đăng & Báo cáo Vi phạm (Posts, Comments, Reports & Users):**
  - **Quản lý Bài đăng (`Posts Manager`):** Full search/filter by status (`ALL`, `APPROVED`, `PENDING`, `REJECTED`) and visibility (`Công khai` / `🔒 Riêng tư`), inspect full post text + attached image + comments, **Duyệt (`APPROVED`)**, **Từ chối (`REJECTED` kèm lý do)**, **Xóa bài viết**, or **Xóa bình luận** (pushing real-time notification to author if online).
  - **Quản lý Báo cáo Vi phạm (`Violation Reports Manager`):** Filter by `PENDING` / `REVIEWING` / `RESOLVED` / `REJECTED`; inspect reported post content, reporter, reason, and details; 1-click actions to **Đánh dấu Đang xử lý / Đã xử lý / Từ chối báo cáo**, **Xóa bài vi phạm**, or **Khóa tài khoản người đăng** (immediately kicking active TCP sockets).
  - **Quản lý Tài khoản (`Users`):** Search/filter all online & offline users, open Full Inspector (profile, all posts, AI chats, moods, safety logs), Suspend/Activate account.
- **Tab 4 — AI Chats, Mood, Safety Shield & TCP Packet Log:**
  - Sub-tabs to inspect any user's AI conversations, global mood statistics & Safety Shield logs, and a **Live TCP Packet Inspector** (`[HH:MM:SS] IN/OUT | 192.168.x.x:port | action/event | bytes`) + `serverAuditLogs` history.

### 6.2 HELI Client Desktop (`desktop/client_app.py`)
- **Connection & Auth Gate:**
  - Step 1 / Header: Server `IP` (remembers last IP, defaults `127.0.0.1`), `Port` (`9000`), **Kiểm tra kết nối (Ping)** & **Kết nối**. Shows live TCP latency & connection indicator (`Đã kết nối <IP>:<Port>` / `Mất kết nối — Đang thử kết nối lại`).
  - Auth Tabs: **Đăng nhập**, **Đăng ký** (displays one-time `Recovery Code` copy dialog), **Vào nhanh ẩn danh (Khách)** (displays `Recovery Code`), **Khôi phục tài khoản** (Recovery Code O(1) — optionally setting a new password — or linked email + existing password, matching `server/routes/authRoutes.py`).
- **Closed 1-to-1 Chat History Visibility (Builder Call):** Anonymous 1-to-1 chats are strictly RAM-only on both Client Desktop and Server RAM (`chat ẩn danh thì k lưu lại`); closing a room immediately clears the chat pane and purges the server RAM buffer. Conversely, **AI Buddy chats (`ai.*`) ARE saved in the database** and automatically reloaded when reopening Client Desktop or inspected from Server Desktop.
- **Main Workspace (Sidebar + Content Area):**
  - **1. Bảng tin (Feed):** Mood filter chips, keyword search, pagination, **Đăng tâm sự mới** dialog (content, mood tag, toggle `Công khai / 🔒 Chỉ mình tôi`, pick from 20 preset illustrations or browse local PNG/JPG image uploaded over TCP), AI moderation feedback & instant Heli AI Buddy comfort comment, Like ❤️, Save 🔖, Report 🚩, nested Comments 💬, Edit/Delete own posts.
  - **2. Chat & Kết nối (Chat TCP + AI + Safety):**
    - Left panel: Toggle **"Sẵn sàng lắng nghe"** (mood tag + note), **Ghép đôi ngẫu nhiên**, **Danh sách người đang lắng nghe** (online real clients via TCP + 3 AI Buddies: `Trợ lý AI Heli`, `Họa Mi Trắng (AI)`, `Cá Voi 52Hz (AI)`), button to send chat request & incoming request popup (`Chấp nhận` / `Từ chối`).
    - Right panel: Active chat stream (typing indicator, timestamps, image/avatar display, Safety Shield banner when `WARNING`/`DANGER` or admin intervention message `[Quản trị viên]`), **Quét AI Safety Shield** button (calls `ai.safety_shield`, shows risk assessment + emergency hotlines `111` & `1900 6006` when dangerous), **Rời phòng**.
  - **3. Theo dõi cảm xúc (Mood & 7-Day Challenge):** Today's mood check-in (mood, intensity 1–5 slider, note), 14-day mood history list + distribution bar visualization (`Canvas`), AI mood advice card, interactive 7-Day Self-Care Challenge checklist with subtask toggles.
  - **4. Không gian thư giãn (Relax):** Interactive `tkinter.Canvas` animated breathing circle (**Hít vào 4s – Giữ 7s – Thở ra 8s**) + interactive **5-4-3-2-1 Grounding** checklist + calming quotes.
  - **5. Đã lưu & Bài của tôi (Saved / Mine):** Sub-tabs for Saved posts and Own posts (including `🔒 Chỉ mình tôi` & `REJECTED` posts with rejection reason).
  - **6. Thông báo & Hồ sơ (Notifications + Profile):** Unread counter badge in sidebar, notification list (`Đánh dấu đã đọc`), profile editor (anonymous name, bio, recovery email, 18 preset avatars + upload local avatar via TCP, change password, regenerate recovery code, delete account).
- **Global Server Push Handling:**
  - Receiving `server.notice` shows a non-blocking or modal Desktop notification banner/dialog immediately.
  - Receiving `server.force_disconnect` cleanly returns to the Login/Connection screen with the Server's reason.

---

## 7. File Layout & Packaging

```text
D:\DACS4\
├── desktop/
│   ├── __init__.py
│   ├── assets.py            # Preset SVG->PNG mapping + Pillow image cache helper
│   ├── theme.py             # HELI Desktop color tokens, fonts, ttk styles, reusable widgets
│   ├── tcp_client.py        # Thread-safe HELI-TCP/1.0 client, auto-ping, media cache, event queue
│   ├── server_app.py        # HELI Server Manager Desktop GUI + embedded asyncio TCP Server thread
│   └── client_app.py        # HELI Client Desktop GUI (all tabs & dialogs)
├── server/
│   ├── config/
│   │   ├── db.py            # Extended with peerChatRooms, peerChatMessages, serverAuditLogs
│   │   └── env.py           # Extended with TCP_HOST, TCP_PORT (default 9000)
│   ├── models/
│   │   └── adminInspectorModel.py # Full user snapshot (posts, AI chats, moods, safety), post moderation, report workflow, serverAuditLogs
│   ├── scripts/
│   │   └── generate_desktop_pngs.py # One-time generator creating PNGs from existing 38 SVGs
│   ├── static/images/desktop_png/   # Pre-rendered PNG presets for avatars & posts
│   └── tcp/
│       ├── __init__.py
│       ├── protocol.py      # 4-byte length-prefixed JSON framing (sync + async)
│       ├── server_state.py  # Connected clients, seekers, queue, active rooms, UI event hooks
│       ├── handlers.py      # Complete HELI-TCP/1.0 action router
│       └── tcp_server.py    # asyncio HeliTcpServer + kick/lock/notice/intervene/heartbeat
├── tests/
│   ├── test_tcp_protocol.py # Framing, fragmentation/coalescing, max-frame guard, peerChatModel
│   └── test_tcp_e2e.py      # Live TCP Server + 2 TCP Clients (auth, posts, chat relay, admin kick/inspect)
├── start_heli_server.bat    # 1-click launch Server Desktop (`python -m desktop.server_app`)
├── start_heli_client.bat    # 1-click launch Client Desktop (`python -m desktop.client_app`)
├── database.sql             # Updated MySQL schema with peerChatRooms, peerChatMessages, serverAuditLogs
└── requirements.txt         # Add Pillow>=10.0.0 explicitly
```

---

## 8. Verification Plan

1. **Automated Unit & Protocol Tests (`pytest`):**
   - Frame encoding/decoding under partial TCP reads (1-byte chunks) and coalesced frames (2 frames in 1 buffer), oversized frame rejection (`>16MB`).
   - `adminInspectorModel` CRUD: verify **zero persistence** of anonymous 1-to-1 chat messages in `store.json` / MySQL after room close, verify AI chats ARE persisted in `aiChatSessions`/`aiChatMessages`, verify `get_user_full_snapshot` returns private posts + AI chats + moods + safety logs, and verify post approve/reject/delete + report resolution + user suspend workflows.
2. **Automated 2-Client TCP Integration Test (`pytest`):**
   - Start `HeliTcpServer` on `127.0.0.1:0` (ephemeral port).
   - Connect Client A and Client B simultaneously over TCP: register/login, Client A creates public + private post, Client B fetches feed (sees public, not private) and reports Client A's public post; Server manages post (approve/reject/delete) and resolves violation report; Client A chats with AI Buddy (`ai.chat` persisted in DB and readable via `ai.history` after reconnect); A and B match & exchange anonymous 1-to-1 chat messages (Server sees live transcript in RAM and triggers safety warning on risky text; once room closes, RAM transcript is purged and DB/JSON has 0 saved 1-to-1 chat rows); Server sends `admin_intervene_room`, `send_admin_notice`, and `kick_connection` verifying instant push arrival and disconnect.
3. **Desktop Smoke & 2-Machine LAN Verification:**
   - Verify `desktop.server_app` and `desktop.client_app` import and render cleanly on Windows.
   - Provide exact LAN firewall & 2-machine startup instructions (`start_heli_server.bat` on Machine 1 -> check displayed LAN IP -> `start_heli_client.bat` on Machine 2 -> enter Machine 1's IP:9000).

---

## 9. Open for Builder Judgment
- Exact `tkinter` widget spacing, scrollable canvas frame helpers, and dialog sizing inside `desktop/server_app.py` and `desktop/client_app.py`.
- Exact method used by `generate_desktop_pngs.py` to produce crisp PNG equivalents of the 38 SVG presets (e.g., Edge/browser headless rasterization if available on build machine, or clean Pillow vector drawing script checked into `server/static/images/desktop_png/` so runtime has zero external dependencies).
