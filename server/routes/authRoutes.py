import uuid
import re
from datetime import datetime, timedelta
import jwt
import bcrypt
from fastapi import APIRouter, Request, Response, HTTPException, status, Depends
from pydantic import BaseModel, Field
from typing import Optional
from server.config import env
from server.models.userModel import (
    create_user,
    find_user_by_username,
    find_user_by_recovery_code,
    find_user_by_recovery_email,
    generate_secure_recovery_code,
    hash_recovery_code,
    record_last_login,
    get_user_by_id
)
from server.middleware.auth import authenticate
from server.middleware.rateLimiter import auth_rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])

def generate_anonymous_name() -> str:
    import random
    return f"Anonymous_{random.randint(1000, 9999)}"

def create_jwt_token(payload_data: dict, expires_days: int = env.JWT_EXPIRES_DAYS) -> str:
    exp = datetime.utcnow() + timedelta(days=expires_days)
    payload = {**payload_data, "exp": exp}
    return jwt.encode(payload, env.JWT_SECRET, algorithm=env.JWT_ALGORITHM)

class RegisterRequest(BaseModel):
    username: str
    password: str
    anonymousName: Optional[str] = None
    bio: Optional[str] = None
    recoveryEmail: Optional[str] = None

class LoginRequest(BaseModel):
    username: str
    password: str

class RecoverRequest(BaseModel):
    recoveryCode: Optional[str] = None
    email: Optional[str] = None
    password: Optional[str] = None

class AdminLoginRequest(BaseModel):
    username: str
    password: str

