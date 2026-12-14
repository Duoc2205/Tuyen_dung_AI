"""Kết nối Claude API (SDK anthropic). Chỉ dùng cho đọc CV và diễn giải — không chấm điểm.

Khóa lấy từ ANTHROPIC_API_KEY trong .env. Không có khóa -> LLMUnavailable để API trả 503 rõ ràng.
"""
import json

import anthropic

from ..config import settings


class LLMUnavailable(RuntimeError):
    pass


_client: anthropic.Anthropic | None = None


def client() -> anthropic.Anthropic:
    global _client
    if not settings.anthropic_api_key:
        raise LLMUnavailable("Chưa cấu hình ANTHROPIC_API_KEY")
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=60.0)
    return _client


def _create(**kw):
    try:
        return client().beta.messages.create(
            model=settings.llm_model,
            # bị từ chối do bộ lọc an toàn -> máy chủ tự chạy lại trên mô hình dự phòng
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            **kw,
        )
    except anthropic.AuthenticationError as e:
        raise LLMUnavailable("Khóa Claude API không hợp lệ") from e
    except anthropic.RateLimitError as e:
        raise LLMUnavailable("Claude API đang quá tải, thử lại sau") from e
    except anthropic.APIStatusError as e:
        raise LLMUnavailable(f"Claude API lỗi {e.status_code}") from e
    except anthropic.APIConnectionError as e:
        raise LLMUnavailable("Không kết nối được Claude API") from e


def complete_json(system: str, user: str, schema: dict) -> dict:
    """Structured output: JSON đúng schema (dùng cho trích xuất CV, tdai.extract_llm)."""
    resp = _create(max_tokens=16000, system=system, messages=[{"role": "user", "content": user}],
                   output_config={"effort": settings.llm_extract_effort,
                                  "format": {"type": "json_schema", "schema": schema}})
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise LLMUnavailable(f"Trích xuất LLM dừng: {resp.stop_reason}")
    return json.loads(next(b.text for b in resp.content if b.type == "text"))


def complete(system: list[dict], messages: list[dict], max_tokens: int = 4000) -> str:
    """Gọi Messages API, trả văn bản trả lời. Lỗi API -> LLMUnavailable (kèm loại lỗi)."""
    resp = _create(max_tokens=max_tokens, system=system, messages=messages,
                   output_config={"effort": settings.llm_effort})
    if resp.stop_reason == "refusal":
        return "Xin lỗi, mình không thể trả lời câu hỏi này."
    return "".join(b.text for b in resp.content if b.type == "text").strip()
