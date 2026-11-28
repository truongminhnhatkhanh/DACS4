import os
from pathlib import Path
import bcrypt
from dotenv import load_dotenv

# Tìm file .env từ server/.env hoặc thư mục gốc
root_dir = Path(__file__).resolve().parent.parent.parent
sp_env = Path(__file__).resolve().parent.parent / ".env"
local_env = root_dir / ".env"
server_env = root_dir / "server" / ".env"

if sp_env.exists():
    load_dotenv(dotenv_path=sp_env)
elif local_env.exists():
    load_dotenv(dotenv_path=local_env)
elif server_env.exists():
    load_dotenv(dotenv_path=server_env)
else:
    load_dotenv()

ENV = os.getenv("NODE_ENV", "development")
PORT = int(os.getenv("PORT", "5000"))
CLIENT_URL = os.getenv("CLIENT_URL", "http://localhost:5173")

JWT_SECRET = os.getenv("JWT_SECRET", "heli_safe_p2p_super_secret_jwt_key_2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRES_DAYS = 30
COOKIE_MAX_AGE = 30 * 24 * 60 * 60

RECOVERY_SECRET = os.getenv("RECOVERY_SECRET", JWT_SECRET)

# AI Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"

# Database
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "dacs4")
DB_USE_FALLBACK = os.getenv("DB_USE_FALLBACK", "true").lower() != "false"

# Admin credentials
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_RAW_PASS = os.getenv("ADMIN_PASSWORD", "admin123")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH")
if not ADMIN_PASSWORD_HASH:
    ADMIN_PASSWORD_HASH = bcrypt.hashpw(ADMIN_RAW_PASS.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

# ICE Servers
TURN_SERVER_URL = os.getenv("TURN_SERVER_URL", "")
TURN_USERNAME = os.getenv("TURN_USERNAME", "")
TURN_CREDENTIAL = os.getenv("TURN_CREDENTIAL", "")

ICE_SERVERS = [
    {"urls": "stun:stun.l.google.com:19302"},
    {"urls": "stun:stun1.l.google.com:19302"},
]
if TURN_SERVER_URL:
    ICE_SERVERS.append({
        "urls": TURN_SERVER_URL,
        "username": TURN_USERNAME,
        "credential": TURN_CREDENTIAL
    })
