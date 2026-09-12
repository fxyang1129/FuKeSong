from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import re
import sys
import time
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


RISK_TAGS = [
    "绝对疗效承诺",
    "将保健食品描述为治病",
    "利用疾病后果制造恐慌",
    "诱导停止或替换现有药物或治疗",
    "假借医生、专家或患者背书",
    "限时付款、加群领疗程等高压交易动作",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_text(text: object) -> str:
    text = "" if text is None else str(text)
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    text = text.translate(str.maketrans({
        "，": ",",
        "。": ".",
        "！": "!",
        "？": "?",
        "；": ";",
        "：": ":",
        "（": "(",
        "）": ")",
        "【": "[",
        "】": "]",
    }))
    return text


def char_ngrams(text: str, min_n: int = 1, max_n: int = 3) -> Iterable[str]:
    text = normalize_text(text)
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return
    for n in range(min_n, max_n + 1):
        if len(compact) < n:
            continue
        for i in range(len(compact) - n + 1):
            yield compact[i:i + n]


def stable_hash(value: str) -> int:
    return int(hashlib.md5(value.encode("utf-8")).hexdigest()[:8], 16)


def vectorize(texts: list[str], n_features: int) -> np.ndarray:
    x = np.zeros((len(texts), n_features), dtype=np.float32)
    for row, text in enumerate(texts):
        count = 0
        for token in char_ngrams(text):
            idx = stable_hash(token) % n_features
            sign = 1.0 if stable_hash("s:" + token) % 2 == 0 else -1.0
            x[row, idx] += sign
            count += 1
        if count:
            x[row] /= math.sqrt(count)
    return x


def add_bias(x: np.ndarray) -> np.ndarray:
    return np.concatenate([x, np.ones((x.shape[0], 1), dtype=np.float32)], axis=1)


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -40, 40)))


def softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    exp = np.exp(z)
    return exp / exp.sum(axis=1, keepdims=True)


