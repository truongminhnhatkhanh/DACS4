import time
import threading
from collections import defaultdict, deque
from fastapi import Request, HTTPException


class SlidingWindowRateLimiter:
    """Rate limiter theo địa chỉ IP dùng cửa sổ trượt (Sliding Window)."""

    def __init__(self, max_requests: int, window_seconds: int, detail: str = "Quá nhiều yêu cầu. Vui lòng thử lại sau ít phút."):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.detail = detail
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    async def __call__(self, request: Request):
        forwarded = request.headers.get("x-forwarded-for")
        client_ip = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "unknown")
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._hits[client_ip]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                raise HTTPException(status_code=429, detail=self.detail)
            bucket.append(now)


auth_rate_limiter = SlidingWindowRateLimiter(
    max_requests=25,
    window_seconds=60,
    detail="Bạn thao tác xác thực quá nhanh. Vui lòng đợi 1 phút rồi thử lại."
)

post_rate_limiter = SlidingWindowRateLimiter(
    max_requests=20,
    window_seconds=60,
    detail="Bạn đăng tải nội dung quá nhanh. Vui lòng thử lại sau giây lát."
)

ai_rate_limiter = SlidingWindowRateLimiter(
    max_requests=30,
    window_seconds=60,
    detail="Bạn gửi yêu cầu tới Trợ lý AI quá nhanh. Vui lòng đợi giây lát."
)