# 1. Đăng ký tài khoản
@router.post("/register", status_code=201, dependencies=[Depends(auth_rate_limiter)])
async def register(body: RegisterRequest, response: Response):
    username = body.username.strip()
    if not re.match(r"^[a-zA-Z0-9_.-]{3,30}$", username):
        raise HTTPException(
            status_code=400,
            detail="Tên đăng nhập phải từ 3 đến 30 ký tự, chỉ gồm chữ cái, chữ số, dấu gạch dưới hoặc gạch ngang."
        )

    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu phải có độ dài tối thiểu 6 ký tự.")

    clean_email = None
    if body.recoveryEmail and body.recoveryEmail.strip():
        clean_email = body.recoveryEmail.strip().lower()
        if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", clean_email):
            raise HTTPException(status_code=400, detail="Định dạng email khôi phục không hợp lệ.")

    if username.lower() == env.ADMIN_USERNAME.lower():
        raise HTTPException(status_code=400, detail="Tên đăng nhập này thuộc hệ thống quản trị, vui lòng chọn tên khác.")

    existing_user = find_user_by_username(username)
    if existing_user:
        raise HTTPException(status_code=400, detail="Tên đăng nhập đã tồn tại. Vui lòng chọn tên khác.")

    final_anonymous_name = body.anonymousName.strip()[:50] if body.anonymousName and body.anonymousName.strip() else generate_anonymous_name()
    password_hash = bcrypt.hashpw(body.password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    user_id = str(uuid.uuid4())

    recovery_code = generate_secure_recovery_code()
    recovery_token_hash = hash_recovery_code(recovery_code)

    user = create_user(
        user_id=user_id,
        username=username,
        anonymous_name=final_anonymous_name,
        bio=body.bio.strip()[:300] if body.bio else None,
        recovery_email=clean_email,
        recovery_token_hash=recovery_token_hash,
        password_hash=password_hash,
        role='user',
        status='ACTIVE',
        is_guest=False
    )

    token = create_jwt_token({
        "userId": user["id"],
        "username": user["username"],
        "anonymousName": user["anonymousName"],
        "role": "user",
        "isGuest": False
    })

    response.set_cookie(
        key="session_token",
        value=token,
        max_age=env.COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=(env.ENV == "production")
    )

    return {
        "message": "Đăng ký tài khoản thành công",
        "userId": user["id"],
        "username": user["username"],
        "anonymousName": user["anonymousName"],
        "recoveryEmail": clean_email,
        "recoveryCode": recovery_code,
        "role": "user",
        "isGuest": False,
        "token": token
    }

# 2. Đăng nhập tài khoản
@router.post("/login", dependencies=[Depends(auth_rate_limiter)])
async def login(body: LoginRequest, response: Response):
    username = body.username.strip()
    password = body.password

    # Kiểm tra Admin
    if username.lower() == env.ADMIN_USERNAME.lower():
        match = False
        try:
            match = bcrypt.checkpw(password.encode('utf-8'), env.ADMIN_PASSWORD_HASH.encode('utf-8'))
        except Exception:
            pass
        if match:
            admin_token = create_jwt_token({
                "userId": "admin-master-id",
                "username": env.ADMIN_USERNAME,
                "anonymousName": "Quản trị viên (Admin)",
                "role": "admin",
                "isGuest": False
            }, expires_days=7)

            response.set_cookie(
                key="session_token",
                value=admin_token,
                max_age=7 * 24 * 60 * 60,
                httponly=True,
                samesite="lax",
                secure=(env.ENV == "production")
            )
            return {
                "message": "Đăng nhập thành công với quyền Quản trị viên",
                "userId": "admin-master-id",
                "username": env.ADMIN_USERNAME,
                "anonymousName": "Quản trị viên (Admin)",
                "role": "admin",
                "isGuest": False,
                "token": admin_token
            }

    # Người dùng thông thường
    user = find_user_by_username(username)
    if not user or not user.get("password_hash"):
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không chính xác.")

    if user.get("status") == "SUSPENDED":
        raise HTTPException(status_code=403, detail="Tài khoản của bạn đã bị tạm khóa do vi phạm tiêu chuẩn cộng đồng.")
    if user.get("status") == "DELETED":
        raise HTTPException(status_code=401, detail="Tài khoản không tồn tại hoặc đã bị xóa.")

    is_match = False
    try:
        is_match = bcrypt.checkpw(password.encode('utf-8'), user["password_hash"].encode('utf-8'))
    except Exception:
        pass

    if not is_match:
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không chính xác.")

    record_last_login(user["id"])

    token = create_jwt_token({
        "userId": user["id"],
        "username": user.get("username"),
        "anonymousName": user.get("anonymous_name"),
        "role": user.get("role", "user"),
        "isGuest": False
    })

    response.set_cookie(
        key="session_token",
        value=token,
        max_age=env.COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=(env.ENV == "production")
    )

    return {
        "message": "Đăng nhập thành công",
        "userId": user["id"],
        "username": user.get("username"),
        "anonymousName": user.get("anonymous_name"),
        "avatarUrl": user.get("avatar_url"),
        "bio": user.get("bio"),
        "recoveryEmail": user.get("recovery_email"),
        "role": user.get("role", "user"),
        "isGuest": False,
        "token": token
    }

# 3. Khách ẩn danh
@router.post("/anonymous-session", status_code=201)
async def anonymous_session(response: Response):
    user_id = str(uuid.uuid4())
    anonymous_name = generate_anonymous_name()
    plain_recovery_code = generate_secure_recovery_code()
    recovery_token_hash = hash_recovery_code(plain_recovery_code)

    user = create_user(
        user_id=user_id,
        anonymous_name=anonymous_name,
        recovery_token_hash=recovery_token_hash,
        role="user",
        status="ACTIVE",
        is_guest=True
    )

    token = create_jwt_token({
        "userId": user["id"],
        "username": None,
        "anonymousName": user["anonymousName"],
        "role": "user",
        "isGuest": True
    })

    response.set_cookie(
        key="session_token",
        value=token,
        max_age=env.COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=(env.ENV == "production")
    )

    return {
        "message": "Khởi tạo phiên khách ẩn danh thành công",
        "userId": user["id"],
        "username": None,
        "anonymousName": user["anonymousName"],
        "isGuest": True,
        "recoveryCode": plain_recovery_code,
        "token": token
    }

# 4. Khôi phục tài khoản
@router.post("/recover", dependencies=[Depends(auth_rate_limiter)])
async def recover(body: RecoverRequest, response: Response):
    user = None
    if body.recoveryCode and body.recoveryCode.strip():
        user = find_user_by_recovery_code(body.recoveryCode.strip().upper())
        if not user:
            raise HTTPException(status_code=400, detail="Mã khôi phục không chính xác hoặc không tồn tại.")
    elif body.email and body.email.strip():
        user = find_user_by_recovery_email(body.email.strip().lower())
        if not user:
            raise HTTPException(status_code=400, detail="Không tìm thấy tài khoản nào liên kết với email này.")
        if user.get("password_hash"):
            if not body.password:
                raise HTTPException(status_code=400, detail="Tài khoản này có mật khẩu bảo vệ. Vui lòng nhập mật khẩu hoặc dùng Mã khôi phục bí mật.")
            is_match = False
            try:
                is_match = bcrypt.checkpw(body.password.encode('utf-8'), user["password_hash"].encode('utf-8'))
            except Exception:
                pass
            if not is_match:
                raise HTTPException(status_code=401, detail="Mật khẩu tài khoản không chính xác.")
    else:
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp Mã khôi phục hoặc Email đã liên kết.")

    if user.get("status") == "SUSPENDED":
        raise HTTPException(status_code=403, detail="Tài khoản liên kết đã bị tạm khóa do vi phạm quy tắc.")
    if user.get("status") == "DELETED":
        raise HTTPException(status_code=400, detail="Tài khoản đã bị xóa khỏi hệ thống.")

    record_last_login(user["id"])

    token = create_jwt_token({
        "userId": user["id"],
        "username": user.get("username"),
        "anonymousName": user.get("anonymous_name"),
        "role": user.get("role", "user"),
        "isGuest": bool(user.get("is_guest"))
    })

    response.set_cookie(
        key="session_token",
        value=token,
        max_age=env.COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=(env.ENV == "production")
    )

    return {
        "message": "Khôi phục tài khoản thành công",
        "userId": user["id"],
        "username": user.get("username"),
        "anonymousName": user.get("anonymous_name"),
        "avatarUrl": user.get("avatar_url"),
        "bio": user.get("bio"),
        "recoveryEmail": user.get("recovery_email"),
        "isGuest": bool(user.get("is_guest")),
        "token": token
    }

# 5. Đăng nhập Admin
@router.post("/admin-login", dependencies=[Depends(auth_rate_limiter)])
async def admin_login(body: AdminLoginRequest, response: Response):
    if body.username != env.ADMIN_USERNAME:
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không chính xác.")

    is_match = False
    try:
        is_match = bcrypt.checkpw(body.password.encode('utf-8'), env.ADMIN_PASSWORD_HASH.encode('utf-8'))
    except Exception:
        pass

    if not is_match:
        raise HTTPException(status_code=401, detail="Tên đăng nhập hoặc mật khẩu không chính xác.")

    admin_token = create_jwt_token({
        "userId": "admin-master-id",
        "username": env.ADMIN_USERNAME,
        "anonymousName": "Quản trị viên (Admin)",
        "role": "admin",
        "isGuest": False
    }, expires_days=7)

    response.set_cookie(
        key="session_token",
        value=admin_token,
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=(env.ENV == "production")
    )

    return {
        "message": "Đăng nhập quyền Quản trị viên thành công",
        "role": "admin",
        "token": admin_token
    }

# 6. Lấy thông tin phiên hiện tại
@router.get("/me")
async def get_me(user: dict = Depends(authenticate)):
    return {"user": user}

# 7. Đăng xuất (Xóa sạch cookie phiên)
@router.api_route("/logout", methods=["POST", "GET"])
async def logout(response: Response):
    response.delete_cookie(
        key="session_token",
        path="/",
        httponly=True,
        samesite="lax"
    )
    response.delete_cookie(
        key="session_token",
        path="/"
    )
    return {"message": "Đã đăng xuất thành công."}
