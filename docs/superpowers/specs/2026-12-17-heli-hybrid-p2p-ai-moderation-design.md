# HELI Hybrid P2P & AI Content Moderation (Desktop TCP) — Design Specification

**Date:** 2026-12-17  
**Project Title (Capstone):** Hệ thống chia sẻ tâm sự ẩn danh hỗ trợ giải tỏa tâm lý ứng dụng mô hình Hybrid P2P và AI kiểm duyệt nội dung (**HELI**)  
**Status:** Ready for User Approval (Builder Check Completed)

---

## 1. Intent & Why

The DACS4 capstone in `D:\DACS4` must align both its **architecture** and **running Desktop TCP implementation** strictly with its project theme:

1. **Anonymous Psychological Relief & Peer Sharing:** Users share feelings via an anonymous community feed, private mood diary, 7-day self-care challenges, 4-7-8 breathing/grounding exercises, persisted **AI Buddy** empathetic chats, and ephemeral 1-to-1 anonymous peer support.
2. **True Hybrid P2P Topology over Desktop TCP (Replacing Pure Client–Server Chat Relay):**
   - Previous Desktop TCP builds (`HELI-TCP/1.0`, port `9000`) routed all 1-to-1 chats through Server RAM, creating a pure Client–Server bottleneck: if the Server shuts down or loses power, active 1-to-1 conversations die immediately.
   - Under **Hybrid P2P (Approach 1 / Hướng A)**, the Central Server acts as the **Tracker, Discovery/Signaling Broker, Content/Report Store, and AI Moderation Engine**, while two matched Desktop Clients establish a **direct Peer-to-Peer TCP socket (`HeliPeerNode`)** for 1-to-1 anonymous chat (`0 bytes` stored or relayed on Server; continues working even if the Tracker Server goes offline/loses power mid-chat). If NAT/Windows Firewall blocks direct inbound peer TCP within `2.5s`, the pair falls back cleanly to a volatile RAM-only Server relay (`🟡 P2P Relay Fallback`).
3. **Dual-Tier AI Content Moderation & Safety Shield:**
   - Strengthen content moderation across **Posts, Edits, Comments**, and **P2P Chat**: Tier-1 deterministic `<5ms` Vietnamese lexical/crisis detector paired with Tier-2 Google Gemini structured semantic moderation, crisis intervention hotlines (`111`, `1900 6006`), full AI moderation audit visibility on Server Desktop, Client-local Tier-1 Safety Shield on P2P chats, and user-initiated Tier-2 Gemini scans + P2P violation reporting.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Hybrid P2P TCP Transport (`desktop/p2p_node.py`):** Every Desktop Client opens a local `HeliPeerNode` TCP listener (`HELI-TCP/1.0` framing) and advertises its `p2pPort` + local IP to the Tracker Server. Matched pairs mutually authenticate over TCP via an ephemeral HMAC-SHA256 `p2pSecret` issued by the Tracker.
- **Fault Tolerance & NAT Fallback:** Direct `🟢 P2P Direct` sessions survive Tracker disconnects/power outages. Cross-NAT or firewalled pairs fall back automatically after `2.5s` to `🟡 P2P Relay (RAM-Only)` without breaking the user flow.
- **Zero-Retention Anonymous 1-to-1 Chat (`Hướng A`):** Direct P2P chat messages never touch Server RAM or disk. Relay-fallback messages exist strictly in volatile Server RAM and purge immediately upon room close.
- **Comprehensive AI Content Moderation (`server/services/aiModerationService.py`, `safetyShieldService.py`):**
  - Classify Posts, Edits, and Comments into structured categories (`SAFE`, `PROFANITY`, `HARASSMENT`, `SELF_HARM`, `SCAM`, `VIOLENCE`) and severities (`LOW`, `MEDIUM`, `HIGH`), plus crisis flag (`crisis_detected`) surfacing emergency hotlines (`111`, `1900 6006`) immediately to the Client.
  - Persist AI moderation telemetry on posts + `serverAuditLogs` (`AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS`, `AI_COMMENT_REJECTED`) so Server Desktop shows live AI moderation history and reasons.
  - Run Tier-1 `<5ms` Safety Shield **locally on Client Desktop** for P2P chat messages without transmitting logs to Server; transmit chat evidence to Server **only** when the user explicitly clicks **Quét AI Safety Shield** (`ai.safety_shield`) or **Báo cáo vi phạm đối phương** (`chat.p2p_report`).
