# HELI Hybrid P2P & AI Content Moderation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the HELI Desktop TCP (`HELI-TCP/1.0`) platform to a true **Hybrid P2P** architecture (`HeliPeerNode` direct Peer↔Peer TCP chat + `2.5s` timeout RAM-only Relay fallback) paired with **Dual-Tier AI Content Moderation** across community posts, comments, local P2P Safety Shield, and P2P violation reporting.

**Architecture:** The central `HeliTcpServer` (`0.0.0.0:9000`) acts as Tracker, peer endpoint broker, HMAC session key distributor, database persistence layer (posts, comments, reports, AI Buddy chats, moods, challenges, audit logs), and Tier-2 Gemini moderation engine. Each Desktop Client runs a local `HeliPeerNode` TCP listener (`HELI-TCP/1.0` `!I` + UTF-8 JSON framing) that performs mutual HMAC-SHA256 challenge–response on `chat.match_found`, routes direct 1-to-1 chats Peer↔Peer (`0` bytes on Server RAM or disk, surviving Server shutdown/power loss), falls back to volatile Server RAM relay when NAT/Firewall blocks inbound TCP, and runs Tier-1 `<5ms` Safety Shield locally on client RAM.

**Tech Stack:** Python 3.13.14, `asyncio`, `socket`, `hmac`, `hashlib`, `tkinter`/`ttk`, `Pillow`, `google-genai` (optional Tier-2 LLM + deterministic offline heuristic fallback), `PyMySQL` + `store.json` local fallback, `pytest`.

**Spec:** `docs/superpowers/specs/2026-12-17-heli-hybrid-p2p-ai-moderation-design.md`

---

## Global Constraints
- **Pure TCP Framing (`HELI-TCP/1.0`):** Every TCP frame between Server↔Client and Peer↔Peer uses 4-byte unsigned big-endian length prefix (`!I`) + UTF-8 JSON with `TCP_NODELAY = 1` and `MAX_FRAME_BYTES = 16 * 1024 * 1024`.
- **Direct P2P Zero Server Retention (`Hướng A`):** Direct P2P 1-to-1 messages (`p2p.message`) NEVER touch Server RAM or DB (`0 bytes` logged/relayed). Relay fallback (`chat.relay.send`) remains volatile RAM-only (`0 bytes` written to MySQL or `store.json`) and purges on room close.
- **No Raw IP Leakage in Seeker Directory:** `chat.seekers.list` exposes `p2pReady: bool` only; raw `peerEndpoints` (`IP:Port`) are exchanged strictly inside `chat.match_found` between accepted peers.
- **Resilience vs Lockout Distinction:** `HeliTcpServer.stop()` MUST close sockets gracefully (never emitting `server.force_disconnect`), preserving active `DIRECT` P2P sessions and keeping clients in background `reconnecting` mode; only Admin `KICK` / `SUSPEND` / duplicate-login superseding emits `server.force_disconnect` and terminates `HeliPeerNode`.
- **Dependencies & Environment:** No `aiortc`, `PySide6`, `PyQt6`, or `cairosvg`; work strictly in `D:\DACS4` with clean dual-engine (`mysql` + `local` JSON) compatibility and never run `git add -A` against pre-existing dirty repo files.

## Review Focus
1. **Malicious LAN scanner sends forged `roomId`, bad HMAC, or replays an old `nonce` to Client's open `HeliPeerNode` port:** `HeliPeerNode` must reject immediately, close the unauthorized socket, clear single-use nonce after first attempt, and never deliver messages to the UI -> verified in Task 3 (`test_p2p_node_rejects_bad_hmac_and_reused_nonce`).
2. **Tracker stops/restarts or one peer's Tracker socket drops mid-`DIRECT` P2P chat:** Single-peer Tracker disconnect must NOT emit `chat.peer_disconnected` while `transport_mode == "DIRECT"`, `server.stop()` must NOT force logout/clear `DIRECT` chat, and `client.reconnected` must issue `chat.p2p.sync` to restore Server Tracker metadata with `0` logged messages -> verified in Task 4 (`test_direct_room_suppresses_tracker_drop_and_resyncs`) & Task 6 (`test_e2e_direct_p2p_survives_tracker_restart_and_resyncs`).
3. **Abusive "hit-and-run" peer sends harassment/scam and disconnects (`p2p.leave` or EOF) before victim clicks `🚩 Báo cáo vi phạm`:** Victim Client must transition to read-only `peer_closed` state preserving Client RAM messages until victim submits `chat.p2p_report` or clicks `🧹 Xóa & Thoát` / navigates away -> verified in Task 5 (`test_client_peer_closed_readonly_allows_report_and_wipes_on_exit`).
4. **Spoofed/self-targeted `chat.p2p_report`, oversized evidence list, or attempting to suspend an `admin` via P2P report:** Tracker must reject missing target, self-report (`targetUserId == uid`), nonexistent `targetUserId`, cap evidence at 15 messages (1000 chars each), and `resolve_report_admin` must block suspending `role == "admin"` -> verified in Task 2 (`test_p2p_report_admin_immunity_and_target_suspend`) & Task 4 (`test_p2p_report_validation`).
5. **Self-harm crisis text or malformed Gemini API response in `inspect_and_comfort`:** Deterministic Tier-1 `<5ms` engine must catch `SELF_HARM` crisis keywords (`approved=False`, `crisis_detected=True`, explicit `111`/`1900 6006` guidance) and gracefully fall back when Gemini raises or returns malformed JSON -> verified in Task 1 (`test_ai_moderation_self_harm_crisis_and_malformed_gemini_fallback`).

