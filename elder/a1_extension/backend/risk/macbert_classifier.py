from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

import torch
from torch import nn
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer

from .classifier import AdRiskClassifier
from .fusion import fuse_macbert_and_rules


RISK_TAGS = [
    "绝对疗效承诺",
    "将保健食品描述为治病",
    "利用疾病后果制造恐慌",
    "诱导停止或替换现有药物或治疗",
    "假借医生、专家或患者背书",
    "限时付款、加群领疗程等高压交易动作",
]


class MultiLabelInferenceModel(nn.Module):
    def __init__(self, model_dir: Path):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(model_dir / "encoder")
        hidden = self.encoder.config.hidden_size
        self.classifier = nn.Linear(hidden, len(RISK_TAGS))
        self.classifier.load_state_dict(torch.load(model_dir / "classifier.pt", map_location="cpu"))

    def forward(self, input_ids, attention_mask=None, token_type_ids=None):
        out = self.encoder(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
        pooled = out.pooler_output if getattr(out, "pooler_output", None) is not None else out.last_hidden_state[:, 0]
        return self.classifier(pooled)


class MacBertRiskPipeline:
    def __init__(self, models_dir: str | Path, device: str | None = None, max_length: int | None = None, stride: int | None = None):
        self.models_dir = Path(models_dir)
        self.ad_dir = self.models_dir / "macbert_ad"
        self.risk_dir = self.models_dir / "macbert_risk"
        self.multi_dir = self.models_dir / "macbert_multilabel"
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.tokenizer = AutoTokenizer.from_pretrained(self.ad_dir)
        extra_path = self.risk_dir / "training_extra.json"
        extra = json.loads(extra_path.read_text(encoding="utf-8")) if extra_path.exists() else {}
        self.max_length = int(max_length or extra.get("max_length", 256) or 256)
        self.stride = int(stride or max(32, self.max_length // 4))
        self.ad_model = AutoModelForSequenceClassification.from_pretrained(self.ad_dir).to(self.device).eval()
        self.risk_model = AutoModelForSequenceClassification.from_pretrained(self.risk_dir).to(self.device).eval()
        self.multi_model = MultiLabelInferenceModel(self.multi_dir).to(self.device).eval() if self.multi_dir.exists() else None
        thresholds_path = self.multi_dir / "thresholds.json"
        self.tag_thresholds = json.loads(thresholds_path.read_text(encoding="utf-8")) if thresholds_path.exists() else {tag: 0.5 for tag in RISK_TAGS}
        self.rule = AdRiskClassifier()

    def _chunks(self, text: str) -> list[dict[str, torch.Tensor]]:
        encoded = self.tokenizer(
            text,
            max_length=self.max_length,
            truncation=True,
            stride=self.stride,
            return_overflowing_tokens=True,
            padding="max_length",
            return_tensors="pt",
        )
        n = encoded["input_ids"].shape[0]
        chunks = []
        for i in range(n):
            chunks.append({k: v[i:i + 1].to(self.device) for k, v in encoded.items() if k in ("input_ids", "attention_mask", "token_type_ids")})
        return chunks

    @torch.no_grad()
    def classify(self, full_text: str) -> dict[str, Any]:
        text = normalize_text(full_text)
        if not text:
            return self.rule.classify(text).to_dict()
        chunks = self._chunks(text)
        ad_scores = []
        risk_probs = []
        tag_probs = []
        for chunk in chunks:
            ad_prob = torch.softmax(self.ad_model(**chunk).logits, dim=-1)[0, 1].detach().cpu().item()
            ad_scores.append(ad_prob)
            risk_probs.append(torch.softmax(self.risk_model(**chunk).logits, dim=-1)[0].detach().cpu())
            if self.multi_model is not None:
                tag_probs.append(torch.sigmoid(self.multi_model(**chunk))[0].detach().cpu())

        ad_score = max(ad_scores) if ad_scores else 0.0
        risk_stack = torch.stack(risk_probs) if risk_probs else torch.zeros((1, 3))
        risk_agg = risk_stack.max(dim=0).values
        risk_level = int(torch.argmax(risk_agg).item())

        risk_tags = []
        if tag_probs:
            tag_agg = torch.stack(tag_probs).max(dim=0).values
            for tag, prob in zip(RISK_TAGS, tag_agg.tolist()):
                if prob >= float(self.tag_thresholds.get(tag, 0.5)):
                    risk_tags.append(tag)

        macbert = {
            "full_text": text,
            "content_type": "ad" if ad_score >= 0.5 else "non_ad",
            "is_ad": 1 if ad_score >= 0.5 else 0,
            "ad_score": ad_score,
            "risk_level": risk_level,
            "final_label": risk_level if ad_score >= 0.5 else None,
            "risk_tags": risk_tags,
            "evidence_spans": [],
            "abstain": 0,
            "needs_review": False,
            "model_version": "hfl/chinese-macbert-base-head-tuned",
        }
        rule_result = self.rule.classify(text).to_dict()
        return fuse_macbert_and_rules(full_text=text, macbert=macbert, rule=rule_result)


def normalize_text(text: object) -> str:
    text = "" if text is None else str(text)
    return re.sub(r"\s+", " ", text).strip()


# ---- 进程内单例(模型只加载一次) ----
import threading as _threading
_PIPELINE = None
_PIPELINE_LOCK = _threading.Lock()


def get_default_pipeline(models_dir=None):
    """懒加载单例。models_dir 缺省: 环境变量 A1_MODELS_DIR -> a1_extension/models。"""
    global _PIPELINE
    if _PIPELINE is not None:
        return _PIPELINE
    with _PIPELINE_LOCK:
        if _PIPELINE is None:
            if models_dir is None:
                models_dir = os.environ.get("A1_MODELS_DIR")
            if not models_dir:
                models_dir = str(Path(__file__).resolve().parents[2] / "models")
            _PIPELINE = MacBertRiskPipeline(models_dir)
    return _PIPELINE
