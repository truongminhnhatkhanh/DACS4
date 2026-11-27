import uuid
import math
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

def normalize_post(post):
    if not post:
        return None
    res = dict(post)
    pairs = [
        ("userId", "user_id"),
        ("moodTag", "mood_tag"),
        ("imageUrl", "image_url"),
        ("isPrivate", "is_private"),
        ("rejectionReason", "rejection_reason"),
        ("createdAt", "created_at"),
        ("updatedAt", "updated_at"),
        ("anonymousName", "anonymous_name"),
        ("avatarUrl", "avatar_url"),
        ("commentCount", "comment_count"),
        ("likeCount", "like_count"),
        ("userHasLiked", "user_has_liked"),
        ("userHasSaved", "user_has_saved"),
        ("savedAt", "saved_at"),
        ("reportCount", "report_count"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c in ["createdAt", "updatedAt", "savedAt"] and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    if "isPrivate" in res:
        res["isPrivate"] = bool(res["isPrivate"])
        res["is_private"] = bool(res["is_private"])
    if "userHasLiked" in res:
        res["userHasLiked"] = bool(res["userHasLiked"])
        res["user_has_liked"] = bool(res["user_has_liked"])
    if "userHasSaved" in res:
        res["userHasSaved"] = bool(res["userHasSaved"])
        res["user_has_saved"] = bool(res["user_has_saved"])
    return res

def create_post(
    post_id: str,
    user_id: str,
    mood_tag: str,
    content: str,
    image_url: str = None,
    is_private: bool = False,
    status: str = 'PENDING',
    rejection_reason: str = None
):
    now_local = datetime.now()
    is_priv_val = 1 if is_private else 0

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO posts (id, userId, moodTag, content, imageUrl, isPrivate, status, rejectionReason, createdAt, updatedAt) 
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())""",
                (post_id, user_id, mood_tag, content, image_url, is_priv_val, status, rejection_reason)
            )
            cur.execute("SELECT * FROM posts WHERE id = %s", (post_id,))
            created_row = cur.fetchone()
        conn.close()
        if created_row:
            return normalize_post(created_row)
        return normalize_post({
            "id": post_id,
            "userId": user_id,
            "moodTag": mood_tag,
            "content": content,
            "imageUrl": image_url,
            "isPrivate": is_private,
            "status": status,
            "rejectionReason": rejection_reason,
            "createdAt": now_local.isoformat(),
            "updatedAt": now_local.isoformat()
        })
    else:
        store = get_local_store()
        new_post = {
            "id": post_id,
            "user_id": user_id,
            "userId": user_id,
            "mood_tag": mood_tag,
            "moodTag": mood_tag,
            "content": content,
            "image_url": image_url,
            "imageUrl": image_url,
            "is_private": bool(is_private),
            "isPrivate": bool(is_private),
            "status": status,
            "rejection_reason": rejection_reason,
            "rejectionReason": rejection_reason,
            "created_at": now_local.isoformat(),
            "createdAt": now_local.isoformat(),
            "updated_at": now_local.isoformat(),
            "updatedAt": now_local.isoformat()
        }
        store["posts"].insert(0, new_post)
        save_local_store(store)
        return normalize_post(new_post)

def update_post_status(post_id: str, status: str, rejection_reason: str = None):
    now_local = datetime.now()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE posts SET status = %s, rejectionReason = %s, updatedAt = NOW() WHERE id = %s",
                (status, rejection_reason, post_id)
            )
        conn.close()
    else:
        store = get_local_store()
        post = next((p for p in store["posts"] if p.get("id") == post_id), None)
        if post:
            post["status"] = status
            post["rejection_reason"] = rejection_reason
            post["rejectionReason"] = rejection_reason
            post["updated_at"] = now_local.isoformat()
            post["updatedAt"] = now_local.isoformat()
            save_local_store(store)

def get_post_by_id(post_id: str, current_user_id: str = None):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT p.*, u.anonymousName, u.avatarUrl,
                    (SELECT COUNT(*) FROM comments c WHERE c.postId = p.id) as comment_count,
                    (SELECT COUNT(*) FROM postLikes pl WHERE pl.postId = p.id) as like_count,
                    EXISTS(SELECT 1 FROM postLikes pl WHERE pl.postId = p.id AND pl.userId = %s) as user_has_liked,
                    EXISTS(SELECT 1 FROM savedPosts sp WHERE sp.postId = p.id AND sp.userId = %s) as user_has_saved
                   FROM posts p 
                   LEFT JOIN users u ON p.userId = u.id 
                   WHERE p.id = %s""",
                (current_user_id or '', current_user_id or '', post_id)
            )
            row = cur.fetchone()
        conn.close()
        if not row:
            return None
        return normalize_post(row)
    else:
        store = get_local_store()
        post = next((p for p in store["posts"] if p.get("id") == post_id), None)
        if not post:
            return None
        uid = post.get("userId") or post.get("user_id")
        user = next((u for u in store["users"] if u.get("id") == uid), None)
        comments = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) == post_id]
        likes = [l for l in (store.get("postLikes") or store.get("post_likes", [])) if (l.get("postId") or l.get("post_id")) == post_id]
        saves = store.get("savedPosts") or store.get("saved_posts", [])
        has_liked = any((l.get("userId") or l.get("user_id")) == current_user_id for l in likes) if current_user_id else False
        has_saved = any((s.get("postId") or s.get("post_id")) == post_id and (s.get("userId") or s.get("user_id")) == current_user_id for s in saves) if current_user_id else False

        item = {
            **post,
            "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
            "avatar_url": (user.get("avatarUrl") or user.get("avatar_url")) if user else None,
            "comment_count": len(comments),
            "like_count": len(likes),
            "user_has_liked": has_liked,
            "user_has_saved": has_saved,
            "is_private": bool(post.get("isPrivate") if "isPrivate" in post else post.get("is_private"))
        }
        return normalize_post(item)

