import uuid
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

def normalize_notification(item):
    if not item:
        return None
    res = dict(item)
    pairs = [
        ("userId", "user_id"),
        ("isRead", "is_read"),
        ("createdAt", "created_at"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c == "createdAt" and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    if "isRead" in res:
        res["isRead"] = bool(res["isRead"])
        res["is_read"] = bool(res["is_read"])
    return res

def create_notification(user_id: str, title: str, message: str, notif_type: str = "INFO", link: str = None):
    now = datetime.utcnow()
    notif_id = str(uuid.uuid4())

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO notifications (id, userId, title, message, type, link, isRead, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (notif_id, user_id, title, message, notif_type, link, 0, now)
            )
        conn.close()
        return normalize_notification({
            "id": notif_id,
            "userId": user_id,
            "title": title,
            "message": message,
            "type": notif_type,
            "link": link,
            "isRead": False,
            "createdAt": now.isoformat()
        })
    else:
        store = get_local_store()
        if "notifications" not in store:
            store["notifications"] = []
        item = {
            "id": notif_id,
            "userId": user_id,
            "user_id": user_id,
            "title": title,
            "message": message,
            "type": notif_type,
            "link": link,
            "isRead": False,
            "is_read": False,
            "createdAt": now.isoformat(),
            "created_at": now.isoformat()
        }
        store["notifications"].insert(0, item)
        save_local_store(store)
        return normalize_notification(item)

def get_user_notifications(user_id: str, limit: int = 30):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT * FROM notifications 
                   WHERE userId = %s 
                   ORDER BY createdAt DESC 
                   LIMIT %s""",
                (user_id, limit)
            )
            rows = cur.fetchall()
        conn.close()

        # Nếu chưa có thông báo nào, khởi tạo mẫu thông báo thân thiện
        if not rows:
            seed_default_notifications(user_id)
            return get_user_notifications(user_id, limit)

        return [normalize_notification(r) for r in rows]
    else:
        store = get_local_store()
        all_notifs = store.get("notifications", [])
        user_notifs = [n for n in all_notifs if (n.get("userId") or n.get("user_id")) == user_id]

        if not user_notifs:
            seed_default_notifications(user_id)
            store = get_local_store()
            user_notifs = [n for n in store.get("notifications", []) if (n.get("userId") or n.get("user_id")) == user_id]

        user_notifs.sort(key=lambda x: str(x.get("createdAt") or x.get("created_at")), reverse=True)
        return [normalize_notification(n) for n in user_notifs[:limit]]

def get_unread_count(user_id: str) -> int:
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as unread FROM notifications WHERE userId = %s AND isRead = 0",
                (user_id,)
            )
            count = cur.fetchone()["unread"]
        conn.close()
        return count
    else:
        store = get_local_store()
        user_notifs = [n for n in store.get("notifications", []) if (n.get("userId") or n.get("user_id")) == user_id]
        return sum(1 for n in user_notifs if not (n.get("isRead") if "isRead" in n else n.get("is_read")))

def mark_notification_as_read(notif_id: str, user_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE notifications SET isRead = 1 WHERE id = %s AND userId = %s",
                (notif_id, user_id)
            )
        conn.close()
        return True
    else:
        store = get_local_store()
        for n in store.get("notifications", []):
            if n.get("id") == notif_id and (n.get("userId") or n.get("user_id")) == user_id:
                n["isRead"] = True
                n["is_read"] = True
        save_local_store(store)
        return True

def mark_all_notifications_as_read(user_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE notifications SET isRead = 1 WHERE userId = %s",
                (user_id,)
            )
        conn.close()
        return True
    else:
        store = get_local_store()
        for n in store.get("notifications", []):
            if (n.get("userId") or n.get("user_id")) == user_id:
                n["isRead"] = True
                n["is_read"] = True
        save_local_store(store)
        return True

def seed_default_notifications(user_id: str):
    samples = [
        {
            "title": "Chào mừng bạn đến với HELI! 🌿",
            "message": "Không gian tâm sự ẩn danh an toàn và chữa lành tâm hồn của bạn.",
            "type": "INFO",
            "link": "/"
        },
        {
            "title": "🤖 Trợ lý AI Heli luôn sẵn sàng",
            "message": "Mọi bài viết của bạn sẽ được AI tự động quét và kiểm duyệt an toàn tức thì mà không cần qua Admin.",
            "type": "AI_COMFORT",
            "link": "/saved"
        },
        {
            "title": "🌱 Nhắc nhở cảm xúc hôm nay",
            "message": "Hãy dành 1 phút ghi lại cảm xúc và thực hiện thử thách tự chăm sóc bản thân nhé!",
            "type": "REMINDER",
            "link": "/mood"
        }
    ]
    for s in samples:
        create_notification(
            user_id=user_id,
            title=s["title"],
            message=s["message"],
            notif_type=s["type"],
            link=s["link"]
        )
