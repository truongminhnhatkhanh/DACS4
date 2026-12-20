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

ENV = os.getenv("NODE_ENV", os.getenv("APP_ENV", "development"))
IS_RENDER = os.getenv("RENDER", "").lower() == "true" or bool(os.getenv("RENDER_EXTERNAL_URL"))
IS_PRODUCTION = ENV.lower() == "production" or IS_RENDER
PORT = int(os.getenv("PORT", "5000") or "5000")
TCP_HOST = os.getenv("HELI_TCP_HOST", "0.0.0.0").strip() or "0.0.0.0"
TCP_PORT = int(os.getenv("HELI_TCP_PORT", "9000") or "9000")
RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
PUBLIC_URL = os.getenv("PUBLIC_URL", RENDER_EXTERNAL_URL or f"http://localhost:{PORT}").strip().rstrip("/")
CLIENT_URL = os.getenv("CLIENT_URL", RENDER_EXTERNAL_URL or "http://localhost:5173").strip().rstrip("/")
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

JWT_SECRET = os.getenv("JWT_SECRET", "").strip() or "heli_safe_p2p_super_secret_jwt_key_2026"
JWT_ALGORITHM = "HS256"
JWT_EXPIRES_DAYS = 30
COOKIE_MAX_AGE = 30 * 24 * 60 * 60

RECOVERY_SECRET = os.getenv("RECOVERY_SECRET", "").strip() or JWT_SECRET

# AI Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-4-hydrogen").strip() or "gemini-4-hydrogen"

# Database
STORE_BACKEND = os.getenv("STORE_BACKEND", "").strip().lower()
DB_HOST = os.getenv("DB_HOST", "localhost").strip() or "localhost"
DB_PORT = int(os.getenv("DB_PORT", "3306") or "3306")
DB_USER = os.getenv("DB_USER", "root").strip() or "root"
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "dacs4").strip() or "dacs4"
DB_SSL = os.getenv("DB_SSL", "false").lower() == "true"
DB_USE_FALLBACK = os.getenv("DB_USE_FALLBACK", "true").lower() != "false"

# Admin credentials
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "").strip() or "admin"
ADMIN_RAW_PASS = os.getenv("ADMIN_PASSWORD", "").strip() or "admin123"
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "").strip()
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
