# HELI - ANONYMOUS MENTAL WELLNESS & SAFETY PLATFORM
### HỆ THỐNG CHIA SẺ TÂM SỰ & HỖ TRỢ TÂM LÝ — PHIÊN BẢN DESKTOP HYBRID P2P THUẦN TCP (`HELI-TCP/1.0`)

---

## 🖥️ KIẾN TRÚC HYBRID P2P TCP 2 MÁY (`Tracker Port 9000` + `Direct P2P` + `Relay Fallback`)

Hệ thống gồm **2 ứng dụng Desktop thuần Python (`tkinter` + `Pillow`)** sử dụng giao thức khung độ dài `HELI-TCP/1.0` (`[4 byte uint32 BE] + [JSON UTF-8]`, `TCP_NODELAY = 1`) với mô hình **Hybrid P2P TCP**:

```
[ Máy 2: Client (client/app.py) ] <=== Direct P2P TCP (HELI-TCP/1.0 + HMAC-SHA256) ===> [ Máy 2': Client (client/app.py) ]
     (HeliPeerNode: 0.0.0.0:0)           (0 bytes đi qua Server RAM / CSDL)                   (HeliPeerNode: 0.0.0.0:0)
               \                                                                                  /
                \--- TCP Control & Relay Fallback (Port 9000: HELI-TCP/1.0) ---------------------/
                                                     |
                                                     v
                                  [ Máy 1: Server Tracker (server/app.py: 0.0.0.0:9000) ]
                                  - Auth (JWT + Recovery Code O(1)), Feed, AI Moderation
                                  - Signaling (chat.match_found) & Relay Fallback RAM-only
                                  - Tab 1–4: Tracker Peers, Hybrid P2P/Relay, Báo cáo, AI Audit
```

- **Tracker Server (`server/` — Port `9000`):** Xác thực JWT, khôi phục tài khoản ẩn danh HMAC-SHA256 ($O(1)$), Bảng tin tâm sự, Kiểm duyệt AI 2 lớp, Trợ lý AI Buddy (`ai.*`), danh sách Seeker ẩn IP thô (`chat.seekers.list` chỉ trả `p2pReady: bool`; `peerEndpoints` + `p2pSecret` 64-hex chỉ trao đổi riêng trong `chat.match_found`), và đóng vai trò **Relay RAM-only** khi không bắt tay được P2P trực tiếp.
- **🟢 Direct P2P (`client/p2p_node.py` — Dynamic Peer TCP Port `0.0.0.0:0`):** Mỗi Client mở sẵn 1 cổng TCP động để peer đối diện bắt tay xác thực lẫn nhau bằng challenge-response **HMAC-SHA256**. Toàn bộ tin nhắn `p2p.message` đi thẳng Peer ↔ Peer (**0 bytes** lưu ở Server RAM hay CSDL). Nếu Tracker tạm dừng/khởi động lại (`server.shutting_down`), cuộc trò chuyện **P2P Direct vẫn sống bình thường** và tự đồng bộ lại metadata phòng qua `chat.p2p.sync` khi kết nối lại Tracker.
- **🟡 Relay Fallback (`chat.relay.send`):** Nếu kết nối trực tiếp tới cổng Peer bị chặn bởi Firewall/NAT sau `< 3.5s` (hoặc peer không mở cổng P2P `p2pListenPort=0`), phiên tự chuyển sang **Relay RAM-only** qua Server (`0 bytes` ghi xuống MySQL/ổ đĩa; tự xóa sạch khi rời phòng hoặc Admin đóng phòng).
- **🛡️ AI Moderation, Báo cáo P2P & Active Socket Lockout:**
  - Tự động kiểm duyệt bài viết & bình luận (`AI_MOD_APPROVED`, `AI_MOD_REJECTED`, `AI_MOD_CRISIS`, `AI_COMMENT_REJECTED`); nội dung khủng hoảng hiển thị hộp thoại hỗ trợ Tổng đài **111** & Đường dây nóng **1900 6006**.
  - Client có thể gửi **Báo cáo Chat P2P** (`chat.p2p_report`, đính kèm tối đa 15 tin nhắn gần nhất) ngay cả sau khi đối phương rời phòng; Admin xử lý tại Server Manager (**Khóa tài khoản** trên `targetUserId` → phát `server.force_disconnect` khóa Socket & dừng `HeliPeerNode` tức thời).

