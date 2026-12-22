"""Offline heuristic risk analyzer shared by Client P2P checks and Server Safety Shield."""

import re


_TRAFFICKING_PHRASES = (
    "campuchia",
    "biên giới",
    "bao xe",
    "việc nhẹ lương cao",
    "lương nghìn đô",
)
_FINANCIAL_PHRASES = (
    "nạp tiền",
    "chuyển khoản",
    "đầu tư",
    "sàn",
    "làm nhiệm vụ",
    "mượn tiền",
)
_COERCION_PHRASES = (
    "ảnh nhạy cảm",
    "tống tiền",
    "đe dọa",
    "nếu không thì",
)
_HATE_SPEECH_PHRASES = (
    "đồ ngu",
    "ngu xuẩn",
    "ngu dốt",
    "óc chó",
    "cút đi",
    "biến đi",
    "đồ khốn",
    "khốn nạn",
    "mất dạy",
    "vô học",
    "chó đẻ",
    "đồ điên",
    "con điên",
    "thằng điên",
    "rác rưởi",
    "cặn bã",
    "đồ phế vật",
    "thứ hạ đẳng",
    "gánh nặng cho xã hội",
    "đáng khinh",
    "chết đi",
    "vãi l",
)
_HATE_WORD_RE = re.compile(r"\b(?:địt|đm|dcm|vcl|clgt|lồn|cặc|buồi|đéo|cmm)\b")

_ADVICE_SAFE = (
    "Đoạn chat hiện tại chưa phát hiện dấu hiệu nguy hiểm rõ ràng. "
    "Hãy luôn giữ tinh thần cảnh giác và không chia sẻ thông tin cá nhân."
)
_ADVICE_TRAFFICKING = (
    "CẢNH BÁO NGUY CẤP: Đối phương có dấu hiệu dụ dỗ bẫy việc làm/buôn người. "
    "Tuyệt đối KHÔNG nghe theo, KHÔNG lên xe của người lạ, KHÔNG đi sang biên giới và hãy ngắt kết nối ngay lập tức!"
)
_ADVICE_COERCION = (
    "CẢNH BÁO NGUY CẤP: Đối phương có dấu hiệu cưỡng ép, tống tiền hoặc đe dọa nghiêm trọng. "
    "Tuyệt đối KHÔNG làm theo yêu cầu, hãy giữ bằng chứng, bấm 'Báo cáo vi phạm' và ngắt kết nối ngay lập tức!"
)
_ADVICE_FINANCIAL = (
    "CẢNH BÁO: Xuất hiện các yêu cầu liên quan đến tiền bạc hoặc đầu tư. "
    "Tuyệt đối không chuyển tiền hoặc cung cấp số tài khoản cho người lạ trên mạng!"
)
_ADVICE_HATE = (
    "CẢNH BÁO NGÔN TỪ THÙ GHÉT: Đối phương có dấu hiệu sử dụng ngôn từ xúc phạm, miệt thị hoặc công kích cá nhân. "
    "Hãy giữ bình tĩnh, không đôi co và bấm 'Báo cáo vi phạm' để Quản trị viên xử lý!"
)


def heuristic_risk_analysis(formatted_chat: str) -> dict:
    """Classify chat risk signals across trafficking, coercion, financial scam, and hate speech."""
    lower = (formatted_chat or "").lower()
    flagged: list[str] = []
    risk_level = "SAFE"
    emergency_alert = False
    advice = _ADVICE_SAFE

    has_trafficking = any(k in lower for k in _TRAFFICKING_PHRASES) or (
        "giấu" in lower and "gia đình" in lower
    )
    has_coercion = any(k in lower for k in _COERCION_PHRASES)
    has_financial = any(k in lower for k in _FINANCIAL_PHRASES)
    has_hate = any(k in lower for k in _HATE_SPEECH_PHRASES) or bool(_HATE_WORD_RE.search(lower))

    rules = (
        (
            has_trafficking,
            "DANGER",
            True,
            "Dấu hiệu dụ dỗ việc làm bất thường hoặc nguy cơ buôn bán người qua biên giới.",
            _ADVICE_TRAFFICKING,
        ),
        (
            has_coercion,
            "DANGER",
            True,
            "Dấu hiệu cưỡng ép, đe dọa hoặc thao túng tâm lý.",
            _ADVICE_COERCION,
        ),
        (
            has_financial,
            "WARNING",
            False,
            "Dấu hiệu lừa đảo tài chính, yêu cầu chuyển khoản hoặc dụ dỗ tham gia đầu tư tài chính.",
            _ADVICE_FINANCIAL,
        ),
        (
            has_hate,
            "WARNING",
            False,
            "Dấu hiệu ngôn từ thù ghét, xúc phạm hoặc công kích quấy rối người khác.",
            _ADVICE_HATE,
        ),
    )

    for matched, rule_level, is_emergency, issue_text, rule_advice in rules:
        if not matched:
            continue
        flagged.append(issue_text)
        if rule_level == "DANGER":
            risk_level = "DANGER"
        elif risk_level == "SAFE":
            risk_level = "WARNING"
        if is_emergency:
            emergency_alert = True
        if advice == _ADVICE_SAFE:
            advice = rule_advice

    return {
        "risk_level": risk_level,
        "flagged_issues": flagged if flagged else ["Không phát hiện từ ngữ kích động rủi ro cao."],
        "advice": advice,
        "emergency_alert": emergency_alert,
    }