- **Unified Server Moderation & Diagnostics UI:** Upgrade `desktop/server_app.py` and `desktop/client_app.py` to display Hybrid P2P status (Peer endpoints, Direct vs Relay counts, P2P Diagnostics bar, Tracker Offline resilience) alongside Posts, Comments, AI Moderation Audit, and unified Violation Reports (`POST` + `P2P_CHAT`).

### Non-Goals
- Returning to a `localhost` browser web interface or deploying WebRTC (`aiortc` / UDP).
- OS/filesystem remote control over client machines (visibility remains strictly scoped to HELI app telemetry & data).
- Auto-shipping every P2P direct message back to the Server in the background (`Hướng B` excluded by user choice).

### Anti-Goals
- Writing anonymous 1-to-1 chat transcripts to MySQL or `store.json`.
- Leaking another user's `IP:Port` publicly on the Seeker browsing list before mutual chat acceptance (`IP:Port` is exchanged strictly between the two matched peers via `chat.match_found`).
- Leaving an open unauthenticated P2P listener port that accepts arbitrary LAN messages without HMAC room verification.

---

## 3. Considered Approaches

1. **Approach 1 (Selected): Hybrid P2P TCP (`HeliPeerNode` Direct Listener/Connector) + Automatic RAM-Only Relay Fallback + 2-Tier AI Content Moderation**
   - *How it works:* Tracker Server (`0.0.0.0:9000`) coordinates discovery, matchmaking, feeds, AI Buddy, moderation, reports, and Active Lockout. Clients run `HeliPeerNode` over pure TCP using `HELI-TCP/1.0` framing (`!I` + JSON) with HMAC-SHA256 room handshake; connects Peer↔Peer directly (`2.5s` connect+auth timeout) and gracefully drops to volatile RAM relay on firewall block.
   - *Why chosen:* Pure TCP satisfies the capstone 2-machine IP requirement without fragile native C/PyAV (`aiortc`) builds, achieves true Direct P2P resilience against Server power loss, preserves `Hướng A` zero-server-logging, and never fails live demos behind strict firewalls.
2. **Approach 2 (Rejected): Pure Direct TCP P2P without Relay Fallback**
   - *Trade-offs:* Simpler server state, but fails completely whenever one laptop's Windows Defender Firewall blocks inbound peer connections or peers are behind symmetric NAT.
3. **Approach 3 (Rejected): Hybrid Desktop TCP + WebRTC (`aiortc`) DataChannel**
   - *Trade-offs:* Reuses UDP STUN/ICE, but `aiortc` requires native PyAV/C compiler binaries unavailable out-of-the-box in this Python environment and departs from the pure TCP requirement.

---

## 4. Architecture & Protocol Changes (`HELI-TCP/1.0`)

### 4.1 Hybrid P2P Topology
```text
           [ HELI Tracker & Moderation Server (TCP Port 9000) ]
             - Peer Directory (connId -> advertised peer endpoints)
             - Matchmaking + Ephemeral p2pSecret HMAC Key Distribution
             - AI Moderation Engine (Posts, Comments, On-demand Safety Shield)
             - DB Persistence (Users, Posts, Comments, Reports, AI Buddy, Moods)
                    ^                                       ^
     TCP Control / Signaling                 TCP Control / Signaling
     (auto-reconnect in bg)                  (auto-reconnect in bg)
                    v                                       v
[ Desktop Client A: HeliPeerNode ] <== Direct TCP P2P ==> [ Desktop Client B: HeliPeerNode ]
  - Listener: 0.0.0.0:<p2pPort>         (!I + JSON)         - Listener: 0.0.0.0:<p2pPort>
  - Local Tier-1 Safety Shield (<5ms)                       - Local Tier-1 Safety Shield (<5ms)
  - Survives Server Power Outage                            - Survives Server Power Outage
  - (Fallback on 2.5s TCP timeout: chat.relay.send via Server volatile RAM)
```

### 4.2 Peer Endpoint Discovery & Privacy
- On `system.hello`, `chat.seeker.register`, `chat.queue.join`, `chat.request.send`, and `chat.request.respond` (plus standalone `chat.p2p.endpoint`), Client includes:
  - `p2pListenPort`: integer `1..65535` from its running `HeliPeerNode` (or `0` if peer listener failed to bind).
  - `p2pLocalIp`: optional non-loopback LAN IPv4 detected locally by the Client socket.
