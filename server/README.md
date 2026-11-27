# HELI PLATFORM - PYTHON BACKEND SERVER (FASTAPI + SOCKET.IO)
## HỆ THỐNG TÂM SỰ ẨN DANH HYBRID P2P & TRỢ LÝ AI AN TOÀN (VKU DACS4)

---

### 1. Giới thiệu Kiến trúc Python Backend
Hệ thống Backend được phát triển hoàn toàn bằng **Python (FastAPI + ASGI + python-socketio)**, tối ưu cho môn học **Lập trình Mạng** và đồ án chuyên ngành **DACS4**:
- **Framework**: `FastAPI` (Xử lý RESTful API bất đồng bộ theo chuẩn ASGI).
- **Realtime & WebRTC Signaling Broker**: `python-socketio` (Quản trị phòng chat P2P, hàng đợi ghép đôi ngẫu nhiên, danh sách Seeker lắng nghe tâm sự).
- **Mã hóa & An toàn**:
  - Khôi phục tài khoản ẩn danh $O(1)$: `hmac` + `hashlib` (HMAC-SHA256).
  - Băm mật khẩu người dùng: `bcrypt`.
  - Xác thực phiên làm việc: `pyjwt` (HS256).
- **Trí tuệ Nhân tạo 2 lớp**:
  - Tích hợp chính thức SDK `google-genai` (Google Gemini 1.5 Flash).
  - Tự động chuyển đổi sang Heuristic Fallback thông minh khi mất mạng hoặc không có API key.
- **Cơ sở dữ liệu Đa chế độ (Dual Mode)**:
  - Chế độ MySQL qua `PyMySQL` (Connection Pool, migration tự động).
  - Chế độ Local Persistent Store qua `server/data/store.json` (giữ nguyên toàn bộ dữ liệu người dùng và bài viết hiện có).

---

### 2. Cấu trúc Thư mục `server/`
```
server/
├── config/
│   ├── env.py              # Đọc cấu hình môi trường (.env)
│   ├── db.py               # Quản trị kết nối MySQL & Local Store
│   └── iceServers.py      # Cấu hình STUN/TURN cho WebRTC
├── middleware/
│   ├── auth.py             # Middleware xác thực JWT (HttpOnly Cookie & Bearer Token)
│   └── admin.py            # Middleware phân quyền Quản trị viên
├── models/
│   ├── userModel.py       # Quản lý người dùng, HMAC-SHA256 Recovery Code
│   ├── postModel.py       # Quản lý bài viết tâm sự, like, bookmark, báo cáo
│   ├── commentModel.py    # Quản lý bình luận đa cấp
│   └── safetyModel.py     # Nhật ký rà soát rủi ro an toàn
├── services/
│   ├── geminiClient.py    # Client Google GenAI chính thức
│   ├── aiModerationService.py # AI duyệt bài viết & sinh câu an ủi
│   └── safetyShieldService.py # AI Safety Shield rà soát bẫy lừa đảo/buôn người
├── sockets/
│   └── signalingHandler.py# WebSocket & WebRTC Signaling Broker (Rooms, Seekers, P2P)
├── routes/
│   ├── authRoutes.py      # Đăng ký, đăng nhập, khách vãng lai, khôi phục
│   ├── userRoutes.py      # Hồ sơ cá nhân, đổi mật khẩu, cấp lại mã khôi phục
│   ├── postRoutes.py      # CRUD bài viết, thích, lưu, bình luận
│   ├── aiRoutes.py        # Trò chuyện Heli AI Buddy & phân tích rủi ro
│   ├── configRoutes.py    # Lấy danh sách ICE Server
│   └── adminRoutes.py     # Bảng điều khiển quản trị, thống kê, khóa tài khoản
└── main.py                 # File khởi động chính kết hợp FastAPI & Socket.IO
```

---

### 3. Cách khởi chạy Server Python
Bạn có thể chọn một trong các cách sau:

#### Cách 1: Nhấp đúp chuột vào file khởi chạy nhanh
Nhấp đúp vào file [start_python_server.bat](file:///d:/DACS4/start_python_server.bat) ở thư mục gốc của dự án.

#### Cách 2: Chạy lệnh từ Terminal (PowerShell / CMD)
```powershell
python -m server.main
```
Hoặc dùng uvicorn trực tiếp:
```powershell
uvicorn server.main:app --host 0.0.0.0 --port 5000 --reload
```

#### Cách 3: Chạy từ npm script trong thư mục server
```powershell
cd server
npm run start:python
```

---

### 4. Kiểm tra sức khỏe hệ thống (Health Check)
Truy cập trình duyệt hoặc Postman:
- API Health Check: `http://localhost:5000/api/health`
- Swagger UI (Tài liệu API tương tác tự động): `http://localhost:5000/docs`
