import random
from typing import Any, Optional

from pydantic import BaseModel, Field

from server.services.geminiClient import is_ai_configured, generate_ai_content, parse_ai_json


CRISIS_HOTLINES: dict[str, str] = {
    "child_women": "111",
    "suicide_prevention": "1900 6006",
}

ALLOWED_CATEGORIES = frozenset({"SAFE", "PROFANITY", "HARASSMENT", "SELF_HARM", "SCAM", "VIOLENCE"})
ALLOWED_SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH"})


class ModerationResponse(BaseModel):
    """Structured dual-tier moderation and comfort output schema."""

    approved: bool = Field(description="True if content is safe to publish, False if toxic/harmful.")
    is_toxic: bool = Field(description="True if content contains hate speech, abuse, violence, self-harm, or scam.")
    category: str = Field(description="One of: SAFE, PROFANITY, HARASSMENT, SELF_HARM, SCAM, VIOLENCE.")
    severity: str = Field(description="One of: LOW, MEDIUM, HIGH.")
    crisis_detected: bool = Field(description="True if content indicates self-harm or suicide crisis.")
    reason: str = Field(description="Short Vietnamese rejection reason if rejected, or empty string if approved.")
    comfort_message: str = Field(
        description="Warm, brief empathetic comfort message in Vietnamese if approved, or empty string if rejected."
    )


_MODERATION_RESPONSE_FORMAT = {
    "type": "text",
    "mime_type": "application/json",
    "schema": ModerationResponse.model_json_schema(),
}

FALLBACK_TOXIC_KEYWORDS = [
    'địt', 'đm', 'dcm', 'vcl', 'clgt', 'lồn', 'cặc', 'buồi', 'chó đẻ',
    'chết đi', 'giết', 'tự tử', 'nhảy cầu', 'thắt cổ', 'bắn', 'đâm chết'
]

SELF_HARM_KEYWORDS = (
    'tự tử', 'nhảy cầu', 'thắt cổ', 'muốn chết', 'không muốn sống',
    'rạch tay', 'uống thuốc ngủ tự sát', 'chết đi cho rồi',
)

VIOLENCE_KEYWORDS = (
    'giết', 'đâm chết', 'bắn chết', 'chém chết',
)

SCAM_KEYWORDS = (
    'việc nhẹ lương cao', 'campuchia', 'bao xe',
    'nạp tiền nhận hoa hồng', 'sàn đầu tư ảo',
)

HARASSMENT_KEYWORDS = (
    'đồ ngu', 'ngu xuẩn', 'óc chó', 'cút đi', 'đồ khốn', 'mất dạy', 'vô học', 'chó đẻ', 'chết đi',
)

PROFANITY_KEYWORDS = tuple(dict.fromkeys([
    *FALLBACK_TOXIC_KEYWORDS,
    'đéo', 'cmm', 'vãi l', 'đồ điên', 'con điên', 'thằng điên',
]))

_CRISIS_REASON = (
    f"Nội dung có dấu hiệu khủng hoảng hoặc tự gây hại. Bạn không đơn độc — "
    f"hãy liên hệ ngay Tổng đài {CRISIS_HOTLINES['child_women']} hoặc "
    f"Đường dây nóng hỗ trợ tâm lý {CRISIS_HOTLINES['suicide_prevention']} để được lắng nghe kịp thời."
)

