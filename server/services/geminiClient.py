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
    try:
        model = env.GEMINI_MODEL or "gemini-1.5-flash"
        call_coro = client.aio.models.generate_content(
            model=model,
            contents=prompt
        )
        response = await asyncio.wait_for(call_coro, timeout=8.0)
        return response.text or ""
    except Exception as e:
        _last_network_fail_time = time.time()
        print(f"[Gemini Client] Không thể kết nối Gemini API ({type(e).__name__}) -> Chuyển sang Heuristic Fallback thông minh")
        return ""

