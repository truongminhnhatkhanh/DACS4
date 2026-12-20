# HELI Desktop Client–Server (TCP) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild HELI from a localhost FastAPI/WebRTC web platform into two Python Desktop applications (`HELI Server Manager` and `HELI Desktop Client`) connected across machines over pure TCP (`HELI-TCP/1.0`), where anonymous 1-to-1 chat is RAM-only (never saved to disk), AI Buddy chats are persisted, and the Server accesses and manages all client sessions, posts (including private), violation reports, and safety logs.

**Architecture:** A single-port (`9000`) `asyncio` TCP server uses 4-byte length-prefixed UTF-8 JSON framing (`!I` + JSON) to serve all domain actions (auth, posts, comments, reports, mood, challenge, AI chat, notifications, media fetch/upload, telemetry) and push real-time events (1-to-1 RAM chat messages, matchmaking, server notices, kicks). Existing `server/config/`, `server/models/`, and `server/services/` are reused directly inside async handlers (`asyncio.to_thread`), paired with `tkinter` + `Pillow` Desktop UIs (`desktop/server_app.py` and `desktop/client_app.py`).

**Tech Stack:** Python 3.13, `asyncio`, `socket`, `struct`, `tkinter`/`ttk`, `Pillow`, `bcrypt`, `PyJWT`, `PyMySQL`, `google-genai`, `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-17-heli-tcp-desktop-design.md`

## Global Constraints
- Pure TCP transport (`AF_INET`, `SOCK_STREAM`, `TCP_NODELAY = 1`); max frame size `16 * 1024 * 1024` bytes (16 MB).
- Anonymous 1-to-1 chat messages (`chat.*`) must NEVER be written to MySQL or `store.json` (`0 bytes` stored on disk after room close); AI Buddy chats (`ai.*`) ARE persisted.
- No browser/localhost HTML UI or WebRTC in Desktop runtime; no `PySide6`, `PyQt6`, `aiortc`, or `cairosvg`.
- Single active TCP connection per authenticated `user_id`; unexpected disconnects immediately tear down active 1-to-1 rooms and purge RAM messages.
- Preserve existing `server/models/*` and `server/services/*` behaviors for MySQL 8.0 and `store.json` local fallback.

## Review Focus
- **TCP packet fragmentation/coalescing & upload size limit:** Partial reads, multiple frames in one `recv()`, or malformed `>16MB` length header must never crash or corrupt socket state.
- **Zero disk persistence of anonymous 1-to-1 chats:** After closing a room or disconnecting, `store.json` / MySQL must contain zero 1-to-1 message text while AI chats remain persisted.
- **Concurrent duplicate login & sudden TCP drop:** Logging in with the same `user_id` from a new socket supersedes the old connection cleanly (`server.force_disconnect`), and dropping an active chat peer notifies the partner immediately.
- **Path-traversal safety in `media.fetch` / uploads:** Client requests for `/images/...` cannot read arbitrary server filesystem paths outside `server/static/images/`.
- **Admin control enforcement:** Suspending a user or deleting a post/resolving a report from Server Manager immediately updates DB, pushes real-time notifications/disconnects over TCP, and blocks reconnect via `system.hello(token)`.

---

### Task 1: TCP Framing Protocol (`server/tcp/protocol.py`) & Env Config (`server/config/env.py`)

**Files:**
- Modify: `server/config/env.py:24-27`
- Create: `server/tcp/__init__.py`
- Create: `server/tcp/protocol.py`
- Test: `tests/test_tcp_protocol.py`

**Interfaces:**
- Produces in `server/config/env.py`: `TCP_HOST: str`, `TCP_PORT: int`
- Produces in `server/tcp/protocol.py`:
  - `MAX_FRAME_BYTES = 16 * 1024 * 1024`
  - `class ProtocolError(Exception)`
  - `encode_frame(payload: dict) -> bytes`
  - `make_request(action: str, payload: dict | None = None, token: str | None = None, req_id: str | None = None) -> dict`
  - `make_response(req_id: str, ok: bool = True, status: int = 200, data: dict | None = None, error: str | None = None) -> dict`
  - `make_event(event: str, data: dict | None = None) -> dict`
  - `async read_frame_async(reader: asyncio.StreamReader) -> dict | None`
  - `async write_frame_async(writer: asyncio.StreamWriter, payload: dict) -> None`
  - `recv_frame_sync(sock: socket.socket) -> dict | None`
  - `send_frame_sync(sock: socket.socket, payload: dict, lock: threading.Lock | None = None) -> None`