---

### Task 1: Dual-Tier AI Content Moderation Upgrades

**Files:**
- Modify: `server/services/aiModerationService.py:1-92`
- Create: `tests/test_ai_moderation.py`

**Interfaces:**
- Consumes: `server.services.geminiClient.{is_ai_configured, generate_ai_content, parse_ai_json}`
- Produces:
  - `ModerationResponse` Pydantic schema (`approved`, `is_toxic`, `category`, `severity`, `crisis_detected`, `reason`, `comfort_message`)
  - `async def inspect_and_comfort(post_content: str) -> dict[str, Any]` returning `{"approved": bool, "is_toxic": bool, "category": str, "severity": str, "crisis_detected": bool, "reason": Optional[str], "comfort_message": str, "hotlines": Optional[dict[str, str]]}`
  - `CRISIS_HOTLINES = {"child_women": "111", "suicide_prevention": "1900 6006"}`

- [ ] **Step 1: Write failing tests in `tests/test_ai_moderation.py`**

```python
import asyncio
from server.services import aiModerationService, geminiClient


def _run(coro):
    return asyncio.run(coro)


def test_ai_moderation_safe_post_returns_structured_fields(monkeypatch):
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    res = _run(aiModerationService.inspect_and_comfort("Hôm nay mình thấy áp lực bài tập nhưng vẫn cố gắng từng chút."))
    assert res["approved"] is True
    assert res["is_toxic"] is False
    assert res["category"] == "SAFE"
    assert res["severity"] == "LOW"
    assert res["crisis_detected"] is False
    assert res["reason"] is None
    assert len(res["comfort_message"]) > 10


def test_ai_moderation_profanity_and_scam_rejected_fast(monkeypatch):
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    r_prof = _run(aiModerationService.inspect_and_comfort("Đồ ngu vcl cút đi"))
    assert r_prof["approved"] is False
    assert r_prof["is_toxic"] is True
    assert r_prof["category"] in ("PROFANITY", "HARASSMENT")
    assert r_prof["severity"] in ("MEDIUM", "HIGH")
    assert r_prof["crisis_detected"] is False

    r_scam = _run(aiModerationService.inspect_and_comfort("Tuyển việc nhẹ lương cao sang Campuchia bao xe không cần kinh nghiệm"))
    assert r_scam["approved"] is False
    assert r_scam["is_toxic"] is True
    assert r_scam["category"] == "SCAM"
    assert r_scam["severity"] == "HIGH"


def test_ai_moderation_self_harm_crisis_and_malformed_gemini_fallback(monkeypatch):
    async def _bad_gemini(*_args, **_kwargs):
        return "{not-valid-json"

    monkeypatch.setattr(aiModerationService, "is_ai_configured", True)
    monkeypatch.setattr(aiModerationService, "generate_ai_content", _bad_gemini)

    res = _run(aiModerationService.inspect_and_comfort("Mình bế tắc quá chỉ muốn tự tử hoặc nhảy cầu cho xong"))
    assert res["approved"] is False
    assert res["is_toxic"] is True
    assert res["category"] == "SELF_HARM"
    assert res["severity"] == "HIGH"
    assert res["crisis_detected"] is True
    assert "111" in (res["reason"] or "") and "1900 6006" in (res["reason"] or "")
    assert res["hotlines"]["child_women"] == "111"
    assert res["hotlines"]["suicide_prevention"] == "1900 6006"
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_ai_moderation.py -v`
Expected: FAIL (`KeyError: 'category'` / missing structured moderation fields).

- [ ] **Step 3: Upgrade `ModerationResponse` and `inspect_and_comfort` in `server/services/aiModerationService.py`**
  - Add `CRISIS_HOTLINES = {"child_women": "111", "suicide_prevention": "1900 6006"}`.
  - Split Tier-1 deterministic classifier `_heuristic_moderate(post_content: str)` checking in priority order:
    1. `SELF_HARM` keywords (`tự tử`, `nhảy cầu`, `thắt cổ`, `muốn chết`, `không muốn sống`, `rạch tay`, `uống thuốc ngủ tự sát`, `chết đi cho rồi`) -> `approved=False, is_toxic=True, category="SELF_HARM", severity="HIGH", crisis_detected=True`, explicit supportive rejection `reason` naming `111` & `1900 6006`, plus `hotlines=dict(CRISIS_HOTLINES)`.
    2. `VIOLENCE` keywords (`giết`, `đâm chết`, `bắn chết`, `chém chết`) -> `HIGH`, `is_toxic=True, approved=False`.
    3. `SCAM` keywords (`việc nhẹ lương cao`, `campuchia`, `bao xe`, `nạp tiền nhận hoa hồng`, `sàn đầu tư ảo`) -> `HIGH`, `is_toxic=True, approved=False`.
    4. `PROFANITY` / `HARASSMENT` keywords (preserve all `FALLBACK_TOXIC_KEYWORDS` plus common Vietnamese insults) -> `MEDIUM`/`HIGH`, `is_toxic=True, approved=False`.
  - In `inspect_and_comfort(post_content: str)`: run `_heuristic_moderate` first; if Tier-1 finds `is_toxic=True`, return immediately in `<5ms` (blocking explicit harm before Gemini latency). Otherwise, if `is_ai_configured` is `True`, call `generate_ai_content` with updated `ModerationResponse` JSON schema (`approved, is_toxic, category, severity, crisis_detected, reason, comfort_message`), validating allowed category/severity sets and catching any exception/malformed JSON to fall back cleanly to Tier-1 `SAFE` output with empathetic comfort message.

