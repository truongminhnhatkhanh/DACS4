import uuid
import math
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn


def normalize_post(post):
    """Normalize post/report dict with both camelCase and snake_case keys."""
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
        ("aiCategory", "ai_category"),
        ("aiSeverity", "ai_severity"),
        ("reportType", "report_type"),
        ("targetUserId", "target_user_id"),
        ("postSnapshot", "post_snapshot"),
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


def parse_pagination(page=None, limit=None):
    """Parse optional pagination inputs into (safe_page, safe_limit, offset)."""
    if page is not None and isinstance(page, (int, str)):
        try:
            safe_page = max(1, int(page or 1))
            safe_limit = max(1, min(100, int(limit or 10))) if isinstance(limit, (int, str)) else 10
            return safe_page, safe_limit, (safe_page - 1) * safe_limit
        except Exception:
            pass
    return None, None, None


def build_page_result(posts: list, total: int, safe_page: int, safe_limit: int) -> dict:
    """Build standard paginated response dictionary."""
    return {
        "posts": posts,
        "total": total,
        "page": safe_page,
        "limit": safe_limit,
        "totalPages": math.ceil(total / safe_limit) if total > 0 else 1,
    }


def enrich_local_post(
    post: dict,
    store: dict,
    current_user_id: str = None,
    include_reports: bool = False,
    extra: dict = None,
) -> dict:
    """Attach author metadata, counts, and user interaction flags for local store posts."""
    post_id = post.get("id")
    uid = post.get("userId") or post.get("user_id")
    user = next((u for u in store.get("users", []) if u.get("id") == uid), None)
    comments = [c for c in store.get("comments", []) if (c.get("postId") or c.get("post_id")) == post_id]
    likes_list = store.get("postLikes") or store.get("post_likes", [])
    saves_list = store.get("savedPosts") or store.get("saved_posts", [])
    likes = [l for l in likes_list if (l.get("postId") or l.get("post_id")) == post_id]

    item = {
        **post,
        "anonymous_name": (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh",
        "avatar_url": (user.get("avatarUrl") or user.get("avatar_url")) if user else None,
        "comment_count": len(comments),
        "like_count": len(likes),
        "is_private": bool(post.get("isPrivate") if "isPrivate" in post else post.get("is_private")),
    }
    if current_user_id is not None or not include_reports:
        has_liked = any((l.get("userId") or l.get("user_id")) == current_user_id for l in likes) if current_user_id else False
        has_saved = (
            any((s.get("postId") or s.get("post_id")) == post_id and (s.get("userId") or s.get("user_id")) == current_user_id for s in saves_list)
            if current_user_id
            else False
        )
        item["user_has_liked"] = has_liked
        item["user_has_saved"] = has_saved
    if include_reports:
        reports_list = store.get("postReports") or store.get("post_reports", [])
        item["report_count"] = len([r for r in reports_list if (r.get("postId") or r.get("post_id")) == post_id])
    if extra:
        item.update(extra)
    return normalize_post(item)


def create_post(
    post_id: str,
    user_id: str,
    mood_tag: str,
    content: str,
    image_url: str = None,
    is_private: bool = False,
    status: str = "PENDING",
    rejection_reason: str = None,
    ai_category: str = None,
    ai_severity: str = None,
):
    now_local = datetime.now()
    is_priv_val = 1 if is_private else 0

    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO posts (id, userId, moodTag, content, imageUrl, isPrivate, status, rejectionReason, aiCategory, aiSeverity, createdAt, updatedAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())""",
                (post_id, user_id, mood_tag, content, image_url, is_priv_val, status, rejection_reason, ai_category, ai_severity),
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
            "aiCategory": ai_category,
            "aiSeverity": ai_severity,
            "createdAt": now_local.isoformat(),
            "updatedAt": now_local.isoformat(),
        })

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
        "ai_category": ai_category,
        "aiCategory": ai_category,
        "ai_severity": ai_severity,
        "aiSeverity": ai_severity,
        "created_at": now_local.isoformat(),
        "createdAt": now_local.isoformat(),
        "updated_at": now_local.isoformat(),
        "updatedAt": now_local.isoformat(),
    }
    store["posts"].insert(0, new_post)
    save_local_store(store)
    return normalize_post(new_post)


def update_post_status(
    post_id: str,
    status: str,
    rejection_reason: str = None,
    ai_category: str = None,
    ai_severity: str = None,
):
    now_local = datetime.now()
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            fields = ["status = %s", "rejectionReason = %s", "updatedAt = NOW()"]
            params = [status, rejection_reason]
            if ai_category is not None:
                fields.append("aiCategory = %s")
                params.append(ai_category)
            if ai_severity is not None:
                fields.append("aiSeverity = %s")
                params.append(ai_severity)
            params.append(post_id)
            cur.execute(
                f"UPDATE posts SET {', '.join(fields)} WHERE id = %s",
                tuple(params),
            )
        conn.close()
        return

    store = get_local_store()
    post = next((p for p in store["posts"] if p.get("id") == post_id), None)
    if post:
        post["status"] = status
        post["rejection_reason"] = rejection_reason
        post["rejectionReason"] = rejection_reason
        if ai_category is not None:
            post["ai_category"] = ai_category
            post["aiCategory"] = ai_category
        if ai_severity is not None:
            post["ai_severity"] = ai_severity
            post["aiSeverity"] = ai_severity
        post["updated_at"] = now_local.isoformat()
        post["updatedAt"] = now_local.isoformat()
        save_local_store(store)


def get_post_by_id(post_id: str, current_user_id: str = None):
    if get_db_mode() == "mysql":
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
                (current_user_id or "", current_user_id or "", post_id),
            )
            row = cur.fetchone()
        conn.close()
        return normalize_post(row) if row else None

    store = get_local_store()
    post = next((p for p in store["posts"] if p.get("id") == post_id), None)
    if not post:
        return None
    return enrich_local_post(post, store, current_user_id=current_user_id)


def update_post(
    post_id: str,
    user_id: str,
    content: str = None,
    mood_tag: str = None,
    image_url: str = None,
    is_private: bool = None,
    is_admin: bool = False,
):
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

    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE posts SET content = %s, moodTag = %s, imageUrl = %s, isPrivate = %s, updatedAt = NOW() WHERE id = %s",
                (up_content, up_mood, up_image, 1 if up_private else 0, post_id),
            )
        conn.close()
        return get_post_by_id(post_id, user_id)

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
    if get_db_mode() == "mysql":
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

    store = get_local_store()
    post = next((p for p in store["posts"] if p.get("id") == post_id), None)
    if not post:
        raise ValueError("Không tìm thấy bài viết.")
    p_user = post.get("userId") or post.get("user_id")
    if user_id and not is_admin and p_user != user_id:
        raise PermissionError("Bạn không có quyền xóa bài viết này.")

    store["posts"] = [p for p in store["posts"] if p.get("id") != post_id]
    store["comments"] = [c for c in store["comments"] if (c.get("postId") or c.get("post_id")) != post_id]
    for key in ("postLikes", "post_likes", "savedPosts", "saved_posts"):
        if key in store:
            store[key] = [item for item in store[key] if (item.get("postId") or item.get("post_id")) != post_id]
    save_local_store(store)
    return True


def get_approved_posts(mood_tag: str = None, keyword: str = None, page: int = 1, limit: int = 10, current_user_id: str = None):
    safe_page = max(1, int(page or 1))
    safe_limit = max(1, min(100, int(limit or 10)))
    offset = (safe_page - 1) * safe_limit

    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        where_clause = "WHERE p.status = 'APPROVED' AND (p.isPrivate = 0 OR p.isPrivate IS NULL)"
        params = []
        if mood_tag and mood_tag != "Tất cả":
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
            q_params = [current_user_id or "", current_user_id or ""] + params + [safe_limit, offset]
            cur.execute(select_query, tuple(q_params))
            rows = cur.fetchall()
        conn.close()
        return build_page_result([normalize_post(r) for r in rows], total, safe_page, safe_limit)

    store = get_local_store()
    lst = [
        p for p in store["posts"]
        if p.get("status") == "APPROVED" and not (p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
    ]
    if mood_tag and mood_tag != "Tất cả":
        lst = [p for p in lst if (p.get("moodTag") or p.get("mood_tag")) == mood_tag]
    if keyword and keyword.strip():
        q = keyword.strip().lower()
        lst = [p for p in lst if q in (p.get("content") or "").lower()]

    total = len(lst)
    posts = [enrich_local_post(p, store, current_user_id=current_user_id) for p in lst[offset : offset + safe_limit]]
    return build_page_result(posts, total, safe_page, safe_limit)


def get_posts_by_user_id(user_id: str, current_user_id: str = None, page: int = None, limit: int = None):
    safe_page, safe_limit, offset = parse_pagination(page, limit)
    viewer_id = current_user_id or user_id

    if get_db_mode() == "mysql":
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
                cur.execute(query + " LIMIT %s OFFSET %s", (viewer_id, viewer_id, user_id, safe_limit, offset))
            else:
                cur.execute(query, (viewer_id, viewer_id, user_id))
            rows = cur.fetchall()
        conn.close()
        posts = [normalize_post(r) for r in rows]
        return build_page_result(posts, total, safe_page, safe_limit) if safe_page is not None else posts

    store = get_local_store()
    lst = [p for p in store["posts"] if (p.get("userId") or p.get("user_id")) == user_id]
    lst = sorted(lst, key=lambda x: str(x.get("createdAt") or x.get("created_at") or ""), reverse=True)
    total = len(lst)
    paginated = lst[offset : offset + safe_limit] if safe_limit is not None else lst
    result = [enrich_local_post(p, store, current_user_id=viewer_id) for p in paginated]
    return build_page_result(result, total, safe_page, safe_limit) if safe_page is not None else result


def get_all_posts_admin():
    if get_db_mode() == "mysql":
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

    store = get_local_store()
    return [enrich_local_post(p, store, include_reports=True) for p in store["posts"]]


def count_posts() -> int:
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM posts WHERE status = 'APPROVED'")
            row = cur.fetchone()
        conn.close()
        return row["total"] if row else 0

    store = get_local_store()
    return len([p for p in store["posts"] if p.get("status") == "APPROVED"])
