import uuid
from pathlib import Path
import bcrypt
from fastapi import APIRouter, Request, Response, HTTPException, status, Depends, UploadFile, File
from pydantic import BaseModel
from typing import Optional
from server.middleware.auth import authenticate
from server.models.userModel import (
    get_user_by_id,
    update_user_profile,
    change_password,
    update_user_status,
    regenerate_recovery_code
)
from server.models.postModel import get_posts_by_user_id

router = APIRouter(prefix="/users", tags=["users"])

PRESET_AVATARS = [
    {"id": "bear", "name": "Gấu Nâu Ấm Áp", "url": "/images/avatars/avatar_bear.svg"},
    {"id": "corgi", "name": "Cún Corgi Vui Vẻ", "url": "/images/avatars/avatar_corgi.svg"},
    {"id": "cat", "name": "Mèo Con Lười Biếng", "url": "/images/avatars/avatar_cat.svg"},
    {"id": "panda", "name": "Gấu Trúc Dễ Thương", "url": "/images/avatars/avatar_panda.svg"},
    {"id": "fox", "name": "Cáo Nhỏ Tinh Nghịch", "url": "/images/avatars/avatar_fox.svg"},
    {"id": "whale", "name": "Cá Voi Xanh Đại Dương", "url": "/images/avatars/avatar_whale.svg"},
    {"id": "dino", "name": "Khủng Long Tí Hon", "url": "/images/avatars/avatar_dino.svg"},
    {"id": "duck", "name": "Vịt Vàng Tinh Nghịch", "url": "/images/avatars/avatar_duck.svg"},
    {"id": "hamster", "name": "Chuột Hamster Nhí", "url": "/images/avatars/avatar_hamster.svg"},
    {"id": "penguin", "name": "Chim Cánh Cụt Lạnh Giá", "url": "/images/avatars/avatar_penguin.svg"},
    {"id": "rabbit", "name": "Thỏ Trắng Hiền Lành", "url": "/images/avatars/avatar_rabbit.svg"},
    {"id": "bird", "name": "Chim Xanh Tự Do", "url": "/images/avatars/avatar_bird.svg"},
    {"id": "plant", "name": "Mầm Cây Hy Vọng", "url": "/images/avatars/avatar_plant.svg"},
    {"id": "coffee", "name": "Tách Cà Phê Tĩnh Lặng", "url": "/images/avatars/avatar_coffee.svg"},
    {"id": "cloud", "name": "Mây Trắng Bồng Bềnh", "url": "/images/avatars/avatar_cloud.svg"},
    {"id": "sun", "name": "Mặt Trời Rực Rỡ", "url": "/images/avatars/avatar_sun.svg"},
    {"id": "moon", "name": "Ánh Trăng Dịu Êm", "url": "/images/avatars/avatar_moon.svg"},
    {"id": "star", "name": "Ngôi Sao Lấp Lánh", "url": "/images/avatars/avatar_star.svg"},
]

class UpdateProfileRequest(BaseModel):
    anonymousName: Optional[str] = None
    avatarUrl: Optional[str] = None
    bio: Optional[str] = None
    recoveryEmail: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    currentPassword: str
    newPassword: str

# 1. Danh sách Avatar có sẵn (18 mẫu)
@router.get("/preset-avatars")
async def get_preset_avatars():
    return {"avatars": PRESET_AVATARS}

# 2. Tải ảnh đại diện tùy chỉnh (Upload Avatar)
@router.post("/upload-avatar")
async def upload_user_avatar(
    file: UploadFile = File(...),
    user: dict = Depends(authenticate)
):
    allowed_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    original_name = file.filename or "avatar.png"
    ext = Path(original_name).suffix.lower()
    if ext not in allowed_exts:
        ext = ".png"

    upload_dir = Path(__file__).resolve().parent.parent / "static" / "images" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    file_id = f"avatar_{uuid.uuid4().hex[:12]}"
    filename = f"{file_id}{ext}"
    target_path = upload_dir / filename

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Dung lượng ảnh đại diện tối đa là 5MB.")

    with open(target_path, "wb") as f:
        f.write(content)

    avatar_url = f"/images/uploads/{filename}"
    return {
        "message": "Đã tải ảnh đại diện lên thành công.",
        "avatarUrl": avatar_url
    }