---

## 📁 CẤU TRÚC THƯ MỤC DỰ ÁN (TÁCH RẠCH CLIENT / SERVER / SHARED)

```text
DACS4/
├── client/                                # Mã nguồn chạy trên Máy Client (Máy 2)
│   ├── app.py                             # Giao diện Desktop Client (HeliClientApp)
│   ├── dialogs.py                         # Hộp thoại tạo bài, bình luận, báo cáo, hotline 111
│   ├── tcp_client.py                      # Kết nối persistent HELI-TCP/1.0 tới Server Tracker
│   └── p2p_node.py                        # Peer Node lắng nghe/kết nối Direct P2P + HMAC-SHA256
│
├── server/                                # Mã nguồn chạy trên Máy Server (Máy 1)
│   ├── app.py                             # Giao diện HELI Server Manager (HeliServerApp)
│   ├── config/                            # env.py, db.py (MySQL 8.0 & JSON Fallback)
│   ├── data/                              # store.json (Local persistent store)
│   ├── models/                            # 10 model CSDL (user, post, comment, safety, mood, admin...)
│   ├── services/                          # geminiClient, aiModerationService, aiChatService, safetyShieldService
│   ├── tcp/                               # tcp_server.py, handlers.py, server_state.py, presets.py
│   └── scripts/                           # seedData.py, seedMysql.py, generate_desktop_pngs.py
│
├── shared/                                # Thành phần dùng chung cả Client & Server
│   ├── protocol.py                        # Định khung HELI-TCP/1.0 ([4B uint32 BE] + JSON UTF-8)
│   ├── theme.py                           # Bộ màu, font, widget Tkinter dùng chung
│   ├── assets.py                          # Loader ảnh PNG an toàn (preset + media.fetch cache)
│   ├── safety_heuristic.py                # Phân tích rủi ro Safety Shield offline cho P2P Client
│   └── desktop_png/                       # 18 avatar PNG + 20 ảnh minh họa bài viết PNG
│
├── tests/                                 # Bộ kiểm thử pytest (TCP, P2P, UI, AI Moderation)
├── docs/                                  # Hồ sơ đồ án (report/, diagrams/rendered/, screenshots/)
├── database.sql                           # Schema CSDL MySQL & Dữ liệu mẫu
├── requirements.txt                       # Thư viện Python cần thiết
├── start_heli_server.bat                  # File batch 1-click khởi chạy Máy 1 (Server)
├── start_heli_client.bat                  # File batch 1-click khởi chạy Máy 2 (Client)
├── pytest.ini                             # Cấu hình pytest
└── .env.example                           # Mẫu cấu hình biến môi trường
```

---

## 🚀 HƯỚNG DẪN KHỞI CHẠY TRÊN 2 MÁY

### Yêu cầu tiên quyết:
- **Python**: Phiên bản 3.10 trở lên (`pip install -r requirements.txt`).
- **MySQL**: Phiên bản 8.0 (tùy chọn; hệ thống tự động fallback sử dụng `server/data/store.json` nên không bắt buộc cài MySQL khi demo nghiệm thu).

### 1. Khởi chạy ứng dụng
1. **Trên Máy 1 (Server Tracker & Quản lý):**
   - Nhấp đúp [`start_heli_server.bat`](start_heli_server.bat) hoặc chạy `python -m server.app`.
   - **HELI Server Manager** tự khởi động TCP Tracker (`0.0.0.0:9000`) và hiển thị sẵn **IP LAN** (ví dụ `192.168.1.15`).
2. **Trên Máy 2 (và các máy Client cùng LAN / Radmin VPN / ZeroTier):**
   - Nhấp đúp [`start_heli_client.bat`](start_heli_client.bat) hoặc chạy `python -m client.app`.
   - Nhập **IP của Máy 1** và Port **`9000`** → bấm **Kết nối** → Đăng nhập / Đăng ký / Khách ẩn danh.

### 2. Cấu hình Windows Firewall cho cả Máy 1 và Máy 2
- **Trên Máy 1 (Server Tracker):** Mở Inbound TCP Port **`9000`** bằng **PowerShell (Admin)**:
  ```powershell
  New-NetFirewallRule -DisplayName "HELI Tracker TCP 9000" -Direction Inbound -LocalPort 9000 -Protocol TCP -Action Allow
  ```
