# HELI - ANONYMOUS MENTAL WELLNESS & SAFETY PLATFORM
### HỆ THỐNG CHIA SẺ TÂM SỰ & HỖ TRỢ TÂM LÝ — PHIÊN BẢN DESKTOP HYBRID P2P THUẦN TCP (`HELI-TCP/1.0`)

---

## 🖥️ HƯỚNG DẪN CHẠY BẢN DESKTOP HYBRID P2P 2 MÁY QUA TCP (KHÔNG DÙNG WEB LOCALHOST)

Hệ thống gồm **2 ứng dụng Desktop thuần Python (`tkinter` + `Pillow`)** sử dụng giao thức khung độ dài `HELI-TCP/1.0` (`[4 byte uint32 BE] + [JSON UTF-8]`, `TCP_NODELAY = 1`) với mô hình **Hybrid P2P TCP**:

### 1. Kiến trúc Hybrid P2P (`Tracker Port 9000` + `Dynamic Peer TCP Port` + `Relay Fallback`)

```
[ Client A (HeliClientApp) ] <=== Direct P2P TCP (HELI-TCP/1.0 + HMAC-SHA256) ===> [ Client B (HeliClientApp) ]
    (HeliPeerNode: 0.0.0.0:0)         (0 bytes đi qua Server RAM / CSDL)              (HeliPeerNode: 0.0.0.0:0)
               \                                                                          /
                \--- TCP Control & Relay Fallback (Port 9000: HELI-TCP/1.0) -------------/
                                                    |
                                                    v
                                  [ Server Tracker (HeliServerApp: 0.0.0.0:9000) ]
                                  - Auth, Feed, AI Moderation, Signaling (chat.match_found)
                                  - Relay Fallback RAM-only (khi NAT/Firewall chặn Direct)
                                  - Tab 1–4: Tracker Peers, Hybrid P2P/Relay, Báo cáo, AI Audit
```

- **Tracker Server (Port `9000`):** Xác thực JWT, Bảng tin tâm sự, Kiểm duyệt AI 2 lớp, Trợ lý AI Buddy (`ai.*`), danh sách Seeker ẩn IP thô (`chat.seekers.list` chỉ trả `p2pReady: bool`; `peerEndpoints` + `p2pSecret` 64-hex chỉ trao đổi riêng trong `chat.match_found`), và đóng vai trò **Relay RAM-only** khi không bắt tay được P2P trực tiếp.
- **🟢 Direct P2P (`HeliPeerNode` — Dynamic Peer TCP Port `0.0.0.0:0`):** Mỗi Client mở sẵn 1 cổng TCP động để peer đối diện bắt tay xác thực lẫn nhau bằng challenge-response **HMAC-SHA256**. Toàn bộ tin nhắn `p2p.message` đi thẳng Peer ↔ Peer (**0 bytes** lưu ở Server RAM hay CSDL). Nếu Tracker tạm dừng/khởi động lại (`server.shutting_down`), cuộc trò chuyện **P2P Direct vẫn sống bình thường** và tự đồng bộ lại metadata phòng qua `chat.p2p.sync` khi kết nối lại Tracker.
- **🟡 Relay Fallback (`chat.relay.send`):** Nếu kết nối trực tiếp tới cổng Peer bị chặn bởi Firewall/NAT sau `< 3.5s` (hoặc peer không mở cổng P2P `p2pListenPort=0`), phiên tự chuyển sang **Relay RAM-only** qua Server (`0 bytes` ghi xuống MySQL/ổ đĩa; tự xóa sạch khi rời phòng hoặc Admin đóng phòng).
- **🛡️ AI Moderation, Báo cáo P2P & Active Socket Lockout:**
  - Tự động kiểm duyệt bài viết & bình luận (`AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS`, `AI_COMMENT_REJECTED`); nội dung khủng hoảng hiển thị hộp thoại hỗ trợ Tổng đài **111** & Đường dây nóng **1900 6006**.
  - Client có thể gửi **Báo cáo Chat P2P** (`chat.p2p_report`, đính kèm tối đa 15 tin nhắn gần nhất) ngay cả sau khi đối phương rời phòng; Admin xử lý tại Tab 3 (**Khóa tài khoản** trên `targetUserId` → phát `server.force_disconnect` khóa Socket & dừng `HeliPeerNode` tức thời).

