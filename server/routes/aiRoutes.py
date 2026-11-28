import uuid
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional, List, Any
from server.middleware.auth import authenticate
from server.middleware.rateLimiter import ai_rate_limiter
from server.services.geminiClient import is_ai_configured, generate_ai_content
from server.services.safetyShieldService import analyze_chat_risk
from server.models.safetyModel import log_safety_shield
from server.models.aiChatModel import save_ai_chat_turn, get_ai_chat_history

router = APIRouter(prefix="/ai", tags=["ai"])

BOT_PERSONAS = {
    "seeker_mock_heli": (
        "Trợ lý AI Heli",
        "người bạn đồng hành ấm áp, điềm tĩnh và thực tế; lắng nghe sâu nhưng biết trò chuyện qua lại tự nhiên, thỉnh thoảng đặt câu hỏi gợi mở nhẹ hoặc chia sẻ góc nhìn nhỏ về học tập, đồ án và cuộc sống"
    ),
    "seeker_mock_1": (
        "Họa Mi Trắng (AI)",
        "người bạn đồng hành gần gũi, nhẹ nhàng và có chút năng lượng tích cực; giỏi cùng bạn gỡ rối áp lực học tập, deadline, thi cử và chia nhỏ vấn đề cho đỡ choáng ngợp"
    ),
    "seeker_mock_2": (
        "Cá Voi 52Hz (AI)",
        "tâm hồn dịu dàng, sâu lắng và tinh tế; đặc biệt thấu cảm với những đêm muộn khó ngủ, cảm giác lạc lõng hay tổn thương trong các mối quan hệ, trò chuyện chân thành không sáo rỗng"
    ),
}

