import asyncio
import base64
import io
import mimetypes
import re
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import bcrypt
import jwt
from PIL import Image

from server.config import env
from server.models.aiChatModel import get_ai_chat_history, save_ai_chat_turn
from server.models.adminInspectorModel import log_server_event
from server.models.challengeModel import get_user_challenges, toggle_challenge_task
from server.models.commentModel import create_comment, delete_comment, get_comments_by_post_id
from server.models.moodModel import (
    MOOD_PALETTE,
    generate_ai_mood_advice,
    get_today_mood_log,
    get_user_mood_history,
    get_user_mood_stats,
    save_or_update_mood_log,
)
from server.models.notificationModel import (
    create_notification,
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)
from server.models.postInteractionModel import (
    get_saved_posts,
    report_p2p_chat,
    report_post,
    toggle_like_post,
    toggle_save_post,
)
from server.models.postModel import (
    create_post,
    delete_post,
    get_approved_posts,
    get_post_by_id,
    get_posts_by_user_id,
    update_post,
    update_post_status,
)
from server.models.safetyModel import log_safety_shield
from server.models.userModel import (
    change_password,
    create_user,
    find_user_by_recovery_code,
    find_user_by_recovery_email,
    find_user_by_username,
    generate_secure_recovery_code,
    get_user_by_id,
    hash_recovery_code,
    record_last_login,
    regenerate_recovery_code,
    update_user_profile,
    update_user_status,
)
from server.routes.aiRoutes import (
    BOT_PERSONAS,
    _build_conversation_turns,
    generate_empathetic_fallback_reply,
)
from server.routes.postRoutes import PRESET_POST_IMAGES
from server.routes.userRoutes import PRESET_AVATARS
from server.services.aiModerationService import inspect_and_comfort
from server.services.geminiClient import generate_ai_content, is_ai_configured
from server.services.safetyShieldService import analyze_chat_risk, heuristic_risk_analysis
from server.tcp.protocol import PROTOCOL_VERSION
from server.tcp.server_state import DEFAULT_AI_SEEKERS

STATIC_IMAGES_DIR = (Path(__file__).resolve().parent.parent / "static" / "images").resolve()
ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_AVATAR_BYTES = 5 * 1024 * 1024
MAX_POST_IMAGE_BYTES = 10 * 1024 * 1024


