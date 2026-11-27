from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from server.middleware.auth import authenticate
from server.models.notificationModel import (
    get_user_notifications,
    get_unread_count,
    mark_notification_as_read,
    mark_all_notifications_as_read,
    create_notification
)

router = APIRouter(prefix="/notifications", tags=["notifications"])

@router.get("/")
async def list_notifications(limit: int = 30, user: dict = Depends(authenticate)):
    user_id = user["userId"]
    notifs = get_user_notifications(user_id=user_id, limit=limit)
    unread = get_unread_count(user_id=user_id)
    return {
        "notifications": notifs,
        "unreadCount": unread
    }

@router.post("/{notif_id}/read")
@router.put("/{notif_id}/read")
async def mark_single_read(notif_id: str, user: dict = Depends(authenticate)):
    user_id = user["userId"]
    mark_notification_as_read(notif_id=notif_id, user_id=user_id)
    unread = get_unread_count(user_id=user_id)
    return {
        "message": "Đã đánh dấu thông báo là đã đọc.",
        "unreadCount": unread
    }

@router.post("/read-all")
@router.put("/read-all")
async def mark_all_read(user: dict = Depends(authenticate)):
    user_id = user["userId"]
    mark_all_notifications_as_read(user_id=user_id)
    return {
        "message": "Đã đánh dấu tất cả thông báo là đã đọc.",
        "unreadCount": 0
    }