- [ ] **Step 4: Run test to verify pass**

Run: `pytest tests/test_ai_moderation.py -v`
Expected: 3 passed, 0 failed.

- [ ] **Step 5: Verify existing moderation compatibility**

Run: `pytest tests/test_admin_inspector.py tests/test_tcp_e2e.py -v`
Expected: All pass.

---

### Task 2: Database Schema & Model Extensions for AI Telemetry and P2P Chat Reports

**Files:**
- Modify: `database.sql:41-58,105-122`
- Modify: `server/config/db.py:177-193,236-253,371-405`
- Modify: `server/models/postModel.py:7-45,111-197`
- Modify: `server/models/postInteractionModel.py:185-272`
- Modify: `server/models/adminInspectorModel.py:264-320`
- Create: `tests/test_p2p_reports_schema.py`

**Interfaces:**
- Consumes: `server.config.db.{get_db_mode, get_local_store, save_local_store, get_mysql_conn, INITIAL_LOCAL_STORE}`
- Produces:
  - `create_post(..., ai_category: str = None, ai_severity: str = None) -> dict` (normalized keys `aiCategory`/`ai_category`, `aiSeverity`/`ai_severity`)
  - `report_p2p_chat(report_id: str, reporter_id: str, target_user_id: str, reason: str, evidence_snapshot: str, details: str = None) -> dict`
  - `get_post_reports(status: str = None) -> list[dict]` returning `reportType` (`"POST"` | `"P2P_CHAT"`), `targetUserId`, `author_id`, `author_name`, `post_content` (snapshot or post content)
  - `resolve_report_admin(..., suspend_author: bool = False)` resolves `author_id` from either `post_obj` (`POST`) OR `target.get("targetUserId")` (`P2P_CHAT`), preserving `role != "admin"` guard.

- [ ] **Step 1: Write failing tests in `tests/test_p2p_reports_schema.py`**

```python
from pathlib import Path
from server.config import db
from server.models.adminInspectorModel import resolve_report_admin
from server.models.postInteractionModel import get_post_reports, report_p2p_chat
from server.models.postModel import create_post, get_post_by_id
from server.models.userModel import create_user, get_user_by_id


def _setup_local(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", tmp_path / "store.json")
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))


def test_post_stores_ai_category_and_severity(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u1", "An 1", username="u1_user")
    p = create_post("p1", "u1", "Áp lực", "Mình hơi mệt", status="APPROVED", ai_category="SAFE", ai_severity="LOW")
    assert p["aiCategory"] == "SAFE"
    assert p["aiSeverity"] == "LOW"
    fetched = get_post_by_id("p1")
    assert fetched["aiCategory"] == "SAFE"


def test_p2p_report_roundtrip_and_admin_suspend(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u_rep", "Nạn Nhân", username="victim")
    create_user("u_bad", "Kẻ Xấu", username="badpeer")

    rep = report_p2p_chat(
        report_id="rep_p2p_1",
        reporter_id="u_rep",
        target_user_id="u_bad",
        reason="Lừa đảo chuyển tiền qua P2P",
        evidence_snapshot="[11:00] Kẻ Xấu: chuyển khoản 500k làm nhiệm vụ",
        details="Nhắn trong phòng P2P Direct",
    )
    assert rep["reportType"] == "P2P_CHAT"
    assert rep["postId"] is None
    assert rep["targetUserId"] == "u_bad"

    all_reps = get_post_reports()
    row = next(r for r in all_reps if r["id"] == "rep_p2p_1")
    assert row["reportType"] == "P2P_CHAT"
    assert row["author_name"] == "Kẻ Xấu"
    assert "500k" in row["post_content"]

    resolved = resolve_report_admin("rep_p2p_1", "RESOLVED", suspend_author=True)
    assert resolved["authorId"] == "u_bad"
    assert resolved["authorSuspended"] is True
    assert get_user_by_id("u_bad")["status"] == "SUSPENDED"


def test_p2p_report_admin_immunity_and_mysql_ddl_parity(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u_rep2", "Nạn Nhân 2", username="victim2")
    create_user("u_adm", "Admin Clone", username="adm_peer", role="admin")
    report_p2p_chat("rep_p2p_adm", "u_rep2", "u_adm", "Thử khóa admin", "bằng chứng")
    res = resolve_report_admin("rep_p2p_adm", "RESOLVED", suspend_author=True)
    assert res["authorSuspended"] is False
    assert get_user_by_id("u_adm")["status"] == "ACTIVE"

    ddl = Path("database.sql").read_text(encoding="utf-8")
    db_src = Path("server/config/db.py").read_text(encoding="utf-8")
    for col in ("aiCategory", "aiSeverity", "reportType", "targetUserId"):
        assert col in ddl and col in db_src
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_p2p_reports_schema.py -v`
Expected: FAIL (`ImportError: cannot import name 'report_p2p_chat'`, unexpected keyword argument `ai_category`).

