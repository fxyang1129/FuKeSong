# A1 v2 Iteration Report

本轮遵守实验规范：`taskB_risk_test_strong_HOLDOUT.csv` 不再用于参数调整、规则修改、阈值选择、模型选择或训练。上一轮 HOLDOUT 结果已归档为 `outputs/final_audit/holdout_eval_round1.json`。

## 1. 本轮代码更新

- 重写 `backend/risk/fusion.py`：
  - evidence rules 只提供证据、risk tag 和解释。
  - 普通关键词不再直接升级到 high risk。
  - high-confidence safety fallback 必须满足完整营销语义组合，例如疗效承诺 + 目标疾病 + 明确购买/行动诱导，或停止现有治疗 + 替代产品推荐。
  - 引用、提醒、举报、辟谣语境会阻止安全回退。
- 新增 safety fallback 测试：
  - true positive: 明确营销 + 根治/停药 + 购买行动。
  - hard negative: 社区提醒/引用广告语，不升级。
- 新增实验脚本：
  - `training/train_taskb_experiment.py`
  - `training/evaluate_validation_suite.py`
  - `training/audit_taskd_and_hard_negatives.py`

## 2. M0 / M1 / M2 实验

### M0

Frozen encoder + classification head，即上一轮基线，保留。

上一轮旧融合在 validation 上：

- Macro-F1: 0.2105
- High-risk Recall: 1.0
- 问题：所有 validation 样本几乎都被推成 high risk。

### M1

Partial fine-tuning，解冻 MacBERT 最后 1 层 Transformer + pooler + classifier。

共同配置：

- model: `hfl/chinese-macbert-base`
- seed: `20260911`
- epochs: `1`
- batch size: `8`
- max_length: `256`
- optimizer: `AdamW`
- scheduler: `linear_with_warmup`
- weight decay: `0.01`
- warmup ratio: `0.1`
- gradient accumulation: `1`
- device: `cpu`
- HOLDOUT used: `false`

M1 ordinary CrossEntropyLoss:

- Accuracy: 0.4615
- Macro Precision: 0.3148
- Macro Recall: 0.3556
- Macro-F1: 0.3259
- Low Recall: 0.0
- Medium Recall: 0.4
- High-risk Recall: 0.6667

M1 class-weighted CrossEntropyLoss:

- Accuracy: 0.2308
- Macro Precision: 0.1500
- Macro Recall: 0.1889
- Macro-F1: 0.1632
- Low Recall: 0.0
- Medium Recall: 0.4
- High-risk Recall: 0.1667

结论：class-weighted CE 在当前 validation 上退步，因此不采用。当前同步到模块的是 M1 ordinary CE。

### M2

`NOT RUN — compute limitation`

CPU 环境下 full fine-tuning 不适合作为本轮可完成实验。未伪造结果。

## 3. Validation Suite 对比

数据：`taskB_risk_validation_strong.csv`，共 13 条。HOLDOUT 未读取。

| Model | Accuracy | Macro Precision | Macro Recall | Macro-F1 | Low Recall | Medium Recall | High Recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| R0 Rules | 0.5385 | 0.5952 | 0.6222 | 0.5100 | 1.0000 | 0.2000 | 0.6667 |
| H0 Hashing | 0.6923 | 0.4500 | 0.5333 | 0.4857 | 0.0000 | 0.6000 | 1.0000 |
| M0 + restricted fusion | 0.4615 | 0.4444 | 0.4556 | 0.4190 | 0.5000 | 0.2000 | 0.6667 |
| M1 + restricted fusion | 0.4615 | 0.4444 | 0.4556 | 0.4190 | 0.5000 | 0.2000 | 0.6667 |
| M2 full fine-tune | NOT RUN | | | | | | |

结论：

- 新 restricted fusion 相比旧融合 Macro-F1 从 0.2105 提升到 0.4190，明显缓解了“全判 high risk”。
- 但在当前小 validation 上，R0 Rules 仍然是 Macro-F1 最好的方案。
- H0 Hashing 的 accuracy 和 high-risk recall 高，但 low-risk recall 为 0，不适合作为平衡分类主模型。
- M1 训练改善了裸 TaskB head，但融合后与 M0 持平，说明当前瓶颈主要还在数据规模和融合/语境建模。

## 4. Task D 审计

Task D 保持 `experimental`，暂不作为正式输出依据。

诊断结果显示 0.5 统一阈值下各标签 F1 仍为 0，原因是多数标签 predicted probability max 低于 0.5 或只有极少超过 0.5。当前强标注不足以建立可靠 Task D validation。

输出文件：

- `outputs/v2_iteration/data_audit/taskd_and_hard_negative_audit.json`

## 5. Task A / hard negatives

已从 `human_review_queue.csv` 生成候选复核文件，但这些不是自动人工确认标签：

- `outputs/v2_iteration/data_audit/context_hard_negatives_candidates.csv`
- `outputs/v2_iteration/data_audit/taskA_validation_human_template.csv`

Task A threshold 继续标记为 `provisional`，不能声称生产级广告识别准确率。

## 6. 长文本与 OCR 端到端

- 长文本推理已使用 sliding/chunk inference。
- 当前 `work/ocr/OCR` 中未发现 `.png/.jpg/.jpeg/.bmp/.webp` 图片样本。
- `END-TO-END TEST BLOCKED: missing representative images`

未伪造 OCR image -> OCR text -> MacBERT 的三类图片测试。

## 7. 测试结果

- A1 working module tests: 8/8 passed
- A1 integrated package tests: 8/8 passed
- OCR layout tests: 10/10 passed

## 8. 本轮输出

- Validation report: `outputs/v2_iteration/validation_suite_m1_ce/validation_suite_report.json`
- M1 ordinary CE: `outputs/v2_iteration/M1_partial_1layer_ce/experiment_report.json`
- M1 weighted CE: `outputs/v2_iteration/M1_partial_1layer_weighted_ce/experiment_report.json`
- Data audit: `outputs/v2_iteration/data_audit/taskd_and_hard_negative_audit.json`
- Round1 HOLDOUT archive: `outputs/final_audit/holdout_eval_round1.json`
