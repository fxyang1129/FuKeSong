from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import random
import sys
import time
from pathlib import Path


DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer


RISK_TAGS = [
    "绝对疗效承诺",
    "将保健食品描述为治病",
    "利用疾病后果制造恐慌",
    "诱导停止或替换现有药物或治疗",
    "假借医生、专家或患者背书",
    "限时付款、加群领疗程等高压交易动作",
]


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def token_length_stats(tokenizer, rows: list[dict]) -> dict:
    lengths = [len(tokenizer.encode(row["full_text"], add_special_tokens=True)) for row in rows]
    values = sorted(lengths)
    def pct(p: float) -> int:
        if not values:
            return 0
        idx = min(len(values) - 1, max(0, math.ceil(len(values) * p) - 1))
        return values[idx]
    return {
        "count": len(values),
        "median": pct(0.50),
        "p90": pct(0.90),
        "p95": pct(0.95),
        "max": max(values) if values else 0,
    }


def choose_max_length(stats: dict) -> int:
    # Conservative, data-driven bucket. Long texts are handled with sliding windows at inference.
    target = max(64, stats["p95"])
    for bucket in (128, 192, 256, 384, 512):
        if target <= bucket:
            return bucket
    return 512


class TextDataset(Dataset):
    def __init__(self, rows: list[dict], tokenizer, max_length: int, task: str):
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length
        self.task = task

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict:
        row = self.rows[idx]
        enc = self.tokenizer(
            row["full_text"],
            max_length=self.max_length,
            truncation=True,
            padding="max_length",
            return_tensors="pt",
        )
        item = {k: v.squeeze(0) for k, v in enc.items()}
        if self.task == "taskA":
            item["labels"] = torch.tensor(int(row["is_ad"]), dtype=torch.long)
        elif self.task == "taskB":
            item["labels"] = torch.tensor(int(row["risk_level"]), dtype=torch.long)
        elif self.task == "taskD":
            item["labels"] = torch.tensor([float(row[tag]) for tag in RISK_TAGS], dtype=torch.float32)
        return item


class MacBertMultiLabel(nn.Module):
    def __init__(self, model_name: str, num_labels: int, freeze_encoder: bool = False):
        super().__init__()
        self.encoder = AutoModel.from_pretrained(model_name)
        if freeze_encoder:
            for param in self.encoder.parameters():
                param.requires_grad = False
        hidden = self.encoder.config.hidden_size
        self.dropout = nn.Dropout(0.1)
        self.classifier = nn.Linear(hidden, num_labels)

    def forward(self, input_ids, attention_mask=None, token_type_ids=None, labels=None):
        outputs = self.encoder(input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids)
        pooled = outputs.pooler_output if hasattr(outputs, "pooler_output") and outputs.pooler_output is not None else outputs.last_hidden_state[:, 0]
        logits = self.classifier(self.dropout(pooled))
        loss = None
        if labels is not None:
            loss = nn.BCEWithLogitsLoss()(logits, labels)
        return {"loss": loss, "logits": logits}


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def binary_metrics(y_true: list[int], y_pred: list[int]) -> dict:
    tp = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 1)
    fp = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 1)
    fn = sum(1 for y, p in zip(y_true, y_pred) if y == 1 and p == 0)
    tn = sum(1 for y, p in zip(y_true, y_pred) if y == 0 and p == 0)
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, **prf(tp, fp, fn)}


