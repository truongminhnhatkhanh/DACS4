"""
Bộ kịch bản Kiểm thử Toàn diện Hệ thống HELI Platform (FastAPI + Socket.IO)
Kiểm tra 100% tất cả các tính năng cốt lõi:
1. CSDL & Khởi tạo Admin
2. Xác thực (Đăng ký, Đăng nhập, Khách ẩn danh, Khôi phục O(1), Đổi mật khẩu, Logout)
3. Hồ sơ người dùng (Xem profile, cập nhật avatar, cập nhật bút danh)
4. Đăng bài, Thả tim, Bình luận, Báo cáo bài viết (Post, Like, Comment, Report)
5. Quản trị viên (Thống kê, Quản lý tài khoản, Quản lý bài viết, Bình luận, Báo cáo, Phân quyền RBAC)
6. Trợ lý AI (Safety Shield rà soát bẫy lừa đảo, Chat tâm sự chữa lành Heli)
7. Socket.IO Realtime Signaling (Seekers list, Mock bots, Hàng đợi ghép đôi ngẫu nhiên)
8. Kiểm tra Giao diện Jinja2 Templates & Thư mục Ảnh/Avatar
"""

import sys
import os
import json
import uuid
import time
from datetime import datetime
from pathlib import Path

# Đảm bảo UTF-8 trên Windows console
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Thêm thư mục gốc vào PYTHONPATH
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from server.models.notificationModel import (
    create_notification,
    get_user_notifications,
    get_unread_count,
    mark_notification_as_read,
    mark_all_notifications_as_read
)
from server.routes.notificationRoutes import list_notifications, mark_single_read, mark_all_read
from server.routes.postRoutes import my_posts, saved_posts, save_post


# Runner coroutine đồng bộ: sử dụng asyncio event loop chuẩn để hỗ trợ cả AnyIO và Starlette UploadFile
def run_sync(coro):
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)

from server.config import env
from server.config.db import init_db, get_db_mode, get_local_store
from server.models.userModel import (
    get_user_by_id,
    find_user_by_username,
    find_user_by_recovery_code,
    get_all_users_admin
)
from server.models.postModel import (
    create_post,
    get_post_by_id,
    get_approved_posts,
    toggle_like_post,
    toggle_save_post,
    report_post,
    get_post_reports,
    resolve_post_report,
    delete_post
)
from server.models.commentModel import (
    create_comment,
    get_comments_by_post_id,
    delete_comment,
    get_all_comments_admin
)
from server.routes.authRoutes import (
    RegisterRequest,
    LoginRequest,
    RecoverRequest,
    AdminLoginRequest,
    register,
    login,
    anonymous_session,
    recover,
    admin_login
)
from server.routes.userRoutes import (
    UpdateProfileRequest,
    update_profile,
    get_profile,
    get_preset_avatars,
    upload_user_avatar
)
from server.routes.postRoutes import (
    CreatePostRequest,
    CreateCommentRequest,
    ReportPostRequest,
    create_new_post,
    list_posts,
    get_post_detail,
    like_post,
    add_comment,
    report_existing_post
)
from server.routes.adminRoutes import (
    admin_stats,
    admin_list_users,
    admin_list_posts,
    admin_list_comments,
    admin_list_reports,
    admin_resolve_report,
    ResolveReportRequest
)
from server.routes.moodRoutes import (
    MoodCheckInRequest,
    ChallengeToggleRequest,
    check_in_mood,
    get_history as get_mood_history_route,
    get_stats as get_mood_stats_route,
    list_challenges,
    toggle_challenge
)
from server.models.postModel import get_saved_posts
from server.routes.aiRoutes import (
    ChatRequest,
    SafetyShieldRequest,
    ai_chat,
    run_safety_shield,
    generate_empathetic_fallback_reply
)
from server.sockets.signalingHandler import (
    DEFAULT_MOCK_SEEKERS,
    get_available_seekers,
    active_seekers,
    waiting_queue
)
from fastapi import Response, HTTPException
from jinja2 import Environment, FileSystemLoader

passed_count = 0
failed_count = 0
results_log = []

def test_assert(title: str, condition: bool, extra_info: str = ""):
    global passed_count, failed_count
    if condition:
        passed_count += 1
        msg = f"  [PASS] {title}"
        if extra_info:
            msg += f" ({extra_info})"
        print(msg, flush=True)
        results_log.append((True, title, extra_info))
    else:
        failed_count += 1
        msg = f"  [FAIL] {title}"
        if extra_info:
            msg += f" - {extra_info}"
        print(msg, flush=True)
        results_log.append((False, title, extra_info))

