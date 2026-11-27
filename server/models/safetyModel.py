import json
from datetime import datetime
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

def normalize_safety_log(log):
    if not log:
        return None
    res = dict(log)
    pairs = [
        ("userId", "user_id"),
        ("riskLevel", "risk_level"),
        ("emergencyAlert", "emergency_alert"),
        ("flaggedIssues", "flagged_issues"),
        ("createdAt", "created_at"),
        ("anonymousName", "anonymous_name"),
    ]
    for c, s in pairs:
        val = res.get(c) if c in res else res.get(s)
        if c == "createdAt" and hasattr(val, "isoformat"):
            val = val.isoformat()
        res[c] = val
        res[s] = val
    if "emergencyAlert" in res:
        res["emergencyAlert"] = bool(res["emergencyAlert"])
        res["emergency_alert"] = bool(res["emergency_alert"])
    if isinstance(res.get("flaggedIssues"), str):
        try:
            parsed = json.loads(res["flaggedIssues"])
            res["flaggedIssues"] = parsed
            res["flagged_issues"] = parsed
        except Exception:
            pass
    elif isinstance(res.get("flagged_issues"), str):
        try:
            parsed = json.loads(res["flagged_issues"])
            res["flaggedIssues"] = parsed
            res["flagged_issues"] = parsed
        except Exception:
            pass
    return res

def log_safety_shield(log_id: str, user_id: str, risk_level: str, emergency_alert: bool = False, flagged_issues: list = None, advice: str = None):
    now = datetime.utcnow()
    issues_json = json.dumps(flagged_issues or [], ensure_ascii=False)

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """INSERT INTO safetyShieldLogs (id, userId, riskLevel, emergencyAlert, flaggedIssues, advice, createdAt)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (log_id, user_id, risk_level, 1 if emergency_alert else 0, issues_json, advice, now)
            )
        conn.close()
        return normalize_safety_log({
            "id": log_id,
            "userId": user_id,
            "riskLevel": risk_level,
            "emergencyAlert": emergency_alert,
            "flaggedIssues": flagged_issues or [],
            "advice": advice,
            "createdAt": now.isoformat()
        })
    else:
        store = get_local_store()
        new_log = {
            "id": log_id,
            "user_id": user_id,
            "risk_level": risk_level,
            "emergency_alert": emergency_alert,
            "flagged_issues": issues_json,
            "advice": advice,
            "created_at": now.isoformat()
        }
        if "safetyShieldLogs" not in store and "safety_shield_logs" in store:
            store["safety_shield_logs"].insert(0, new_log)
        else:
            store.setdefault("safetyShieldLogs", []).insert(0, new_log)
        save_local_store(store)
        return normalize_safety_log(new_log)

def count_safety_logs() -> int:
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM safetyShieldLogs")
            row = cur.fetchone()
        conn.close()
        return row["total"] if row else 0
    else:
        store = get_local_store()
        logs = store.get("safetyShieldLogs") or store.get("safety_shield_logs", [])
        return len(logs)

def get_recent_safety_logs(limit: int = 10):
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT s.*, u.anonymousName, u.anonymousName as anonymous_name 
                   FROM safetyShieldLogs s
                   LEFT JOIN users u ON s.userId = u.id
                   ORDER BY s.createdAt DESC LIMIT %s""",
                (limit,)
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_safety_log(r) for r in rows]
    else:
        store = get_local_store()
        logs = store.get("safetyShieldLogs") or store.get("safety_shield_logs", [])
        top_logs = logs[:limit]
        result = []
        for log in top_logs:
            uid = log.get("userId") or log.get("user_id")
            user = next((u for u in store["users"] if u.get("id") == uid), None)
            item = dict(log)
            item["anonymous_name"] = (user.get("anonymousName") or user.get("anonymous_name")) if user else "Người dùng ẩn danh"
            item["anonymousName"] = item["anonymous_name"]
            result.append(normalize_safety_log(item))
        return result
