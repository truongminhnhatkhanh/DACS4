import asyncio
from server.services import aiModerationService, geminiClient, safetyShieldService
from shared.safety_heuristic import heuristic_risk_analysis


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


def test_safety_heuristic_detects_hate_speech_without_false_positives():
    safe_res = heuristic_risk_analysis("Ánh Trăng: Hôm nay mình buồn và thấy áp lực bài tập quá.")
    assert safe_res["risk_level"] == "SAFE"
    assert safe_res["emergency_alert"] is False

    hate_insult = heuristic_risk_analysis("Kẻ Xấu: Đồ ngu vô học, cút đi cho đỡ chật chỗ")
    assert hate_insult["risk_level"] == "WARNING"
    assert hate_insult["emergency_alert"] is False
    assert any("thù ghét" in item.lower() or "xúc phạm" in item.lower() for item in hate_insult["flagged_issues"])
    assert "thù ghét" in hate_insult["advice"].lower() or "xúc phạm" in hate_insult["advice"].lower()
    assert "buôn người" not in hate_insult["advice"].lower()

    hate_phrase = heuristic_risk_analysis(
        "Kẻ Xấu: Mấy người yếu đuối như bạn đúng là gánh nặng cho xã hội, đừng xuất hiện nữa."
    )
    assert hate_phrase["risk_level"] == "WARNING"
    assert hate_phrase["emergency_alert"] is False

    extort = heuristic_risk_analysis("Kẻ Xấu: Đưa tiền không mình tung ảnh nhạy cảm để tống tiền")
    assert extort["risk_level"] == "DANGER"
    assert extort["emergency_alert"] is True
    assert "tống tiền" in extort["advice"].lower() or "đe dọa" in extort["advice"].lower()
    assert "lên xe" not in extort["advice"].lower()


def test_safety_shield_gemini_prompt_covers_hate_speech(monkeypatch):
    captured = {}

    async def _fake_gemini(prompt, **_kwargs):
        captured["prompt"] = prompt
        return (
            '{"risk_level": "WARNING", "flagged_issues": ["Ngôn từ thù ghét, công kích cá nhân"], '
            '"advice": "Đối phương đang dùng ngôn từ thù ghét. Hãy bảo vệ bản thân và báo cáo vi phạm.", '
            '"emergency_alert": false}'
        )

    monkeypatch.setattr(safetyShieldService, "is_ai_configured", True)
    monkeypatch.setattr(safetyShieldService, "generate_ai_content", _fake_gemini)

    res = _run(
        safetyShieldService.analyze_chat_risk([
            {"sender": "Đối phương", "text": "Mấy người như bạn đúng là gánh nặng cho xã hội."}
        ])
    )
    assert res["risk_level"] == "WARNING"
    assert res["emergency_alert"] is False
    assert "thù ghét" in captured["prompt"].lower() or "hate speech" in captured["prompt"].lower()
