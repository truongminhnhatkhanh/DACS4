from pathlib import Path
from server.config import db
from server.models.adminInspectorModel import resolve_report_admin
from server.models.postInteractionModel import get_post_reports, report_p2p_chat, report_post
from server.models.postModel import create_post, get_post_by_id, update_post_status
from server.models.userModel import create_user, get_user_by_id


def _setup_local(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "LOCAL_STORE_FILE", tmp_path / "store.json")
    monkeypatch.setattr(db, "db_mode", "local")
    db.save_local_store(dict(db.INITIAL_LOCAL_STORE))


def test_post_stores_ai_category_and_severity(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u1", "An 1", username="u1_user")
    p = create_post("p1", "u1", "Áp lực", "Mình hơi mệt", status="APPROVED", ai_category="SAFE", ai_severity="LOW")
    assert p["aiCategory"] == "SAFE"
    assert p["aiSeverity"] == "LOW"
    fetched = get_post_by_id("p1")
    assert fetched["aiCategory"] == "SAFE"


def test_p2p_report_roundtrip_and_admin_suspend(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u_rep", "Nạn Nhân", username="victim")
    create_user("u_bad", "Kẻ Xấu", username="badpeer")

    rep = report_p2p_chat(
        report_id="rep_p2p_1",
        reporter_id="u_rep",
        target_user_id="u_bad",
        reason="Lừa đảo chuyển tiền qua P2P",
        evidence_snapshot="[11:00] Kẻ Xấu: chuyển khoản 500k làm nhiệm vụ",
        details="Nhắn trong phòng P2P Direct",
    )
    assert rep["reportType"] == "P2P_CHAT"
    assert rep["postId"] is None
    assert rep["targetUserId"] == "u_bad"

    all_reps = get_post_reports()
    row = next(r for r in all_reps if r["id"] == "rep_p2p_1")
    assert row["reportType"] == "P2P_CHAT"
    assert row["author_name"] == "Kẻ Xấu"
    assert "500k" in row["post_content"]

    resolved = resolve_report_admin("rep_p2p_1", "RESOLVED", suspend_author=True)
    assert resolved["authorId"] == "u_bad"
    assert resolved["authorSuspended"] is True
    assert get_user_by_id("u_bad")["status"] == "SUSPENDED"


def test_p2p_report_admin_immunity_and_mysql_ddl_parity(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u_rep2", "Nạn Nhân 2", username="victim2")
    create_user("u_adm", "Admin Clone", username="adm_peer", role="admin")
    report_p2p_chat("rep_p2p_adm", "u_rep2", "u_adm", "Thử khóa admin", "bằng chứng")
    res = resolve_report_admin("rep_p2p_adm", "RESOLVED", suspend_author=True)
    assert res["authorSuspended"] is False
    assert get_user_by_id("u_adm")["status"] == "ACTIVE"

    ddl = Path("database.sql").read_text(encoding="utf-8")
    db_src = Path("server/config/db.py").read_text(encoding="utf-8")
    for col in ("aiCategory", "aiSeverity", "reportType", "targetUserId"):
        assert col in ddl and col in db_src


def test_update_post_status_preserves_and_updates_ai_telemetry(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u2", "An 2", username="u2_user")
    create_post("p2", "u2", "Lo âu", "Nội dung test", status="PENDING", ai_category="SAFE", ai_severity="LOW")
    update_post_status("p2", "APPROVED", None)
    fetched = get_post_by_id("p2")
    assert fetched["status"] == "APPROVED"
    assert fetched["aiCategory"] == "SAFE"
    assert fetched["aiSeverity"] == "LOW"

    update_post_status("p2", "REJECTED", "Từ khóa nhạy cảm", ai_category="TOXIC", ai_severity="HIGH")
    fetched2 = get_post_by_id("p2")
    assert fetched2["status"] == "REJECTED"
    assert fetched2["aiCategory"] == "TOXIC"
    assert fetched2["aiSeverity"] == "HIGH"


def test_post_report_and_mysql_query_shapes(tmp_path, monkeypatch):
    _setup_local(tmp_path, monkeypatch)
    create_user("u_auth", "Tác Giả", username="auth_u")
    create_user("u_rep3", "Người Báo", username="rep3_u")
    create_post("p3", "u_auth", "Hy vọng", "Bài viết mẫu", status="APPROVED")
    post_rep = report_post("rep_post_1", "p3", "u_rep3", "Spam")
    assert post_rep["reportType"] == "POST"
    assert post_rep["targetUserId"] is None

    rows = get_post_reports(status="PENDING")
    row = next(r for r in rows if r["id"] == "rep_post_1")
    assert row["reportType"] == "POST"
    assert row["author_id"] == "u_auth"
    assert row["author_name"] == "Tác Giả"

    # Verify MySQL SQL statements & parameter counts without requiring a live MySQL instance
    executed = []

    class _FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, sql, params=None):
            executed.append((sql, params))

        def fetchone(self):
            return None

        def fetchall(self):
            return []

    class _FakeConn:
        def cursor(self):
            return _FakeCursor()

        def close(self):
            pass

    from server.models import postInteractionModel, postModel

    monkeypatch.setattr(postModel, "get_db_mode", lambda: "mysql")
    monkeypatch.setattr(postModel, "get_mysql_conn", lambda: _FakeConn())
    monkeypatch.setattr(postInteractionModel, "get_db_mode", lambda: "mysql")
    monkeypatch.setattr(postInteractionModel, "get_mysql_conn", lambda: _FakeConn())

    postModel.create_post("pm1", "u1", "Vui", "Test", ai_category="SAFE", ai_severity="LOW")
    postModel.update_post_status("pm1", "REJECTED", "Bad", ai_category="TOXIC", ai_severity="HIGH")
    postInteractionModel.report_p2p_chat("rpm1", "u1", "u2", "Scam", "msg", "details")
    postInteractionModel.get_post_reports(status="PENDING")

    assert any("aiCategory" in sql and "aiSeverity" in sql for sql, _ in executed)
    assert any("reportType" in sql and "targetUserId" in sql for sql, _ in executed)
    assert any("COALESCE(p.userId, r.targetUserId)" in sql for sql, _ in executed)

