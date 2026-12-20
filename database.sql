-- =========================================================================
-- DATABASE: HELI - HỆ THỐNG TÂM SỰ ẨN DANH HYBRID P2P & TRỢ LÝ AI AN TOÀN
-- Bảng mã: UTF8MB4 (Hỗ trợ tiếng Việt đầy đủ và Emoji cảm xúc)
-- Đặt tên Cơ sở Dữ liệu theo Quy tắc Bướu Lạc Đà (CamelCase)
-- =========================================================================

CREATE DATABASE IF NOT EXISTS dacs4
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE dacs4;

SET FOREIGN_KEY_CHECKS = 0;

-- 1. Bảng users
DROP TABLE IF EXISTS users;
CREATE TABLE users (
  id VARCHAR(36) NOT NULL COMMENT 'Mã định danh UUID v4',
  username VARCHAR(50) UNIQUE DEFAULT NULL COMMENT 'Tên đăng nhập',
  anonymousName VARCHAR(50) NOT NULL COMMENT 'Bút danh hiển thị ẩn danh',
  avatarUrl VARCHAR(255) DEFAULT NULL COMMENT 'Đường dẫn avatar SVG',
  bio TEXT DEFAULT NULL COMMENT 'Tiểu sử cá nhân',
  recoveryEmail VARCHAR(100) DEFAULT NULL COMMENT 'Email khôi phục',
  recoveryTokenHash VARCHAR(64) DEFAULT NULL COMMENT 'Hash token HMAC-SHA256 tra cứu O(1)',
  recoveryCodeHash VARCHAR(255) DEFAULT NULL COMMENT 'Mã khôi phục hash bcrypt',
  passwordHash VARCHAR(255) DEFAULT NULL COMMENT 'Mật khẩu hash bcrypt',
  role ENUM('user', 'admin') NOT NULL DEFAULT 'user' COMMENT 'Phân quyền',
  status ENUM('ACTIVE', 'SUSPENDED', 'DELETED') NOT NULL DEFAULT 'ACTIVE' COMMENT 'Trạng thái tài khoản',
  isGuest BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'Tài khoản khách ẩn danh',
  lastLoginAt TIMESTAMP NULL DEFAULT NULL COMMENT 'Lần đăng nhập gần nhất',
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Thời điểm tạo',
  updatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Thời điểm cập nhật',
  PRIMARY KEY (id),
  INDEX idx_users_username (username),
  INDEX idx_users_role (role),
  INDEX idx_users_status (status),
  INDEX idx_users_recovery_token (recoveryTokenHash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Bảng posts
DROP TABLE IF EXISTS posts;
CREATE TABLE posts (
  id VARCHAR(36) NOT NULL COMMENT 'Mã UUID v4 bài viết',
  userId VARCHAR(36) NOT NULL COMMENT 'ID người đăng',
  moodTag VARCHAR(30) NOT NULL DEFAULT 'Buồn bã' COMMENT 'Nhãn cảm xúc',
  content TEXT NOT NULL COMMENT 'Nội dung tâm sự',
  imageUrl VARCHAR(500) DEFAULT NULL COMMENT 'Ảnh minh họa SVG',
  isPrivate BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'Bài viết riêng tư chỉ mình tôi',
  status ENUM('PENDING', 'APPROVED', 'REJECTED') NOT NULL DEFAULT 'PENDING' COMMENT 'Trạng thái kiểm duyệt',
  rejectionReason VARCHAR(255) DEFAULT NULL COMMENT 'Lý do AI từ chối duyệt',
  aiCategory VARCHAR(30) DEFAULT NULL COMMENT 'Phân loại kiểm duyệt AI',
  aiSeverity VARCHAR(20) DEFAULT NULL COMMENT 'Mức độ rủi ro AI',
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Thời điểm đăng',
  updatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Thời điểm cập nhật',
  PRIMARY KEY (id),
  INDEX idx_posts_user_id (userId),
  INDEX idx_posts_status (status),
  INDEX idx_posts_created_at (createdAt DESC),
  CONSTRAINT fk_posts_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Bảng comments
DROP TABLE IF EXISTS comments;
CREATE TABLE comments (
  id VARCHAR(36) NOT NULL COMMENT 'Mã UUID v4 bình luận',
  postId VARCHAR(36) NOT NULL COMMENT 'Thuộc bài viết nào',
  parentId VARCHAR(36) DEFAULT NULL COMMENT 'Bình luận cha nếu là reply',
  userId VARCHAR(36) DEFAULT NULL COMMENT 'NULL nếu là bình luận từ AI bot',
  authorName VARCHAR(50) NOT NULL COMMENT 'Bút danh người bình luận',
  content TEXT NOT NULL COMMENT 'Nội dung bình luận',
  isAiBot BOOLEAN NOT NULL DEFAULT FALSE COMMENT 'TRUE nếu là AI Heli Buddy an ủi',
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Thời điểm bình luận',
  PRIMARY KEY (id),
  INDEX idx_comments_post_id (postId),
  INDEX idx_comments_parent_id (parentId),
  CONSTRAINT fk_comments_post FOREIGN KEY (postId) REFERENCES posts (id) ON DELETE CASCADE,
  CONSTRAINT fk_comments_parent FOREIGN KEY (parentId) REFERENCES comments (id) ON DELETE CASCADE,
  CONSTRAINT fk_comments_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Bảng postLikes
DROP TABLE IF EXISTS postLikes;
CREATE TABLE postLikes (
  id VARCHAR(36) NOT NULL,
  postId VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_post_user_like (postId, userId),
  CONSTRAINT fk_likes_post FOREIGN KEY (postId) REFERENCES posts (id) ON DELETE CASCADE,
  CONSTRAINT fk_likes_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Bảng savedPosts
DROP TABLE IF EXISTS savedPosts;
CREATE TABLE savedPosts (
  id VARCHAR(36) NOT NULL,
  postId VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_post_user_save (postId, userId),
  CONSTRAINT fk_saved_post FOREIGN KEY (postId) REFERENCES posts (id) ON DELETE CASCADE,
  CONSTRAINT fk_saved_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Bảng postReports
DROP TABLE IF EXISTS postReports;
CREATE TABLE postReports (
  id VARCHAR(36) NOT NULL,
  postId VARCHAR(36) DEFAULT NULL,
  reportType ENUM('POST', 'P2P_CHAT') NOT NULL DEFAULT 'POST',
  targetUserId VARCHAR(36) DEFAULT NULL,
  postSnapshot TEXT DEFAULT NULL,
  reporterId VARCHAR(36) NOT NULL,
  reason VARCHAR(255) NOT NULL,
  details TEXT DEFAULT NULL,
  status ENUM('PENDING', 'REVIEWING', 'RESOLVED', 'REJECTED') NOT NULL DEFAULT 'PENDING',
  resolvedBy VARCHAR(36) DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_reports_post FOREIGN KEY (postId) REFERENCES posts (id) ON DELETE SET NULL,
  CONSTRAINT fk_reports_reporter FOREIGN KEY (reporterId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Bảng safetyShieldLogs
DROP TABLE IF EXISTS safetyShieldLogs;
CREATE TABLE safetyShieldLogs (
  id VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  riskLevel ENUM('SAFE', 'WARNING', 'DANGER') NOT NULL,
  emergencyAlert BOOLEAN NOT NULL DEFAULT FALSE,
  flaggedIssues TEXT DEFAULT NULL,
  advice TEXT DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_safety_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Bảng chatSessions
DROP TABLE IF EXISTS chatSessions;
CREATE TABLE chatSessions (
  id VARCHAR(36) NOT NULL,
  peerAId VARCHAR(36) NOT NULL,
  peerBId VARCHAR(36) DEFAULT NULL,
  topic VARCHAR(50) DEFAULT 'Tất cả',
  status ENUM('WAITING', 'CONNECTED', 'CLOSED') NOT NULL DEFAULT 'WAITING',
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Bảng aiChatSessions & aiChatMessages
DROP TABLE IF EXISTS aiChatMessages;
DROP TABLE IF EXISTS aiChatSessions;

CREATE TABLE aiChatSessions (
  id VARCHAR(50) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  title VARCHAR(255) NOT NULL DEFAULT 'Tâm sự cùng Trợ lý AI Heli',
  botId VARCHAR(50) NOT NULL DEFAULT 'seeker_mock_heli',
  botName VARCHAR(100) NOT NULL DEFAULT 'Trợ lý AI Heli',
  dominantMood VARCHAR(50) DEFAULT 'Đồng cảm',
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updatedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_ai_session_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE aiChatMessages (
  id VARCHAR(50) NOT NULL,
  sessionId VARCHAR(50) NOT NULL,
  sender ENUM('user', 'heli') NOT NULL,
  content TEXT DEFAULT NULL,
  message TEXT NOT NULL,
  emotionDetected VARCHAR(100) DEFAULT NULL,
  topicDetected VARCHAR(255) DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_ai_msg_session FOREIGN KEY (sessionId) REFERENCES aiChatSessions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Bảng moodLogs (Nhật ký Cảm xúc)
DROP TABLE IF EXISTS moodLogs;
CREATE TABLE moodLogs (
  id VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  mood VARCHAR(50) NOT NULL,
  intensity INT NOT NULL DEFAULT 3,
  note TEXT DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_mood_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Bảng challengeLogs (Thử thách 7 ngày tự chăm sóc bản thân)
DROP TABLE IF EXISTS challengeLogs;
CREATE TABLE challengeLogs (
  id VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  dayIndex INT NOT NULL,
  completedDate VARCHAR(20) NOT NULL,
  subTasks TEXT DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uniq_user_day (userId, dayIndex),
  CONSTRAINT fk_challenge_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Bảng notifications (Chuông thông báo)
DROP TABLE IF EXISTS notifications;
CREATE TABLE notifications (
  id VARCHAR(36) NOT NULL,
  userId VARCHAR(36) NOT NULL,
  title VARCHAR(255) NOT NULL,
  message TEXT NOT NULL,
  type VARCHAR(50) NOT NULL DEFAULT 'INFO',
  link VARCHAR(255) DEFAULT NULL,
  isRead BOOLEAN NOT NULL DEFAULT FALSE,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  INDEX idx_notifs_user (userId),
  CONSTRAINT fk_notifs_user FOREIGN KEY (userId) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Bảng serverAuditLogs (Nhật ký kết nối & quản trị TCP Server, không lưu nội dung chat ẩn danh 1-1)
DROP TABLE IF EXISTS serverAuditLogs;
CREATE TABLE serverAuditLogs (
  id VARCHAR(36) NOT NULL,
  connId VARCHAR(40) DEFAULT NULL,
  ipAddress VARCHAR(64) DEFAULT NULL,
  port INT DEFAULT NULL,
  userId VARCHAR(36) DEFAULT NULL,
  anonymousName VARCHAR(100) DEFAULT NULL,
  eventType VARCHAR(40) NOT NULL,
  details TEXT DEFAULT NULL,
  createdAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  INDEX idx_audit_created (createdAt),
  INDEX idx_audit_event (eventType),
  INDEX idx_audit_user (userId)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SET FOREIGN_KEY_CHECKS = 1;