- **Trên Máy 2 / các máy Client (Peer P2P Direct):** Cho phép tiến trình `python.exe` nhận kết nối Inbound trên máy Client để hai máy bắt tay **🟢 P2P Direct** trực tiếp:
  ```powershell
  $pyPath = (Get-Command python).Source
  New-NetFirewallRule -DisplayName "HELI P2P Client Inbound" -Direction Inbound -Program $pyPath -Protocol TCP -Action Allow
  ```
  *(Lưu ý: Nếu dùng môi trường ảo `.venv`, thay `$pyPath` bằng đường dẫn tới `.venv\Scripts\python.exe`. Nếu mạng chặn Inbound hoàn toàn, hệ thống tự fallback sang **🟡 Relay RAM** qua cổng 9000.)*

---

## 💾 CƠ SỞ DỮ LIỆU & NẠP DỮ LIỆU MẪU

Để nạp mới hoặc làm sạch dữ liệu mẫu trong `server/data/store.json`:
```bash
python -m server.scripts.seedData
```
*(Nếu muốn nạp trực tiếp vào CSDL MySQL khi có MySQL cục bộ, chạy `python -m server.scripts.seedMysql`.)*

---

## 🔑 TÀI KHOẢN MẪU DÙNG ĐỂ DEMO & ĐÁNH GIÁ

| Tài khoản | Tên đăng nhập | Mật khẩu | Bút danh hiển thị | Vai trò (Role) | Chức năng kiểm thử |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Quản trị viên** | `admin` | `admin123` | Quản trị viên (Heli Admin) | `admin` | Giám sát tại Server Manager: quản lý người dùng, bài viết, báo cáo P2P, khóa tài khoản tức thời |
| **Người dùng mẫu** | `demouser` | `123456` | Ánh Trăng | `user` | Đăng bài, xem bài riêng tư "Chỉ mình tôi", thích/lưu bài viết, mood & relax |
| **Cộng đồng 1** | `hoami_trang` | `123456` | Họa Mi Trắng | `user` | Tài khoản cộng đồng mẫu |
| **Cộng đồng 2** | `sinhvien_it2026` | `123456` | Sinh Viên Năm Cuối | `user` | Tài khoản cộng đồng mẫu |
| **Tài khoản Khách** | *(Tự sinh)* | *(Dùng mã)* | *Anonymous_XXXX* | `user` | Khôi phục bằng Recovery Code $O(1)$ |

---

## 🧪 KIỂM THỬ TỰ ĐỘNG

Chạy toàn bộ bộ test (TCP protocol, Hybrid P2P Direct & Relay, AI Moderation, Admin Inspector, UI Smoke):
```bash
python -m pytest -q
```

---

## 🎓 THÔNG TIN ĐỒ ÁN & TÀI LIỆU
- **Cơ sở đào tạo:** Trường Đại học Công nghệ Thông tin và Truyền thông Việt - Hàn (**VKU**), Đại học Đà Nẵng
- **Khoa:** Khoa học Máy tính — **Lớp:** 24GITe
- **Học phần:** Đồ án Chuyên ngành 4 (DACS4)
- **Đề tài:** *Hệ thống chia sẻ tâm sự ẩn danh hỗ trợ giải tỏa tâm lý ứng dụng mô hình Hybrid P2P và AI kiểm duyệt nội dung*
- **Sinh viên thực hiện:**
  1. **Trương Minh Nhật Khánh** – Mã SV: **24ITE047**
  2. **Lê Thị Hồng Hạnh** – Mã SV: **24ITE034**
- **Cán bộ hướng dẫn:** **TS. Lý Quỳnh Trân**
- **Tài liệu đính kèm trong [`docs/`](docs/):**
  - Báo cáo: [`docs/report/BAO_CAO_DACS4_24GITe_HELI_OSI_TCP.docx`](docs/report/BAO_CAO_DACS4_24GITe_HELI_OSI_TCP.docx)
  - Sơ đồ kiến trúc & UML: [`docs/diagrams/rendered/`](docs/diagrams/rendered/)
  - Ảnh giao diện Desktop: [`docs/screenshots/`](docs/screenshots/)
