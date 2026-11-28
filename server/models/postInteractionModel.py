import uuid
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn
from server.models.postModel import (
    normalize_post,
    parse_pagination,
    build_page_result,
    enrich_local_post,
)


def toggle_like_post(post_id: str, user_id: str):
    """Toggle like status on a post for a user."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM postLikes WHERE postId = %s AND userId = %s", (post_id, user_id))
            existing = cur.fetchone()
            if existing:
                cur.execute("DELETE FROM postLikes WHERE postId = %s AND userId = %s", (post_id, user_id))
                liked = False
            else:
                cur.execute(
                    "INSERT INTO postLikes (id, postId, userId, createdAt) VALUES (%s, %s, %s, NOW())",
                    (str(uuid.uuid4()), post_id, user_id),
                )
                liked = True
            cur.execute("SELECT COUNT(*) as count FROM postLikes WHERE postId = %s", (post_id,))
            count = cur.fetchone()["count"]
        conn.close()
        return {"liked": liked, "likeCount": count}

    store = get_local_store()
    key = "postLikes" if "postLikes" in store else "post_likes"
    store.setdefault(key, [])
    idx = next(
        (
            i
            for i, l in enumerate(store[key])
            if (l.get("postId") or l.get("post_id")) == post_id and (l.get("userId") or l.get("user_id")) == user_id
        ),
        -1,
    )
    if idx != -1:
        store[key].pop(idx)
        liked = False
    else:
        now_iso = datetime.now().isoformat()
        store[key].append({
            "id": str(uuid.uuid4()),
            "postId": post_id,
            "post_id": post_id,
            "userId": user_id,
            "user_id": user_id,
            "createdAt": now_iso,
            "created_at": now_iso,
        })
        liked = True
    save_local_store(store)
    count = len([l for l in store[key] if (l.get("postId") or l.get("post_id")) == post_id])
    return {"liked": liked, "likeCount": count}


def toggle_save_post(post_id: str, user_id: str):
    """Toggle bookmark status on a post for a user."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM savedPosts WHERE postId = %s AND userId = %s", (post_id, user_id))
            existing = cur.fetchone()
            if existing:
                cur.execute("DELETE FROM savedPosts WHERE postId = %s AND userId = %s", (post_id, user_id))
                saved = False
            else:
                cur.execute(
                    "INSERT INTO savedPosts (id, postId, userId, createdAt) VALUES (%s, %s, %s, NOW())",
                    (str(uuid.uuid4()), post_id, user_id),
                )
                saved = True
        conn.close()
        return {"saved": saved}

    store = get_local_store()
    key = "savedPosts" if "savedPosts" in store else "saved_posts"
    store.setdefault(key, [])
    idx = next(
        (
            i
            for i, s in enumerate(store[key])
            if (s.get("postId") or s.get("post_id")) == post_id and (s.get("userId") or s.get("user_id")) == user_id
        ),
        -1,
    )
    if idx != -1:
        store[key].pop(idx)
        saved = False
    else:
        now_iso = datetime.now().isoformat()
        store[key].append({
            "id": str(uuid.uuid4()),
            "postId": post_id,
            "post_id": post_id,
            "userId": user_id,
            "user_id": user_id,
            "createdAt": now_iso,
            "created_at": now_iso,
        })
        saved = True
    save_local_store(store)
    return {"saved": saved}


def get_saved_posts(user_id: str, page: int = None, limit: int = None):
    """Fetch posts saved by a user, optionally paginated."""
    safe_page, safe_limit, offset = parse_pagination(page, limit)

    if get_db_mode() == "mysql":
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
                cur.execute(query + " LIMIT %s OFFSET %s", (user_id, user_id, safe_limit, offset))
            else:
                cur.execute(query, (user_id, user_id))
            rows = cur.fetchall()
        conn.close()
        posts = [normalize_post(r) for r in rows]
        return build_page_result(posts, total, safe_page, safe_limit) if safe_page is not None else posts

    store = get_local_store()
    saves_list = store.get("savedPosts") or store.get("saved_posts", [])
    saved_entries = [s for s in saves_list if (s.get("userId") or s.get("user_id")) == user_id]
    saved_entries = sorted(saved_entries, key=lambda x: str(x.get("createdAt") or x.get("created_at") or ""), reverse=True)
    total = len(saved_entries)
    paginated = saved_entries[offset : offset + safe_limit] if safe_limit is not None else saved_entries

    result = []
    for s in paginated:
        pid = s.get("postId") or s.get("post_id")
        p = next((item for item in store["posts"] if item.get("id") == pid), None)
        if not p:
            continue
        result.append(
            enrich_local_post(
                p,
                store,
                current_user_id=user_id,
                extra={"user_has_saved": True, "saved_at": s.get("createdAt") or s.get("created_at")},
            )
        )
    return build_page_result(result, total, safe_page, safe_limit) if safe_page is not None else result


def report_post(report_id: str, post_id: str, reporter_id: str, reason: str, details: str = None):
    """Create a moderation report against a post."""
    now_local = datetime.now()
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO postReports (id, postId, reporterId, reason, details, status, createdAt, updatedAt)
                   VALUES (%s, %s, %s, %s, %s, 'PENDING', NOW(), NOW())""",
                (report_id, post_id, reporter_id, reason, details),
            )
        conn.close()
        return {
            "id": report_id,
            "postId": post_id,
            "reporterId": reporter_id,
            "reason": reason,
            "details": details,
            "status": "PENDING",
            "createdAt": now_local.isoformat(),
        }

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
        "created_at": now_local.isoformat(),
    }
    store[key].append(new_report)
    save_local_store(store)
    return new_report


def get_post_reports(status: str = None):
    """List post reports, optionally filtered by status."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        where = "WHERE r.status = %s" if status else ""
        params = (status,) if status else ()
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
                params,
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_post(r) for r in rows]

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
            "author_name": (author.get("anonymousName") or author.get("anonymous_name")) if author else "Tác giả",
        }
        result.append(normalize_post(item))
    return result


def resolve_post_report(report_id: str, status: str, resolved_by: str = None):
    """Update resolution status for a post report."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE postReports SET status = %s, resolvedBy = %s, updatedAt = NOW() WHERE id = %s",
                (status, resolved_by, report_id),
            )
        conn.close()
        return True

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
