import sys
import os
sys.path.insert(0, '.')
import json
import pymysql
from server.config import env
from server.config.db import init_db

print("Bắt đầu đồng bộ dữ liệu vào MySQL...")
init_db()

with open("server/data/store.json", "r", encoding="utf-8") as f:
    data = json.load(f)

users = data.get("users", [])
posts = data.get("posts", [])
comments = data.get("comments", [])
ai_sessions = data.get("ai_chat_sessions", [])
ai_messages = data.get("ai_chat_messages", [])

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
    # 1. Users
    user_inserted = 0
    for u in users:
        cur.execute(
            """INSERT INTO users (id, username, anonymous_name, avatar_url, bio, recovery_email, recovery_token_hash, password_hash, role, status, is_guest)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE 
               anonymous_name = VALUES(anonymous_name),
               avatar_url = VALUES(avatar_url),
               bio = VALUES(bio),
               role = VALUES(role),
               status = VALUES(status)""",
            (
                u["id"],
                u.get("username"),
                u.get("anonymous_name") or "Ẩn danh",
                u.get("avatar_url"),
                u.get("bio"),
                u.get("recovery_email"),
                u.get("recovery_token_hash"),
                u.get("password_hash"),
                u.get("role") or "user",
                u.get("status") or "ACTIVE",
                bool(u.get("is_guest", False))
            )
        )
        user_inserted += 1
    print(f"Đã đồng bộ {user_inserted} người dùng vào MySQL (100% Avatar SVG).")

    # 2. Posts
    post_inserted = 0
    for p in posts:
        cur.execute(
            """INSERT INTO posts (id, user_id, mood_tag, content, image_url, is_private, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE 
               content = VALUES(content),
               mood_tag = VALUES(mood_tag),
               image_url = VALUES(image_url),
               is_private = VALUES(is_private),
               status = VALUES(status)""",
            (
                p["id"],
                p["user_id"],
                p.get("mood_tag") or "Buồn bã",
                p["content"],
                p.get("image_url"),
                bool(p.get("is_private", False)),
                p.get("status") or "APPROVED"
            )
        )
        post_inserted += 1
    print(f"Đã đồng bộ {post_inserted} bài viết tâm sự vào MySQL (Đầy đủ ảnh minh họa).")

    # 3. Comments
    comm_inserted = 0
    for c in comments:
        cur.execute(
            """INSERT INTO comments (id, post_id, parent_id, user_id, author_name, content, is_ai_bot)
               VALUES (%s, %s, %s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE content = VALUES(content)""",
            (
                c["id"],
                c["post_id"],
                c.get("parent_id"),
                c.get("user_id"),
                c.get("author_name") or "Ẩn danh",
                c["content"],
                bool(c.get("is_ai_bot", False))
            )
        )
        comm_inserted += 1
    print(f"Đã đồng bộ {comm_inserted} bình luận vào MySQL.")

    # 4. AI Sessions & Messages
    sess_inserted = 0
    for s in ai_sessions:
        cur.execute(
            """INSERT INTO ai_chat_sessions (id, user_id, title)
               VALUES (%s, %s, %s)
               ON DUPLICATE KEY UPDATE title = VALUES(title)""",
            (s["id"], s["user_id"], s.get("title") or "Tâm sự cùng Trợ lý AI")
        )
        sess_inserted += 1

    msg_inserted = 0
    for m in ai_messages:
        content_val = m.get("message") or m.get("content") or ""
        cur.execute(
            """INSERT INTO ai_chat_messages (id, session_id, sender, content, message)
               VALUES (%s, %s, %s, %s, %s)
               ON DUPLICATE KEY UPDATE message = VALUES(message), content = VALUES(content)""",
            (m["id"], m["session_id"], m["sender"], content_val, content_val)
        )
        msg_inserted += 1
    print(f"Đã đồng bộ {sess_inserted} phiên AI chat và {msg_inserted} tin nhắn AI vào MySQL.")

conn.close()
print("=== ĐỒNG BỘ MYSQL THÀNH CÔNG RỰC RỠ ===")
