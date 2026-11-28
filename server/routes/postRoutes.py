from server.models.notificationModel import create_notification
import uuid
from fastapi import APIRouter, Request, HTTPException, status, Depends, Query, UploadFile, File
from pathlib import Path
from pydantic import BaseModel
from typing import Optional
from server.middleware.auth import authenticate, optional_auth
from server.middleware.rateLimiter import post_rate_limiter
from server.models.postModel import (
    create_post,
    update_post_status,
    update_post,
    delete_post,
    get_post_by_id,
    get_approved_posts,
    get_posts_by_user_id,
)
from server.models.postInteractionModel import (
    toggle_like_post,
    toggle_save_post,
    get_saved_posts,
    report_post,
)
from server.models.commentModel import (
    create_comment,
    get_comments_by_post_id,
    delete_comment
)
from server.services.aiModerationService import inspect_and_comfort

router = APIRouter(prefix="/posts", tags=["posts"])

class CreatePostRequest(BaseModel):
    content: str
    moodTag: Optional[str] = "Buồn bã"
    isPrivate: Optional[bool] = False
    imageUrl: Optional[str] = None

class UpdatePostRequest(BaseModel):
    content: Optional[str] = None
    moodTag: Optional[str] = None
    isPrivate: Optional[bool] = None
    imageUrl: Optional[str] = None

class ReportPostRequest(BaseModel):
    reason: str
    details: Optional[str] = None

class CreateCommentRequest(BaseModel):
    content: str
    parentId: Optional[str] = None

PRESET_POST_IMAGES = [
    {"id": "coding_night", "title": "Đêm Khuya Code DACS4", "url": "/images/posts/coding_night.svg", "tag": "Áp lực"},
    {"id": "warm_tea", "title": "Tách Trà Ấm Áp", "url": "/images/posts/warm_tea.svg", "tag": "Bình yên"},
    {"id": "cat_sleeping", "title": "Mèo Con Ngủ Lười", "url": "/images/posts/cat_sleeping.svg", "tag": "Thư giãn"},
    {"id": "study_desk", "title": "Bàn Học & Deadline", "url": "/images/posts/study_desk.svg", "tag": "Tập trung"},
    {"id": "rain_night", "title": "Đêm Mưa Lạnh", "url": "/images/posts/rain_night.svg", "tag": "Buồn bã"},
    {"id": "starry_sky", "title": "Bầu Trời Ngàn Sao", "url": "/images/posts/starry_sky.svg", "tag": "Hy vọng"},
    {"id": "coffee_quiet", "title": "Cà Phê Tĩnh Lặng", "url": "/images/posts/coffee_quiet.svg", "tag": "Cô đơn"},
    {"id": "cozy_room", "title": "Căn Phòng Ấm Cúng", "url": "/images/posts/cozy_room.svg", "tag": "Chữa lành"},
    {"id": "beach_dawn", "title": "Bình Minh Bờ Biển", "url": "/images/posts/beach_dawn.svg", "tag": "Hy vọng"},
    {"id": "sunflower", "title": "Hoa Hướng Dương", "url": "/images/posts/sunflower.svg", "tag": "Tươi sáng"},
    {"id": "autumn_leaves", "title": "Lá Vàng Mùa Thu", "url": "/images/posts/autumn_leaves.svg", "tag": "Nhẹ nhàng"},
    {"id": "guitar_music", "title": "Tiếng Đàn Guitar", "url": "/images/posts/guitar_music.svg", "tag": "Giai điệu"},
    {"id": "library_books", "title": "Góc Sách Thư Viện", "url": "/images/posts/library_books.svg", "tag": "Tri thức"},
    {"id": "night_train", "title": "Chuyến Tàu Đêm", "url": "/images/posts/night_train.svg", "tag": "Tâm trạng"},
    {"id": "sunset_bridge", "title": "Hoàng Hôn Trên Cầu", "url": "/images/posts/sunset_bridge.svg", "tag": "Lắng đọng"},
]

