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


RISK_LABEL_MAP = {"low": 0, "medium": 1, "high": 2, "0": 0, "1": 1, "2": 2}


def read_csv_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_negative_xlsx(path: Path) -> list[dict]:
    try:
        import pandas as pd
    except Exception as exc:  # pragma: no cover
        raise SystemExit(f"pandas is required to read xlsx negative samples: {exc}")
    df = pd.read_excel(path, sheet_name="non_ad_samples")
    return df.to_dict("records")


def prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def evaluate_ad_detection(classifier: AdRiskClassifier, positives: list[dict], negatives: list[dict]) -> dict:
    counts = Counter()
    for row in positives:
        pred = classifier.classify(row.get("full_text", ""))
        counts[(1, 1 if pred.is_ad == 1 else 0)] += 1
    for row in negatives:
        pred = classifier.classify(str(row.get("full_text", "")))
        counts[(0, 1 if pred.is_ad == 1 else 0)] += 1
    tp = counts[(1, 1)]
    fn = counts[(1, 0)]
    fp = counts[(0, 1)]
    tn = counts[(0, 0)]
    metrics = prf(tp, fp, fn)
    metrics.update({
        "confusion_matrix": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "non_ad_false_positive_rate": round(fp / (fp + tn), 4) if fp + tn else 0.0,
    })
    return metrics


def evaluate_risk_level(classifier: AdRiskClassifier, rows: list[dict]) -> dict:
    matrix: dict[str, Counter] = defaultdict(Counter)
    labels = [0, 1, 2]
    for row in rows:
        gold = RISK_LABEL_MAP.get(str(row.get("risk_level", "")).strip())
        if gold is None:
            continue
        pred = classifier.classify(row.get("full_text", ""))
        pred_level = pred.risk_level if pred.is_ad == 1 and pred.abstain == 0 else None
        matrix[str(gold)][str(pred_level)] += 1

    per_label = {}
    f1s = []
    for label in labels:
        tp = matrix[str(label)][str(label)]
        fp = sum(matrix[str(other)][str(label)] for other in labels if other != label)
        fn = sum(matrix[str(label)][str(other)] for other in labels if other != label) + matrix[str(label)]["None"]
        item = prf(tp, fp, fn)
        per_label[str(label)] = item
        f1s.append(item["f1"])
    return {
        "per_label": per_label,
        "macro_f1": round(sum(f1s) / len(f1s), 4) if f1s else 0.0,
        "high_risk_recall": per_label["2"]["recall"],
        "confusion_matrix": {gold: dict(preds) for gold, preds in matrix.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate A1 rule baseline.")
    parser.add_argument("--labeled-csv", required=True, help="Manual labeled CSV, e.g. test.csv")
    parser.add_argument("--negative-xlsx", help="Synthetic train-only negative samples, for engineering smoke checks only")
    parser.add_argument("--output-json", help="Optional output report path")
    args = parser.parse_args()

    classifier = AdRiskClassifier()
    positive_rows = read_csv_rows(Path(args.labeled_csv))
    negative_rows = load_negative_xlsx(Path(args.negative_xlsx)) if args.negative_xlsx else []
    report = {
        "inputs": {
            "labeled_csv": args.labeled_csv,
            "negative_xlsx": args.negative_xlsx,
            "negative_note": "Synthetic negatives are train-only; do not report them as formal real-world test performance.",
        },
        "ad_detection": evaluate_ad_detection(classifier, positive_rows, negative_rows) if negative_rows else None,
        "risk_level": evaluate_risk_level(classifier, positive_rows),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.output_json:
        Path(args.output_json).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