def train_binary(x: np.ndarray, y: np.ndarray, *, seed: int, epochs: int, lr: float, l2: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    xb = add_bias(x)
    w = rng.normal(0, 0.01, size=xb.shape[1]).astype(np.float32)
    y = y.astype(np.float32)
    for _ in range(epochs):
        p = sigmoid(xb @ w)
        grad = xb.T @ (p - y) / len(y)
        grad[:-1] += l2 * w[:-1]
        w -= lr * grad
    return w


def train_softmax(x: np.ndarray, y: np.ndarray, *, n_classes: int, seed: int, epochs: int, lr: float, l2: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    xb = add_bias(x)
    w = rng.normal(0, 0.01, size=(xb.shape[1], n_classes)).astype(np.float32)
    y_one = np.eye(n_classes, dtype=np.float32)[y.astype(int)]
    for _ in range(epochs):
        p = softmax(xb @ w)
        grad = xb.T @ (p - y_one) / len(y)
        grad[:-1] += l2 * w[:-1]
        w -= lr * grad
    return w


def train_multilabel(x: np.ndarray, y: np.ndarray, *, seed: int, epochs: int, lr: float, l2: float) -> np.ndarray:
    rng = np.random.default_rng(seed)
    xb = add_bias(x)
    w = rng.normal(0, 0.01, size=(xb.shape[1], y.shape[1])).astype(np.float32)
    y = y.astype(np.float32)
    for _ in range(epochs):
        p = sigmoid(xb @ w)
        grad = xb.T @ (p - y) / len(y)
        grad[:-1] += l2 * w[:-1]
        w -= lr * grad
    return w


def binary_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, **prf(tp, fp, fn)}


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def multiclass_metrics(y_true: np.ndarray, y_pred: np.ndarray, labels: list[int]) -> dict:
    per = {}
    matrix = {str(label): {str(pred): 0 for pred in labels} for label in labels}
    for gold, pred in zip(y_true, y_pred):
        matrix[str(int(gold))][str(int(pred))] += 1
    for label in labels:
        tp = int(((y_true == label) & (y_pred == label)).sum())
        fp = int(((y_true != label) & (y_pred == label)).sum())
        fn = int(((y_true == label) & (y_pred != label)).sum())
        per[str(label)] = prf(tp, fp, fn)
    return {
        "per_label": per,
        "macro_f1": round(float(np.mean([item["f1"] for item in per.values()])), 4),
        "high_risk_recall": per["2"]["recall"],
        "confusion_matrix": matrix,
    }


def multilabel_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    per = {}
    f1s = []
    tps = fps = fns = 0
    for idx, tag in enumerate(RISK_TAGS):
        yt = y_true[:, idx]
        yp = y_pred[:, idx]
        tp = int(((yt == 1) & (yp == 1)).sum())
        fp = int(((yt == 0) & (yp == 1)).sum())
        fn = int(((yt == 1) & (yp == 0)).sum())
        tps += tp
        fps += fp
        fns += fn
        per[tag] = prf(tp, fp, fn)
        f1s.append(per[tag]["f1"])
    return {
        "per_tag": per,
        "macro_f1": round(float(np.mean(f1s)), 4),
        "micro": prf(tps, fps, fns),
    }


def predict_binary(x: np.ndarray, w: np.ndarray, threshold: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    p = sigmoid(add_bias(x) @ w)
    return p, (p >= threshold).astype(int)


def predict_softmax(x: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = softmax(add_bias(x) @ w)
    return p, p.argmax(axis=1)


def predict_multilabel(x: np.ndarray, w: np.ndarray, threshold: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    p = sigmoid(add_bias(x) @ w)
    return p, (p >= threshold).astype(int)


def write_errors(path: Path, rows: list[dict], y_true: np.ndarray, y_pred: np.ndarray, probs: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "gold", "pred", "confidence", "full_text"])
        writer.writeheader()
        for row, gold, pred, prob in zip(rows, y_true, y_pred, probs):
            if int(gold) == int(pred):
                continue
            if hasattr(prob, "ndim") and prob.ndim == 1:
                confidence = float(prob[int(pred)])
            else:
                confidence = float(prob)
            writer.writerow({
                "sample_id": row.get("sample_id", ""),
                "gold": int(gold),
                "pred": int(pred),
                "confidence": round(confidence, 4),
                "full_text": str(row.get("full_text", ""))[:500],
            })


def rows_from_csv(path: Path) -> list[dict]:
    return pd.read_csv(path).to_dict("records")


def main() -> int:
    parser = argparse.ArgumentParser(description="Train dependency-light hashing logistic baselines for A1.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--artifact-dir", required=True)
    parser.add_argument("--seed", type=int, default=20260911)
    parser.add_argument("--n-features", type=int, default=4096)
    parser.add_argument("--epochs", type=int, default=900)
    parser.add_argument("--lr", type=float, default=0.25)
    parser.add_argument("--l2", type=float, default=0.0005)
    args = parser.parse_args()

    root = Path(args.data_dir)
    artifact = Path(args.artifact_dir)
    metrics_dir = artifact / "metrics"
    errors_dir = artifact / "errors"
    models_dir = artifact / "models"
    config_dir = artifact / "config"
    logs_dir = artifact / "logs"
    for path in (metrics_dir, errors_dir, models_dir, config_dir, logs_dir):
        path.mkdir(parents=True, exist_ok=True)

    config = {
        "model_family": "hashing_char_ngram_logistic_regression",
        "note": "Dependency-light baseline. Not BGE or MacBERT.",
        "seed": args.seed,
        "n_features": args.n_features,
        "epochs": args.epochs,
        "lr": args.lr,
        "l2": args.l2,
        "python": sys.version,
        "platform": platform.platform(),
        "created_at": int(time.time()),
        "data_files": {p.name: sha256(p) for p in root.glob("*.csv")},
    }
    (config_dir / "hashing_baseline_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    task_a = rows_from_csv(root / "taskA_ad_detection_train.csv")
    x_a = vectorize([r["full_text"] for r in task_a], args.n_features)
    y_a = np.array([int(r["is_ad"]) for r in task_a], dtype=int)
    w_a = train_binary(x_a, y_a, seed=args.seed, epochs=args.epochs, lr=args.lr, l2=args.l2)
    p_a, pred_a = predict_binary(x_a, w_a)
    hard_mask = np.array([int(r.get("hard_negative", 0)) == 1 for r in task_a])
    hard_fp = int(((pred_a == 1) & (y_a == 0) & hard_mask).sum())
    hard_total = int(((y_a == 0) & hard_mask).sum())
    task_a_metrics = {
        "scope": "train only; generated negatives are not formal validation",
        "train": binary_metrics(y_a, pred_a),
        "hard_negative_total": hard_total,
        "hard_negative_false_positive": hard_fp,
        "hard_negative_false_positive_rate": round(hard_fp / hard_total, 4) if hard_total else 0.0,
    }
    np.savez_compressed(models_dir / "taskA_hashing_logreg.npz", weights=w_a, n_features=args.n_features)
    (metrics_dir / "taskA_train_metrics.json").write_text(json.dumps(task_a_metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    train_b = rows_from_csv(root / "taskB_risk_train_strong.csv")
    val_b = rows_from_csv(root / "taskB_risk_validation_strong.csv")
    x_b_train = vectorize([r["full_text"] for r in train_b], args.n_features)
    y_b_train = np.array([int(r["risk_level"]) for r in train_b], dtype=int)
    x_b_val = vectorize([r["full_text"] for r in val_b], args.n_features)
    y_b_val = np.array([int(r["risk_level"]) for r in val_b], dtype=int)
    w_b = train_softmax(x_b_train, y_b_train, n_classes=3, seed=args.seed + 1, epochs=args.epochs, lr=args.lr, l2=args.l2)
    p_b_train, pred_b_train = predict_softmax(x_b_train, w_b)
    p_b_val, pred_b_val = predict_softmax(x_b_val, w_b)
    task_b_metrics = {
        "train": multiclass_metrics(y_b_train, pred_b_train, [0, 1, 2]),
        "validation": multiclass_metrics(y_b_val, pred_b_val, [0, 1, 2]),
        "holdout": "not run",
    }
    np.savez_compressed(models_dir / "taskB_hashing_logreg.npz", weights=w_b, n_features=args.n_features)
    (metrics_dir / "taskB_validation_metrics.json").write_text(json.dumps(task_b_metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    write_errors(errors_dir / "taskB_validation_errors.csv", val_b, y_b_val, pred_b_val, p_b_val)

    train_d = rows_from_csv(root / "taskD_multilabel_train_derived.csv")
    x_d = vectorize([r["full_text"] for r in train_d], args.n_features)
    y_d = np.array([[int(r[tag]) for tag in RISK_TAGS] for r in train_d], dtype=int)
    w_d = train_multilabel(x_d, y_d, seed=args.seed + 2, epochs=args.epochs, lr=args.lr, l2=args.l2)
    p_d, pred_d = predict_multilabel(x_d, w_d)
    task_d_metrics = {
        "scope": "train only; risk tags are rule-derived from human notes, not manually reviewed per-tag truth",
        "train": multilabel_metrics(y_d, pred_d),
        "thresholds": {tag: 0.5 for tag in RISK_TAGS},
    }
    np.savez_compressed(models_dir / "taskD_hashing_logreg.npz", weights=w_d, n_features=args.n_features, tags=np.array(RISK_TAGS))
    (metrics_dir / "taskD_train_metrics.json").write_text(json.dumps(task_d_metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "artifact_dir": str(artifact),
        "models": {
            "taskA": str(models_dir / "taskA_hashing_logreg.npz"),
            "taskB": str(models_dir / "taskB_hashing_logreg.npz"),
            "taskD": str(models_dir / "taskD_hashing_logreg.npz"),
        },
        "metrics": {
            "taskA": task_a_metrics,
            "taskB": task_b_metrics,
            "taskD": task_d_metrics,
        },
        "limitations": [
            "This is a dependency-light baseline, not BGE or MacBERT.",
            "Task A has no real human-confirmed non-ad validation/test in the v2 package.",
            "Task D train labels are rule-derived, not manually reviewed per-tag truth.",
            "HOLDOUT was not used.",
        ],
    }
    (artifact / "training_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
