from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from server.middleware.auth import authenticate
from server.middleware.admin import require_admin
from server.models.userModel import (
    get_all_users_admin,
    update_user_status,
    get_user_by_id,
    count_users
)
from server.models.postModel import (
    get_all_posts_admin,
    delete_post,
    count_posts,
)
from server.models.postInteractionModel import (
    get_post_reports,
    resolve_post_report,
)
from server.models.commentModel import (
    get_all_comments_admin,
    delete_comment,
    count_comments
)
from server.models.safetyModel import count_safety_logs, get_recent_safety_logs
from server.sockets.signalingHandler import disconnect_user_sockets

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(authenticate), Depends(require_admin)])

class UpdateUserStatusRequest(BaseModel):
    status: str
    reason: Optional[str] = None

class ResolveReportRequest(BaseModel):
    status: str

# 1. Danh sách người dùng
@router.get("/users")
async def admin_list_users():
    users = get_all_users_admin()
    return {"users": users}

# 2. Khóa / mở khóa tài khoản
@router.put("/users/{user_id}/status")
async def admin_update_user_status(user_id: str, body: UpdateUserStatusRequest):
    if body.status not in ["ACTIVE", "SUSPENDED", "DELETED"]:
        raise HTTPException(status_code=400, detail="Trạng thái không hợp lệ (chỉ chấp nhận ACTIVE, SUSPENDED, DELETED).")

    target_user = get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng này.")

    if target_user.get("role") == "admin":
        raise HTTPException(status_code=403, detail="Không thể thay đổi trạng thái của tài khoản Quản trị viên.")

    update_user_status(user_id, body.status)

    if body.status in ["SUSPENDED", "DELETED"]:
        kick_reason = body.reason or ("Tài khoản của bạn đã bị tạm khóa do vi phạm quy định." if body.status == "SUSPENDED" else "Tài khoản đã bị xóa.")
        await disconnect_user_sockets(user_id, kick_reason)

    return {
        "message": f"Đã cập nhật trạng thái người dùng thành: {body.status}",
        "userId": user_id,
        "status": body.status
    }

# 3. Lấy tất cả bài viết
@router.get("/posts")
async def admin_list_posts():
    posts = get_all_posts_admin()
    return {"posts": posts}

# 4. Xóa bài viết
@router.delete("/posts/{post_id}")
async def admin_delete_post(post_id: str):
    try:
        delete_post(post_id, user_id=None, is_admin=True)
        return {"message": "Đã xóa bài viết thành công."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 5. Danh sách báo cáo vi phạm
@router.get("/reports")
async def admin_list_reports(status: Optional[str] = None):
    reports = get_post_reports(status=status)
    return {"reports": reports}

# 6. Xử lý báo cáo vi phạm
@router.put("/reports/{report_id}")
async def admin_resolve_report(report_id: str, body: ResolveReportRequest, user: dict = Depends(authenticate)):
    if body.status not in ["PENDING", "REVIEWING", "RESOLVED", "REJECTED"]:
        raise HTTPException(status_code=400, detail="Trạng thái xử lý báo cáo không hợp lệ.")

    resolve_post_report(report_id, body.status, resolved_by=user["userId"])
    return {"message": f"Đã cập nhật trạng thái báo cáo thành {body.status}"}

# 7. Quản lý bình luận (Comments Management)
@router.get("/comments")
async def admin_list_comments():
    comments = get_all_comments_admin()
    return {"comments": comments}

@router.delete("/comments/{comment_id}")
async def admin_delete_comment(comment_id: str):
    try:
        delete_comment(comment_id, user_id=None, is_admin=True)
        return {"message": "Đã xóa bình luận thành công."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 8. Thống kê
@router.get("/stats")
async def admin_stats():
    total_users = count_users()
    total_posts = count_posts()
    total_comments = count_comments()
    total_safety = count_safety_logs()
    recent_logs = get_recent_safety_logs(10)
    pending_reports = get_post_reports(status="PENDING")

    return {
        "stats": {
            "totalUsers": total_users,
            "totalPosts": total_posts,
            "totalComments": total_comments,
            "totalSafetyCalls": total_safety,
            "pendingReports": len(pending_reports)
        },
        "recentSafetyLogs": recent_logs
    }
