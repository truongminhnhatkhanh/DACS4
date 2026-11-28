import sys
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import socketio
from datetime import datetime
import json
from typing import Optional
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.templating import Jinja2Templates
from server.config.db import get_mysql_conn, get_local_store
import uvicorn

from server.config import env
from server.config.db import init_db, get_db_mode
from server.services.geminiClient import is_ai_configured
from server.sockets.signalingHandler import sio

from pathlib import Path
from fastapi.staticfiles import StaticFiles

# Routes
from server.routes.authRoutes import router as auth_router
from server.routes.userRoutes import router as user_router
from server.routes.postRoutes import router as post_router
from server.routes.aiRoutes import router as ai_router
from server.routes.configRoutes import router as config_router
from server.routes.adminRoutes import router as admin_router
from server.routes.moodRoutes import router as mood_router
from server.routes.viewRoutes import router as view_router
from server.routes.notificationRoutes import router as notification_router

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print("====================================================")
    print(f"🚀 Python Backend Server đang chạy tại: {env.PUBLIC_URL} (port {env.PORT})")
    print(f"🌐 Cho phép kết nối từ Client: {env.CLIENT_URL}")
    print(f"🤖 Chế độ Gemini AI: {'Kích hoạt (' + env.GEMINI_MODEL + ')' if is_ai_configured else 'Heuristic Fallback (sẵn sàng)'}")
    print("====================================================")
    yield

fastapi_app = FastAPI(
    title="Heli Platform - Python Backend",
    description="Hệ thống Tâm sự Ẩn danh Hybrid P2P & Trợ lý AI An toàn (FastAPI + Socket.IO)",
    version="2.0.0",
    lifespan=lifespan
)

# Exception handler để trả về đúng format {"error": detail} mà frontend axiosClient mong đợi
@fastapi_app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "message": exc.detail}
    )

# Cấu hình CORS
origins = list(dict.fromkeys(filter(None, [
    env.CLIENT_URL,
    env.RENDER_EXTERNAL_URL,
    env.PUBLIC_URL,
    *env.ALLOWED_ORIGINS,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://localhost:5000",
    "http://127.0.0.1:5000",
    f"http://localhost:{env.PORT}",
    f"http://127.0.0.1:{env.PORT}",
])))

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Đăng ký các Router vào tiền tố /api
api_prefix = "/api"
fastapi_app.include_router(auth_router, prefix=api_prefix)
fastapi_app.include_router(user_router, prefix=api_prefix)
fastapi_app.include_router(post_router, prefix=api_prefix)
fastapi_app.include_router(ai_router, prefix=api_prefix)
fastapi_app.include_router(config_router, prefix=api_prefix)
fastapi_app.include_router(admin_router, prefix=api_prefix)

fastapi_app.include_router(mood_router, prefix=api_prefix)
fastapi_app.include_router(notification_router, prefix=api_prefix)

# Gắn thư mục tài nguyên ảnh tĩnh (SVGs, Avatars)
python_images_dir = Path(__file__).resolve().parent / "static" / "images"
legacy_images_dir = Path(__file__).resolve().parent.parent / "client" / "public" / "images"
images_dir = python_images_dir if python_images_dir.exists() else legacy_images_dir
if images_dir.exists():
    fastapi_app.mount("/images", StaticFiles(directory=str(images_dir)), name="images")

# Đăng ký Giao diện Web Frontend Python (HTML + Jinja2)
fastapi_app.include_router(view_router)

health_templates_dir = Path(__file__).resolve().parent / "templates"
health_templates = Jinja2Templates(directory=str(health_templates_dir))

def get_system_health():
    db_mode = get_db_mode()
    users_count = 0
    posts_count = 0
    db_connected = False

    if db_mode == "mysql":
        try:
            conn = get_mysql_conn()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.execute("SELECT COUNT(*) as c FROM users")
                users_count = cur.fetchone()["c"]
                cur.execute("SELECT COUNT(*) as c FROM posts")
                posts_count = cur.fetchone()["c"]
            conn.close()
            db_connected = True
        except Exception:
            db_connected = False
    else:
        store = get_local_store()
        users_count = len(store.get("users", []))
        posts_count = len(store.get("posts", []))
        db_connected = True

    return {
        "status": "ok",
        "service": "Hệ thống Chia sẻ Tâm sự Ẩn danh Hybrid P2P & Trợ lý AI An toàn (Python FastAPI)",
        "version": "4.0.0",
        "dbMode": db_mode,
        "timestamp": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "database": {
            "mode": db_mode.upper(),
            "database": env.DB_NAME if db_mode == "mysql" else "local_store.json",
            "host": f"{env.DB_HOST}:{env.DB_PORT}" if db_mode == "mysql" else "Local Disk",
            "connected": db_connected,
            "usersCount": users_count,
            "postsCount": posts_count
        },
        "ai": {
            "provider": "Google Gemini",
            "model": env.GEMINI_MODEL,
            "fallbackModel": env.GEMINI_FALLBACK_MODEL,
            "status": "ONLINE" if is_ai_configured else "HEURISTIC_FALLBACK",
            "autoModeration": True,
            "safetyShield": "ACTIVE"
        },
        "realtime": {
            "engine": "python-socketio + WebRTC",
            "status": "ONLINE",
            "aiListeners": 3
        }
    }

# Health check & Giám sát hệ thống (Hỗ trợ cả /api/health và /health, cả UI HTML và JSON thuần)
@fastapi_app.get("/api/health")
@fastapi_app.get("/health")
async def health_check(request: Request, format: Optional[str] = None):
    health_data = get_system_health()
    accept_header = request.headers.get("accept", "")

    # Nếu truy cập từ trình duyệt web và không chỉ định format=json -> trả về giao diện Dashboard đẹp mắt
    if "text/html" in accept_header and format != "json":
        return health_templates.TemplateResponse(request, "health.html", context={
            "active_page": "health",
            "health": health_data
        })

    # Nếu là API Client / curl / format=json -> trả về JSON UTF-8 chuẩn xác (không bị escape ệ...)
    content_str = json.dumps(health_data, ensure_ascii=False, indent=2)
    return Response(content=content_str, media_type="application/json; charset=utf-8")



# Kết hợp FastAPI và python-socketio thành 1 ứng dụng ASGI duy nhất
app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app)

if __name__ == "__main__":
    uvicorn.run("server.main:app", host="0.0.0.0", port=env.PORT, reload=True)