def update_post(post_id: str, user_id: str, content: str = None, mood_tag: str = None, image_url: str = None, is_private: bool = None, is_admin: bool = False):
    post = get_post_by_id(post_id, user_id)
    if not post:
        raise ValueError("Không tìm thấy bài viết.")
    p_user = post.get("userId") or post.get("user_id")
    if not is_admin and p_user != user_id:
        raise PermissionError("Bạn chỉ có quyền chỉnh sửa bài viết của chính mình.")

    now_local = datetime.now()
    up_content = content if content is not None else post.get("content")
    up_mood = mood_tag if mood_tag is not None else (post.get("moodTag") or post.get("mood_tag"))
    up_image = image_url if image_url is not None else (post.get("imageUrl") or post.get("image_url"))
    up_private = is_private if is_private is not None else (post.get("isPrivate") if "isPrivate" in post else post.get("is_private"))

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE posts SET content = %s, moodTag = %s, imageUrl = %s, isPrivate = %s, updatedAt = NOW() WHERE id = %s",
                (up_content, up_mood, up_image, 1 if up_private else 0, post_id)
            )
        conn.close()
        return get_post_by_id(post_id, user_id)
    else:
        store = get_local_store()
        p = next((item for item in store["posts"] if item.get("id") == post_id), None)
        if p:
            p["content"] = up_content
            p["mood_tag"] = up_mood
            p["moodTag"] = up_mood
            p["image_url"] = up_image
            p["imageUrl"] = up_image
            p["is_private"] = bool(up_private)
            p["isPrivate"] = bool(up_private)
            p["updated_at"] = now_local.isoformat()
            p["updatedAt"] = now_local.isoformat()
            save_local_store(store)
        return get_post_by_id(post_id, user_id)