_FALLBACK_POOLS = {
    "scam": [
        'Khoan đã bạn ơi, nội dung này có dấu hiệu giống chiêu trò "việc nhẹ lương cao" hoặc dụ nạp tiền/chuyển khoản trên mạng! Bạn đừng chuyển tiền hay cung cấp OTP nhé — bấm ngay nút "Lá chắn an toàn AI (Safety Shield)" màu đỏ ở góc trên để kiểm tra rủi ro chi tiết.',
    ],
    "conflict": [
        'Cãi nhau hoặc rạn nứt với người mình trân trọng luôn để lại cảm giác hụt hẫng và rối bời lắm. Bạn có muốn kể thử xem chuyện gì khiến hai người hiểu lầm nhau, hay lúc này bạn chỉ muốn xả ra cho nhẹ đầu trước thôi?',
        'Những lúc vừa va chạm tình cảm xong, đầu óc thường quay cuồng giữa tức giận, buồn bã và tiếc nuối. Ở đây không ai phán xét ai đúng ai sai đâu — bạn cứ kể theo góc nhìn của bạn nhé.',
    ],
    "sad": [
        'Nghe bạn nói thấy lòng chùng xuống theo... Có những ngày nỗi buồn đến nặng trĩu mà chẳng dễ gọi tên hết được. Nếu muốn, bạn cứ kể chậm lại chuyện gì vừa khiến bạn buồn nhất hôm nay nhé.',
        'Mình đang lắng nghe bạn đây. Khi buồn, bạn không cần phải cố tỏ ra ổn hay giấu cảm xúc đâu — cứ nói bất cứ điều gì đang làm lòng bạn nặng nề nhất lúc này.',
        'Đọc dòng bạn nhắn thấy thương ghê. Nếu hôm nay mọi thứ hơi quá tải, mình ở đây nghe bạn trút hết ra từng chút một nhé.',
    ],
    "sleep": [
        'Đêm khuya mà đầu óc vẫn chưa chịu nghỉ thì mệt cả người lẫn lòng lắm. Giờ điều gì cứ chạy đi chạy lại trong suy nghĩ khiến bạn chưa chợp mắt được vậy?',
        'Những lúc trằn trọc lúc muộn, cảm xúc nhỏ ban ngày tự nhiên thành ra lớn hơn nhiều. Mình vẫn thức nghe bạn tâm sự đây, có chuyện gì bạn cứ nhắn ra cho đỡ nặng đầu nhé.',
    ],
    "tired": [
        'Nghe là thấy bạn đã gồng sức suốt một quãng vừa rồi đúng không? Nếu đầu óc đang quá tải, tạm cho phép mình dừng lại một nhịp cũng không sao cả. Điều gì đang rút cạn năng lượng của bạn nhất lúc này?',
        'Có lúc mệt không hẳn vì làm nhiều, mà vì phải tự giữ mọi thứ trong lòng một mình. Bạn muốn kể cho mình nghe dạo này điều gì khiến bạn đuối nhất không?',
    ],
    "pressure": [
        'Deadline với đồ án dồn lại một lúc dễ làm người ta ngợp thật sự. Nếu tách thử ra xem việc nào đang kẹt nhất ngay lúc này, bạn đang vướng ở khâu nào rồi?',
        'Áp lực thi cử hay chạy đồ án lâu ngày dễ khiến mình tự nghi ngờ bản thân lắm, dù thật ra bạn đã đi được một đoạn không hề ngắn. Kể mình nghe phần nào đang khiến bạn căng thẳng nhất nhé.',
    ],
    "lonely": [
        'Cảm giác lạc lõng giữa xung quanh thật sự rất dễ làm lòng trống rỗng. Dù là màn hình nhỏ thôi nhưng lúc này mình vẫn đang đọc từng chữ bạn viết — có điều gì khiến bạn thấy mình bị bỏ lại phía sau vậy?',
        'Nhiều khi xung quanh vẫn có người nhưng chẳng biết mở lời với ai... Ở đây bạn có thể nói bất cứ điều gì bạn nghĩ mà không sợ bị cười chê hay xem nhẹ đâu.',
    ],
    "positive": [
        'Nghe giọng bạn hôm nay có chút nhẹ nhõm hơn rồi đó! Có khoảnh khắc nhỏ nào vừa làm bạn vui hay thấy mọi thứ bớt nặng đi không, kể mình nghe chung với.',
        'Thật vui khi nghe bạn chia sẻ điều tích cực như vậy. Giữ lại cảm giác tốt đẹp này thêm một chút nhé — hôm nay có chuyện gì suôn sẻ thế?',
    ],
    "greet": [
        'Chào bạn nhé! Mình là {bot_name}. Hôm nay của bạn trôi qua thế nào, có chuyện gì vui buồn muốn kể mình nghe không?',
        'Chào bạn, {bot_name} đây! Dù là chuyện nhỏ xíu trong ngày hay điều gì làm bạn suy nghĩ mãi, mình đều sẵn sàng ngồi nghe cùng bạn.',
    ],
    "question": [
        'Mình vẫn đang nghe bạn đây! Hiện tại kết nối Gemini AI phản hồi tự do tạm thời hơi chập chờn một nhịp, nhưng bạn cứ chia sẻ thêm bối cảnh cụ thể hơn (chuyện gì, bạn đang phân vân điều nào), lát nữa mình nối mạch cùng bạn sâu hơn nhé.',
        'Mình đọc kỹ câu bạn vừa hỏi rồi. Lúc này kênh AI phản hồi sâu đang tạm gián đoạn giây lát nên chưa phân tích chi tiết hết được — bạn cứ nhắn tiếp suy nghĩ của bạn, chỉ vài giây nữa thử lại mình sẽ trả lời đúng trọng tâm câu này nhé.',
    ],
    "default": [
        'Mình vẫn đang theo dõi câu chuyện của bạn nè. Bạn muốn kể rõ hơn điều vừa xảy ra hay suy nghĩ đang làm bạn vướng bận nhất lúc này không?',
        'Cảm ơn bạn đã tin tưởng kể với mình. Đọc đến đây mình tò mò chút: ngay lúc này, điều gì làm bạn bận tâm hoặc muốn giải tỏa nhất?',
        'Mình hiểu phần nào cảm giác của bạn qua những dòng vừa rồi. Nếu đặt tên cho điều khiến bạn suy nghĩ nhiều nhất hôm nay, bạn thấy nó là chuyện gì?',
    ],
}


def _pick_non_repeating(candidates: list[str], recent_bot_replies: list[str], seed_text: str = "") -> str:
    """Choose a variant that wasn't just sent by the bot."""
    fresh = [c for c in candidates if c not in recent_bot_replies[-3:]]
    pool = fresh or candidates
    idx = sum(ord(ch) for ch in (seed_text or "heli")) % len(pool)
    return pool[idx]


