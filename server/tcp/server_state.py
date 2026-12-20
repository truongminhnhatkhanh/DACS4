import asyncio
import secrets
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

MAX_ROOM_RAM_MESSAGES = 300
PENDING_REQUEST_TTL_SECONDS = 120.0
_RISK_ORDER = {"SAFE": 0, "WARNING": 1, "DANGER": 2}

DEFAULT_AI_SEEKERS = [
    {
        "id": "seeker_mock_heli",
        "connId": "mock_heli",
        "anonymousName": "Trợ lý AI Heli",
        "avatar": "/images/avatars/avatar_fox.svg",
        "moodTag": "Đồng cảm",
        "moodColor": "#00bc7d",
        "note": "Trợ lý AI chính thức: Lắng nghe không phán xét, hỗ trợ giải tỏa áp lực 24/7 (Lịch sử AI được lưu).",
        "isBot": True,
    },
    {
        "id": "seeker_mock_1",
        "connId": "mock_1",
        "anonymousName": "Họa Mi Trắng (AI)",
        "avatar": "/images/avatars/avatar_bird.svg",
        "moodTag": "Áp lực",
        "moodColor": "#f59e0b",
        "note": "Trợ lý AI chia sẻ áp lực học tập, deadline, thi cử và công việc.",
        "isBot": True,
    },
    {
        "id": "seeker_mock_2",
        "connId": "mock_2",
        "anonymousName": "Cá Voi 52Hz (AI)",
        "avatar": "/images/avatars/avatar_whale.svg",
        "moodTag": "Cô đơn",
        "moodColor": "#3b82f6",
        "note": "Trợ lý AI xoa dịu cô đơn và những đêm khuya khó ngủ.",
        "isBot": True,
    },
]


@dataclass
class ClientConnection:
    conn_id: str
    ip: str
    port: int
    writer: Any
    user_id: Optional[str] = None
    username: Optional[str] = None
    anonymous_name: str = "Chưa đăng nhập"
    avatar: str = "/images/avatars/avatar_whale.svg"
    role: str = "guest"
    status: str = "CONNECTED"
    machine_name: str = ""
    active_screen: str = "auth"
    current_room_id: Optional[str] = None
    p2p_port: int = 0
    p2p_local_ip: Optional[str] = None
    p2p_mode: str = "IDLE"
    connected_at: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)
    packets_in: int = 0
    packets_out: int = 0
    write_lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def to_dict(self) -> dict[str, Any]:
        return {
            "connId": self.conn_id,
            "ip": self.ip,
            "port": self.port,
            "endpoint": f"{self.ip}:{self.port}",
            "userId": self.user_id,
            "username": self.username,
            "anonymousName": self.anonymous_name,
            "avatar": self.avatar,
            "role": self.role,
            "status": self.status,
            "machineName": self.machine_name,
            "activeScreen": self.active_screen,
            "currentRoomId": self.current_room_id,
            "p2pPort": self.p2p_port,
            "p2pLocalIp": self.p2p_local_ip,
            "p2pMode": self.p2p_mode,
            "connectedAt": self.connected_at,
            "lastSeen": self.last_seen,
            "packetsIn": self.packets_in,
            "packetsOut": self.packets_out,
        }


