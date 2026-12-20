import json
import os
import threading
from pathlib import Path
from datetime import datetime
import pymysql
from pymysql.cursors import DictCursor
from server.config import env

db_mode = "local"  # 'mysql' or 'local'
mysql_pool = None
_store_lock = threading.RLock()

# Ưu tiên lưu trong thư mục của Python server (server/data/store.json)
PYTHON_STORE_FILE = Path(__file__).resolve().parent.parent / "data" / "store.json"
LEGACY_STORE_FILE = Path(__file__).resolve().parent.parent.parent / "server" / "data" / "store.json"
LOCAL_STORE_FILE = PYTHON_STORE_FILE if PYTHON_STORE_FILE.exists() else LEGACY_STORE_FILE

INITIAL_LOCAL_STORE = {
    "users": [],
    "posts": [],
    "comments": [],
    "postLikes": [],
    "post_likes": [],
    "savedPosts": [],
    "saved_posts": [],
    "postReports": [],
    "post_reports": [],
    "user_reports": [],
    "user_blocks": [],
    "aiChatSessions": [],
    "ai_chat_sessions": [],
    "aiChatMessages": [],
    "ai_chat_messages": [],
    "mood_logs": [],
    "safetyShieldLogs": [],
    "safety_shield_logs": [],
    "admin_logs": [],
    "chat_sessions": [],
    "notifications": [],
    "serverAuditLogs": [],
    "server_audit_logs": []
}

def get_db_mode():
    return db_mode

def get_local_store():
    with _store_lock:
        if not LOCAL_STORE_FILE.exists():
            LOCAL_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(LOCAL_STORE_FILE, "w", encoding="utf-8") as f:
                json.dump(INITIAL_LOCAL_STORE, f, ensure_ascii=False, indent=2)
            return dict(INITIAL_LOCAL_STORE)
        try:
            with open(LOCAL_STORE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            mutated = False
            for k in INITIAL_LOCAL_STORE.keys():
                if k not in data or not isinstance(data[k], list):
                    data[k] = []
                    mutated = True
            if mutated:
                save_local_store(data)
            return data
        except Exception as e:
            print(f"[DB] Lỗi đọc local store, dùng bản mặc định: {e}")
            return dict(INITIAL_LOCAL_STORE)

def save_local_store(data):
    with _store_lock:
        LOCAL_STORE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp_file = LOCAL_STORE_FILE.with_suffix(".json.tmp")
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp_file, LOCAL_STORE_FILE)

def get_mysql_conn():
    connect_kwargs = {
        "host": env.DB_HOST,
        "port": env.DB_PORT,
        "user": env.DB_USER,
        "password": env.DB_PASSWORD,
        "database": env.DB_NAME,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": True,
        "connect_timeout": 5,
    }
    if env.DB_SSL:
        connect_kwargs["ssl"] = {"ssl": {}}
    return pymysql.connect(**connect_kwargs)

def _activate_local_fallback(reason: str):
    """Switch DB mode to JSON store and guarantee a default admin account exists."""
    global db_mode
    db_mode = "local"
    print(f"[DB Status: LOCAL_FALLBACK] {reason}")
    print(f"[DB] Đang sử dụng Local Persistent Store ({LOCAL_STORE_FILE}).")

    store = get_local_store()
    existing_admin = next((u for u in store["users"] if u.get("role") == "admin"), None)
    if not existing_admin:
        now_iso = datetime.utcnow().isoformat()
        store["users"].append({
            "id": "admin-master-id",
            "username": env.ADMIN_USERNAME,
            "anonymous_name": "Quản trị viên (Admin)",
            "anonymousName": "Quản trị viên (Admin)",
            "password_hash": env.ADMIN_PASSWORD_HASH,
            "passwordHash": env.ADMIN_PASSWORD_HASH,
            "role": "admin",
            "status": "ACTIVE",
            "is_guest": False,
            "isGuest": False,
            "created_at": now_iso,
            "createdAt": now_iso,
        })
        save_local_store(store)
        print(f"[DB] Đã khởi tạo tài khoản Admin mặc định trong Local Store (username: {env.ADMIN_USERNAME})")

