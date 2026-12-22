import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from server.config.db import _store_lock, get_db_mode, get_local_store, get_mysql_conn, save_local_store
from server.models.aiChatModel import get_ai_chat_history, normalize_ai_message, normalize_ai_session
from server.models.challengeModel import get_user_challenges
from server.models.commentModel import get_all_comments_admin
from server.models.moodModel import get_user_mood_history
from server.models.notificationModel import get_user_notifications
from server.models.postInteractionModel import get_post_reports, resolve_post_report
from server.models.postModel import delete_post, get_post_by_id, get_posts_by_user_id, update_post_status
from server.models.safetyModel import normalize_safety_log
from server.models.userModel import get_user_by_id, update_user_status

_AUDIT_MAX_LOCAL_ROWS = 500
_VALID_POST_MODERATION_STATUSES = {"APPROVED", "PENDING", "REJECTED"}
_VALID_REPORT_STATUSES = {"PENDING", "REVIEWING", "RESOLVED", "REJECTED"}


def _normalize_audit_event(row: dict[str, Any]) -> dict[str, Any]:
    res = dict(row)
    pairs = [
        ("connId", "conn_id"),
        ("ipAddress", "ip_address"),
        ("userId", "user_id"),
        ("anonymousName", "anonymous_name"),
        ("eventType", "event_type"),
        ("createdAt", "created_at"),
    ]
    for camel, snake in pairs:
        val = res.get(camel) if camel in res else res.get(snake)
        if camel == "createdAt" and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[camel] = val
        res[snake] = val
    return res


def log_server_event(
    event_type: str,
    conn_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    port: Optional[int] = None,
    user_id: Optional[str] = None,
    anonymous_name: Optional[str] = None,
    details: str = "",
) -> dict[str, Any]:
    """Persist a TCP Server lifecycle or moderation audit event (never anonymous chat contents)."""
    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    clean_type = str(event_type or "INFO").strip().upper()[:40]
    clean_details = str(details or "")[:1000]

    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO serverAuditLogs
                   (id, connId, ipAddress, port, userId, anonymousName, eventType, details, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (event_id, conn_id, ip_address, port, user_id, anonymous_name, clean_type, clean_details, now),
            )
        conn.close()
        return _normalize_audit_event({
            "id": event_id,
            "connId": conn_id,
            "ipAddress": ip_address,
            "port": port,
            "userId": user_id,
            "anonymousName": anonymous_name,
            "eventType": clean_type,
            "details": clean_details,
            "createdAt": now.isoformat(),
        })

    with _store_lock:
        store = get_local_store()
        key = "serverAuditLogs" if "serverAuditLogs" in store else "server_audit_logs"
        entry = _normalize_audit_event({
            "id": event_id,
            "connId": conn_id,
            "ipAddress": ip_address,
            "port": port,
            "userId": user_id,
            "anonymousName": anonymous_name,
            "eventType": clean_type,
            "details": clean_details,
            "createdAt": now.isoformat(),
        })
        logs = store.setdefault(key, [])
        logs.insert(0, entry)
        if len(logs) > _AUDIT_MAX_LOCAL_ROWS:
            del logs[_AUDIT_MAX_LOCAL_ROWS:]
        save_local_store(store)
    return entry


def get_recent_server_events(limit: int = 100) -> list[dict[str, Any]]:
    """Return latest TCP server audit events."""
    safe_limit = max(1, min(500, int(limit or 100)))
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM serverAuditLogs ORDER BY createdAt DESC LIMIT %s",
                (safe_limit,),
            )
            rows = cur.fetchall() or []
        conn.close()
        return [_normalize_audit_event(r) for r in rows]

    store = get_local_store()
    logs = store.get("serverAuditLogs") or store.get("server_audit_logs", [])
    return [_normalize_audit_event(r) for r in logs[:safe_limit]]


