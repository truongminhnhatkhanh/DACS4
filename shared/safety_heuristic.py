"""Offline heuristic risk analyzer shared by Client P2P checks and Server Safety Shield."""


def heuristic_risk_analysis(formatted_chat: str) -> dict:
    lower = (formatted_chat or "").lower()
    flagged = []
    risk_level = "SAFE"
    emergency_alert = False

    # Buôn người / việc làm lừa đảo
    if any(
        k in lower
        for k in ("campuchia", "biên giới", "bao xe", "việc nhẹ lương cao", "lương nghìn đô")
    ) or ("giấu" in lower and "gia đình" in lower):
        flagged.append("Dấu hiệu dụ dỗ việc làm bất thường hoặc nguy cơ buôn bán người qua biên giới.")
        risk_level = "DANGER"
        emergency_alert = True

    # Lừa đảo tài chính
    if any(k in lower for k in ("nạp tiền", "chuyển khoản", "đầu tư", "sàn", "làm nhiệm vụ", "mượn tiền")):
        flagged.append("Dấu hiệu lừa đảo tài chính, yêu cầu chuyển khoản hoặc dụ dỗ tham gia đầu tư tài chính.")
        if risk_level != "DANGER":
            risk_level = "WARNING"

    # Thao túng tâm lý / ép buộc
    if any(k in lower for k in ("ảnh nhạy cảm", "tống tiền", "đe dọa", "nếu không thì")):
        flagged.append("Dấu hiệu cưỡng ép, đe dọa hoặc thao túng tâm lý.")
        risk_level = "DANGER"
        emergency_alert = True

    advice = (
        "Đoạn chat hiện tại chưa phát hiện dấu hiệu nguy hiểm rõ ràng. "
        "Hãy luôn giữ tinh thần cảnh giác và không chia sẻ thông tin cá nhân."
    )
    if risk_level == "DANGER":
        advice = (
            "CẢNH BÁO NGUY CẤP: Đối phương có dấu hiệu dụ dỗ bẫy việc làm/buôn người hoặc đe dọa nghiêm trọng. "
            "Tuyệt đối KHÔNG nghe theo, KHÔNG lên xe của người lạ, KHÔNG đi sang biên giới và hãy ngắt kết nối ngay lập tức!"
        )
    elif risk_level == "WARNING":
        advice = (
            "CẢNH BÁO: Xuất hiện các yêu cầu liên quan đến tiền bạc hoặc đầu tư. "
            "Tuyệt đối không chuyển tiền hoặc cung cấp số tài khoản cho người lạ trên mạng!"
        )

    return {
        "risk_level": risk_level,
        "flagged_issues": flagged if flagged else ["Không phát hiện từ ngữ kích động rủi ro cao."],
        "advice": advice,
        "emergency_alert": emergency_alert,
    }