def init_db():
    global db_mode
    use_json_only = env.STORE_BACKEND == "json" or (
        env.IS_RENDER and env.DB_HOST in ("localhost", "127.0.0.1") and env.DB_USE_FALLBACK
    )
    if use_json_only:
        _activate_local_fallback("Chế độ Local JSON Store được kích hoạt cho môi trường triển khai.")
        return

    print(f"[DB] Đang thử kết nối tới MySQL tại {env.DB_HOST}:{env.DB_PORT}...")
    try:
        # 1. Thử tạo database nếu chưa có
        root_kwargs = {
            "host": env.DB_HOST,
            "port": env.DB_PORT,
            "user": env.DB_USER,
            "password": env.DB_PASSWORD,
            "charset": "utf8mb4",
            "connect_timeout": 3,
        }
        if env.DB_SSL:
            root_kwargs["ssl"] = {"ssl": {}}
        root_conn = pymysql.connect(**root_kwargs)
        with root_conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{env.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
        root_conn.close()

        # 2. Kết nối vào database để tạo các bảng theo chuẩn camelCase
        conn = get_mysql_conn()
        with conn.cursor() as cur:
            # Users
            cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id VARCHAR(36) PRIMARY KEY,
                username VARCHAR(50) UNIQUE NULL,
                anonymousName VARCHAR(50) NOT NULL,
                avatarUrl VARCHAR(255) NULL,
                bio TEXT NULL,
                recoveryEmail VARCHAR(100) NULL,
                recoveryTokenHash VARCHAR(64) NULL,
                recoveryCodeHash VARCHAR(255) NULL,
                passwordHash VARCHAR(255) NULL,
                role ENUM('user', 'admin') DEFAULT 'user',
                status ENUM('ACTIVE', 'SUSPENDED', 'DELETED') DEFAULT 'ACTIVE',
                isGuest BOOLEAN DEFAULT FALSE,
                lastLoginAt TIMESTAMP NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_users_username (username),
                INDEX idx_users_role (role),
                INDEX idx_users_status (status),
                INDEX idx_users_recovery_token (recoveryTokenHash)
            );
            """)

            # Posts
            cur.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id VARCHAR(36) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                moodTag VARCHAR(30) DEFAULT 'Buồn bã',
                content TEXT NOT NULL,
                imageUrl VARCHAR(500) NULL,
                isPrivate BOOLEAN DEFAULT FALSE,
                status ENUM('PENDING', 'APPROVED', 'REJECTED') DEFAULT 'PENDING',
                rejectionReason VARCHAR(255) NULL,
                aiCategory VARCHAR(30) DEFAULT NULL,
                aiSeverity VARCHAR(20) DEFAULT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # Comments
            cur.execute("""
            CREATE TABLE IF NOT EXISTS comments (
                id VARCHAR(36) PRIMARY KEY,
                postId VARCHAR(36) NOT NULL,
                parentId VARCHAR(36) NULL,
                userId VARCHAR(36) NULL,
                authorName VARCHAR(50) NOT NULL,
                content TEXT NOT NULL,
                isAiBot BOOLEAN DEFAULT FALSE,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE CASCADE,
                FOREIGN KEY (parentId) REFERENCES comments(id) ON DELETE CASCADE,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE SET NULL
            );
            """)

            # Post Likes & Saves (camelCase)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS postLikes (
                id VARCHAR(36) PRIMARY KEY,
                postId VARCHAR(36) NOT NULL,
                userId VARCHAR(36) NOT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_post_user_like (postId, userId),
                FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE CASCADE,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS savedPosts (
                id VARCHAR(36) PRIMARY KEY,
                postId VARCHAR(36) NOT NULL,
                userId VARCHAR(36) NOT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_post_user_save (postId, userId),
                FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE CASCADE,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # Reports
            cur.execute("""
            CREATE TABLE IF NOT EXISTS postReports (
                id VARCHAR(36) PRIMARY KEY,
                postId VARCHAR(36) NULL,
                reportType ENUM('POST', 'P2P_CHAT') NOT NULL DEFAULT 'POST',
                targetUserId VARCHAR(36) DEFAULT NULL,
                postSnapshot TEXT NULL,
                reporterId VARCHAR(36) NOT NULL,
                reason VARCHAR(255) NOT NULL,
                details TEXT NULL,
                status ENUM('PENDING', 'REVIEWING', 'RESOLVED', 'REJECTED') DEFAULT 'PENDING',
                resolvedBy VARCHAR(36) NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE SET NULL,
                FOREIGN KEY (reporterId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # Safety logs
            cur.execute("""
            CREATE TABLE IF NOT EXISTS safetyShieldLogs (
                id VARCHAR(36) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                riskLevel ENUM('SAFE', 'WARNING', 'DANGER') NOT NULL,
                emergencyAlert BOOLEAN DEFAULT FALSE,
                flaggedIssues TEXT NULL,
                advice TEXT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            # Chat sessions
            cur.execute("""
            CREATE TABLE IF NOT EXISTS chatSessions (
                id VARCHAR(36) PRIMARY KEY,
                peerAId VARCHAR(36) NOT NULL,
                peerBId VARCHAR(36) NULL,
                topic VARCHAR(50) DEFAULT 'Tất cả',
                status ENUM('WAITING', 'CONNECTED', 'CLOSED') DEFAULT 'WAITING',
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)

            # AI Chat Sessions & Messages
            cur.execute("""
            CREATE TABLE IF NOT EXISTS aiChatSessions (
                id VARCHAR(50) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                title VARCHAR(255) NOT NULL DEFAULT 'Tâm sự cùng Trợ lý AI Heli',
                botId VARCHAR(50) NOT NULL DEFAULT 'seeker_mock_heli',
                botName VARCHAR(100) NOT NULL DEFAULT 'Trợ lý AI Heli',
                dominantMood VARCHAR(50) DEFAULT 'Đồng cảm',
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS aiChatMessages (
                id VARCHAR(50) PRIMARY KEY,
                sessionId VARCHAR(50) NOT NULL,
                sender VARCHAR(20) NOT NULL,
                content TEXT NULL,
                message TEXT NOT NULL,
                emotionDetected VARCHAR(100) NULL,
                topicDetected VARCHAR(255) NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (sessionId) REFERENCES aiChatSessions(id) ON DELETE CASCADE
            );
            """)

            # Notifications (camelCase)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                id VARCHAR(36) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                title VARCHAR(150) NOT NULL,
                message TEXT NOT NULL,
                type VARCHAR(50) DEFAULT 'INFO',
                link VARCHAR(255) NULL,
                isRead BOOLEAN DEFAULT FALSE,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE,
                INDEX idx_notif_user (userId),
                INDEX idx_notif_read (isRead)
            );
            """)

            # Mood Logs & Challenge Logs
            cur.execute("""
            CREATE TABLE IF NOT EXISTS moodLogs (
                id VARCHAR(36) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                mood VARCHAR(30) NOT NULL,
                intensity INT DEFAULT 3,
                note TEXT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE,
                INDEX idx_mood_user (userId),
                INDEX idx_mood_created (createdAt)
            );
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS challengeLogs (
                id VARCHAR(36) PRIMARY KEY,
                userId VARCHAR(36) NOT NULL,
                dayIndex INT NOT NULL,
                completedDate VARCHAR(20) NOT NULL,
                subTasks TEXT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_user_day (userId, dayIndex),
                FOREIGN KEY (userId) REFERENCES users(id) ON DELETE CASCADE
            );
            """)

            cur.execute("""
            CREATE TABLE IF NOT EXISTS serverAuditLogs (
                id VARCHAR(36) PRIMARY KEY,
                connId VARCHAR(40) NULL,
                ipAddress VARCHAR(64) NULL,
                port INT NULL,
                userId VARCHAR(36) NULL,
                anonymousName VARCHAR(100) NULL,
                eventType VARCHAR(40) NOT NULL,
                details TEXT NULL,
                createdAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_audit_created (createdAt),
                INDEX idx_audit_event (eventType),
                INDEX idx_audit_user (userId)
            );
            """)

            try:
                cur.execute("ALTER TABLE challengeLogs ADD COLUMN subTasks TEXT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE aiChatMessages ADD COLUMN content TEXT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE postReports ADD COLUMN postSnapshot TEXT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE posts ADD COLUMN aiCategory VARCHAR(30) DEFAULT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE posts ADD COLUMN aiSeverity VARCHAR(20) DEFAULT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE postReports ADD COLUMN reportType ENUM('POST', 'P2P_CHAT') NOT NULL DEFAULT 'POST'")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE postReports ADD COLUMN targetUserId VARCHAR(36) DEFAULT NULL")
            except Exception:
                pass
            try:
                cur.execute("ALTER TABLE postReports MODIFY postId VARCHAR(36) NULL")
                cur.execute("ALTER TABLE postReports DROP FOREIGN KEY postReports_ibfk_1")
                cur.execute("ALTER TABLE postReports ADD CONSTRAINT fk_reports_post FOREIGN KEY (postId) REFERENCES posts(id) ON DELETE SET NULL")
            except Exception:
                pass

            try:
                cur.execute("ALTER TABLE posts MODIFY createdAt TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3)")
                cur.execute("ALTER TABLE savedPosts MODIFY createdAt TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3)")
                cur.execute("ALTER TABLE comments MODIFY createdAt TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3)")
                cur.execute("ALTER TABLE postLikes MODIFY createdAt TIMESTAMP(3) DEFAULT CURRENT_TIMESTAMP(3)")
            except Exception:
                pass

            # Tương thích ngược: Views cho các bảng snake_case
            try:
                cur.execute("CREATE OR REPLACE VIEW user_notifications AS SELECT id, userId as user_id, title, message, type, link, isRead as is_read, createdAt as created_at FROM notifications")
                cur.execute("CREATE OR REPLACE VIEW post_likes AS SELECT id, postId as post_id, userId as user_id, createdAt as created_at FROM postLikes")
                cur.execute("CREATE OR REPLACE VIEW saved_posts AS SELECT id, postId as post_id, userId as user_id, createdAt as created_at FROM savedPosts")
                cur.execute("CREATE OR REPLACE VIEW post_reports AS SELECT id, postId as post_id, reportType as report_type, targetUserId as target_user_id, reporterId as reporter_id, reason, details, status, resolvedBy as resolved_by, createdAt as created_at, updatedAt as updated_at FROM postReports")
                cur.execute("CREATE OR REPLACE VIEW safety_shield_logs AS SELECT id, userId as user_id, riskLevel as risk_level, emergencyAlert as emergency_alert, flaggedIssues as flagged_issues, advice, createdAt as created_at FROM safetyShieldLogs")
                cur.execute("CREATE OR REPLACE VIEW chat_sessions AS SELECT id, peerAId as peer_a_id, peerBId as peer_b_id, status, createdAt as created_at FROM chatSessions")
                cur.execute("CREATE OR REPLACE VIEW ai_chat_sessions AS SELECT id, userId as user_id, botId as bot_id, botName as bot_name, dominantMood as dominant_mood, createdAt as created_at, updatedAt as updated_at FROM aiChatSessions")
                cur.execute("CREATE OR REPLACE VIEW ai_chat_messages AS SELECT id, sessionId as session_id, sender, message, message as content, emotionDetected as emotion_detected, topicDetected as topic_detected, createdAt as created_at FROM aiChatMessages")
                cur.execute("CREATE OR REPLACE VIEW server_audit_logs AS SELECT id, connId as conn_id, ipAddress as ip_address, port, userId as user_id, anonymousName as anonymous_name, eventType as event_type, details, createdAt as created_at FROM serverAuditLogs")
            except Exception:
                pass

            # Kiểm tra Admin mặc định
            cur.execute("SELECT * FROM users WHERE role = 'admin'")
            admin_rows = cur.fetchall()
            if not admin_rows:
                cur.execute(
                    "INSERT INTO users (id, username, anonymousName, passwordHash, role, status, isGuest) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    ("admin-master-id", "admin", "Quản trị viên (Admin)", env.ADMIN_PASSWORD_HASH, "admin", "ACTIVE", False)
                )
                print("[DB] Đã khởi tạo tài khoản Admin mặc định vào MySQL (username: admin)")

        conn.close()
        db_mode = "mysql"
        print(f"[DB Status: MYSQL] Kết nối thành công CSDL: {env.DB_NAME}")

    except Exception as error:
        if env.DB_USE_FALLBACK:
            _activate_local_fallback(f"Không thể kết nối MySQL ({error}).")
        else:
            print(f"[DB FATAL] Không thể kết nối MySQL và DB_USE_FALLBACK=false: {error}")
            raise error
