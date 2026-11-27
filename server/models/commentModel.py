from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

def normalize_comment(comment):
    if not comment:
        return None
    res = dict(comment)
    pairs = [
        ("postId", "post_id"),
        ("parentId", "parent_id"),
        ("userId", "user_id"),
        ("authorName", "author_name"),
        ("isAiBot", "is_ai_bot"),
        ("createdAt", "created_at"),
        ("avatarUrl", "avatar_url"),
        ("authorAvatar", "author_avatar"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c == "createdAt" and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    if "isAiBot" in res:
        res["isAiBot"] = bool(res["isAiBot"])
        res["is_ai_bot"] = bool(res["is_ai_bot"])
    return res

def create_comment(comment_id: str, post_id: str, author_name: str, content: str, parent_id: str = None, user_id: str = None, is_ai_bot: bool = False):
    now_local = datetime.now()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO comments (id, postId, parentId, userId, authorName, content, isAiBot, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, NOW())""",
                (comment_id, post_id, parent_id, user_id, author_name, content, 1 if is_ai_bot else 0)
            )
            cur.execute("SELECT * FROM comments WHERE id = %s", (comment_id,))
            created_row = cur.fetchone()
        conn.close()
        if created_row:
            return normalize_comment(created_row)
        return normalize_comment({
            "id": comment_id,
            "postId": post_id,
            "parentId": parent_id,
            "userId": user_id,
            "authorName": author_name,
            "content": content,
            "isAiBot": is_ai_bot,
            "createdAt": now_local.isoformat()
        })
    else:
        store = get_local_store()
        new_comment = {
            "id": comment_id,
            "post_id": post_id,
            "postId": post_id,
            "parent_id": parent_id,
            "parentId": parent_id,
            "user_id": user_id,
            "userId": user_id,
            "author_name": author_name,
            "authorName": author_name,
            "content": content,
            "is_ai_bot": bool(is_ai_bot),
            "isAiBot": bool(is_ai_bot),
            "created_at": now_local.isoformat(),
            "createdAt": now_local.isoformat()
        }
        store["comments"].append(new_comment)
        save_local_store(store)
        return normalize_comment(new_comment)

def get_comment_by_id(comment_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM comments WHERE id = %s", (comment_id,))
            row = cur.fetchone()
        conn.close()
        return normalize_comment(row)
    else:
        store = get_local_store()
        c = next((c for c in store["comments"] if c.get("id") == comment_id), None)
        return normalize_comment(c)

def get_comments_by_post_id(post_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT c.*, u.avatarUrl as avatar_url, u.avatarUrl 
                   FROM comments c 
                   LEFT JOIN users u ON c.userId = u.id 
                   WHERE c.postId = %s 
                   ORDER BY c.createdAt ASC""",
                (post_id,)
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_comment(r) for r in rows]
    else:
        store = get_local_store()
        matched = [c for c in store["comments"] if c.get("post_id") == post_id or c.get("postId") == post_id]
        matched.sort(key=lambda x: x.get("created_at") or x.get("createdAt") or "")
        result = []
        for c in matched:
            uid = c.get("userId") or c.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            item = dict(c)
            item["avatar_url"] = (user.get("avatarUrl") or user.get("avatar_url")) if user else None
            item["avatarUrl"] = item["avatar_url"]
            result.append(normalize_comment(item))
        return result

def delete_comment(comment_id: str, user_id: str = None, is_admin: bool = False):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM comments WHERE id = %s", (comment_id,))
            comment = cur.fetchone()
            if not comment:
                conn.close()
                raise ValueError("Không tìm thấy bình luận.")
            cid_user = comment.get("userId") or comment.get("user_id")
            if not is_admin and cid_user != user_id:
                conn.close()
                raise PermissionError("Bạn không có quyền xóa bình luận này.")
            cur.execute("DELETE FROM comments WHERE id = %s OR parentId = %s", (comment_id, comment_id))
        conn.close()
        return True
    else:
        store = get_local_store()
        comment = next((c for c in store["comments"] if c.get("id") == comment_id), None)
        if not comment:
            raise ValueError("Không tìm thấy bình luận.")
        cid_user = comment.get("userId") or comment.get("user_id")
        if not is_admin and cid_user != user_id:
            raise PermissionError("Bạn không có quyền xóa bình luận này.")
        store["comments"] = [c for c in store["comments"] if c.get("id") != comment_id and c.get("parent_id") != comment_id and c.get("parentId") != comment_id]
        save_local_store(store)
        return True

def get_all_comments_admin():
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT c.*, p.content as post_content, p.moodTag as post_mood, u.avatarUrl as avatar_url, u.avatarUrl
                   FROM comments c
                   LEFT JOIN posts p ON c.postId = p.id
                   LEFT JOIN users u ON c.userId = u.id
                   ORDER BY c.createdAt DESC"""
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_comment(r) for r in rows]
    else:
        store = get_local_store()
        comments = store.get("comments", [])
        result = []
        for c in comments:
            pid = c.get("postId") or c.get("post_id")
            uid = c.get("userId") or c.get("user_id")
            post = next((p for p in store["posts"] if p.get("id") == pid), None)
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            item = dict(c)
            item["post_content"] = post.get("content") if post else "[Bài viết đã bị xóa]"
            item["post_mood"] = (post.get("moodTag") or post.get("mood_tag")) if post else None
            item["avatar_url"] = (user.get("avatarUrl") or user.get("avatar_url")) if user else None
            result.append(normalize_comment(item))
        result.sort(key=lambda x: x.get("created_at") or x.get("createdAt") or "", reverse=True)
        return result

def count_comments() -> int:
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM comments")
            row = cur.fetchone()
        conn.close()
        return row["total"] if row else 0
    else:
        store = get_local_store()
        return len(store.get("comments", []))
