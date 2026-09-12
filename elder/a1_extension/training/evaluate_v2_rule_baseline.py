from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.risk.classifier import AdRiskClassifier


def read_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def risk_metrics(rows: list[dict], classifier: AdRiskClassifier) -> dict:
    matrix: dict[str, Counter] = defaultdict(Counter)
    errors = []
    for row in rows:
        gold = str(row["risk_level"])
        result = classifier.classify(row["full_text"])
        pred = "None" if result.abstain or result.is_ad != 1 else str(result.risk_level)
        matrix[gold][pred] += 1
        if pred != gold:
            errors.append({
                "sample_id": row.get("sample_id"),
                "gold": gold,
                "pred": pred,
                "ad_score": result.ad_score,
                "risk_tags": "|".join(result.risk_tags),
                "text": row.get("full_text", "")[:240],
            })
    per_label = {}
    labels = ["0", "1", "2"]
    for label in labels:
        tp = matrix[label][label]
        fp = sum(matrix[other][label] for other in labels if other != label)
        fn = sum(matrix[label][other] for other in set(labels + ["None"]) if other != label)
        per_label[label] = prf(tp, fp, fn)
    macro_f1 = round(sum(item["f1"] for item in per_label.values()) / len(labels), 4)
    return {
        "per_label": per_label,
        "macro_f1": macro_f1,
        "high_risk_recall": per_label["2"]["recall"],
        "confusion_matrix": {gold: dict(preds) for gold, preds in matrix.items()},
        "errors": errors,
    }


def hard_negative_smoke(rows: list[dict], classifier: AdRiskClassifier) -> dict:
    hard = [row for row in rows if str(row.get("hard_negative", "0")) == "1"]
    false_positive = []
    for row in hard:
        result = classifier.classify(row.get("full_text", ""))
        if result.is_ad == 1 and not result.abstain:
            false_positive.append({
                "sample_id": row.get("sample_id"),
                "ad_score": result.ad_score,
                "risk_tags": "|".join(result.risk_tags),
                "text": row.get("full_text", "")[:240],
            })
    return {
        "hard_negative_total": len(hard),
        "false_positive_count": len(false_positive),
        "false_positive_rate": round(len(false_positive) / len(hard), 4) if hard else 0.0,
        "false_positives": false_positive,
        "note": "These are generated train-only negatives; use as an engineering smoke check, not formal real-world validation.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate rules baseline on v2 validation data only.")
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--errors-csv")
    args = parser.parse_args()

    root = Path(args.data_dir)
    classifier = AdRiskClassifier()
    validation_rows = read_rows(root / "taskB_risk_validation_strong.csv")
    task_a_rows = read_rows(root / "taskA_ad_detection_train.csv")
    risk = risk_metrics(validation_rows, classifier)
    hard = hard_negative_smoke(task_a_rows, classifier)
    report = {
        "model": "rules-baseline-v1",
        "data_dir": str(root),
        "evaluation_scope": "validation only; HOLDOUT not used",
        "risk_validation": {k: v for k, v in risk.items() if k != "errors"},
        "hard_negative_smoke": {k: v for k, v in hard.items() if k != "false_positives"},
    }
    Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output_json).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.errors_csv:
        Path(args.errors_csv).parent.mkdir(parents=True, exist_ok=True)
        with Path(args.errors_csv).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["sample_id", "gold", "pred", "ad_score", "risk_tags", "text"])
            writer.writeheader()
            writer.writerows(risk["errors"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
