from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.risk.macbert_classifier import MacBertRiskPipeline


def read_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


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
    return {
        "per_label": per,
        "macro_f1": round(sum(item["f1"] for item in per.values()) / 3, 4),
        "high_risk_recall": per["2"]["recall"],
        "confusion_matrix": matrix,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--models-dir", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--errors-csv", required=True)
    args = parser.parse_args()

    rows = read_rows(Path(args.data_dir) / "taskB_risk_validation_strong.csv")
    pipe = MacBertRiskPipeline(args.models_dir)
    y_true, y_pred, errors = [], [], []
    for row in rows:
        gold = int(row["risk_level"])
        result = pipe.classify(row["full_text"])
        pred = int(result["risk_level"]) if result["is_ad"] == 1 and result["risk_level"] is not None else 0
        y_true.append(gold)
        y_pred.append(pred)
        if gold != pred:
            errors.append({
                "sample_id": row.get("sample_id"),
                "gold": gold,
                "pred": pred,
                "ad_score": result.get("ad_score"),
                "fusion": result.get("fusion"),
                "text": row.get("full_text", "")[:500],
            })
    report = metrics(y_true, y_pred)
    report["scope"] = "taskB validation; HOLDOUT not used"
    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    with Path(args.errors_csv).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["sample_id", "gold", "pred", "ad_score", "fusion", "text"])
        writer.writeheader()
        writer.writerows(errors)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