class ActionError(Exception):
    """Structured error mapped to a TCP response envelope."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = int(status)
        self.detail = str(detail)


class _ActionRateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str, max_requests: int, window_seconds: int = 60) -> None:
        now = time.time()
        cutoff = now - window_seconds
        bucket = [t for t in self._buckets[key] if t > cutoff]
        if len(bucket) >= max_requests:
            self._buckets[key] = bucket
            raise ActionError(429, "Thao tác quá nhanh. Vui lòng đợi một lát rồi thử lại.")
        bucket.append(now)
        self._buckets[key] = bucket


_rate_limiter = _ActionRateLimiter()


def create_rate_limiter() -> _ActionRateLimiter:
    """Create a fresh per-server action rate limiter."""
    return _ActionRateLimiter()


def _get_rate_limiter(server: Any) -> _ActionRateLimiter:
    limiter = getattr(server, "rate_limiter", None)
    return limiter if limiter is not None else _rate_limiter


def _create_jwt(payload_data: dict[str, Any], expires_days: int = env.JWT_EXPIRES_DAYS) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=expires_days)
    return jwt.encode({**payload_data, "exp": exp}, env.JWT_SECRET, algorithm=env.JWT_ALGORITHM)


def _decode_jwt(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, env.JWT_SECRET, algorithms=[env.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise ActionError(401, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.") from exc
    except jwt.InvalidTokenError as exc:
        raise ActionError(401, "Token xác thực không hợp lệ.") from exc


def _public_user_dict(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "userId": user.get("id"),
        "id": user.get("id"),
        "username": user.get("username"),
        "anonymousName": user.get("anonymousName") or user.get("anonymous_name"),
        "avatarUrl": user.get("avatarUrl") or user.get("avatar_url") or "/images/avatars/avatar_whale.svg",
        "bio": user.get("bio"),
        "recoveryEmail": user.get("recoveryEmail") or user.get("recovery_email"),
        "role": user.get("role", "user"),
        "status": user.get("status", "ACTIVE"),
        "isGuest": bool(user.get("isGuest") if "isGuest" in user else user.get("is_guest")),
        "createdAt": user.get("createdAt") or user.get("created_at"),
    }


def _generate_anonymous_name() -> str:
    import random
    return f"Anonymous_{random.randint(1000, 9999)}"


async def _verify_live_user(
    token: Optional[str],
    conn_id: str,
    server: Any,
    machine_name: Optional[str] = None,
) -> dict[str, Any]:
    if not token:
        raise ActionError(401, "Yêu cầu đăng nhập để thực hiện thao tác này.")
    payload = _decode_jwt(token)
    user_id = payload.get("userId")
    live_user = await asyncio.to_thread(get_user_by_id, user_id)
    if not live_user or live_user.get("status") == "DELETED":
        raise ActionError(401, "Tài khoản không tồn tại hoặc đã bị xóa.")
    if live_user.get("status") == "SUSPENDED":
        raise ActionError(403, "Tài khoản của bạn đã bị tạm khóa bởi Quản trị viên.")
    if live_user.get("status") != "ACTIVE":
        raise ActionError(403, "Tài khoản hiện không ở trạng thái hoạt động.")

    pub = _public_user_dict(live_user)
    conn = server.state.get_connection(conn_id)
    if conn and conn.user_id != pub["userId"]:
        await server.bind_authenticated_conn(conn_id, pub, machine_name=machine_name)
    elif conn and machine_name:
        conn.machine_name = str(machine_name)[:80]
    return pub


async def _optional_user(token: Optional[str], conn_id: str, server: Any) -> Optional[dict[str, Any]]:
    if not token:
        conn = server.state.get_connection(conn_id)
        if conn and conn.user_id:
            u = await asyncio.to_thread(get_user_by_id, conn.user_id)
            if u and u.get("status") == "ACTIVE":
                return _public_user_dict(u)
        return None
    try:
        return await _verify_live_user(token, conn_id, server)
    except ActionError:
        return None


def _save_uploaded_image_bytes(prefix: str, filename: str, data_b64: str, max_bytes: int) -> str:
    if not isinstance(data_b64, str) or not data_b64.strip():
        raise ActionError(400, "Dữ liệu ảnh trống.")
    raw_b64 = data_b64.split(",", 1)[-1].strip()
    try:
        content = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ActionError(400, "Định dạng base64 của ảnh không hợp lệ.") from exc

    if len(content) == 0:
        raise ActionError(400, "Tệp ảnh trống.")
    if len(content) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise ActionError(400, f"Dung lượng ảnh tối đa là {limit_mb}MB.")

    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTS:
        raise ActionError(400, "Định dạng ảnh không hợp lệ (chỉ hỗ trợ PNG, JPG, JPEG, WEBP, GIF).")

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
    except Exception as exc:
        raise ActionError(400, "Tệp tải lên không phải hình ảnh hợp lệ hoặc bị hỏng.") from exc

    upload_dir = STATIC_IMAGES_DIR / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    out_name = f"{prefix}_{uuid.uuid4().hex[:12]}{ext}"
    (upload_dir / out_name).write_bytes(content)
    return f"/images/uploads/{out_name}"


def _validate_image_asset_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    clean = str(url).strip()
    if not clean:
        return None
    if not clean.startswith("/images/") or ".." in clean:
        raise ActionError(400, "Đường dẫn ảnh minh họa không hợp lệ.")
    return clean


def _ensure_post_accessible(post: dict[str, Any], uid: str, role: str = "user", require_approved: bool = False) -> None:
    author_id = post.get("userId") or post.get("user_id")
    is_private = bool(post.get("isPrivate") if "isPrivate" in post else post.get("is_private"))
    if is_private and author_id != uid and role != "admin":
        raise ActionError(403, "Bài viết này ở chế độ riêng tư (Chỉ mình tôi).")
    if require_approved and post.get("status") != "APPROVED" and author_id != uid and role != "admin":
        raise ActionError(403, "Bài viết này chưa được phê duyệt để tương tác.")


def _format_moderation_error(ai_result: dict[str, Any], default_reason: str) -> str:
    """Format AI moderation rejection text with explicit [CRISIS_HOTLINE] guidance when needed."""
    reason = str(ai_result.get("reason") or default_reason).strip()
    if ai_result.get("crisis_detected"):
        hotlines = ai_result.get("hotlines") or {}
        child_hotline = str(hotlines.get("child_women") or "111")
        suicide_hotline = str(hotlines.get("suicide_prevention") or "1900 6006")
        if child_hotline not in reason or suicide_hotline not in reason:
            reason = (
                f"{reason} Hãy liên hệ ngay Tổng đài {child_hotline} "
                f"hoặc Đường dây nóng hỗ trợ tâm lý {suicide_hotline} để được lắng nghe kịp thời."
            ).strip()
        if not reason.startswith("[CRISIS_HOTLINE]"):
            reason = f"[CRISIS_HOTLINE] {reason}"
    return reason


async def _log_ai_moderation_event(
    conn_id: str,
    conn: Any,
    uid: str,
    anonymous_name: str,
    event_type: str,
    details: str,
) -> None:
    await asyncio.to_thread(
        log_server_event,
        event_type,
        conn_id=conn_id,
        ip_address=conn.ip,
        port=conn.port,
        user_id=uid,
        anonymous_name=anonymous_name,
        details=details,
    )


def _maybe_update_p2p_endpoint(
    server: Any,
    conn_id: str,
    payload: dict[str, Any],
    require_port: bool = False,
) -> bool:
    """Parse and persist optional or required peer P2P listening port and local IP."""
    raw_port = payload.get("p2pListenPort")
    if raw_port is None and "p2pPort" in payload:
        raw_port = payload.get("p2pPort")
    if raw_port is None and require_port and "port" in payload:
        raw_port = payload.get("port")

    raw_local_ip = payload.get("p2pLocalIp")
    if raw_local_ip is None and require_port and "localIp" in payload:
        raw_local_ip = payload.get("localIp")

    if raw_port is None:
        if require_port:
            raise ActionError(400, "Thiếu cổng lắng nghe P2P (p2pListenPort).")
        if raw_local_ip is not None:
            conn = server.state.get_connection(conn_id)
            if conn and conn.p2p_port > 0:
                server.state.set_p2p_endpoint(conn_id, conn.p2p_port, local_ip=str(raw_local_ip))
                return True
        return False

    try:
        port = int(raw_port)
    except (TypeError, ValueError) as exc:
        raise ActionError(400, "Cổng lắng nghe P2P không hợp lệ.") from exc

    if require_port and (port <= 0 or port > 65535):
        raise ActionError(400, "Cổng lắng nghe P2P phải nằm trong khoảng 1-65535.")
    if not require_port and (port < 0 or port > 65535):
        raise ActionError(400, "Cổng lắng nghe P2P phải nằm trong khoảng 0-65535.")

    local_ip = str(raw_local_ip).strip() if raw_local_ip is not None else None
    server.state.set_p2p_endpoint(conn_id, port, local_ip=local_ip)
    return True


async def _finalize_human_match(server: Any, room: Any, initiator_conn: Any, peer_conn: Any) -> None:
    """Assign Hybrid P2P roles/endpoints (or immediate Relay fallback) and push chat.match_found."""
    init_ready = initiator_conn.p2p_port > 0
    peer_ready = peer_conn.p2p_port > 0
    fallback_immediate = not init_ready and not peer_ready

    if fallback_immediate:
        server.state.set_room_transport_mode(room.room_id, "RELAY")
        init_p2p_role = "initiator"
        peer_p2p_role = "host"
    elif peer_ready:
        peer_p2p_role = "host"
        init_p2p_role = "initiator"
    else:
        init_p2p_role = "host"
        peer_p2p_role = "initiator"

    await server.send_event(initiator_conn.conn_id, "chat.match_found", {
        "roomId": room.room_id,
        "role": "initiator",
        "peerName": peer_conn.anonymous_name,
        "peerAvatar": peer_conn.avatar,
        "peerUserId": peer_conn.user_id,
        "topic": room.topic,
        "isMockPeer": False,
        "p2pRole": init_p2p_role,
        "p2pSecret": room.p2p_secret,
        "peerEndpoints": server.state.build_peer_endpoints(peer_conn.conn_id),
        "p2pFallbackImmediate": fallback_immediate,
    })
    await server.send_event(peer_conn.conn_id, "chat.match_found", {
        "roomId": room.room_id,
        "role": "peer",
        "peerName": initiator_conn.anonymous_name,
        "peerAvatar": initiator_conn.avatar,
        "peerUserId": initiator_conn.user_id,
        "topic": room.topic,
        "isMockPeer": False,
        "p2pRole": peer_p2p_role,
        "p2pSecret": room.p2p_secret,
        "peerEndpoints": server.state.build_peer_endpoints(initiator_conn.conn_id),
        "p2pFallbackImmediate": fallback_immediate,
    })
    server.emit_ui("room_opened", room.to_snapshot(include_messages=True))
    server.emit_ui("client_updated", initiator_conn.to_dict())
    server.emit_ui("client_updated", peer_conn.to_dict())


def _format_p2p_evidence(messages: Any) -> str:
    """Format up to the last 15 messages (max 1000 chars each) into an evidence snapshot."""
    if not isinstance(messages, list):
        return "(Không có tin nhắn đính kèm)"
    lines: list[str] = []
    for item in messages[-15:]:
        if isinstance(item, dict):
            sender = str(item.get("sender") or item.get("senderName") or "Ẩn danh").strip()[:50]
            text = str(item.get("text") or item.get("message") or "").strip()
            if not text:
                continue
            ts_raw = item.get("timestamp")
            ts_prefix = ""
            if isinstance(ts_raw, (int, float)) and ts_raw > 0:
                try:
                    ts_sec = ts_raw / 1000.0 if ts_raw > 1e11 else float(ts_raw)
                    ts_prefix = f"[{datetime.fromtimestamp(ts_sec).strftime('%H:%M')}] "
                except (OSError, OverflowError, ValueError):
                    ts_prefix = ""
            lines.append(f"{ts_prefix}{sender}: {text[:1000]}"[:1000])
        elif isinstance(item, str) and item.strip():
            lines.append(item.strip()[:1000])
    return "\n".join(lines) if lines else "(Không có tin nhắn đính kèm)"


async def _relay_chat_message(
    server: Any,
    conn_id: str,
    conn: Any,
    uid: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Handle volatile RAM-only relay chat delivery when room is not in DIRECT P2P mode."""
    text = str(payload.get("text") or "").strip()
    if not text:
        raise ActionError(400, "Tin nhắn không được để trống.")
    room = server.state.get_room_for_conn(conn_id)
    req_room_id = payload.get("roomId")
    if not room or (req_room_id and req_room_id != room.room_id):
        raise ActionError(404, "Bạn hiện không ở trong phòng chat hoạt động.")
    if room.transport_mode == "DIRECT":
        raise ActionError(409, "Phòng đang ở chế độ P2P Direct (0-byte server retention), không thể gửi qua Relay.")

    safety = heuristic_risk_analysis(f"{conn.anonymous_name}: {text[:4000]}")
    msg = server.state.append_room_message(
        room.room_id,
        sender_id=uid,
        sender_name=conn.anonymous_name,
        text=text[:4000],
        sender_role="user",
        safety_result=safety,
    )
    assert msg is not None

    if safety.get("risk_level") in ("WARNING", "DANGER"):
        await asyncio.to_thread(
            log_safety_shield,
            log_id=str(uuid.uuid4()),
            user_id=uid,
            risk_level=safety["risk_level"],
            emergency_alert=bool(safety.get("emergency_alert")),
            flagged_issues=safety.get("flagged_issues", []),
            advice=safety.get("advice", ""),
        )
        await asyncio.to_thread(
            log_server_event,
            "SAFETY_ALERT",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=uid,
            anonymous_name=conn.anonymous_name,
            details=f"Phát hiện {safety['risk_level']} trong phòng {room.room_id}: {'; '.join(safety.get('flagged_issues', []))}",
        )
        server.emit_ui("safety_alert", {"roomId": room.room_id, "userId": uid, **safety})

    for peer_cid in room.conn_ids:
        if peer_cid != conn_id:
            await server.send_event(peer_cid, "chat.message_received", {
                **msg,
                "safetyAdvice": safety.get("advice") if safety.get("risk_level") != "SAFE" else None,
                "emergencyAlert": bool(safety.get("emergency_alert")),
            })
    server.emit_ui("room_message", {"room": room.to_snapshot(include_messages=False), "message": msg})
    return {"message": msg}


