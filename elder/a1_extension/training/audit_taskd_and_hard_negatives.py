from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path

DEP_PATH = os.getenv("A1_PYTHON_DEPS")
if DEP_PATH and DEP_PATH not in sys.path:
    sys.path.insert(0, DEP_PATH)

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.risk.macbert_classifier import MacBertRiskPipeline, RISK_TAGS


CONTEXT_PATTERNS = {
    "辟谣": r"辟谣|假的|不实|误区",
    "新闻报道": r"报道|新闻|媒体|记者",
    "监管通知": r"监管|通报|处罚|市场监管|药监",
    "社区提醒": r"社区提醒|提醒老人|家人提醒|平台提示",
    "医生科普": r"医生科普|科普|医生提醒|专家解读",
    "用户提问": r"可信吗|靠谱吗|是不是广告|是否属于广告|能不能买",
    "投诉": r"投诉|举报|维权|退货|被骗",
    "引用广告原文": r"宣传[“\"']|声称[“\"']|有人说|网上有人宣传",
    "购买清单": r"清单|购物清单|买菜|采购|日用品",
    "课程讨论": r"课程讨论|学习笔记|课堂|课程内容",
}


def read_rows(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_context_hard_negatives(data_dir: Path, output_dir: Path) -> dict:
    rows = read_rows(data_dir / "human_review_queue.csv")
    selected = []
    for row in rows:
        text = row.get("full_text", "")
        matched = [name for name, pattern in CONTEXT_PATTERNS.items() if re.search(pattern, text)]
        if not matched:
            continue
        selected.append({
            "sample_id": row.get("sample_id"),
            "full_text": text,
            "context_types": "|".join(matched),
            "provisional_is_ad": "",
            "human_is_ad": "",
            "human_risk_level": "",
            "review_note": "人工确认后才可进入正式 validation/training",
            "source": row.get("source"),
        })
    path = output_dir / "context_hard_negatives_candidates.csv"
    write_rows(path, selected, ["sample_id", "full_text", "context_types", "provisional_is_ad", "human_is_ad", "human_risk_level", "review_note", "source"])
    task_a_path = output_dir / "taskA_validation_human_template.csv"
    write_rows(task_a_path, selected[:80], ["sample_id", "full_text", "context_types", "provisional_is_ad", "human_is_ad", "human_risk_level", "review_note", "source"])
    return {
        "context_hard_negatives_candidates": str(path),
        "taskA_validation_human_template": str(task_a_path),
        "candidate_count": len(selected),
        "note": "These are candidates, not automatically human-confirmed labels.",
    }


def prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f1, 4)}


def audit_taskd(data_dir: Path, models_dir: Path) -> dict:
    rows = read_rows(data_dir / "taskD_multilabel_train_derived.csv")
    pipe = MacBertRiskPipeline(models_dir)
    gold = [[int(row[tag]) for tag in RISK_TAGS] for row in rows]
    probs = []
    for row in rows:
        chunks = pipe._chunks(row["full_text"])
        tag_probs = []
        if pipe.multi_model is not None:
            import torch
            with torch.no_grad():
                for chunk in chunks:
                    tag_probs.append(torch.sigmoid(pipe.multi_model(**chunk))[0].detach().cpu())
        if tag_probs:
            probs.append(torch.stack(tag_probs).max(dim=0).values.tolist())
        else:
            probs.append([0.0] * len(RISK_TAGS))

    report = {"status": "Task D experimental", "holdout_used": False, "labels": {}}
    for idx, tag in enumerate(RISK_TAGS):
        positives = sum(item[idx] for item in gold)
        negatives = len(gold) - positives
        pred = [1 if item[idx] >= 0.5 else 0 for item in probs]
        truth = [item[idx] for item in gold]
        tp = sum(1 for y, p in zip(truth, pred) if y == 1 and p == 1)
        fp = sum(1 for y, p in zip(truth, pred) if y == 0 and p == 1)
        fn = sum(1 for y, p in zip(truth, pred) if y == 1 and p == 0)
        values = [item[idx] for item in probs]
        report["labels"][tag] = {
            "positive_count": positives,
            "negative_count": negatives,
            "probability_mean": round(sum(values) / len(values), 4) if values else 0.0,
            "probability_max": round(max(values), 4) if values else 0.0,
            "threshold_0_5": prf(tp, fp, fn),
            "threshold_status": "requires per-label validation tuning; 0.5 is not production",
        }
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", required=True)
    parser.add_argument("--models-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "hard_negative_development": build_context_hard_negatives(Path(args.data_dir), output_dir),
        "taskD": audit_taskd(Path(args.data_dir), Path(args.models_dir)),
    }
    (output_dir / "taskd_and_hard_negative_audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
