import jwt
from fastapi import Request, HTTPException, status, Depends
from server.config import env
from server.models.userModel import get_user_by_id

def extract_token(request: Request) -> str:
    token = request.cookies.get("session_token")
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
    return token

async def authenticate(request: Request):
    token = extract_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yêu cầu phiên đăng nhập. Vui lòng tạo phiên ẩn danh hoặc đăng nhập."
        )

    try:
        payload = jwt.decode(token, env.JWT_SECRET, algorithms=[env.JWT_ALGORITHM])
        user_id = payload.get("userId")
        live_user = get_user_by_id(user_id)

        if not live_user or live_user.get("status") == "DELETED":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Tài khoản không tồn tại hoặc đã bị xóa."
            )

        if live_user.get("status") == "SUSPENDED":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tài khoản của bạn đã bị tạm khóa do vi phạm quy định cộng đồng."
            )

        user_data = {
            "userId": live_user.get("id"),
            "username": live_user.get("username"),
            "anonymousName": live_user.get("anonymous_name"),
            "avatarUrl": live_user.get("avatar_url"),
            "bio": live_user.get("bio"),
            "role": live_user.get("role", "user"),
            "status": live_user.get("status"),
            "isGuest": bool(live_user.get("is_guest"))
        }
        request.state.user = user_data
        return user_data

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập không hợp lệ."
        )

async def optional_auth(request: Request):
    token = extract_token(request)
    if not token:
        request.state.user = None
        return None

    try:
        payload = jwt.decode(token, env.JWT_SECRET, algorithms=[env.JWT_ALGORITHM])
        user_id = payload.get("userId")
        live_user = get_user_by_id(user_id)
        if live_user and live_user.get("status") == "ACTIVE":
            user_data = {
                "userId": live_user.get("id"),
                "username": live_user.get("username"),
                "anonymousName": live_user.get("anonymous_name"),
                "avatarUrl": live_user.get("avatar_url"),
                "bio": live_user.get("bio"),
                "role": live_user.get("role", "user"),
                "status": live_user.get("status"),
                "isGuest": bool(live_user.get("is_guest"))
            }
            request.state.user = user_data
            return user_data
    except Exception:
        pass

    request.state.user = None
    return None
