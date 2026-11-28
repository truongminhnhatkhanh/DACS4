import uuid
from datetime import datetime, date
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn
from server.services.geminiClient import is_ai_configured, generate_ai_content

MOOD_PALETTE = {
    "Vui vẻ": {"color": "#10b981", "emoji": "😊", "score": 5},
    "Bình yên": {"color": "#06b6d4", "emoji": "🌿", "score": 4},
    "Biết ơn": {"color": "#8b5cf6", "emoji": "🙏", "score": 5},
    "Hy vọng": {"color": "#f59e0b", "emoji": "✨", "score": 4},
    "Bình thường": {"color": "#64748b", "emoji": "😐", "score": 3},
    "Áp lực": {"color": "#f97316", "emoji": "🤯", "score": 2},
    "Cô đơn": {"color": "#6366f1", "emoji": "🌧️", "score": 2},
    "Buồn bã": {"color": "#3b82f6", "emoji": "😢", "score": 1},
    "Tuyệt vọng": {"color": "#ef4444", "emoji": "💔", "score": 1},
}


def _get_mood_key(store: dict) -> str:
    return "moodLogs" if "moodLogs" in store else "mood_logs"


def normalize_mood_log(row):
    """Normalize mood log record to include both camelCase and snake_case fields."""
    if not row:
        return None
    res = dict(row)
    created = res.get("createdAt") or res.get("created_at")
    uid = res.get("userId") or res.get("user_id")
    mood = res.get("mood") or "Bình thường"
    meta = MOOD_PALETTE.get(mood, MOOD_PALETTE["Bình thường"])

    res["id"] = res.get("id")
    res["userId"] = uid
    res["user_id"] = uid
    res["mood"] = mood
    res["intensity"] = int(res.get("intensity") or 3)
    res["note"] = res.get("note") or ""
    res["emoji"] = meta["emoji"]
    res["color"] = meta["color"]
    res["score"] = meta["score"]
    res["createdAt"] = created.isoformat() if hasattr(created, "isoformat") else str(created or "")
    res["created_at"] = res["createdAt"]
    return res


def get_today_mood_log(user_id: str):
    """Lấy bản ghi check-in cảm xúc của ngày hôm nay (nếu có)."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT * FROM moodLogs
                   WHERE userId = %s AND DATE(createdAt) = CURDATE()
                   ORDER BY createdAt DESC LIMIT 1""",
                (user_id,),
            )
            row = cur.fetchone()
        conn.close()
        return normalize_mood_log(row) if row else None

    store = get_local_store()
    today_str = date.today().isoformat()
    for log in store.get(_get_mood_key(store), []):
        if (log.get("userId") or log.get("user_id")) == user_id:
            c_date = (log.get("createdAt") or log.get("created_at") or "")[:10]
            if c_date == today_str:
                return normalize_mood_log(log)
    return None


def save_or_update_mood_log(user_id: str, mood: str, intensity: int = 3, note: str = ""):
    """Lưu cảm xúc hôm nay (chỉ 1 lần 1 ngày) hoặc cập nhật lại nếu đã check-in trong ngày."""
    safe_mood = mood if mood in MOOD_PALETTE else "Bình thường"
    safe_intensity = max(1, min(5, int(intensity or 3)))
    safe_note = (note or "").strip()
    existing = get_today_mood_log(user_id)

    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            if existing:
                cur.execute(
                    """UPDATE moodLogs
                       SET mood = %s, intensity = %s, note = %s, createdAt = NOW()
                       WHERE id = %s""",
                    (safe_mood, safe_intensity, safe_note, existing["id"]),
                )
                cur.execute("SELECT * FROM moodLogs WHERE id = %s", (existing["id"],))
                updated_row = cur.fetchone()
                conn.close()
                return normalize_mood_log(updated_row), True

            log_id = f"mood_{uuid.uuid4().hex[:12]}"
            cur.execute(
                """INSERT INTO moodLogs (id, userId, mood, intensity, note, createdAt)
                   VALUES (%s, %s, %s, %s, %s, NOW())""",
                (log_id, user_id, safe_mood, safe_intensity, safe_note),
            )
            cur.execute("SELECT * FROM moodLogs WHERE id = %s", (log_id,))
            new_row = cur.fetchone()
            conn.close()
            return normalize_mood_log(new_row), False

    store = get_local_store()
    key = _get_mood_key(store)
    store.setdefault(key, [])
    now_iso = datetime.now().isoformat()

    if existing:
        for log in store[key]:
            if log.get("id") == existing["id"]:
                log["mood"] = safe_mood
                log["intensity"] = safe_intensity
                log["note"] = safe_note
                log["createdAt"] = now_iso
                log["created_at"] = now_iso
                save_local_store(store)
                return normalize_mood_log(log), True

    log_id = f"mood_{uuid.uuid4().hex[:12]}"
    new_log = {
        "id": log_id,
        "userId": user_id,
        "user_id": user_id,
        "mood": safe_mood,
        "intensity": safe_intensity,
        "note": safe_note,
        "createdAt": now_iso,
        "created_at": now_iso,
    }
    store[key].insert(0, new_log)
    save_local_store(store)
    return normalize_mood_log(new_log), False


def create_mood_log(log_id: str, user_id: str, mood: str, intensity: int = 3, note: str = ""):
    log, _ = save_or_update_mood_log(user_id, mood, intensity, note)
    return log


