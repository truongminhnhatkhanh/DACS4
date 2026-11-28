import uuid
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional
from server.middleware.auth import authenticate
from server.models.moodModel import (
    create_mood_log,
    save_or_update_mood_log,
    get_today_mood_log,
    get_user_mood_history,
    get_user_mood_stats,
    generate_ai_mood_advice,
    MOOD_PALETTE
)
from server.models.challengeModel import (
    get_user_challenges,
    toggle_challenge_task,
)

router = APIRouter(prefix="/mood", tags=["mood"])

class MoodCheckInRequest(BaseModel):
    mood: str
    intensity: Optional[int] = Field(default=3, ge=1, le=5)
    note: Optional[str] = Field(default="", max_length=500)

class ChallengeToggleRequest(BaseModel):
    dayIndex: int = Field(ge=1, le=7)
    subTaskId: Optional[str] = None
    allowFuture: Optional[bool] = False

@router.get("/today")
async def get_today_mood(user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    today_log = get_today_mood_log(uid)
    return {"today": today_log, "hasCheckedIn": bool(today_log)}

@router.post("/check-in")
async def check_in_mood(req: MoodCheckInRequest, user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    log, is_update = save_or_update_mood_log(uid, req.mood, req.intensity, req.note)
    stats = await generate_ai_mood_advice(get_user_mood_stats(uid))
    msg = "Đã cập nhật cảm xúc hôm nay thành công! 🌟" if is_update else "Ghi nhận tâm trạng hôm nay thành công! 🌟"
    return {"message": msg, "isUpdate": is_update, "log": log, "stats": stats}

@router.get("/history")
async def get_history(days: int = 14, user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    history = get_user_mood_history(uid, days=days)
    return {"history": history, "palette": MOOD_PALETTE}

@router.get("/stats")
async def get_stats(user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    stats = await generate_ai_mood_advice(get_user_mood_stats(uid))
    return {"stats": stats}

@router.get("/challenge/list")
async def list_challenges(user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    challenges = get_user_challenges(uid)
    return {"challenge": challenges}

@router.post("/challenge/toggle")
async def toggle_challenge(req: ChallengeToggleRequest, user: dict = Depends(authenticate)):
    uid = user.get("userId") or user.get("id")
    try:
        result = toggle_challenge_task(uid, req.dayIndex, req.subTaskId, allow_future=bool(req.allowFuture))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    updated = get_user_challenges(uid)
    return {"result": result, "challenge": updated}