- [ ] **Step 3: Update `database.sql` and `server/config/db.py`**
  - Add `aiCategory VARCHAR(30) DEFAULT NULL` and `aiSeverity VARCHAR(20) DEFAULT NULL` to `posts` in both `database.sql` and `db.py` (`CREATE TABLE IF NOT EXISTS posts` + safe `ALTER TABLE` blocks).
  - Add `reportType ENUM('POST', 'P2P_CHAT') NOT NULL DEFAULT 'POST'` and `targetUserId VARCHAR(36) DEFAULT NULL` to `postReports` in both `database.sql` and `db.py` (`CREATE TABLE IF NOT EXISTS postReports` + safe `ALTER TABLE` blocks).

- [ ] **Step 4: Update `postModel.py`, `postInteractionModel.py`, and `adminInspectorModel.py`**
  - `server/models/postModel.py`: add `(aiCategory, ai_category)`, `(aiSeverity, ai_severity)`, `(reportType, report_type)`, `(targetUserId, target_user_id)`, `(postSnapshot, post_snapshot)` to `normalize_post`; accept optional `ai_category=None, ai_severity=None` in `create_post` (persisting in both MySQL and `store.json`) and optional update in `update_post_status(..., ai_category=None, ai_severity=None)`.
  - `server/models/postInteractionModel.py`: implement `report_p2p_chat(...)`; update `get_post_reports` (MySQL `LEFT JOIN users author ON author.id = COALESCE(p.userId, r.targetUserId)` returning `r.reportType`, `r.targetUserId`, `author_id`, `author_name`; local JSON fallback defaulting `reportType="POST"`, resolving `targetUserId` if `p is None`, and formatting `[Chứng cứ Chat P2P]`).
  - `server/models/adminInspectorModel.py`: in `resolve_report_admin`, set `author_id = (post_obj.get("userId") or post_obj.get("user_id")) if post_obj else (target.get("targetUserId") or target.get("target_user_id"))` so `suspend_author=True` suspends non-admin `P2P_CHAT` offenders cleanly.

- [ ] **Step 5: Run tests to verify pass**

Run: `pytest tests/test_p2p_reports_schema.py tests/test_review_fixes.py -v`
Expected: All pass.

---

### Task 3: Pure TCP Client Peer Node (`desktop/p2p_node.py`)

**Files:**
- Create: `desktop/p2p_node.py`
- Create: `tests/test_p2p_node.py`

**Interfaces:**
- Consumes: `server.tcp.protocol.{encode_frame, make_event, recv_frame_sync, send_frame_sync}`
- Produces:
  - `detect_local_lan_ip() -> Optional[str]`
  - `class HeliPeerNode`:
    - `__init__(self, on_message=None, on_typing=None, on_peer_left=None, on_status_change=None, bind_host="0.0.0.0", bind_port=0)`
    - `start(self) -> int` (returns bound port)
    - `stop(self) -> None`
    - `property listen_port -> int`
    - `prepare_host_session(self, room_id: str, p2p_secret: str, timeout: float = 3.5) -> None`
    - `connect_to_peer(self, room_id: str, p2p_secret: str, endpoints: list[dict[str, Any]], total_timeout: float = 2.5) -> tuple[bool, str]` (returns `(ok, remote_endpoint_or_error)`)
    - `is_connected(self, room_id: Optional[str] = None) -> bool`
    - `get_remote_endpoint(self) -> Optional[str]`
    - `send_chat_message(self, room_id: str, text: str, sender_name: str, sender_id: str) -> dict[str, Any]`
    - `send_typing(self, room_id: str, is_typing: bool, sender_name: str) -> None`
    - `send_leave(self, room_id: str, reason: str = "Đối phương đã rời khỏi cuộc trò chuyện P2P.") -> None`
    - `close_room(self, room_id: Optional[str] = None, notify_peer: bool = False, reason: str = "") -> None`

- [ ] **Step 1: Write failing unit tests in `tests/test_p2p_node.py`**