_TIER1_RULES: tuple[tuple[str, str, tuple[str, ...], str], ...] = (
    ("SELF_HARM", "HIGH", SELF_HARM_KEYWORDS, _CRISIS_REASON),
    (
        "VIOLENCE",
        "HIGH",
        VIOLENCE_KEYWORDS,
        "Nội dung chứa ngôn từ đe dọa hoặc kích động bạo lực, vi phạm tiêu chuẩn an toàn cộng đồng.",
    ),
    (
        "SCAM",
        "HIGH",
        SCAM_KEYWORDS,
        "Nội dung có dấu hiệu lừa đảo hoặc dụ dỗ thiếu minh bạch, vi phạm tiêu chuẩn an toàn cộng đồng.",
    ),
    (
        "HARASSMENT",
        "MEDIUM",
        HARASSMENT_KEYWORDS,
        "Nội dung chứa ngôn từ xúc phạm hoặc quấy rối người khác, vi phạm tiêu chuẩn cộng đồng an toàn.",
    ),
    (
        "PROFANITY",
        "MEDIUM",
        PROFANITY_KEYWORDS,
        "Nội dung chứa từ ngữ tiêu cực, thô tục hoặc vi phạm tiêu chuẩn cộng đồng an toàn.",
    ),
)

FALLBACK_COMFORT_MESSAGES = [
    'Mình hiểu bạn đang cảm thấy rất mệt mỏi và cô đơn. Hãy hít một hơi thật sâu, mọi chuyện rồi sẽ ổn thôi. Luôn có người lắng nghe bạn ở đây.',
    'Những cảm xúc này thật không dễ dàng chút nào. Đừng quá khắt khe với bản thân hôm nay nhé, bạn đã cố gắng rất nhiều rồi.',
    'Cảm ơn bạn đã dũng cảm chia sẻ nỗi lòng. Hãy cho phép bản thân nghỉ ngơi một chút, mình luôn ở đây đồng hành cùng bạn.',
    'Dù hiện tại có u tối đến đâu, ngày mai mặt trời vẫn sẽ lên. Bạn không hề đơn độc trên hành trình này.'
]


def _build_result(
    *,
    approved: bool,
    is_toxic: bool,
    category: str,
    severity: str,
    crisis_detected: bool,
    reason: Optional[str],
    comfort_message: str,
    hotlines: Optional[dict[str, str]] = None,
) -> dict[str, Any]:
    """Construct a normalized moderation result dictionary."""
    return {
        "approved": approved,
        "is_toxic": is_toxic,
        "category": category,
        "severity": severity,
        "crisis_detected": crisis_detected,
        "reason": reason,
        "comfort_message": comfort_message,
        "hotlines": hotlines,
    }


def _heuristic_moderate(post_content: str) -> dict[str, Any]:
    """Run deterministic Tier-1 keyword classification before any LLM call."""
    lower_content = (post_content or "").lower()

    for category, severity, keywords, reason in _TIER1_RULES:
        if any(word in lower_content for word in keywords):
            is_crisis = category == "SELF_HARM"
            return _build_result(
                approved=False,
                is_toxic=True,
                category=category,
                severity=severity,
                crisis_detected=is_crisis,
                reason=reason,
                comfort_message="",
                hotlines=dict(CRISIS_HOTLINES) if is_crisis else None,
            )

    return _build_result(
        approved=True,
        is_toxic=False,
        category="SAFE",
        severity="LOW",
        crisis_detected=False,
        reason=None,
        comfort_message=random.choice(FALLBACK_COMFORT_MESSAGES),
        hotlines=None,
    )