- [ ] **Step 1: Write failing tests in `tests/test_tcp_protocol.py`**
  - Test `encode_frame` round-trip, fragmented 1-byte async reads (`StreamReader`), coalesced multi-frame sync socket reads, oversized header rejection (`ProtocolError`), invalid UTF-8/JSON rejection, and `make_request`/`make_response`/`make_event` structure.
- [ ] **Step 2: Run `pytest tests/test_tcp_protocol.py -v` and verify it fails**
- [ ] **Step 3: Add `TCP_HOST` & `TCP_PORT` (`9000` default) to `server/config/env.py` and implement `server/tcp/__init__.py` + `server/tcp/protocol.py`**
- [ ] **Step 4: Run `pytest tests/test_tcp_protocol.py -v` and verify all pass**

---

### Task 2: Audit Logs & Admin Inspector Model (`server/config/db.py`, `database.sql`, `server/models/adminInspectorModel.py`)

**Files:**
- Modify: `server/config/db.py:19-41,340-395`
- Modify: `database.sql:205-220`
- Create: `server/models/adminInspectorModel.py`
- Test: `tests/test_admin_inspector.py`

**Interfaces:**
- Produces in `server/models/adminInspectorModel.py`:
  - `log_server_event(event_type: str, conn_id: str | None = None, ip_address: str | None = None, port: int | None = None, user_id: str | None = None, anonymous_name: str | None = None, details: str = "") -> dict`
  - `get_recent_server_events(limit: int = 100) -> list[dict]`
  - `get_user_full_snapshot(user_id: str, live_room: dict | None = None) -> dict | None`
  - `moderate_post_admin(post_id: str, status: str, reason: str | None = None) -> dict`
  - `resolve_report_admin(report_id: str, status: str, resolved_by: str = "admin-master-id", delete_reported_post: bool = False, suspend_author: bool = False) -> dict`
  - `list_ai_sessions_admin(user_id: str | None = None, limit: int = 100) -> list[dict]`
  - `get_ai_session_messages_admin(session_id: str, limit: int = 200) -> list[dict]`

- [ ] **Step 1: Write failing tests in `tests/test_admin_inspector.py`**
  - Patch `server.config.db.LOCAL_STORE_FILE` & `db_mode="local"` to a temp JSON store.
  - Test: AI chat turns ARE saved & discoverable via `list_ai_sessions_admin` + `get_ai_session_messages_admin` + `get_user_full_snapshot`; `get_user_full_snapshot` includes `is_private=True` and `REJECTED` posts + moods + challenges + safety logs + notifications; `moderate_post_admin` updates `APPROVED`/`REJECTED`; `resolve_report_admin` resolves report and optionally deletes offending post and suspends author; `log_server_event` writes and queries `serverAuditLogs`.
- [ ] **Step 2: Run `pytest tests/test_admin_inspector.py -v` and verify failure**
- [ ] **Step 3: Update `server/config/db.py`, `database.sql`, and implement `server/models/adminInspectorModel.py`**
- [ ] **Step 4: Run `pytest tests/test_admin_inspector.py -v` and verify pass**

---

### Task 3: Server Runtime State & RAM-Only Anonymous Chat (`server/tcp/server_state.py`)

**Files:**
- Create: `server/tcp/server_state.py`
- Test: `tests/test_server_state.py`

**Interfaces:**
- Produces in `server/tcp/server_state.py`:
  - `ClientConnection` dataclass (`conn_id`, `ip`, `port`, `writer`, `user_id`, `username`, `anonymous_name`, `avatar`, `role`, `status`, `machine_name`, `active_screen`, `current_room_id`, `connected_at`, `last_seen`, `packets_in`, `packets_out`)
  - `ServerRuntimeState`:
    - `register_connection(conn_id, ip, port, writer) -> ClientConnection`
    - `bind_user(conn_id, user_dict, machine_name=None) -> str | None` (returns superseded old `conn_id` if another live connection existed for the same `user_id`)
    - `unbind_connection(conn_id) -> dict` (removes seeker/queue, closes active room if any, purges RAM room messages, returns teardown info)
    - `create_room(conn_ids: list[str], topic: str = "Tâm sự", is_mock_peer: bool = False, mock_meta: dict | None = None) -> dict`
    - `append_room_message(room_id: str, sender_id: str, sender_name: str, text: str, sender_role: str = "user", safety_result: dict | None = None) -> dict | None`
    - `get_room_messages(room_id: str) -> list[dict]`
    - `close_room(room_id: str, initiator_conn_id: str | None = None, reason: str = "...") -> dict | None` (immediately purges `room_messages_ram`!)
    - `list_connections_snapshot() -> list[dict]`
    - `list_active_rooms_snapshot() -> list[dict]`
    - `get_available_seekers(exclude_conn_id=None, exclude_user_id=None) -> list[dict]`