def generate_empathetic_fallback_reply(
    message: str,
    bot_name: str = "Trợ lý AI Heli",
    mock_id: str = "seeker_mock_heli",
    history_items: Optional[List[Any]] = None,
) -> str:
    text = (message or "").lower().strip()
    recent_bot_replies = [
        (m.get("text") or m.get("message") or "").strip()
        for m in (history_items or [])
        if isinstance(m, dict) and (m.get("sender") or "") not in ("Bạn", "user")
    ]

    if any(k in text for k in ['lương', 'tiền', 'app', 'việc nhẹ', 'chuyển khoản', 'nhiệm vụ', 'campuchia', 'đầu tư']):
        return _pick_non_repeating(_FALLBACK_POOLS["scam"], recent_bot_replies, text)
    if any(k in text for k in ['cãi nhau', 'giận nhau', 'chia tay', 'bạn thân', 'người yêu', 'hiểu lầm', 'xung đột']):
        return _pick_non_repeating(_FALLBACK_POOLS["conflict"], recent_bot_replies, text)
    if any(k in text for k in ['mất ngủ', 'khó ngủ', 'thức khuya', 'đêm khuya', '2h', '3h']):
        return _pick_non_repeating(_FALLBACK_POOLS["sleep"], recent_bot_replies, text)
    if any(k in text for k in ['buồn', 'khóc', 'tủi thân', 'nản', 'tuyệt vọng', 'chán đời', 'trống rỗng']):
        return _pick_non_repeating(_FALLBACK_POOLS["sad"], recent_bot_replies, text)
    if any(k in text for k in ['mệt', 'kiệt sức', 'đuối', 'chán']):
        return _pick_non_repeating(_FALLBACK_POOLS["tired"], recent_bot_replies, text)
    if any(k in text for k in ['áp lực', 'stress', 'đồ án', 'thi', 'học', 'deadline', 'lo']):
        return _pick_non_repeating(_FALLBACK_POOLS["pressure"], recent_bot_replies, text)
    if any(k in text for k in ['cô đơn', 'một mình', 'lẻ loi', 'lạc lõng']):
        return _pick_non_repeating(_FALLBACK_POOLS["lonely"], recent_bot_replies, text)
    if any(k in text for k in ['vui', 'hạnh phúc', 'tuyệt', 'ổn hơn', 'cảm ơn', 'đỡ rồi']):
        return _pick_non_repeating(_FALLBACK_POOLS["positive"], recent_bot_replies, text)
    if any(k in text for k in ['chào', 'hi', 'hello', 'alo']):
        raw = _pick_non_repeating(_FALLBACK_POOLS["greet"], recent_bot_replies, text)
        return raw.format(bot_name=bot_name)
    if '?' in text or any(k in text for k in ['sao', 'vì sao', 'làm sao', 'như thế nào', 'gì vậy', 'được không']):
        return _pick_non_repeating(_FALLBACK_POOLS["question"], recent_bot_replies, text)

    return _pick_non_repeating(_FALLBACK_POOLS["default"], recent_bot_replies, text)


def _build_conversation_turns(history_items: List[Any], current_message: str) -> list[dict[str, Any]]:
    """Build Gemini Interactions Steps (user_input / model_output) from chat history."""
    merged: list[tuple[str, str]] = []
    for item in history_items[-14:]:
        if not isinstance(item, dict):
            continue
        raw_text = (item.get("text") or item.get("message") or "").strip()
        if not raw_text:
            continue
        sender = (item.get("sender") or "").strip()
        step_type = "user_input" if sender in ("Bạn", "user", "me") else "model_output"
        if merged and merged[-1][0] == step_type:
            merged[-1] = (step_type, f"{merged[-1][1]}\n{raw_text}")
        else:
            merged.append((step_type, raw_text))

    # History must start with a user_input step
    while merged and merged[0][0] != "user_input":
        merged.pop(0)

    if merged and merged[-1][0] == "user_input":
        if merged[-1][1].strip() != current_message:
            merged[-1] = ("user_input", f"{merged[-1][1]}\n{current_message}")
    else:
        merged.append(("user_input", current_message))

    return [
        {"type": step_type, "content": [{"type": "text", "text": text}]}
        for step_type, text in merged
    ]


def _resolve_chat_history(body: "ChatRequest", user_id: str, mock_id: str, clean_msg: str) -> List[Any]:
    history_items = list(body.chatHistory) if isinstance(body.chatHistory, list) and body.chatHistory else []
    if not history_items:
        saved = get_ai_chat_history(user_id, mock_id=mock_id, limit=12)
        history_items = [
            {"sender": "Bạn" if m.get("sender") == "user" else "AI", "text": m.get("message", "")}
            for m in saved
        ]
    if history_items and (history_items[-1].get("text") or "").strip() == clean_msg:
        history_items = history_items[:-1]
    return history_items


class ChatRequest(BaseModel):
    message: str
    peerName: Optional[str] = None
    mockId: Optional[str] = None
    chatHistory: Optional[List[Any]] = None

class SafetyShieldRequest(BaseModel):
    messages: List[Any]

