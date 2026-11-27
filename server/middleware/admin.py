from fastapi import Request, HTTPException, status

async def require_admin(request: Request):
    user = getattr(request.state, "user", None)
    if not user or user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Truy cập bị từ chối. Yêu cầu quyền Quản trị viên (Admin)."
        )
    return user
