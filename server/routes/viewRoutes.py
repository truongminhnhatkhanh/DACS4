from typing import Optional
from fastapi import Depends
from server.middleware.auth import optional_auth
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from server.sockets.signalingHandler import get_available_seekers
from server.models.postModel import get_approved_posts

templates_dir = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

router = APIRouter(tags=["views"])

@router.get("/", response_class=HTMLResponse)
async def home_view(request: Request, page: int = 1, limit: int = 8):
    feed_data = get_approved_posts(mood_tag="Tất cả", page=page, limit=limit)
    return templates.TemplateResponse(request, "feed.html", context={
        "active_page": "feed",
        "initial_posts": feed_data.get("posts", []),
        "initial_total_pages": feed_data.get("totalPages", 1),
        "initial_page": feed_data.get("page", 1),
        "initial_total": feed_data.get("total", 0),
        "initial_limit": feed_data.get("limit", 8)
    })

@router.get("/feed", response_class=HTMLResponse)
async def feed_view(request: Request, page: int = 1, limit: int = 8):
    feed_data = get_approved_posts(mood_tag="Tất cả", page=page, limit=limit)
    return templates.TemplateResponse(request, "feed.html", context={
        "active_page": "feed",
        "initial_posts": feed_data.get("posts", []),
        "initial_total_pages": feed_data.get("totalPages", 1),
        "initial_page": feed_data.get("page", 1),
        "initial_total": feed_data.get("total", 0),
        "initial_limit": feed_data.get("limit", 8)
    })

@router.get("/chat", response_class=HTMLResponse)
async def chat_view(request: Request):
    seekers = get_available_seekers()
    return templates.TemplateResponse(request, "chat.html", context={
        "active_page": "chat",
        "initial_seekers": seekers
    })

@router.get("/mood", response_class=HTMLResponse)
async def mood_view(request: Request):
    return templates.TemplateResponse(request, "mood.html", context={
        "active_page": "mood"
    })

@router.get("/relax", response_class=HTMLResponse)
async def relax_view(request: Request):
    return templates.TemplateResponse(request, "relax.html", context={
        "active_page": "relax"
    })

@router.get("/saved", response_class=HTMLResponse)
async def saved_view(request: Request):
    return templates.TemplateResponse(request, "saved.html", context={
        "active_page": "saved"
    })

@router.get("/api/chat/seekers")
async def api_get_seekers(user: Optional[dict] = Depends(optional_auth)):
    user_id = user.get("userId") if user else None
    return {"seekers": get_available_seekers(exclude_user_id=user_id)}

@router.get("/admin", response_class=HTMLResponse)
async def admin_view(request: Request):
    return templates.TemplateResponse(request, "admin.html", context={"active_page": "admin"})