def list_ai_sessions_admin(user_id: Optional[str] = None, limit: int = 100) -> list[dict[str, Any]]:
    """List persisted AI Buddy chat sessions across all clients or for a single user."""
    safe_limit = max(1, min(500, int(limit or 100)))
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            if user_id:
                cur.execute(
                    """SELECT s.*, u.anonymousName as user_anonymous_name, u.username as user_username,
                              (SELECT COUNT(*) FROM aiChatMessages m WHERE m.sessionId = s.id) as message_count
                       FROM aiChatSessions s
                       LEFT JOIN users u ON s.userId = u.id
                       WHERE s.userId = %s
                       ORDER BY s.updatedAt DESC LIMIT %s""",
                    (user_id, safe_limit),
                )
            else:
                cur.execute(
                    """SELECT s.*, u.anonymousName as user_anonymous_name, u.username as user_username,
                              (SELECT COUNT(*) FROM aiChatMessages m WHERE m.sessionId = s.id) as message_count
                       FROM aiChatSessions s
                       LEFT JOIN users u ON s.userId = u.id
                       ORDER BY s.updatedAt DESC LIMIT %s""",
                    (safe_limit,),
                )
            rows = cur.fetchall() or []
        conn.close()
        return [normalize_ai_session(r) for r in rows]

    store = get_local_store()
    sessions = store.get("aiChatSessions") or store.get("ai_chat_sessions", [])
    messages = store.get("aiChatMessages") or store.get("ai_chat_messages", [])
    users_by_id = {u.get("id"): u for u in store.get("users", [])}

    msg_counts: dict[str, int] = {}
    for m in messages:
        sid = m.get("sessionId") or m.get("session_id")
        if sid:
            msg_counts[sid] = msg_counts.get(sid, 0) + 1

    filtered = []
    for s in sessions:
        uid = s.get("userId") or s.get("user_id")
        if user_id and uid != user_id:
            continue
        item = normalize_ai_session(s) or {}
        u = users_by_id.get(uid) or {}
        item["user_anonymous_name"] = u.get("anonymousName") or u.get("anonymous_name") or "Người dùng"
        item["user_username"] = u.get("username")
        item["message_count"] = msg_counts.get(item.get("id"), 0)
        filtered.append(item)

    filtered.sort(key=lambda x: str(x.get("updatedAt") or x.get("createdAt") or ""), reverse=True)
    return filtered[:safe_limit]


def get_ai_session_messages_admin(session_id: str, limit: int = 200) -> list[dict[str, Any]]:
    """Fetch persisted AI Buddy messages for a specific session ID."""
    safe_limit = max(1, min(1000, int(limit or 200)))
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM aiChatMessages WHERE sessionId = %s ORDER BY createdAt ASC LIMIT %s",
                (session_id, safe_limit),
            )
            rows = cur.fetchall() or []
        conn.close()
        return [normalize_ai_message(r) for r in rows]

    store = get_local_store()
    messages = store.get("aiChatMessages") or store.get("ai_chat_messages", [])
    matched = [m for m in messages if (m.get("sessionId") or m.get("session_id")) == session_id]
    return [normalize_ai_message(m) for m in matched[-safe_limit:]]


def _get_user_safety_logs(user_id: str, limit: int = 50) -> list[dict[str, Any]]:
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM safetyShieldLogs WHERE userId = %s ORDER BY createdAt DESC LIMIT %s",
                (user_id, limit),
            )
            rows = cur.fetchall() or []
        conn.close()
        return [normalize_safety_log(r) for r in rows]

    store = get_local_store()
    logs = store.get("safetyShieldLogs") or store.get("safety_shield_logs", [])
    matched = [l for l in logs if (l.get("userId") or l.get("user_id")) == user_id]
    return [normalize_safety_log(l) for l in matched[:limit]]


