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

def generate_empathetic_fallback_reply(message: str, bot_name: str = "Trợ lý AI Heli", mock_id: str = "seeker_mock_heli") -> str:
    text = (message or "").lower()

    if any(k in text for k in ['lương', 'tiền', 'app', 'việc nhẹ', 'chuyển khoản', 'nhiệm vụ', 'campuchia', 'đầu tư']):
        return 'Ủa bạn ơi, mình thấy nội dung này có vẻ giống các chiêu trò việc nhẹ lương cao hoặc nạp tiền đầu tư lừa đảo trên mạng! Bạn hãy bấm thử nút "Lá chắn an toàn AI (Safety Shield)" màu đỏ ở góc trên để rà soát rủi ro và tuyệt đối không chuyển tiền nhé!'

    if any(k in text for k in ['buồn', 'rất buồn', 'buồn quá', 'buồn lắm', 'khóc', 'tủi thân', 'nản', 'tuyệt vọng', 'chán đời']):
        if mock_id == 'seeker_mock_2':
            return 'Mình nghe thấy tiếng lòng của bạn rồi nè... Thấy bạn buồn lòng mình cũng chùng xuống theo. Có những ngày nỗi buồn kéo đến nặng trĩu mà chẳng biết tỏ cùng ai, bạn nhỉ? Đừng cố gồng mình nữa nhé, cứ cho phép bản thân được yếu lòng một chút. Bạn cứ ngồi nghỉ ngơi, uống một ngụm nước ấm; khi nào bạn thấy sẵn sàng, mình luôn ở đây lắng nghe bạn.'
        return 'Mình ở ngay đây bên cạnh bạn rồi nè... Thấy bạn buồn lòng mình cũng chùng xuống theo. Bạn cứ thả lỏng người, uống một ngụm nước ấm và thở chậm lại một chút nhé, hôm nay bạn đã vất vả nhiều rồi. Bạn không cần phải cố tỏ ra mạnh mẽ lúc này đâu. Khi nào bạn cảm thấy nhẹ lòng hơn và muốn chia sẻ, mình luôn sẵn sàng lắng nghe mọi chuyện của bạn, hoặc đơn giản là ngồi đây yên lặng cùng bạn thôi.'

    if any(k in text for k in ['mệt', 'kiệt sức', 'đuối', 'chán']):
        return 'Bạn đã gồng gánh và cố gắng rất nhiều trong suốt thời gian qua rồi đúng không? Cơ thể và tâm trí bạn đang muốn được nghỉ ngơi đấy. Hãy thả lỏng đôi vai, hít một hơi thật sâu và nhắm mắt lại vài phút nhé. Mình luôn ở đây làm điểm tựa tinh thần cho bạn, không ai phán xét bạn đâu.'

    if any(k in text for k in ['áp lực', 'stress', 'đồ án', 'thi', 'học', 'deadline', 'lo']):
        return 'Nghe bạn chia sẻ mình thấy đồng cảm ghê... Những ngày dồn dập bài vở, đồ án tốt nghiệp hay áp lực công việc thật sự khiến người ta muốn kiệt sức. Bạn đừng tự tạo thêm gánh nặng cho bản thân nữa nhé. Cứ chia nhỏ từng việc, làm từ từ từng chút một. Bạn đã đi được một chặng đường rất dài rồi, mình tin bạn sẽ vượt qua được thôi!'

    if any(k in text for k in ['cô đơn', 'một mình', 'lẻ loi']):
        return 'Cảm giác một mình giữa thế giới rộng lớn thật sự chẳng dễ chịu chút nào... Nhưng bạn hãy nhớ rằng, ngay lúc này đây, có mình đang ngồi lắng nghe từng dòng chữ của bạn. Bạn không hề vô hình và bạn không hề đơn độc đâu.'

    if any(k in text for k in ['chào', 'hi', 'hello', 'alo']):
        return f"Chào bạn nhé! Mình là {bot_name}. Rất vui vì được kết nối cùng bạn ở đây. Hôm nay của bạn thế nào rồi, có điều gì đang làm bạn bận tâm không?"

    return 'Cảm ơn bạn đã mở lòng chia sẻ cùng mình. Ở đây hoàn toàn ẩn danh và an toàn, không có bất kỳ sự phán xét nào cả. Cứ thoải mái tâm sự bất cứ điều gì bạn đang nghĩ nhé, mình luôn ở đây đồng hành cùng bạn.'

