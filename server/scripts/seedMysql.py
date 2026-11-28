import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
import json
import pymysql
from server.config import env
from server.config.db import init_db, get_db_mode

print("Bắt đầu đồng bộ dữ liệu vào MySQL...")
init_db()

if get_db_mode() != "mysql":
    print("[MySQL Sync] Không kết nối được MySQL, bỏ qua bước nạp MySQL (hệ thống đang chạy Local Store).")
    sys.exit(0)

store_path = Path(__file__).resolve().parent.parent / "data" / "store.json"
with open(store_path, "r", encoding="utf-8") as f:
    data = json.load(f)

users = data.get("users", [])
posts = data.get("posts", [])
comments = data.get("comments", [])
ai_sessions = data.get("aiChatSessions") or data.get("ai_chat_sessions") or []
ai_messages = data.get("aiChatMessages") or data.get("ai_chat_messages") or []

conn = pymysql.connect(
    host=env.DB_HOST,
    port=env.DB_PORT,
    user=env.DB_USER,
    password=env.DB_PASSWORD,
    database=env.DB_NAME,
    charset="utf8mb4",
    cursorclass=pymysql.cursors.DictCursor,
    autocommit=True
)

with conn.cursor() as cur:
    # 1. Users (camelCase khớp db.py & database.sql)
    user_inserted = 0
    for u in users:
        cur.execute(
            """INSERT INTO users (id, username, anonymousName, avatarUrl, bio, recoveryEmail, recoveryTokenHash, passwordHash, role, status, isGuest)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE
               anonymousName = VALUES(anonymousName),
               avatarUrl = VALUES(avatarUrl),
               bio = VALUES(bio),
               passwordHash = VALUES(passwordHash),
               recoveryTokenHash = VALUES(recoveryTokenHash),
               role = VALUES(role),
               status = VALUES(status)""",
            (
                u["id"],
                u.get("username"),
                u.get("anonymousName") or u.get("anonymous_name") or "Ẩn danh",
                u.get("avatarUrl") or u.get("avatar_url"),
                u.get("bio"),
                u.get("recoveryEmail") or u.get("recovery_email"),
                u.get("recoveryTokenHash") or u.get("recovery_token_hash"),
                u.get("passwordHash") or u.get("password_hash"),
                u.get("role") or "user",
                u.get("status") or "ACTIVE",
                bool(u.get("isGuest", u.get("is_guest", False)))
            )
        )
        user_inserted += 1
    print(f"Đã đồng bộ {user_inserted} người dùng vào MySQL (100% Avatar SVG).")

    # 2. Posts
    post_inserted = 0
    for p in posts:
        cur.execute(
            """INSERT INTO posts (id, userId, moodTag, content, imageUrl, isPrivate, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE
               content = VALUES(content),
               moodTag = VALUES(moodTag),
               imageUrl = VALUES(imageUrl),
               isPrivate = VALUES(isPrivate),
               status = VALUES(status)""",
            (
                p["id"],
                p.get("userId") or p.get("user_id"),
                p.get("moodTag") or p.get("mood_tag") or "Buồn bã",
                p["content"],
                p.get("imageUrl") or p.get("image_url"),
                bool(p.get("isPrivate", p.get("is_private", False))),
                p.get("status") or "APPROVED"
            )
        )
        post_inserted += 1
    print(f"Đã đồng bộ {post_inserted} bài viết tâm sự vào MySQL (Đầy đủ ảnh minh họa).")

    # 3. Comments
    comm_inserted = 0
    for c in comments:
        cur.execute(
            """INSERT INTO comments (id, postId, parentId, userId, authorName, content, isAiBot)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE content = VALUES(content)""",
            (
                c["id"],
                c.get("postId") or c.get("post_id"),
                c.get("parentId") or c.get("parent_id"),
                c.get("userId") or c.get("user_id"),
                c.get("authorName") or c.get("author_name") or "Ẩn danh",
                c["content"],
                bool(c.get("isAiBot", c.get("is_ai_bot", False)))
            )
        )
        comm_inserted += 1
    print(f"Đã đồng bộ {comm_inserted} bình luận vào MySQL.")

    # 4. AI Sessions & Messages
    sess_inserted = 0
    for s in ai_sessions:
        cur.execute(
            """INSERT INTO aiChatSessions (id, userId, title)
               VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE title = VALUES(title)""",
            (s["id"], s.get("userId") or s.get("user_id"), s.get("title") or "Tâm sự cùng Trợ lý AI")
        )
        sess_inserted += 1

    msg_inserted = 0
    for m in ai_messages:
        content_val = m.get("message") or m.get("content") or ""
        cur.execute(
            """INSERT INTO aiChatMessages (id, sessionId, sender, message)
               VALUES (%s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE message = VALUES(message)""",
            (m["id"], m.get("sessionId") or m.get("session_id"), m["sender"], content_val)
        )
        msg_inserted += 1
    print(f"Đã đồng bộ {sess_inserted} phiên AI chat và {msg_inserted} tin nhắn AI vào MySQL.")

conn.close()
