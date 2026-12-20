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
            cur.execute(
                """SELECT COUNT(*) as total FROM savedPosts sp
                   JOIN posts p ON sp.postId = p.id
                   WHERE sp.userId = %s AND p.status = 'APPROVED' AND (p.isPrivate = FALSE OR p.userId = %s)""",
                (user_id, user_id),
            )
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
                   WHERE sp.userId = %s AND p.status = 'APPROVED' AND (p.isPrivate = FALSE OR p.userId = %s)
                   ORDER BY sp.createdAt DESC, p.id DESC"""
            if safe_limit is not None:
                cur.execute(query + " LIMIT %s OFFSET %s", (user_id, user_id, user_id, safe_limit, offset))
            else:
                cur.execute(query, (user_id, user_id, user_id))
            rows = cur.fetchall()
        conn.close()
        posts = [normalize_post(r) for r in rows]
        return build_page_result(posts, total, safe_page, safe_limit) if safe_page is not None else posts

    store = get_local_store()
    saves_list = store.get("savedPosts") or store.get("saved_posts", [])
    posts_by_id = {p.get("id"): p for p in store.get("posts", [])}
    saved_entries = []
    for s in saves_list:
        if (s.get("userId") or s.get("user_id")) != user_id:
            continue
        pid = s.get("postId") or s.get("post_id")
        p = posts_by_id.get(pid)
        if not p or p.get("status") != "APPROVED":
            continue
        is_priv = bool(p.get("isPrivate") if "isPrivate" in p else p.get("is_private"))
        if is_priv and (p.get("userId") or p.get("user_id")) != user_id:
            continue
        saved_entries.append(s)

    saved_entries = sorted(saved_entries, key=lambda x: str(x.get("createdAt") or x.get("created_at") or ""), reverse=True)
    total = len(saved_entries)
    paginated = saved_entries[offset : offset + safe_limit] if safe_limit is not None else saved_entries

    result = []
    for s in paginated:
        pid = s.get("postId") or s.get("post_id")
        p = posts_by_id.get(pid)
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
                """INSERT INTO postReports (id, postId, reportType, targetUserId, reporterId, reason, details, status, createdAt, updatedAt)
                   VALUES (%s, %s, 'POST', NULL, %s, %s, %s, 'PENDING', NOW(), NOW())""",
                (report_id, post_id, reporter_id, reason, details),
            )
        conn.close()
        return normalize_post({
            "id": report_id,
            "postId": post_id,
            "reportType": "POST",
            "targetUserId": None,
            "reporterId": reporter_id,
            "reason": reason,
            "details": details,
            "status": "PENDING",
            "createdAt": now_local.isoformat(),
        })

    store = get_local_store()
    key = "postReports" if "postReports" in store else "post_reports"
    store.setdefault(key, [])
    new_report = {
        "id": report_id,
        "postId": post_id,
        "post_id": post_id,
        "reportType": "POST",
        "report_type": "POST",
        "targetUserId": None,
        "target_user_id": None,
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
    return normalize_post(new_report)


def report_p2p_chat(
    report_id: str,
    reporter_id: str,
    target_user_id: str,
    reason: str,
    evidence_snapshot: str,
    details: str = None,
) -> dict:
    """Create a moderation report against a peer in a P2P chat session."""
    now_local = datetime.now()
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO postReports (id, postId, reportType, targetUserId, postSnapshot, reporterId, reason, details, status, createdAt, updatedAt)
                   VALUES (%s, NULL, 'P2P_CHAT', %s, %s, %s, %s, %s, 'PENDING', NOW(), NOW())""",
                (report_id, target_user_id, evidence_snapshot, reporter_id, reason, details),
            )
        conn.close()
        return normalize_post({
            "id": report_id,
            "postId": None,
            "reportType": "P2P_CHAT",
            "targetUserId": target_user_id,
            "postSnapshot": evidence_snapshot,
            "reporterId": reporter_id,
            "reason": reason,
            "details": details,
            "status": "PENDING",
            "createdAt": now_local.isoformat(),
        })

    store = get_local_store()
    key = "postReports" if "postReports" in store else "post_reports"
    store.setdefault(key, [])
    new_report = {
        "id": report_id,
        "postId": None,
        "post_id": None,
        "reportType": "P2P_CHAT",
        "report_type": "P2P_CHAT",
        "targetUserId": target_user_id,
        "target_user_id": target_user_id,
        "postSnapshot": evidence_snapshot,
        "post_snapshot": evidence_snapshot,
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
    return normalize_post(new_report)


def get_post_reports(status: str = None):
    """List post and P2P chat moderation reports, optionally filtered by status."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        where = "WHERE r.status = %s" if status else ""
        params = (status,) if status else ()
        with conn.cursor() as cur:
            cur.execute(
                f"""SELECT r.*,
                           COALESCE(r.reportType, 'POST') as reportType,
                           r.targetUserId as targetUserId,
                           COALESCE(p.userId, r.targetUserId) as author_id,
                           CASE
                               WHEN r.reportType = 'P2P_CHAT'
                                   THEN CASE
                                       WHEN r.postSnapshot IS NOT NULL AND r.postSnapshot != ''
                                           THEN CONCAT('[Chứng cứ Chat P2P] ', r.postSnapshot)
                                       ELSE '[Chứng cứ Chat P2P]'
                                   END
                               ELSE COALESCE(p.content, r.postSnapshot, '[Bài viết đã bị xóa]')
                           END as post_content,
                           CASE
                               WHEN r.reportType = 'P2P_CHAT' THEN 'Chat P2P'
                               ELSE p.moodTag
                           END as post_mood,
                           u.anonymousName as reporter_name,
                           COALESCE(author.anonymousName, 'Tác giả') as author_name
                    FROM postReports r
                    LEFT JOIN posts p ON r.postId = p.id
                    LEFT JOIN users u ON r.reporterId = u.id
                    LEFT JOIN users author ON author.id = COALESCE(p.userId, r.targetUserId)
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
        rtype = r.get("reportType") or r.get("report_type") or "POST"
        target_uid = r.get("targetUserId") or r.get("target_user_id")
        p = next((item for item in store["posts"] if item.get("id") == pid), None) if pid else None
        reporter = next((u for u in store["users"] if u.get("id") == rid), None)
        author_id = (p.get("userId") or p.get("user_id")) if p else target_uid
        author = next((u for u in store["users"] if u.get("id") == author_id), None) if author_id else None
        snap = r.get("postSnapshot") or r.get("post_snapshot")
        if rtype == "P2P_CHAT":
            post_content = f"[Chứng cứ Chat P2P] {snap}".strip() if snap else "[Chứng cứ Chat P2P]"
            post_mood = "Chat P2P"
        else:
            post_content = p.get("content") if p else (snap or "[Bài viết đã bị xóa]")
            post_mood = (p.get("moodTag") or p.get("mood_tag")) if p else None
        item = {
            **r,
            "reportType": rtype,
            "targetUserId": target_uid,
            "author_id": author_id,
            "post_content": post_content,
            "post_mood": post_mood,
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
