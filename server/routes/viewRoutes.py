from typing import Optional
from fastapi import Depends
from server.middleware.auth import optional_auth
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from server.sockets.signalingHandler import get_available_seekers
from server.models.postModel import get_approved_posts, build_page_result

templates_dir = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

router = APIRouter(tags=["views"])


def _build_feed_context(page: int = 1, limit: int = 8) -> dict:
    """Build initial feed posts alongside live mood distribution and top-liked highlights."""
    safe_page = max(1, int(page or 1))
    safe_limit = max(1, min(100, int(limit or 8)))
    if safe_page == 1:
        all_feed = get_approved_posts(mood_tag="Tất cả", page=1, limit=100)
        all_posts = all_feed.get("posts", [])
        total = all_feed.get("total", len(all_posts))
        feed_data = build_page_result(all_posts[:safe_limit], total, 1, safe_limit)
    else:
        feed_data = get_approved_posts(mood_tag="Tất cả", page=safe_page, limit=safe_limit)
        all_posts = get_approved_posts(mood_tag="Tất cả", page=1, limit=100).get("posts", [])

    mood_counts = {}
    for p in all_posts:
        tag = (p.get("mood_tag") or p.get("moodTag") or "Khác").strip()
        mood_counts[tag] = mood_counts.get(tag, 0) + 1

    total_counted = sum(mood_counts.values()) or 1
    mood_stats = [
        {
            "mood": tag,
            "count": count,
            "percent": max(8, round(count * 100 / total_counted)),
        }
        for tag, count in sorted(mood_counts.items(), key=lambda x: (-x[1], x[0]))[:6]
    ]

    sorted_top = sorted(
        all_posts,
        key=lambda p: (int(p.get("like_count") or 0), int(p.get("comment_count") or 0)),
        reverse=True,
    )[:3]
    top_posts = []
    for p in sorted_top:
        raw_text = (p.get("content") or "").strip().replace("\n", " ")
        excerpt = raw_text if len(raw_text) <= 95 else f"{raw_text[:92].rstrip()}..."
        top_posts.append({
            "id": p.get("id"),
            "anonymous_name": p.get("anonymous_name") or "Người dùng ẩn danh",
            "mood_tag": p.get("mood_tag") or "Tâm sự",
            "excerpt": excerpt,
            "like_count": int(p.get("like_count") or 0),
            "comment_count": int(p.get("comment_count") or 0),
        })

    return {
        "active_page": "feed",
        "initial_posts": feed_data.get("posts", []),
        "initial_total_pages": feed_data.get("totalPages", 1),
        "initial_page": feed_data.get("page", 1),
        "initial_total": feed_data.get("total", 0),
        "initial_limit": feed_data.get("limit", safe_limit),
        "initial_mood_stats": mood_stats,
        "initial_top_posts": top_posts,
    }


@router.get("/", response_class=HTMLResponse)
async def home_view(request: Request, page: int = 1, limit: int = 8):
    return templates.TemplateResponse(request, "feed.html", context=_build_feed_context(page, limit))


@router.get("/feed", response_class=HTMLResponse)
async def feed_view(request: Request, page: int = 1, limit: int = 8):
    return templates.TemplateResponse(request, "feed.html", context=_build_feed_context(page, limit))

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