@router.get("/preset-images")
async def get_preset_post_images():
    return {"images": PRESET_POST_IMAGES}

@router.post("/upload-image")
async def upload_post_image(
    file: UploadFile = File(...),
    user: dict = Depends(authenticate)
):
    allowed_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
    original_name = file.filename or "uploaded.png"
    ext = Path(original_name).suffix.lower()
    if ext not in allowed_exts:
        ext = ".png"

    upload_dir = Path(__file__).resolve().parent.parent / "static" / "images" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    file_id = f"post_{uuid.uuid4().hex[:12]}"
    filename = f"{file_id}{ext}"
    target_path = upload_dir / filename

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Dung lượng ảnh tối đa là 10MB.")

    with open(target_path, "wb") as f:
        f.write(content)

    image_url = f"/images/uploads/{filename}"
    return {
        "message": "Đã tải ảnh lên thành công.",
        "imageUrl": image_url
    }

# 1. Danh sách bài viết đã duyệt
@router.get("/")
async def list_posts(
    moodTag: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(8, ge=1, le=100),
    user: Optional[dict] = Depends(optional_auth)
):
    current_user_id = user.get("userId") if user else None
    result = get_approved_posts(
        mood_tag=moodTag,
        keyword=keyword,
        page=page,
        limit=limit,
        current_user_id=current_user_id
    )
    return result

# 2. Bài viết của chính mình
@router.get("/me")
@router.get("/my-posts")
async def my_posts(
    user: dict = Depends(authenticate),
    page: Optional[int] = None,
    limit: Optional[int] = None
):
    safe_p = None
    if page is not None and isinstance(page, (int, str)):
        try:
            safe_p = int(page)
        except Exception:
            pass
    safe_l = None
    if limit is not None and isinstance(limit, (int, str)):
        try:
            safe_l = int(limit)
        except Exception:
            pass

    result = get_posts_by_user_id(user["userId"], current_user_id=user["userId"], page=safe_p, limit=safe_l)
    if isinstance(result, dict):
        return result
    return {"posts": result}

# 3. Bài viết đã lưu
@router.get("/saved")
@router.get("/saved/all")
async def saved_posts(
    user: dict = Depends(authenticate),
    page: Optional[int] = None,
    limit: Optional[int] = None
):
    safe_p = None
    if page is not None and isinstance(page, (int, str)):
        try:
            safe_p = int(page)
        except Exception:
            pass
    safe_l = None
    if limit is not None and isinstance(limit, (int, str)):
        try:
            safe_l = int(limit)
        except Exception:
            pass

    result = get_saved_posts(user["userId"], page=safe_p, limit=safe_l)
    if isinstance(result, dict):
        return result
    return {"posts": result}

