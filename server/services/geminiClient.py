import sys
import time
import asyncio
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from google import genai
from server.config import env

is_ai_configured = bool(env.GEMINI_API_KEY and not env.GEMINI_API_KEY.startswith("AQ.Fake"))
client = None
_last_network_fail_time = 0.0

if is_ai_configured:
    try:
        client = genai.Client(api_key=env.GEMINI_API_KEY)
        print(f"[Gemini AI] Khởi tạo thành công với model: {env.GEMINI_MODEL}")
    except Exception as e:
        print(f"[Gemini AI] Lỗi khởi tạo client: {e}")
        client = None


async def generate_ai_content(prompt: str) -> str:
    global _last_network_fail_time
    if not is_ai_configured or not client:
        return ""
    if time.time() - _last_network_fail_time < 30.0:
        return ""

    models_to_try = [env.GEMINI_MODEL or "gemini-2.5-flash"]
    if env.GEMINI_FALLBACK_MODEL and env.GEMINI_FALLBACK_MODEL not in models_to_try:
        models_to_try.append(env.GEMINI_FALLBACK_MODEL)

    last_err = None
    for model_name in models_to_try:
        try:
            call_coro = client.aio.models.generate_content(
                model=model_name,
                contents=prompt
            )
            response = await asyncio.wait_for(call_coro, timeout=8.0)
            if response and getattr(response, "text", None):
                return response.text
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            # Nếu model không tồn tại hoặc deprecated, thử model dự phòng tiếp theo
            if "not found" in err_str or "404" in err_str or "unsupported" in err_str:
                continue
            break

    _last_network_fail_time = time.time()
    print(f"[Gemini Client] Không thể kết nối Gemini API ({type(last_err).__name__}) -> Chuyển sang Heuristic Fallback")
    return ""
