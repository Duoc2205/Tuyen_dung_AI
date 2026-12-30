"""Nhận dạng ý định câu hỏi chatbot chế độ cơ bản: mô hình khi đủ chắc, không thì luật từ khóa (chat_rules).

Mô hình = embedding đa ngữ có sẵn của hệ thống (multilingual-e5-small) + hồi quy logistic, học từ app/data/chat_intents.jsonl
(N9 + phần dev của N7, xem docs/data.md mục 6); chạy trên máy chủ, không gọi dịch vụ ngoài. C và ngưỡng MIN_PROB chọn bằng
kiểm tra chéo trên tập huấn luyện (scripts/eval/eval_chatbot.py --tune-only), không dùng tập test.
Không nạp được mô hình -> dùng luật từ khóa.
"""
import json
import logging
from functools import lru_cache
from pathlib import Path

from . import chat_rules
from .embedding import encoder

log = logging.getLogger(__name__)
TRAIN = Path(__file__).resolve().parents[1] / "data" / "chat_intents.jsonl"
C, MIN_PROB = 300, 0.4


def load_train() -> list[dict]:
    return [json.loads(x) for x in TRAIN.read_text(encoding="utf-8").splitlines() if x.strip()]


@lru_cache(maxsize=1)
def _model():
    from sklearn.linear_model import LogisticRegression
    rows = load_train()
    return LogisticRegression(C=C, max_iter=3000).fit(encoder().encode([r["q"] for r in rows], "cv"), [r["intent"] for r in rows])


@lru_cache(maxsize=512)  # câu hỏi đã ẩn danh; cùng câu được hỏi lại hoặc xem lại khi xét câu hỏi trước
def detect(question: str) -> str:
    rule = chat_rules.detect_intent(question)
    if chat_rules.is_score_change(question):  # đòi sửa điểm: luật chặn cứng, không để mô hình quyết định
        return "unknown"
    try:
        m = _model()
        p = m.predict_proba(encoder().encode([question], "cv"))[0]
    except Exception:
        log.exception("Nhận dạng ý định: không dùng được mô hình, chuyển sang luật từ khóa")
        return rule
    return str(m.classes_[p.argmax()]) if p.max() >= MIN_PROB else rule
