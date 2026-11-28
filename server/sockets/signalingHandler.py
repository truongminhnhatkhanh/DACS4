import time
import uuid
from http.cookies import SimpleCookie
import jwt
import socketio
from server.config import env
from server.models.userModel import get_user_by_id
from server.sockets.socketState import (
    DEFAULT_MOCK_SEEKERS,
    active_rooms,
    active_seekers,
    cleanup_stale_room,
    disconnect_user_sockets,
    get_available_seekers,
    is_sid_live,
    pop_live_waiting_partner,
    remove_from_waiting_queue,
    sid_current_room,
    sio,
    teardown_room_for_sid,
    user_sockets_map,
    waiting_queue,
)


async def _relay_webrtc_signal(event_name: str, sid: str, room_id: str, payload: dict):
    """Forward WebRTC SDP/ICE signaling messages inside an active room."""
    if room_id and room_id in active_rooms and sid in active_rooms[room_id]:
        await sio.emit(event_name, {"roomId": room_id, **payload}, to=room_id, skip_sid=sid)


@sio.event
async def connect(sid, environ, auth):
    token = auth.get("token") if isinstance(auth, dict) else None

    if not token and "HTTP_COOKIE" in environ:
        cookie = SimpleCookie()
        try:
            cookie.load(environ["HTTP_COOKIE"])
            if "session_token" in cookie:
                token = cookie["session_token"].value
        except Exception:
            pass

    if not token:
        user_id = f"guest_socket_{uuid.uuid4().hex[:8]}"
        user_data = {
            "userId": user_id,
            "username": None,
            "anonymousName": f"Lữ Khách {uuid.uuid4().hex[:4]}",
            "avatar": "/images/avatars/avatar_fox.svg",
            "role": "user",
            "status": "ACTIVE",
        }
        await sio.save_session(sid, {"user": user_data})
        user_sockets_map.setdefault(user_id, set()).add(sid)
        print(f"[Socket] Kết nối khách vãng lai: {user_data['anonymousName']} ({sid})")
        return

    try:
        payload = jwt.decode(token, env.JWT_SECRET, algorithms=[env.JWT_ALGORITHM])
        user_id = payload.get("userId")
        live_user = get_user_by_id(user_id)

        if not live_user or live_user.get("status") == "DELETED":
            raise socketio.exceptions.ConnectionRefusedError("Tài khoản không tồn tại hoặc đã bị xóa")
        if live_user.get("status") == "SUSPENDED":
            raise socketio.exceptions.ConnectionRefusedError("Tài khoản đã bị tạm khóa do vi phạm tiêu chuẩn an toàn")

        user_data = {
            "userId": live_user.get("id"),
            "username": live_user.get("username"),
            "anonymousName": live_user.get("anonymous_name"),
            "avatar": live_user.get("avatar_url") or "/images/avatars/avatar_whale.svg",
            "role": live_user.get("role", "user"),
            "status": live_user.get("status"),
        }

        await sio.save_session(sid, {"user": user_data})
        user_sockets_map.setdefault(user_id, set()).add(sid)
        print(f"[Socket] Kết nối mới từ: {user_data['anonymousName']} ({user_id}) [Active: {len(user_sockets_map[user_id])}]")
    except socketio.exceptions.ConnectionRefusedError:
        raise
    except Exception as e:
        print(f"[Socket Auth] Token verify failed: {e}")
        raise socketio.exceptions.ConnectionRefusedError("Token phiên không hợp lệ hoặc đã hết hạn")


@sio.event
async def disconnect(sid):
    session = await sio.get_session(sid)
    user = session.get("user") if session else None
    if user:
        print(f"[Socket] Ngắt kết nối: {user.get('anonymousName')}")
        user_id = user.get("userId")
        if user_id in user_sockets_map:
            user_sockets_map[user_id].discard(sid)
            if not user_sockets_map[user_id]:
                del user_sockets_map[user_id]

    remove_from_waiting_queue(sid)

    was_seeker = sid in active_seekers
    active_seekers.pop(sid, None)
    if was_seeker:
        await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})

    await teardown_room_for_sid(sid, "Đối phương đã rời khỏi cuộc trò chuyện.")


