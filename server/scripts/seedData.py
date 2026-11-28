"""
Script nạp dữ liệu phong phú (Rich Mock Dataset) cho hệ thống HELI Platform
Bao gồm:
- Users (100% Avatar SVG siêu dễ thương)
- Posts (Nhiều bài viết kèm hình ảnh minh họa ấm áp, chất lượng cao)
- Comments (Thảo luận đồng cảm & phản hồi từ Trợ lý AI Heli)
- AI Chat Sessions & Messages (Tâm sự chuyên sâu về code đồ án DACS4, WebRTC, HMAC-SHA256, áp lực lập trình)
- Safety Shield Logs & Reports
"""
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta
import bcrypt
import hmac
import hashlib

# Reconfigure utf-8
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

STORE_PATH = Path(__file__).resolve().parent.parent / "data" / "store.json"

def get_hash(text: str) -> str:
    return bcrypt.hashpw(text.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def get_hmac(code: str) -> str:
    cleaned = "".join(c for c in code if c.isalnum()).upper()
    secret = os.getenv("RECOVERY_SECRET", "heli_safe_p2p_super_secret_jwt_key_2026")
    return hmac.new(secret.encode("utf-8"), cleaned.encode("utf-8"), hashlib.sha256).hexdigest()

now = datetime.now(timezone.utc)
def hours_ago(h: float) -> str:
    return (now - timedelta(hours=h)).isoformat().replace("+00:00", "Z")
def days_ago(d: float) -> str:
    return (now - timedelta(days=d)).isoformat().replace("+00:00", "Z")

def seed_rich_data():
    print(f"Bắt đầu nạp dữ liệu phong phú vào {STORE_PATH}...")

    admin_pw = get_hash("admin123")
    user_pw = get_hash("123456")

    # ================= 1. USERS (100% CUTE SVG AVATARS) =================
    users_seed = [
        {
            "id": "admin-master-id",
            "username": "admin",
            "anonymous_name": "Quản trị viên (Heli Admin)",
            "avatar_url": "/images/avatars/avatar_fox.svg",
            "bio": "Quản trị viên và người điều hành hệ sinh thái HELI Platform.",
            "recovery_email": "admin@heli.vku.udn.vn",
            "recovery_token_hash": get_hmac("HELI-ADMN-2026-SAFE"),
            "recovery_code_hash": None,
            "password_hash": admin_pw,
            "role": "admin",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(0.2),
            "created_at": days_ago(60)
        },
        {
            "id": "demo-user-id-01",
            "username": "demouser",
            "anonymous_name": "Ánh Trăng",
            "avatar_url": "/images/avatars/avatar_moon.svg",
            "bio": "Thích ngắm trăng khuya, nghe nhạc lofi và viết code Python.",
            "recovery_email": "demo@vku.udn.vn",
            "recovery_token_hash": get_hmac("DEMO-USER-2026-CODE"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(0.5),
            "created_at": days_ago(45)
        },
        {
            "id": "usr-minhanh",
            "username": "minhanh",
            "anonymous_name": "Mầm Cây Nhỏ",
            "avatar_url": "/images/avatars/avatar_plant.svg",
            "bio": "Sinh viên năm 3 ngành CNTT VKU, luôn cố gắng mỗi ngày một chút.",
            "recovery_email": "minhanh@vku.udn.vn",
            "recovery_token_hash": get_hmac("MINH-ANH-SAFE-2026"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(1),
            "created_at": days_ago(30)
        },
        {
            "id": "usr-hoangnam",
            "username": "hoangnam",
            "anonymous_name": "Tách Cà Phê Đêm",
            "avatar_url": "/images/avatars/avatar_coffee.svg",
            "bio": "Cú đêm lập trình viên, yêu thích kiến trúc mạng P2P và Socket.",
            "recovery_email": "hoangnam@vku.udn.vn",
            "recovery_token_hash": get_hmac("HOANG-NAM-RECV-2026"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(2),
            "created_at": days_ago(28)
        },
        {
            "id": "usr-thuyduong",
            "username": "thuyduong",
            "anonymous_name": "Cá Voi Lẻ Loi",
            "avatar_url": "/images/avatars/avatar_whale.svg",
            "bio": "Tần số 52Hz đang tìm kiếm sự đồng điệu giữa cuộc sống bộn bề.",
            "recovery_email": "thuyduong@gmail.com",
            "recovery_token_hash": get_hmac("THUY-DUONG-SAFE-99"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(3),
            "created_at": days_ago(25)
        },
        {
            "id": "usr-quanghuy",
            "username": "quanghuy",
            "anonymous_name": "Chú Cún Corgi",
            "avatar_url": "/images/avatars/avatar_corgi.svg",
            "bio": "Thích đọc sách và đi dạo bên bờ biển Mỹ Khê lúc hoàng hôn.",
            "recovery_email": "quanghuy@vku.udn.vn",
            "recovery_token_hash": get_hmac("QUANG-HUY-RECV-88"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(4),
            "created_at": days_ago(22)
        },
        {
            "id": "usr-baongoc",
            "username": "baongoc",
            "anonymous_name": "Thỏ Ngọc Đáng Yêu",
            "avatar_url": "/images/avatars/avatar_rabbit.svg",
            "bio": "Học cách yêu thương bản thân nhiều hơn mỗi ngày.",
            "recovery_email": "baongoc@gmail.com",
            "recovery_token_hash": get_hmac("BAO-NGOC-STAR-77"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(5),
            "created_at": days_ago(20)
        },
        {
            "id": "usr-phuonglinh",
            "username": "phuonglinh",
            "anonymous_name": "Mèo Lười Sưởi Nắng",
            "avatar_url": "/images/avatars/avatar_cat.svg",
            "bio": "Yêu mèo, thích ngủ nướng và uống trà hoa cúc thơm ngát.",
            "recovery_email": "phuonglinh@vku.udn.vn",
            "recovery_token_hash": get_hmac("PHUONG-LINH-CAT-66"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(6),
            "created_at": days_ago(18)
        },
        {
            "id": "usr-tuananh",
            "username": "tuananh",
            "anonymous_name": "Chim Nhỏ Hót Mừng",
            "avatar_url": "/images/avatars/avatar_bird.svg",
            "bio": "Đang tập đàn guitar và học cách lắng nghe người khác.",
            "recovery_email": "tuananh@gmail.com",
            "recovery_token_hash": get_hmac("TUAN-ANH-BIRD-55"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(8),
            "created_at": days_ago(15)
        },
        {
            "id": "usr-thaonguyen",
            "username": "thaonguyen",
            "anonymous_name": "Gấu Trúc Dễ Thương",
            "avatar_url": "/images/avatars/avatar_panda.svg",
            "bio": "Dù bước đi chậm rãi nhưng không bao giờ lùi bước.",
            "recovery_email": "thaonguyen@vku.udn.vn",
            "recovery_token_hash": get_hmac("THAO-NGUYEN-DOM-44"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(1),
            "created_at": days_ago(14)
        },
        {
            "id": "usr-ducmanh",
            "username": "ducmanh",
            "anonymous_name": "Khủng Long Xanh Tí Hon",
            "avatar_url": "/images/avatars/avatar_dino.svg",
            "bio": "Sống chậm lại để cảm nhận cuộc sống trọn vẹn hơn.",
            "recovery_email": "ducmanh@gmail.com",
            "recovery_token_hash": get_hmac("DUC-MANH-SONG-33"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(1.2),
            "created_at": days_ago(12)
        },
        {
            "id": "usr-khanhvan",
            "username": "khanhvan",
            "anonymous_name": "Chuột Hamster Béo",
            "avatar_url": "/images/avatars/avatar_hamster.svg",
            "bio": "Thích vẽ tranh và tìm niềm vui trong những điều giản dị.",
            "recovery_email": "khanhvan@vku.udn.vn",
            "recovery_token_hash": get_hmac("KHANH-VAN-HOA-22"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(1.5),
            "created_at": days_ago(10)
        },
        {
            "id": "usr-vietanh",
            "username": "vietanh",
            "anonymous_name": "Cánh Cụt Khăn Len",
            "avatar_url": "/images/avatars/avatar_penguin.svg",
            "bio": "Những ngày mưa thường làm lòng người dịu lại.",
            "recovery_email": "vietanh@gmail.com",
            "recovery_token_hash": get_hmac("VIET-ANH-MUA-11"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(2),
            "created_at": days_ago(9)
        },
        {
            "id": "usr-lanhuong",
            "username": "lanhuong",
            "anonymous_name": "Mặt Trời Tỏa Nắng",
            "avatar_url": "/images/avatars/avatar_sun.svg",
            "bio": "Ngày mai trời lại sáng, mọi khó khăn rồi sẽ qua thôi.",
            "recovery_email": "lanhuong@vku.udn.vn",
            "recovery_token_hash": get_hmac("LAN-HUONG-BINH-MINH"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(2.5),
            "created_at": days_ago(8)
        },
        {
            "id": "usr-thienan",
            "username": "thienan",
            "anonymous_name": "Gấu Nâu Ấm Áp",
            "avatar_url": "/images/avatars/avatar_bear.svg",
            "bio": "Nhẹ nhàng buông bỏ những điều không thuộc về mình.",
            "recovery_email": "thienan@gmail.com",
            "recovery_token_hash": get_hmac("THIEN-AN-LA-PHONG"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(3),
            "created_at": days_ago(7)
        },
        {
            "id": "usr-ngocmai",
            "username": "ngocmai",
            "anonymous_name": "Mây Trắng Bồng Bềnh",
            "avatar_url": "/images/avatars/avatar_cloud.svg",
            "bio": "Mỗi người là một vì sao lấp lánh theo cách riêng.",
            "recovery_email": "ngocmai@vku.udn.vn",
            "recovery_token_hash": get_hmac("NGOC-MAI-NGAN-HA"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(3.5),
            "created_at": days_ago(6)
        },
        {
            "id": "usr-hoanglong",
            "username": "hoanglong",
            "anonymous_name": "Vịt Con Vàng Xinh",
            "avatar_url": "/images/avatars/avatar_duck.svg",
            "bio": "Thắp lên một chút ấm áp giữa đêm đông lạnh giá.",
            "recovery_email": "hoanglong@gmail.com",
            "recovery_token_hash": get_hmac("HOANG-LONG-NGON-NEN"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(4),
            "created_at": days_ago(5)
        },
        {
            "id": "usr-thanhdat",
            "username": "thanhdat",
            "anonymous_name": "Ngôi Sao Hy Vọng",
            "avatar_url": "/images/avatars/avatar_star.svg",
            "bio": "Thả trôi những âu lo theo dòng nước êm đềm.",
            "recovery_email": "thanhdat@vku.udn.vn",
            "recovery_token_hash": get_hmac("THANH-DAT-THUYEN-GIAY"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": days_ago(4.5),
            "created_at": days_ago(4)
        },
        {
            "id": "guest-session-01",
            "username": None,
            "anonymous_name": "Lữ Khách 408",
            "avatar_url": "/images/avatars/avatar_plant.svg",
            "bio": "Khách ẩn danh ghé qua tìm chút thanh thản.",
            "recovery_email": None,
            "recovery_token_hash": get_hmac("GUEST-HELI-408-SAFE"),
            "recovery_code_hash": None,
            "password_hash": None,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": True,
            "last_login_at": hours_ago(1),
            "created_at": hours_ago(3)
        },
        {
            "id": "guest-session-02",
            "username": None,
            "anonymous_name": "Khách Đêm 712",
            "avatar_url": "/images/avatars/avatar_moon.svg",
            "bio": "Tạm dừng chân sau một ngày dài kiệt sức.",
            "recovery_email": None,
            "recovery_token_hash": get_hmac("GUEST-HELI-712-SAFE"),
            "recovery_code_hash": None,
            "password_hash": None,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": True,
            "last_login_at": hours_ago(2),
            "created_at": hours_ago(5)
        },
        {
            "id": "usr-spammer-bad",
            "username": "spammer99",
            "anonymous_name": "Kẻ Lừa Đảo Trái Phép",
            "avatar_url": "/images/avatars/avatar_cat.svg",
            "bio": "Tài khoản spam quảng cáo lừa đảo.",
            "recovery_email": "baduser@spam.com",
            "recovery_token_hash": get_hmac("SPAMMER-99-BAD-TOKEN"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "SUSPENDED",
            "is_guest": False,
            "last_login_at": days_ago(6),
            "created_at": days_ago(10)
        },
        {
            "id": "usr-anhtuan",
            "username": "tuanit",
            "anonymous_name": "Cánh Cụt Nhỏ",
            "avatar_url": "/images/avatars/avatar_penguin.svg",
            "bio": "Đam mê lập trình mạng P2P và các hệ thống phân tán hiệu năng cao.",
            "recovery_email": "tuanit@vku.udn.vn",
            "recovery_token_hash": get_hmac("TUAN-IT-SAFE-2026"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(1.5),
            "created_at": days_ago(12)
        },
        {
            "id": "usr-vietanh",
            "username": "vietanh99",
            "anonymous_name": "Mèo Con Lười Biếng",
            "avatar_url": "/images/avatars/avatar_cat.svg",
            "bio": "Chỉ muốn cuộn tròn ngủ một giấc 24 tiếng sau khi nộp đồ án tốt nghiệp.",
            "recovery_email": "vietanh@gmail.com",
            "recovery_token_hash": get_hmac("VIET-ANH-CAT-SAFE"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(2.5),
            "created_at": days_ago(14)
        },
        {
            "id": "usr-camtu",
            "username": "camtu",
            "anonymous_name": "Cún Corgi Vui Vẻ",
            "avatar_url": "/images/avatars/avatar_corgi.svg",
            "bio": "Cuộc đời ngắn lắm, buồn làm chi cho nhanh già! Luôn mỉm cười đón nhận ngày mới.",
            "recovery_email": "camtu@vku.udn.vn",
            "recovery_token_hash": get_hmac("CAM-TU-CORGI-2026"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(3.5),
            "created_at": days_ago(16)
        },
        {
            "id": "usr-duyhung",
            "username": "duyhung",
            "anonymous_name": "Gấu Trúc Dễ Thương",
            "avatar_url": "/images/avatars/avatar_panda.svg",
            "bio": "Từng bước kiên trì, không bỏ cuộc trước bất kỳ con bug khó nào.",
            "recovery_email": "duyhung@vku.udn.vn",
            "recovery_token_hash": get_hmac("DUY-HUNG-PANDA-88"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(4.5),
            "created_at": days_ago(18)
        },
        {
            "id": "usr-lanphuong",
            "username": "lanphuong",
            "anonymous_name": "Khủng Long Xanh",
            "avatar_url": "/images/avatars/avatar_dino.svg",
            "bio": "Thích nghe podcast tâm sự đêm khuya, vẽ tranh minh họa và yêu động vật.",
            "recovery_email": "lanphuong@gmail.com",
            "recovery_token_hash": get_hmac("LAN-PHUONG-DINO-99"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(5.5),
            "created_at": days_ago(21)
        },
        {
            "id": "usr-ducminh",
            "username": "ducminh",
            "anonymous_name": "Gấu Nâu Ấm Áp",
            "avatar_url": "/images/avatars/avatar_bear.svg",
            "bio": "Sinh viên năm cuối VKU, mong mọi người xung quanh luôn an yên và vững bước.",
            "recovery_email": "ducminh@vku.udn.vn",
            "recovery_token_hash": get_hmac("DUC-MINH-BEAR-2026"),
            "recovery_code_hash": None,
            "password_hash": user_pw,
            "role": "user",
            "status": "ACTIVE",
            "is_guest": False,
            "last_login_at": hours_ago(6.5),
            "created_at": days_ago(24)
        }
    ]

    # ================= 2. POSTS (NHIỀU BÀI VIẾT KÈM ẢNH ĐẸP) =================
    posts_seed = [
        {
            "id": "post-01",
            "user_id": "usr-minhanh",
            "mood_tag": "Kiệt sức",
            "content": "Tuần này deadline dồn dập quá mọi người ơi, vừa bảo vệ đồ án chuyên ngành DACS4 vừa đi làm ca tối đến 11h đêm. Ngồi ở trạm xe buýt tự nhiên nước mắt cứ ứa ra vì mệt mỏi... Có ai đang cùng tâm trạng không?",
            "image_url": "/images/posts/study_desk.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(1),
            "updated_at": hours_ago(1)
        },
        {
            "id": "post-02",
            "user_id": "usr-hoangnam",
            "mood_tag": "Bình yên",
            "content": "Tối nay Đà Nẵng trời trở gió nhẹ, pha một tách trà nóng, mở bài nhạc không lời quen thuộc và ngồi nhìn thành phố lên đèn từ ban công. Tự nhiên thấy lòng nhẹ nhõm lạ kỳ sau cả tuần chạy đua với code. Chúc mọi người ngủ ngon!",
            "image_url": "/images/posts/coffee_quiet.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(3),
            "updated_at": hours_ago(3)
        },
        {
            "id": "post-03",
            "user_id": "usr-thuyduong",
            "mood_tag": "Trống rỗng",
            "content": "Có những ngày thức dậy mà không biết mình đang sống vì điều gì. Đi học, đi làm, lướt điện thoại rồi đi ngủ. Xung quanh bạn bè ai cũng có định hướng rõ ràng, còn mình thì như người mất phương hướng giữa biển sương mù.",
            "image_url": "/images/posts/rain_night.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(5),
            "updated_at": hours_ago(5)
        },
        {
            "id": "post-04",
            "user_id": "usr-quanghuy",
            "mood_tag": "Hy vọng",
            "content": "Hôm nay mình nhận được email trúng tuyển thực tập sinh sau 8 lần bị từ chối từ các công ty khác! Lúc đọc thư mừng đến phát khóc luôn. Đúng là kiên trì không bao giờ là vô nghĩa cả. Cố lên nhé mọi người ơi!",
            "image_url": "/images/posts/sunflower.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(8),
            "updated_at": hours_ago(8)
        },
        {
            "id": "post-05",
            "user_id": "usr-baongoc",
            "mood_tag": "Lo âu",
            "content": "Đêm khuya ngồi một mình trong phòng debug lỗi WebRTC P2P trong đồ án Mạng máy tính. Cứ sửa xong lỗi SDP offer thì lại nghẽn ở ICE candidate. Tim đập nhanh, vừa lo vừa sợ không kịp hạn nộp bài...",
            "image_url": "/images/posts/coding_night.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(10),
            "updated_at": hours_ago(10)
        },
        {
            "id": "post-06",
            "user_id": "usr-phuonglinh",
            "mood_tag": "Biết ơn",
            "content": "Chiều nay đi làm về gặp cơn mưa rào bất chợt ở Ngũ Hành Sơn, xe bị chết máy. Đang loay hoay thì có hai chú chạy xe ba gác dừng lại dắt phụ vào tiệm sửa xe rồi còn cho mượn áo mưa nữa. Người miền Trung quê mình ấm áp đến lạ lùng ❤️.",
            "image_url": "/images/posts/sunset_bridge.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(14),
            "updated_at": hours_ago(14)
        },
        {
            "id": "post-07",
            "user_id": "usr-tuananh",
            "mood_tag": "Buồn bã",
            "content": "Tụi mình chính thức dừng lại sau 4 năm bên nhau từ những ngày đầu bước chân vào giảng đường VKU. Không cãi vã, chỉ là hai đứa nhận ra con đường tương lai không còn chung hướng nữa. Nhìn góc phòng trọ vắng vẻ mà nghẹn ngào.",
            "image_url": "/images/posts/cozy_room.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(18),
            "updated_at": hours_ago(18)
        },
        {
            "id": "post-08",
            "user_id": "usr-thaonguyen",
            "mood_tag": "Động lực",
            "content": "Tự pha một ấm trà hoa cúc nóng, ngồi viết nhật ký cảm xúc và đọc sách. Quyết định tắt thông báo điện thoại lúc 10h tối để cho não bộ được nghỉ ngơi thật sự. Sống chậm lại một nhịp.",
            "image_url": "/images/posts/warm_tea.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(22),
            "updated_at": hours_ago(22)
        },
        {
            "id": "post-09",
            "user_id": "usr-ducmanh",
            "mood_tag": "Bình yên",
            "content": "Ngắm chú mèo cưng cuộn tròn ngủ ngoan bên cửa sổ nắng ấm. Tự nhiên thấy mọi bộn bề lo toan ngoài kia đều dừng lại trước sự bình yên này.",
            "image_url": "/images/posts/cat_sleeping.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(1),
            "updated_at": days_ago(1)
        },
        {
            "id": "post-10",
            "user_id": "usr-khanhvan",
            "mood_tag": "Lo âu",
            "content": "Gia đình kỳ vọng vào mình nhiều quá, ai cũng nghĩ học IT ra trường là lương cao ngay. Mỗi lần ba mẹ gọi điện hỏi thăm lại thấy gánh nặng trên vai trĩu xuống. Sợ làm ba mẹ thất vọng nhưng mình cũng chỉ là người bình thường...",
            "image_url": "/images/posts/study_desk.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(1.5),
            "updated_at": days_ago(1.5)
        },
        {
            "id": "post-11",
            "user_id": "usr-vietanh",
            "mood_tag": "Biết ơn",
            "content": "Gửi lời cảm ơn chân thành đến người bạn cùng phòng KTX đã nấu cháo và mua thuốc giúp mình suốt 3 ngày sốt li bì vừa qua. Xa nhà mới thấy tình bạn quý giá đến nhường nào.",
            "image_url": "/images/posts/cozy_room.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(2),
            "updated_at": days_ago(2)
        },
        {
            "id": "post-12",
            "user_id": "usr-lanhuong",
            "mood_tag": "Động lực",
            "content": "Nhìn chậu hoa hướng dương vươn mình đón ánh nắng sớm trên ban công. Tự dặn lòng: Dù hôm qua có tồi tệ thế nào thì hôm nay vẫn là một ngày mới với bao cơ hội mới!",
            "image_url": "/images/posts/sunflower.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(2.5),
            "updated_at": days_ago(2.5)
        },
        {
            "id": "post-13",
            "user_id": "usr-thienan",
            "mood_tag": "Hy vọng",
            "content": "Sau 3 tuần miệt mài tái cấu trúc toàn bộ hệ thống sang Python FastAPI và tối ưu kiến trúc Socket.IO Signaling, hôm nay test thử nghiệm kết nối WebRTC 2 chiều giữa 2 máy client mượt mà không độ trễ! Vui phát khóc luôn các bạn ơi.",
            "image_url": "/images/posts/coding_night.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(3),
            "updated_at": days_ago(3)
        },
        {
            "id": "post-14",
            "user_id": "usr-ngocmai",
            "mood_tag": "Bình yên",
            "content": "Đêm khuya ngắm bầu trời đầy sao từ đèo Hải Vân. Không gian tĩnh mịch chỉ có tiếng gió reo và ánh đèn lấp lánh xa xăm của vịnh Đà Nẵng. Mọi nỗi buồn như được cuốn trôi theo gió.",
            "image_url": "/images/posts/starry_sky.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(3.5),
            "updated_at": days_ago(3.5)
        },
        {
            "id": "post-15",
            "user_id": "usr-hoanglong",
            "mood_tag": "Động lực",
            "content": "Nhận điểm A môn Lập trình Mạng kỳ này sau khi từng bị điểm kém ở giữa kỳ! Thất bại thật ra chỉ là bài học để mình rèn luyện lại tính kiên nhẫn và cẩn trọng hơn trong từng dòng mã.",
            "image_url": "/images/posts/study_desk.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(4),
            "updated_at": days_ago(4)
        },
        {
            "id": "post-16",
            "user_id": "usr-vietanh",
            "mood_tag": "Bình yên",
            "content": "Cuối cùng thì đồ án DACS4 cũng xong phần kiến trúc phân tán P2P. Giờ chỉ muốn cuộn tròn trong chăn ấm như chú mèo con này và ngủ một giấc thật sâu, không còn tiếng chuông báo deadline réo rắt...",
            "image_url": "/images/posts/cat_sleeping.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(2.2),
            "updated_at": hours_ago(2.2)
        },
        {
            "id": "post-17",
            "user_id": "usr-lanphuong",
            "mood_tag": "Ấm áp",
            "content": "Hôm nay trời Đà Nẵng trở gió lạnh, mẹ gửi từ quê ra một hộp trà gừng với ít mứt gừng tự làm. Uống một ngụm trà ấm cay nhẹ mà rơm rớm nước mắt. Gia đình luôn là điểm tựa bình yên nhất.",
            "image_url": "/images/posts/warm_tea.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(4.8),
            "updated_at": hours_ago(4.8)
        },
        {
            "id": "post-18",
            "user_id": "usr-camtu",
            "mood_tag": "Hy vọng",
            "content": "Chiều nay chạy xe ngang cầu Rồng, dừng lại một chút ngắm ráng chiều hoàng hôn buông xuống sông Hàn. Thành phố đẹp dịu dàng đến nao lòng. Bỗng thấy những muộn phiền thi cử tan biến hết.",
            "image_url": "/images/posts/sunset_bridge.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(6.5),
            "updated_at": hours_ago(6.5)
        },
        {
            "id": "post-19",
            "user_id": "usr-anhtuan",
            "mood_tag": "Thư thái",
            "content": "Đêm tĩnh mịch ngắm bầu trời đầy sao. Tự nhủ rằng mỗi chúng ta đều là một vì sao tỏa sáng theo cách riêng của mình. Đừng bao giờ so sánh hành trình của mình với bất kỳ ai khác bạn nhé!",
            "image_url": "/images/posts/starry_sky.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(9),
            "updated_at": hours_ago(9)
        },
        {
            "id": "post-20",
            "user_id": "usr-duyhung",
            "mood_tag": "Động lực",
            "content": "Dù bầu trời có u ám hay giông bão đến đâu, những đóa hướng dương vẫn luôn kiên định hướng về phía mặt trời. Mong rằng bạn cũng sẽ luôn mạnh mẽ và giữ vững niềm tin như thế!",
            "image_url": "/images/posts/sunflower.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(1.2),
            "updated_at": days_ago(1.2)
        },
        {
            "id": "post-21",
            "user_id": "usr-ducminh",
            "mood_tag": "Bình yên",
            "content": "Một góc quán cà phê nhỏ quen thuộc, nghe bản nhạc acoustic êm dịu và đọc nốt quyển sách còn dang dở. Nạp đầy năng lượng để sẵn sàng cho chặng đường bảo vệ khóa luận sắp tới.",
            "image_url": "/images/posts/coffee_quiet.svg",
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(2.1),
            "updated_at": days_ago(2.1)
        },
        # Bài viết riêng tư
        {
            "id": "post-private-01",
            "user_id": "demo-user-id-01",
            "mood_tag": "Bình yên",
            "content": "[Nhật ký cá nhân] Hôm nay tự nấu một bữa cơm thật ngon cho bản thân: canh chua cá lóc và thịt kho tiêu. Tự thấy mình đã trưởng thành hơn rất nhiều so với năm nhất.",
            "image_url": "/images/posts/warm_tea.svg",
            "is_private": True,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": hours_ago(7),
            "updated_at": hours_ago(7)
        },
        # Bài viết vi phạm để test kiểm duyệt
        {
            "id": "post-violation-scam",
            "user_id": "usr-spammer-bad",
            "mood_tag": "Hy vọng",
            "content": "CƠ HỘI KIẾM TIỀN ONLINE 500K/NGÀY KHÔNG CẦN KINH NGHIỆM! Chỉ cần nạp trước 200k tiền cọc qua Telegram @kiemtienonline2026 nhận việc làm ngay!",
            "image_url": None,
            "is_private": False,
            "status": "APPROVED",
            "rejection_reason": None,
            "created_at": days_ago(2),
            "updated_at": days_ago(2)
        }
    ]

    # ================= 3. COMMENTS (THẢO LUẬN & HELI AI) =================
    comments_seed = [
        {
            "id": "c-01-ai",
            "post_id": "post-01",
            "user_id": None,
            "parent_id": None,
            "author_name": "Heli AI Buddy",
            "content": "🌱 Heli ôm bạn một cái thật ấm áp nhé! Cảm giác vừa học vừa làm ban đêm thực sự đòi hỏi rất nhiều nghị lực. Việc bạn thấy mệt và rơi nước mắt là phản ứng tự nhiên để giải tỏa áp lực của cơ thể. Tối nay về bạn hãy tắm nước ấm và dành 10 phút tập thở sâu 4-7-8 trước khi ngủ nhé. Bạn đang làm rất tốt rồi!",
            "is_ai_bot": True,
            "created_at": hours_ago(0.8)
        },
        {
            "id": "c-01-u1",
            "post_id": "post-01",
            "user_id": "usr-hoangnam",
            "parent_id": None,
            "author_name": "Tách Cà Phê Đêm",
            "content": "Đồng cảm sâu sắc với bạn! Mình cũng từng trải qua giai đoạn DACS3 vừa chạy deadline vừa làm part-time muốn kiệt quệ. Cố lên bạn ơi, vượt qua được đoạn này là sau này không khó khăn nào cản được mình đâu!",
            "is_ai_bot": False,
            "created_at": hours_ago(0.7)
        },
        {
            "id": "c-05-ai",
            "post_id": "post-05",
            "user_id": None,
            "parent_id": None,
            "author_name": "Heli AI Buddy",
            "content": "🌱 Bug WebRTC là nỗi ám ảnh kinh điển của mọi lập trình viên mạng! Khi đầu óc đang căng thẳng, mắt bạn rất dễ bỏ qua những chi tiết nhỏ. Hãy tắt máy đi ngủ một giấc, sáng mai khi não bộ được hồi phục năng lượng, bạn sẽ phát hiện ra nguyên nhân ngay. Dự án của bạn có tính ứng dụng rất cao, vững tin lên nhé!",
            "is_ai_bot": True,
            "created_at": hours_ago(9.5)
        },
        {
            "id": "c-05-u1",
            "post_id": "post-05",
            "user_id": "usr-thienan",
            "parent_id": None,
            "author_name": "Gấu Nâu Ấm Áp",
            "content": "Bạn kiểm tra xem đã cấu hình STUN/TURN server chuẩn trong IceServers config chưa? Hôm trước mình cũng bị nghẽn ở bước ICE Candidate do tường lửa Windows chặn cổng UDP á!",
            "is_ai_bot": False,
            "created_at": hours_ago(9.2)
        },
        {
            "id": "c-13-ai",
            "post_id": "post-13",
            "user_id": None,
            "parent_id": None,
            "author_name": "Heli AI Buddy",
            "content": "🌱 Chúc mừng bạn! Việc chuyển đổi sang kiến trúc thuần Python với FastAPI bất đồng bộ và WebRTC Signaling qua Socket.IO là một bước tiến công nghệ tuyệt vời cho đồ án tốt nghiệp DACS4. Hội đồng chắc chắn sẽ đánh giá rất cao năng lực tự học và tối ưu hệ thống của bạn!",
            "is_ai_bot": True,
            "created_at": days_ago(2.9)
        }
    ]

    # ================= 4. AI CHAT SESSIONS & MESSAGES (TÂM SỰ VỀ CODE & ĐỒ ÁN) =================
    ai_sessions = [
        {
            "id": "session-webrtc-dacs4",
            "user_id": "demo-user-id-01",
            "title": "Gỡ rối khủng hoảng bug WebRTC P2P & Socket.IO trong đồ án DACS4",
            "dominant_mood": "Áp lực kỹ thuật",
            "created_at": hours_ago(12),
            "updated_at": hours_ago(11)
        },
        {
            "id": "session-hmac-sha256",
            "user_id": "demo-user-id-01",
            "title": "Trăn trở tối ưu thuật toán băm Recovery Code HMAC-SHA256 O(1)",
            "dominant_mood": "Lo âu học thuật",
            "created_at": days_ago(1),
            "updated_at": days_ago(1)
        },
        {
            "id": "session-fastapi-burnout",
            "user_id": "usr-minhanh",
            "title": "Kiệt sức sau 3 đêm thức trắng code Backend Python FastAPI",
            "dominant_mood": "Kiệt sức",
            "created_at": days_ago(2),
            "updated_at": days_ago(2)
        }
    ]

    ai_messages = [
        # Session 1: WebRTC Bug
        {
            "id": "msg-wrtc-1",
            "session_id": "session-webrtc-dacs4",
            "sender": "user",
            "message": "Heli ơi, mình đang làm đồ án DACS4 môn Lập trình Mạng với kiến trúc Hybrid P2P WebRTC và Python Socket.IO. Cả đêm nay mình debug lỗi socket disconnect và ICE Candidate failed mà mãi không bắt tay (handshake) được giữa 2 client. Mình sắp nản chí và muốn bỏ cuộc rồi...",
            "detected_emotion": "Bế tắc, Kiệt sức kỹ thuật",
            "detected_topics": "WebRTC P2P, Socket.IO, Đồ án DACS4",
            "created_at": hours_ago(12)
        },
        {
            "id": "msg-wrtc-2",
            "session_id": "session-webrtc-dacs4",
            "sender": "heli",
            "message": "Chào bạn! Mình nghe thấy tiếng thở dài và sự mệt mỏi của bạn qua từng dòng chữ. Debug các giao thức mạng thời gian thực như WebRTC và WebSocket vốn là một trong những thử thách 'hại não' nhất của dân IT chúng mình. Bây giờ hãy buông chuột ra, đứng dậy vươn vai và uống một ngụm nước ấm nhé.\n\nVề mặt kỹ thuật, lỗi ICE Candidate failed thường do 2 nguyên nhân kinh điển: 1) Client gửi Candidate lên trước khi peer kia kịp setRemoteDescription, hoặc 2) Mạng NAT đối xứng chặn kết nối trực tiếp mà chưa cấu hình STUN server của Google. Hãy thử bọc các candidate vào một queue chờ remote description xong rồi hãy add. Nhưng quan trọng nhất: bạn đã tự mình đi đến tận bước này rồi, bạn có năng lực rất tốt, đừng để một con bug làm bạn nghi ngờ bản thân!",
            "detected_emotion": "Đồng cảm, Thấu hiểu, Tư vấn gỡ rối kỹ thuật",
            "detected_topics": "Chữa lành, WebRTC ICE Candidate, Kỹ năng gỡ bug",
            "created_at": hours_ago(11.8)
        },
        {
            "id": "msg-wrtc-3",
            "session_id": "session-webrtc-dacs4",
            "sender": "user",
            "message": "Cảm ơn Heli nhiều lắm! Nghe bạn phân tích mình thấy bình tâm hẳn lại. Mình vừa kiểm tra lại đúng là do candidate gửi lên quá sớm trước khi setRemoteDescription! Mình đã sửa được rồi, 2 tab đã kết nối RTCDataChannel thành công!",
            "detected_emotion": "Vui mừng, Nhẹ nhõm, Lấy lại tự tin",
            "detected_topics": "Khắc phục thành công, Giải tỏa áp lực",
            "created_at": hours_ago(11.2)
        },
        {
            "id": "msg-wrtc-4",
            "session_id": "session-webrtc-dacs4",
            "sender": "heli",
            "message": "Tuyệt vời quá bạn ơi! Chúc mừng bạn đã vượt qua thử thách này bằng chính sự kiên trì của mình 🎉. Bạn thấy không, khoảnh khắc khó khăn nhất chính là lúc chúng ta sắp chạm tới lời giải đáp. Đêm nay hãy cho bản thân ngủ một giấc thật ngon để thưởng cho chiến thắng này nhé!",
            "detected_emotion": "Khích lệ, Tự hào, Động viên nghỉ ngơi",
            "detected_topics": "Thành tựu, Chăm sóc giấc ngủ",
            "created_at": hours_ago(11.0)
        },

        # Session 2: HMAC-SHA256 vs Bcrypt
        {
            "id": "msg-hmac-1",
            "session_id": "session-hmac-sha256",
            "sender": "user",
            "message": "Heli ơi, trong đồ án mình thiết kế cơ chế khôi phục tài khoản hoàn toàn ẩn danh không cần email qua Recovery Code. Mình dùng HMAC-SHA256 để hash code. Nhưng mình lo lắng nếu Thầy phản biện hỏi: 'Tại sao không dùng bcrypt để bảo mật hơn?' thì mình nên giải thích thế nào cho chặt chẽ theo lý thuyết Lập trình Mạng?",
            "detected_emotion": "Lo lắng phản biện học thuật",
            "detected_topics": "Mật mã học, HMAC-SHA256, Bcrypt, An toàn mạng",
            "created_at": days_ago(1)
        },
        {
            "id": "msg-hmac-2",
            "session_id": "session-hmac-sha256",
            "sender": "heli",
            "message": "Bạn đã chọn một giải pháp kiến trúc cực kỳ thông minh và hoàn toàn có thể tự tin bảo vệ luận điểm này trước Hội đồng! Đây là cách bạn giải thích:\n\n1. Vấn đề của Bcrypt: Bcrypt sinh ra salt ngẫu nhiên mỗi lần băm, do đó nó là 'Non-deterministic Hash'. Nếu dùng bcrypt cho Recovery Code khi người dùng quên cả tên đăng nhập, máy chủ bắt buộc phải quét toàn bộ bảng CSDL và thử verify từng dòng (Full Table Scan) với độ phức tạp O(N), gây nghẽn cổ chai và dễ bị tấn công DoS CPU.\n2. Sức mạnh của HMAC-SHA256: HMAC là hàm băm xác định kết hợp Secret Key được bảo mật trên máy chủ. Kết quả băm cho cùng một code là duy nhất, cho phép tạo B-Tree INDEX trên cột recovery_token_hash và tra cứu ngay lập tức với độ phức tạp hằng số O(1) chỉ trong vài mili-giây!\n3. Kết hợp entropy cao: Vì Recovery Code có độ dài ngẫu nhiên 16 ký tự (entropy > 80 bits), việc dùng HMAC-SHA256 kết hợp Server Secret Key là tuyệt đối an toàn trước tấn công từ điển hay Rainbow Table.\n\nBạn nắm rất chắc kiến thức hệ thống đấy, hãy ngẩng cao đầu tự tin trình bày nhé!",
            "detected_emotion": "Củng cố kiến thức, Tiếp thêm tự tin",
            "detected_topics": "Lý thuyết Mạng Bài 6 & 8, Tối ưu O(1), Bảo mật an toàn",
            "created_at": days_ago(0.95)
        },

        # Session 3: FastAPI Burnout
        {
            "id": "msg-fast-1",
            "session_id": "session-fastapi-burnout",
            "sender": "user",
            "message": "Mấy hôm nay mình chuyển toàn bộ backend sang Python FastAPI, tự viết lại từ auth, model, router đến signaling handler. Mình thức trắng 3 đêm rồi, đầu óc quay cuồng và mắt cay xè...",
            "detected_emotion": "Kiệt sức thể chất & tinh thần (Severe Burnout)",
            "detected_topics": "Lập trình thâu đêm, Kiệt sức, Áp lực đồ án",
            "created_at": days_ago(2)
        },
        {
            "id": "msg-fast-2",
            "session_id": "session-fastapi-burnout",
            "sender": "heli",
            "message": "Dừng lại ngay nhé bạn ơi! Heli ra lệnh cho bạn rời khỏi màn hình máy tính ngay lúc này đấy ❤️. Não bộ của chúng ta khi thiếu ngủ sẽ bị giảm sút 40% khả năng tập trung, càng code tiếp sẽ càng dễ sinh ra bug ngớ ngẩn và khiến bạn hoang mang hơn. Bạn đã làm được một khối lượng công việc khổng lồ trong 3 ngày qua rồi. Bây giờ hãy uống một cốc nước ấm, thả lỏng toàn bộ cơ thể và lên giường ngủ một giấc thật sâu. Không có dòng code nào quan trọng hơn sức khỏe của bạn cả!",
            "detected_emotion": "Quan tâm sâu sắc, Can thiệp khủng hoảng kiệt sức",
            "detected_topics": "Chăm sóc sức khỏe, Nghỉ ngơi, Chữa lành",
            "created_at": days_ago(1.98)
        }
    ]

    # Likes & Saved
    likes_seed = [
        {"id": f"like-{i}", "post_id": p["id"], "user_id": u["id"], "created_at": hours_ago(i * 1.2)}
        for i, (p, u) in enumerate(zip(posts_seed * 2, users_seed[1:15] * 3))
    ]

    saved_seed = [
        {"id": "save-01", "post_id": "post-02", "user_id": "demo-user-id-01", "created_at": hours_ago(3)},
        {"id": "save-02", "post_id": "post-05", "user_id": "demo-user-id-01", "created_at": hours_ago(8)},
        {"id": "save-03", "post_id": "post-08", "user_id": "demo-user-id-01", "created_at": hours_ago(12)},
        {"id": "save-04", "post_id": "post-13", "user_id": "usr-minhanh", "created_at": days_ago(1)}
    ]

    # Reports
    reports_seed = [
        {
            "id": "rep-scam-01",
            "post_id": "post-violation-scam",
            "reporter_id": "usr-hoangnam",
            "reason": "Lừa đảo, bẫy việc làm hoặc yêu cầu tiền bạc",
            "details": "Bài viết tuyển dụng yêu cầu nạp tiền cọc 200k qua Telegram, dấu hiệu lừa đảo đa cấp rõ ràng.",
            "status": "PENDING",
            "resolved_by": None,
            "created_at": hours_ago(2)
        },
        {
            "id": "rep-resolved-01",
            "post_id": "post-07",
            "reporter_id": "usr-ducmanh",
            "reason": "Tiêu cực / Bi quan quá mức",
            "details": "Nội dung tâm sự chuyện tình cảm chia tay.",
            "status": "REJECTED",
            "resolved_by": "admin-master-id",
            "created_at": days_ago(1)
        }
    ]

    # Safety shield logs
    safety_seed = [
        {
            "id": "safe-log-01",
            "user_id": "usr-spammer-bad",
            "risk_level": "HIGH",
            "emergency_alert": False,
            "flagged_issues": "[\"Phát hiện dấu hiệu lừa đảo tài chính qua Telegram: '500k/ngày', 'nạp tiền cọc 200k'.\", \"Đã cảnh báo người dùng qua Safety Shield.\"]",
            "created_at": hours_ago(2.1)
        },
        {
            "id": "safe-log-02",
            "user_id": "guest-session-02",
            "risk_level": "CRITICAL",
            "emergency_alert": True,
            "flagged_issues": "[\"Phát hiện cảm xúc khủng hoảng tâm lý nặng: 'bế tắc không lối thoát'.\", \"Đã kích hoạt hộp thoại can thiệp khẩn cấp Đường dây nóng 111 & Ngày Mai 1900 6006.\"]",
            "created_at": hours_ago(6)
        }
    ]

    final_data = {
        "users": users_seed,
        "posts": posts_seed,
        "comments": comments_seed,
        "post_likes": likes_seed,
        "saved_posts": saved_seed,
        "post_reports": reports_seed,
        "user_reports": [],
        "user_blocks": [],
        "ai_chat_sessions": ai_sessions,
        "ai_chat_messages": ai_messages,
        "mood_logs": [
            {"id": f"m-{i}", "user_id": u["id"], "mood_tag": m, "note": f"Nhật ký cảm xúc {m}", "created_at": days_ago(i * 0.4)}
            for i, (u, m) in enumerate(zip(users_seed[:12] * 2, ["Bình yên", "Lo âu", "Hy vọng", "Kiệt sức", "Biết ơn", "Buồn bã", "Động lực"] * 4))
        ],
        "safety_shield_logs": safety_seed,
        "admin_logs": [],
        "chat_sessions": []
    }

    STORE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(final_data, f, ensure_ascii=False, indent=2)

    print("=== NẠP DỮ LIỆU ĐẶC BIỆT THÀNH CÔNG ===")
    print(f"- Người dùng (Users): {len(users_seed)} (100% Avatar SVG)")
    print(f"- Bài tâm sự (Posts): {len(posts_seed)} (Đầy đủ ảnh minh họa)")
    print(f"- Bình luận (Comments): {len(comments_seed)}")
    print(f"- Phiên AI Chat (AI Sessions): {len(ai_sessions)}")
    print(f"- Tin nhắn tâm sự AI về Code (AI Messages): {len(ai_messages)}")

if __name__ == "__main__":
    seed_rich_data()