# 1. Trò chuyện AI
@router.post("/chat", dependencies=[Depends(ai_rate_limiter)])
async def ai_chat(body: ChatRequest, user: dict = Depends(authenticate)):
    clean_msg = body.message.strip()
    if not clean_msg:
        raise HTTPException(status_code=400, detail="Nội dung tin nhắn không được để trống.")

    mock_id = body.mockId or "seeker_mock_heli"
    default_bot_name, persona_desc = BOT_PERSONAS.get(mock_id, BOT_PERSONAS["seeker_mock_heli"])
    bot_name = body.peerName or default_bot_name
    history_items = _resolve_chat_history(body, user["userId"], mock_id, clean_msg)

    if is_ai_configured:
        try:
            system_instruction = (
                f'Bạn là "{bot_name}" ({persona_desc}) trên nền tảng tâm sự ẩn danh Heli.\n'
                'Cách trò chuyện bắt buộc:\n'
                '1. Bám sát trực tiếp vào chi tiết, sự kiện hoặc câu hỏi người dùng vừa nhắn và diễn tiến các lượt trước; trả lời tự nhiên như một cuộc trò chuyện thật bằng tiếng Việt (xưng "mình", gọi người dùng là "bạn").\n'
                '2. Đa dạng và chống lặp: TUYỆT ĐỐI KHÔNG lặp lại máy móc các câu sáo rỗng như "uống một ngụm nước ấm", "hít thở thật sâu", "không cần phải gồng mình", hay "mình ngồi đây cạnh bạn" ở nhiều lượt liên tiếp; tự đổi cách mở câu và góc nhìn khác với các tin nhắn trước của chính bạn.\n'
                '3. Độ sâu theo ngữ cảnh: nếu họ mới bộc lộ cảm xúc ngắn gọn thì đồng cảm dịu dàng và mở cửa nhẹ để họ kể thêm; nếu họ đã chia sẻ tình huống cụ thể hoặc hỏi ý kiến thì phản hồi đúng trọng tâm vấn đề, có thể đặt 1 câu hỏi nhỏ tinh tế hoặc đưa ra 1 gợi ý thiết thực, ấm áp.\n'
                '4. Văn phong tự nhiên (2-4 câu), không gạch đầu dòng khô khan, không phán xét.'
            )
            turns = _build_conversation_turns(history_items, clean_msg)
            ai_reply = await generate_ai_content(
                turns,
                system_instruction=system_instruction,
                thinking_level="minimal",
            )
            if ai_reply and ai_reply.strip():
                final_reply = ai_reply.strip()
                save_ai_chat_turn(user["userId"], clean_msg, final_reply, mock_id, bot_name)
                return {"success": True, "reply": final_reply, "aiPowered": True}
        except Exception as e:
            print(f"[AI Chat Route] Lỗi gọi Gemini API, dùng Heuristic: {e}")

    reply = generate_empathetic_fallback_reply(clean_msg, bot_name, mock_id, history_items=history_items)
    save_ai_chat_turn(user["userId"], clean_msg, reply, mock_id, bot_name)
    return {"success": True, "reply": reply, "aiPowered": False}

# Lời chào mở đầu từ AI (không hardcode phía frontend)
@router.get("/greet", dependencies=[Depends(ai_rate_limiter)])
async def ai_greet(mockId: Optional[str] = "seeker_mock_heli", user: dict = Depends(authenticate)):
    bot_name, persona_desc = BOT_PERSONAS.get(mockId or "seeker_mock_heli", BOT_PERSONAS["seeker_mock_heli"])
    anon_name = user.get("anonymousName") or "bạn"
    if is_ai_configured:
        prompt = (
            f'Bạn là "{bot_name}" ({persona_desc}) trên nền tảng tâm sự ẩn danh Heli. '
            f'Hãy viết 1 lời chào mở đầu ấm áp, tự nhiên (2 câu ngắn, xưng "mình", gọi người dùng là "{anon_name}" hoặc "bạn"), '
            f'tránh câu sáo rỗng, để mời họ chia sẻ câu chuyện hôm nay.'
        )
        ai_text = await generate_ai_content(prompt)
        if ai_text and ai_text.strip():
            return {"greeting": ai_text.strip(), "aiPowered": True}
    fallback = generate_empathetic_fallback_reply("chào", bot_name, mockId or "seeker_mock_heli")
    return {"greeting": fallback, "aiPowered": False}

# Lấy lịch sử trò chuyện cùng AI đã lưu
@router.get("/history")
async def get_history(mockId: Optional[str] = "seeker_mock_heli", user: dict = Depends(authenticate)):
    history = get_ai_chat_history(user["userId"], mock_id=mockId)
    return {"messages": history}

# 2. AI Safety Shield
@router.post("/safety-shield", dependencies=[Depends(ai_rate_limiter)])
async def run_safety_shield(body: SafetyShieldRequest, user: dict = Depends(authenticate)):
    if not isinstance(body.messages, list) or len(body.messages) == 0:
        raise HTTPException(status_code=400, detail="Không có tin nhắn nào để phân tích.")

    analysis = await analyze_chat_risk(body.messages)

    log_safety_shield(
        log_id=str(uuid.uuid4()),
        user_id=user["userId"],
        risk_level=analysis.get("risk_level", "SAFE"),
        emergency_alert=analysis.get("emergency_alert", False),
        flagged_issues=analysis.get("flagged_issues", []),
        advice=analysis.get("advice", "")
    )

    return {"success": True, "result": analysis}