def delete_post(post_id: str, user_id: str = None, is_admin: bool = False):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM posts WHERE id = %s", (post_id,))
            post = cur.fetchone()
            if not post:
                conn.close()
                raise ValueError("Không tìm thấy bài viết.")
            p_user = post.get("userId") or post.get("user_id")
            if user_id and not is_admin and p_user != user_id:
                conn.close()
                raise PermissionError("Bạn không có quyền xóa bài viết này.")
            cur.execute("DELETE FROM posts WHERE id = %s", (post_id,))
        conn.close()
        return True
    else:
        store = get_local_store()
        post = next((p for p in store["posts"] if p.get("id") == post_id), None)
        if not post:
            raise ValueError("Không tìm thấy bài viết.")
        p_user = post.get("userId") or post.get("user_id")
        if user_id and not is_admin and p_user != user_id:
            raise PermissionError("Bạn không có quyền xóa bài viết này.")

        store["posts"] = [p for p in store["posts"] if p.get("id") != post_id]
        store["comments"] = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) != post_id]
        if "postLikes" in store:
            store["postLikes"] = [l for l in store["postLikes"] if (l.get("postId") or l.get("post_id")) != post_id]
        if "post_likes" in store:
            store["post_likes"] = [l for l in store["post_likes"] if (l.get("postId") or l.get("post_id")) != post_id]
        if "savedPosts" in store:
            store["savedPosts"] = [s for s in store["savedPosts"] if (s.get("postId") or s.get("post_id")) != post_id]
        if "saved_posts" in store:
            store["saved_posts"] = [s for s in store["saved_posts"] if (s.get("postId") or s.get("post_id")) != post_id]
        save_local_store(store)
        return True

def get_approved_posts(mood_tag: str = None, keyword: str = None, page: int = 1, limit: int = 10, current_user_id: str = None):
    safe_page = max(1, int(page or 1))
    safe_limit = max(1, min(100, int(limit or 10)))
    offset = (safe_page - 1) * safe_limit

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        where_clause = "WHERE p.status = 'APPROVED' AND (p.isPrivate = 0 OR p.isPrivate IS NULL)"
        params = []
        if mood_tag and mood_tag != 'Tất cả':
            where_clause += " AND p.moodTag = %s"
            params.append(mood_tag)
        if keyword and keyword.strip():
            where_clause += " AND p.content LIKE %s"
            params.append(f"%{keyword.strip()}%")

        with conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM posts p {where_clause}", tuple(params))
            total = cur.fetchone()["total"]

            select_query = f"""
                SELECT p.*, u.anonymousName, u.avatarUrl,
                    (SELECT COUNT(*) FROM comments c WHERE c.postId = p.id) as comment_count,
                    (SELECT COUNT(*) FROM postLikes pl WHERE pl.postId = p.id) as like_count,
                    EXISTS(SELECT 1 FROM postLikes pl WHERE pl.postId = p.id AND pl.userId = %s) as user_has_liked,
                    EXISTS(SELECT 1 FROM savedPosts sp WHERE sp.postId = p.id AND sp.userId = %s) as user_has_saved
                FROM posts p
                LEFT JOIN users u ON p.userId = u.id
                {where_clause}
                ORDER BY p.createdAt DESC
                LIMIT %s OFFSET %s
            """
            q_params = [current_user_id or '', current_user_id or ''] + params + [safe_limit, offset]
            cur.execute(select_query, tuple(q_params))
            rows = cur.fetchall()
        conn.close()

        posts = [normalize_post(r) for r in rows]

        return {
            "posts": posts,
            "total": total,
            "page": safe_page,
            "limit": safe_limit,
            "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
        }
    else:
        store = get_local_store()
        lst = [p for p in store["posts"] if p.get("status") == 'APPROVED' and not (p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))]
        if mood_tag and mood_tag != 'Tất cả':
            lst = [p for p in lst if (p.get("moodTag") or p.get("mood_tag")) == mood_tag]
        if keyword and keyword.strip():
            q = keyword.strip().lower()
            lst = [p for p in lst if q in (p.get("content") or "").lower()]

        total = len(lst)
        paginated = lst[offset:offset + safe_limit]
        posts = []
        likes_list = store.get("postLikes") or store.get("post_likes", [])
        saves_list = store.get("savedPosts") or store.get("saved_posts", [])
        for p in paginated:
            uid = p.get("userId") or p.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            comments = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) == p.get("id")]
            likes = [l for l in likes_list if (l.get("postId") or l.get("post_id")) == p.get("id")]
            has_liked = any((l.get("userId") or l.get("user_id")) == current_user_id for l in likes) if current_user_id else False
            has_saved = any((s.get("postId") or s.get("post_id")) == p.get("id") and (s.get("userId") or s.get("user_id")) == current_user_id for s in saves_list) if current_user_id else False

            item = {
                **p,
                "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
                "avatar_url": (user.get("avatarUrl") or user.get("avatar_url")) if user else None,
                "comment_count": len(comments),
                "like_count": len(likes),
                "user_has_liked": has_liked,
                "user_has_saved": has_saved,
                "is_private": bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
            }
            posts.append(normalize_post(item))

        return {
            "posts": posts,
            "total": total,
            "page": safe_page,
            "limit": safe_limit,
            "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
        }

