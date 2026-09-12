# Validation Guide

Use three layers of validation.

1. Schema validation

Every call must return:

- `content_type`
- `is_ad`
- `ad_score`
- `risk_level`
- `final_label`
- `risk_tags`
- `evidence_spans`
- `abstain`
- `needs_review`

Non-advertisement content must not receive risk level `0`; its `risk_level`
must be `null`.

2. Dataset validation

Use only manually reviewed samples for formal risk-level validation. The current
held-out test file is:

`outputs/ad_dataset_split/test.csv`

Weak DOCX labels and generated negative samples can be used for training or
smoke checks, but should not be reported as formal validation/test accuracy.

3. Integration validation

Send four text sources into the same `full_text` classifier path:

- chat-box text
- image OCR `data.text`
- ASR `data.text`
- video recognition `data.text`

The original OCR service response shape should remain unchanged. The adapter
should read text from it and create the A1 classification object separately.