- [ ] **Step 1: Write failing tests in `tests/test_server_state.py`**
  - Verify single connection per `user_id` superseding, seeker exclusion, random queue matching, RAM room message append, and **immediate RAM purge on `close_room` and `unbind_connection`**.
- [ ] **Step 2: Run `pytest tests/test_server_state.py -v` and verify failure**
- [ ] **Step 3: Implement `server/tcp/server_state.py`**
- [ ] **Step 4: Run `pytest tests/test_server_state.py -v` and verify pass**

---

### Task 4: TCP Action Router & Async TCP Server (`server/tcp/handlers.py`, `server/tcp/tcp_server.py`)

**Files:**
- Create: `server/tcp/handlers.py`
- Create: `server/tcp/tcp_server.py`
- Test: `tests/test_tcp_e2e.py`

**Interfaces:**
- Produces in `server/tcp/tcp_server.py`:
  - `HeliTcpServer`:
    - `async start(host: str = "0.0.0.0", port: int = 9000)` -> binds TCP server, sets `bound_port`, starts heartbeat watchdog
    - `async stop()` -> closes all client writers cleanly and closes server
    - `async send_event(conn_id: str, event: str, data: dict)`
    - `async broadcast_event(event: str, data: dict, skip_conn_id: str | None = None)`
    - `async kick_connection(conn_id: str, reason: str, locked: bool = False)`
    - `async suspend_user_and_kick(user_id: str, reason: str)`
    - `async activate_user(user_id: str)`
    - `async send_admin_notice(target_conn_id: str | None, title: str, message: str, severity: str = "info")`
    - `async intervene_room(room_id: str, text: str)`
    - `async close_room_admin(room_id: str, reason: str = "Phòng chat đã được Quản trị viên đóng.")`
    - `async moderate_post_and_notify(post_id: str, status: str, reason: str | None = None)`
    - `async resolve_report_and_notify(report_id: str, status: str, delete_post: bool = False, suspend_author: bool = False)`

- [ ] **Step 1: Write failing 2-client TCP E2E tests in `tests/test_tcp_e2e.py`**
  - Cover all Review Focus scenarios:
    1. Two clients register/login over real TCP (`127.0.0.1:0`), Client A creates public + private post, Client B lists feed (sees public, NOT private), Client B reports post.
    2. Server approves/rejects/deletes posts and resolves violation report + optionally suspends user -> suspended user gets kicked immediately and cannot resume via `system.hello(token)`.
    3. Client A chats with AI Buddy (`ai.chat`) -> persisted in `aiChatMessages` and fetched back on reconnect via `ai.history`.
    4. Client A & B match (`chat.queue.join` / `chat.request.send`) and exchange anonymous 1-to-1 messages (`chat.message.send`) including a risky scam phrase -> Server receives live mirror + flags `WARNING`/`DANGER`, `chat.room.history` works while active, and after `chat.room.leave` or socket drop, RAM messages are purged and `store.json` has **zero** persisted 1-to-1 messages!
    5. Duplicate login with same `user_id` supersedes old socket cleanly; `media.fetch` blocks `../` path traversal; Server `admin_intervene_room`, `send_admin_notice`, and `kick_connection` deliver push events immediately.
- [ ] **Step 2: Run `pytest tests/test_tcp_e2e.py -v` and verify failure**
- [ ] **Step 3: Implement `server/tcp/handlers.py` and `server/tcp/tcp_server.py`**
- [ ] **Step 4: Run `pytest tests/test_tcp_e2e.py -v` and verify all pass**

---

### Task 5: Desktop TCP Client, Preset PNG Assets & Media Cache (`server/scripts/generate_desktop_pngs.py`, `desktop/assets.py`, `desktop/tcp_client.py`)

**Files:**
- Create: `desktop/__init__.py`
- Create: `server/scripts/generate_desktop_pngs.py`
- Create: `server/static/images/desktop_png/` (generated PNGs for 18 avatars + 20 post illustrations)
- Create: `desktop/assets.py`
- Create: `desktop/tcp_client.py`
- Test: `tests/test_desktop_client_net.py`