@sio.on("get-seekers")
@sio.on("get_seekers")
async def get_seekers(sid):
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}
    user_id = user.get("userId")
    seekers = get_available_seekers(exclude_sid=sid, exclude_user_id=user_id)
    await sio.emit(
        "seekers-list",
        {
            "seekers": seekers,
            "isMySeekerActive": sid in active_seekers,
            "mySeekerData": active_seekers.get(sid),
        },
        to=sid,
    )


@sio.on("register-seeker")
@sio.on("register_seeker")
async def register_seeker(sid, data=None):
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}
    data = data or {}

    seeker_entry = {
        "id": sid,
        "socketId": sid,
        "userId": user.get("userId"),
        "anonymousName": user.get("anonymousName"),
        "avatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
        "moodTag": data.get("moodTag") or "Lắng nghe",
        "moodColor": data.get("moodColor") or "#00bc7d",
        "note": str(data.get("note") or "Sẵn sàng lắng nghe mọi nỗi niềm của bạn...")[:200],
        "createdAt": int(time.time() * 1000),
        "isBot": False,
    }

    active_seekers[sid] = seeker_entry
    print(f"[Seeker] {user.get('anonymousName')} đã bật trạng thái 'Chấp nhận tâm sự'")
    await sio.emit("seeker-registered", {"success": True, "seeker": seeker_entry}, to=sid)
    await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})


@sio.on("unregister-seeker")
@sio.on("unregister_seeker")
async def unregister_seeker(sid):
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}
    if sid in active_seekers:
        del active_seekers[sid]
        print(f"[Seeker] {user.get('anonymousName')} đã tắt trạng thái 'Chấp nhận tâm sự'")
        await sio.emit("seeker-unregistered", {"success": True}, to=sid)
        await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})


@sio.on("request-chat")
@sio.on("request_chat")
async def request_chat(sid, data):
    target_id = (data or {}).get("targetId")
    topic = (data or {}).get("topic")
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}

    if not target_id or target_id == sid:
        await sio.emit("chat-request-rejected", {"message": "ID người nhận không hợp lệ."}, to=sid)
        return

    await cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await teardown_room_for_sid(sid, "Đối phương đã chuyển sang cuộc trò chuyện khác.")

    if str(target_id).startswith("seeker_mock_"):
        mock_peer = next((s for s in DEFAULT_MOCK_SEEKERS if s["id"] == target_id), DEFAULT_MOCK_SEEKERS[0])
        room_id = f"room_{uuid.uuid4()}"

        await sio.enter_room(sid, room_id)
        active_rooms[room_id] = {sid}
        sid_current_room[sid] = room_id
        remove_from_waiting_queue(sid)
        active_seekers.pop(sid, None)

        print(f"[Socket] Kết nối {user.get('anonymousName')} với {mock_peer['anonymousName']} tại {room_id}")
        await sio.emit(
            "match-found",
            {
                "roomId": room_id,
                "role": "offerer",
                "peerName": mock_peer["anonymousName"],
                "peerAvatar": mock_peer["avatar"],
                "peerMood": mock_peer["moodTag"],
                "isMockPeer": True,
                "mockId": mock_peer["id"],
            },
            to=sid,
        )
        return

    if not await is_sid_live(target_id):
        active_seekers.pop(target_id, None)
        remove_from_waiting_queue(target_id)
        await cleanup_stale_room(target_id)
        await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})
        await sio.emit(
            "chat-request-rejected",
            {"message": "Người bạn này vừa rời khỏi hoặc không còn trực tuyến. Vui lòng chọn người khác."},
            to=sid,
        )
        return

    target_session = await sio.get_session(target_id)
    await cleanup_stale_room(target_id)
    if sid_current_room.get(target_id):
        await sio.emit(
            "chat-request-rejected",
            {"message": "Người bạn này hiện đang trong một cuộc trò chuyện khác. Hãy thử chọn người khác nhé!"},
            to=sid,
        )
        return

    target_user = target_session.get("user", {})
    await sio.emit(
        "incoming-chat-request",
        {
            "requesterSocketId": sid,
            "requesterName": user.get("anonymousName"),
            "requesterAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
            "moodTag": topic or "Tâm sự riêng tư",
            "note": f"Bút danh {user.get('anonymousName')} muốn kết nối trò chuyện cùng bạn.",
        },
        to=target_id,
    )
    await sio.emit(
        "chat-request-pending",
        {"targetName": target_user.get("anonymousName") or "Người bạn ẩn danh"},
        to=sid,
    )