def get_posts_by_user_id(user_id: str, current_user_id: str = None, page: int = None, limit: int = None):
    if page is not None and isinstance(page, (int, str)):
        try:
            safe_page = max(1, int(page or 1))
            safe_limit = max(1, min(100, int(limit or 10))) if isinstance(limit, (int, str)) else 10
            offset = (safe_page - 1) * safe_limit
        except Exception:
            safe_page, safe_limit, offset = None, None, None
    else:
        safe_page, safe_limit, offset = None, None, None

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM posts WHERE userId = %s", (user_id,))
            total = cur.fetchone()["total"]

            query = """SELECT p.*, u.anonymousName, u.avatarUrl,
                    (SELECT COUNT(*) FROM comments c WHERE c.postId = p.id) as comment_count,
                    (SELECT COUNT(*) FROM postLikes pl WHERE pl.postId = p.id) as like_count,
                    EXISTS(SELECT 1 FROM postLikes pl WHERE pl.postId = p.id AND pl.userId = %s) as user_has_liked,
                    EXISTS(SELECT 1 FROM savedPosts sp WHERE sp.postId = p.id AND sp.userId = %s) as user_has_saved
                   FROM posts p
                   LEFT JOIN users u ON p.userId = u.id
                   WHERE p.userId = %s
                   ORDER BY p.createdAt DESC, p.id DESC"""
            if safe_limit is not None:
                query += " LIMIT %s OFFSET %s"
                cur.execute(query, (current_user_id or user_id, current_user_id or user_id, user_id, safe_limit, offset))
            else:
                cur.execute(query, (current_user_id or user_id, current_user_id or user_id, user_id))
            rows = cur.fetchall()
        conn.close()
        posts = [normalize_post(r) for r in rows]
        if safe_page is not None:
            return {
                "posts": posts,
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
            }
        return posts
    else:
        store = get_local_store()
        lst = [p for p in store["posts"] if (p.get("userId") or p.get("user_id")) == user_id]
        lst = sorted(lst, key=lambda x: str(x.get("createdAt") or x.get("created_at") or ""), reverse=True)
        total = len(lst)
        if safe_limit is not None:
            paginated = lst[offset:offset + safe_limit]
        else:
            paginated = lst
        result = []
        likes_list = store.get("postLikes") or store.get("post_likes", [])
        saves_list = store.get("savedPosts") or store.get("saved_posts", [])
        for p in paginated:
            uid = p.get("userId") or p.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            comments = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) == p.get("id")]
            likes = [l for l in likes_list if (l.get("postId") or l.get("post_id")) == p.get("id")]
            has_liked = any((l.get("userId") or l.get("user_id")) == (current_user_id or user_id) for l in likes)
            has_saved = any((s.get("postId") or s.get("post_id")) == p.get("id") and (s.get("userId") or s.get("user_id")) == (current_user_id or user_id) for s in saves_list)
            item = {
                **p,
                "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
                "avatar_url": (user.get("avatarUrl") or user.get("avatar_url")) if user else None,
                "comment_count": len(comments),
                "like_count": len(likes),
                "user_has_liked": has_liked,
                "user_has_saved": has_saved,
                "is_private": bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
            }
            result.append(normalize_post(item))
        if safe_page is not None:
            return {
                "posts": result,
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
            }
        return result

