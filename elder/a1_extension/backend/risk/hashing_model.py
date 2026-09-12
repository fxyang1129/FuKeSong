from __future__ import annotations

# DEPRECATED: 早期 hashing + LR 基线,已被 MacBERT 取代。
# 保留是为了对照基线指标(M1/M2 实验报告里的 H0 行)。
# 不要在新代码里直接 import,优先用 MacBertRiskPipeline + fuse_macbert_and_rules。
# ponytail: 全仓库仍可 import,但 API 入口 classify_with_model.py 已加 deprecation 警告。

import re
from pathlib import Path

import numpy as np

from .classifier import AdRiskClassifier

RISK_TAGS = [
    "绝对疗效承诺",
    "将保健食品描述为治病",
    "利用疾病后果制造恐慌",
    "诱导停止或替换现有药物或治疗",
    "假借医生、专家或患者背书",
    "限时付款、加群领疗程等高压交易动作",
]


def normalize_text(text: object) -> str:
    text = "" if text is None else str(text)
    text = re.sub(r"\s+", " ", text.strip())
    return text


def stable_hash(value: str) -> int:
    import hashlib
    return int(hashlib.md5(value.encode("utf-8")).hexdigest()[:8], 16)


def char_ngrams(text: str):
    compact = re.sub(r"\s+", "", normalize_text(text))
    for n in range(1, 4):
        for i in range(max(0, len(compact) - n + 1)):
            yield compact[i:i + n]


def vectorize_one(text: str, n_features: int) -> np.ndarray:
    x = np.zeros((1, n_features), dtype=np.float32)
    count = 0
    for token in char_ngrams(text):
        idx = stable_hash(token) % n_features
        sign = 1.0 if stable_hash("s:" + token) % 2 == 0 else -1.0
        x[0, idx] += sign
        count += 1
    if count:
        x[0] /= np.sqrt(count)
    return x


def add_bias(x: np.ndarray) -> np.ndarray:
    return np.concatenate([x, np.ones((x.shape[0], 1), dtype=np.float32)], axis=1)


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    exp = np.exp(z)
    return exp / exp.sum(axis=1, keepdims=True)


class HashingA1Model:
    def __init__(self, model_dir: str | Path):
        model_dir = Path(model_dir)
        task_a = np.load(model_dir / "taskA_hashing_logreg.npz", allow_pickle=True)
        task_b = np.load(model_dir / "taskB_hashing_logreg.npz", allow_pickle=True)
        task_d = np.load(model_dir / "taskD_hashing_logreg.npz", allow_pickle=True)
        self.w_a = task_a["weights"]
        self.w_b = task_b["weights"]
        self.w_d = task_d["weights"]
        self.n_features = int(task_a["n_features"])
        self.rules = AdRiskClassifier()

    def classify(self, full_text: str) -> dict:
        text = normalize_text(full_text)
        x = vectorize_one(text, self.n_features)
        ad_score = float(sigmoid(add_bias(x) @ self.w_a)[0])
        rule_result = self.rules.classify(text)
        if ad_score < 0.5 and not (rule_result.is_ad == 1 and rule_result.risk_level == 2):
            return {
                "full_text": text,
                "content_type": "non_ad",
                "is_ad": 0,
                "ad_score": round(ad_score, 4),
                "risk_level": None,
                "final_label": None,
                "risk_tags": [],
                "evidence_spans": [],
                "abstain": 0,
                "needs_review": False,
                "model_version": "hashing-logreg-baseline",
            }

        risk_probs = softmax(add_bias(x) @ self.w_b)[0]
        risk_level = int(risk_probs.argmax())
        tag_probs = sigmoid(add_bias(x) @ self.w_d)[0]
        model_tags = [tag for tag, prob in zip(RISK_TAGS, tag_probs) if prob >= 0.5]
        tags = sorted(set(model_tags) | set(rule_result.risk_tags))
        if rule_result.risk_level == 2:
            risk_level = 2
        return {
            "full_text": text,
            "content_type": "ad",
            "is_ad": 1,
            "ad_score": round(ad_score, 4),
            "risk_level": risk_level,
            "final_label": risk_level,
            "risk_tags": tags,
            "evidence_spans": [item.__dict__ for item in rule_result.evidence_spans],
            "abstain": 0,
            "needs_review": False,
            "model_version": "hashing-logreg-baseline+rules-high-risk-fallback",
        }
