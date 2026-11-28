import random
from pydantic import BaseModel, Field
from server.services.geminiClient import is_ai_configured, generate_ai_content, parse_ai_json


class ModerationResponse(BaseModel):
    """Structured moderation and comfort output schema."""

    approved: bool = Field(description="True if content is safe to publish, False if toxic/harmful.")
    is_toxic: bool = Field(description="True if content contains hate speech, abuse, violence, self-harm incitement, or scam.")
    reason: str = Field(description="Short Vietnamese rejection reason if rejected, or empty string if approved.")
    comfort_message: str = Field(description="Warm, brief empathetic comfort message in Vietnamese if approved, or empty string if rejected.")


_MODERATION_RESPONSE_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": ModerationResponse.model_json_schema(),
}

FALLBACK_TOXIC_KEYWORDS = [
    'địt', 'đm', 'dcm', 'vcl', 'clgt', 'lồn', 'cặc', 'buồi', 'chó đẻ',
    'chết đi', 'giết', 'tự tử', 'nhảy cầu', 'thắt cổ', 'bắn', 'đâm chết'
]

FALLBACK_COMFORT_MESSAGES = [
    'Mình hiểu bạn đang cảm thấy rất mệt mỏi và cô đơn. Hãy hít một hơi thật sâu, mọi chuyện rồi sẽ ổn thôi. Luôn có người lắng nghe bạn ở đây.',
    'Những cảm xúc này thật không dễ dàng chút nào. Đừng quá khắt khe với bản thân hôm nay nhé, bạn đã cố gắng rất nhiều rồi.',
    'Cảm ơn bạn đã dũng cảm chia sẻ nỗi lòng. Hãy cho phép bản thân nghỉ ngơi một chút, mình luôn ở đây đồng hành cùng bạn.',
    'Dù hiện tại có u tối đến đâu, ngày mai mặt trời vẫn sẽ lên. Bạn không hề đơn độc trên hành trình này.'
]

async def inspect_and_comfort(post_content: str):
    if is_ai_configured:
        try:
            prompt = f"""
            Bạn là hệ thống kiểm duyệt nội dung và hỗ trợ sức khỏe tinh thần trực tuyến cho nền tảng tâm sự ẩn danh "Heli".
            Nội dung người dùng viết:
            \"\"\"{post_content}\"\"\"

            Nhiệm vụ:
            1. Xác định nội dung có chứa từ ngữ thù ghét, tục tĩu công kích cá nhân, kích động bạo lực hoặc đe dọa không (is_toxic).
            2. Nếu is_toxic = true, từ chối duyệt (approved = false) và đưa ra lý do ngắn gọn (reason).
            3. Nếu is_toxic = false, chấp nhận duyệt (approved = true). Nếu bài viết thể hiện nỗi buồn, áp lực, bế tắc, hãy tạo 1 câu an ủi thật dịu dàng, ấm áp, ngắn gọn và đồng cảm (comfort_message) dưới tư cách người bạn "Heli AI Buddy".
            
            BẮT BUỘC chỉ trả về định dạng JSON thuần hợp lệ, không có markdown hoặc giải thích thêm:
            {{
              "approved": true/false,
              "is_toxic": true/false,
              "reason": "lý do nếu bị từ chối, hoặc null",
              "comfort_message": "câu an ủi ngắn gọn ấm áp nếu được duyệt"
            }}
            """
            text = await generate_ai_content(prompt, response_format=_MODERATION_RESPONSE_FORMAT)
            if text:
                parsed = parse_ai_json(text)
                is_toxic = bool(parsed.get("is_toxic"))
                approved = False if is_toxic else bool(parsed.get("approved", True))
                raw_reason = (parsed.get("reason") or "").strip()
                reason = raw_reason if (is_toxic or not approved) else None
                comfort_message = "" if is_toxic or not approved else (
                    (parsed.get("comfort_message") or "").strip()
                    or "Mình luôn ở đây lắng nghe bạn, bạn đã vất vả rồi!"
                )
                return {
                    "approved": approved,
                    "is_toxic": is_toxic,
                    "reason": reason,
                    "comfort_message": comfort_message,
                }
        except Exception as error:
            print(f"[AI Moderation] Lỗi gọi Gemini API, chuyển sang Heuristic: {error}")

    # Fallback Heuristic
    lower_content = (post_content or '').lower()
    has_toxic = any(word in lower_content for word in FALLBACK_TOXIC_KEYWORDS)

    if has_toxic:
        return {
            "approved": False,
            "is_toxic": True,
            "reason": 'Nội dung chứa từ ngữ tiêu cực, thô tục hoặc vi phạm tiêu chuẩn cộng đồng an toàn.',
            "comfort_message": ''
        }

    random_comfort = random.choice(FALLBACK_COMFORT_MESSAGES)
    return {
        "approved": True,
        "is_toxic": False,
        "reason": None,
        "comfort_message": random_comfort
    }