def multiclass_metrics(y_true: list[int], y_pred: list[int]) -> dict:
    labels = [0, 1, 2]
    per = {}
    matrix = {str(label): {str(pred): 0 for pred in labels} for label in labels}
    for y, p in zip(y_true, y_pred):
        matrix[str(y)][str(p)] += 1
    for label in labels:
        tp = sum(1 for y, p in zip(y_true, y_pred) if y == label and p == label)
        fp = sum(1 for y, p in zip(y_true, y_pred) if y != label and p == label)
        fn = sum(1 for y, p in zip(y_true, y_pred) if y == label and p != label)
        per[str(label)] = prf(tp, fp, fn)
    accuracy = sum(1 for y, p in zip(y_true, y_pred) if y == p) / len(y_true) if y_true else 0.0
    return {
        "accuracy": round(accuracy, 4),
        "per_label": per,
        "macro_precision": round(sum(v["precision"] for v in per.values()) / 3, 4),
        "macro_recall": round(sum(v["recall"] for v in per.values()) / 3, 4),
        "macro_f1": round(sum(v["f1"] for v in per.values()) / 3, 4),
        "high_risk_recall": per["2"]["recall"],
        "confusion_matrix": matrix,
    }


def multilabel_metrics(y_true: list[list[int]], y_pred: list[list[int]]) -> dict:
    per = {}
    macro = []
    mtp = mfp = mfn = 0
    for idx, tag in enumerate(RISK_TAGS):
        tp = sum(1 for y, p in zip(y_true, y_pred) if y[idx] == 1 and p[idx] == 1)
        fp = sum(1 for y, p in zip(y_true, y_pred) if y[idx] == 0 and p[idx] == 1)
        fn = sum(1 for y, p in zip(y_true, y_pred) if y[idx] == 1 and p[idx] == 0)
        mtp += tp
        mfp += fp
        mfn += fn
        per[tag] = prf(tp, fp, fn)
        macro.append(per[tag]["f1"])
    return {"per_tag": per, "macro_f1": round(sum(macro) / len(macro), 4), "micro": prf(mtp, mfp, mfn)}


def train_loop(model, loader, optimizer, device) -> float:
    model.train()
    total = 0.0
    for batch in loader:
        batch = {k: v.to(device) for k, v in batch.items()}
        optimizer.zero_grad()
        out = model(**batch)
        loss = out.loss if hasattr(out, "loss") else out["loss"]
        loss.backward()
        optimizer.step()
        total += float(loss.detach().cpu())
    return total / max(1, len(loader))


@torch.no_grad()
def eval_sequence(model, loader, device, task: str) -> tuple[dict, list[int], list[int], list[list[float]]]:
    model.eval()
    y_true, y_pred, probs_out = [], [], []
    for batch in loader:
        labels = batch.pop("labels")
        batch = {k: v.to(device) for k, v in batch.items()}
        logits = model(**batch).logits
        probs = torch.softmax(logits, dim=-1).cpu()
        pred = probs.argmax(dim=-1)
        y_true.extend(labels.tolist())
        y_pred.extend(pred.tolist())
        probs_out.extend(probs.tolist())
    metrics = binary_metrics(y_true, y_pred) if task == "taskA" else multiclass_metrics(y_true, y_pred)
    return metrics, y_true, y_pred, probs_out


@torch.no_grad()
def eval_multilabel(model, loader, device, thresholds: list[float] | None = None) -> tuple[dict, list[list[int]], list[list[int]], list[list[float]]]:
    model.eval()
    thresholds = thresholds or [0.5] * len(RISK_TAGS)
    y_true, y_pred, probs_out = [], [], []
    for batch in loader:
        labels = batch.pop("labels")
        batch = {k: v.to(device) for k, v in batch.items()}
        logits = model(**batch)["logits"]
        probs = torch.sigmoid(logits).cpu()
        pred = (probs >= torch.tensor(thresholds)).int()
        y_true.extend(labels.int().tolist())
        y_pred.extend(pred.tolist())
        probs_out.extend(probs.tolist())
    return multilabel_metrics(y_true, y_pred), y_true, y_pred, probs_out