def toggle_like_post(post_id: str, user_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM postLikes WHERE postId = %s AND userId = %s", (post_id, user_id))
            existing = cur.fetchone()
            if existing:
                cur.execute("DELETE FROM postLikes WHERE postId = %s AND userId = %s", (post_id, user_id))
                liked = False
            else:
                cur.execute("INSERT INTO postLikes (id, postId, userId, createdAt) VALUES (%s, %s, %s, NOW())",
                            (str(uuid.uuid4()), post_id, user_id))
                liked = True
            cur.execute("SELECT COUNT(*) as count FROM postLikes WHERE postId = %s", (post_id,))
            count = cur.fetchone()["count"]
        conn.close()
        return {"liked": liked, "likeCount": count}
    else:
        store = get_local_store()
        key = "postLikes" if "postLikes" in store else "post_likes"
        store.setdefault(key, [])
        idx = next((i for i, l in enumerate(store[key]) if (l.get("postId") or l.get("post_id")) == post_id and (l.get("userId") or l.get("user_id")) == user_id), -1)
        if idx != -1:
            store[key].pop(idx)
            liked = False
        else:
            now_local = datetime.now()
            store[key].append({
                "id": str(uuid.uuid4()),
                "postId": post_id,
                "post_id": post_id,
                "userId": user_id,
                "user_id": user_id,
                "createdAt": now_local.isoformat(),
                "created_at": now_local.isoformat()
            })
            liked = True
        save_local_store(store)
        count = len([l for l in store[key] if (l.get("postId") or l.get("post_id")) == post_id])
        return {"liked": liked, "likeCount": count}

def toggle_save_post(post_id: str, user_id: str):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM savedPosts WHERE postId = %s AND userId = %s", (post_id, user_id))
            existing = cur.fetchone()
            if existing:
                cur.execute("DELETE FROM savedPosts WHERE postId = %s AND userId = %s", (post_id, user_id))
                saved = False
            else:
                cur.execute("INSERT INTO savedPosts (id, postId, userId, createdAt) VALUES (%s, %s, %s, NOW())",
                            (str(uuid.uuid4()), post_id, user_id))
                saved = True
        conn.close()
        return {"saved": saved}
    else:
        store = get_local_store()
        key = "savedPosts" if "savedPosts" in store else "saved_posts"
        store.setdefault(key, [])
        idx = next((i for i, s in enumerate(store[key]) if (s.get("postId") or s.get("post_id")) == post_id and (s.get("userId") or s.get("user_id")) == user_id), -1)
        if idx != -1:
            store[key].pop(idx)
            saved = False
        else:
            now_local = datetime.now()
            store[key].append({
                "id": str(uuid.uuid4()),
                "postId": post_id,
                "post_id": post_id,
                "userId": user_id,
                "user_id": user_id,
                "createdAt": now_local.isoformat(),
                "created_at": now_local.isoformat()
            })
            saved = True
        save_local_store(store)
        return {"saved": saved}

def get_saved_posts(user_id: str, page: int = None, limit: int = None):
    if page is not None and isinstance(page, (int, str)):
        try:
            safe_page = max(1, int(page or 1))
            safe_limit = max(1, min(100, int(limit or 10))) if isinstance(limit, (int, str)) else 10
            offset = (safe_page - 1) * safe_limit
        except Exception:
            safe_page, safe_limit, offset = None, None, None
    else:
        safe_page, safe_limit, offset = None, None, None

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM savedPosts WHERE userId = %s", (user_id,))
            total = cur.fetchone()["total"]

            query = """SELECT p.*, u.anonymousName, u.avatarUrl,
                    (SELECT COUNT(*) FROM comments c WHERE c.postId = p.id) as comment_count,
                    (SELECT COUNT(*) FROM postLikes pl WHERE pl.postId = p.id) as like_count,
                    EXISTS(SELECT 1 FROM postLikes pl WHERE pl.postId = p.id AND pl.userId = %s) as user_has_liked,
                    TRUE as user_has_saved,
                    sp.createdAt as saved_at
                   FROM savedPosts sp
                   JOIN posts p ON sp.postId = p.id
                   LEFT JOIN users u ON p.userId = u.id
                   WHERE sp.userId = %s
                   ORDER BY sp.createdAt DESC, p.id DESC"""
            if safe_limit is not None:
                query += " LIMIT %s OFFSET %s"
                cur.execute(query, (user_id, user_id, safe_limit, offset))
            else:
                cur.execute(query, (user_id, user_id))
            rows = cur.fetchall()
        conn.close()
        posts = [normalize_post(r) for r in rows]
        if safe_page is not None:
            return {
                "posts": posts,
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
            }
        return posts
    else:
        store = get_local_store()
        saves_list = store.get("savedPosts") or store.get("saved_posts", [])
        likes_list = store.get("postLikes") or store.get("post_likes", [])
        saved_entries = [s for s in saves_list if (s.get("userId") or s.get("user_id")) == user_id]
        saved_entries = sorted(saved_entries, key=lambda x: str(x.get("createdAt") or x.get("created_at") or ""), reverse=True)
        total = len(saved_entries)

        if safe_limit is not None:
            paginated = saved_entries[offset:offset + safe_limit]
        else:
            paginated = saved_entries

        result = []
        for s in paginated:
            pid = s.get("postId") or s.get("post_id")
            p = next((item for item in store["posts"] if item.get("id") == pid), None)
            if not p:
                continue
            uid = p.get("userId") or p.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            comments = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) == p.get("id")]
            likes = [l for l in likes_list if (l.get("postId") or l.get("post_id")) == p.get("id")]
            item = {
                **p,
                "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
                "avatar_url": (user.get("avatarUrl") or user.get("avatar_url")) if user else None,
                "comment_count": len(comments),
                "like_count": len(likes),
                "user_has_liked": any((l.get("userId") or l.get("user_id")) == user_id for l in likes),
                "user_has_saved": True,
                "is_private": bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private")),
                "saved_at": s.get("createdAt") or s.get("created_at")
            }
            result.append(normalize_post(item))
        if safe_page is not None:
            return {
                "posts": result,
                "total": total,
                "page": safe_page,
                "limit": safe_limit,
                "totalPages": math.ceil(total / safe_limit) if total > 0 else 1
            }
        return result

