import time
import uuid
import socketio
import jwt
from http.cookies import SimpleCookie
from server.config import env
from server.models.userModel import get_user_by_id

DEFAULT_MOCK_SEEKERS = [
    {
        "id": "seeker_mock_heli",
        "socketId": "mock_heli",
        "anonymousName": "Trợ lý AI Heli",
        "avatar": "/images/avatars/avatar_fox.svg",
        "moodTag": "Đồng cảm",
        "moodColor": "#00bc7d",
        "note": "Trợ lý AI chính thức: Lắng nghe không phán xét, tư vấn gỡ rối đồ án DACS4 và chăm sóc sức khỏe tinh thần 24/7.",
        "createdAt": int(time.time() * 1000),
        "isBot": True,
    },
    {
        "id": "seeker_mock_1",
        "socketId": "mock_1",
        "anonymousName": "Họa Mi Trắng (AI)",
        "avatar": "/images/avatars/avatar_bird.svg",
        "moodTag": "Áp lực",
        "moodColor": "#f59e0b",
        "note": "Trợ lý AI chia sẻ áp lực: Đồng hành cùng bạn vượt qua căng thẳng đồ án tốt nghiệp, thi cử và công việc...",
        "createdAt": int(time.time() * 1000) - 1000 * 60 * 3,
        "isBot": True,
    },
    {
        "id": "seeker_mock_2",
        "socketId": "mock_2",
        "anonymousName": "Cá Voi 52Hz (AI)",
        "avatar": "/images/avatars/avatar_whale.svg",
        "moodTag": "Cô đơn",
        "moodColor": "#3b82f6",
        "note": "Trợ lý AI xoa dịu cô đơn: Kết nối tâm hồn đồng điệu giữa thành phố đông đúc, luôn sẵn sàng lắng nghe bạn.",
        "createdAt": int(time.time() * 1000) - 1000 * 60 * 7,
        "isBot": True,
    }
]

waiting_queue = []       # list of {"sid": sid, "user": user, "topic": topic}
active_seekers = {}      # sid -> seeker_dict
active_rooms = {}        # room_id -> set of sids
user_sockets_map = {}    # user_id -> set of sids
sid_current_room = {}    # sid -> room_id

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    cookie="session_token"
)

def get_available_seekers(exclude_sid=None, exclude_user_id=None):
    real = []
    for s_id, s in active_seekers.items():
        if exclude_sid and s_id == exclude_sid:
            continue
        if exclude_user_id and s.get("userId") == exclude_user_id:
            continue
        real.append(s)
    return real + DEFAULT_MOCK_SEEKERS

async def _is_sid_live(target_sid: str) -> bool:
    """Check whether a socket id still has a live tracked connection and session."""
    if not target_sid:
        return False
    is_tracked = any(target_sid in sids for sids in user_sockets_map.values())
    if not is_tracked:
        return False
    try:
        session = await sio.get_session(target_sid)
        return bool(session and session.get("user"))
    except Exception:
        return False


async def _teardown_room_for_sid(sid: str, peer_message: str = "Đối phương đã rời khỏi cuộc trò chuyện."):
    """Tear down a 1-1 room and clear sid_current_room for both the caller and all remaining partners."""
    room_id = sid_current_room.pop(sid, None)
    if not room_id:
        return

    await sio.emit(
        "peer-disconnected",
        {"message": peer_message, "roomId": room_id},
        to=room_id,
        skip_sid=sid,
    )

    members = list(active_rooms.pop(room_id, set()))
    if sid not in members:
        members.append(sid)

    for member_sid in members:
        if sid_current_room.get(member_sid) == room_id:
            sid_current_room.pop(member_sid, None)
        try:
            await sio.leave_room(member_sid, room_id)
        except Exception:
            pass


async def _cleanup_stale_room(target_sid: str):
    """Clear sid_current_room if the referenced room no longer exists or its peer is offline."""
    room_id = sid_current_room.get(target_sid)
    if not room_id:
        return

    members = active_rooms.get(room_id)
    if not members or target_sid not in members:
        sid_current_room.pop(target_sid, None)
        if members is not None and not members:
            active_rooms.pop(room_id, None)
        return

    # If every other member in the room is offline, tear down the stale room
    other_members = [m for m in members if m != target_sid]
    if other_members:
        any_other_live = False
        for m in other_members:
            if await _is_sid_live(m):
                any_other_live = True
                break
        if not any_other_live:
            await _teardown_room_for_sid(target_sid, "Đối phương đã ngắt kết nối.")


