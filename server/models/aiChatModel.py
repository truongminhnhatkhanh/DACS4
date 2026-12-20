import hashlib
import uuid
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

_BOT_ID_CODES = {
    "seeker_mock_heli": "heli",
    "seeker_mock_1": "mock1",
    "seeker_mock_2": "mock2",
}

def _build_ai_session_id(user_id: str, mock_id: str = "seeker_mock_heli") -> str:
    """Build deterministic <=50-char session ID unique per user and AI bot."""
    clean_mock = (mock_id or "seeker_mock_heli").strip()
    code = _BOT_ID_CODES.get(clean_mock) or hashlib.sha1(clean_mock.encode("utf-8")).hexdigest()[:8]
    uid = (user_id or "guest").strip()[:36]
    return f"ai_{uid}_{code}"[:50]

def normalize_ai_session(sess):
    if not sess:
        return None
    res = dict(sess)
    pairs = [
        ("userId", "user_id"),
        ("botId", "bot_id"),
        ("botName", "bot_name"),
        ("dominantMood", "dominant_mood"),
        ("createdAt", "created_at"),
        ("updatedAt", "updated_at"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c in ["createdAt", "updatedAt"] and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    return res

def normalize_ai_message(msg):
    if not msg:
        return None
    res = dict(msg)
    pairs = [
        ("sessionId", "session_id"),
        ("emotionDetected", "emotion_detected"),
        ("topicDetected", "topic_detected"),
        ("createdAt", "created_at"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c == "createdAt" and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    res["message"] = res.get("message") or res.get("content") or ""
    res["content"] = res["message"]
    return res

def get_or_create_ai_session(user_id: str, mock_id: str = "seeker_mock_heli", title: str = None, bot_name: str = None) -> dict:
    clean_mock = (mock_id or "seeker_mock_heli").strip()
    resolved_bot_name = bot_name or "Trợ lý AI Heli"
    if not title:
        title = f"Tâm sự cùng {resolved_bot_name}"
    session_id = _build_ai_session_id(user_id, clean_mock)
    now = datetime.utcnow()

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM aiChatSessions WHERE id = %s", (session_id,))
            sess = cur.fetchone()
            if not sess:
                cur.execute(
                    """INSERT INTO aiChatSessions (id, userId, title, botId, botName, dominantMood, createdAt, updatedAt)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                    (session_id, user_id, title, clean_mock[:50], resolved_bot_name[:100], "Đồng cảm", now, now)
                )
                sess = {
                    "id": session_id,
                    "userId": user_id,
                    "title": title,
                    "botId": clean_mock,
                    "botName": resolved_bot_name,
                    "dominantMood": "Đồng cảm",
                    "createdAt": now.isoformat(),
                    "updatedAt": now.isoformat()
                }
        conn.close()
        return normalize_ai_session(sess)
    else:
        store = get_local_store()
        sess_list = store.get("aiChatSessions") or store.get("ai_chat_sessions", [])
        sess = next((s for s in sess_list if s.get("id") == session_id), None)
        if not sess:
            sess = {
                "id": session_id,
                "user_id": user_id,
                "title": title,
                "bot_id": clean_mock,
                "bot_name": resolved_bot_name,
                "dominant_mood": "Đồng cảm",
                "created_at": now.isoformat(),
                "updated_at": now.isoformat()
            }
            if "aiChatSessions" not in store and "ai_chat_sessions" in store:
                store["ai_chat_sessions"].append(sess)
            else:
                store.setdefault("aiChatSessions", []).append(sess)
            save_local_store(store)
        return normalize_ai_session(sess)

def save_ai_chat_turn(user_id: str, user_message: str, ai_reply: str, mock_id: str = "seeker_mock_heli", peer_name: str = "Trợ lý AI Heli"):
    sess = get_or_create_ai_session(user_id, mock_id, title=f"Tâm sự cùng {peer_name}", bot_name=peer_name)
    session_id = sess["id"]
    now = datetime.utcnow()

    msg_user_id = f"msg_{uuid.uuid4().hex[:12]}"
    msg_ai_id = f"msg_{uuid.uuid4().hex[:12]}"

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            # Lưu tin nhắn người dùng
            cur.execute(
                """INSERT INTO aiChatMessages (id, sessionId, sender, content, message, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (msg_user_id, session_id, "user", user_message, user_message, now)
            )
            # Lưu câu trả lời của AI
            cur.execute(
                """INSERT INTO aiChatMessages (id, sessionId, sender, content, message, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (msg_ai_id, session_id, "heli", ai_reply, ai_reply, now)
            )
            # Cập nhật session updatedAt
            cur.execute(
                "UPDATE aiChatSessions SET updatedAt = %s WHERE id = %s",
                (now, session_id)
            )
        conn.close()
    else:
        store = get_local_store()
        msg_list_key = "aiChatMessages" if "aiChatMessages" in store else "ai_chat_messages"
        store.setdefault(msg_list_key, [])

        store[msg_list_key].append({
            "id": msg_user_id,
            "session_id": session_id,
            "sessionId": session_id,
            "sender": "user",
            "message": user_message,
            "created_at": now.isoformat(),
            "createdAt": now.isoformat()
        })
        store[msg_list_key].append({
            "id": msg_ai_id,
            "session_id": session_id,
            "sessionId": session_id,
            "sender": "heli",
            "message": ai_reply,
            "created_at": now.isoformat(),
            "createdAt": now.isoformat()
        })
        # Cập nhật updated_at
        sess_list = store.get("aiChatSessions") or store.get("ai_chat_sessions", [])
        for s in sess_list:
            if s.get("id") == session_id:
                s["updated_at"] = now.isoformat()
                s["updatedAt"] = now.isoformat()
                break
        save_local_store(store)

def get_ai_chat_history(user_id: str, mock_id: str = "seeker_mock_heli", limit: int = 50) -> list:
    session_id = _build_ai_session_id(user_id, mock_id)
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT * FROM aiChatMessages 
                   WHERE sessionId = %s 
                   ORDER BY createdAt DESC 
                   LIMIT %s""",
                (session_id, limit)
            )
            rows = list(reversed(cur.fetchall() or []))
        conn.close()
        return [normalize_ai_message(r) for r in rows]
    else:
        store = get_local_store()
        msg_list = store.get("aiChatMessages") or store.get("ai_chat_messages", [])
        messages = [
            m for m in msg_list
            if m.get("session_id") == session_id or m.get("sessionId") == session_id
        ]
        return [normalize_ai_message(m) for m in messages[-limit:]]
