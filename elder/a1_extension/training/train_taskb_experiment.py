from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path

DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup


def read_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class RiskDataset(Dataset):
    def __init__(self, rows: list[dict], tokenizer, max_length: int):
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length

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
        item["labels"] = torch.tensor(int(row["risk_level"]), dtype=torch.long)
        return item


def class_counts(rows: list[dict]) -> dict[str, int]:
    counts = {"0": 0, "1": 0, "2": 0}
    for row in rows:
        counts[str(int(row["risk_level"]))] += 1
    return counts


def class_weights_from_counts(counts: dict[str, int]) -> list[float]:
    total = sum(counts.values())
    labels = len(counts)
    return [total / (labels * max(1, counts[str(i)])) for i in range(labels)]


def freeze_for_partial_finetune(model, unfreeze_last_layers: int) -> list[str]:
    for param in model.base_model.parameters():
        param.requires_grad = False
    unfrozen = []
    base = model.base_model
    layers = getattr(getattr(base, "encoder", None), "layer", None)
    if layers is not None and unfreeze_last_layers > 0:
        for layer in layers[-unfreeze_last_layers:]:
            for param in layer.parameters():
                param.requires_grad = True
        unfrozen.append(f"encoder.layer[-{unfreeze_last_layers}:]")
    pooler = getattr(base, "pooler", None)
    if pooler is not None:
        for param in pooler.parameters():
            param.requires_grad = True
        unfrozen.append("pooler")
    for param in model.classifier.parameters():
        param.requires_grad = True
    unfrozen.append("classifier")
    return unfrozen


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def metrics(y_true: list[int], y_pred: list[int]) -> dict:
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
    accuracy = sum(1 for y, p in zip(y_true, y_pred) if y == p) / len(y_true)
    return {
        "accuracy": round(accuracy, 4),
        "macro_precision": round(sum(v["precision"] for v in per.values()) / 3, 4),
        "macro_recall": round(sum(v["recall"] for v in per.values()) / 3, 4),
        "macro_f1": round(sum(v["f1"] for v in per.values()) / 3, 4),
        "low_recall": per["0"]["recall"],
        "medium_recall": per["1"]["recall"],
        "high_risk_recall": per["2"]["recall"],
        "per_label": per,
        "confusion_matrix": matrix,
    }


@torch.no_grad()
def evaluate(model, loader, device) -> tuple[dict, list[int], list[int]]:
    model.eval()
    y_true, y_pred = [], []
    for batch in loader:
        labels = batch.pop("labels")
        batch = {k: v.to(device) for k, v in batch.items()}
        logits = model(**batch).logits.cpu()
        y_true.extend(labels.tolist())
        y_pred.extend(logits.argmax(dim=-1).tolist())
    return metrics(y_true, y_pred), y_true, y_pred


def copy_support_models(source_models: Path, out_models: Path) -> None:
    for name in ("macbert_ad", "macbert_multilabel"):
        src = source_models / name
        dst = out_models / name
        if src.exists() and not dst.exists():
            shutil.copytree(src, dst)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--base-models-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--model-name", default="hfl/chinese-macbert-base")
    parser.add_argument("--seed", type=int, default=20260911)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--warmup-ratio", type=float, default=0.1)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--gradient-accumulation", type=int, default=1)
    parser.add_argument("--unfreeze-last-layers", type=int, default=1)
    parser.add_argument("--class-weighted", action="store_true")
    args = parser.parse_args()

    set_seed(args.seed)
    data_dir = Path(args.data_dir)
    out = Path(args.output_dir)
    out_models = out / "models"
    out_models.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(args.model_name)
    train_rows = read_rows(data_dir / "taskB_risk_train_strong.csv")
    val_rows = read_rows(data_dir / "taskB_risk_validation_strong.csv")
    counts = class_counts(train_rows)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = AutoModelForSequenceClassification.from_pretrained(args.model_name, num_labels=3).to(device)
    unfrozen = freeze_for_partial_finetune(model, args.unfreeze_last_layers)
    train_loader = DataLoader(RiskDataset(train_rows, tokenizer, args.max_length), batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(RiskDataset(val_rows, tokenizer, args.max_length), batch_size=args.batch_size)

    optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=args.lr, weight_decay=args.weight_decay)
    total_steps = math.ceil(len(train_loader) / args.gradient_accumulation) * args.epochs
    warmup_steps = int(total_steps * args.warmup_ratio)
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=warmup_steps, num_training_steps=max(1, total_steps))
    loss_fn = None
    weights = None
    if args.class_weighted:
        weights = class_weights_from_counts(counts)
        loss_fn = torch.nn.CrossEntropyLoss(weight=torch.tensor(weights, dtype=torch.float32, device=device))

    losses = []
    model.train()
    optimizer.zero_grad()
    for _epoch in range(args.epochs):
        total_loss = 0.0
        for step, batch in enumerate(train_loader, start=1):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            outputs = model(**batch)
            loss = loss_fn(outputs.logits, labels) if loss_fn else torch.nn.functional.cross_entropy(outputs.logits, labels)
            (loss / args.gradient_accumulation).backward()
            if step % args.gradient_accumulation == 0 or step == len(train_loader):
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad()
            total_loss += float(loss.detach().cpu())
        losses.append(total_loss / max(1, len(train_loader)))

    val_metrics, y_true, y_pred = evaluate(model, val_loader, device)
    risk_dir = out_models / "macbert_risk"
    model.save_pretrained(risk_dir)
    tokenizer.save_pretrained(risk_dir)
    (risk_dir / "label_map.json").write_text(json.dumps({"0": "low", "1": "medium", "2": "high"}, ensure_ascii=False, indent=2), encoding="utf-8")
    extra = {
        "experiment": "M1_partial_finetune",
        "validation_metrics": val_metrics,
        "losses": losses,
        "class_counts": counts,
        "class_weights": weights,
        "unfrozen": unfrozen,
        "holdout_used": False,
    }
    (risk_dir / "training_extra.json").write_text(json.dumps(extra, ensure_ascii=False, indent=2), encoding="utf-8")
    copy_support_models(Path(args.base_models_dir), out_models)

    report = {
        "experiment": "M1_partial_finetune",
        "created_at": int(time.time()),
        "holdout_used": False,
        "config": vars(args),
        "device": str(device),
        "optimizer": "AdamW",
        "scheduler": "linear_with_warmup",
        "early_stopping": "not_used_single_epoch_validation_ablation",
        "train_class_counts": counts,
        "validation_metrics": val_metrics,
        "y_true": y_true,
        "y_pred": y_pred,
    }
    (out / "experiment_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
