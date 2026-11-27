import uuid
from datetime import datetime, timedelta, date
from server.config.db import get_db_mode, get_local_store, save_local_store, get_mysql_conn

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

CHALLENGE_TASKS = [
    {
        "day": 1,
        "title": "Thanh Lọc Cơ Thể & Giãn Cơ Thư Giãn",
        "theme": "Sức khỏe thể chất",
        "desc": "Khởi động ngày đầu tiên với những thói quen căn bản giúp cơ thể giải phóng mệt mỏi.",
        "icon": "droplet",
        "subTasks": [
            {
                "id": "d1_t1",
                "title": "Uống đủ 2L nước lọc ấm",
                "desc": "Bổ sung đủ nước lọc ấm chia đều các khung giờ (đặc biệt 1 ly ngay khi thức dậy)."
            },
            {
                "id": "d1_t2",
                "title": "Giãn cơ cổ vai gáy 5-10 phút",
                "desc": "Thực hiện xoay cổ, ép bả vai và kéo giãn lưng sau mỗi phiên ngồi code đồ án."
            },
            {
                "id": "d1_t3",
                "title": "Hít thở sâu ngắm không gian xanh",
                "desc": "Đứng dậy ra ban công hoặc cửa sổ, hít thở sâu 3 phút và quan sát cây xanh thư giãn."
            }
        ]
    },
    {
        "day": 2,
        "title": "Chữa Lành Đôi Mắt & Cai Nghiện Màn Hình",
        "theme": "Thư giãn thị giác",
        "desc": "Bảo vệ đôi mắt và giảm căng thẳng hệ thần kinh sau nhiều giờ liên tục nhìn màn hình.",
        "icon": "eye",
        "subTasks": [
            {
                "id": "d2_t1",
                "title": "Thực hành quy tắc mắt 20-20-20",
                "desc": "Cứ sau 20 phút nhìn màn hình, nhìn xa 20 feet (6m) trong 20 giây để điều tiết mắt."
            },
            {
                "id": "d2_t2",
                "title": "Đi dạo 15-20 phút không điện thoại",
                "desc": "Đi bộ ngoài trời hít thở không khí tự nhiên, hoàn toàn không cầm hoặc xem điện thoại."
            },
            {
                "id": "d2_t3",
                "title": "Chườm ấm và massage vùng mắt",
                "desc": "Xoa ấm hai lòng bàn tay rồi úp nhẹ lên mắt 1-2 phút trước khi đi ngủ giúp giảm mỏi."
            }
        ]
    },
    {
        "day": 3,
        "title": "Nuôi Dưỡng Tâm Hồn Qua Âm Thanh",
        "theme": "Thanh âm chữa lành",
        "desc": "Dùng âm thanh êm dịu để hạ nhịp tim, xoa dịu những áp lực và lo lắng bề bộn.",
        "icon": "music",
        "subTasks": [
            {
                "id": "d3_t1",
                "title": "Nghe lại một bài hát tuổi thơ",
                "desc": "Bật lại 1 bài hát gắn với kỷ niệm đẹp hoặc danh sách nhạc bình yên mà bạn yêu thích."
            },
            {
                "id": "d3_t2",
                "title": "10 phút lắng nghe tiếng mưa rơi",
                "desc": "Mở trang 'Thanh Âm Thư Giãn' trên Heli, chọn tiếng mưa hoặc sóng biển để thả lỏng."
            },
            {
                "id": "d3_t3",
                "title": "Tận hưởng 5 phút tĩnh lặng tuyệt đối",
                "desc": "Ngồi yên tĩnh nhắm mắt 5 phút, không bật tai nghe, không lướt tin tức hay mạng xã hội."
            }
        ]
    },
    {
        "day": 4,
        "title": "3 Hạt Mầm Biết Ơn & Tự Khích Lệ",
        "theme": "Tâm lý tích cực",
        "desc": "Chuyển hướng suy nghĩ từ khó khăn sang những điều tử tế nhỏ bé luôn hiện hữu quanh ta.",
        "icon": "heart",
        "subTasks": [
            {
                "id": "d4_t1",
                "title": "Viết ra 3 điều biết ơn hôm nay",
                "desc": "Ghi chú 3 điều ấm áp khiến bạn mỉm cười (thời tiết dễ chịu, bữa ăn ngon, ai đó giúp đỡ...)."
            },
            {
                "id": "d4_t2",
                "title": "Gửi một lời cảm ơn chân thành",
                "desc": "Nhắn tin hỏi thăm hoặc cảm ơn một người thân, bạn bè đã đồng hành cùng bạn gần đây."
            },
            {
                "id": "d4_t3",
                "title": "Tự động viên và khen ngợi bản thân",
                "desc": "Nói một lời khen ngợi chính mình vì đã kiên trì cố gắng từng ngày và không bỏ cuộc."
            }
        ]
    },
    {
        "day": 5,
        "title": "Tối Ưu Giấc Ngủ & Tái Tạo Năng Lượng",
        "theme": "Giấc ngủ chất lượng",
        "desc": "Giấc ngủ trọn vẹn là chìa khóa phục hồi tốt nhất cho não bộ và tinh thần của bạn.",
        "icon": "moon",
        "subTasks": [
            {
                "id": "d5_t1",
                "title": "Tắt màn hình thiết bị trước 22h30",
                "desc": "Dừng lướt điện thoại và tắt laptop 30 phút trước khi ngủ để cơ thể tự tiết melatonin."
            },
            {
                "id": "d5_t2",
                "title": "Dọn dẹp không gian ngủ thoáng mát",
                "desc": "Sắp xếp giường gối gọn gàng, giữ phòng ngủ thông thoáng và chỉnh ánh sáng ấm dịu."
            },
            {
                "id": "d5_t3",
                "title": "Chìm vào giấc ngủ sâu trước 23h00",
                "desc": "Thực hành bài tập hít thở 4-7-8 trên giường để thả lỏng toàn thân và dễ ngủ hơn."
            }
        ]
    },
    {
        "day": 6,
        "title": "Dọn Dẹp Không Gian & Sắp Xếp Tâm Trí",
        "theme": "Lối sống ngăn nắp",
        "desc": "Một góc làm việc ngăn nắp giải phóng tâm trí khỏi sự hỗn loạn và tăng cường tập trung.",
        "icon": "coffee",
        "subTasks": [
            {
                "id": "d6_t1",
                "title": "Dọn sạch bàn học & góc làm việc",
                "desc": "Lau sạch bụi bàn phím, xếp gọn tài liệu học tập, dây cáp và bỏ các rác giấy không dùng."
            },
            {
                "id": "d6_t2",
                "title": "Thưởng thức tách trà ấm tĩnh lặng",
                "desc": "Nhâm nhi 1 tách trà thảo mộc hoặc cà phê trong 10 phút yên tĩnh, không vội vàng."
            },
            {
                "id": "d6_t3",
                "title": "Viết ra các mối lo rồi gạch bỏ",
                "desc": "Ghi ra giấy những deadline hay nỗi lo đang đè nặng trong đầu, đánh dấu những việc đã kiểm soát."
            }
        ]
    },
    {
        "day": 7,
        "title": "Tự Hào Về Hành Trình & Kết Nối Yêu Thương",
        "theme": "Hoàn thành 7 ngày",
        "desc": "Chúc mừng bạn đã hoàn thành trọn vẹn 7 ngày tự yêu thương và chăm sóc bản thân!",
        "icon": "sparkles",
        "subTasks": [
            {
                "id": "d7_t1",
                "title": "Viết bức thư ngắn tri ân chính mình",
                "desc": "Cảm ơn bản thân vì đã kiên nhẫn vượt qua mọi khó khăn và nuôi dưỡng sự bình an nội tâm."
            },
            {
                "id": "d7_t2",
                "title": "Tự thưởng một món quà tinh thần",
                "desc": "Thưởng thức món ăn yêu thích, xem một bộ phim hay hoặc làm điều bạn đam mê bấy lâu."
            },
            {
                "id": "d7_t3",
                "title": "Đăng một lời chúc tích cực lên Heli",
                "desc": "Chia sẻ một thông điệp ấm áp hoặc tâm sự ẩn danh lên Bảng tin Heli để lan tỏa sự yêu thương."
            }
        ]
    }
]

