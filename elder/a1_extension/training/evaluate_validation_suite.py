from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Any

DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.risk.classifier import AdRiskClassifier
from backend.risk.hashing_model import HashingA1Model
from backend.risk.macbert_classifier import MacBertRiskPipeline


def read_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def metrics(y_true: list[int], y_pred: list[int]) -> dict[str, Any]:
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
    acc = sum(1 for y, p in zip(y_true, y_pred) if y == p) / len(y_true)
    return {
        "accuracy": round(acc, 4),
        "macro_precision": round(sum(v["precision"] for v in per.values()) / 3, 4),
        "macro_recall": round(sum(v["recall"] for v in per.values()) / 3, 4),
        "macro_f1": round(sum(v["f1"] for v in per.values()) / 3, 4),
        "low_risk_recall": per["0"]["recall"],
        "medium_risk_recall": per["1"]["recall"],
        "high_risk_recall": per["2"]["recall"],
        "per_label": per,
        "confusion_matrix": matrix,
    }


def write_errors(path: Path, rows: list[dict], y_true: list[int], y_pred: list[int], details: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "gold", "pred", "detail", "full_text"])
        writer.writeheader()
        for row, gold, pred, detail in zip(rows, y_true, y_pred, details):
            if gold == pred:
                continue
            writer.writerow({
                "sample_id": row.get("sample_id"),
                "gold": gold,
                "pred": pred,
                "detail": json.dumps(detail, ensure_ascii=False),
                "full_text": row.get("full_text", "")[:700],
            })


def evaluate_pipe(name: str, rows: list[dict], pipe, out_dir: Path) -> dict[str, Any]:
    y_true, y_pred, details = [], [], []
    for row in rows:
        result = pipe(row["full_text"])
        pred = int(result["risk_level"]) if result.get("is_ad") == 1 and result.get("risk_level") is not None else 0
        y_true.append(int(row["risk_level"]))
        y_pred.append(pred)
        details.append({
            "ad_score": result.get("ad_score"),
            "risk_tags": result.get("risk_tags"),
            "fusion": result.get("fusion") or result.get("classifier_version") or result.get("model_version"),
            "abstain": result.get("abstain"),
        })
    result = metrics(y_true, y_pred)
    errors_path = out_dir / f"{name}_validation_errors.csv"
    write_errors(errors_path, rows, y_true, y_pred, details)
    result["errors_csv"] = str(errors_path)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--hashing-models-dir")
    parser.add_argument("--m0-models-dir", required=True)
    parser.add_argument("--m1-models-dir")
    args = parser.parse_args()

    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = read_rows(Path(args.data_dir) / "taskB_risk_validation_strong.csv")
    report: dict[str, Any] = {
        "scope": "taskB validation only; HOLDOUT not read",
        "holdout_used": False,
        "validation_rows": len(rows),
        "models": {},
    }

    rules = AdRiskClassifier()
    report["models"]["R0_rules"] = evaluate_pipe("R0_rules", rows, lambda text: rules.classify(text).to_dict(), out)

    if args.hashing_models_dir and Path(args.hashing_models_dir).exists():
        hashing = HashingA1Model(args.hashing_models_dir)
        report["models"]["H0_hashing"] = evaluate_pipe("H0_hashing", rows, hashing.classify, out)

    m0 = MacBertRiskPipeline(args.m0_models_dir)
    report["models"]["F0_current_or_restricted_fusion_M0"] = evaluate_pipe("F0_M0_fusion", rows, m0.classify, out)

    if args.m1_models_dir and Path(args.m1_models_dir).exists():
        m1 = MacBertRiskPipeline(args.m1_models_dir)
        report["models"]["F1_restricted_fusion_M1"] = evaluate_pipe("F1_M1_restricted", rows, m1.classify, out)

    report["models"]["M2_full_finetune"] = {
        "status": "NOT RUN — compute limitation",
        "holdout_used": False,
    }

    (out / "validation_suite_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