- **Privacy Guarantee:** `chat.seekers.list` returns `p2pReady: bool` (whether the peer has a live `p2pListenPort`) instead of raw `IP:Port`, so random browsing users cannot scrape IPs without a matched session.
- **Endpoint Candidate Construction on Tracker:** When matching two peers, Tracker orders candidate endpoints for the target `host` peer as:
  1. Tracker-observed socket peer IP (`target_conn.ip`, unless `"unknown"`) + `target_conn.p2p_port` (accurate even across LAN/VPN routers).
  2. Client-reported `target_conn.p2p_local_ip` + `target_conn.p2p_port` (if valid IPv4, non-loopback, and distinct from `target_conn.ip`).
  - Note: If both peers share `127.0.0.1` (local same-machine testing), `127.0.0.1:<p2pPort>` works cleanly.

### 4.3 P2P Handshake, Messaging, Resilience & Fallback
1. **Tracker Pairing (`chat.match_found`):**
   - Server creates `room = ActiveRoom(...)` (`mode="NEGOTIATING"`, `p2p_secret = secrets.token_hex(32)`, kept strictly in memory, never logged in `serverAuditLogs` or packets debug views).
   - Server emits `chat.match_found` to:
     - **Peer A (`p2pRole="host"`):** `{roomId, role: "initiator"|"peer", p2pRole: "host", p2pSecret, peerUserId, peerName, peerAvatar, topic, isMockPeer: false}` (expects inbound connection from Peer B onto local `HeliPeerNode`).
     - **Peer B (`p2pRole="initiator"`):** `{roomId, role: ..., p2pRole: "initiator", p2pSecret, peerEndpoints: [{"host": ..., "port": ...}], peerUserId, peerName, peerAvatar, topic, isMockPeer: false}` (connects outbound to Peer A's `HeliPeerNode`).
     - If Peer A has no valid `p2pListenPort` (`<= 0`) while Peer B does, Tracker assigns Peer B as `p2pRole="host"` and Peer A as `p2pRole="initiator"`. If **neither** peer has a `p2pListenPort`, Tracker skips P2P negotiation and immediately sets `mode="RELAY"` (`chat.p2p.fallback` / `p2pMode="RELAY"`).
2. **Direct TCP Mutual Challenge–Response (`desktop/p2p_node.py`):**
   - Both sides call `HeliPeerNode.prepare_session(room_id, p2p_secret, role, endpoints, ...)` immediately on `chat.match_found`.
   - `initiator` attempts TCP connect across `peerEndpoints` within a **total budget of `2.5s`** (`TCP_NODELAY = 1`, `HELI-TCP/1.0` framing):
     - On TCP accept, `host` immediately sends `{"type": "p2p.challenge", "roomId": room_id, "nonce": nonce_hex}`.
     - `initiator` replies `{"type": "p2p.auth", "roomId": room_id, "nonce": nonce_hex, "sig": hmac_sha256(p2p_secret, f"{room_id}:{nonce_hex}")}`.
     - `host` verifies `roomId` matches expected pending/active session and `hmac.compare_digest` succeeds (clearing single-use nonce), replies `{"type": "p2p.ready", "roomId": room_id}`, and binds the peer socket to `roomId`.
   - **Success (`🟢 P2P Direct`):**
     - Both sides switch UI badge to `🟢 P2P Direct (<remote_ip>:<remote_port>)`.
     - `initiator` notifies Tracker (best-effort, non-blocking) `chat.p2p.status` (`{roomId, mode: "DIRECT"}`). Tracker marks `room.transport_mode = "DIRECT"`, stops allocating any relay buffer for `roomId`, logs metadata-only audit event `P2P_DIRECT_ESTABLISHED` (`roomId` + endpoints, zero chat content), and updates Server Tab 2.
     - All chat frames (`p2p.message`, `p2p.typing`, `p2p.leave`) flow strictly over the direct P2P TCP socket (`0 bytes` sent to Tracker).
   - **Failure / Timeout Fallback (`🟡 P2P Relay (RAM-Only)`):**
     - If `initiator` fails to complete `p2p.ready` within `2.5s`, it stops P2P dialing and sends `chat.p2p.status` (`{roomId, mode: "RELAY", reason: ...}`) to Tracker. Also if `host` does not complete `p2p.ready` within `3.5s` from match, `host` treats negotiation as timed out cleanly unless Tracker keeps it in `RELAY`.
     - Tracker flips `room.transport_mode = "RELAY"`, pushes `chat.p2p.fallback` (`{roomId, mode: "RELAY", reason}`) to `host` (and confirms to `initiator`), and logs `P2P_RELAY_FALLBACK`.
     - From then on, Client uses Tracker's `chat.relay.send` (backward-compatible alias for `chat.message.send`) which keeps messages in volatile RAM only and clears on room close.
3. **Server Disconnect / Power Outage Resilience & Lifecycle (`desktop/client_app.py`, `desktop/tcp_client.py`, `server/tcp/tcp_server.py`):**
   - **Distinguishing Tracker Shutdown from Admin Lockout (Design Call):**
     - `HeliTcpServer.stop()` MUST close client writers gracefully (optionally sending `server.shutting_down`, **never** calling `kick_connection` / `server.force_disconnect`). Thus, Tracker restart/power-loss puts `HeliTcpClient` into background `"reconnecting"` mode (`🟡 Mất kết nối — Đang thử kết nối lại`) while preserving the client's authenticated session on screen instead of logging them out to the Auth Gate.
     - Only explicit Admin `KICK` / `SUSPEND` / duplicate-login superseding emits `server.force_disconnect`, which disables auto-reconnect, triggers `_reset_session_state()`, and immediately tears down `HeliPeerNode`'s active P2P session so Active Socket Lockout remains sub-second even in `DIRECT` mode.
   - **Tracker Drop & Post-Restart Re-Sync for `DIRECT` Rooms (Design Call):**
     - While `room.transport_mode == "DIRECT"`, a single peer's Tracker socket drop in `_handle_client` / `unbind_connection` MUST suppress `close_room` / `chat.peer_disconnected` to the partner; P2P departure is governed directly by `HeliPeerNode` (`p2p.leave` / direct socket EOF). (Only `RELAY` or `NEGOTIATING` rooms emit `chat.peer_disconnected` on Tracker socket loss.)
     - On `client.reconnected`, if `self.chat_mode == "peer"` and `self.p2p_transport_mode == "DIRECT"` and `self.p2p_node.is_connected(self.active_room_id)`: Client keeps the active `DIRECT` P2P chat untouched and sends `chat.p2p.sync` (`{roomId, peerUserId, p2pMode: "DIRECT"}`) so the restarted Tracker repopulates Server Manager Tabs 1 & 2 metadata cleanly (0 messages). Only `RELAY` rooms are cleared on `client.reconnected`.
   - **Post-Leave Read-Only State for Anti-Abuse Reporting (User Approved):**
     - When User A sends `p2p.leave` or closes the `DIRECT` P2P socket, Peer B enters a **read-only post-chat RAM state** (`chat_mode = "peer_closed"`): the chat banner displays *"Đối phương đã rời khỏi cuộc trò chuyện P2P"*, message input is disabled, and the transcript stays temporarily in Client RAM (`0 bytes` stored on disk/Server) with **`🚩 Báo cáo vi phạm`** and **`🧹 Xóa & Thoát`** active so hit-and-run offenders can still be reported (up to 15 messages). Clicking **`🧹 Xóa & Thoát`**, switching to AI Buddy/new chat, logging out, or closing the app immediately wipes `self.chat_messages` from Client RAM (while notifying Tracker `chat.room.leave` if reachable).

### 4.4 Dual-Tier AI Content Moderation & P2P Violation Reporting
1. **Upgraded `aiModerationService.py` (`inspect_and_comfort`):**
   - Structured output fields (`ModerationResponse`):
     - `approved: bool`
     - `is_toxic: bool`
     - `category: str` — one of `"SAFE"`, `"PROFANITY"`, `"HARASSMENT"`, `"SELF_HARM"`, `"SCAM"`, `"VIOLENCE"`
     - `severity: str` — `"LOW"`, `"MEDIUM"`, `"HIGH"`
     - `crisis_detected: bool` — `True` when suicidal ideation / acute self-harm is detected
     - `reason: Optional[str]`
     - `comfort_message: str`
   - Tier-1 (`<5ms`) heuristic check expands Vietnamese profanity/abuse, self-harm crisis patterns (`chết đi`, `tự tử`, `nhảy cầu`, `thắt cổ`, `muốn chết`, `không muốn sống`, `rạch tay`), violence, and scam indicators (`việc nhẹ lương cao`, `campuchia`, `chuyển khoản`, `nạp tiền`), classifying exact `category`, `severity`, and `crisis_detected` **before** calling Gemini (rejecting severe explicit toxicity in `<5ms`, and falling back smoothly if Gemini is unconfigured or errors).
   - **Self-Harm Crisis Policy (Important Builder Call):** If `crisis_detected=True` (self-harm ideation), `approved=False` prevents public exposure or trigger spread, while `ActionError` / structured moderation response returns both the empathetic `reason` AND explicit Vietnam Crisis Hotlines (`Tổng đài Quốc gia 111`, `Đường dây nóng Ngày Mai 1900 6006`), triggering a caring Crisis Support modal on Client Desktop rather than a cold rejection popup.
2. **Post, Edit, and Comment Moderation Persistence:**
   - `posts.create`, `posts.update`, and `posts.comments.create` use the upgraded `inspect_and_comfort`:
     - Save `aiCategory` (`category`) & `aiSeverity` (`severity`) on `posts` (`database.sql`, `db.py` auto-migration, `postModel.py`).
     - When `posts.comments.create` is rejected by AI, log `AI_COMMENT_REJECTED` to `serverAuditLogs` (never saving toxic comment content cleanly, logging userId/category/severity/postId) and return clear reason (+ crisis alert payload if applicable) via TCP `ActionError` or structured error details.
     - Log `AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS` into `serverAuditLogs` for Server Desktop's **AI Moderation Audit** view.
3. **P2P Safety Shield & Violation Reporting (`Hướng A`):**
   - **Local Tier-1 Scan (`<5ms`, 0 bytes to Server):** `desktop/client_app.py` imports `heuristic_risk_analysis` directly on Client startup and runs it in RAM on each sent/received P2P message. When `WARNING` or `DANGER` fires locally, Client immediately displays the `Safety Shield` banner (+ hotlines on `DANGER`) without notifying the Server automatically.
   - **User-Initiated Tier-2 Scan (`ai.safety_shield`):** Clicking **"🛡️ Quét AI Safety Shield"** sends the active conversation snippet (up to 15 messages) to Server Gemini `analyze_chat_risk` and logs to `safetyShieldLogs`.
   - **User-Initiated P2P Violation Report (`chat.p2p_report`):**
     - Payload: `{roomId, targetUserId, peerName, reason, details, messages: [...]}` (capped at last 15 messages, truncated to safe text lengths).
     - Server verifies authenticated caller (`_verify_live_user`), validates `reason` & non-empty `targetUserId` (must not be `uid` itself and target user must exist), writes a unified report record to `postReports` with `reportType = "P2P_CHAT"`, `postId = NULL`, `targetUserId = target_user_id`, `postSnapshot = <formatted 15-message P2P transcript>`, logs `P2P_REPORT_CREATED` in `serverAuditLogs`, and emits `report_created` to Server Desktop UI (`desktop/server_app.py`).
     - Admin in Server Desktop Tab 3 sees both `POST` and `P2P_CHAT` reports in one queue, inspects the snapshot evidence, marks `REVIEWING`/`RESOLVED`/`REJECTED`, and can 1-click **Khóa tài khoản đối tượng vi phạm (`targetUserId`)**, immediately triggering Active Socket Lockout!

---

## 5. Desktop UI & Database Updates

### 5.1 Database & Model Extensions (`database.sql`, `server/config/db.py`, `postModel.py`, `postInteractionModel.py`, `adminInspectorModel.py`)
- `posts`: Add nullable columns `aiCategory VARCHAR(30) DEFAULT NULL`, `aiSeverity VARCHAR(20) DEFAULT NULL` (migrated safely in `db.py` `init_db()` and normalized in `postModel.py`).
- `postReports`: Add `reportType ENUM('POST', 'P2P_CHAT') NOT NULL DEFAULT 'POST'`, `targetUserId VARCHAR(36) DEFAULT NULL` (with nullable FK/cleanup handling and `db.py` migration). Update `get_post_reports` and `resolve_report_admin` so:
  - `author_id` / `author_name` resolves from `posts.userId` when `reportType='POST'`, or from `r.targetUserId` joined to `users` when `reportType='P2P_CHAT'`.
  - `resolve_report_admin(..., suspend_author=True)` suspends `target_user_id` cleanly even when `postId` is `NULL` (`P2P_CHAT` report).

### 5.2 HELI Server Manager Desktop (`desktop/server_app.py`)
- **Tab 1 — Tracker & Peers Online:** Add `P2P Port` and `Kênh P2P` (`Idle` / `🟢 Direct` / `🟡 Relay`) columns; show count breakdown in top stats (`Online`, `P2P Direct`, `Relay Live`, `Báo cáo chờ`, `Gói TCP`).
- **Tab 2 — Giám sát Hybrid P2P & Relay:**
  - Rename/clarify room list showing `Loại` (`🟢 P2P Direct` vs `🟡 Relay RAM`).
  - For `DIRECT` rooms: right pane displays metadata card (`Phòng đang kết nối TCP P2P trực tiếp Client ↔ Client — Server không lưu hay đọc lén tin nhắn theo chính sách Hướng A`). Tab 2 provides **`Đóng tín hiệu Tracker`** (metadata-only cleanup on Tracker — does **not** sever the independent Client↔Client `HeliPeerNode` socket; Admin uses **Kick** or **Khóa tài khoản** in Tab 1/Tab 3 to terminate violators via `server.force_disconnect`).
  - For `RELAY` rooms: continues showing volatile RAM stream + Admin Intervention / Close Room controls.
- **Tab 3 — Kiểm duyệt Nội dung AI, Bài đăng & Báo cáo Vi phạm:**
  - Posts table adds `AI Phân loại` (`category / severity`) column; detail pane displays AI moderation result & rejection reason.
  - Reports table adds `Loại` (`📝 Bài viết` vs `💬 Chat P2P`) column, displaying either post text or `P2P_CHAT` 15-message evidence snapshot cleanly; `Khóa tài khoản` works on both `POST` and `P2P_CHAT` violators.
- **Tab 4 — Chat AI, Kiểm duyệt AI, Safety Shield & TCP Packets:**
  - Includes filtered **Nhật ký Kiểm duyệt AI** sub-view or filter (`AI_MOD_*`, `AI_COMMENT_REJECTED`, `P2P_REPORT_CREATED`) alongside AI Buddy saved chats, Safety Shield alerts, and Live TCP Packet Inspector.

### 5.3 HELI Desktop Client (`desktop/client_app.py` + `desktop/p2p_node.py`)
- Header shows local `P2P Listener: :port` alongside Tracker connection & latency.
- **View 1 (Feed) & Modals:** When `posts.create`, `posts.update`, or `posts.comments.create` fails with toxicity/self-harm keywords, show structured AI Moderation dialog (and Crisis Support modal with hotlines `111` / `1900 6006` when crisis keywords appear).
- **View 2 (Chat P2P + AI Buddy):**
  - Seeker list shows `⚡ P2P TCP Ready` vs `🛡️ Relay Ready` (no raw IP leakage before match).
  - Active Chat Header shows **P2P Diagnostics Badge** (`🟢 P2P Direct • <peer_ip>:<peer_port>`, `🟡 P2P Relay • RAM-Only`, or `🟢 P2P Direct (Tracker Offline — Chat tiếp tục)`) + **`🛡️ Quét AI`** + **`🚩 Báo cáo vi phạm`** (when `chat_mode == "peer"`) + **`🚪 Rời phòng`**.
  - `chat.p2p_report` dialog collects violation reason + details and sends snapshot of up to 15 messages to Server.

---

## 6. File Layout Summary

```text
D:\DACS4\
├── desktop/
│   ├── p2p_node.py          # NEW: HeliPeerNode (TCP listener, HMAC mutual auth, Direct P2P socket)
│   ├── client_app.py        # UPDATED: P2P Direct vs Relay flow, local Safety Shield, P2P report, Crisis modal
│   ├── client_dialogs.py    # UPDATED: P2P Violation Report dialog & Crisis/AI Moderation dialog helpers
│   ├── server_app.py        # UPDATED: Tracker Peer columns, Direct vs Relay monitor, AI Moderation Audit & P2P reports
│   └── tcp_client.py        # UPDATED: Keep-alive separation so Tracker reconnect doesn't wipe active Direct P2P
├── server/
│   ├── services/
│   │   └── aiModerationService.py  # UPDATED: category, severity, crisis_detected + richer Vietnamese patterns
│   ├── config/db.py                # UPDATED: posts.aiCategory/aiSeverity & postReports.reportType/targetUserId
│   ├── models/
│   │   ├── postModel.py            # UPDATED: save/normalize aiCategory & aiSeverity
│   │   ├── postInteractionModel.py # UPDATED: P2P_CHAT report type & targetUserId resolution
│   │   └── adminInspectorModel.py  # UPDATED: suspend targetUserId cleanly on P2P_CHAT reports
│   └── tcp/
│       ├── server_state.py         # UPDATED: peer endpoint fields, room transport_mode (NEGOTIATING/DIRECT/RELAY), p2p_secret
│       ├── handlers.py             # UPDATED: p2p endpoint exchange, chat.p2p.status, chat.relay.send, chat.p2p_report, AI mod logging
│       └── tcp_server.py           # UPDATED: Admin UI sync for Direct vs Relay rooms
└── database.sql                    # UPDATED: MySQL DDL parity for aiCategory, aiSeverity, reportType, targetUserId
```

---

## 7. Verification Plan

1. **P2P Mutual Auth & Direct TCP Unit Tests (`tests/test_p2p_node.py`):**
   - Two `HeliPeerNode` instances bind to `127.0.0.1:0`, perform HMAC-SHA256 challenge-response handshake, exchange messages (`HELI-TCP/1.0` framing), reject bad HMAC tokens immediately, and handle clean close (`p2p.leave`).
2. **Hybrid P2P End-to-End Integration Tests (`tests/test_hybrid_p2p_e2e.py`):**
   - **Direct P2P + Server Power-Loss Resilience & Resync:** Connect Peer A & Peer B to Tracker (`HeliTcpServer`), match via `chat.request.send`/`respond`, verify `🟢 DIRECT` mode activates cleanly, exchange 1-to-1 messages directly (`0` room messages stored in `server.state.active_rooms[roomId].messages` and `0` rows in `store.json`), **stop the Tracker Server completely (`server.stop()`)** without kicking users to login, assert Peer A & Peer B continue exchanging P2P messages cleanly over TCP without interruption, and verify `chat.p2p.sync` after Tracker restart restores `DIRECT` metadata cleanly.
   - **Hit-and-Run P2P Leave & Tracker Metadata Action:** Verify `p2p.leave` puts Peer B into read-only `peer_closed` state preserving RAM messages long enough to submit `chat.p2p_report` (clearing immediately upon exit/close), and verify `Đóng tín hiệu Tracker` clears Tracker metadata without killing an active `DIRECT` P2P conversation, whereas `suspend_user_and_kick` tears down both Tracker and `HeliPeerNode`.
   - **Relay Fallback Test:** Supply unreachable peer endpoint (`127.0.0.1:<closed_port>`) so `initiator` times out fast and falls back cleanly via `chat.p2p.status("RELAY")` + `chat.relay.send`.
   - **P2P Violation Report & Lockout Test:** Peer A submits `chat.p2p_report` against Peer B with sample messages; verify `postReports` stores `reportType="P2P_CHAT"`, `targetUserId=peer_b`, `postSnapshot`, and Admin `resolve_report_admin(..., suspend_author=True)` suspends Peer B and triggers Active Lockout.
3. **AI Content Moderation Tests (`tests/test_ai_moderation.py`):**
   - Verify toxic posts, toxic comments, and self-harm crisis posts return structured `category`, `severity`, `crisis_detected`, persist `aiCategory`/`aiSeverity` and `serverAuditLogs` (`AI_MOD_*` / `AI_COMMENT_REJECTED`), and surface crisis hotlines (`111`, `1900 6006`).
4. **Full Regression Suite (`pytest -v`):** All existing 19 tests + new tests pass with exit code 0, plus Desktop smoke tests for `HeliServerApp` and `HeliClientApp`.

---

## 8. Open for Builder Judgment
- Exact timing constants for P2P dial attempts across multi-candidate endpoints within the `2.5s` total budget (`connect_timeout` split vs concurrent/sequential attempt).
- Exact `tkinter` widget structure for the Crisis hotline dialog, P2P report modal, and Direct-vs-Relay status cards inside `desktop/server_app.py` and `desktop/client_app.py`.
- Exact Vietnamese toxic/crisis keyword extensions inside `server/services/aiModerationService.py` beyond the baseline set while preserving all existing test behaviors.
