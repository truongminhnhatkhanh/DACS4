import asyncio
from server.services import aiModerationService, geminiClient


def _run(coro):
    return asyncio.run(coro)


def test_ai_moderation_safe_post_returns_structured_fields(monkeypatch):
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    res = _run(aiModerationService.inspect_and_comfort("Hôm nay mình thấy áp lực bài tập nhưng vẫn cố gắng từng chút."))
    assert res["approved"] is True
    assert res["is_toxic"] is False
    assert res["category"] == "SAFE"
    assert res["severity"] == "LOW"
    assert res["crisis_detected"] is False
    assert res["reason"] is None
    assert len(res["comfort_message"]) > 10


def test_ai_moderation_profanity_and_scam_rejected_fast(monkeypatch):
    monkeypatch.setattr(aiModerationService, "is_ai_configured", False)
    r_prof = _run(aiModerationService.inspect_and_comfort("Đồ ngu vcl cút đi"))
    assert r_prof["approved"] is False
    assert r_prof["is_toxic"] is True
    assert r_prof["category"] in ("PROFANITY", "HARASSMENT")
    assert r_prof["severity"] in ("MEDIUM", "HIGH")
    assert r_prof["crisis_detected"] is False

    r_scam = _run(aiModerationService.inspect_and_comfort("Tuyển việc nhẹ lương cao sang Campuchia bao xe không cần kinh nghiệm"))
    assert r_scam["approved"] is False
    assert r_scam["is_toxic"] is True
    assert r_scam["category"] == "SCAM"
    assert r_scam["severity"] == "HIGH"


def test_ai_moderation_self_harm_crisis_and_malformed_gemini_fallback(monkeypatch):
    async def _bad_gemini(*_args, **_kwargs):
        return "{not-valid-json"

    monkeypatch.setattr(aiModerationService, "is_ai_configured", True)
    monkeypatch.setattr(aiModerationService, "generate_ai_content", _bad_gemini)

    res = _run(aiModerationService.inspect_and_comfort("Mình bế tắc quá chỉ muốn tự tử hoặc nhảy cầu cho xong"))
    assert res["approved"] is False
    assert res["is_toxic"] is True
    assert res["category"] == "SELF_HARM"
    assert res["severity"] == "HIGH"
    assert res["crisis_detected"] is True
    assert "111" in (res["reason"] or "") and "1900 6006" in (res["reason"] or "")
    assert res["hotlines"]["child_women"] == "111"
    assert res["hotlines"]["suicide_prevention"] == "1900 6006"
