from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

try:
    import pandas as pd
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"pandas is required for dataset checks: {exc}")


TASK_FILES = {
    "taskA_train": "taskA_ad_detection_train.csv",
    "taskB_train": "taskB_risk_train_strong.csv",
    "taskB_validation": "taskB_risk_validation_strong.csv",
    "taskB_holdout": "taskB_risk_test_strong_HOLDOUT.csv",
    "taskB_weak": "taskB_risk_weak_optional.csv",
    "taskD_train": "taskD_multilabel_train_derived.csv",
    "taskD_weak": "taskD_multilabel_weak_optional.csv",
    "review_queue": "human_review_queue.csv",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_text(text: object) -> str:
    text = "" if text is None else str(text)
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[^\w\u4e00-\u9fff]", "", text)
    return text.lower()


def inspect_file(path: Path) -> dict:
    df = pd.read_csv(path)
    info: dict = {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "sha256": sha256(path),
    }
    for col in ("is_ad", "risk_level", "label_source", "use_split", "hard_negative", "needs_review"):
        if col in df.columns:
            info[f"{col}_counts"] = {str(k): int(v) for k, v in df[col].value_counts(dropna=False).to_dict().items()}
    return info


def group_split_conflicts(root: Path) -> list[dict]:
    split_files = {
        "train": root / "taskB_risk_train_strong.csv",
        "validation": root / "taskB_risk_validation_strong.csv",
        "holdout": root / "taskB_risk_test_strong_HOLDOUT.csv",
    }
    groups: dict[str, set[str]] = defaultdict(set)
    samples: dict[str, list[str]] = defaultdict(list)
    for split, path in split_files.items():
        df = pd.read_csv(path)
        for row in df.to_dict("records"):
            key = str(row.get("group_key", "")).strip()
            if not key:
                continue
            groups[key].add(split)
            samples[key].append(str(row.get("sample_id", "")))
    conflicts = []
    for key, splits in groups.items():
        if len(splits) > 1:
            conflicts.append({"group_key": key, "splits": sorted(splits), "sample_ids": samples[key]})
    return conflicts


def duplicate_text_conflicts(root: Path) -> list[dict]:
    split_files = {
        "train": root / "taskB_risk_train_strong.csv",
        "validation": root / "taskB_risk_validation_strong.csv",
        "holdout": root / "taskB_risk_test_strong_HOLDOUT.csv",
    }
    seen: dict[str, list[dict]] = defaultdict(list)
    for split, path in split_files.items():
        df = pd.read_csv(path)
        for row in df.to_dict("records"):
            key = norm_text(row.get("full_text", ""))
            if key:
                seen[key].append({"split": split, "sample_id": str(row.get("sample_id", ""))})
    return [
        {"norm_text_prefix": key[:80], "occurrences": value}
        for key, value in seen.items()
        if len({item["split"] for item in value}) > 1
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check A1 v2 dataset package without training on holdout.")
    parser.add_argument("--data-dir", required=True, help="Directory containing v2 CSV files.")
    parser.add_argument("--output-json", help="Optional report path.")
    args = parser.parse_args()

    root = Path(args.data_dir)
    report = {
        "data_dir": str(root),
        "files": {},
        "leakage": {
            "group_key_cross_split_conflicts": group_split_conflicts(root),
            "duplicate_text_cross_split_conflicts": duplicate_text_conflicts(root),
        },
        "holdout_policy": "Do not use taskB_risk_test_strong_HOLDOUT.csv for tuning or error-driven iteration.",
    }
    missing = []
    for name, filename in TASK_FILES.items():
        path = root / filename
        if not path.exists():
            missing.append(filename)
            continue
        report["files"][name] = inspect_file(path)
    report["missing_files"] = missing
    report["ok"] = not missing and not report["leakage"]["group_key_cross_split_conflicts"] and not report["leakage"]["duplicate_text_cross_split_conflicts"]

    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.output_json:
        Path(args.output_json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output_json).write_text(text, encoding="utf-8")
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