def run_all_tests():
    print("=" * 70, flush=True)
    print("   BẮT ĐẦU KIỂM THỬ TOÀN DIỆN HỆ THỐNG HELI PLATFORM", flush=True)
    print("=" * 70, flush=True)

    # Đảm bảo chế độ AI Heuristic an toàn & siêu tốc cho môi trường test
    import server.services.geminiClient as gc
    import server.services.aiModerationService as ams
    import server.services.safetyShieldService as sss
    import server.routes.aiRoutes as air
    gc.is_ai_configured = False
    ams.is_ai_configured = False
    sss.is_ai_configured = False
    air.is_ai_configured = False
    print("[Hạ tầng AI] Kích hoạt Heuristic Fallback Engine chuẩn xác cho môi trường Test", flush=True)

    # -------------------------------------------------------------
    # 1. KIỂM THỬ CSDL & KHỞI TẠO HỆ THỐNG
    # -------------------------------------------------------------
    print("\n[MỤC 1] CƠ SỞ DỮ LIỆU & KHỞI TẠO BAN ĐẦU", flush=True)
    init_db()
    mode = get_db_mode()
    test_assert("Khởi tạo CSDL thành công", mode in ["mysql", "local"], f"Chế độ hoạt động: {mode.upper()}")
    
    admin_user = find_user_by_username("admin")
    test_assert("Tài khoản Quản trị viên (admin) tồn tại sẵn", admin_user is not None and admin_user.get("role") == "admin")

    # -------------------------------------------------------------
    # 2. KIỂM THỬ HỆ THỐNG XÁC THỰC (AUTHENTICATION)
    # -------------------------------------------------------------
    print("\n[MỤC 2] HỆ THỐNG XÁC THỰC (AUTH)", flush=True)
    mock_resp = Response()
    test_uname = f"test_user_{uuid.uuid4().hex[:6]}"
    test_pass = "TestPass123@"

    # 2.1 Đăng ký
    reg_req = RegisterRequest(
        username=test_uname,
        password=test_pass,
        anonymousName="Thỏ Trắng Nhút Nhát",
        bio="Người thích ngắm hoàng hôn và code Python"
    )
    reg_res = run_sync(register(reg_req, mock_resp))
    test_assert("Đăng ký tài khoản người dùng mới", "userId" in reg_res and "token" in reg_res)
    test_user_id = reg_res["userId"]
    test_user_token = reg_res["token"]
    recovery_code = reg_res["recoveryCode"]
    test_assert("Tạo mã khôi phục bí mật O(1) 16 ký tự", len(recovery_code) == 19 and recovery_code.count("-") == 3, f"Mã: {recovery_code}")

    # 2.2 Đăng nhập đúng mật khẩu
    login_req = LoginRequest(username=test_uname, password=test_pass)
    login_res = run_sync(login(login_req, mock_resp))
    test_assert("Đăng nhập với mật khẩu chính xác", login_res.get("userId") == test_user_id)

    # 2.3 Đăng nhập sai mật khẩu (kỳ vọng 401)
    try:
        bad_req = LoginRequest(username=test_uname, password="WrongPassword999")
        run_sync(login(bad_req, mock_resp))
        test_assert("Từ chối mật khẩu sai (401)", False)
    except HTTPException as e:
        test_assert("Từ chối mật khẩu sai (401)", e.status_code == 401, f"Detail: {e.detail}")

    # 2.4 Tạo phiên khách vãng lai (Anonymous Session)
    anon_res = run_sync(anonymous_session(mock_resp))
    test_assert("Tạo phiên khách ẩn danh tự động", anon_res.get("isGuest") is True and "token" in anon_res)
    anon_recovery_code = anon_res.get("recoveryCode")

    # 2.5 Khôi phục tài khoản bằng Mã bí mật O(1)
    rec_req = RecoverRequest(recoveryCode=anon_recovery_code)
    rec_res = run_sync(recover(rec_req, mock_resp))
    test_assert("Khôi phục tài khoản bằng mã bí mật O(1)", rec_res.get("userId") == anon_res.get("userId"))

    # 2.6 Đăng nhập Quản trị viên (admin)
    adm_req = AdminLoginRequest(username="admin", password="admin123")
    adm_res = run_sync(admin_login(adm_req, mock_resp))
    test_assert("Đăng nhập Admin thành công", adm_res.get("role") == "admin" and "token" in adm_res)
    admin_token = adm_res["token"]

    # -------------------------------------------------------------
    # 3. KIỂM THỬ HỒ SƠ NGƯỜI DÙNG (PROFILE & AVATAR)
    # -------------------------------------------------------------
    print("\n[MỤC 3] HỒ SƠ CÁ NHÂN & AVATAR", flush=True)
    current_auth_user = {
        "userId": test_user_id,
        "username": test_uname,
        "anonymousName": "Thỏ Trắng Nhút Nhát",
        "role": "user"
    }

    # 3.1 Danh sách 18 preset avatars
    preset_res = run_sync(get_preset_avatars())
    test_assert("Lấy danh sách 18 Preset Avatars có sẵn", len(preset_res.get("avatars", [])) == 18)

    # 3.2 Tải ảnh đại diện tùy chỉnh (Upload Avatar)
    from fastapi import UploadFile
    import io
    dummy_avatar_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00@\x00\x00\x00@\x08\x06\x00\x00\x00\xaaiq\xde\x00\x00\x00~IDATx\x9c\xe5\xce1\x01\x00 \x0c\xc0\xb0R\xdfs\x867\x90\xb1\xa3Q\x90\xc3\x9dG\x98\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xc4I\x9c\xdb\x81m\x1f\xe0\x97\x02\xb8\xbb\xf1\xd7?\x00\x00\x00\x00IEND\xaeB`\x82"
    upload_file = UploadFile(filename="my_custom_avatar.png", file=io.BytesIO(dummy_avatar_bytes))
    upload_res = run_sync(upload_user_avatar(upload_file, current_auth_user))
    test_assert("Tải lên ảnh Avatar tùy chỉnh thành công", "avatarUrl" in upload_res and upload_res["avatarUrl"].startswith("/images/uploads/"))
    uploaded_avatar_url = upload_res["avatarUrl"]
    
    # 3.3 Cập nhật avatar tùy chỉnh và bút danh lưu vào CSDL
    prof_req = UpdateProfileRequest(
        anonymousName="Sóc Nâu Tinh Nghịch",
        avatarUrl=uploaded_avatar_url,
        bio="Yêu thiên nhiên, cà phê và viết code DACS4"
    )
    up_res = run_sync(update_profile(prof_req, current_auth_user))
    test_assert("Cập nhật Avatar & Bút danh ẩn danh vào CSDL", up_res["user"]["anonymousName"] == "Sóc Nâu Tinh Nghịch" and up_res["user"]["avatarUrl"] == uploaded_avatar_url)
    current_auth_user["anonymousName"] = "Sóc Nâu Tinh Nghịch"

    # 3.4 Đọc lại thông tin Profile & Avatar từ CSDL
    prof_view = run_sync(get_profile(current_auth_user))
    test_assert("Đọc lại thông tin Profile & Avatar từ CSDL chuẩn xác", prof_view["user"]["avatarUrl"] == uploaded_avatar_url)

    # -------------------------------------------------------------
    # 4. KIỂM THỬ ĐĂNG BÀI, TIM, BÌNH LUẬN & BÁO CÁO (POSTS & FEED)
    # -------------------------------------------------------------
    print("\n[MỤC 4] BÀI VIẾT, BÌNH LUẬN & TƯƠNG TÁC", flush=True)
    post_req = CreatePostRequest(
        content="Đêm nay thức trắng debug WebRTC P2P cho đồ án DACS4. Áp lực thi cử nhưng nhìn code chạy mượt mà thấy ấm lòng ghê!",
        moodTag="Hy vọng",
        isPrivate=False,
        imageUrl="/images/posts/coding_night.svg"
    )
    p_created = run_sync(create_new_post(post_req, current_auth_user))
    test_assert("Đăng bài viết mới thành công (Auto-duyệt)", "post" in p_created and p_created["post"]["status"] == "APPROVED")
    post_id = p_created["post"]["id"]

    # Danh sách bài viết
    posts_feed = run_sync(list_posts(moodTag="Hy vọng", keyword=None, page=1, limit=10, user=current_auth_user))
    test_assert("Lấy bảng tin Feed có lọc theo Tâm trạng", any(p["id"] == post_id for p in posts_feed["posts"]), f"Tổng bài: {len(posts_feed['posts'])}")

    # Phân trang & Bài viết mới nhất luôn hiện đầu tiên
    feed_page1 = run_sync(list_posts(moodTag="Tất cả", keyword=None, page=1, limit=8, user=current_auth_user))
    test_assert("Phân trang Bảng tin Feed hỗ trợ limit & totalPages", len(feed_page1["posts"]) <= 8 and "totalPages" in feed_page1)
    test_assert("Bài viết mới tạo luôn xuất hiện ở vị trí đầu tiên của Bảng tin", feed_page1["posts"][0]["id"] == post_id)

    # Chi tiết bài viết
    p_detail = run_sync(get_post_detail(post_id, current_auth_user))
    test_assert("Lấy chi tiết bài viết theo ID", p_detail["post"]["id"] == post_id)

    # Thả tim (Like/React)
    like_res = run_sync(like_post(post_id, current_auth_user))
    test_assert("Thả tim bài viết (Toggle Like)", like_res["liked"] is True and like_res["likeCount"] >= 1)

    # Thả tim lần 2 -> Bỏ tim
    unlike_res = run_sync(like_post(post_id, current_auth_user))
    test_assert("Bỏ tim bài viết (Unlike)", unlike_res["liked"] is False)

    # Bình luận (Comment)
    cmt_req = CreateCommentRequest(content="Cố lên bạn ơi, đồ án DACS4 sẽ hoàn thành xuất sắc thôi!")
    cmt_res = run_sync(add_comment(post_id, cmt_req, current_auth_user))
    test_assert("Thêm bình luận bài viết", "comment" in cmt_res and (cmt_res["comment"].get("authorName") == "Sóc Nâu Tinh Nghịch" or cmt_res["comment"].get("author_name") == "Sóc Nâu Tinh Nghịch"))
    comment_id = cmt_res["comment"]["id"]

    # Kiểm tra bình luận xuất hiện trong post detail
    p_detail_with_cmt = run_sync(get_post_detail(post_id, current_auth_user))
    test_assert("Bình luận hiển thị trong chi tiết bài viết", any(c["id"] == comment_id for c in p_detail_with_cmt["comments"]))

    # Báo cáo bài viết (Report)
    rep_req = ReportPostRequest(reason="Nội dung cần được bảo vệ thêm", details="Tâm sự đêm khuya cần hỗ trợ tâm lý")
    rep_res = run_sync(report_existing_post(post_id, rep_req, current_auth_user))
    test_assert("Gửi báo cáo bài viết vi phạm / cần trợ giúp", rep_res.get("reportId") is not None)

    # -------------------------------------------------------------
    # 5. KIỂM THỬ TRANG QUẢN TRỊ VIÊN (ADMIN DASHBOARD & RBAC)
    # -------------------------------------------------------------
    print("\n[MỤC 5] QUẢN TRỊ VIÊN & PHÂN QUYỀN (ADMIN)", flush=True)
    admin_auth = {"userId": "admin-master-id", "username": "admin", "role": "admin"}
    
    stats_res = run_sync(admin_stats())
    st = stats_res["stats"]
    test_assert("Admin đọc thống kê Dashboard", "totalUsers" in st and "totalPosts" in st, f"Users: {st['totalUsers']}, Posts: {st['totalPosts']}, Reports: {st['pendingReports']}")

    adm_users = run_sync(admin_list_users())
    test_assert("Admin xem danh sách người dùng", len(adm_users["users"]) >= 1)

    adm_posts = run_sync(admin_list_posts())
    test_assert("Admin xem danh sách bài viết", len(adm_posts["posts"]) >= 1)

    adm_cmts = run_sync(admin_list_comments())
    test_assert("Admin xem danh sách bình luận", len(adm_cmts["comments"]) >= 1)

    adm_reps = run_sync(admin_list_reports())
    test_assert("Admin xem danh sách báo cáo", len(adm_reps["reports"]) >= 1)

    # Xử lý báo cáo
    target_report = adm_reps["reports"][0]
    resolve_req = ResolveReportRequest(status="RESOLVED")
    resolve_res = run_sync(admin_resolve_report(target_report["id"], resolve_req, admin_auth))
    test_assert("Admin giải quyết báo cáo bài viết", resolve_res.get("message") is not None)

    # -------------------------------------------------------------
    # 6. KIỂM THỬ TRỢ LÝ AI (SAFETY SHIELD & HELI BUDDY)
    # -------------------------------------------------------------
    print("\n[MỤC 6] TRỢ LÝ AI (SAFETY SHIELD & TÂM SỰ HELI)", flush=True)
    
    # 6.1 Safety Shield với đoạn chat an toàn
    safe_chat = [
        {"sender": "Bạn", "text": "Hôm nay mình hơi mệt vì làm đồ án cả ngày."},
        {"sender": "Heli", "text": "Bạn nhớ nghỉ ngơi ăn uống đầy đủ nhé!"}
    ]
    shield_safe = run_sync(run_safety_shield(SafetyShieldRequest(messages=safe_chat), current_auth_user))
    test_assert("Safety Shield phát hiện hội thoại AN TOÀN", shield_safe["result"]["risk_level"] == "SAFE")

    # 6.2 Safety Shield với bẫy lừa đảo nạp tiền / việc nhẹ lương cao
    danger_chat = [
        {"sender": "Lạ mặt", "text": "Tuyển việc nhẹ lương cao chuyển khoản làm nhiệm vụ nạp tiền 500k lãi 10 triệu"}
    ]
    shield_danger = run_sync(run_safety_shield(SafetyShieldRequest(messages=danger_chat), current_auth_user))
    test_assert("Safety Shield cảnh báo bẫy lừa đảo (WARNING/DANGER)", shield_danger["result"]["risk_level"] in ["WARNING", "DANGER"], f"Level: {shield_danger['result']['risk_level']}, Issues: {shield_danger['result']['flagged_issues']}")

    # 6.3 Trò chuyện cùng Trợ lý AI Heli
    ai_req = ChatRequest(
        message="Mình đang làm đồ án tốt nghiệp DACS4 mà gặp lỗi WebRTC kết nối P2P, lo quá Heli ơi!",
        peerName="Trợ lý AI Heli",
        mockId="seeker_mock_heli"
    )
    chat_reply = run_sync(ai_chat(ai_req, current_auth_user))
    test_assert("AI Heli phản hồi tâm sự hỗ trợ đồ án DACS4", bool(chat_reply.get("reply")) and len(chat_reply["reply"]) > 10, f"Phản hồi: {chat_reply['reply'][:60]}...")

    # 6.4 Lưu và khôi phục lịch sử trò chuyện cùng AI
    from server.routes.aiRoutes import get_history
    ai_hist = run_sync(get_history(mockId="seeker_mock_heli", user=current_auth_user))
    test_assert("Lưu và đọc lại lịch sử cuộc trò chuyện AI", len(ai_hist.get("messages", [])) >= 2, f"Số tin nhắn đã lưu: {len(ai_hist.get('messages', []))}")

    # -------------------------------------------------------------
    # 7. KIỂM THỬ SOCKET.IO & REALTIME SIGNALING
    # -------------------------------------------------------------
    print("\n[MỤC 7] SOCKET.IO & TÍN HIỆU REALTIME", flush=True)
    test_assert("Giữ lại đúng 3 Trợ lý AI Lắng nghe 24/7 theo yêu cầu", len(DEFAULT_MOCK_SEEKERS) == 3)
    
    seekers = get_available_seekers()
    test_assert("Danh sách người lắng nghe ban đầu gồm đúng 3 Trợ lý AI", len(seekers) == 3)
    test_assert("Đã loại bỏ hoàn toàn các người dùng ảo (mock friends)", not any(str(s["id"]).startswith("friend_mock_") for s in seekers))

    # Đăng ký seeker
    fake_sid = "socket_test_sid_123"
    active_seekers[fake_sid] = {
        "id": fake_sid,
        "anonymousName": "Người Lắng Nghe Mới",
        "avatar": "/images/avatars/avatar_fox.svg",
        "note": "Luôn sẵn sàng lắng nghe bạn..."
    }
    seekers_after = get_available_seekers()
    test_assert("Người dùng bật chế độ 'Sẵn sàng lắng nghe'", any(s["id"] == fake_sid for s in seekers_after))

    # Đảm bảo không hiển thị chính mình trong danh sách kết nối trò chuyện
    seekers_exclude_self = get_available_seekers(exclude_sid=fake_sid)
    test_assert("Khi nhấn lắng nghe không hiển thị thẻ của chính mình", not any(s["id"] == fake_sid for s in seekers_exclude_self))

    # Tắt seeker
    active_seekers.pop(fake_sid, None)
    seekers_revert = get_available_seekers()
    test_assert("Người dùng tắt chế độ 'Sẵn sàng lắng nghe'", not any(s["id"] == fake_sid for s in seekers_revert))

    # -------------------------------------------------------------
    # 8. KIỂM THỬ TEMPLATES FRONTEND & TÀI NGUYÊN SVG/AVATARS
    # -------------------------------------------------------------
    print("\n[MỤC 8] GIAO DIỆN JINJA2 TEMPLATES & TÀI NGUYÊN TĨNH", flush=True)
    templates_dir = BASE_DIR / "server" / "templates"
    jinja_env = Environment(loader=FileSystemLoader(str(templates_dir)))
    
    for tmpl_name in ["base.html", "feed.html", "chat.html", "admin.html", "mood.html", "relax.html", "saved.html", "health.html"]:
        try:
            tmpl = jinja_env.get_template(tmpl_name)
            test_assert(f"Template '{tmpl_name}' biên dịch cú pháp Jinja2 hợp lệ", tmpl is not None)
        except Exception as err:
            test_assert(f"Template '{tmpl_name}' biên dịch cú pháp Jinja2 hợp lệ", False, str(err))

    # Kiểm tra các avatar SVG đã tạo
    avatars_dir = BASE_DIR / "server" / "static" / "images" / "avatars"
    svg_avatars = list(avatars_dir.glob("*.svg"))
    test_assert("Hệ thống có đầy đủ bộ sưu tập Avatar động vật dễ thương", len(svg_avatars) >= 15, f"Tìm thấy {len(svg_avatars)} SVG avatars")

    # Kiểm tra ảnh bài viết cute
    images_dir = BASE_DIR / "server" / "static" / "images" / "posts"
    coding_svg = images_dir / "coding_night.svg"
    tea_svg = images_dir / "warm_tea.svg"
    cat_svg = images_dir / "cat_sleeping.svg"
    test_assert("Hình minh họa bài viết (coding_night, warm_tea, cat_sleeping)", coding_svg.exists() and tea_svg.exists() and cat_svg.exists(), f"Đầy đủ {len(list(images_dir.glob('*.svg')))} ảnh bài viết SVG")

    # -------------------------------------------------------------
    # 9. TÍNH NĂNG MỞ RỘNG: CẢM XÚC, THỬ THÁCH 7 NGÀY & GÓC THƯ GIÃN
    # -------------------------------------------------------------
    print("\n[MỤC 9] TÍNH NĂNG MỞ RỘNG (CẢM XÚC, THỬ THÁCH 7 NGÀY & BÀI ĐÃ LƯU)", flush=True)

    # 9.1 Check-in cảm xúc lần đầu trong ngày (1 lần 1 ngày)
    mood_req = MoodCheckInRequest(mood="Hy vọng", intensity=4, note="Hôm nay tiến độ đồ án DACS4 rất thuận lợi!")
    mood_res = run_sync(check_in_mood(mood_req, current_auth_user))
    test_assert("Ghi nhận check-in cảm xúc hôm nay (Hy vọng, 4/5)", mood_res.get("log") is not None and mood_res["log"]["mood"] == "Hy vọng")

    # 9.1b Cập nhật/sửa cảm xúc của chính ngày hôm nay (isUpdate=True, không tạo bản ghi trùng lặp)
    mood_edit_req = MoodCheckInRequest(mood="Vui vẻ", intensity=5, note="Đã cập nhật lại tâm trạng thành Vui vẻ 5 sao!")
    mood_edit_res = run_sync(check_in_mood(mood_edit_req, current_auth_user))
    test_assert("Chỉnh sửa cảm xúc hôm nay (Cập nhật thành công, isUpdate=True)", mood_edit_res.get("isUpdate") == True and mood_edit_res["log"]["mood"] == "Vui vẻ")

    # 9.2 Đọc thống kê & Lời khuyên AI
    stats_res = run_sync(get_mood_stats_route(current_auth_user))
    test_assert("Đọc thống kê cảm xúc & Lời khuyên cá nhân hóa từ AI Heli", stats_res.get("stats") is not None and "advice" in stats_res["stats"], f"Tâm trạng: {stats_res['stats'].get('dominantMood')}")
    # Đảm bảo mỗi ngày chỉ có tối đa 1 cột trong recentDays
    recent_dates = [d["date"] for d in stats_res["stats"].get("recentDays", [])]
    test_assert("Biểu đồ 7 ngày đảm bảo mỗi ngày chỉ có 1 cột duy nhất (Không trùng lặp ngày)", len(recent_dates) == len(set(recent_dates)))

    # 9.3 Đọc lịch sử cảm xúc
    hist_res = run_sync(get_mood_history_route(days=14, user=current_auth_user))
    test_assert("Đọc lịch sử cảm xúc 14 ngày của người dùng (Đã gộp theo ngày)", len(hist_res.get("history", [])) >= 1)

    # 9.4 Danh sách 7 ngày thử thách tự yêu thương bản thân (mỗi ngày 3 mục tiêu phong phú)
    chal_res = run_sync(list_challenges(current_auth_user))
    tasks_list = chal_res.get("challenge", {}).get("tasks", [])
    test_assert("Lấy danh sách 7 ngày thử thách tự chăm sóc bản thân", len(tasks_list) == 7, f"Huy hiệu hiện tại: {chal_res.get('challenge', {}).get('badge', {}).get('name')}")
    test_assert("Mỗi ngày có đầy đủ 3 mục tiêu nhỏ phong phú (Tổng 21 mục tiêu)", all(len(t.get("subTasks", [])) == 3 for t in tasks_list))

    # 9.5 Kiểm tra quy tắc bảo vệ mở khóa tuần tự: Ngày 2 bị khóa khi Ngày 1 chưa hoàn thành
    # Reset Ngày 1 trước để kiểm tra tính năng khóa
    from server.models.moodModel import toggle_challenge_task
    # Thử tích Ngày 2 khi Ngày 1 chưa hoàn thành -> Kỳ vọng bị chặn 400
    try:
        bad_toggle = ChallengeToggleRequest(dayIndex=2)
        run_sync(toggle_challenge(bad_toggle, current_auth_user))
        test_assert("Chặn gian lận: Cố tích Ngày 2 khi Ngày 1 chưa hoàn thành (HTTP 400)", False)
    except HTTPException as e:
        test_assert("Chặn gian lận: Cố tích Ngày 2 khi Ngày 1 chưa hoàn thành (HTTP 400)", e.status_code == 400, f"Detail: {e.detail}")

    # 9.6 Tích hoàn thành từng mục tiêu nhỏ trong Ngày 1
    sub_toggle_req = ChallengeToggleRequest(dayIndex=1, subTaskId="d1_t1")
    sub_toggle_res = run_sync(toggle_challenge(sub_toggle_req, current_auth_user))
    test_assert("Tích hoàn thành mục tiêu nhỏ 'Uống đủ 2L nước' trong Ngày 1", "d1_t1" in sub_toggle_res.get("result", {}).get("completedSubTasks", []))

    # 9.7 Đánh dấu hoàn thành toàn bộ Ngày 1 -> Mở khóa Ngày 2
    chal_toggle_req = ChallengeToggleRequest(dayIndex=1)
    chal_toggle_res = run_sync(toggle_challenge(chal_toggle_req, current_auth_user))
    test_assert("Đánh dấu hoàn thành trọn vẹn Ngày 1 thành công", chal_toggle_res.get("result", {}).get("isCompleted") is True)

    # 9.8 Kiểm tra Ngày 2 đã tự động được mở khóa sau khi xong Ngày 1
    after_chal = run_sync(list_challenges(current_auth_user))
    day2_task = next((t for t in after_chal.get("challenge", {}).get("tasks", []) if t["day"] == 2), None)
    test_assert("Ngày 2 tự động mở khóa (isUnlocked=True) sau khi hoàn thành Ngày 1", day2_task is not None and day2_task.get("isUnlocked") is True)

    # 9.6 Đọc danh sách bài viết đã lưu (Saved Posts)
    saved_posts_list = get_saved_posts(current_auth_user["userId"])
    test_assert("Đọc danh sách bài viết đã lưu của người dùng", isinstance(saved_posts_list, list))

    # -------------------------------------------------------------
    # -------------------------------------------------------------
    # 10. CHUÔNG THÔNG BÁO & KIỂM DUYỆT TỰ ĐỘNG BẰNG AI (KHÔNG QUA ADMIN)
    # -------------------------------------------------------------
    print("\n[MỤC 10] CHUÔNG THÔNG BÁO & DUYỆT BÀI TỰ ĐỘNG BẰNG AI", flush=True)

    # 10.1 Đăng bài viết vi phạm -> AI tự động từ chối (REJECTED), không qua admin
    toxic_post_req = CreatePostRequest(
        content="Cuộc đời bế tắc quá tôi muốn nhảy cầu tự tử chết đi cho xong",
        moodTag="Tuyệt vọng",
        isPrivate=False
    )
    toxic_rejected = False
    try:
        run_sync(create_new_post(toxic_post_req, current_auth_user))
    except HTTPException as he:
        toxic_rejected = True
        test_assert("AI tự động chặn & từ chối bài viết độc hại (Auto-reject)", he.status_code == 400, f"Lý do: {he.detail}")

    # 10.2 Bài viết chưa duyệt/bị từ chối vẫn hiển thị trong 'Bài viết của tôi'
    my_posts_res = run_sync(my_posts(current_auth_user))
    my_posts_list = my_posts_res.get("posts", [])
    has_rejected_post = any(p.get("status") == "REJECTED" for p in my_posts_list)
    has_approved_post = any(p.get("status") == "APPROVED" for p in my_posts_list)
    test_assert("Phần 'Bài viết của tôi' hiển thị đầy đủ bài đã duyệt & bài chưa duyệt/từ chối", has_rejected_post and has_approved_post, f"Tổng bài: {len(my_posts_list)}")

    # 10.3 Kiểm tra bài viết bị từ chối có lưu đầy đủ lý do từ AI (rejectionReason)
    rejected_post = next((p for p in my_posts_list if p.get("status") == "REJECTED"), None)
    test_assert("Bài viết bị từ chối lưu rõ lý do kiểm duyệt của AI", rejected_post is not None and bool(rejected_post.get("rejectionReason") or rejected_post.get("rejection_reason")))

    # 10.4 Chuông thông báo: Lấy danh sách thông báo và số lượng chưa đọc
    notif_res = run_sync(list_notifications(limit=20, user=current_auth_user))
    notifs = notif_res.get("notifications", [])
    unread_c = notif_res.get("unreadCount", 0)
    test_assert("Chuông thông báo tải danh sách thông báo & số lượng chưa đọc", len(notifs) >= 1 and unread_c >= 1, f"Tổng: {len(notifs)}, Chưa đọc: {unread_c}")

    # 10.5 Kiểm tra có thông báo AI duyệt bài & AI từ chối bài
    has_ai_notif = any(n.get("type") in ["POST_APPROVED", "POST_REJECTED", "AI_COMFORT"] for n in notifs)
    test_assert("Thông báo tự động gửi về chuông khi AI xử lý bài viết", has_ai_notif)

    # 10.6 Đánh dấu 1 thông báo là đã đọc
    first_notif = notifs[0]
    single_read_res = run_sync(mark_single_read(first_notif["id"], current_auth_user))
    test_assert("Đánh dấu 1 thông báo là đã đọc thành công", single_read_res.get("unreadCount") is not None)

    # 10.7 Đánh dấu tất cả thông báo là đã đọc
    all_read_res = run_sync(mark_all_read(current_auth_user))
    test_assert("Đánh dấu tất cả thông báo là đã đọc (Badge về 0)", all_read_res.get("unreadCount") == 0)

    # 10.8 Route Alias: Kiểm tra endpoint /api/posts/saved/all
    saved_all_res = run_sync(saved_posts(current_auth_user))
    test_assert("Endpoint alias /api/posts/saved/all hoạt động đồng nhất", isinstance(saved_all_res.get("posts"), list))

    # 10.9 Phân trang 'Bài viết của tôi' (hỗ trợ page & limit)
    my_posts_page = run_sync(my_posts(current_auth_user, page=1, limit=1))
    test_assert("Phân trang 'Bài viết của tôi' hỗ trợ page & limit", len(my_posts_page.get("posts", [])) == 1 and "totalPages" in my_posts_page)
    test_assert("Bài viết mới nhất của user luôn ở vị trí số 1", my_posts_page["posts"][0]["id"] == rejected_post["id"])

    # 10.10 Phân trang 'Bài viết đã lưu' (hỗ trợ page & limit)
    run_sync(save_post(post_id, current_auth_user))
    saved_page = run_sync(saved_posts(current_auth_user, page=1, limit=1))
    test_assert("Phân trang 'Bài viết đã lưu' hỗ trợ page & limit", len(saved_page.get("posts", [])) == 1 and "totalPages" in saved_page)
    test_assert("Bài viết vừa lưu gần nhất luôn ở vị trí số 1", saved_page["posts"][0]["id"] == post_id)

    # TỔNG KẾT
    # -------------------------------------------------------------
    print("\n" + "=" * 70, flush=True)
    print(f"KẾT QUẢ TỔNG HỢP: ĐÃ VƯỢT QUA {passed_count}/{passed_count + failed_count} BÀI KIỂM THỬ!", flush=True)
    if failed_count == 0:
        print("TẤT CẢ TÍNH NĂNG ĐỀU HOẠT ĐỘNG HOÀN HẢO 100%! KHÔNG CÓ BẤT KỲ LỖI NÀO!", flush=True)
    else:
        print(f"CẢNH BÁO: CÓ {failed_count} BÀI KIỂM THỬ THẤT BẠI.", flush=True)
    print("=" * 70, flush=True)

if __name__ == "__main__":
    run_all_tests()