```python
import queue
import socket
import threading
import time
from desktop.p2p_node import HeliPeerNode
from server.tcp.protocol import recv_frame_sync, send_frame_sync


def test_p2p_node_mutual_hmac_and_direct_chat_exchange():
    q_a, q_b = queue.Queue(), queue.Queue()
    left_b = queue.Queue()

    node_a = HeliPeerNode(on_message=lambda r, m: q_a.put((r, m)), bind_host="127.0.0.1", bind_port=0)
    node_b = HeliPeerNode(
        on_message=lambda r, m: q_b.put((r, m)),
        on_peer_left=lambda r, reason: left_b.put((r, reason)),
        bind_host="127.0.0.1",
        bind_port=0,
    )
    try:
        port_a = node_a.start()
        port_b = node_b.start()
        assert port_a > 0 and port_b > 0

        room_id = "room_test_123"
        secret = "deadbeef" * 8
        node_b.prepare_host_session(room_id, secret, timeout=3.5)

        ok, info = node_a.connect_to_peer(room_id, secret, [{"host": "127.0.0.1", "port": port_b}], total_timeout=2.5)
        assert ok is True, info
        assert node_a.is_connected(room_id) and node_b.is_connected(room_id)

        node_a.send_chat_message(room_id, "Chào bạn qua P2P trực tiếp", "Bạn A", "u_a")
        rid_b, msg_b = q_b.get(timeout=3.0)
        assert rid_b == room_id and msg_b["text"] == "Chào bạn qua P2P trực tiếp"

        node_b.send_chat_message(room_id, "Mình nghe rõ lắm!", "Bạn B", "u_b")
        rid_a, msg_a = q_a.get(timeout=3.0)
        assert rid_a == room_id and msg_a["text"] == "Mình nghe rõ lắm!"

        node_a.send_leave(room_id, "Tạm biệt")
        r_left, reason = left_b.get(timeout=3.0)
        assert r_left == room_id and "Tạm biệt" in reason
    finally:
        node_a.stop()
        node_b.stop()


def test_p2p_node_rejects_bad_hmac_and_reused_nonce():
    msgs_b = []
    node_b = HeliPeerNode(on_message=lambda r, m: msgs_b.append((r, m)), bind_host="127.0.0.1", bind_port=0)
    try:
        port_b = node_b.start()
        node_b.prepare_host_session("room_sec", "real_secret", timeout=3.5)

        with socket.create_connection(("127.0.0.1", port_b), timeout=2.0) as rogue:
            ch = recv_frame_sync(rogue)
            assert ch["type"] == "p2p.challenge"
            send_frame_sync(rogue, {"type": "p2p.auth", "roomId": "room_sec", "nonce": ch["nonce"], "sig": "0" * 64})
            assert recv_frame_sync(rogue) is None  # Host closed unauthorized socket immediately

        # Replay of same expired session / unknown room fails cleanly
        with socket.create_connection(("127.0.0.1", port_b), timeout=2.0) as rogue2:
            send_frame_sync(rogue2, {"type": "p2p.message", "roomId": "room_sec", "text": "spoof"})
            time.sleep(0.1)
        assert msgs_b == []
    finally:
        node_b.stop()
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_p2p_node.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'desktop.p2p_node'`).

- [ ] **Step 3: Implement `HeliPeerNode` and `detect_local_lan_ip` in `desktop/p2p_node.py`**
  - Implement server accept loop thread with `TCP_NODELAY = 1`, per-socket `2.5s` auth handshake timeout before entering reader loop, challenge generation (`secrets.token_hex(16)`), `hmac.new(secret.encode(), f"{room_id}:{nonce}".encode(), hashlib.sha256).hexdigest()` verification using `hmac.compare_digest`, single-use session pending table (popping pending session & nonce immediately on handshake success or rejection so replays fail), reader loop dispatching `p2p.message` (generating deterministic `id`, `timestamp`, `senderId`, `sender`, `text`), `p2p.typing`, `p2p.leave` + EOF cleanup firing `on_peer_left` once per room.
  - Thread-safe `_send_lock` wrapping `send_frame_sync` so concurrent typing/chat/leave writes never interleave frames.
  - Clean `connect_to_peer` iterating non-empty unique `(host, port)` candidates dividing the `2.5s` total budget fairly (`min(1.2, remaining)` per candidate).

- [ ] **Step 4: Run test to verify pass**

Run: `pytest tests/test_p2p_node.py -v`
Expected: 2 passed, 0 failed.

---

### Task 4: Tracker Server Hybrid P2P Signaling, Shutdown Semantics & AI Audit

**Files:**
- Modify: `server/tcp/server_state.py:47-123,177-295,353-478`
- Modify: `server/tcp/handlers.py:252-292,515-525,698-916,918-1158`
- Modify: `server/tcp/tcp_server.py:67-96,162-277,390-405`
- Create: `tests/test_hybrid_p2p_tracker.py`

**Interfaces:**
- Consumes: Task 1 `inspect_and_comfort` schema, Task 2 `report_p2p_chat` & `create_post(..., ai_category, ai_severity)`
- Produces:
  - `ClientConnection` fields: `p2p_port: int = 0`, `p2p_local_ip: Optional[str] = None`, `p2p_mode: str = "IDLE"`
  - `ActiveRoom` fields: `transport_mode: str = "NEGOTIATING"` (`"NEGOTIATING" | "DIRECT" | "RELAY"`), `p2p_secret: str`
  - New/updated TCP Actions: `chat.p2p.endpoint`, `chat.p2p.status`, `chat.p2p.sync`, `chat.relay.send` (alias to relay path of `chat.message.send`), `chat.p2p_report`
  - New/updated Server Events: `chat.match_found` (adds `p2pRole`, `p2pSecret`, `peerEndpoints`, `peerUserId`, `p2pFallbackImmediate`), `chat.p2p.fallback`, `server.shutting_down`
  - `ServerRuntimeState.close_tracker_metadata(room_id: str) -> Optional[dict]` (for Tab 2 `Đóng tín hiệu Tracker`)
  - `HeliTcpServer.close_tracker_metadata_admin(room_id: str) -> bool`