### 2. Hướng dẫn khởi chạy trên 2 máy

1. **Trên Máy 1 (Server Tracker & Quản lý):**
   - Nhấp đúp [`start_heli_server.bat`](start_heli_server.bat) hoặc chạy `python -m desktop.server_app`.
   - **HELI Server Manager** tự khởi động TCP Tracker (`0.0.0.0:9000`) và hiển thị sẵn **IP LAN** (ví dụ `192.168.1.15`).
2. **Trên Máy 2 (và các máy Client cùng LAN / Radmin VPN / ZeroTier):**
   - Nhấp đúp [`start_heli_client.bat`](start_heli_client.bat) hoặc chạy `python -m desktop.client_app`.
   - Nhập **IP của Máy 1** và Port **`9000`** → bấm **Kết nối** → Đăng nhập / Đăng ký / Khách ẩn danh.

### 3. Cấu hình Windows Firewall cho cả Máy 1 và Máy 2

- **Trên Máy 1 (Server Tracker):** Mở Inbound TCP Port **`9000`** bằng **PowerShell (Admin)**:
  ```powershell
  New-NetFirewallRule -DisplayName "HELI Tracker TCP 9000" -Direction Inbound -LocalPort 9000 -Protocol TCP -Action Allow
  ```
- **Trên Máy 2 / các máy Client (Peer P2P Direct):** Vì mỗi Client lắng nghe trên một **Dynamic Peer TCP Port** (`0.0.0.0:0`), hãy cho phép tiến trình `python.exe` nhận kết nối Inbound trên máy Client để hai máy bắt tay **🟢 P2P Direct** trực tiếp (mở **PowerShell (Admin)** trên từng máy Client):
  ```powershell
  $pyPath = (Get-Command python).Source
  New-NetFirewallRule -DisplayName "HELI P2P Client Inbound" -Direction Inbound -Program $pyPath -Protocol TCP -Action Allow
  ```
  *(Lưu ý: Nếu dùng môi trường ảo `.venv`, thay `$pyPath` bằng đường dẫn tới `python.exe` trong `.venv\Scripts\python.exe`, và chọn mạng **Private** nếu Windows Defender hiện popup hỏi quyền. Trường hợp một mạng bị chặn Inbound hoàn toàn, hệ thống tự fallback sang **🟡 Relay RAM** qua cổng 9000.)*

---

## 🚀 PHIÊN BẢN WEB CŨ (THAM KHẢO LƯU TRỮ)