@dataclass
class ActiveRoom:
    """Ephemeral 1-to-1 anonymous chat room held strictly in TCP Server RAM."""

    room_id: str
    conn_ids: list[str]
    members: dict[str, dict[str, Any]]
    topic: str = "Tâm sự"
    is_mock_peer: bool = False
    mock_meta: Optional[dict[str, Any]] = None
    transport_mode: str = "NEGOTIATING"
    p2p_secret: str = field(default_factory=lambda: secrets.token_hex(32))
    created_at: float = field(default_factory=time.time)
    highest_risk: str = "SAFE"
    messages: list[dict[str, Any]] = field(default_factory=list)

    def to_snapshot(self, include_messages: bool = False) -> dict[str, Any]:
        member_names = [m.get("anonymousName") or "Ẩn danh" for m in self.members.values()]
        if self.is_mock_peer and self.mock_meta:
            member_names.append(self.mock_meta.get("anonymousName") or "AI Buddy")
        last_msg = self.messages[-1] if self.messages else None
        snap = {
            "roomId": self.room_id,
            "connIds": list(self.conn_ids),
            "members": [dict(m) for m in self.members.values()],
            "pairLabel": " ↔ ".join(member_names),
            "topic": self.topic,
            "isMockPeer": self.is_mock_peer,
            "transportMode": self.transport_mode,
            "createdAt": self.created_at,
            "highestRisk": self.highest_risk,
            "messageCount": len(self.messages),
            "lastPreview": (last_msg.get("text", "")[:80] if last_msg else ""),
        }
        if include_messages:
            snap["messages"] = [dict(m) for m in self.messages]
        return snap


