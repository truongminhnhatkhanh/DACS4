import time
import socketio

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
    },
]

waiting_queue = []       # list of {"sid": sid, "user": user, "topic": topic}
active_seekers = {}      # sid -> seeker_dict
active_rooms = {}        # room_id -> set of sids
user_sockets_map = {}    # user_id -> set of sids
sid_current_room = {}    # sid -> room_id

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",
    cookie="session_token",
)


def get_available_seekers(exclude_sid=None, exclude_user_id=None):
    """Return online human seekers (excluding caller) followed by default AI listeners."""
    real = []
    for s_id, s in active_seekers.items():
        if exclude_sid and s_id == exclude_sid:
            continue
        if exclude_user_id and s.get("userId") == exclude_user_id:
            continue
        real.append(s)
    return real + DEFAULT_MOCK_SEEKERS


def remove_from_waiting_queue(*sids: str):
    """Remove one or more socket IDs from the random-match queue in place."""
    if not sids:
        return
    sid_set = set(sids)
    waiting_queue[:] = [item for item in waiting_queue if item["sid"] not in sid_set]


async def is_sid_live(target_sid: str) -> bool:
    """Check whether a socket id still has a live tracked connection and session."""
    if not target_sid:
        return False
    if not any(target_sid in sids for sids in user_sockets_map.values()):
        return False
    try:
        session = await sio.get_session(target_sid)
        return bool(session and session.get("user"))
    except Exception:
        return False


async def teardown_room_for_sid(sid: str, peer_message: str = "Đối phương đã rời khỏi cuộc trò chuyện."):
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


async def cleanup_stale_room(target_sid: str):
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

    other_members = [m for m in members if m != target_sid]
    if other_members:
        any_other_live = False
        for m in other_members:
            if await is_sid_live(m):
                any_other_live = True
                break
        if not any_other_live:
            await teardown_room_for_sid(target_sid, "Đối phương đã ngắt kết nối.")


async def pop_live_waiting_partner(exclude_sid: str):
    """Pop the next live, non-busy partner from waiting_queue, or return None."""
    while waiting_queue:
        candidate = waiting_queue.pop(0)
        cand_sid = candidate["sid"]
        if cand_sid == exclude_sid:
            continue
        if not await is_sid_live(cand_sid):
            active_seekers.pop(cand_sid, None)
            await cleanup_stale_room(cand_sid)
            continue
        await cleanup_stale_room(cand_sid)
        if sid_current_room.get(cand_sid):
            continue
        return candidate
    return None


async def disconnect_user_sockets(
    user_id: str,
    reason: str = "Tài khoản của bạn đã bị tạm khóa do vi phạm quy định.",
) -> int:
    """Forcefully disconnect all active sockets belonging to a suspended/deleted user."""
    sids = list(user_sockets_map.get(user_id, set()))
    count = 0
    for s_id in sids:
        try:
            remove_from_waiting_queue(s_id)
            active_seekers.pop(s_id, None)
            await teardown_room_for_sid(s_id, "Đối phương đã bị ngắt kết nối bởi hệ thống an toàn.")
            await sio.emit("account-suspended", {"reason": reason}, to=s_id)
            await sio.disconnect(s_id)
            count += 1
        except Exception as e:
            print(f"[Socket Force Disconnect] Lỗi ngắt socket {s_id}: {e}")

    user_sockets_map.pop(user_id, None)
    print(f"[Socket Security] Đã chủ động ngắt {count} socket của user {user_id} (Lý do: {reason})")
    return count