[![VKU Graduation Project](https://img.shields.io/badge/VKU-DACS4%20Capstone-blue.svg)](http://vku.udn.vn/)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg?logo=python&logoColor=white)](https://python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TailwindCSS](https://img.shields.io/badge/Tailwind-CSS%203.4-38B2AC.svg?logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![Socket.IO](https://img.shields.io/badge/Socket.IO-ASGI-black.svg?logo=socket.io&logoColor=white)](https://socket.io/)
[![Google Gemini](https://img.shields.io/badge/AI-Google%20Gemini%203.5%20%2F%204-blueviolet.svg?logo=google&logoColor=white)](https://ai.google.dev/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-orange.svg?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Tests](https://img.shields.io/badge/Tests-73%2F73%20PASS-brightgreen.svg)](#)

---

## 🚀 HƯỚNG DẪN KHỞI CHẠY HỆ THỐNG THUẦN PYTHON (1-CLICK RUN)

Toàn bộ hệ thống (Backend FastAPI, Frontend Jinja2 SSR + Tailwind CSS, Realtime Socket.IO, WebRTC Signaling Broker và AI Services) là **100% Python**:

1. **Khởi động nhanh**: Nhấp đúp vào file `startPythonServer.bat`
2. **Khởi động bằng lệnh Terminal**:
   ```bash
   pip install -r requirements.txt
   python -m server.main
   ```
3. **Mở trình duyệt**:
   - 🌿 Bảng tin tâm sự: [http://localhost:5000/feed](http://localhost:5000/feed)
   - 💬 Trò chuyện & Tìm bạn WebRTC P2P: [http://localhost:5000/chat](http://localhost:5000/chat)
   - 🧘 Không gian thư giãn (Relax & Breathe): [http://localhost:5000/relax](http://localhost:5000/relax)
   - 📊 Theo dõi cảm xúc (Mood Tracker & 7-Day Challenge): [http://localhost:5000/mood](http://localhost:5000/mood)
   - 🛡️ Bảng quản trị Admin: [http://localhost:5000/admin](http://localhost:5000/admin) *(Đã tích hợp Quản lý bài viết, Bình luận, Báo cáo & Khóa tài khoản tức thời)*

---

## 🎓 THÔNG TIN ĐỒ ÁN TỐT NGHIỆP / ĐỒ ÁN CHUYÊN NGÀNH
- **Cơ sở đào tạo:** Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn (**VKU**), Đại học Đà Nẵng
- **Khoa:** Khoa học Máy tính
- **Học phần:** Đồ án Chuyên ngành 4 (DACS4) / Đồ án Tốt nghiệp
- **Đề tài:** *Hệ thống chia sẻ tâm sự ẩn danh hỗ trợ giải tỏa tâm lý ứng dụng mô hình Hybrid P2P và AI kiểm duyệt nội dung*
- **Sinh viên thực hiện (Lớp 24GITe):**
  1. **Trương Minh Nhật Khánh** – Mã SV: **24ITE047**
  2. **Lê Thị Hồng Hạnh** – Mã SV: **24ITE034**
- **Cán bộ hướng dẫn:** **TS. Lý Quỳnh Trân**
- *Đà Nẵng, Năm 2026*

---

## 🌟 ĐẶC ĐIỂM NỔI BẬT & ĐIỂM SÁNG TẠO CỦA ĐỀ TÀI

1. **Khôi phục tài khoản hoàn toàn ẩn danh qua Recovery Code HMAC-SHA256 ($O(1)$)**:
   - Giải quyết triệt để bài toán: *"Làm sao khôi phục tài khoản khi quên mật khẩu mà không cần thu thập Email hay Số điện thoại (Zero PII)?"*.
   - Sử dụng hàm sinh ngẫu nhiên an toàn mật mã kết hợp hàm băm xác định **HMAC-SHA256**.
   - Tra cứu trên chỉ mục cơ sở dữ liệu với tốc độ hằng số **$O(1)$**, khắc phục hoàn toàn nhược điểm nghẽn cổ chai $O(N)$ của bcrypt truyền thống khi tìm kiếm.

2. **Quyền riêng tư tuyệt đối với kiến trúc Hybrid P2P WebRTC (Zero Server Storage)**:
   - Các cuộc trò chuyện 1-1 riêng tư kết nối trực tiếp qua kênh dữ liệu **RTCDataChannel** (mã hóa DTLS/SCTP).
   - Máy chủ trung tâm chỉ làm nhiệm vụ báo hiệu (**Signaling Broker**) để bắt tay phiên. Toàn bộ nội dung tin nhắn chỉ nằm trong bộ nhớ RAM tạm thời của 2 trình duyệt máy khách, **hoàn toàn không lưu trữ log tin nhắn vào CSDL máy chủ**. Đóng tab là dữ liệu tự hủy sạch sẽ.

3. **Hệ thống Trí tuệ Nhân tạo 2 lớp (Dual-Tier AI Engine - Google Gemini 3.5 / 4)**:
   - **Lớp 1 - AI Safety Shield**: Quét trước nội dung bài viết và tin nhắn, phát hiện các nguy cơ tự hại, ngôn từ thù ghét, bẫy việc làm bất thường hoặc mua bán người qua biên giới. Tự động hiển thị hộp thoại khẩn cấp kết nối tới Tổng đài Quốc gia 111 và Đường dây nóng Ngày Mai 1900 6006.
   - **Lớp 2 - AI Heli Buddy**: Trợ lý tâm lý độc lập 24/7, duy trì ngữ cảnh trò chuyện đa lượt, phân tích cảm xúc và hướng dẫn các kỹ thuật chánh niệm (thở 4-7-8, tiếp đất 5-4-3-2-1).

4. **Chế độ bài viết linh hoạt (Công khai vs "Chỉ mình tôi") & Tương tác đa cấp**:
   - Tùy chọn `is_private = 1` biến bài viết thành cuốn nhật ký trị liệu cảm xúc cá nhân an toàn.
   - Bình luận phân cấp đệ quy nhiều tầng (`parent_id`) kết hợp tương tác thả tim đồng cảm (`post_likes`) và lưu bài viết (`saved_posts`).
   - Hỗ trợ bộ nhận diện 18 Avatar SVG động vật dễ thương và 20 hình minh họa bài viết SVG phong phú.

5. **Quản trị thời gian thực với cơ chế ngắt Socket chủ động (Active Socket Lockout)**:
   - Khi Admin khóa tài khoản vi phạm, hệ thống cập nhật CSDL đồng thời phát sự kiện qua WebSocket ngắt kết nối client và hủy token trong vòng **< 500ms**, cô lập ngay lập tức các tác nhân xấu.

---

## 🏗️ KIẾN TRÚC HỆ THỐNG MẠNG (HYBRID ARCHITECTURE)

```
[ Trình duyệt Client A ] <==== (WebRTC P2P DataChannel Encrypted) ====> [ Trình duyệt Client B ]
          |                                                                      |
    (HTTPS / WSS)                                                          (HTTPS / WSS)
          |                                                                      |
          v                                                                      v
+-----------------------------------------------------------------------------------------+
|                                HELI APPLICATION SERVER                                  |
|   - Python FastAPI (ASGI Async I/O Engine)   - Socket.IO WebRTC Signaling Broker        |
|   - Xác thực JWT & Phân quyền Role Guard     - Cơ chế ngắt kết nối Socket tức thời      |
|   - Tích hợp Google Gemini Interactions API  - Lá chắn phát hiện nguy cơ Safety Shield  |
|   - Jinja2 SSR Templates + Tailwind CSS      - Quản trị Bể kết nối MySQL / JSON Store   |
+-----------------------------------------------------------------------------------------+
          |                                                                      |
          v                                                                      v
[ Cơ sở Dữ liệu MySQL / Local Store ]                           [ Google Gemini 3.5 / 4 API ]
(Tài khoản, Bài viết, Bình luận, Báo cáo)                       (Phân tích cảm xúc & Kiểm duyệt)
```

---

## 📁 CẤU TRÚC THƯ MỤC DỰ ÁN

```
DACS4/
├── server/                                # Ứng dụng Toàn diện Backend & SSR Frontend (Python)
│   ├── config/                            # Cấu hình môi trường, CSDL & STUN/ICE
│   │   ├── env.py                         # Đọc cấu hình biến môi trường & JWT
│   │   ├── db.py                          # Kết nối MySQL & Local Fallback Store (`store.json`)
│   │   └── iceServers.py                  # Cấu hình danh sách STUN/TURN ICE Servers
│   ├── data/
│   │   └── store.json                     # Local persistent store (tự động fallback khi offline MySQL)
│   ├── middleware/                        # auth.py, admin.py, rateLimiter.py
│   ├── models/                            # userModel.py, postModel.py, postInteractionModel.py, commentModel.py, safetyModel.py, moodModel.py, challengeModel.py, aiChatModel.py, notificationModel.py
│   ├── routes/                            # authRoutes.py, postRoutes.py, aiRoutes.py, adminRoutes.py, moodRoutes.py, userRoutes.py, viewRoutes.py, configRoutes.py, notificationRoutes.py
│   ├── scripts/                           # seedData.py, seedMysql.py
│   ├── services/                          # aiModerationService.py, safetyShieldService.py, geminiClient.py
│   ├── sockets/                           # socketState.py, signalingHandler.py
│   ├── static/                            # SVG Avatars & Tranh minh họa bài viết
│   ├── templates/                         # Jinja2 Templates (feed.html, chat.html, admin.html, mood.html, relax.html, saved.html)
│   └── main.py                            # Entry point FastAPI & Socket.IO ASGI
│
├── docs/                                  # HỒ SƠ HỌC THUẬT, BÁO CÁO & SLIDES
│   ├── report/                            # BAO_CAO_DACS4_24ITE047_24ITE034.docx
│   ├── slides/                            # slides.html & SLIDES_DEFENSE_PRESENTATION_EN.md
│   ├── diagrams/                          # figures/ (*.drawio chính), rendered/ (*.png), extra/ (sơ đồ bổ sung)
│   └── screenshots/                       # Ảnh chụp giao diện thực tế hệ thống (01_feed.png .. 08_admin_dashboard.png)
│
├── database.sql                           # Schema CSDL MySQL & Dữ liệu mẫu hoàn chỉnh
├── requirements.txt                       # Thư viện Python phục vụ Backend & Báo cáo
├── startPythonServer.bat                  # File batch 1-click khởi chạy toàn bộ máy chủ
├── .env.example                           # Mẫu cấu hình biến môi trường
└── README.md                              # Tài liệu hướng dẫn đồ án
```

---

## 🚀 HƯỚNG DẪN CÀI ĐẶT & KHỞI CHẠY DỰ ÁN

### Yêu cầu tiên quyết:
- **Python**: Phiên bản 3.10 trở lên.
- **MySQL**: Phiên bản 8.0 (tùy chọn; hệ thống tự động fallback sử dụng `store.json` độc lập nên không bắt buộc phải cài MySQL khi demo nghiệm thu).

---

### Cách 1: Khởi chạy 1-Click bằng file `startPythonServer.bat` (Khuyên dùng)
Tại thư mục gốc dự án `D:\DACS4`, chỉ cần **nhấp đúp chuột vào file `startPythonServer.bat`**:
- Hệ thống tự động cài đặt gói cần thiết và khởi động Uvicorn ASGI Server tại `http://localhost:5000`.

---

### Cách 2: Khởi chạy thủ công bằng Terminal:
```bash
# 1. Cài đặt các thư viện cần thiết
pip install -r requirements.txt

# 2. Khởi chạy máy chủ FastAPI & Socket.IO
python -m server.main
```
- Server hoạt động tại: **`http://localhost:5000`**

---

## 💾 CƠ SỞ DỮ LIỆU & NẠP DỮ LIỆU MẪU (MOCK DATA)

Hệ thống đã chuẩn bị sẵn bộ dữ liệu mẫu gồm 27 tài khoản, 23 bài viết tâm sự kèm tranh minh họa, bình luận, và nhật ký cảnh báo an toàn.

Để nạp mới hoặc làm sạch dữ liệu mẫu bất kỳ lúc nào, chỉ cần chạy lệnh:
```bash
python server/scripts/seedData.py
```
*(Nếu muốn nạp trực tiếp vào CSDL MySQL khi có MySQL cục bộ, hãy chạy `python server/scripts/seedMysql.py`).*

---

## 🔑 TÀI KHOẢN MẪU DÙNG ĐỂ DEMO & ĐÁNH GIÁ

| Tài khoản | Tên đăng nhập | Mật khẩu | Bút danh hiển thị | Vai trò (Role) | Chức năng kiểm thử |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Quản trị viên** | `admin` | `admin123` | Quản trị viên (Heli Admin) | `admin` | Vào tab **Quản trị**: Quản lý người dùng, xem nhật ký Safety Shield, khóa tài khoản tức thời |
| **Người dùng mẫu** | `demouser` | `123456` | Ánh Trăng | `user` | Đăng bài, xem bài riêng tư "Chỉ mình tôi", thích bài, lưu bài viết |
| **Cộng đồng 1** | `hoami_trang` | `123456` | Họa Mi Trắng | `user` | Bài viết Biết ơn (bác tài xế xe buýt) |
| **Cộng đồng 2** | `sinhvien_it2026` | `123456` | Sinh Viên Năm Cuối | `user` | Bài viết Áp lực đồ án DACS4 |
| **Tài khoản Khách** | *(Tự sinh)* | *(Dùng mã)* | *Anonymous_XXXX* | `user` | Khôi phục bằng Recovery Code $O(1)$ |

---

## 🧪 KỊCH BẢN KIỂM THỬ THỰC NGHIỆM ĐỒ ÁN (TEST SCENARIOS)

### Kịch bản 1: Đăng bài viết kèm tranh minh họa cảm xúc & AI Auto-Duyệt
1. Đăng nhập với tài khoản `demouser` / `123456`.
2. Nhấn nút **Chia sẻ tâm sự mới**.
3. Chọn nhãn tâm trạng: `Áp lực`, nhập nội dung chia sẻ.
4. Chọn hình minh họa phong phú hoặc tải lên ảnh.
5. Nhấn **Chia sẻ tâm sự** -> AI kiểm duyệt tự động thông qua và bài viết xuất hiện trên bảng tin cộng đồng.

### Kịch bản 2: Bài viết riêng tư "Chỉ mình tôi" (Therapeutic Diary)
1. Trong modal đăng bài, bấm chuyển chế độ từ **Công khai** sang **Riêng tư**.
2. Đăng bài -> Bài viết được lưu với nhãn `Chỉ mình tôi`.
3. Kiểm tra: Bài viết này chỉ hiển thị trong tab **Bài viết của tôi** của chính tác giả, hoàn toàn không xuất hiện trên Bảng tin công cộng.

### Kịch bản 3: Tương tác Cộng đồng, Bình luận đa cấp & Chuông thông báo
1. Nhấn nút **Trái tim** để bày tỏ sự đồng cảm -> Bộ đếm tăng tức thì.
2. Nhấn nút **Lưu bài** để đưa bài viết vào thư viện đã lưu (`/saved`).
3. Nhấn **Bình luận** -> Nhập phản hồi. Chuông thông báo của tác giả bài viết tự động cập nhật số lượng thông báo chưa đọc.

### Kịch bản 4: Phòng Chat 1-1 P2P WebRTC, HeliPeerChat & AI Safety Shield
1. Vào mục **Chat** (`/chat`), hệ thống hiển thị danh sách người đang sẵn sàng lắng nghe cùng 3 Trợ lý AI thường trực.
2. Người dùng có thể bật chế độ **"Sẵn sàng lắng nghe"** để người khác kết nối.
3. Khi 2 máy khách kết nối, module `HeliPeerChat` khởi tạo kênh `RTCDataChannel` mã hóa đầu cuối.
4. Trong cuộc hội thoại, nếu xuất hiện tin nhắn có yếu tố đáng ngờ hoặc rủ rê vượt biên/lừa đảo tài chính, bấm **AI Safety Shield**:
   - Cảnh báo cấp độ **DANGER** hoặc **WARNING**.
   - Cung cấp nút liên hệ khẩn cấp tới **Tổng đài Quốc gia 111** và **Đường dây nóng 1900 6006**.
   - Tin nhắn lưu trữ thuần túy trong RAM trình duyệt, không lưu trữ vào máy chủ (Zero Server Storage).

### Kịch bản 5: Bảng điều khiển Quản trị Admin & Khóa tài khoản tức thời
1. Đăng nhập tài khoản `admin` / `admin123` và vào tab **Quản trị** (`/admin`).
2. Xem thống kê người dùng, bài viết, bình luận và báo cáo.
3. Khi phát hiện vi phạm, nhấn **Khóa tài khoản**. Máy chủ lập tức phát lệnh ngắt socket, buộc máy khách đối tượng đăng xuất trong vòng **< 500ms**.

---

## 📄 HỒ SƠ TÀI LIỆU BẢO VỆ ĐỒ ÁN (THESIS ARTIFACTS)

Tất cả các tài liệu chính thức đều được đặt tại thư mục [`docs/`](file:///D:/DACS4/docs/):
- **Báo cáo tốt nghiệp hoàn chỉnh:** [`docs/report/BAO_CAO_DACS4_24ITE047_24ITE034.docx`](file:///D:/DACS4/docs/report/BAO_CAO_DACS4_24ITE047_24ITE034.docx) *(Chuẩn in ấn 4 chương VKU, font Times New Roman, danh mục hình vẽ & bảng biểu)*.
- **Bản trình chiếu Slide bảo vệ Web (Tiếng Anh):** [`docs/slides/slides.html`](file:///D:/DACS4/docs/slides/slides.html) *(Mở trực tiếp trên Chrome/Edge để thuyết trình trước Hội đồng)*.
- **Bản Slide Marp Markdown:** [`docs/slides/SLIDES_DEFENSE_PRESENTATION_EN.md`](file:///D:/DACS4/docs/slides/SLIDES_DEFENSE_PRESENTATION_EN.md).
- **Bộ 3 sơ đồ chuyên sâu Lập trình Mạng:**
  - [`Figure_Net_1_Hybrid_P2P_Architecture.drawio`](file:///D:/DACS4/docs/diagrams/figures/Figure_Net_1_Hybrid_P2P_Architecture.drawio)
  - [`Figure_Net_2_OSI_TCPIP_Protocol_Stack.drawio`](file:///D:/DACS4/docs/diagrams/figures/Figure_Net_2_OSI_TCPIP_Protocol_Stack.drawio)
  - [`Figure_Net_3_WebRTC_NAT_Signaling_Flow.drawio`](file:///D:/DACS4/docs/diagrams/figures/Figure_Net_3_WebRTC_NAT_Signaling_Flow.drawio)
- **14 Sơ đồ thiết kế hệ thống Draw.io:** Đặt tên và đánh số theo đúng chuẩn format học thuật VKU (`Figure_1` đến `Figure_9`) tại [`docs/diagrams/figures/`](file:///D:/DACS4/docs/diagrams/figures/) và bản ảnh PNG tại [`docs/diagrams/rendered/`](file:///D:/DACS4/docs/diagrams/rendered/).

---

## 🌐 TRIỂN KHAI CÔNG KHAI TRÊN RENDER (PUBLIC LINK)

Hệ thống đã tích hợp sẵn file [`render.yaml`](render.yaml) (Render Blueprint) để đưa ứng dụng lên Internet với đường link HTTPS công khai (`https://<ten-dich-vu>.onrender.com`):

1. Đẩy mã nguồn mới nhất lên GitHub (`git push origin main`).
2. Đăng nhập [Render Dashboard](https://dashboard.render.com) -> **New +** -> **Blueprint** (hoặc **Web Service**), chọn repository `DACS4`.
3. Render tự động nhận cấu hình từ `render.yaml`:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn server.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"`
   - **Health Check:** `/`
4. Nhập các biến môi trường bảo mật khi Render yêu cầu:
   - `GEMINI_API_KEY`: API Key Google Gemini (tùy chọn; bỏ trống vẫn chạy Heuristic Fallback).
   - `ADMIN_PASSWORD`: Mật khẩu quản trị cho tài khoản `admin`.
   - *(Lưu ý WebRTC 2 người khác mạng Wi-Fi/4G)*: Nếu cần chat P2P qua NAT nghiêm ngặt, bổ sung `TURN_SERVER_URL`, `TURN_USERNAME`, `TURN_CREDENTIAL`.

---

## 🤝 LỜI CẢM ƠN
Nhóm tác giả xin chân thành cảm ơn sự hướng dẫn tận tâm và định hướng khoa học quý báu của **TS. Lý Quỳnh Trân** cùng quý Thầy, Cô Khoa Khoa học Máy tính - Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn (**VKU**) đã hỗ trợ chúng em hoàn thành xuất sắc đồ án này.