# 3. Xem hồ sơ
@router.get("/profile")
async def get_profile(user: dict = Depends(authenticate)):
    user_data = get_user_by_id(user["userId"])
    if not user_data:
        raise HTTPException(status_code=404, detail="Không tìm thấy thông tin người dùng.")

    posts = get_posts_by_user_id(user["userId"])
    return {
        "user": {
            "id": user_data.get("id"),
            "username": user_data.get("username"),
            "anonymousName": user_data.get("anonymous_name"),
            "avatarUrl": user_data.get("avatar_url"),
            "bio": user_data.get("bio"),
            "recoveryEmail": user_data.get("recovery_email"),
            "role": user_data.get("role", "user"),
            "status": user_data.get("status"),
            "isGuest": bool(user_data.get("is_guest")),
            "totalPosts": len(posts),
            "createdAt": user_data.get("created_at")
        }
    }

# 4. Cập nhật hồ sơ & Avatar
@router.put("/profile")
async def update_profile(body: UpdateProfileRequest, user: dict = Depends(authenticate)):
    if body.anonymousName:
        clean_name = body.anonymousName.strip()
        if len(clean_name) < 2 or len(clean_name) > 50:
            raise HTTPException(status_code=400, detail="Bút danh ẩn danh phải có độ dài từ 2 đến 50 ký tự.")

    clean_email = None
    if body.recoveryEmail is not None:
        raw_email = body.recoveryEmail.strip().lower()
        if raw_email:
            if "@" not in raw_email or "." not in raw_email.split("@")[-1]:
                raise HTTPException(status_code=400, detail="Email không đúng định dạng hợp lệ.")
            clean_email = raw_email
        else:
            clean_email = ""

    updated = update_user_profile(
        user_id=user["userId"],
        anonymous_name=body.anonymousName.strip() if body.anonymousName else None,
        avatar_url=body.avatarUrl.strip() if body.avatarUrl else None,
        bio=body.bio.strip()[:300] if body.bio is not None else None,
        recovery_email=clean_email if body.recoveryEmail is not None else None
    )

    return {
        "message": "Cập nhật hồ sơ thành công",
        "user": {
            "id": updated.get("id"),
            "username": updated.get("username"),
            "anonymousName": updated.get("anonymous_name"),
            "avatarUrl": updated.get("avatar_url"),
            "bio": updated.get("bio"),
            "recoveryEmail": updated.get("recovery_email"),
            "role": updated.get("role", "user"),
            "status": updated.get("status"),
            "isGuest": bool(updated.get("is_guest"))
        }
    }

# 5. Đổi mật khẩu
@router.put("/change-password")
async def change_pwd(body: ChangePasswordRequest, user: dict = Depends(authenticate)):
    if len(body.newPassword) < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu mới phải có ít nhất 6 ký tự.")

    db_user = get_user_by_id(user["userId"])
    if not db_user or not db_user.get("password_hash"):
        raise HTTPException(status_code=400, detail="Tài khoản khách chưa đặt mật khẩu. Vui lòng đăng ký tài khoản chính thức.")

    is_match = False
    try:
        is_match = bcrypt.checkpw(body.currentPassword.encode('utf-8'), db_user["password_hash"].encode('utf-8'))
    except Exception:
        pass

    if not is_match:
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không chính xác.")

    new_hash = bcrypt.hashpw(body.newPassword.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    change_password(user["userId"], new_hash)
    return {"message": "Đổi mật khẩu thành công."}

# 6. Tạo lại mã khôi phục
@router.post("/regenerate-recovery-code")
async def regen_recovery_code(user: dict = Depends(authenticate)):
    result = regenerate_recovery_code(user["userId"])
    return {
        "message": "Đã tạo mã khôi phục mới thành công. Mã cũ đã bị vô hiệu hóa.",
        "recoveryCode": result["newRecoveryCode"]
    }

# 7. Xóa / vô hiệu hóa tài khoản
@router.delete("/account")
async def delete_account(response: Response, user: dict = Depends(authenticate)):
    update_user_status(user["userId"], "DELETED")
    response.delete_cookie(key="session_token")
    return {"message": "Tài khoản của bạn đã được đóng và ẩn danh hóa an toàn."}
