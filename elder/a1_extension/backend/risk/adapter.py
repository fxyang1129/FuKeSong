from __future__ import annotations

from typing import Any

from .classifier import AdRiskClassifier


def extract_text_from_upstream_response(payload: dict[str, Any]) -> str:
    """Extract text from existing OCR/ASR/video service responses.

    Existing services return {"code": 0, "message": "...", "data": {...}}.
    This adapter reads from that response without changing it.
    """
    data = payload.get("data", payload)
    if not isinstance(data, dict):
        return ""
    text = data.get("text")
    if isinstance(text, str):
        return text

    pieces: list[str] = []
    for key in ("blocks", "segments", "frames"):
        value = data.get(key)
        if not isinstance(value, list):
            continue
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                pieces.append(item["text"])
    return "\n".join(pieces)


def classify_upstream_response(payload: dict[str, Any]) -> dict[str, Any]:
    full_text = extract_text_from_upstream_response(payload)
    return AdRiskClassifier().classify(full_text).to_dict()


def classify_upstream_response_with_macbert(payload: dict[str, Any], models_dir: str | None = None) -> dict[str, Any]:
    """用 MacBERT pipeline 做端到端分类。models_dir 缺省走进程内单例(模型只加载一次)。"""
    from .macbert_classifier import get_default_pipeline

    full_text = extract_text_from_upstream_response(payload)
    return get_default_pipeline(models_dir).classify(full_text)