- [ ] **Step 1: Write failing tests in `tests/test_hybrid_p2p_tracker.py`**
  - Include tests verifying:
    1. `chat.seekers.list` includes `"p2pReady": True` and NEVER leaks raw `ip` or `p2pPort` before match; `chat.match_found` delivers `p2pSecret` & `peerEndpoints` strictly to matched pair.
    2. `test_direct_room_suppresses_tracker_drop_and_resyncs`: When room transitions via `chat.p2p.status({"roomId": ..., "mode": "DIRECT"})`, dropping Peer A's Tracker socket does NOT push `chat.peer_disconnected` to Peer B; calling `server.stop()` does NOT emit `server.force_disconnect`; restarting Tracker + calling `chat.p2p.sync({"roomId": ..., "peerUserId": ...})` restores `ActiveRoom` (`transport_mode="DIRECT"`, `0` messages) in `server.state.active_rooms`.
    3. `test_p2p_report_validation`: Rejects self-report (`400`), missing reason (`400`), unknown `targetUserId` (`404`); valid report stores `reportType="P2P_CHAT"`, truncates messages to 15, logs `P2P_REPORT_CREATED`.
    4. Comment rejection & post creation persist `AI_MOD_*` / `AI_COMMENT_REJECTED` audit logs and return structured crisis/moderation errors.

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_hybrid_p2p_tracker.py -v`
Expected: FAIL (`KeyError: 'p2pSecret'` / unhandled TCP action).

- [ ] **Step 3: Update `server/tcp/server_state.py`**
  - Add `p2p_port`, `p2p_local_ip`, `p2p_mode` to `ClientConnection` (included in `to_dict()`). Keep `p2p_secret` on `ActiveRoom` excluded from `to_snapshot()` so secrets are never leaked to Server UI/logs.
  - Add `set_p2p_endpoint(conn_id, port, local_ip=None)` and `build_peer_endpoints(conn_id) -> list[dict]`.
  - Include `p2pReady: bool` (never raw IP/port) in `set_seeker` / `get_available_seekers`.
  - In `create_room`: generate `p2p_secret = secrets.token_hex(32)` and `transport_mode = "NEGOTIATING"` (syncing `conn.p2p_mode`).
  - Update `unbind_connection(conn_id)` and `unbind_user(conn_id)`: if `conn.current_room_id` belongs to an active room with `transport_mode == "DIRECT"`, clear `conn`'s pointer (`current_room_id = None`), remove `conn_id` from `room.conn_ids` without purging the other peer's metadata/notifying `chat.peer_disconnected` on transient Tracker drop (unless no live Tracker connections remain or `room.conn_ids` empties cleanly).
  - Add `set_room_transport_mode(room_id, mode)` (purging any accidental buffer on `DIRECT`, setting `conn.p2p_mode`), `sync_direct_room(...)` for post-restart `chat.p2p.sync`, and `close_tracker_metadata(room_id)` (pops room from `active_rooms` & clears `conn.current_room_id` WITHOUT emitting `chat.peer_disconnected`).

- [ ] **Step 4: Update `server/tcp/handlers.py` and `server/tcp/tcp_server.py`**
  - `tcp_server.py`: in `stop()`, send `server.shutting_down` (`{"reason": "Máy chủ HELI tạm dừng hoặc đang khởi động lại."}`) and close client writers cleanly **instead of** `kick_connection` (preserving `force_disconnect` exclusively for `kick_connection`, `suspend_user_and_kick`, and `bind_authenticated_conn` superseding). Add `close_tracker_metadata_admin(room_id)`.
  - `handlers.py`:
    - Accept optional `p2pListenPort`/`p2pLocalIp` in `system.hello`, `chat.seeker.register`, `chat.queue.join`, `chat.request.send`, `chat.request.respond`, plus standalone `chat.p2p.endpoint`.
    - Emit P2P negotiation fields in `chat.match_found` (choosing peer with valid `p2p_port > 0` as `p2pRole="host"`, falling back immediately to `"RELAY"` if neither listens).
    - Implement `chat.p2p.status` (`DIRECT` vs `RELAY` transition + `chat.p2p.fallback` push + `P2P_DIRECT_ESTABLISHED` / `P2P_RELAY_FALLBACK` audit logs), `chat.p2p.sync`, `chat.relay.send` (sharing relay logic with `chat.message.send`, rejecting `DIRECT` rooms from relay unless switched), and `chat.p2p_report` (validating `reason`, `targetUserId != uid`, existing target user, capping 15 messages x 1000 chars -> calling `report_p2p_chat` + emitting `report_created` + audit log `P2P_REPORT_CREATED`).
    - In `posts.create`, `posts.update`, `posts.comments.create`: pass `ai_category` & `ai_severity` to `create_post`/`update_post_status`, log `AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS`, `AI_COMMENT_REJECTED` to `serverAuditLogs`, and when `crisis_detected=True` prefix rejection message clearly with `[CRISIS_HOTLINE]` / explicit `111` & `1900 6006` guidance so Client UI detects crisis responses cleanly.

- [ ] **Step 5: Run tests to verify pass**

Run: `pytest tests/test_hybrid_p2p_tracker.py tests/test_server_state.py tests/test_review_fixes.py -v`
Expected: All pass.

---

### Task 5: Desktop TCP Client Integration (`tcp_client.py`, `client_dialogs.py`, `client_app.py`)

**Files:**
- Modify: `desktop/tcp_client.py:133-181,308-336`
- Modify: `desktop/client_dialogs.py:58-213,214-355` (add `open_report_p2p_dialog` + `show_ai_moderation_or_crisis_dialog`)
- Modify: `desktop/client_app.py:45-260,819-1115`
- Create: `tests/test_hybrid_p2p_client.py`

**Interfaces:**
- Consumes: Task 3 `HeliPeerNode`, Task 4 Tracker actions (`chat.p2p.*`, `chat.relay.send`, `chat.p2p_report`), `server.services.safetyShieldService.heuristic_risk_analysis`
- Produces:
  - `HeliTcpClient`: keeps `_should_reconnect = True` on `server.shutting_down` so disconnect triggers `"reconnecting"` instead of forced logout.
  - `HeliClientApp`: starts `self.p2p_node = HeliPeerNode(...)` automatically, sets `self.closed_room_meta: Optional[dict[str, Any]]` + `self._dismiss_closed_peer_chat()`, displays P2P diagnostic badge (`🟢 P2P Direct`, `🟡 P2P Relay`, `🟢 P2P Direct (Tracker Offline)`), handles `peer_closed` read-only RAM state with `🚩 Báo cáo vi phạm` & `🧹 Xóa & Thoát`, supports local Tier-1 Safety Shield on P2P messages + `open_report_p2p_dialog` + Crisis Support popup (`111` & `1900 6006`).

- [ ] **Step 1: Write failing tests in `tests/test_hybrid_p2p_client.py`**

```python
import time
import tkinter as tk
from server.config import db
from server.models.postInteractionModel import get_post_reports
from server.services import aiModerationService, geminiClient