def report_post(report_id: str, post_id: str, reporter_id: str, reason: str, details: str = None):
    now_local = datetime.now()
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO postReports (id, postId, reporterId, reason, details, status, createdAt, updatedAt)
                   VALUES (%s, %s, %s, %s, %s, 'PENDING', NOW(), NOW())""",
                (report_id, post_id, reporter_id, reason, details)
            )
        conn.close()
        return {"id": report_id, "postId": post_id, "reporterId": reporter_id, "reason": reason, "details": details, "status": "PENDING", "createdAt": now_local.isoformat()}
    else:
        store = get_local_store()
        key = "postReports" if "postReports" in store else "post_reports"
        store.setdefault(key, [])
        new_report = {
            "id": report_id,
            "postId": post_id,
            "post_id": post_id,
            "reporterId": reporter_id,
            "reporter_id": reporter_id,
            "reason": reason,
            "details": details,
            "status": "PENDING",
            "createdAt": now_local.isoformat(),
            "created_at": now_local.isoformat()
        }
        store[key].append(new_report)
        save_local_store(store)
        return new_report

def get_post_reports(status: str = None):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        where = ""
        params = []
        if status:
            where = "WHERE r.status = %s"
            params.append(status)
        with conn.cursor() as cur:
            cur.execute(
                f"""SELECT r.*, p.content as post_content, p.moodTag as post_mood,
                           u.anonymousName as reporter_name,
                           author.anonymousName as author_name
                    FROM postReports r
                    LEFT JOIN posts p ON r.postId = p.id
                    LEFT JOIN users u ON r.reporterId = u.id
                    LEFT JOIN users author ON p.userId = author.id
                    {where}
                    ORDER BY r.createdAt DESC""",
                tuple(params)
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_post(r) for r in rows]
    else:
        store = get_local_store()
        lst = store.get("postReports") or store.get("post_reports", [])
        if status:
            lst = [r for r in lst if r.get("status") == status]
        result = []
        for r in lst:
            pid = r.get("postId") or r.get("post_id")
            rid = r.get("reporterId") or r.get("reporter_id")
            p = next((item for item in store["posts"] if item.get("id") == pid), None)
            reporter = next((u for u in store["users"] if u.get("id") == rid), None)
            author_id = (p.get("userId") or p.get("user_id")) if p else None
            author = next((u for u in store["users"] if u.get("id") == author_id), None)
            item = {
                **r,
                "post_content": p.get("content") if p else "[Bài viết đã bị xóa]",
                "post_mood": (p.get("moodTag") or p.get("mood_tag")) if p else None,
                "reporter_name": (reporter.get("anonymousName") or reporter.get("anonymous_name")) if reporter else "Người dùng ẩn danh",
                "author_name": (author.get("anonymousName") or author.get("anonymous_name")) if author else "Tác giả"
            }
            result.append(normalize_post(item))
        return result

def resolve_post_report(report_id: str, status: str, resolved_by: str = None):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("UPDATE postReports SET status = %s, resolvedBy = %s, updatedAt = NOW() WHERE id = %s", (status, resolved_by, report_id))
        conn.close()
        return True
    else:
        store = get_local_store()
        key = "postReports" if "postReports" in store else "post_reports"
        report = next((r for r in store.get(key, []) if r.get("id") == report_id), None)
        if report:
            report["status"] = status
            report["resolvedBy"] = resolved_by
            report["resolved_by"] = resolved_by
            save_local_store(store)
            return True
        return False

def get_all_posts_admin():
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT p.*, u.anonymousName,
                    (SELECT COUNT(*) FROM comments c WHERE c.postId = p.id) as comment_count,
                    (SELECT COUNT(*) FROM postLikes pl WHERE pl.postId = p.id) as like_count,
                    (SELECT COUNT(*) FROM postReports pr WHERE pr.postId = p.id) as report_count
                   FROM posts p
                   LEFT JOIN users u ON p.userId = u.id
                   ORDER BY p.createdAt DESC"""
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_post(r) for r in rows]
    else:
        store = get_local_store()
        result = []
        likes_list = store.get("postLikes") or store.get("post_likes", [])
        reports_list = store.get("postReports") or store.get("post_reports", [])
        for p in store["posts"]:
            uid = p.get("userId") or p.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            comments = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) == p.get("id")]
            likes = [l for l in likes_list if (l.get("postId") or l.get("post_id")) == p.get("id")]
            reports = [r for r in reports_list if (r.get("postId") or r.get("post_id")) == p.get("id")]
            item = {
                **p,
                "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
                "comment_count": len(comments),
                "like_count": len(likes),
                "report_count": len(reports),
                "is_private": bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
            }
            result.append(normalize_post(item))
        return result

def count_posts() -> int:
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM posts WHERE status = 'APPROVED'")
            row = cur.fetchone()
        conn.close()
        return row["total"] if row else 0
    else:
        store = get_local_store()
        return len([p for p in store["posts"] if p.get("status") == 'APPROVED'])