# 4. Đăng bài viết mới
@router.post("/", status_code=201, dependencies=[Depends(post_rate_limiter)])
async def create_new_post(body: CreatePostRequest, user: dict = Depends(authenticate)):
    clean_content = body.content.strip()
    if not clean_content:
        raise HTTPException(status_code=400, detail="Nội dung tâm sự không được để trống.")

    post_id = str(uuid.uuid4())
    mood_tag = (body.moodTag or "Buồn bã").strip()

    # 1. Lưu PENDING
    new_post = create_post(
        post_id=post_id,
        user_id=user["userId"],
        mood_tag=mood_tag,
        content=clean_content,
        image_url=body.imageUrl.strip() if body.imageUrl else None,
        is_private=bool(body.isPrivate),
        status="PENDING"
    )

    # 2. AI kiểm duyệt
    ai_result = await inspect_and_comfort(clean_content)
    if ai_result.get("is_toxic") or not ai_result.get("approved"):
        reason = ai_result.get("reason") or "Nội dung không phù hợp với tiêu chuẩn an toàn cộng đồng."
        update_post_status(post_id, "REJECTED", reason)
        create_notification(
            user_id=user["userId"],
            title="⚠️ Bài viết chưa được AI duyệt",
            message=f"Heli AI đã quét tự động và từ chối hiển thị công khai: {reason}. Bạn vẫn có thể xem lại bài viết tại mục 'Bài viết của tôi'.",
            notif_type="POST_REJECTED",
            link="/saved"
        )
        raise HTTPException(
            status_code=400,
            detail=reason
        )

    # 3. AI Tự động phê duyệt (không qua admin)
    update_post_status(post_id, "APPROVED", None)
    new_post["status"] = "APPROVED"

    # Thông báo tự động từ AI tới tác giả
    create_notification(
        user_id=user["userId"],
        title="🤖 Bài viết đã được AI duyệt tự động",
        message="Tâm sự của bạn đã vượt qua bộ lọc an toàn và được AI duyệt đăng tải tức thì lên Bảng tin cộng đồng.",
        notif_type="POST_APPROVED",
        link=f"/?focus={post_id}"
    )

    # Tự động tạo câu an ủi từ AI
    comfort_comment = None
    if ai_result.get("comfort_message"):
        comfort_comment = create_comment(
            comment_id=str(uuid.uuid4()),
            post_id=post_id,
            author_name="Heli AI Buddy",
            content=ai_result["comfort_message"],
            is_ai_bot=True
        )
        create_notification(
            user_id=user["userId"],
            title="💬 Heli AI Buddy đã để lại lời an ủi",
            message=f'Heli AI nhắn gửi: "{ai_result["comfort_message"]}"',
            notif_type="AI_COMFORT",
            link=f"/?focus={post_id}"
        )

    return {
        "message": "Tâm sự riêng tư của bạn đã được lưu an toàn (Chỉ mình bạn xem được)." if body.isPrivate else "Bài viết tâm sự đã được chia sẻ thành công lên cộng đồng.",
        "post": new_post,
        "comfortMessage": ai_result.get("comfort_message"),
        "comfortComment": comfort_comment
    }

# 5. Chi tiết bài viết & danh sách bình luận
@router.get("/{post_id}")
async def get_post_detail(post_id: str, user: Optional[dict] = Depends(optional_auth)):
    current_user_id = user.get("userId") if user else None
    post = get_post_by_id(post_id, current_user_id)
    if not post:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài viết.")

    if post.get("is_private"):
        if not user or (user.get("userId") != post.get("user_id") and user.get("role") != "admin"):
            raise HTTPException(status_code=403, detail="Bài viết này ở chế độ riêng tư (Chỉ mình tôi).")

    comments = get_comments_by_post_id(post_id)
    return {"post": post, "comments": comments}

# 6. Sửa bài viết
@router.put("/{post_id}")
async def update_existing_post(post_id: str, body: UpdatePostRequest, user: dict = Depends(authenticate)):
    post = get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Bài viết không tồn tại.")

    is_admin = user.get("role") == "admin"
    if not is_admin and post.get("user_id") != user["userId"]:
        raise HTTPException(status_code=403, detail="Bạn chỉ có quyền chỉnh sửa bài viết của chính mình.")

    if body.content and body.content.strip() != post.get("content"):
        ai_result = await inspect_and_comfort(body.content.strip())
        if ai_result.get("is_toxic") or not ai_result.get("approved"):
            raise HTTPException(
                status_code=400,
                detail=ai_result.get("reason") or "Nội dung chỉnh sửa chứa ngôn từ không phù hợp với tiêu chuẩn an toàn cộng đồng."
            )

    try:
        updated = update_post(
            post_id=post_id,
            user_id=user["userId"],
            content=body.content.strip() if body.content else None,
            mood_tag=body.moodTag,
            image_url=body.imageUrl,
            is_private=body.isPrivate,
            is_admin=is_admin
        )
        return {"message": "Cập nhật bài viết thành công.", "post": updated}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 7. Xóa bài viết