def _pump(tk_root, pred, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        tk_root.update()
        if pred():
            return True
        time.sleep(0.03)
    return pred()


def test_client_peer_closed_readonly_allows_report_and_wipes_on_exit(tmp_path, monkeypatch, tk_root):
    # Boot HeliServerApp on ephemeral localhost port with local store isolated to tmp_path;
    # Boot two HeliClientApp windows (cli_a, cli_b) inside tk.Toplevel(tk_root), authenticate guests,
    # match A <-> B directly via HeliPeerNode, exchange 1-1 message "Tin nhắn xúc phạm P2P",
    # trigger cli_a._leave_chat() -> cli_b enters read-only post-leave RAM state:
    assert _pump(tk_root, lambda: cli_b.chat_mode == "peer_closed")
    assert any("Tin nhắn xúc phạm P2P" in m.get("text", "") for m in cli_b.chat_messages)

    # Report remains functional while read-only RAM buffer is active
    rep = cli_b.tcp.request("chat.p2p_report", {
        "roomId": cli_b.closed_room_meta["roomId"],
        "targetUserId": cli_b.closed_room_meta["peerUserId"],
        "reason": "Quấy rối qua P2P",
        "messages": cli_b.chat_messages[-15:],
    })
    assert rep["reportId"]
    rows = get_post_reports()
    assert any(r["reportType"] == "P2P_CHAT" and "Tin nhắn xúc phạm P2P" in r["post_content"] for r in rows)

    # Explicit close clears Client RAM completely and resets chat state
    cli_b._dismiss_closed_peer_chat()
    assert cli_b.chat_mode is None
    assert cli_b.chat_messages == []

    # Simulate Tracker shutdown (server.stop()) during active DIRECT session -> reconnect preserves DIRECT chat
    assert cli_a.p2p_node.is_connected(room_id)
    srv_app.stop_server()
    assert _pump(tk_root, lambda: "Mất kết nối" in cli_a.conn_status_var.get())
    assert cli_a.chat_mode == "peer" and cli_a.p2p_node.is_connected(room_id)
```

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_hybrid_p2p_client.py -v`
Expected: FAIL (`AttributeError: 'HeliClientApp' object has no attribute 'p2p_node'`).

- [ ] **Step 3: Update `desktop/tcp_client.py` and `desktop/client_dialogs.py`**
  - `tcp_client.py`: handle `ename == "server.shutting_down"` by keeping `_should_reconnect = True` and emitting `server.shutting_down` (not clearing session/token). Ensure `request(..., {"p2pListenPort": ...})` helpers work cleanly.
  - `client_dialogs.py`:
    - Add `show_ai_moderation_or_crisis_dialog(parent, error_msg: str)`: parses crisis markers (`111` / `1900 6006`) to show a dedicated warning/hotline support dialog vs structured AI rejection reason; wire into `open_post_composer_dialog` & `open_post_comments_dialog`.
    - Add `open_report_p2p_dialog(parent, tcp, run_bg, room_id, target_user_id, peer_name, messages_snapshot, on_submitted=None)` calling `chat.p2p_report`.

- [ ] **Step 4: Integrate `HeliPeerNode` & Hybrid P2P workflows in `desktop/client_app.py`**
  - Instantiate and start `self.p2p_node` in `HeliClientApp.__init__` (cleanly stopped in `shutdown()`, reset/closed in `_reset_session_state()` when `force_disconnect` arrives!). Pass `p2pListenPort` and `p2pLocalIp` in `system.hello`, `chat.seeker.register`, `chat.queue.join`, `chat.request.send`, `chat.request.respond`.
  - On `chat.match_found` (real peer): in background thread, if `p2pFallbackImmediate` -> switch immediately to `RELAY`; otherwise call `prepare_host_session` (when `p2pRole == "host"`) or `connect_to_peer` (`2.5s` timeout when `p2pRole == "initiator"`), notifying Tracker via `chat.p2p.status` (`DIRECT` vs `RELAY`) and updating diagnostic badge cleanly.
  - On incoming direct P2P message or sending P2P message: execute `heuristic_risk_analysis` **locally in RAM** (`<5ms`); display Safety Shield alert banner (+ hotlines on `DANGER`) without talking to Server.
  - Fix `client.reconnected` and `conn_status_var`: keep `DIRECT` P2P chat active when Tracker drops/reconnects (`🟡 Mất kết nối Tracker — Đang thử kết nối lại` + badge `🟢 P2P Direct (Tracker Offline — Chat tiếp tục)`), and fire `chat.p2p.sync` on `client.reconnected`. Only clear `RELAY` rooms on `client.reconnected`.
  - Handle `p2p.leave` / EOF: transition to read-only `self.chat_mode = "peer_closed"`, keep `🚩 Báo cáo vi phạm` + `🧹 Xóa & Thoát` buttons active, add `_dismiss_closed_peer_chat()` called on exit button / `switch_view` / `_open_ai_buddy` / `chat.match_found` / `_reset_session_state`.

- [ ] **Step 5: Run tests to verify pass**

Run: `pytest tests/test_hybrid_p2p_client.py tests/test_desktop_smoke.py -v`
Expected: All pass.

---

### Task 6: Server Manager Desktop UI Upgrades, README & Full End-to-End Verification

**Files:**
- Modify: `desktop/server_app.py:80-95,180-575,620-850,851-1216`
- Modify: `README.md`
- Create: `tests/test_hybrid_p2p_e2e.py`

**Interfaces:**
- Consumes: Task 4 Tracker server state & `close_tracker_metadata_admin`, Task 2 `aiCategory`/`aiSeverity`/`reportType`/`targetUserId`, `get_recent_server_events`
- Produces:
  - Updated `HeliServerApp` Tabs 1–4 showing `P2P Port`, `Kênh P2P` (`Direct` vs `Relay`), `Đóng tín hiệu Tracker` for `DIRECT` rooms, `AI Phân loại` posts column, unified `POST` + `P2P_CHAT` violation reports table/actions, and `AI Moderation Audit` view.
  - Full E2E test suite verifying 2-peer Direct P2P surviving Server stop/restart, Relay fallback, P2P report -> Admin lockout, and AI moderation audit trail.

- [ ] **Step 1: Write failing E2E tests in `tests/test_hybrid_p2p_e2e.py`**
  - Verify end-to-end with live `HeliTcpServer` (ephemeral port) + 2 `HeliTcpClient` + 2 `HeliPeerNode` instances:
    1. `test_e2e_direct_p2p_survives_tracker_restart_and_resyncs`: Pair A & B -> establish `DIRECT` P2P (`0` messages stored in `server.state.active_rooms[roomId].messages` or `store.json`) -> `server.stop()` -> exchange messages while Tracker is completely offline -> restart new/rebound Tracker -> `chat.p2p.sync` restores metadata -> `Đóng tín hiệu Tracker` removes Tracker metadata while P2P chat keeps working!
    2. `test_e2e_relay_fallback_when_p2p_blocked`: Pair with dead peer port falls back cleanly within `<3.5s` to `🟡 RELAY` (`chat.relay.send`) and purges RAM on `chat.room.leave`.
    3. `test_e2e_ai_moderation_and_p2p_report_lockout`: Rejected comment/crisis post creates `AI_COMMENT_REJECTED`/`AI_MOD_CRISIS` audit logs; Peer A submits `chat.p2p_report` against Peer B; Admin resolves with `suspend_author=True`, disconnecting Peer B immediately via `server.force_disconnect`.

- [ ] **Step 2: Run test to verify failure**

Run: `pytest tests/test_hybrid_p2p_e2e.py -v`
Expected: FAIL (Server UI columns / sync workflow missing or incomplete).

- [ ] **Step 3: Upgrade `desktop/server_app.py` Tabs 1–4 and actions**
  - Top stats banner: `Online: X | P2P Direct: Y | Relay Live: Z | Báo cáo chờ: N | Gói TCP: M`.
  - Tab 1 (`Tracker & Peers Online`): Add `P2P Port` & `Kênh P2P` columns.
  - Tab 2 (`Giám sát Hybrid P2P & Relay`): Show `Loại` (`🟢 P2P Direct` vs `🟡 Relay RAM`); when a `DIRECT` room is selected, display privacy card explaining 0-byte Direct P2P policy and wire **`Đóng tín hiệu Tracker`** to `close_tracker_metadata_admin(room_id)`, reserving live log & intervention strictly for `RELAY` rooms.
  - Tab 3 (`Kiểm duyệt Nội dung AI, Bài đăng & Báo cáo Vi phạm`): Show `AI Phân loại` (`aiCategory / aiSeverity`) in Posts table & details; show `Loại` (`📝 Bài viết` vs `💬 Chat P2P`) in Reports table & handle `Khóa tài khoản` against `targetUserId` cleanly when `postId` is `None`.
  - Tab 4: Add AI Moderation Audit sub-view / filter (`AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS`, `AI_COMMENT_REJECTED`, `P2P_REPORT_CREATED`).

- [ ] **Step 4: Update `README.md` Hybrid P2P TCP section (only prepended desktop/TCP docs section; preserve original project overview)**
  - Document Hybrid P2P topology (`Tracker Port 9000` + Dynamic Peer TCP Port + Relay Fallback) and Windows Firewall guidance for both Máy 1 and Máy 2.

- [ ] **Step 5: Run full verification suite**

Run: `pytest -v`
Expected: All existing 19 tests + all new tests in `test_ai_moderation.py`, `test_p2p_reports_schema.py`, `test_p2p_node.py`, `test_hybrid_p2p_tracker.py`, `test_hybrid_p2p_client.py`, `test_hybrid_p2p_e2e.py` PASS with exit code 0. Also verify `python -c "import desktop.server_app, desktop.client_app, desktop.p2p_node; print('IMPORTS_OK')"` succeeds cleanly.