async def disconnect_user_sockets(user_id: str, reason: str = "Tài khoản của bạn đã bị tạm khóa do vi phạm quy định.") -> int:
    sids = list(user_sockets_map.get(user_id, set()))
    count = 0
    global waiting_queue
    for s_id in sids:
        try:
            waiting_queue = [item for item in waiting_queue if item["sid"] != s_id]
            active_seekers.pop(s_id, None)

            await _teardown_room_for_sid(s_id, "Đối phương đã bị ngắt kết nối bởi hệ thống an toàn.")

            await sio.emit("account-suspended", {"reason": reason}, to=s_id)
            await sio.disconnect(s_id)
            count += 1
        except Exception as e:
            print(f"[Socket Force Disconnect] Lỗi ngắt socket {s_id}: {e}")

    user_sockets_map.pop(user_id, None)
    print(f"[Socket Security] Đã chủ động ngắt {count} socket của user {user_id} (Lý do: {reason})")
    return count

@sio.event
async def connect(sid, environ, auth):
    token = None
    if isinstance(auth, dict):
        token = auth.get("token")

    if not token and "HTTP_COOKIE" in environ:
        raw_cookie = environ["HTTP_COOKIE"]
        cookie = SimpleCookie()
        try:
            cookie.load(raw_cookie)
            if "session_token" in cookie:
                token = cookie["session_token"].value
        except Exception:
            pass

    if not token:
        # Tự sinh user khách tạm thời để socket luôn kết nối thành công mượt mà
        user_id = f"guest_socket_{uuid.uuid4().hex[:8]}"
        user_data = {
            "userId": user_id,
            "username": None,
            "anonymousName": f"Lữ Khách {uuid.uuid4().hex[:4]}",
            "avatar": "/images/avatars/avatar_fox.svg",
            "role": "user",
            "status": "ACTIVE"
        }
        await sio.save_session(sid, {"user": user_data})
        if user_id not in user_sockets_map:
            user_sockets_map[user_id] = set()
        user_sockets_map[user_id].add(sid)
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
            "status": live_user.get("status")
        }

        await sio.save_session(sid, {"user": user_data})

        if user_id not in user_sockets_map:
            user_sockets_map[user_id] = set()
        user_sockets_map[user_id].add(sid)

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

    global waiting_queue
    waiting_queue = [item for item in waiting_queue if item["sid"] != sid]

    was_seeker = sid in active_seekers
    active_seekers.pop(sid, None)
    if was_seeker:
        await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})

    # Xử lý rời phòng (dọn dẹp cho cả sid và đối phương)
    await _teardown_room_for_sid(sid, "Đối phương đã rời khỏi cuộc trò chuyện.")

@sio.on("get-seekers")
@sio.on("get_seekers")
async def get_seekers(sid):
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}
    user_id = user.get("userId")
    seekers = get_available_seekers(exclude_sid=sid, exclude_user_id=user_id)
    is_my_active = sid in active_seekers
    my_seeker_data = active_seekers.get(sid)
    await sio.emit("seekers-list", {
        "seekers": seekers,
        "isMySeekerActive": is_my_active,
        "mySeekerData": my_seeker_data
    }, to=sid)