@sio.on("accept-chat-request")
@sio.on("accept_chat_request")
async def accept_chat_request(sid, data):
    requester_sid = (data or {}).get("requesterSocketId")
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}

    if not requester_sid or requester_sid == sid or not await is_sid_live(requester_sid):
        if requester_sid:
            active_seekers.pop(requester_sid, None)
            remove_from_waiting_queue(requester_sid)
            await cleanup_stale_room(requester_sid)
        await sio.emit("chat-request-failed", {"message": "Người gửi lời mời đã ngắt kết nối hoặc hủy yêu cầu."}, to=sid)
        return

    await cleanup_stale_room(requester_sid)
    if sid_current_room.get(requester_sid):
        await sio.emit("chat-request-failed", {"message": "Người gửi lời mời hiện đã kết nối vào cuộc trò chuyện khác."}, to=sid)
        return

    await cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await teardown_room_for_sid(sid, "Đối phương đã chấp nhận cuộc trò chuyện mới.")

    requester_session = await sio.get_session(requester_sid)
    requester_user = requester_session.get("user", {})
    room_id = f"room_{uuid.uuid4()}"

    await sio.enter_room(sid, room_id)
    await sio.enter_room(requester_sid, room_id)

    active_rooms[room_id] = {sid, requester_sid}
    sid_current_room[sid] = room_id
    sid_current_room[requester_sid] = room_id

    active_seekers.pop(sid, None)
    active_seekers.pop(requester_sid, None)
    remove_from_waiting_queue(sid, requester_sid)

    print(f"[Socket] Khởi tạo phòng chat thành công giữa {requester_user.get('anonymousName')} và {user.get('anonymousName')} tại {room_id}")

    await sio.emit(
        "match-found",
        {
            "roomId": room_id,
            "role": "offerer",
            "peerName": user.get("anonymousName"),
            "peerAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
            "isMockPeer": False,
        },
        to=requester_sid,
    )
    await sio.emit(
        "match-found",
        {
            "roomId": room_id,
            "role": "answerer",
            "peerName": requester_user.get("anonymousName"),
            "peerAvatar": requester_user.get("avatar") or "/images/avatars/avatar_whale.svg",
            "isMockPeer": False,
        },
        to=sid,
    )
    await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})


@sio.on("decline-chat-request")
@sio.on("decline_chat_request")
async def decline_chat_request(sid, data):
    requester_sid = (data or {}).get("requesterSocketId")
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}
    if requester_sid:
        await sio.emit(
            "chat-request-declined",
            {"message": f"{user.get('anonymousName')} hiện chưa thể nhận lời mời tâm sự. Hãy thử chọn người khác nhé!"},
            to=requester_sid,
        )


