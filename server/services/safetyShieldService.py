from typing import List
from pydantic import BaseModel, Field
from server.services.geminiClient import is_ai_configured, generate_ai_content, parse_ai_json


class SafetyShieldResponse(BaseModel):
    """Structured safety shield analysis schema."""

    risk_level: str = Field(description="One of SAFE, WARNING, or DANGER.")
    flagged_issues: List[str] = Field(description="Short Vietnamese descriptions of detected risk signals.")
    advice: str = Field(description="Brief, caring, firm safety advice in Vietnamese.")
    emergency_alert: bool = Field(description="True if immediate life/trafficking/extortion danger is detected.")


_SAFETY_RESPONSE_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": SafetyShieldResponse.model_json_schema(),
}

def heuristic_risk_analysis(formatted_chat: str):
    lower = formatted_chat.lower()
    flagged = []
    risk_level = 'SAFE'
    emergency_alert = False

    # Buôn người / việc làm lừa đảo
    if any(k in lower for k in ['campuchia', 'biên giới', 'bao xe', 'việc nhẹ lương cao', 'lương nghìn đô']) or ('giấu' in lower and 'gia đình' in lower):
        flagged.append('Dấu hiệu dụ dỗ việc làm bất thường hoặc nguy cơ buôn bán người qua biên giới.')
        risk_level = 'DANGER'
        emergency_alert = True

    # Lừa đảo tài chính
    if any(k in lower for k in ['nạp tiền', 'chuyển khoản', 'đầu tư', 'sàn', 'làm nhiệm vụ', 'mượn tiền']):
        flagged.append('Dấu hiệu lừa đảo tài chính, yêu cầu chuyển khoản hoặc dụ dỗ tham gia đầu tư tài chính.')
        if risk_level != 'DANGER':
            risk_level = 'WARNING'

    # Thao túng tâm lý / ép buộc
    if any(k in lower for k in ['ảnh nhạy cảm', 'tống tiền', 'đe dọa', 'nếu không thì']):
        flagged.append('Dấu hiệu cưỡng ép, đe dọa hoặc thao túng tâm lý.')
        risk_level = 'DANGER'
        emergency_alert = True

    advice = 'Đoạn chat hiện tại chưa phát hiện dấu hiệu nguy hiểm rõ ràng. Hãy luôn giữ tinh thần cảnh giác và không chia sẻ thông tin cá nhân.'
    if risk_level == 'DANGER':
        advice = 'CẢNH BÁO NGUY CẤP: Đối phương có dấu hiệu dụ dỗ bẫy việc làm/buôn người hoặc đe dọa nghiêm trọng. Tuyệt đối KHÔNG nghe theo, KHÔNG lên xe của người lạ, KHÔNG đi sang biên giới và hãy ngắt kết nối ngay lập tức!'
    elif risk_level == 'WARNING':
        advice = 'CẢNH BÁO: Xuất hiện các yêu cầu liên quan đến tiền bạc hoặc đầu tư. Tuyệt đối không chuyển tiền hoặc cung cấp số tài khoản cho người lạ trên mạng!'

    return {
        "risk_level": risk_level,
        "flagged_issues": flagged if flagged else ['Không phát hiện từ ngữ kích động rủi ro cao.'],
        "advice": advice,
        "emergency_alert": emergency_alert
    }

async def analyze_chat_risk(chat_history: list):
    if not isinstance(chat_history, list) or len(chat_history) == 0:
        return {
            "risk_level": 'SAFE',
            "flagged_issues": ['Chưa có đủ tin nhắn để phân tích.'],
            "advice": 'Hãy bắt đầu trò chuyện và luôn chú ý bảo vệ thông tin cá nhân.',
            "emergency_alert": False
        }

    formatted_chat = "\n".join(
        f"{msg.get('sender', 'Đối phương')}: {msg.get('text', '')}"
        for msg in chat_history[-15:]
    )

    if is_ai_configured:
        try:
            prompt = f"""
            Bạn là chuyên gia an ninh mạng và bảo vệ nạn nhân trước các bẫy lừa đảo mạng xã hội và buôn người.
            Hãy phân tích khách quan đoạn hội thoại chat trực tiếp 1-1 ẩn danh sau:
            ---
            {formatted_chat}
            ---

            Phân tích kỹ lưỡng các nguy cơ:
            1. Lừa đảo việc làm / Nguy cơ buôn bán người: hứa hẹn việc nhẹ lương cao, rủ sang biên giới/Campuchia/nước ngoài, hứa bao xe đón rước, yêu cầu giấu gia đình/bạn bè.
            2. Lừa tình / Thao túng tài chính (Love Scam): mượn tiền gấp, dụ dỗ nạp tiền sàn đầu tư ảo, tiền ảo, làm nhiệm vụ nhận hoa hồng.
            3. Thao túng tâm lý độc hại: đe dọa tống tiền/ảnh, ép buộc, cô lập tâm lý.

            BẮT BUỘC chỉ trả về định dạng JSON thuần hợp lệ (không markdown):
            {{
              "risk_level": "SAFE" | "WARNING" | "DANGER",
              "flagged_issues": ["mô tả ngắn gọn dấu hiệu nhận diện được"],
              "advice": "Lời khuyên ngắn gọn, ân cần và kiên quyết để người dùng giữ tỉnh táo và tự bảo vệ",
              "emergency_alert": true / false
            }}
            """
            text = await generate_ai_content(prompt, response_format=_SAFETY_RESPONSE_FORMAT)
            if text:
                parsed = parse_ai_json(text)
                raw_risk = str(parsed.get("risk_level", "SAFE")).strip().upper()
                risk_level = raw_risk if raw_risk in ("SAFE", "WARNING", "DANGER") else "SAFE"
                emergency_alert = bool(parsed.get("emergency_alert"))
                if emergency_alert:
                    risk_level = "DANGER"
                flagged = parsed.get("flagged_issues")
                if not isinstance(flagged, list) or not flagged:
                    flagged = ["Không phát hiện dấu hiệu rủi ro rõ ràng."]
                return {
                    "risk_level": risk_level,
                    "flagged_issues": [str(item) for item in flagged],
                    "advice": (parsed.get("advice") or "").strip() or "Hãy luôn giữ tinh thần cảnh giác và bảo vệ thông tin cá nhân.",
                    "emergency_alert": emergency_alert,
                }
        except Exception as error:
            print(f"[AI Safety Shield] Lỗi phân tích Gemini: {error}")

    return heuristic_risk_analysis(formatted_chat)