@sio.on("register-seeker")
@sio.on("register_seeker")
async def register_seeker(sid, data=None):
    session = await sio.get_session(sid)
    user = session.get("user") if session else {}
    data = data or {}
    mood_tag = data.get("moodTag") or "Lắng nghe"
    note = str(data.get("note") or "Sẵn sàng lắng nghe mọi nỗi niềm của bạn...")[:200]
    mood_color = data.get("moodColor") or "#00bc7d"

    seeker_entry = {
        "id": sid,
        "socketId": sid,
        "userId": user.get("userId"),
        "anonymousName": user.get("anonymousName"),
        "avatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
        "moodTag": mood_tag,
        "moodColor": mood_color,
        "note": note,
        "createdAt": int(time.time() * 1000),
        "isBot": False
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

    # Dọn dẹp phòng cũ / phòng treo của người gửi trước khi tạo kết nối mới
    await _cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await _teardown_room_for_sid(sid, "Đối phương đã chuyển sang cuộc trò chuyện khác.")

    # Mock AI bot peer
    if str(target_id).startswith("seeker_mock_"):
        mock_peer = next((s for s in DEFAULT_MOCK_SEEKERS if s["id"] == target_id), DEFAULT_MOCK_SEEKERS[0])
        room_id = f"room_{uuid.uuid4()}"

        await sio.enter_room(sid, room_id)
        active_rooms[room_id] = {sid}
        sid_current_room[sid] = room_id

        global waiting_queue
        waiting_queue = [item for item in waiting_queue if item["sid"] != sid]
        active_seekers.pop(sid, None)

        print(f"[Socket] Kết nối {user.get('anonymousName')} với {mock_peer['anonymousName']} tại {room_id}")
        await sio.emit("match-found", {
            "roomId": room_id,
            "role": "offerer",
            "peerName": mock_peer["anonymousName"],
            "peerAvatar": mock_peer["avatar"],
            "peerMood": mock_peer["moodTag"],
            "isMockPeer": True,
            "mockId": mock_peer["id"]
        }, to=sid)
        return

    # Real user: kiểm tra phiên còn sống & không bị treo phòng cũ
    if not await _is_sid_live(target_id):
        active_seekers.pop(target_id, None)
        waiting_queue = [item for item in waiting_queue if item["sid"] != target_id]
        await _cleanup_stale_room(target_id)
        await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})
        await sio.emit("chat-request-rejected", {
            "message": "Người bạn này vừa rời khỏi hoặc không còn trực tuyến. Vui lòng chọn người khác."
        }, to=sid)
        return

    target_session = await sio.get_session(target_id)
    await _cleanup_stale_room(target_id)
    if sid_current_room.get(target_id):
        await sio.emit("chat-request-rejected", {
            "message": "Người bạn này hiện đang trong một cuộc trò chuyện khác. Hãy thử chọn người khác nhé!"
        }, to=sid)
        return

    target_user = target_session.get("user", {})
    await sio.emit("incoming-chat-request", {
        "requesterSocketId": sid,
        "requesterName": user.get("anonymousName"),
        "requesterAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
        "moodTag": topic or "Tâm sự riêng tư",
        "note": f"Bút danh {user.get('anonymousName')} muốn kết nối trò chuyện cùng bạn."
    }, to=target_id)

    await sio.emit("chat-request-pending", {
        "targetName": target_user.get("anonymousName") or "Người bạn ẩn danh"
    }, to=sid)

@sio.on("accept-chat-request")
@sio.on("accept_chat_request")
async def accept_chat_request(sid, data):
    requester_sid = (data or {}).get("requesterSocketId")
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}

    global waiting_queue
    if not requester_sid or requester_sid == sid or not await _is_sid_live(requester_sid):
        if requester_sid:
            active_seekers.pop(requester_sid, None)
            waiting_queue = [item for item in waiting_queue if item["sid"] != requester_sid]
            await _cleanup_stale_room(requester_sid)
        await sio.emit("chat-request-failed", {"message": "Người gửi lời mời đã ngắt kết nối hoặc hủy yêu cầu."}, to=sid)
        return

    await _cleanup_stale_room(requester_sid)
    if sid_current_room.get(requester_sid):
        await sio.emit("chat-request-failed", {"message": "Người gửi lời mời hiện đã kết nối vào cuộc trò chuyện khác."}, to=sid)
        return

    await _cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await _teardown_room_for_sid(sid, "Đối phương đã chấp nhận cuộc trò chuyện mới.")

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

    waiting_queue = [item for item in waiting_queue if item["sid"] not in (sid, requester_sid)]

    print(f"[Socket] Khởi tạo phòng chat thành công giữa {requester_user.get('anonymousName')} và {user.get('anonymousName')} tại {room_id}")

    await sio.emit("match-found", {
        "roomId": room_id,
        "role": "offerer",
        "peerName": user.get("anonymousName"),
        "peerAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
        "isMockPeer": False
    }, to=requester_sid)

    await sio.emit("match-found", {
        "roomId": room_id,
        "role": "answerer",
        "peerName": requester_user.get("anonymousName"),
        "peerAvatar": requester_user.get("avatar") or "/images/avatars/avatar_whale.svg",
        "isMockPeer": False
    }, to=sid)

    await sio.emit("seekers-updated", {"seekersCount": len(active_seekers) + len(DEFAULT_MOCK_SEEKERS)})