BOT_PERSONAS = {
    "seeker_mock_heli": ("Trợ lý AI Heli", "đồng cảm, lắng nghe chung, hỗ trợ gỡ rối áp lực học tập và đồ án DACS4"),
    "seeker_mock_1": ("Họa Mi Trắng (AI)", "chuyên giải tỏa áp lực thi cử, deadline và công việc"),
    "seeker_mock_2": ("Cá Voi 52Hz (AI)", "xoa dịu nỗi cô đơn đêm muộn, lắng nghe không phán xét"),
}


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

    if is_ai_configured:
        try:
            history_items = body.chatHistory if isinstance(body.chatHistory, list) else []
            if history_items and (history_items[-1].get("text") or "").strip() == clean_msg:
                history_items = history_items[:-1]
            history_text = "\n".join(
                f"{m.get('sender', 'Người dùng')}: {m.get('text', '')}"
                for m in history_items[-8:]
            )

            prompt = f"""
Bạn là "{bot_name}" ({persona_desc}) — một người bạn tâm sự đồng cảm, chữa lành và lắng nghe trên nền tảng ẩn danh Heli.
Đối tượng trò chuyện: Người dùng ẩn danh đang tìm kiếm sự sẻ chia, giải tỏa cảm xúc.

NGUYÊN TẮC VÀNG KHI LẮNG NGHE & PHẢN HỒI:
1. Khi người dùng nói "tôi rất buồn", "mình buồn quá", "buồn", "mệt mỏi", "áp lực", "cô đơn", "tủi thân", "chán nản", "bế tắc":
   - BƯỚC 1 - AN ỦI & ÔM ẤP CẢM XÚC TRƯỚC TIÊN: Hãy dịu dàng thừa nhận và vỗ về cảm xúc buồn của họ ngay lập tức. Khẳng định rằng họ có quyền được buồn, không cần phải gồng mình tỏ ra ổn, và có bạn đang ngồi đây bên cạnh họ.
   - BƯỚC 2 - KHÔNG GẶNG HỎI DỒN DẬP: Tuyệt đối không nhảy bổ vào hỏi "Vì sao bạn buồn?", "Kể lý do đi", không đưa ra lời khuyên sáo rỗng hay phán xét.
   - BƯỚC 3 - DỊU DÀNG MỞ CỬA KHI HỌ SẴN SÀNG: Nhẹ nhàng nhắn nhủ rằng họ có thể ngồi nghỉ ngơi, thở đều, và khi nào cảm thấy sẵn sàng thì có thể kể cho bạn nghe, hoặc đơn giản chỉ cần bạn ở bên cạnh lúc này.
2. Xưng hô: xưng "mình", gọi người dùng là "bạn". Giọng điệu ấm áp, ân cần, chân thành và tôn trọng.
3. Độ dài: từ 2 đến 4 câu văn tự nhiên, mộc mạc, giàu cảm xúc, không dùng gạch đầu dòng khô khan.

Lịch sử trò chuyện gần đây:
{history_text or "(Chưa có tin nhắn trước đó)"}

Người dùng vừa nhắn:
"{clean_msg}"

Câu phản hồi ấm áp của bạn:
"""
            ai_reply = await generate_ai_content(prompt)
            if ai_reply and ai_reply.strip():
                final_reply = ai_reply.strip()
                save_ai_chat_turn(user["userId"], clean_msg, final_reply, mock_id, bot_name)
                return {"success": True, "reply": final_reply, "aiPowered": True}
        except Exception as e:
            print(f"[AI Chat Route] Lỗi gọi Gemini API, dùng Heuristic: {e}")

    reply = generate_empathetic_fallback_reply(clean_msg, bot_name, mock_id)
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
            f'Hãy viết 1 lời chào mở đầu ấm áp, ngắn gọn (2 câu tự nhiên, xưng "mình", gọi người dùng là "{anon_name}" hoặc "bạn") '
            f'để mời họ chia sẻ tâm sự.'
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