@sio.on("join-queue")
@sio.on("join_queue")
async def join_queue(sid, data=None):
    topic = (data or {}).get("topic") or "Tất cả"
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}

    await cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await teardown_room_for_sid(sid, "Đối phương đã tham gia ghép đôi mới.")

    remove_from_waiting_queue(sid)
    partner = await pop_live_waiting_partner(sid)

    if partner:
        room_id = f"room_{uuid.uuid4()}"
        await sio.enter_room(sid, room_id)
        await sio.enter_room(partner["sid"], room_id)

        active_rooms[room_id] = {sid, partner["sid"]}
        sid_current_room[sid] = room_id
        sid_current_room[partner["sid"]] = room_id

        active_seekers.pop(sid, None)
        active_seekers.pop(partner["sid"], None)

        print(f"[Socket] Ghép đôi ngẫu nhiên thành công: {user.get('anonymousName')} và {partner['user'].get('anonymousName')} tại {room_id}")

        await sio.emit(
            "match-found",
            {
                "roomId": room_id,
                "role": "offerer",
                "peerName": partner["user"].get("anonymousName"),
                "peerAvatar": partner["user"].get("avatar") or "/images/avatars/avatar_whale.svg",
                "isMockPeer": False,
            },
            to=sid,
        )
        await sio.emit(
            "match-found",
            {
                "roomId": room_id,
                "role": "answerer",
                "peerName": user.get("anonymousName"),
                "peerAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
                "isMockPeer": False,
            },
            to=partner["sid"],
        )
    else:
        waiting_queue.append({"sid": sid, "user": user, "topic": topic})
        await sio.emit("queue-status", {"status": "waiting", "message": "Đang tìm kiếm người trò chuyện phù hợp..."}, to=sid)
        print(f"[Socket] {user.get('anonymousName')} đã vào hàng đợi ({len(waiting_queue)} người)")


@sio.on("leave-queue")
@sio.on("leave_queue")
async def leave_queue(sid):
    remove_from_waiting_queue(sid)
    await sio.emit("queue-status", {"status": "idle"}, to=sid)


@sio.on("signal-offer")
@sio.on("signal_offer")
async def signal_offer(sid, data):
    payload = data or {}
    await _relay_webrtc_signal("signal-offer", sid, payload.get("roomId"), {"sdp": payload.get("sdp")})


@sio.on("signal-answer")
@sio.on("signal_answer")
async def signal_answer(sid, data):
    payload = data or {}
    await _relay_webrtc_signal("signal-answer", sid, payload.get("roomId"), {"sdp": payload.get("sdp")})


@sio.on("signal-ice-candidate")
@sio.on("signal_ice_candidate")
async def signal_ice_candidate(sid, data):
    payload = data or {}
    candidate = payload.get("candidate")
    if candidate:
        await _relay_webrtc_signal("signal-ice-candidate", sid, payload.get("roomId"), {"candidate": candidate})


@sio.on("p2p-relay-message")
@sio.on("p2p_relay_message")
async def p2p_relay_message(sid, data):
    """Ephemeral RAM-only message relay fallback when symmetric NAT blocks WebRTC ICE. Never persisted."""
    payload = data or {}
    room_id = payload.get("roomId")
    text = payload.get("text")
    if not room_id or not isinstance(text, str) or not text.strip():
        return
    if room_id not in active_rooms or sid not in active_rooms[room_id]:
        return

    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}
    sender_name = user.get("anonymousName") or payload.get("sender") or "Người bạn ẩn danh"
    timestamp = payload.get("timestamp") or int(time.time() * 1000)

    await sio.emit(
        "p2p-relay-message",
        {
            "roomId": room_id,
            "sender": sender_name,
            "text": text[:4000],
            "timestamp": timestamp,
        },
        to=room_id,
        skip_sid=sid,
    )


@sio.on("leave-room")
@sio.on("leave_room")
async def leave_room(sid):
    await teardown_room_for_sid(sid, "Đối phương đã rời khỏi cuộc trò chuyện.")


__all__ = [
    "sio",
    "get_available_seekers",
    "disconnect_user_sockets",
    "DEFAULT_MOCK_SEEKERS",
]
