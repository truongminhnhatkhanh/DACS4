import asyncio
import json
import re
import sys
import time
from typing import Any, Optional, Union

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from google import genai
from server.config import env

_NETWORK_FAIL_COOLDOWN_SECONDS = 10.0
is_ai_configured = bool(env.GEMINI_API_KEY and not env.GEMINI_API_KEY.startswith("AQ.Fake"))
client = None
_last_network_fail_time = 0.0

if is_ai_configured:
    try:
        client = genai.Client(api_key=env.GEMINI_API_KEY)
        print(f"[Gemini AI] Khởi tạo thành công với model: {env.GEMINI_MODEL} (dự phòng: {env.GEMINI_FALLBACK_MODEL})")
    except Exception as e:
        print(f"[Gemini AI] Lỗi khởi tạo client: {e}")
        client = None


def _build_model_candidates() -> list[str]:
    """Build ordered, deduplicated list of Gemini models to try."""
    raw_candidates = [
        env.GEMINI_MODEL or "gemini-3.5-flash-lite",
        env.GEMINI_FALLBACK_MODEL or "gemini-4-hydrogen",
        "gemini-3.1-flash-lite",
    ]
    candidates = []
    for model_name in raw_candidates:
        clean = (model_name or "").strip()
        if clean and clean not in candidates:
            candidates.append(clean)
    return candidates


def _resolve_thinking_level(model_name: str, thinking_level: Optional[str]) -> Optional[str]:
    """Map thinking_level to values supported by the target model."""
    if not thinking_level:
        return None
    if thinking_level == "minimal" and (model_name.startswith("gemini-4") or model_name == "gemini-3.8-flash"):
        return "low"
    return thinking_level


def _extract_interaction_text(interaction) -> str:
    """Extract final output text from a Gemini Interactions response."""
    output_text = getattr(interaction, "output_text", None)
    if isinstance(output_text, str) and output_text.strip():
        return output_text.strip()

    chunks = []
    for step in getattr(interaction, "steps", None) or []:
        if getattr(step, "type", None) != "model_output":
            continue
        for item in getattr(step, "content", None) or []:
            if getattr(item, "type", None) == "text":
                text = getattr(item, "text", None)
                if isinstance(text, str) and text:
                    chunks.append(text)
    return "".join(chunks).strip()


def parse_ai_json(text: str) -> dict:
    """Parse JSON from AI output, tolerating markdown fences or stray text."""
    clean = re.sub(r"```(?:json)?|```", "", text or "", flags=re.IGNORECASE).strip()
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", clean, flags=re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


async def generate_ai_content(
    prompt: Union[str, list[dict[str, Any]]],
    *,
    system_instruction: Optional[str] = None,
    response_format: Optional[dict] = None,
    thinking_level: Optional[str] = "minimal",
    timeout_seconds: float = 12.0,
) -> str:
    """Generate text from Gemini Interactions API with automatic model fallback."""
    global _last_network_fail_time
    if not is_ai_configured or not client:
        return ""
    if time.time() - _last_network_fail_time < _NETWORK_FAIL_COOLDOWN_SECONDS:
        return ""

    last_err = None
    for model_name in _build_model_candidates():
        try:
            kwargs = {
                "model": model_name,
                "input": prompt,
                "store": False,
            }
            if system_instruction:
                kwargs["system_instruction"] = system_instruction
            resolved_thinking = _resolve_thinking_level(model_name, thinking_level)
            if resolved_thinking:
                kwargs["generation_config"] = {"thinking_level": resolved_thinking}
            if response_format:
                kwargs["response_format"] = response_format

            interaction = await asyncio.wait_for(
                client.aio.interactions.create(**kwargs),
                timeout=timeout_seconds,
            )
            text = _extract_interaction_text(interaction)
            if text:
                _last_network_fail_time = 0.0
                return text
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            print(f"[Gemini Client] Model {model_name} lỗi ({type(e).__name__}): {e}")
            if any(token in err_str for token in ("api_key_invalid", "api key not valid", "permission_denied", "401", "403")):
                break
            continue

    _last_network_fail_time = time.time()
    print(f"[Gemini Client] Không thể kết nối Gemini API ({type(last_err).__name__ if last_err else 'EmptyResponse'}) -> Chuyển sang Heuristic Fallback")
    return ""
