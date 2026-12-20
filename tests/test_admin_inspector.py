import json
import uuid
import pytest

from server.config import db
from server.models import aiChatModel, moodModel, notificationModel, postInteractionModel, postModel, safetyModel, userModel
from server.models.adminInspectorModel import (
    get_ai_session_messages_admin,
    get_recent_server_events,
    get_user_full_snapshot,
    list_ai_sessions_admin,
    log_server_event,
    moderate_post_admin,
    resolve_report_admin,
)


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    store_file = tmp_path / "store.json"
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", store_file)
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))
    return store_file


def _seed_user(username="alice", role="user", name="Alice Ẩn Danh"):
    uid = f"u_{uuid.uuid4().hex[:8]}"
    return userModel.create_user(
        user_id=uid,
        anonymous_name=name,
        username=username,
        password_hash="hashed",
        role=role,
        status="ACTIVE",
        is_guest=False,
    )


def test_server_audit_events_roundtrip(isolated_store):
    evt = log_server_event(
        event_type="CONNECT",
        conn_id="conn_1234",
        ip_address="192.168.1.25",
        port=54321,
        user_id="u1",
        anonymous_name="Mây Trắng",
        details="Client connected",
    )
    assert evt["eventType"] == "CONNECT"
    assert evt["ipAddress"] == "192.168.1.25"

    events = get_recent_server_events(limit=10)
    assert len(events) == 1
    assert events[0]["connId"] == "conn_1234"


def test_user_full_snapshot_includes_private_posts_ai_chats_and_zero_peer_chat_table(isolated_store):
    user = _seed_user("bob", name="Gió Biển")
    uid = user["id"]

    # Public + private + rejected posts
    postModel.create_post("p_pub", uid, "Hy vọng", "Bài công khai", is_private=False, status="APPROVED")
    postModel.create_post("p_priv", uid, "Buồn bã", "Nhật ký bí mật", is_private=True, status="APPROVED")
    postModel.create_post("p_rej", uid, "Áp lực", "Bài bị từ chối", is_private=False, status="REJECTED")

    # AI chat IS saved and inspectable
    aiChatModel.save_ai_chat_turn(uid, "Hôm nay mình hơi mệt", "Mình luôn ở đây nghe bạn.", mock_id="seeker_mock_heli")
    sessions = list_ai_sessions_admin(user_id=uid)
    assert len(sessions) == 1
    msgs = get_ai_session_messages_admin(sessions[0]["id"])
    assert len(msgs) == 2
    assert msgs[0]["message"] == "Hôm nay mình hơi mệt"

    # Mood, safety, notifications
    moodModel.save_or_update_mood_log(uid, "Áp lực", intensity=4, note="Deadline DACS4")
    safetyModel.log_safety_shield("saf_1", uid, "WARNING", False, ["Dấu hiệu mượn tiền"], "Cẩn thận")
    notificationModel.create_notification(uid, "Chào bạn", "Nội dung thông báo")

    snapshot = get_user_full_snapshot(uid, live_room={"roomId": "room_abc", "peerName": "Cáo Nhỏ"})
    assert snapshot is not None
    assert snapshot["user"]["anonymousName"] == "Gió Biển"
    post_ids = {p["id"] for p in snapshot["posts"]}
    assert post_ids == {"p_pub", "p_priv", "p_rej"}
    assert len(snapshot["aiSessions"]) == 1
    assert len(snapshot["aiSessions"][0]["messages"]) == 2
    assert len(snapshot["moodLogs"]) == 1
    assert len(snapshot["safetyLogs"]) == 1
    assert len(snapshot["notifications"]) == 1
    assert snapshot["liveRoom"]["roomId"] == "room_abc"

    # Confirm no persistent anonymous peer chat message store exists on disk
    raw_store = json.loads(isolated_store.read_text(encoding="utf-8"))
    assert "peerChatMessages" not in raw_store
    assert "peer_chat_messages" not in raw_store


def test_moderate_post_and_resolve_report_admin(isolated_store):
    author = _seed_user("author1", name="Tác Giả")
    reporter = _seed_user("rep1", name="Người Báo Cáo")

    postModel.create_post("p1", author["id"], "Áp lực", "Nội dung gây tranh cãi", status="PENDING")
    updated = moderate_post_admin("p1", "APPROVED", reason=None)
    assert updated["status"] == "APPROVED"

    updated_rej = moderate_post_admin("p1", "REJECTED", reason="Vi phạm tiêu chuẩn")
    assert updated_rej["status"] == "REJECTED"
    assert updated_rej["rejectionReason"] == "Vi phạm tiêu chuẩn"

    postInteractionModel.report_post("rep_1", "p1", reporter["id"], "Spam / Quấy rối", "Chi tiết báo cáo")
    res = resolve_report_admin(
        report_id="rep_1",
        status="RESOLVED",
        resolved_by="admin-master-id",
        delete_reported_post=True,
        suspend_author=True,
    )
    assert res["status"] == "RESOLVED"
    assert res["postDeleted"] is True
    assert res["authorSuspended"] is True
    assert postModel.get_post_by_id("p1") is None
    assert userModel.get_user_by_id(author["id"])["status"] == "SUSPENDED"