def save_errors(path: Path, rows: list[dict], y_true, y_pred, probs) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "gold", "pred", "confidence", "full_text"])
        writer.writeheader()
        for row, gold, pred, prob in zip(rows, y_true, y_pred, probs):
            if int(gold) == int(pred):
                continue
            conf = prob[int(pred)] if isinstance(prob, list) and len(prob) > int(pred) else ""
            writer.writerow({"sample_id": row.get("sample_id"), "gold": gold, "pred": pred, "confidence": conf, "full_text": row.get("full_text", "")[:500]})


def save_hf_sequence_model(model, tokenizer, out_dir: Path, label_map: dict, extra: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)
    (out_dir / "label_map.json").write_text(json.dumps(label_map, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "training_extra.json").write_text(json.dumps(extra, ensure_ascii=False, indent=2), encoding="utf-8")


def save_multilabel_model(model, tokenizer, out_dir: Path, thresholds: dict, extra: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    model.encoder.save_pretrained(out_dir / "encoder")
    tokenizer.save_pretrained(out_dir)
    torch.save(model.classifier.state_dict(), out_dir / "classifier.pt")
    (out_dir / "risk_tags.json").write_text(json.dumps(RISK_TAGS, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "thresholds.json").write_text(json.dumps(thresholds, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "training_extra.json").write_text(json.dumps(extra, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Train hfl/chinese-macbert-base A1 models.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model-name", default="hfl/chinese-macbert-base")
    parser.add_argument("--deps-path", help="Optional dependency target dir to add to sys.path.")
    parser.add_argument("--seed", type=int, default=20260911)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--train-task-d", action="store_true")
    parser.add_argument("--max-length", type=int, help="Optional explicit max length after token stats are recorded. Use with sliding-window inference.")
    parser.add_argument("--freeze-encoder", action="store_true", help="Freeze MacBERT encoder and train classifier heads only. Useful for CPU completion.")
    args = parser.parse_args()

    if args.deps_path and args.deps_path not in sys.path:
        sys.path.insert(0, args.deps_path)

    set_seed(args.seed)
    root = Path(args.data_dir)
    out = Path(args.output_dir)
    metrics_dir = out / "metrics"
    errors_dir = out / "errors"
    config_dir = out / "config"
    for d in (metrics_dir, errors_dir, config_dir, out / "models"):
        d.mkdir(parents=True, exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(args.model_name)

    task_a_rows = read_csv(root / "taskA_ad_detection_train.csv")
    task_b_train = read_csv(root / "taskB_risk_train_strong.csv")
    task_b_val = read_csv(root / "taskB_risk_validation_strong.csv")
    task_d_rows = read_csv(root / "taskD_multilabel_train_derived.csv")
    all_for_stats = task_a_rows + task_b_train + task_b_val + task_d_rows
    stats = token_length_stats(tokenizer, all_for_stats)
    data_driven_max_length = choose_max_length(stats)
    max_length = args.max_length or data_driven_max_length

    config = {
        "model_name": args.model_name,
        "seed": args.seed,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "lr": args.lr,
        "device": str(device),
        "python": sys.version,
        "platform": platform.platform(),
        "token_length_stats": stats,
        "data_driven_max_length": data_driven_max_length,
        "max_length": max_length,
        "max_length_note": "Explicit max length is allowed only with sliding-window inference; token stats remain recorded.",
        "freeze_encoder": args.freeze_encoder,
        "created_at": int(time.time()),
        "data_sha256": {p.name: sha256(p) for p in root.glob("*.csv")},
        "holdout_used": False,
    }
    (config_dir / "macbert_training_config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")

    # Task A: train-only development model.
    task_a_loader = DataLoader(TextDataset(task_a_rows, tokenizer, max_length, "taskA"), batch_size=args.batch_size, shuffle=True)
    model_a = AutoModelForSequenceClassification.from_pretrained(args.model_name, num_labels=2).to(device)
    if args.freeze_encoder:
        for param in model_a.base_model.parameters():
            param.requires_grad = False
    opt_a = torch.optim.AdamW(model_a.parameters(), lr=args.lr)
    a_losses = [train_loop(model_a, task_a_loader, opt_a, device) for _ in range(args.epochs)]
    a_metrics, _, _, _ = eval_sequence(model_a, DataLoader(TextDataset(task_a_rows, tokenizer, max_length, "taskA"), batch_size=args.batch_size), device, "taskA")
    save_hf_sequence_model(model_a, tokenizer, out / "models" / "macbert_ad", {"0": "non_ad", "1": "ad"}, {"metrics": a_metrics, "losses": a_losses, "threshold_status": "provisional"})

    # Task B: train on strong train, validate on strong validation.
    b_train_loader = DataLoader(TextDataset(task_b_train, tokenizer, max_length, "taskB"), batch_size=args.batch_size, shuffle=True)
    b_val_loader = DataLoader(TextDataset(task_b_val, tokenizer, max_length, "taskB"), batch_size=args.batch_size)
    model_b = AutoModelForSequenceClassification.from_pretrained(args.model_name, num_labels=3).to(device)
    if args.freeze_encoder:
        for param in model_b.base_model.parameters():
            param.requires_grad = False
    opt_b = torch.optim.AdamW(model_b.parameters(), lr=args.lr)
    b_losses = [train_loop(model_b, b_train_loader, opt_b, device) for _ in range(args.epochs)]
    b_train_metrics, _, _, _ = eval_sequence(model_b, DataLoader(TextDataset(task_b_train, tokenizer, max_length, "taskB"), batch_size=args.batch_size), device, "taskB")
    b_val_metrics, b_gold, b_pred, b_probs = eval_sequence(model_b, b_val_loader, device, "taskB")
    save_errors(errors_dir / "macbert_taskB_validation_errors.csv", task_b_val, b_gold, b_pred, b_probs)
    save_hf_sequence_model(model_b, tokenizer, out / "models" / "macbert_risk", {"0": "low", "1": "medium", "2": "high"}, {"train_metrics": b_train_metrics, "validation_metrics": b_val_metrics, "losses": b_losses})

    metrics = {
        "taskA": {"scope": "train only; no real non-ad validation/test", "train": a_metrics, "losses": a_losses},
        "taskB": {"train": b_train_metrics, "validation": b_val_metrics, "losses": b_losses, "holdout": "not run"},
    }

    if args.train_task_d:
        d_loader = DataLoader(TextDataset(task_d_rows, tokenizer, max_length, "taskD"), batch_size=args.batch_size, shuffle=True)
        model_d = MacBertMultiLabel(args.model_name, len(RISK_TAGS), freeze_encoder=args.freeze_encoder).to(device)
        opt_d = torch.optim.AdamW(model_d.parameters(), lr=args.lr)
        d_losses = [train_loop(model_d, d_loader, opt_d, device) for _ in range(args.epochs)]
        d_metrics, _, _, _ = eval_multilabel(model_d, DataLoader(TextDataset(task_d_rows, tokenizer, max_length, "taskD"), batch_size=args.batch_size), device)
        thresholds = {tag: 0.5 for tag in RISK_TAGS}
        save_multilabel_model(model_d, tokenizer, out / "models" / "macbert_multilabel", thresholds, {"train_metrics": d_metrics, "losses": d_losses, "threshold_note": "No separate validation for Task D in v2 package; 0.5 is provisional."})
        metrics["taskD"] = {"scope": "train only; labels are rule-derived", "train": d_metrics, "losses": d_losses, "thresholds": thresholds}
    else:
        metrics["taskD"] = {"status": "skipped_by_flag"}

    (metrics_dir / "macbert_metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    manifest = {"config": config, "metrics": metrics, "models_dir": str(out / "models"), "macbert_training_blocked": False}
    (out / "macbert_training_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        msg = {"macbert_training_blocked": True, "reason": repr(exc)}
        print(json.dumps(msg, ensure_ascii=False, indent=2))
        raise