class ServerRuntimeState:
    """Thread-safe in-memory runtime state for TCP clients, seekers, queue, pending requests, and volatile RAM rooms."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.connections: dict[str, ClientConnection] = {}
        self.user_conn_map: dict[str, str] = {}
        self.active_seekers: dict[str, dict[str, Any]] = {}
        self.waiting_queue: list[dict[str, Any]] = []
        self.active_rooms: dict[str, ActiveRoom] = {}
        self.pending_requests: dict[tuple[str, str], float] = {}

    def register_connection(self, conn_id: str, ip: str, port: int, writer: Any) -> ClientConnection:
        with self._lock:
            now = time.time()
            conn = ClientConnection(
                conn_id=conn_id,
                ip=ip,
                port=port,
                writer=writer,
                connected_at=now,
                last_seen=now,
            )
            self.connections[conn_id] = conn
            return conn

    def get_connection(self, conn_id: str) -> Optional[ClientConnection]:
        with self._lock:
            return self.connections.get(conn_id)

    def get_conn_id_by_user(self, user_id: str) -> Optional[str]:
        with self._lock:
            return self.user_conn_map.get(user_id)

    def _clear_pending_for(self, conn_id: str) -> None:
        for pair in [k for k in self.pending_requests if k[0] == conn_id or k[1] == conn_id]:
            self.pending_requests.pop(pair, None)

    def add_pending_request(self, requester_cid: str, target_cid: str) -> None:
        with self._lock:
            now = time.time()
            for k in [key for key, ts in self.pending_requests.items() if now - ts > PENDING_REQUEST_TTL_SECONDS]:
                self.pending_requests.pop(k, None)
            self.pending_requests[(requester_cid, target_cid)] = now

    def consume_pending_request(self, requester_cid: str, target_cid: str) -> bool:
        with self._lock:
            ts = self.pending_requests.pop((requester_cid, target_cid), None)
            if ts is None:
                return False
            return (time.time() - ts) <= PENDING_REQUEST_TTL_SECONDS

    def bind_user(
        self,
        conn_id: str,
        user_dict: dict[str, Any],
        machine_name: Optional[str] = None,
    ) -> Optional[str]:
        """Bind authenticated user identity to conn_id, returning any prior conn_id superseded."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn:
                return None

            user_id = user_dict.get("userId") or user_dict.get("id")
            if conn.user_id and conn.user_id != user_id:
                self.unbind_user(conn_id)

            superseded_conn_id: Optional[str] = None
            if user_id:
                prev_conn_id = self.user_conn_map.get(user_id)
                if prev_conn_id and prev_conn_id != conn_id:
                    superseded_conn_id = prev_conn_id
                self.user_conn_map[user_id] = conn_id

            conn.user_id = user_id
            conn.username = user_dict.get("username")
            conn.anonymous_name = user_dict.get("anonymousName") or user_dict.get("anonymous_name") or "Người dùng ẩn danh"
            conn.avatar = user_dict.get("avatar") or user_dict.get("avatarUrl") or user_dict.get("avatar_url") or "/images/avatars/avatar_whale.svg"
            conn.role = user_dict.get("role") or "user"
            conn.status = user_dict.get("status") or "ACTIVE"
            if machine_name is not None:
                conn.machine_name = str(machine_name)[:80]
            if conn.active_screen == "auth":
                conn.active_screen = "feed"
            conn.last_seen = time.time()
            return superseded_conn_id

    def set_p2p_endpoint(
        self,
        conn_id: str,
        port: int,
        local_ip: Optional[str] = None,
    ) -> Optional[ClientConnection]:
        """Store peer P2P listening port and optional LAN IP for a connection."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn:
                return None
            clean_port = int(port)
            if clean_port < 0 or clean_port > 65535:
                raise ValueError("Cổng P2P phải nằm trong khoảng 0-65535.")
            conn.p2p_port = clean_port
            if local_ip is not None:
                clean_ip = str(local_ip).strip()[:64]
                conn.p2p_local_ip = clean_ip or None
            if conn_id in self.active_seekers:
                self.active_seekers[conn_id]["p2pReady"] = clean_port > 0
            return conn

    def build_peer_endpoints(self, conn_id: str) -> list[dict[str, Any]]:
        """Return deduplicated candidate {host, port} endpoints for an accepted P2P partner."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn or conn.p2p_port <= 0:
                return []
            endpoints: list[dict[str, Any]] = []
            seen: set[str] = set()
            for raw_ip in (conn.ip, conn.p2p_local_ip):
                if not raw_ip:
                    continue
                ip = str(raw_ip).strip()
                if ip.startswith("::ffff:"):
                    ip = ip[7:]
                if not ip or ip in ("unknown", "0.0.0.0") or ip in seen:
                    continue
                seen.add(ip)
                endpoints.append({"host": ip, "port": conn.p2p_port})
            return endpoints

    def _detach_direct_room_conn(self, conn: ClientConnection) -> bool:
        """Detach a connection from an active DIRECT room without notifying the partner."""
        if not conn.current_room_id:
            return False
        room_id = conn.current_room_id
        room = self.active_rooms.get(room_id)
        if not room or room.transport_mode != "DIRECT":
            return False
        conn.current_room_id = None
        conn.p2p_mode = "IDLE"
        room.conn_ids = [
            cid for cid in room.conn_ids
            if cid != conn.conn_id and cid in self.connections
        ]
        if not room.conn_ids:
            self.active_rooms.pop(room_id, None)
            room.messages.clear()
        return True

    def unbind_user(self, conn_id: str) -> Optional[dict[str, Any]]:
        """Log out user from conn_id while keeping TCP socket open."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn:
                return None
            if conn.user_id and self.user_conn_map.get(conn.user_id) == conn_id:
                self.user_conn_map.pop(conn.user_id, None)

            self.remove_seeker(conn_id)
            self.leave_queue(conn_id)
            self._clear_pending_for(conn_id)
            closed_room = None
            if conn.current_room_id and not self._detach_direct_room_conn(conn):
                closed_room = self.close_room(
                    conn.current_room_id,
                    initiator_conn_id=conn_id,
                    reason="Đối phương đã đăng xuất.",
                )

            conn.user_id = None
            conn.username = None
            conn.anonymous_name = "Chưa đăng nhập"
            conn.role = "guest"
            conn.status = "CONNECTED"
            conn.active_screen = "auth"
            conn.p2p_mode = "IDLE"
            return closed_room

    def unbind_connection(self, conn_id: str) -> dict[str, Any]:
        """Remove TCP connection completely and tear down seekers, queue, pending requests, and non-DIRECT rooms."""
        with self._lock:
            conn = self.connections.pop(conn_id, None)
            if conn and conn.user_id and self.user_conn_map.get(conn.user_id) == conn_id:
                self.user_conn_map.pop(conn.user_id, None)

            was_seeker = self.remove_seeker(conn_id)
            self.leave_queue(conn_id)
            self._clear_pending_for(conn_id)

            closed_room = None
            if conn and conn.current_room_id and not self._detach_direct_room_conn(conn):
                closed_room = self.close_room(
                    conn.current_room_id,
                    initiator_conn_id=conn_id,
                    reason="Đối phương đã ngắt kết nối.",
                )

            return {
                "connection": conn,
                "was_seeker": was_seeker,
                "closed_room": closed_room,
            }

    def set_seeker(
        self,
        conn_id: str,
        mood_tag: str = "Lắng nghe",
        mood_color: str = "#00bc7d",
        note: str = "",
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn or not conn.user_id:
                return None
            entry = {
                "id": conn_id,
                "connId": conn_id,
                "userId": conn.user_id,
                "anonymousName": conn.anonymous_name,
                "avatar": conn.avatar,
                "moodTag": (mood_tag or "Lắng nghe")[:40],
                "moodColor": mood_color or "#00bc7d",
                "note": (note or "Sẵn sàng lắng nghe mọi nỗi niềm của bạn...")[:200],
                "createdAt": int(time.time() * 1000),
                "isBot": False,
                "p2pReady": bool(conn.p2p_port and conn.p2p_port > 0),
            }
            self.active_seekers[conn_id] = entry
            return dict(entry)

    def remove_seeker(self, conn_id: str) -> bool:
        with self._lock:
            return self.active_seekers.pop(conn_id, None) is not None

    def get_available_seekers(
        self,
        exclude_conn_id: Optional[str] = None,
        exclude_user_id: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with self._lock:
            real_seekers = []
            for cid, entry in list(self.active_seekers.items()):
                conn_obj = self.connections.get(cid)
                if not conn_obj:
                    self.active_seekers.pop(cid, None)
                    continue
                if exclude_conn_id and cid == exclude_conn_id:
                    continue
                if exclude_user_id and entry.get("userId") == exclude_user_id:
                    continue
                safe_entry = dict(entry)
                safe_entry["p2pReady"] = bool(conn_obj.p2p_port and conn_obj.p2p_port > 0)
                real_seekers.append(safe_entry)
            ai_seekers = [{**s, "p2pReady": False} for s in DEFAULT_AI_SEEKERS]
            return real_seekers + ai_seekers

    def leave_queue(self, conn_id: str) -> None:
        with self._lock:
            self.waiting_queue[:] = [item for item in self.waiting_queue if item.get("connId") != conn_id]

    def join_queue(self, conn_id: str, topic: str = "Tất cả") -> Optional[dict[str, Any]]:
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn or not conn.user_id:
                return None

            self.leave_queue(conn_id)
            clean_topic = (topic or "Tất cả").strip()[:50]

            while self.waiting_queue:
                candidate = self.waiting_queue.pop(0)
                cand_cid = candidate.get("connId")
                cand_conn = self.connections.get(cand_cid) if cand_cid else None
                if not cand_conn or not cand_conn.user_id:
                    continue
                if cand_cid == conn_id or cand_conn.user_id == conn.user_id:
                    continue
                if cand_conn.current_room_id:
                    continue
                return {
                    "connId": cand_cid,
                    "userId": cand_conn.user_id,
                    "anonymousName": cand_conn.anonymous_name,
                    "avatar": cand_conn.avatar,
                    "topic": candidate.get("topic") or clean_topic,
                }

            self.waiting_queue.append({
                "connId": conn_id,
                "userId": conn.user_id,
                "topic": clean_topic,
                "joinedAt": time.time(),
            })
            return None

    def create_room(
        self,
        conn_ids: list[str],
        topic: str = "Tâm sự",
        is_mock_peer: bool = False,
        mock_meta: Optional[dict[str, Any]] = None,
    ) -> ActiveRoom:
        with self._lock:
            room_id = f"room_{uuid.uuid4().hex[:12]}"
            members: dict[str, dict[str, Any]] = {}
            clean_cids: list[str] = []

            for cid in conn_ids:
                conn = self.connections.get(cid)
                if not conn:
                    continue
                clean_cids.append(cid)
                conn.current_room_id = room_id
                conn.p2p_mode = "NEGOTIATING"
                self.active_seekers.pop(cid, None)
                self.leave_queue(cid)
                self._clear_pending_for(cid)
                members[cid] = {
                    "connId": cid,
                    "userId": conn.user_id,
                    "anonymousName": conn.anonymous_name,
                    "avatar": conn.avatar,
                    "ip": conn.ip,
                    "port": conn.port,
                }

            room = ActiveRoom(
                room_id=room_id,
                conn_ids=clean_cids,
                members=members,
                topic=topic or "Tâm sự",
                is_mock_peer=is_mock_peer,
                mock_meta=mock_meta,
                transport_mode="NEGOTIATING",
                p2p_secret=secrets.token_hex(32),
            )
            self.active_rooms[room_id] = room
            return room

    def set_room_transport_mode(self, room_id: str, mode: str) -> Optional[ActiveRoom]:
        """Update room transport mode (NEGOTIATING | DIRECT | RELAY) and sync peer connection modes."""
        clean_mode = str(mode or "").strip().upper()
        if clean_mode not in ("NEGOTIATING", "DIRECT", "RELAY"):
            raise ValueError("Chế độ truyền tải phải là NEGOTIATING, DIRECT hoặc RELAY.")
        with self._lock:
            room = self.active_rooms.get(room_id)
            if not room:
                return None
            room.transport_mode = clean_mode
            if clean_mode == "DIRECT":
                room.messages.clear()
                room.highest_risk = "SAFE"
            for cid in room.conn_ids:
                conn = self.connections.get(cid)
                if conn:
                    conn.p2p_mode = clean_mode
            return room

    def sync_direct_room(
        self,
        conn_id: str,
        room_id: str,
        peer_user_id: str,
        topic: str = "Tâm sự 1-1",
        peer_anonymous_name: Optional[str] = None,
        peer_avatar: Optional[str] = None,
    ) -> Optional[ActiveRoom]:
        """Re-register or restore an active DIRECT P2P room after Tracker reconnect/restart."""
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn or not conn.user_id:
                return None
            clean_rid = str(room_id or "").strip()
            clean_peer_uid = str(peer_user_id or "").strip()
            if not clean_rid or not clean_peer_uid or clean_peer_uid == conn.user_id:
                raise ValueError("Thông tin đồng bộ phòng P2P không hợp lệ.")

            member_entry = {
                "connId": conn_id,
                "userId": conn.user_id,
                "anonymousName": conn.anonymous_name,
                "avatar": conn.avatar,
                "ip": conn.ip,
                "port": conn.port,
            }
            room = self.active_rooms.get(clean_rid)
            if room is not None:
                known_uids = {m.get("userId") for m in room.members.values() if m.get("userId")}
                if conn.user_id not in known_uids:
                    raise PermissionError("Bạn không phải thành viên của phòng chat P2P này.")
                stale_keys = [
                    k for k, m in list(room.members.items())
                    if m.get("userId") == conn.user_id and k != conn_id
                ]
                for sk in stale_keys:
                    room.members.pop(sk, None)
                stale_set = set(stale_keys)
                room.conn_ids = [
                    cid for cid in room.conn_ids
                    if cid not in stale_set and cid in self.connections
                ]
                if conn_id not in room.conn_ids:
                    room.conn_ids.append(conn_id)
                room.members[conn_id] = member_entry
                room.transport_mode = "DIRECT"
                room.messages.clear()
                room.highest_risk = "SAFE"
            else:
                members: dict[str, dict[str, Any]] = {
                    conn_id: member_entry,
                    f"pending:{clean_peer_uid}": {
                        "connId": None,
                        "userId": clean_peer_uid,
                        "anonymousName": peer_anonymous_name or "Đối phương ẩn danh",
                        "avatar": peer_avatar or "/images/avatars/avatar_whale.svg",
                    },
                }
                room = ActiveRoom(
                    room_id=clean_rid,
                    conn_ids=[conn_id],
                    members=members,
                    topic=topic or "Tâm sự 1-1",
                    is_mock_peer=False,
                    transport_mode="DIRECT",
                    p2p_secret=secrets.token_hex(32),
                )
                self.active_rooms[clean_rid] = room

            conn.current_room_id = clean_rid
            conn.p2p_mode = "DIRECT"
            self.active_seekers.pop(conn_id, None)
            self.leave_queue(conn_id)
            self._clear_pending_for(conn_id)
            return room

    def close_tracker_metadata(self, room_id: str) -> Optional[dict[str, Any]]:
        """Remove room signaling metadata from Tracker RAM without notifying peers of disconnect."""
        with self._lock:
            room = self.active_rooms.pop(room_id, None)
            if not room:
                return None
            affected_cids: list[str] = []
            for cid in list(room.conn_ids):
                conn = self.connections.get(cid)
                if conn and conn.current_room_id == room_id:
                    conn.current_room_id = None
                    conn.p2p_mode = "IDLE"
                    affected_cids.append(cid)
            room.messages.clear()
            return {
                "roomId": room_id,
                "affectedConnIds": affected_cids,
                "transportMode": room.transport_mode,
            }

    def get_room_for_conn(self, conn_id: str) -> Optional[ActiveRoom]:
        with self._lock:
            conn = self.connections.get(conn_id)
            if not conn or not conn.current_room_id:
                return None
            return self.active_rooms.get(conn.current_room_id)

    def append_room_message(
        self,
        room_id: str,
        sender_id: str,
        sender_name: str,
        text: str,
        sender_role: str = "user",
        safety_result: Optional[dict[str, Any]] = None,
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            room = self.active_rooms.get(room_id)
            if not room:
                return None

            risk_level = (safety_result or {}).get("risk_level") or "SAFE"
            if _RISK_ORDER.get(risk_level, 0) > _RISK_ORDER.get(room.highest_risk, 0):
                room.highest_risk = risk_level

            msg = {
                "id": f"ram_{uuid.uuid4().hex[:10]}",
                "roomId": room_id,
                "senderId": sender_id,
                "sender": sender_name,
                "senderRole": sender_role,
                "text": text,
                "riskLevel": risk_level,
                "flaggedIssues": list((safety_result or {}).get("flagged_issues") or []),
                "timestamp": int(time.time() * 1000),
            }
            room.messages.append(msg)
            if len(room.messages) > MAX_ROOM_RAM_MESSAGES:
                del room.messages[:-MAX_ROOM_RAM_MESSAGES]
            return dict(msg)

    def get_room_messages(self, room_id: str) -> list[dict[str, Any]]:
        with self._lock:
            room = self.active_rooms.get(room_id)
            if not room:
                return []
            return [dict(m) for m in room.messages]

    def close_room(
        self,
        room_id: str,
        initiator_conn_id: Optional[str] = None,
        reason: str = "Đối phương đã rời khỏi cuộc trò chuyện.",
    ) -> Optional[dict[str, Any]]:
        with self._lock:
            room = self.active_rooms.pop(room_id, None)
            if not room:
                return None

            notify_cids = [cid for cid in room.conn_ids if cid != initiator_conn_id and cid in self.connections]
            for cid in room.conn_ids:
                conn = self.connections.get(cid)
                if conn and conn.current_room_id == room_id:
                    conn.current_room_id = None
                    conn.p2p_mode = "IDLE"

            room.messages.clear()

            return {
                "roomId": room_id,
                "notifyConnIds": notify_cids,
                "reason": reason,
            }

    def list_connections_snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [c.to_dict() for c in list(self.connections.values())]

    def list_active_rooms_snapshot(self, include_messages: bool = False) -> list[dict[str, Any]]:
        with self._lock:
            return [r.to_snapshot(include_messages=include_messages) for r in list(self.active_rooms.values())]

    def get_room_snapshot(self, room_id: str, include_messages: bool = True) -> Optional[dict[str, Any]]:
        with self._lock:
            room = self.active_rooms.get(room_id)
            return room.to_snapshot(include_messages=include_messages) if room else None