async def dispatch_action(server: Any, conn_id: str, req: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a single HELI-TCP/1.0 request envelope and return response data dict."""
    action = str(req.get("action") or "").strip()
    payload = req.get("payload")
    if not isinstance(payload, dict):
        payload = {}
    token = req.get("token")
    rate_limiter = _get_rate_limiter(server)
    conn = server.state.get_connection(conn_id)
    if not conn:
        raise ActionError(401, "Kết nối TCP không còn tồn tại.")

    # ---- SYSTEM & TELEMETRY ----
    if action == "system.ping":
        return {"pong": True, "serverTime": int(time.time() * 1000), "protocol": PROTOCOL_VERSION}

    if action == "system.hello":
        machine_name = str(payload.get("machineName") or "").strip()[:80]
        if machine_name:
            conn.machine_name = machine_name
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        resumed = False
        user_pub = None
        hello_token = token or payload.get("token")
        if hello_token:
            user_pub = await _verify_live_user(hello_token, conn_id, server, machine_name=machine_name or None)
            resumed = True
            await asyncio.to_thread(
                log_server_event,
                "RESUME",
                conn_id=conn_id,
                ip_address=conn.ip,
                port=conn.port,
                user_id=user_pub["userId"],
                anonymous_name=user_pub["anonymousName"],
                details=f"Khôi phục phiên từ {machine_name or conn.ip}",
            )
        server.emit_ui("client_updated", conn.to_dict())
        return {
            "protocol": PROTOCOL_VERSION,
            "connId": conn_id,
            "resumed": resumed,
            "user": user_pub,
            "aiConfigured": is_ai_configured,
        }

    if action == "telemetry.screen":
        screen = str(payload.get("screen") or "").strip()[:30]
        if screen:
            conn.active_screen = screen
            server.emit_ui("client_updated", conn.to_dict())
        return {"screen": conn.active_screen}

    # ---- AUTH ----
    if action == "auth.register":
        rate_limiter.check(f"auth:{conn.ip}", 20)
        username = str(payload.get("username") or "").strip()
        password = str(payload.get("password") or "")
        if not re.match(r"^[a-zA-Z0-9_.-]{3,30}$", username):
            raise ActionError(400, "Tên đăng nhập phải từ 3 đến 30 ký tự, chỉ gồm chữ cái, chữ số, dấu chấm, gạch dưới hoặc gạch ngang.")
        if len(password) < 6:
            raise ActionError(400, "Mật khẩu phải có độ dài tối thiểu 6 ký tự.")
        if username.lower() == env.ADMIN_USERNAME.lower():
            raise ActionError(400, "Tên đăng nhập này thuộc hệ thống quản trị, vui lòng chọn tên khác.")

        clean_email = None
        raw_email = payload.get("recoveryEmail")
        if isinstance(raw_email, str) and raw_email.strip():
            clean_email = raw_email.strip().lower()
            if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", clean_email):
                raise ActionError(400, "Định dạng email khôi phục không hợp lệ.")

        existing = await asyncio.to_thread(find_user_by_username, username)
        if existing:
            raise ActionError(400, "Tên đăng nhập đã tồn tại. Vui lòng chọn tên khác.")

        anon_raw = payload.get("anonymousName")
        final_anon = anon_raw.strip()[:50] if isinstance(anon_raw, str) and anon_raw.strip() else _generate_anonymous_name()
        bio_raw = payload.get("bio")
        bio_clean = bio_raw.strip()[:300] if isinstance(bio_raw, str) and bio_raw.strip() else None

        pw_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        recovery_code = generate_secure_recovery_code()
        recovery_hash = hash_recovery_code(recovery_code)
        user_id = str(uuid.uuid4())

        created = await asyncio.to_thread(
            create_user,
            user_id=user_id,
            anonymous_name=final_anon,
            username=username,
            bio=bio_clean,
            recovery_email=clean_email,
            recovery_token_hash=recovery_hash,
            password_hash=pw_hash,
            role="user",
            status="ACTIVE",
            is_guest=False,
        )
        pub = _public_user_dict(created)
        jwt_token = _create_jwt({
            "userId": pub["userId"],
            "username": pub["username"],
            "anonymousName": pub["anonymousName"],
            "role": "user",
            "isGuest": False,
        })
        await server.bind_authenticated_conn(conn_id, pub)
        await asyncio.to_thread(
            log_server_event,
            "REGISTER",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=pub["userId"],
            anonymous_name=pub["anonymousName"],
            details=f"Đăng ký tài khoản '{username}'",
        )
        return {
            "message": "Đăng ký tài khoản thành công",
            **pub,
            "recoveryCode": recovery_code,
            "token": jwt_token,
        }

    if action == "auth.login":
        rate_limiter.check(f"auth:{conn.ip}", 20)
        username = str(payload.get("username") or "").strip()
        password = str(payload.get("password") or "")
        user = await asyncio.to_thread(find_user_by_username, username)
        if not user or not (user.get("password_hash") or user.get("passwordHash")):
            raise ActionError(401, "Tên đăng nhập hoặc mật khẩu không chính xác.")
        if user.get("status") == "SUSPENDED":
            raise ActionError(403, "Tài khoản của bạn đã bị tạm khóa do vi phạm tiêu chuẩn cộng đồng.")
        if user.get("status") == "DELETED":
            raise ActionError(401, "Tài khoản không tồn tại hoặc đã bị xóa.")

        stored_hash = user.get("password_hash") or user.get("passwordHash")
        matched = False
        try:
            matched = bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            pass
        if not matched:
            raise ActionError(401, "Tên đăng nhập hoặc mật khẩu không chính xác.")

        await asyncio.to_thread(record_last_login, user["id"])
        pub = _public_user_dict(user)
        jwt_token = _create_jwt({
            "userId": pub["userId"],
            "username": pub["username"],
            "anonymousName": pub["anonymousName"],
            "role": pub["role"],
            "isGuest": pub["isGuest"],
        })
        await server.bind_authenticated_conn(conn_id, pub)
        await asyncio.to_thread(
            log_server_event,
            "LOGIN",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=pub["userId"],
            anonymous_name=pub["anonymousName"],
            details=f"Đăng nhập thành công ({username})",
        )
        return {"message": "Đăng nhập thành công", **pub, "token": jwt_token}

    if action == "auth.anonymous_session":
        rate_limiter.check(f"auth:{conn.ip}", 20)
        user_id = str(uuid.uuid4())
        anon_name = _generate_anonymous_name()
        recovery_code = generate_secure_recovery_code()
        recovery_hash = hash_recovery_code(recovery_code)

        created = await asyncio.to_thread(
            create_user,
            user_id=user_id,
            anonymous_name=anon_name,
            recovery_token_hash=recovery_hash,
            role="user",
            status="ACTIVE",
            is_guest=True,
        )
        pub = _public_user_dict(created)
        jwt_token = _create_jwt({
            "userId": pub["userId"],
            "username": None,
            "anonymousName": pub["anonymousName"],
            "role": "user",
            "isGuest": True,
        })
        await server.bind_authenticated_conn(conn_id, pub)
        await asyncio.to_thread(
            log_server_event,
            "GUEST_LOGIN",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=pub["userId"],
            anonymous_name=pub["anonymousName"],
            details="Khởi tạo phiên khách ẩn danh",
        )
        return {
            "message": "Khởi tạo phiên khách ẩn danh thành công",
            **pub,
            "recoveryCode": recovery_code,
            "token": jwt_token,
        }

    if action == "auth.recover":
        rate_limiter.check(f"auth:{conn.ip}", 20)
        rec_code = str(payload.get("recoveryCode") or "").strip()
        email = str(payload.get("email") or "").strip()
        pwd = payload.get("password")
        new_pwd = payload.get("newPassword")

        user = None
        used_recovery_code = False
        if rec_code:
            user = await asyncio.to_thread(find_user_by_recovery_code, rec_code.upper())
            if not user:
                raise ActionError(400, "Mã khôi phục không chính xác hoặc không tồn tại.")
            used_recovery_code = True
        elif email:
            user = await asyncio.to_thread(find_user_by_recovery_email, email.lower())
            if not user:
                raise ActionError(400, "Không tìm thấy tài khoản nào liên kết với email này.")
            stored_hash = user.get("password_hash") or user.get("passwordHash")
            if not stored_hash:
                raise ActionError(403, "Tài khoản khách chưa đặt mật khẩu. Vui lòng sử dụng Mã khôi phục bí mật O(1).")
            if not pwd:
                raise ActionError(400, "Tài khoản này có mật khẩu bảo vệ. Vui lòng nhập mật khẩu hoặc dùng Mã khôi phục bí mật.")
            ok_pw = False
            try:
                ok_pw = bcrypt.checkpw(str(pwd).encode("utf-8"), stored_hash.encode("utf-8"))
            except Exception:
                pass
            if not ok_pw:
                raise ActionError(401, "Mật khẩu tài khoản không chính xác.")
        else:
            raise ActionError(400, "Vui lòng cung cấp Mã khôi phục hoặc Email đã liên kết.")

        if user.get("status") == "SUSPENDED":
            raise ActionError(403, "Tài khoản liên kết đã bị tạm khóa do vi phạm quy tắc.")
        if user.get("status") == "DELETED":
            raise ActionError(400, "Tài khoản đã bị xóa khỏi hệ thống.")

        if used_recovery_code and isinstance(new_pwd, str) and new_pwd.strip():
            if len(new_pwd) < 6:
                raise ActionError(400, "Mật khẩu mới phải có ít nhất 6 ký tự.")
            new_hash = bcrypt.hashpw(new_pwd.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            await asyncio.to_thread(change_password, user["id"], new_hash)

        await asyncio.to_thread(record_last_login, user["id"])
        pub = _public_user_dict(user)
        jwt_token = _create_jwt({
            "userId": pub["userId"],
            "username": pub["username"],
            "anonymousName": pub["anonymousName"],
            "role": pub["role"],
            "isGuest": pub["isGuest"],
        })
        await server.bind_authenticated_conn(conn_id, pub)
        await asyncio.to_thread(
            log_server_event,
            "RECOVER",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=pub["userId"],
            anonymous_name=pub["anonymousName"],
            details="Khôi phục tài khoản thành công",
        )
        return {"message": "Khôi phục tài khoản thành công", **pub, "token": jwt_token}

    if action == "auth.logout":
        closed = server.state.unbind_user(conn_id)
        if closed:
            await server._notify_room_closed(closed)
        server.emit_ui("client_updated", conn.to_dict())
        return {"message": "Đã đăng xuất thành công."}

    if action == "auth.me":
        user = await _verify_live_user(token, conn_id, server)
        return {"user": user}

    if action == "user.avatar.presets":
        return {"avatars": PRESET_AVATARS}

    if action == "posts.presets":
        return {"images": PRESET_POST_IMAGES}

    user = await _verify_live_user(token, conn_id, server)
    uid = user["userId"]
    user_role = user.get("role", "user")

    # ---- MEDIA FETCH (Authenticated Desktop TCP image loading with path-traversal + ext guard) ----
    if action == "media.fetch":
        raw_path = str(payload.get("path") or "").split("?", 1)[0].strip()
        if not raw_path:
            raise ActionError(400, "Thiếu đường dẫn ảnh.")
        rel = raw_path.lstrip("/")
        if rel.startswith("images/"):
            rel = rel[len("images/"):]
        else:
            raise ActionError(403, "Chỉ được truy cập tài nguyên ảnh hợp lệ trong /images/.")

        candidate = (STATIC_IMAGES_DIR / rel).resolve()
        try:
            candidate.relative_to(STATIC_IMAGES_DIR)
        except ValueError as exc:
            raise ActionError(403, "Đường dẫn tài nguyên không hợp lệ.") from exc

        if candidate.suffix.lower() not in (ALLOWED_IMAGE_EXTS | {".svg"}):
            raise ActionError(403, "Định dạng tài nguyên không được phép tải qua media.fetch.")

        if not candidate.is_file():
            raise ActionError(404, "Không tìm thấy tệp ảnh trên Server.")

        data = await asyncio.to_thread(candidate.read_bytes)
        mime, _ = mimetypes.guess_type(str(candidate))
        return {
            "path": f"/images/{rel}",
            "mime": mime or "application/octet-stream",
            "data_b64": base64.b64encode(data).decode("ascii"),
        }

    # ---- USER PROFILE ----
    if action == "user.profile.get":
        user_data = await asyncio.to_thread(get_user_by_id, uid)
        if not user_data:
            raise ActionError(404, "Không tìm thấy thông tin người dùng.")
        posts = await asyncio.to_thread(get_posts_by_user_id, uid)
        total_posts = len(posts.get("posts", [])) if isinstance(posts, dict) else len(posts)
        pub = _public_user_dict(user_data)
        pub["totalPosts"] = total_posts
        return {"user": pub}

    if action == "user.profile.update":
        anon_name = payload.get("anonymousName")
        if anon_name is not None:
            clean_name = str(anon_name).strip()
            if len(clean_name) < 2 or len(clean_name) > 50:
                raise ActionError(400, "Bút danh ẩn danh phải có độ dài từ 2 đến 50 ký tự.")
            anon_name = clean_name

        clean_email = None
        if "recoveryEmail" in payload and payload["recoveryEmail"] is not None:
            raw_em = str(payload["recoveryEmail"]).strip().lower()
            if raw_em:
                if "@" not in raw_em or "." not in raw_em.split("@")[-1]:
                    raise ActionError(400, "Email không đúng định dạng hợp lệ.")
                clean_email = raw_em
            else:
                clean_email = ""

        avatar_url = _validate_image_asset_url(payload.get("avatarUrl"))
        updated = await asyncio.to_thread(
            update_user_profile,
            user_id=uid,
            anonymous_name=anon_name,
            avatar_url=avatar_url,
            bio=str(payload["bio"]).strip()[:300] if payload.get("bio") is not None else None,
            recovery_email=clean_email if "recoveryEmail" in payload else None,
        )
        pub = _public_user_dict(updated)
        conn.anonymous_name = pub["anonymousName"]
        conn.avatar = pub["avatarUrl"]
        server.emit_ui("client_updated", conn.to_dict())
        return {"message": "Cập nhật hồ sơ thành công", "user": pub}

    if action == "user.avatar.upload":
        img_url = await asyncio.to_thread(
            _save_uploaded_image_bytes,
            "avatar",
            str(payload.get("filename") or "avatar.png"),
            str(payload.get("data_b64") or ""),
            MAX_AVATAR_BYTES,
        )
        return {"message": "Đã tải ảnh đại diện lên thành công.", "avatarUrl": img_url}

    if action == "user.password.change":
        cur_pw = str(payload.get("currentPassword") or "")
        new_pw = str(payload.get("newPassword") or "")
        if len(new_pw) < 6:
            raise ActionError(400, "Mật khẩu mới phải có ít nhất 6 ký tự.")
        db_user = await asyncio.to_thread(get_user_by_id, uid)
        stored_hash = (db_user or {}).get("password_hash") or (db_user or {}).get("passwordHash")
        if not stored_hash:
            raise ActionError(400, "Tài khoản khách chưa đặt mật khẩu.")
        ok_pw = False
        try:
            ok_pw = bcrypt.checkpw(cur_pw.encode("utf-8"), stored_hash.encode("utf-8"))
        except Exception:
            pass
        if not ok_pw:
            raise ActionError(400, "Mật khẩu hiện tại không chính xác.")
        new_hash = bcrypt.hashpw(new_pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        await asyncio.to_thread(change_password, uid, new_hash)
        return {"message": "Đổi mật khẩu thành công."}

    if action == "user.recovery.regenerate":
        res = await asyncio.to_thread(regenerate_recovery_code, uid)
        return {"message": "Đã tạo mã khôi phục mới thành công.", "recoveryCode": res["newRecoveryCode"]}

    if action == "user.account.delete":
        await asyncio.to_thread(update_user_status, uid, "DELETED")
        closed = server.state.unbind_user(conn_id)
        if closed:
            await server._notify_room_closed(closed)
        server.emit_ui("client_updated", conn.to_dict())
        return {"message": "Tài khoản của bạn đã được đóng an toàn."}

    # ---- POSTS ----
    if action == "posts.upload_image":
        img_url = await asyncio.to_thread(
            _save_uploaded_image_bytes,
            "post",
            str(payload.get("filename") or "post.png"),
            str(payload.get("data_b64") or ""),
            MAX_POST_IMAGE_BYTES,
        )
        return {"message": "Đã tải ảnh lên thành công.", "imageUrl": img_url}

    if action == "posts.list":
        page = max(1, int(payload.get("page") or 1))
        limit = max(1, min(100, int(payload.get("limit") or 12)))
        return await asyncio.to_thread(
            get_approved_posts,
            mood_tag=payload.get("moodTag"),
            keyword=payload.get("keyword"),
            page=page,
            limit=limit,
            current_user_id=uid,
        )

    if action == "posts.mine":
        page = payload.get("page")
        limit = payload.get("limit")
        res = await asyncio.to_thread(get_posts_by_user_id, uid, current_user_id=uid, page=page, limit=limit)
        return res if isinstance(res, dict) else {"posts": res}

    if action == "posts.saved":
        page = payload.get("page")
        limit = payload.get("limit")
        res = await asyncio.to_thread(get_saved_posts, uid, page=page, limit=limit)
        return res if isinstance(res, dict) else {"posts": res}

    if action == "posts.get":
        post_id = str(payload.get("postId") or "").strip()
        post = await asyncio.to_thread(get_post_by_id, post_id, uid)
        if not post:
            raise ActionError(404, "Không tìm thấy bài viết.")
        if post.get("is_private") and post.get("user_id") != uid and user.get("role") != "admin":
            raise ActionError(403, "Bài viết này ở chế độ riêng tư (Chỉ mình tôi).")
        comments = await asyncio.to_thread(get_comments_by_post_id, post_id)
        return {"post": post, "comments": comments}

    if action == "posts.create":
        rate_limiter.check(f"post:{uid}", 15)
        clean_content = str(payload.get("content") or "").strip()
        if not clean_content:
            raise ActionError(400, "Nội dung tâm sự không được để trống.")
        post_id = str(uuid.uuid4())
        mood_tag = str(payload.get("moodTag") or "Buồn bã").strip()[:30]
        is_private = bool(payload.get("isPrivate"))
        image_url = _validate_image_asset_url(payload.get("imageUrl"))

        new_post = await asyncio.to_thread(
            create_post,
            post_id=post_id,
            user_id=uid,
            mood_tag=mood_tag,
            content=clean_content,
            image_url=image_url,
            is_private=is_private,
            status="PENDING",
        )

        ai_result = await inspect_and_comfort(clean_content)
        ai_category = str(ai_result.get("category") or "SAFE")
        ai_severity = str(ai_result.get("severity") or "LOW")
        if ai_result.get("is_toxic") or not ai_result.get("approved"):
            is_crisis = bool(ai_result.get("crisis_detected"))
            reason = _format_moderation_error(
                ai_result,
                "Nội dung không phù hợp với tiêu chuẩn an toàn cộng đồng.",
            )
            await asyncio.to_thread(
                update_post_status,
                post_id,
                "REJECTED",
                reason[:250],
                ai_category=ai_category,
                ai_severity=ai_severity,
            )
            await _log_ai_moderation_event(
                conn_id,
                conn,
                uid,
                user["anonymousName"],
                "AI_MOD_CRISIS" if is_crisis else "AI_MOD_REJECTED",
                f"Từ chối bài {post_id[:8]} [{ai_category}/{ai_severity}]: {reason[:200]}",
            )
            notif = await asyncio.to_thread(
                create_notification,
                user_id=uid,
                title="⚠️ Bài viết chưa được AI duyệt",
                message=f"Heli AI đã từ chối hiển thị công khai: {reason}. Bạn vẫn xem được trong 'Bài viết của tôi'.",
                notif_type="POST_REJECTED",
            )
            await server.push_notification_to_user(uid, notif)
            server.emit_ui("posts_updated", {"postId": post_id, "status": "REJECTED"})
            raise ActionError(400, reason)

        await asyncio.to_thread(
            update_post_status,
            post_id,
            "APPROVED",
            None,
            ai_category=ai_category,
            ai_severity=ai_severity,
        )
        new_post["status"] = "APPROVED"
        new_post["aiCategory"] = ai_category
        new_post["aiSeverity"] = ai_severity
        await _log_ai_moderation_event(
            conn_id,
            conn,
            uid,
            user["anonymousName"],
            "AI_MOD_APPROVED",
            f"Duyệt bài {post_id[:8]} [{ai_category}/{ai_severity}]",
        )
        notif_ok = await asyncio.to_thread(
            create_notification,
            user_id=uid,
            title="🤖 Bài viết đã được AI duyệt tự động",
            message="Tâm sự của bạn đã vượt qua bộ lọc an toàn.",
            notif_type="POST_APPROVED",
        )
        await server.push_notification_to_user(uid, notif_ok)

        comfort_comment = None
        if ai_result.get("comfort_message"):
            comfort_comment = await asyncio.to_thread(
                create_comment,
                comment_id=str(uuid.uuid4()),
                post_id=post_id,
                author_name="Heli AI Buddy",
                content=ai_result["comfort_message"],
                is_ai_bot=True,
            )
            notif_c = await asyncio.to_thread(
                create_notification,
                user_id=uid,
                title="💬 Heli AI Buddy đã để lại lời an ủi",
                message=f'Heli AI nhắn gửi: "{ai_result["comfort_message"]}"',
                notif_type="AI_COMFORT",
            )
            await server.push_notification_to_user(uid, notif_c)

        refreshed = await asyncio.to_thread(get_post_by_id, post_id, uid)
        if not is_private:
            await server.broadcast_event("feed.new_post", {"post": refreshed or new_post}, skip_conn_id=conn_id)
        server.emit_ui("posts_updated", {"postId": post_id, "status": "APPROVED"})
        return {
            "message": "Tâm sự riêng tư của bạn đã được lưu an toàn." if is_private else "Bài viết tâm sự đã được chia sẻ thành công.",
            "post": refreshed or new_post,
            "comfortMessage": ai_result.get("comfort_message"),
            "comfortComment": comfort_comment,
        }

    if action == "posts.update":
        post_id = str(payload.get("postId") or "").strip()
        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            raise ActionError(404, "Bài viết không tồn tại.")
        is_admin = user.get("role") == "admin"
        if not is_admin and post.get("user_id") != uid:
            raise ActionError(403, "Bạn chỉ có quyền chỉnh sửa bài viết của chính mình.")
        new_content = payload.get("content")
        clean_new = new_content.strip() if isinstance(new_content, str) and new_content.strip() else None
        content_changed = bool(clean_new and clean_new != post.get("content"))
        ai_category = None
        ai_severity = None
        if content_changed:
            assert clean_new is not None
            ai_res = await inspect_and_comfort(clean_new)
            ai_category = str(ai_res.get("category") or "SAFE")
            ai_severity = str(ai_res.get("severity") or "LOW")
            if ai_res.get("is_toxic") or not ai_res.get("approved"):
                is_crisis = bool(ai_res.get("crisis_detected"))
                reason = _format_moderation_error(ai_res, "Nội dung chỉnh sửa không phù hợp.")
                await _log_ai_moderation_event(
                    conn_id,
                    conn,
                    uid,
                    user["anonymousName"],
                    "AI_MOD_CRISIS" if is_crisis else "AI_MOD_REJECTED",
                    f"Từ chối sửa bài {post_id[:8]} [{ai_category}/{ai_severity}]: {reason[:200]}",
                )
                raise ActionError(400, reason)
        updated = await asyncio.to_thread(
            update_post,
            post_id=post_id,
            user_id=uid,
            content=clean_new,
            mood_tag=payload.get("moodTag"),
            image_url=_validate_image_asset_url(payload.get("imageUrl")) if "imageUrl" in payload else None,
            is_private=payload.get("isPrivate"),
            is_admin=is_admin,
        )
        if content_changed:
            await asyncio.to_thread(
                update_post_status,
                post_id,
                "APPROVED",
                None,
                ai_category=ai_category,
                ai_severity=ai_severity,
            )
            updated = await asyncio.to_thread(get_post_by_id, post_id, uid)
            await _log_ai_moderation_event(
                conn_id,
                conn,
                uid,
                user["anonymousName"],
                "AI_MOD_APPROVED",
                f"Duyệt sửa bài {post_id[:8]} [{ai_category}/{ai_severity}]",
            )
        server.emit_ui("posts_updated", {"postId": post_id})
        return {"message": "Cập nhật bài viết thành công.", "post": updated}

    if action == "posts.delete":
        post_id = str(payload.get("postId") or "").strip()
        try:
            await asyncio.to_thread(delete_post, post_id, user_id=uid, is_admin=(user.get("role") == "admin"))
        except PermissionError as pe:
            raise ActionError(403, str(pe)) from pe
        except ValueError as ve:
            raise ActionError(404, str(ve)) from ve
        server.emit_ui("posts_updated", {"postId": post_id, "deleted": True})
        return {"message": "Đã xóa bài viết thành công."}

    if action == "posts.like":
        post_id = str(payload.get("postId") or "").strip()
        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            raise ActionError(404, "Bài viết không tồn tại.")
        _ensure_post_accessible(post, uid, user_role, require_approved=True)
        res = await asyncio.to_thread(toggle_like_post, post_id, uid)
        author_id = post.get("userId") or post.get("user_id")
        if res["liked"] and author_id and author_id != uid:
            notif = await asyncio.to_thread(
                create_notification,
                user_id=author_id,
                title="❤️ Lượt thích mới cho tâm sự của bạn",
                message="Một người bạn ẩn danh vừa thả tim bài viết của bạn.",
                notif_type="LIKE",
            )
            await server.push_notification_to_user(author_id, notif)
        return {"liked": res["liked"], "likeCount": res["likeCount"]}

    if action == "posts.save":
        post_id = str(payload.get("postId") or "").strip()
        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            raise ActionError(404, "Bài viết không tồn tại.")
        _ensure_post_accessible(post, uid, user_role, require_approved=True)
        res = await asyncio.to_thread(toggle_save_post, post_id, uid)
        return {"saved": res["saved"]}

    if action == "posts.report":
        post_id = str(payload.get("postId") or "").strip()
        reason = str(payload.get("reason") or "").strip()
        if not reason:
            raise ActionError(400, "Vui lòng cung cấp lý do báo cáo vi phạm.")
        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            raise ActionError(404, "Bài viết không tồn tại.")
        _ensure_post_accessible(post, uid, user_role, require_approved=True)
        details = str(payload.get("details") or "").strip() or None
        rep = await asyncio.to_thread(
            report_post,
            report_id=str(uuid.uuid4()),
            post_id=post_id,
            reporter_id=uid,
            reason=reason,
            details=details,
        )
        await asyncio.to_thread(
            log_server_event,
            "REPORT_CREATED",
            conn_id=conn_id,
            ip_address=conn.ip,
            port=conn.port,
            user_id=uid,
            anonymous_name=user["anonymousName"],
            details=f"Báo cáo bài {post_id[:8]}: {reason}",
        )
        server.emit_ui("report_created", {"reportId": rep["id"], "postId": post_id, "reason": reason})
        return {"message": "Báo cáo vi phạm đã được gửi đến Ban quản trị kiểm duyệt.", "reportId": rep["id"]}

    if action == "posts.comments.create":
        rate_limiter.check(f"post:{uid}", 15)
        post_id = str(payload.get("postId") or "").strip()
        clean_content = str(payload.get("content") or "").strip()
        if not clean_content:
            raise ActionError(400, "Nội dung bình luận không được để trống.")
        post = await asyncio.to_thread(get_post_by_id, post_id)
        if not post:
            raise ActionError(404, "Bài viết không tồn tại.")
        _ensure_post_accessible(post, uid, user_role, require_approved=True)
        ai_res = await inspect_and_comfort(clean_content)
        if ai_res.get("is_toxic") or not ai_res.get("approved"):
            is_crisis = bool(ai_res.get("crisis_detected"))
            ai_category = str(ai_res.get("category") or "PROFANITY")
            ai_severity = str(ai_res.get("severity") or "MEDIUM")
            reason = _format_moderation_error(ai_res, "Bình luận chứa từ ngữ không phù hợp.")
            await _log_ai_moderation_event(
                conn_id,
                conn,
                uid,
                user["anonymousName"],
                "AI_COMMENT_REJECTED",
                f"Từ chối bình luận ở bài {post_id[:8]} [{ai_category}/{ai_severity}]: {reason[:200]}",
            )
            if is_crisis:
                await _log_ai_moderation_event(
                    conn_id,
                    conn,
                    uid,
                    user["anonymousName"],
                    "AI_MOD_CRISIS",
                    f"Phát hiện khủng hoảng trong bình luận bài {post_id[:8]} [{ai_category}/{ai_severity}]",
                )
            raise ActionError(400, reason)
        comment = await asyncio.to_thread(
            create_comment,
            comment_id=str(uuid.uuid4()),
            post_id=post_id,
            parent_id=payload.get("parentId"),
            user_id=uid,
            author_name=user["anonymousName"],
            content=clean_content,
            is_ai_bot=False,
        )
        author_id = post.get("userId") or post.get("user_id")
        if author_id and author_id != uid:
            notif = await asyncio.to_thread(
                create_notification,
                user_id=author_id,
                title="💬 Bình luận mới trên bài viết của bạn",
                message=f'{user["anonymousName"]} vừa phản hồi: "{clean_content[:90]}"',
                notif_type="COMMENT",
            )
            await server.push_notification_to_user(author_id, notif)
        server.emit_ui("posts_updated", {"postId": post_id})
        return {"message": "Bình luận thành công", "comment": comment}

    if action == "posts.comments.delete":
        comment_id = str(payload.get("commentId") or "").strip()
        try:
            await asyncio.to_thread(delete_comment, comment_id, user_id=uid, is_admin=(user.get("role") == "admin"))
        except PermissionError as pe:
            raise ActionError(403, str(pe)) from pe
        except ValueError as ve:
            raise ActionError(404, str(ve)) from ve
        server.emit_ui("posts_updated", {"commentId": comment_id})
        return {"message": "Đã xóa bình luận thành công."}

    # ---- CHAT (Hybrid P2P Signaling + TCP Relay Fallback in RAM-only) ----
    if action == "chat.p2p.endpoint":
        _maybe_update_p2p_endpoint(server, conn_id, payload, require_port=True)
        server.emit_ui("client_updated", conn.to_dict())
        return {
            "ok": True,
            "p2pPort": conn.p2p_port,
            "p2pLocalIp": conn.p2p_local_ip,
            "p2pReady": conn.p2p_port > 0,
        }

    if action == "chat.seekers.list":
        seekers = server.state.get_available_seekers(exclude_conn_id=conn_id, exclude_user_id=uid)
        my_seeker = server.state.active_seekers.get(conn_id)
        return {
            "seekers": seekers,
            "isMySeekerActive": conn_id in server.state.active_seekers,
            "mySeekerData": dict(my_seeker) if my_seeker else None,
        }

    if action == "chat.seeker.register":
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        entry = server.state.set_seeker(
            conn_id,
            mood_tag=str(payload.get("moodTag") or "Lắng nghe"),
            mood_color=str(payload.get("moodColor") or "#00bc7d"),
            note=str(payload.get("note") or ""),
        )
        await server.broadcast_event(
            "seekers.updated",
            {"seekersCount": len(server.state.active_seekers) + len(DEFAULT_AI_SEEKERS)},
        )
        server.emit_ui("client_updated", conn.to_dict())
        return {"seeker": entry}

    if action == "chat.seeker.unregister":
        server.state.remove_seeker(conn_id)
        await server.broadcast_event(
            "seekers.updated",
            {"seekersCount": len(server.state.active_seekers) + len(DEFAULT_AI_SEEKERS)},
        )
        return {"ok": True}

    if action == "chat.queue.join":
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        topic = str(payload.get("topic") or "Tất cả")
        if conn.current_room_id:
            closed = server.state.close_room(conn.current_room_id, initiator_conn_id=conn_id, reason="Đối phương đã chuyển sang ghép đôi mới.")
            if closed:
                await server._notify_room_closed(closed)

        partner = server.state.join_queue(conn_id, topic=topic)
        if partner:
            partner_conn = server.state.get_connection(partner["connId"])
            room = server.state.create_room([conn_id, partner["connId"]], topic=topic)
            if partner_conn:
                await _finalize_human_match(server, room, conn, partner_conn)
            return {"status": "matched", "roomId": room.room_id, "transportMode": room.transport_mode}
        return {"status": "waiting", "message": "Đang tìm người tâm sự phù hợp..."}

    if action == "chat.queue.leave":
        server.state.leave_queue(conn_id)
        return {"status": "idle"}

    if action == "chat.request.send":
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        target_id = str(payload.get("targetId") or "").strip()
        topic = str(payload.get("topic") or "Tâm sự riêng tư")
        if not target_id or target_id == conn_id:
            raise ActionError(400, "ID người nhận không hợp lệ.")

        if target_id.startswith("seeker_mock_"):
            if conn.current_room_id:
                closed = server.state.close_room(conn.current_room_id, initiator_conn_id=conn_id, reason="Đối phương đã chuyển sang trò chuyện cùng AI.")
                if closed:
                    await server._notify_room_closed(closed)
            mock_peer = next((s for s in DEFAULT_AI_SEEKERS if s["id"] == target_id), DEFAULT_AI_SEEKERS[0])
            await server.send_event(conn_id, "chat.match_found", {
                "roomId": None,
                "role": "initiator",
                "peerName": mock_peer["anonymousName"],
                "peerAvatar": mock_peer["avatar"],
                "peerMood": mock_peer["moodTag"],
                "isMockPeer": True,
                "mockId": mock_peer["id"],
            })
            return {"status": "matched", "roomId": None, "isMockPeer": True, "mockId": mock_peer["id"]}

        target_conn = server.state.get_connection(target_id)
        if not target_conn or not target_conn.user_id:
            server.state.remove_seeker(target_id)
            raise ActionError(404, "Người bạn này hiện không còn trực tuyến.")
        if target_conn.current_room_id:
            raise ActionError(409, "Người bạn này hiện đang trong một cuộc trò chuyện khác.")

        if conn.current_room_id:
            closed = server.state.close_room(conn.current_room_id, initiator_conn_id=conn_id, reason="Đối phương đã chuyển sang cuộc trò chuyện khác.")
            if closed:
                await server._notify_room_closed(closed)

        server.state.add_pending_request(conn_id, target_id)
        await server.send_event(target_id, "chat.incoming_request", {
            "requesterConnId": conn_id,
            "requesterName": conn.anonymous_name,
            "requesterAvatar": conn.avatar,
            "moodTag": topic,
            "note": f"Bút danh {conn.anonymous_name} muốn kết nối trò chuyện cùng bạn.",
        })
        await server.send_event(conn_id, "chat.request_pending", {
            "targetName": target_conn.anonymous_name,
        })
        return {"status": "pending", "targetName": target_conn.anonymous_name}

    if action == "chat.request.respond":
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        requester_cid = str(payload.get("requesterConnId") or "").strip()
        accept = bool(payload.get("accept"))
        if not server.state.consume_pending_request(requester_cid, conn_id):
            raise ActionError(403, "Không tìm thấy lời mời kết nối hợp lệ hoặc lời mời đã hết hạn.")
        req_conn = server.state.get_connection(requester_cid)
        if not accept:
            if req_conn:
                await server.send_event(requester_cid, "chat.request_declined", {
                    "message": f"{conn.anonymous_name} hiện chưa thể nhận lời mời tâm sự.",
                })
            return {"accepted": False}

        if not req_conn or not req_conn.user_id:
            raise ActionError(404, "Người gửi lời mời đã ngắt kết nối.")
        if req_conn.current_room_id:
            raise ActionError(409, "Người gửi lời mời đã vào cuộc trò chuyện khác.")
        if conn.current_room_id:
            closed = server.state.close_room(conn.current_room_id, initiator_conn_id=conn_id, reason="Đối phương đã chấp nhận cuộc trò chuyện mới.")
            if closed:
                await server._notify_room_closed(closed)

        room = server.state.create_room([requester_cid, conn_id], topic="Tâm sự 1-1")
        await _finalize_human_match(server, room, req_conn, conn)
        await server.broadcast_event(
            "seekers.updated",
            {"seekersCount": len(server.state.active_seekers) + len(DEFAULT_AI_SEEKERS)},
        )
        return {"accepted": True, "roomId": room.room_id, "transportMode": room.transport_mode}

    if action == "chat.p2p.status":
        req_room_id = str(payload.get("roomId") or "").strip()
        mode = str(payload.get("mode") or "").strip().upper()
        if mode not in ("DIRECT", "RELAY"):
            raise ActionError(400, "Trạng thái kênh P2P phải là DIRECT hoặc RELAY.")
        room = server.state.get_room_for_conn(conn_id)
        if not room or (req_room_id and req_room_id != room.room_id):
            raise ActionError(404, "Bạn hiện không ở trong phòng chat hoạt động.")

        prev_mode = room.transport_mode
        server.state.set_room_transport_mode(room.room_id, mode)
        if mode == "DIRECT":
            if prev_mode != "DIRECT":
                await _log_ai_moderation_event(
                    conn_id,
                    conn,
                    uid,
                    user["anonymousName"],
                    "P2P_DIRECT_ESTABLISHED",
                    f"Thiết lập kênh P2P Direct cho phòng {room.room_id}",
                )
        else:
            reason = str(payload.get("reason") or "Không thể thiết lập P2P trực tiếp, đã chuyển sang kênh Relay an toàn.").strip()[:250]
            if prev_mode != "RELAY":
                await _log_ai_moderation_event(
                    conn_id,
                    conn,
                    uid,
                    user["anonymousName"],
                    "P2P_RELAY_FALLBACK",
                    f"Chuyển phòng {room.room_id} sang Relay RAM ({reason})",
                )
                for peer_cid in room.conn_ids:
                    if peer_cid != conn_id:
                        await server.send_event(peer_cid, "chat.p2p.fallback", {
                            "roomId": room.room_id,
                            "mode": "RELAY",
                            "reason": reason,
                        })

        server.emit_ui("room_opened", room.to_snapshot(include_messages=False))
        for cid in room.conn_ids:
            c_obj = server.state.get_connection(cid)
            if c_obj:
                server.emit_ui("client_updated", c_obj.to_dict())
        return {"ok": True, "roomId": room.room_id, "transportMode": room.transport_mode}

    if action == "chat.p2p.sync":
        _maybe_update_p2p_endpoint(server, conn_id, payload)
        room_id = str(payload.get("roomId") or "").strip()
        peer_user_id = str(payload.get("peerUserId") or "").strip()
        topic = str(payload.get("topic") or "Tâm sự 1-1").strip()[:50]
        if not room_id or not peer_user_id or peer_user_id == uid:
            raise ActionError(400, "Thiếu roomId hoặc peerUserId không hợp lệ.")
        peer_user = await asyncio.to_thread(get_user_by_id, peer_user_id)
        if not peer_user or peer_user.get("status") == "DELETED":
            raise ActionError(404, "Không tìm thấy người dùng đối phương.")
        if conn.current_room_id and conn.current_room_id != room_id:
            if not server.state._detach_direct_room_conn(conn):
                old_closed = server.state.close_room(
                    conn.current_room_id,
                    initiator_conn_id=conn_id,
                    reason="Đối phương đã chuyển phòng trò chuyện.",
                )
                if old_closed:
                    await server._notify_room_closed(old_closed)
        try:
            room = server.state.sync_direct_room(
                conn_id=conn_id,
                room_id=room_id,
                peer_user_id=peer_user_id,
                topic=topic,
                peer_anonymous_name=peer_user.get("anonymousName") or peer_user.get("anonymous_name"),
                peer_avatar=peer_user.get("avatarUrl") or peer_user.get("avatar_url"),
            )
        except PermissionError as pe:
            raise ActionError(403, str(pe)) from pe
        except ValueError as ve:
            raise ActionError(400, str(ve)) from ve
        assert room is not None
        server.emit_ui("room_opened", room.to_snapshot(include_messages=False))
        server.emit_ui("client_updated", conn.to_dict())
        return {
            "synced": True,
            "roomId": room.room_id,
            "transportMode": room.transport_mode,
            "messageCount": len(room.messages),
        }

    if action in ("chat.message.send", "chat.relay.send"):
        return await _relay_chat_message(server, conn_id, conn, uid, payload)

    if action == "chat.p2p_report":
        reason = str(payload.get("reason") or "").strip()
        target_user_id = str(payload.get("targetUserId") or "").strip()
        room_id = str(payload.get("roomId") or "").strip()
        details = str(payload.get("details") or "").strip() or None
        if not reason:
            raise ActionError(400, "Vui lòng cung cấp lý do báo cáo vi phạm.")
        if not target_user_id or target_user_id == uid:
            raise ActionError(400, "Mã người dùng bị báo cáo (targetUserId) không hợp lệ.")
        target_user = await asyncio.to_thread(get_user_by_id, target_user_id)
        if not target_user or target_user.get("status") == "DELETED":
            raise ActionError(404, "Không tìm thấy người dùng bị báo cáo.")

        evidence_snapshot = _format_p2p_evidence(payload.get("messages"))
        rep = await asyncio.to_thread(
            report_p2p_chat,
            report_id=str(uuid.uuid4()),
            reporter_id=uid,
            target_user_id=target_user_id,
            reason=reason[:250],
            evidence_snapshot=evidence_snapshot,
            details=details[:1000] if details else None,
        )
        await _log_ai_moderation_event(
            conn_id,
            conn,
            uid,
            user["anonymousName"],
            "P2P_REPORT_CREATED",
            f"Báo cáo P2P đối với {target_user_id[:8]} (phòng {room_id or 'N/A'}): {reason[:200]}",
        )
        server.emit_ui("report_created", {
            "reportId": rep["id"],
            "reportType": "P2P_CHAT",
            "targetUserId": target_user_id,
            "reason": reason,
        })
        return {"message": "Báo cáo vi phạm Chat P2P đã được gửi đến Ban quản trị kiểm duyệt.", "reportId": rep["id"]}

    if action == "chat.room.history":
        room = server.state.get_room_for_conn(conn_id)
        if not room:
            raise ActionError(404, "Không có phòng chat đang mở.")
        return {"roomId": room.room_id, "messages": server.state.get_room_messages(room.room_id)}

    if action == "chat.room.leave":
        if not conn.current_room_id:
            return {"closed": False}
        closed = server.state.close_room(
            conn.current_room_id,
            initiator_conn_id=conn_id,
            reason="Đối phương đã rời khỏi cuộc trò chuyện.",
        )
        if closed:
            await server._notify_room_closed(closed)
        return {"closed": True}

    if action == "chat.typing":
        room = server.state.get_room_for_conn(conn_id)
        if room:
            for peer_cid in room.conn_ids:
                if peer_cid != conn_id:
                    await server.send_event(peer_cid, "chat.typing", {
                        "roomId": room.room_id,
                        "isTyping": bool(payload.get("isTyping")),
                        "sender": conn.anonymous_name,
                    })
        return {"ok": True}

    # ---- AI BUDDY & SAFETY SHIELD (AI chats ARE persisted) ----
    if action == "ai.greet":
        rate_limiter.check(f"ai:{uid}", 30)
        mock_id = str(payload.get("mockId") or "seeker_mock_heli")
        bot_name, persona_desc = BOT_PERSONAS.get(mock_id, BOT_PERSONAS["seeker_mock_heli"])
        anon_name = user.get("anonymousName") or "bạn"
        if is_ai_configured:
            prompt = (
                f'Bạn là "{bot_name}" ({persona_desc}) trên nền tảng tâm sự ẩn danh Heli. '
                f'Hãy viết 1 lời chào mở đầu ấm áp, tự nhiên (2 câu ngắn, xưng "mình", gọi người dùng là "{anon_name}" hoặc "bạn"), '
                f'tránh câu sáo rỗng, để mời họ chia sẻ câu chuyện hôm nay.'
            )
            ai_text = await generate_ai_content(prompt)
            if ai_text and ai_text.strip():
                return {"greeting": ai_text.strip(), "aiPowered": True}
        fallback = generate_empathetic_fallback_reply("chào", bot_name, mock_id)
        return {"greeting": fallback, "aiPowered": False}

    if action == "ai.history":
        mock_id = str(payload.get("mockId") or "seeker_mock_heli")
        history = await asyncio.to_thread(get_ai_chat_history, uid, mock_id=mock_id)
        return {"messages": history}

    if action == "ai.chat":
        rate_limiter.check(f"ai:{uid}", 30)
        clean_msg = str(payload.get("message") or "").strip()
        if not clean_msg:
            raise ActionError(400, "Nội dung tin nhắn không được để trống.")
        mock_id = str(payload.get("mockId") or "seeker_mock_heli")
        default_bot_name, persona_desc = BOT_PERSONAS.get(mock_id, BOT_PERSONAS["seeker_mock_heli"])
        bot_name = str(payload.get("peerName") or default_bot_name)

        saved = await asyncio.to_thread(get_ai_chat_history, uid, mock_id=mock_id, limit=12)
        history_items = [
            {"sender": "Bạn" if m.get("sender") == "user" else "AI", "text": m.get("message", "")}
            for m in saved
        ]

        ai_powered = False
        reply = ""
        if is_ai_configured:
            try:
                system_instruction = (
                    f'Bạn là "{bot_name}" ({persona_desc}) trên nền tảng tâm sự ẩn danh Heli.\n'
                    '1. Bám sát chi tiết người dùng vừa nhắn và mạch hội thoại trước; trả lời tự nhiên bằng tiếng Việt (xưng "mình", gọi "bạn").\n'
                    '2. Không lặp máy móc các câu sáo rỗng.\n'
                    '3. Văn phong tự nhiên (2-4 câu), ấm áp, không phán xét.'
                )
                turns = _build_conversation_turns(history_items, clean_msg)
                ai_reply = await generate_ai_content(turns, system_instruction=system_instruction, thinking_level="minimal")
                if ai_reply and ai_reply.strip():
                    reply = ai_reply.strip()
                    ai_powered = True
            except Exception as exc:
                print(f"[TCP AI Chat] Gemini fallback: {exc}")

        if not reply:
            reply = generate_empathetic_fallback_reply(clean_msg, bot_name, mock_id, history_items=history_items)

        await asyncio.to_thread(save_ai_chat_turn, uid, clean_msg, reply, mock_id, bot_name)
        server.emit_ui("ai_chat_turn", {"userId": uid, "anonymousName": user["anonymousName"], "mockId": mock_id})
        return {"success": True, "reply": reply, "aiPowered": ai_powered}

    if action == "ai.safety_shield":
        rate_limiter.check(f"ai:{uid}", 30)
        messages = payload.get("messages")
        if not isinstance(messages, list) or len(messages) == 0:
            raise ActionError(400, "Không có tin nhắn nào để phân tích.")
        analysis = await analyze_chat_risk(messages)
        await asyncio.to_thread(
            log_safety_shield,
            log_id=str(uuid.uuid4()),
            user_id=uid,
            risk_level=analysis.get("risk_level", "SAFE"),
            emergency_alert=analysis.get("emergency_alert", False),
            flagged_issues=analysis.get("flagged_issues", []),
            advice=analysis.get("advice", ""),
        )
        if analysis.get("risk_level") in ("WARNING", "DANGER"):
            server.emit_ui("safety_alert", {"userId": uid, "anonymousName": user["anonymousName"], **analysis})
        return {"success": True, "result": analysis}

    # ---- MOOD & 7-DAY CHALLENGE ----
    if action == "mood.today":
        today_log = await asyncio.to_thread(get_today_mood_log, uid)
        return {"today": today_log, "hasCheckedIn": bool(today_log)}

    if action == "mood.checkin":
        mood = str(payload.get("mood") or "").strip()
        if not mood:
            raise ActionError(400, "Vui lòng chọn trạng thái cảm xúc.")
        intensity = max(1, min(5, int(payload.get("intensity") or 3)))
        note = str(payload.get("note") or "")[:500]
        log, is_update = await asyncio.to_thread(save_or_update_mood_log, uid, mood, intensity, note)
        raw_stats = await asyncio.to_thread(get_user_mood_stats, uid)
        stats = await generate_ai_mood_advice(raw_stats)
        msg = "Đã cập nhật cảm xúc hôm nay thành công! 🌟" if is_update else "Ghi nhận tâm trạng hôm nay thành công! 🌟"
        server.emit_ui("mood_updated", {"userId": uid, "mood": mood})
        return {"message": msg, "isUpdate": is_update, "log": log, "stats": stats}

    if action == "mood.history":
        days = max(1, min(90, int(payload.get("days") or 14)))
        history = await asyncio.to_thread(get_user_mood_history, uid, days=days)
        return {"history": history, "palette": MOOD_PALETTE}

    if action == "mood.stats":
        raw_stats = await asyncio.to_thread(get_user_mood_stats, uid)
        stats = await generate_ai_mood_advice(raw_stats)
        return {"stats": stats}

    if action == "mood.challenge.list":
        challenge = await asyncio.to_thread(get_user_challenges, uid)
        return {"challenge": challenge}

    if action == "mood.challenge.toggle":
        day_index = int(payload.get("dayIndex") or 0)
        sub_task_id = payload.get("subTaskId")
        allow_future = bool(payload.get("allowFuture"))
        try:
            result = await asyncio.to_thread(toggle_challenge_task, uid, day_index, sub_task_id, allow_future=allow_future)
        except ValueError as ve:
            raise ActionError(400, str(ve)) from ve
        updated = await asyncio.to_thread(get_user_challenges, uid)
        return {"result": result, "challenge": updated}

    # ---- NOTIFICATIONS ----
    if action == "notifications.list":
        limit = max(1, min(100, int(payload.get("limit") or 30)))
        notifs = await asyncio.to_thread(get_user_notifications, user_id=uid, limit=limit)
        unread = await asyncio.to_thread(get_unread_count, user_id=uid)
        return {"notifications": notifs, "unreadCount": unread}

    if action == "notifications.read":
        notif_id = str(payload.get("notifId") or "").strip()
        await asyncio.to_thread(mark_notification_as_read, notif_id=notif_id, user_id=uid)
        unread = await asyncio.to_thread(get_unread_count, user_id=uid)
        return {"unreadCount": unread}

    if action == "notifications.read_all":
        await asyncio.to_thread(mark_all_notifications_as_read, user_id=uid)
        return {"unreadCount": 0}

    raise ActionError(404, f"Lệnh TCP '{action}' không được hỗ trợ.")