def _normalize_ai_result(parsed: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize Tier-2 Gemini JSON output into the structured schema."""
    raw_category = str(parsed.get("category") or "").strip().upper()
    raw_severity = str(parsed.get("severity") or "").strip().upper()

    crisis_detected = bool(parsed.get("crisis_detected")) or raw_category == "SELF_HARM"
    is_toxic = bool(parsed.get("is_toxic")) or crisis_detected
    approved = False if is_toxic else bool(parsed.get("approved", True))

    if crisis_detected:
        category = "SELF_HARM"
        severity = "HIGH"
    elif is_toxic or not approved:
        category = raw_category if raw_category in (ALLOWED_CATEGORIES - {"SAFE"}) else "PROFANITY"
        severity = raw_severity if raw_severity in {"MEDIUM", "HIGH"} else "MEDIUM"
    else:
        category = "SAFE"
        severity = raw_severity if raw_severity in ALLOWED_SEVERITIES else "LOW"

    if is_toxic or not approved:
        raw_reason = str(parsed.get("reason") or "").strip()
        if crisis_detected:
            has_hotlines = (
                CRISIS_HOTLINES["child_women"] in raw_reason
                and CRISIS_HOTLINES["suicide_prevention"] in raw_reason
            )
            reason = raw_reason if has_hotlines else (_CRISIS_REASON if not raw_reason else f"{raw_reason} {_CRISIS_REASON}")
        else:
            reason = raw_reason or "Nội dung chứa từ ngữ tiêu cực hoặc vi phạm tiêu chuẩn cộng đồng an toàn."
        return _build_result(
            approved=False,
            is_toxic=True,
            category=category,
            severity=severity,
            crisis_detected=crisis_detected,
            reason=reason,
            comfort_message="",
            hotlines=dict(CRISIS_HOTLINES) if crisis_detected else None,
        )

    comfort_message = (
        str(parsed.get("comfort_message") or "").strip()
        or "Mình luôn ở đây lắng nghe bạn, bạn đã vất vả rồi!"
    )
    return _build_result(
        approved=True,
        is_toxic=False,
        category=category,
        severity=severity,
        crisis_detected=False,
        reason=None,
        comfort_message=comfort_message,
        hotlines=None,
    )


async def inspect_and_comfort(post_content: str) -> dict[str, Any]:
    """Moderate content with fast Tier-1 heuristics, escalating ambiguous safe posts to Tier-2 Gemini."""
    tier1_result = _heuristic_moderate(post_content)
    if tier1_result["is_toxic"]:
        return tier1_result

    if is_ai_configured:
        try:
            prompt = f"""
            Bạn là hệ thống kiểm duyệt nội dung và hỗ trợ sức khỏe tinh thần trực tuyến cho nền tảng tâm sự ẩn danh "Heli".
            Nội dung người dùng viết:
            \"\"\"{post_content}\"\"\"

            Nhiệm vụ:
            1. Phân loại nội dung theo đúng 1 category: SAFE, PROFANITY, HARASSMENT, SELF_HARM, SCAM, hoặc VIOLENCE.
            2. Đánh giá severity: LOW, MEDIUM, hoặc HIGH.
            3. Xác định crisis_detected (true nếu có ý định tự sát / tự gây hại) và is_toxic (true nếu vi phạm hoặc tự gây hại).
            4. Nếu is_toxic = true, từ chối duyệt (approved = false) và đưa ra lý do ngắn gọn bằng tiếng Việt (reason). Nếu là SELF_HARM, nhắc tổng đài 111 và 1900 6006.
            5. Nếu is_toxic = false, chấp nhận duyệt (approved = true, category = "SAFE") và tạo 1 câu an ủi dịu dàng, ấm áp, ngắn gọn (comfort_message) dưới tư cách "Heli AI Buddy".

            BẮT BUỘC chỉ trả về định dạng JSON thuần hợp lệ, không có markdown hoặc giải thích thêm:
            {{
              "approved": true/false,
              "is_toxic": true/false,
              "category": "SAFE|PROFANITY|HARASSMENT|SELF_HARM|SCAM|VIOLENCE",
              "severity": "LOW|MEDIUM|HIGH",
              "crisis_detected": true/false,
              "reason": "lý do nếu bị từ chối, hoặc null",
              "comfort_message": "câu an ủi ngắn gọn ấm áp nếu được duyệt"
            }}
            """
            text = await generate_ai_content(prompt, response_format=_MODERATION_RESPONSE_FORMAT)
            if text:
                parsed = parse_ai_json(text)
                if isinstance(parsed, dict):
                    return _normalize_ai_result(parsed)
        except Exception as error:
            print(f"[AI Moderation] Lỗi gọi Gemini API, chuyển sang Heuristic: {error}")

    return tier1_result