def normalize_mood_log(row):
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
    """Lấy bản ghi check-in cảm xúc của ngày hôm nay (nếu có)"""
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT * FROM moodLogs 
                   WHERE userId = %s AND DATE(createdAt) = CURDATE()
                   ORDER BY createdAt DESC LIMIT 1""",
                (user_id,)
            )
            row = cur.fetchone()
        conn.close()
        return normalize_mood_log(row) if row else None
    else:
        store = get_local_store()
        key = "moodLogs" if "moodLogs" in store else "mood_logs"
        today_str = date.today().isoformat()
        logs = store.get(key, [])
        for l in logs:
            if (l.get("userId") or l.get("user_id")) == user_id:
                c_date = (l.get("createdAt") or l.get("created_at") or "")[:10]
                if c_date == today_str:
                    return normalize_mood_log(l)
        return None

def save_or_update_mood_log(user_id: str, mood: str, intensity: int = 3, note: str = ""):
    """Lưu cảm xúc hôm nay (chỉ 1 lần 1 ngày) hoặc cập nhật lại nếu đã check-in trong ngày"""
    safe_mood = mood if mood in MOOD_PALETTE else "Bình thường"
    safe_intensity = max(1, min(5, int(intensity or 3)))
    safe_note = (note or "").strip()
    existing = get_today_mood_log(user_id)

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            if existing:
                cur.execute(
                    """UPDATE moodLogs 
                       SET mood = %s, intensity = %s, note = %s, createdAt = NOW()
                       WHERE id = %s""",
                    (safe_mood, safe_intensity, safe_note, existing["id"])
                )
                cur.execute("SELECT * FROM moodLogs WHERE id = %s", (existing["id"],))
                updated_row = cur.fetchone()
                conn.close()
                return normalize_mood_log(updated_row), True
            else:
                log_id = f"mood_{uuid.uuid4().hex[:12]}"
                cur.execute(
                    """INSERT INTO moodLogs (id, userId, mood, intensity, note, createdAt)
                       VALUES (%s, %s, %s, %s, %s, NOW())""",
                    (log_id, user_id, safe_mood, safe_intensity, safe_note)
                )
                cur.execute("SELECT * FROM moodLogs WHERE id = %s", (log_id,))
                new_row = cur.fetchone()
                conn.close()
                return normalize_mood_log(new_row), False
    else:
        store = get_local_store()
        key = "moodLogs" if "moodLogs" in store else "mood_logs"
        store.setdefault(key, [])
        now_iso = datetime.now().isoformat()

        if existing:
            for l in store[key]:
                if l.get("id") == existing["id"]:
                    l["mood"] = safe_mood
                    l["intensity"] = safe_intensity
                    l["note"] = safe_note
                    l["createdAt"] = now_iso
                    l["created_at"] = now_iso
                    save_local_store(store)
                    return normalize_mood_log(l), True

        log_id = f"mood_{uuid.uuid4().hex[:12]}"
        new_log = {
            "id": log_id,
            "userId": user_id,
            "user_id": user_id,
            "mood": safe_mood,
            "intensity": safe_intensity,
            "note": safe_note,
            "createdAt": now_iso,
            "created_at": now_iso
        }
        store[key].insert(0, new_log)
        save_local_store(store)
        return normalize_mood_log(new_log), False

def create_mood_log(log_id: str, user_id: str, mood: str, intensity: int = 3, note: str = ""):
    log, _ = save_or_update_mood_log(user_id, mood, intensity, note)
    return log

def get_user_mood_history(user_id: str, days: int = 14) -> list:
    """Lấy lịch sử cảm xúc theo ngày (Mỗi ngày chỉ hiển thị tối đa 1 bản ghi mới nhất)"""
    if get_db_mode() == 'mysql':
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
                (user_id, days, user_id)
            )
            rows = cur.fetchall()
        conn.close()
        return [normalize_mood_log(r) for r in rows]
    else:
        store = get_local_store()
        key = "moodLogs" if "moodLogs" in store else "mood_logs"
        logs = store.get(key, [])
        matched = [l for l in logs if (l.get("userId") or l.get("user_id")) == user_id]
        
        # Deduplicate per day (giữ bản ghi mới nhất của ngày đó)
        by_date = {}
        for l in matched:
            d_str = (l.get("createdAt") or l.get("created_at") or "")[:10]
            if d_str:
                by_date[d_str] = l

        sorted_dates = sorted(by_date.keys())
        return [normalize_mood_log(by_date[d]) for d in sorted_dates[-days:]]

def get_user_mood_stats(user_id: str) -> dict:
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
            "hasCheckedInToday": bool(today_log)
        }

    counts = {}
    total_score = 0
    for h in history:
        m = h["mood"]
        counts[m] = counts.get(m, 0) + 1
        total_score += h["score"]

    dominant_mood = max(counts.items(), key=lambda x: x[1])[0]
    avg_score = round(total_score / total_logs, 1)

    # Lời khuyên cá nhân hóa từ AI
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
                "note": h["note"]
            }
            for h in history[-7:]
        ],
        "todayLog": today_log,
        "hasCheckedInToday": bool(today_log)
    }


async def generate_ai_mood_advice(stats: dict) -> dict:
    """Dùng Google Gemini AI trực tiếp để phân tích chuỗi cảm xúc 7 ngày gần nhất và trả về lời khuyên cá nhân hóa."""
    if not stats or stats.get("totalLogs", 0) == 0:
        return stats

    from server.services.geminiClient import is_ai_configured, generate_ai_content
    if not is_ai_configured:
        stats["aiPowered"] = False
        return stats

    recent = stats.get("recentDays", [])
    recent_summary = "\n".join(
        f"- {d.get('date')}: {d.get('mood')} ({d.get('score')}/5) - Ghi chú: {d.get('note') or 'Không có'}"
        for d in recent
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

VI_WEEKDAYS = {
    0: "Thứ Hai",
    1: "Thứ Ba",
    2: "Thứ Tư",
    3: "Thứ Năm",
    4: "Thứ Sáu",
    5: "Thứ Bảy",
    6: "Chủ Nhật"
}

def get_user_challenge_start_date(user_id: str) -> date:
    today = datetime.now().date()
    # Mặc định lấy ngày Thứ Hai của tuần hiện tại (chu kỳ thử thách 7 ngày trong tuần)
    start_of_week = today - timedelta(days=today.weekday())

    earliest_date = None
    if get_db_mode() == 'mysql':
        try:
            conn = get_mysql_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT MIN(completedDate) as min_date FROM challengeLogs WHERE userId = %s", (user_id,))
                row = cur.fetchone()
                if row and row.get("min_date"):
                    earliest_date = datetime.strptime(str(row["min_date"])[:10], "%Y-%m-%d").date()
            conn.close()
        except Exception:
            pass
    else:
        try:
            store = get_local_store()
            key = "challengeLogs" if "challengeLogs" in store else "challenge_logs"
            user_logs = [l for l in store.get(key, []) if (l.get("userId") or l.get("user_id")) == user_id]
            if user_logs:
                dates = [l.get("completedDate") for l in user_logs if l.get("completedDate")]
                if dates:
                    earliest_date = min(datetime.strptime(d[:10], "%Y-%m-%d").date() for d in dates)
        except Exception:
            pass

    if earliest_date and 0 <= (today - earliest_date).days < 7:
        return earliest_date
    return start_of_week

def get_user_challenges(user_id: str) -> dict:
    logs_by_day = {}

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT dayIndex, subTasks, completedDate, createdAt FROM challengeLogs WHERE userId = %s", (user_id,))
            rows = cur.fetchall()
            for r in rows:
                logs_by_day[r["dayIndex"]] = r
        conn.close()
    else:
        store = get_local_store()
        key = "challengeLogs" if "challengeLogs" in store else "challenge_logs"
        logs = store.get(key, [])
        for l in logs:
            if (l.get("userId") or l.get("user_id")) == user_id:
                logs_by_day[l.get("dayIndex")] = l

    today = datetime.now().date()
    start_date = get_user_challenge_start_date(user_id)

    tasks = []
    completed_days_count = 0
    total_completed_subtasks = 0

    for idx, t in enumerate(CHALLENGE_TASKS):
        day_num = t["day"]
        day_log = logs_by_day.get(day_num)

        # Tính toán mốc ngày thực tế cho từng ngày trong 7 ngày
        target_date = start_date + timedelta(days=idx)
        target_date_str = target_date.strftime("%Y-%m-%d")
        weekday_name = VI_WEEKDAYS.get(target_date.weekday(), "Thứ Hai")
        target_date_formatted = f"{weekday_name}, {target_date.strftime('%d/%m/%Y')}"
        target_date_short = target_date.strftime("%d/%m")

        is_today = (target_date == today)
        is_past = (target_date < today)
        is_future = (target_date > today)

        all_sub_ids = [st["id"] for st in t.get("subTasks", [])]
        completed_sub_ids = set()

        if day_log:
            raw_subs = day_log.get("subTasks")
            if raw_subs is None or raw_subs == "" or raw_subs == "all":
                completed_sub_ids = set(all_sub_ids)
            elif isinstance(raw_subs, list):
                completed_sub_ids = set(raw_subs)
            elif isinstance(raw_subs, str):
                completed_sub_ids = {s.strip() for s in raw_subs.split(",") if s.strip()}

        sub_tasks_with_status = []
        for st in t.get("subTasks", []):
            st_done = st["id"] in completed_sub_ids
            sub_tasks_with_status.append({
                **st,
                "isCompleted": st_done
            })

        is_day_done = (len(all_sub_ids) > 0 and len(completed_sub_ids) == len(all_sub_ids)) or (day_log is not None and len(all_sub_ids) == 0)

        if is_day_done:
            completed_days_count += 1
        total_completed_subtasks += len(completed_sub_ids)

        # Quy tắc mở khóa tuần tự (Progression):
        # Ngày 1 luôn mở khóa tuần tự.
        # Ngày N (N > 1) mở khóa tuần tự khi Ngày N-1 đã hoàn thành 100%!
        if idx == 0:
            prev_day_done = True
        else:
            prev_day_done = tasks[idx - 1]["isCompleted"]

        # isUnlocked: Đã thỏa mãn điều kiện tuần tự
        is_unlocked = prev_day_done

        # isTimeLocked: Khóa theo thời gian thực tế nếu ngày đó ở tương lai và chưa hoàn thành
        is_time_locked = is_future and not is_day_done

        # isLocked: Bị khóa nếu ngày trước chưa xong HOẶC chưa đến ngày thực tế
        is_locked = (not prev_day_done) or is_time_locked

        # Lock reason
        if not prev_day_done:
            lock_reason = f"Cần hoàn thành tất cả mục tiêu của Ngày {day_num - 1} để mở khóa"
        elif is_time_locked:
            if target_date == today + timedelta(days=1):
                lock_reason = f"Mở khóa vào ngày mai ({target_date_formatted})"
            else:
                days_diff = (target_date - today).days
                lock_reason = f"Mở khóa sau {days_diff} ngày ({target_date_formatted})"
        else:
            lock_reason = ""

        # Time badge text
        if is_day_done:
            time_status = "COMPLETED"
            time_badge = "✅ Đã hoàn thành 100%"
        elif is_today:
            time_status = "TODAY"
            time_badge = "🟢 Hôm nay (Đang diễn ra)"
        elif is_future:
            if target_date == today + timedelta(days=1):
                time_status = "TOMORROW"
                time_badge = f"⏳ Ngày mai ({target_date_short})"
            else:
                time_status = "FUTURE"
                time_badge = f"🔒 {target_date_short}"
        else:
            time_status = "MISSED"
            time_badge = "⚠️ Đã qua ngày"

        # Lấy thông tin thời gian hoàn thành (nếu có)
        completed_at_text = ""
        if day_log and day_log.get("createdAt"):
            ca = day_log["createdAt"]
            if hasattr(ca, "strftime"):
                completed_at_text = ca.strftime("%H:%M, %d/%m/%Y")
            elif isinstance(ca, str):
                completed_at_text = ca[:16].replace("T", " ")

        tasks.append({
            **t,
            "subTasks": sub_tasks_with_status,
            "isCompleted": is_day_done,
            "isLocked": is_locked,
            "isUnlocked": is_unlocked,
            "isTimeLocked": is_time_locked,
            "isToday": is_today,
            "isPast": is_past,
            "isFuture": is_future,
            "targetDate": target_date_str,
            "targetDateFormatted": target_date_formatted,
            "targetDateShort": target_date_short,
            "weekdayName": weekday_name,
            "timeStatus": time_status,
            "timeBadge": time_badge,
            "lockReason": lock_reason,
            "completedAtText": completed_at_text,
            "completedSubTasksCount": len(completed_sub_ids),
            "totalSubTasksCount": len(all_sub_ids)
        })

    progress_percent = int(completed_days_count / 7 * 100)

    # Huy hiệu đạt được
    if completed_days_count >= 7:
        badge = {"name": "Chiến Binh Chữa Lành", "emoji": "🏆", "level": "Kim Cương"}
    elif completed_days_count >= 5:
        badge = {"name": "Hoa Nở Tươi Sáng", "emoji": "🌸", "level": "Vàng"}
    elif completed_days_count >= 3:
        badge = {"name": "Chồi Xanh Vững Vàng", "emoji": "🌿", "level": "Bạc"}
    elif completed_days_count >= 1:
        badge = {"name": "Mầm Non Kiên Trì", "emoji": "🌱", "level": "Đồng"}
    else:
        badge = {"name": "Người Bắt Đầu", "emoji": "✨", "level": "Khởi động"}

    current_day_index = (today - start_date).days + 1
    safe_current_day_index = max(1, min(7, current_day_index))

    return {
        "tasks": tasks,
        "completedCount": completed_days_count,
        "totalTasks": 7,
        "completedSubTasks": total_completed_subtasks,
        "totalSubTasks": 21,
        "progressPercent": progress_percent,
        "badge": badge,
        "startDate": start_date.strftime("%Y-%m-%d"),
        "startDateFormatted": f"{VI_WEEKDAYS.get(start_date.weekday(), '')}, {start_date.strftime('%d/%m/%Y')}",
        "currentDate": today.strftime("%Y-%m-%d"),
        "currentDateFormatted": f"{VI_WEEKDAYS.get(today.weekday(), '')}, {today.strftime('%d/%m/%Y')}",
        "currentDayIndex": safe_current_day_index,
        "periodLabel": f"{start_date.strftime('%d/%m')} - {(start_date + timedelta(days=6)).strftime('%d/%m/%Y')}"
    }

def toggle_challenge_task(user_id: str, day_index: int, sub_task_id: str = None, allow_future: bool = False):
    safe_day = max(1, min(7, int(day_index)))
    today = datetime.now().date()
    today_str = today.strftime("%Y-%m-%d")

    start_date = get_user_challenge_start_date(user_id)
    target_date = start_date + timedelta(days=safe_day - 1)
    target_weekday = VI_WEEKDAYS.get(target_date.weekday(), "Thứ Hai")
    target_date_formatted = f"{target_weekday}, {target_date.strftime('%d/%m/%Y')}"

    # 1. Kiểm tra mở khóa tuần tự (Sequential Lock Check)
    if safe_day > 1:
        prev_challenges = get_user_challenges(user_id)
        prev_day = next((t for t in prev_challenges["tasks"] if t["day"] == safe_day - 1), None)
        if not prev_day or not prev_day.get("isCompleted"):
            raise ValueError(f"Ngày {safe_day} đang bị khóa. Bạn cần hoàn thành tất cả mục tiêu của Ngày {safe_day - 1} trước!")

    # 2. Kiểm tra đồng bộ thời gian thực tế (Real-Time Date Lock)
    # Không thể tích hoàn thành trước tương lai!
    if target_date > today and not allow_future:
        raise ValueError(
            f"Ngày {safe_day} chưa đến ngày thực tế ({target_date_formatted}). "
            f"Thử thách 7 ngày đồng bộ với thời gian thực tế để bạn rèn luyện từng ngày, "
            f"hãy quay lại vào {target_date.strftime('%d/%m')} nhé!"
        )

    # 3. Lấy cấu hình các mục tiêu con cho ngày an toàn
    day_config = next((t for t in CHALLENGE_TASKS if t["day"] == safe_day), None)
    all_sub_ids = [st["id"] for st in day_config.get("subTasks", [])] if day_config else []

    # 4. Đọc dữ liệu đã hoàn thành hiện tại
    current_subs = set()
    existing_row = None

    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id, subTasks FROM challengeLogs WHERE userId = %s AND dayIndex = %s", (user_id, safe_day))
            existing_row = cur.fetchone()
        conn.close()
    else:
        store = get_local_store()
        key = "challengeLogs" if "challengeLogs" in store else "challenge_logs"
        existing_row = next((l for l in store.get(key, []) if (l.get("userId") or l.get("user_id")) == user_id and l.get("dayIndex") == safe_day), None)

    if existing_row:
        raw = existing_row.get("subTasks")
        if raw is None or raw == "" or raw == "all":
            current_subs = set(all_sub_ids)
        elif isinstance(raw, list):
            current_subs = set(raw)
        elif isinstance(raw, str):
            current_subs = {s.strip() for s in raw.split(",") if s.strip()}

    # 5. Xử lý Toggle
    if sub_task_id:
        if sub_task_id not in all_sub_ids:
            raise ValueError(f"Mục tiêu '{sub_task_id}' không tồn tại trong Ngày {safe_day}.")
        if sub_task_id in current_subs:
            current_subs.remove(sub_task_id)
        else:
            current_subs.add(sub_task_id)
    else:
        # Bấm hoàn thành cả ngày
        if len(current_subs) == len(all_sub_ids):
            current_subs = set()
        else:
            current_subs = set(all_sub_ids)

    is_day_completed = len(all_sub_ids) > 0 and len(current_subs) == len(all_sub_ids)
    sub_str = ",".join(sorted(current_subs))

    # 6. Lưu vào CSDL MySQL hoặc Local Store với NOW() và local date
    if get_db_mode() == 'mysql':
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            if len(current_subs) == 0:
                cur.execute("DELETE FROM challengeLogs WHERE userId = %s AND dayIndex = %s", (user_id, safe_day))
            else:
                if existing_row:
                    cur.execute(
                        "UPDATE challengeLogs SET subTasks = %s, completedDate = %s, createdAt = NOW() WHERE userId = %s AND dayIndex = %s",
                        (sub_str, today_str, user_id, safe_day)
                    )
                else:
                    cur.execute(
                        "INSERT INTO challengeLogs (id, userId, dayIndex, completedDate, subTasks, createdAt) VALUES (%s, %s, %s, %s, %s, NOW())",
                        (str(uuid.uuid4()), user_id, safe_day, today_str, sub_str)
                    )

            if not is_day_completed:
                cur.execute("DELETE FROM challengeLogs WHERE userId = %s AND dayIndex > %s", (user_id, safe_day))
        conn.close()
    else:
        store = get_local_store()
        key = "challengeLogs" if "challengeLogs" in store else "challenge_logs"
        store.setdefault(key, [])
        store[key] = [l for l in store[key] if not ((l.get("userId") or l.get("user_id")) == user_id and l.get("dayIndex") == safe_day)]

        now_local_iso = datetime.now().isoformat()
        if len(current_subs) > 0:
            store[key].append({
                "id": str(uuid.uuid4()),
                "userId": user_id,
                "user_id": user_id,
                "dayIndex": safe_day,
                "completedDate": today_str,
                "subTasks": list(current_subs),
                "createdAt": now_local_iso
            })

        if not is_day_completed:
            store[key] = [l for l in store[key] if not ((l.get("userId") or l.get("user_id")) == user_id and l.get("dayIndex") > safe_day)]

        save_local_store(store)

    return {
        "dayIndex": safe_day,
        "subTaskId": sub_task_id,
        "isCompleted": is_day_completed,
        "completedSubTasks": list(current_subs),
        "targetDate": target_date.strftime("%Y-%m-%d"),
        "targetDateFormatted": target_date_formatted
    }