@router.delete("/{post_id}")
async def delete_existing_post(post_id: str, user: dict = Depends(authenticate)):
    is_admin = user.get("role") == "admin"
    try:
        delete_post(post_id, user_id=user["userId"], is_admin=is_admin)
        return {"message": "Đã xóa bài viết thành công."}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 8. Thích bài viết
@router.post("/{post_id}/like")
async def like_post(post_id: str, user: dict = Depends(authenticate)):
    post = get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Bài viết không tồn tại.")

    result = toggle_like_post(post_id, user["userId"])
    if result["liked"] and (post.get("userId") or post.get("user_id")) != user["userId"]:
        create_notification(
            user_id=(post.get("userId") or post.get("user_id")),
            title="❤️ Lượt thích mới cho tâm sự của bạn",
            message=f"Một người bạn ẩn danh vừa thả tim bài viết của bạn.",
            notif_type="LIKE",
            link=f"/?focus={post_id}"
        )
    return {
        "message": "Đã thích bài viết" if result["liked"] else "Đã bỏ thích",
        "liked": result["liked"],
        "likeCount": result["likeCount"]
    }

# 9. Lưu bài viết
@router.post("/{post_id}/save")
async def save_post(post_id: str, user: dict = Depends(authenticate)):
    post = get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Bài viết không tồn tại.")

    result = toggle_save_post(post_id, user["userId"])
    return {
        "message": "Đã lưu bài viết vào danh sách cá nhân" if result["saved"] else "Đã bỏ lưu bài viết",
        "saved": result["saved"]
    }

# 10. Báo cáo bài viết
@router.post("/{post_id}/report", status_code=201)
async def report_existing_post(post_id: str, body: ReportPostRequest, user: dict = Depends(authenticate)):
    if not body.reason.strip():
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp lý do báo cáo vi phạm.")

    post = get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Bài viết không tồn tại.")

    rep = report_post(
        report_id=str(uuid.uuid4()),
        post_id=post_id,
        reporter_id=user["userId"],
        reason=body.reason.strip(),
        details=body.details.strip() if body.details else None
    )
    return {
        "message": "Báo cáo vi phạm đã được gửi đến Ban quản trị kiểm duyệt.",
        "reportId": rep["id"]
    }

# 11. Gửi bình luận
@router.post("/{post_id}/comments", status_code=201, dependencies=[Depends(post_rate_limiter)])
async def add_comment(post_id: str, body: CreateCommentRequest, user: dict = Depends(authenticate)):
    clean_content = body.content.strip()
    if not clean_content:
        raise HTTPException(status_code=400, detail="Nội dung bình luận không được để trống.")

    post = get_post_by_id(post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Bài viết không tồn tại.")

    ai_result = await inspect_and_comfort(clean_content)
    if ai_result.get("is_toxic"):
        raise HTTPException(
            status_code=400,
            detail=ai_result.get("reason") or "Bình luận chứa từ ngữ tiêu cực hoặc công kích, không thể đăng tải."
        )

    comment = create_comment(
        comment_id=str(uuid.uuid4()),
        post_id=post_id,
        parent_id=body.parentId,
        user_id=user["userId"],
        author_name=user["anonymousName"],
        content=clean_content,
        is_ai_bot=False
    )
    return {"message": "Bình luận thành công", "comment": comment}

# 12. Xóa bình luận
@router.delete("/{post_id}/comments/{comment_id}")
async def remove_comment(post_id: str, comment_id: str, user: dict = Depends(authenticate)):
    is_admin = user.get("role") == "admin"
    try:
        delete_comment(comment_id, user_id=user["userId"], is_admin=is_admin)
        return {"message": "Đã xóa bình luận thành công."}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except ValueError as ve:
        raise HTTPException(status_code=404, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