def get_user_mood_history(user_id: str, days: int = 14) -> list:
    """Lấy lịch sử cảm xúc theo ngày (Mỗi ngày chỉ hiển thị tối đa 1 bản ghi mới nhất)."""
    if get_db_mode() == "mysql":
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT m.* FROM moodLogs m
                   INNER JOIN (
                       SELECT DATE(createdAt) as log_date, MAX(createdAt) as max_created
                       FROM moodLogs
                       WHERE userId = %s AND createdAt >= DATE_SUB(NOW(), INTERVAL %s DAY)
                       GROUP BY DATE(createdAt)
                   ) latest ON DATE(m.createdAt) = latest.log_date AND m.createdAt = latest.max_created
                   WHERE m.userId = %s
                   ORDER BY m.createdAt ASC""",
                (user_id, days, user_id),
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_mood_log(r) for r in rows]

    store = get_local_store()
    logs = store.get(_get_mood_key(store), [])
    matched = [l for l in logs if (l.get("userId") or l.get("user_id")) == user_id]

    by_date = {}
    for l in matched:
        d_str = (l.get("createdAt") or l.get("created_at") or "")[:10]
        if d_str:
            by_date[d_str] = l

    sorted_dates = sorted(by_date.keys())
    return [normalize_mood_log(by_date[d]) for d in sorted_dates[-days:]]


def get_user_mood_stats(user_id: str) -> dict:
    """Aggregate 30-day mood counts, average score, and fallback advice."""
    history = get_user_mood_history(user_id, days=30)
    total_logs = len(history)
    today_log = get_today_mood_log(user_id)

    if total_logs == 0:
        return {
            "totalLogs": 0,
            "dominantMood": "Chưa có dữ liệu",
            "dominantEmoji": "🌱",
            "averageScore": 0,
            "advice": "Hãy check-in tâm trạng hôm nay để bắt đầu theo dõi sức khỏe cảm xúc của bạn nhé!",
            "moodCounts": {},
            "recentDays": [],
            "todayLog": today_log,
            "hasCheckedInToday": bool(today_log),
        }

    counts = {}
    total_score = 0
    for h in history:
        m = h["mood"]
        counts[m] = counts.get(m, 0) + 1
        total_score += h["score"]

    dominant_mood = max(counts.items(), key=lambda x: x[1])[0]
    avg_score = round(total_score / total_logs, 1)

    if dominant_mood in ["Áp lực", "Tuyệt vọng", "Buồn bã"]:
        advice = "Gần đây bạn đang gánh vác nhiều áp lực và mệt mỏi. Đừng quên bấm sang 'Góc thư giãn' để tập thở 4-7-8 và nghe tiếng mưa đêm nhé. Bạn không đơn độc đâu!"
    elif dominant_mood in ["Cô đơn"]:
        advice = "Khi cảm thấy lẻ loi, hãy thử mở mục 'Chat 1-1' để tâm sự cùng Trợ lý AI Heli hoặc kết nối cùng một người bạn lắng nghe ẩn danh."
    elif dominant_mood in ["Bình yên", "Biết ơn", "Vui vẻ", "Hy vọng"]:
        advice = "Nguồn năng lượng tích cực của bạn thật tuyệt vời! Hãy duy trì thói quen này và tiếp tục lan tỏa sự ấm áp đến cộng đồng nhé 🌻"
    else:
        advice = "Một ngày bình thường êm ả cũng là một ngày đáng quý. Hãy cho phép bản thân nghỉ ngơi và nạp năng lượng."

    return {
        "totalLogs": total_logs,
        "dominantMood": dominant_mood,
        "dominantEmoji": MOOD_PALETTE.get(dominant_mood, {}).get("emoji", "🌱"),
        "averageScore": avg_score,
        "advice": advice,
        "moodCounts": counts,
        "recentDays": [
            {
                "date": h["createdAt"][:10],
                "mood": h["mood"],
                "emoji": h["emoji"],
                "score": h["score"],
                "note": h["note"],
            }
            for h in history[-7:]
        ],
        "todayLog": today_log,
        "hasCheckedInToday": bool(today_log),
    }


async def generate_ai_mood_advice(stats: dict) -> dict:
    """Dùng Google Gemini AI trực tiếp để phân tích chuỗi cảm xúc 7 ngày gần nhất và trả về lời khuyên cá nhân hóa."""
    if not stats or stats.get("totalLogs", 0) == 0:
        return stats

    if not is_ai_configured:
        stats["aiPowered"] = False
        return stats

    recent_summary = "\n".join(
        f"- {d.get('date')}: {d.get('mood')} ({d.get('score')}/5) - Ghi chú: {d.get('note') or 'Không có'}"
        for d in stats.get("recentDays", [])
    )

    prompt = f"""
Bạn là Trợ lý Tâm lý AI Heli trên nền tảng chăm sóc sức khỏe tinh thần ẩn danh.
Hãy phân tích nhật ký cảm xúc gần đây của người dùng và viết 1 lời khuyên ngắn gọn (2-3 câu văn tự nhiên, ấm áp, thấu cảm, xưng "mình" gọi "bạn", không dùng gạch đầu dòng):
- Tổng số ngày ghi nhận: {stats.get('totalLogs')}
- Tâm trạng chủ đạo: {stats.get('dominantMood')}
- Điểm năng lượng trung bình: {stats.get('averageScore')}/5
- Nhật ký 7 ngày gần nhất:
{recent_summary}

Lời khuyên cá nhân hóa từ Trợ lý AI Heli:
"""
    try:
        ai_text = await generate_ai_content(prompt)
        if ai_text and ai_text.strip():
            stats["advice"] = ai_text.strip()
            stats["aiPowered"] = True
            return stats
    except Exception as e:
        print(f"[Mood AI] Lỗi gọi Gemini AI cho mood stats: {e}")

    stats["aiPowered"] = False
    return stats
