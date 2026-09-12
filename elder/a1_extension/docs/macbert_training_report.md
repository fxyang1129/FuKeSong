# A1 MacBERT Training Report

## Summary

This run upgraded the A1 advertisement risk module from a rule/hash baseline to a real `hfl/chinese-macbert-base` based pipeline. The current machine had CPU only, so the completed run used MacBERT encoder features with frozen encoder and trained task heads. This is a real MacBERT model package, but not a full-parameter fine-tune.

HOLDOUT was not used.

## Original OCR Files

No existing top-level OCR/ASR/Video source file was edited.

Unchanged existing files include:

- `ocr_service.py`
- `ocr_core.py`
- `ocr_layout.py`
- `asr_core.py`
- `video_core.py`
- `media_utils.py`
- existing `web/` files
- existing OCR/ASR model files

The A1 work is contained under `OCR/a1_extension/`.

## Added Or Updated Files

New or updated A1 files include:

- `a1_extension/backend/risk/macbert_classifier.py`
- `a1_extension/backend/risk/fusion.py`
- `a1_extension/backend/risk/adapter.py`
- `a1_extension/api/classify_macbert.py`
- `a1_extension/training/train_macbert.py`
- `a1_extension/training/evaluate_macbert_fusion.py`
- `a1_extension/tests/test_macbert_pipeline.py`
- `a1_extension/models/macbert_ad/`
- `a1_extension/models/macbert_risk/`
- `a1_extension/models/macbert_multilabel/`

Rule baseline files remain present and are used as a high-risk safety layer.

## Data

Source package:

- `A1_广告识别训练与Codex优化包_v2.zip`

Used files:

- Task A: `taskA_ad_detection_train.csv`
- Task B train: `taskB_risk_train_strong.csv`
- Task B validation: `taskB_risk_validation_strong.csv`
- Task D: `taskD_multilabel_train_derived.csv`

Not used for tuning:

- `taskB_risk_test_strong_HOLDOUT.csv`

Task A limitation:

- The current package has generated non-ad negatives for training, but no real human-confirmed non-ad validation/test set.

## Token Length

Measured on 675 training/validation rows:

- median: 146
- P90: 477
- P95: 623
- max: 4477

Data-driven bucket was 512. Because CPU full-sequence training was too slow, the completed CPU run used `max_length=256` and the inference module uses sliding-window chunking so long texts are not handled by one blunt truncation.

## Training Config

- Base model: `hfl/chinese-macbert-base`
- Device: CPU
- Seed: 20260911
- Epochs: 1
- Batch size: 16
- Learning rate: 5e-4
- Encoder: frozen
- Task A head: binary classification
- Task B head: 3-class classification
- Task D head: 6-logit sigmoid multi-label classifier

## Metrics

### R0 Rule Baseline

Validation only:

- Macro-F1: 0.3619
- High-risk recall: 0.6667

### H0 Hashing Baseline

Validation only:

- Macro-F1: 0.4382
- High-risk recall: 0.8333

### M1 MacBERT Task B

Validation only:

- Accuracy: 0.5385
- Macro precision: 0.5000
- Macro recall: 0.4000
- Macro-F1: 0.3333
- High-risk recall: 1.0000

The model heavily favors high risk after one CPU head-tuning epoch.

### F1 MacBERT + Rules

Validation only:

- Macro-F1: 0.2105
- High-risk recall: 1.0000

The fused model maximizes high-risk recall but over-flags low and medium risk in this small validation set.

### Task A MacBERT

Train-only development result:

- Precision: 0.9613
- Recall: 0.8187
- F1: 0.8843

This is not a formal real-world ad-detection score because Task A has no real human-confirmed non-ad validation/test.

### Task D MacBERT

Train-only with rule-derived labels:

- Macro-F1 at provisional 0.5 thresholds: 0.0000
- Micro-F1 at provisional 0.5 thresholds: 0.0000

The current Task D head is not production-ready. Thresholds require a real validation set or stronger training.

## OCR Integration

The original OCR service response shape remains unchanged. The A1 adapter reads existing OCR/ASR/Video responses:

- OCR sync: `response["data"]["text"]`
- ASR sync: `response["data"]["text"]`
- Video sync: `response["data"]["text"]`
- async jobs: `job["result"]["text"]` once complete

The MacBERT path is available through:

```bash
python a1_extension/api/classify_macbert.py --models-dir a1_extension/models --text "..."
```

and programmatically through:

```python
from a1_extension.backend.risk.adapter import classify_upstream_response_with_macbert
```

## Tests

Passed:

- A1 rule and adapter tests: 4/4
- A1 MacBERT integration tests: 2/2
- OCR layout tests: 10/10

The MacBERT tests cover:

- high-risk medical advertisement
- difficult negative warning context

## Limitations

- CPU run used frozen MacBERT encoder and trained heads only.
- Task B validation set has only 13 rows.
- Task A lacks real human-confirmed non-ad validation/test.
- Task D labels are rule-derived and current thresholds are provisional.
- HOLDOUT was intentionally not run.
- The fusion layer currently prioritizes high-risk recall and may over-flag low/medium advertisements.