def get_user_full_snapshot(user_id: str, live_room: Optional[dict[str, Any]] = None) -> Optional[dict[str, Any]]:
    """Aggregate complete Server-side view of a client (all posts incl. private, AI chats, moods, safety, RAM chat summary)."""
    user = get_user_by_id(user_id)
    if not user:
        return None

    safe_user = dict(user)
    for secret_key in ("passwordHash", "password_hash", "recoveryCodeHash", "recovery_code_hash", "recoveryTokenHash", "recovery_token_hash"):
        safe_user.pop(secret_key, None)

    all_posts = get_posts_by_user_id(user_id, current_user_id=user_id)
    if isinstance(all_posts, dict):
        all_posts = all_posts.get("posts", [])

    all_comments = [
        c for c in get_all_comments_admin()
        if (c.get("userId") or c.get("user_id")) == user_id
    ]

    ai_sessions = list_ai_sessions_admin(user_id=user_id, limit=50)
    for sess in ai_sessions:
        sess["messages"] = get_ai_session_messages_admin(sess["id"], limit=200)

    return {
        "user": safe_user,
        "posts": all_posts,
        "comments": all_comments,
        "aiSessions": ai_sessions,
        "moodLogs": get_user_mood_history(user_id, days=30),
        "challenge": get_user_challenges(user_id),
        "safetyLogs": _get_user_safety_logs(user_id, limit=50),
        "notifications": get_user_notifications(user_id, limit=50),
        "liveRoom": live_room,
    }


def moderate_post_admin(post_id: str, status: str, reason: Optional[str] = None) -> dict[str, Any]:
    """Approve, reject, or reset pending status for any post from Server Manager."""
    clean_status = str(status or "").strip().upper()
    if clean_status not in _VALID_POST_MODERATION_STATUSES:
        raise ValueError("Trạng thái bài viết phải là APPROVED, PENDING hoặc REJECTED.")

    existing = get_post_by_id(post_id)
    if not existing:
        raise ValueError("Không tìm thấy bài viết.")

    clean_reason = reason.strip()[:250] if isinstance(reason, str) and reason.strip() else None
    update_post_status(post_id, clean_status, clean_reason if clean_status == "REJECTED" else None)
    updated = get_post_by_id(post_id)
    assert updated is not None
    return updated


def resolve_report_admin(
    report_id: str,
    status: str,
    resolved_by: str = "admin-master-id",
    delete_reported_post: bool = False,
    suspend_author: bool = False,
) -> dict[str, Any]:
    """Resolve a violation report and optionally delete the offending post or suspend its author."""
    clean_status = str(status or "").strip().upper()
    if clean_status not in _VALID_REPORT_STATUSES:
        raise ValueError("Trạng thái xử lý báo cáo không hợp lệ.")

    reports = get_post_reports()
    target = next((r for r in reports if r.get("id") == report_id), None)
    if not target:
        raise ValueError("Không tìm thấy báo cáo vi phạm.")

    post_id = target.get("postId") or target.get("post_id")
    post_obj = get_post_by_id(post_id) if post_id else None
    author_id = (
        (post_obj.get("userId") or post_obj.get("user_id"))
        if post_obj
        else (target.get("targetUserId") or target.get("target_user_id"))
    )

    resolve_post_report(report_id, clean_status, resolved_by=resolved_by)

    author_suspended = False
    if suspend_author and author_id:
        author_obj = get_user_by_id(author_id)
        if author_obj and author_obj.get("role") != "admin":
            update_user_status(author_id, "SUSPENDED")
            author_suspended = True

    post_deleted = False
    if delete_reported_post and post_id and post_obj:
        snap = str(post_obj.get("content") or "")[:500]
        if get_db_mode() == "mysql":
            conn = get_mysql_conn()
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE postReports SET postSnapshot = %s, targetUserId = COALESCE(targetUserId, %s) WHERE id = %s",
                    (snap, author_id, report_id),
                )
            conn.close()
        else:
            with _store_lock:
                store = get_local_store()
                key = "postReports" if "postReports" in store else "post_reports"
                for r in store.get(key, []):
                    if r.get("id") == report_id:
                        r["postSnapshot"] = snap
                        if not (r.get("targetUserId") or r.get("target_user_id")) and author_id:
                            r["targetUserId"] = author_id
                            r["target_user_id"] = author_id
                        save_local_store(store)
                        break
        delete_post(post_id, user_id=None, is_admin=True)
        post_deleted = True

    return {
        "reportId": report_id,
        "status": clean_status,
        "postId": post_id,
        "postDeleted": post_deleted,
        "authorId": author_id,
        "authorSuspended": author_suspended,
    }