@sio.on("decline-chat-request")
@sio.on("decline_chat_request")
async def decline_chat_request(sid, data):
    requester_sid = (data or {}).get("requesterSocketId")
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}
    if requester_sid:
        await sio.emit("chat-request-declined", {
            "message": f"{user.get('anonymousName')} hiện chưa thể nhận lời mời tâm sự. Hãy thử chọn người khác nhé!"
        }, to=requester_sid)

@sio.on("join-queue")
@sio.on("join_queue")
async def join_queue(sid, data=None):
    data = data or {}
    topic = data.get("topic") or "Tất cả"
    session = await sio.get_session(sid)
    user = session.get("user", {}) if session else {}

    await _cleanup_stale_room(sid)
    if sid_current_room.get(sid):
        await _teardown_room_for_sid(sid, "Đối phương đã tham gia ghép đôi mới.")

    global waiting_queue
    waiting_queue = [item for item in waiting_queue if item["sid"] != sid]

    partner = None
    while waiting_queue:
        candidate = waiting_queue.pop(0)
        cand_sid = candidate["sid"]
        if cand_sid == sid:
            continue
        if not await _is_sid_live(cand_sid):
            active_seekers.pop(cand_sid, None)
            await _cleanup_stale_room(cand_sid)
            continue
        await _cleanup_stale_room(cand_sid)
        if sid_current_room.get(cand_sid):
            continue
        partner = candidate
        break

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

        await sio.emit("match-found", {
            "roomId": room_id,
            "role": "offerer",
            "peerName": partner["user"].get("anonymousName"),
            "peerAvatar": partner["user"].get("avatar") or "/images/avatars/avatar_whale.svg",
            "isMockPeer": False
        }, to=sid)

        await sio.emit("match-found", {
            "roomId": room_id,
            "role": "answerer",
            "peerName": user.get("anonymousName"),
            "peerAvatar": user.get("avatar") or "/images/avatars/avatar_whale.svg",
            "isMockPeer": False
        }, to=partner["sid"])
    else:
        waiting_queue.append({"sid": sid, "user": user, "topic": topic})
        await sio.emit("queue-status", {"status": "waiting", "message": "Đang tìm kiếm người trò chuyện phù hợp..."}, to=sid)
        print(f"[Socket] {user.get('anonymousName')} đã vào hàng đợi ({len(waiting_queue)} người)")

@sio.on("leave-queue")
@sio.on("leave_queue")
async def leave_queue(sid):
    global waiting_queue
    waiting_queue = [item for item in waiting_queue if item["sid"] != sid]
    await sio.emit("queue-status", {"status": "idle"}, to=sid)

# WebRTC Signaling
@sio.on("signal-offer")
@sio.on("signal_offer")
async def signal_offer(sid, data):
    room_id = (data or {}).get("roomId")
    sdp = (data or {}).get("sdp")
    if room_id and room_id in active_rooms and sid in active_rooms[room_id]:
        await sio.emit("signal-offer", {"roomId": room_id, "sdp": sdp}, to=room_id, skip_sid=sid)

@sio.on("signal-answer")
@sio.on("signal_answer")
async def signal_answer(sid, data):
    room_id = (data or {}).get("roomId")
    sdp = (data or {}).get("sdp")
    if room_id and room_id in active_rooms and sid in active_rooms[room_id]:
        await sio.emit("signal-answer", {"roomId": room_id, "sdp": sdp}, to=room_id, skip_sid=sid)

@sio.on("signal-ice-candidate")
@sio.on("signal_ice_candidate")
async def signal_ice_candidate(sid, data):
    room_id = (data or {}).get("roomId")
    candidate = (data or {}).get("candidate")
    if room_id and candidate and room_id in active_rooms and sid in active_rooms[room_id]:
        await sio.emit("signal-ice-candidate", {"roomId": room_id, "candidate": candidate}, to=room_id, skip_sid=sid)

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
    await _teardown_room_for_sid(sid, "Đối phương đã rời khỏi cuộc trò chuyện.")