**Interfaces:**
- Produces in `desktop/tcp_client.py`:
  - `class TcpClientError(Exception)` (with `.status`)
  - `class HeliTcpClient`:
    - `connect(host: str, port: int, token: str | None = None, machine_name: str | None = None) -> dict`
    - `disconnect()`
    - `request(action: str, payload: dict | None = None, timeout: float = 15.0) -> dict`
    - `fetch_media_bytes(asset_path: str) -> bytes | None`
    - `set_event_callback(cb: Callable[[str, dict], None])`
    - `set_status_callback(cb: Callable[[str, str], None])`
    - `save_session(host: str, port: int, token: str | None, user: dict | None)` / `load_session() -> dict`
- Produces in `desktop/assets.py`:
  - `load_photo_image(asset_path: str, size: tuple[int, int], tcp_client: HeliTcpClient | None = None) -> ImageTk.PhotoImage | None`

- [ ] **Step 1: Write failing tests in `tests/test_desktop_client_net.py`**
  - Test `HeliTcpClient` connecting to `HeliTcpServer`, concurrent requests, receiving pushed `server.notice`, `media.fetch` caching, `force_disconnect` stopping reconnect when `locked=True`, and `assets.py` resolving `/images/avatars/avatar_fox.svg` to PNG bytes.
- [ ] **Step 2: Run `pytest tests/test_desktop_client_net.py -v` and verify failure**
- [ ] **Step 3: Implement & run `server/scripts/generate_desktop_pngs.py`, implement `desktop/assets.py` and `desktop/tcp_client.py`**
- [ ] **Step 4: Run `pytest tests/test_desktop_client_net.py -v` and verify pass**

---

### Task 6: Shared Theme & HELI Server Manager Desktop (`desktop/theme.py`, `desktop/server_app.py`)

**Files:**
- Create: `desktop/theme.py`
- Create: `desktop/server_app.py`
- Test: `tests/test_desktop_smoke.py`

**Interfaces:**
- Produces in `desktop/theme.py`: `COLORS`, `FONTS`, `apply_ttk_theme(root)`, `ScrollableFrame`, `StatusBadge`
- Produces in `desktop/server_app.py`: `detect_lan_ips() -> list[str]`, `class HeliServerApp` (with clean headless-testable `start_server()`/`stop_server()` + all 4 tabs: Clients Online & Full Client Inspector, Live RAM Chat Monitor & Intervention, Posts/Reports/Comments/Users Manager, AI/Mood/Safety/TCP Packet Inspector)

- [ ] **Step 1: Write failing smoke test in `tests/test_desktop_smoke.py` for `detect_lan_ips()` and `HeliServerApp` lifecycle**
- [ ] **Step 2: Run `pytest tests/test_desktop_smoke.py -v` and verify failure**
- [ ] **Step 3: Implement `desktop/theme.py` and `desktop/server_app.py`**
- [ ] **Step 4: Run `pytest tests/test_desktop_smoke.py -v` and verify pass**

---

### Task 7: HELI Client Desktop Workspace (`desktop/client_app.py`)

**Files:**
- Create: `desktop/client_app.py`
- Modify: `tests/test_desktop_smoke.py`

**Interfaces:**
- Produces in `desktop/client_app.py`: `class HeliClientApp` (IP:Port Connection Gate, Auth Tabs, Sidebar + 6 feature views: Feed & Private Diary, Chat 1-1 TCP + AI Buddy + Safety Shield, Mood Tracker + 7-Day Challenge, Relax Breathing 4-7-8 & 5-4-3-2-1, Saved & Own Posts, Notifications & Profile, plus global Server notice & forced-disconnect modals)

- [ ] **Step 1: Extend `tests/test_desktop_smoke.py` with `HeliClientApp` initialization & TCP connect/login smoke test**
- [ ] **Step 2: Run `pytest tests/test_desktop_smoke.py -v` and verify failure**
- [ ] **Step 3: Implement `desktop/client_app.py`**
- [ ] **Step 4: Run `pytest tests/test_desktop_smoke.py -v` and verify pass**

---

### Task 8: Launchers, Docs, `database.sql`, `requirements.txt`, Full Test Run & Code Review

**Files:**
- Modify: `requirements.txt`
- Modify: `database.sql`
- Create: `start_heli_server.bat`
- Create: `start_heli_client.bat`
- Modify: `README.md` (document Desktop TCP mode, Server management, RAM-only anonymous chat vs saved AI chat, 2-machine IP & firewall instructions)

- [ ] **Step 1: Update `requirements.txt`, `database.sql`, create `.bat` launchers, update `README.md`**
- [ ] **Step 2: Run full `pytest -v` across all test files and verify 100% pass**
- [ ] **Step 3: Dispatch `code-reviewer` subagent on the complete implementation and fix any Critical/Important findings with TDD**
