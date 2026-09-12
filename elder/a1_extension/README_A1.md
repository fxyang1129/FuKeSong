# A1 广告风险检测扩展模块

> **📖 系统整体说明、端到端使用、OCR/ASR/Video 模块 → 看 [根 README](../README.md)。**

本模块是一个**隔离扩展**——不修改现有的 OCR、ASR、Video 或前端文件,通过 `a1_extension/backend/risk/adapter.py` 的 `classify_upstream_response()` 在 OCR/ASR/Video 的响应上读取 `data.text` 并叠加风险判定,上游契约保持不变。

当前实现是以下任务的可重复基线(目前已与端到端 `/api/v1/a1/classify` 串联):

- **Task A**:是否为广告
- **Task B**:广告风险等级(三档:低 / 中 / 高)
- **Task D**:风险标签多标签分类
- **Task E**:证据片段定位
- **abstain / needs-review**:证据不足时主动交人工

输入统一为下游文本字段 `full_text`,兼容聊天框文本 / OCR `data.text` / ASR `data.text` / 视频识别 `data.text`。

---

## 一、命令行调用

### 1.1 纯规则基线(无外部依赖,CPU 即可)

```bash
python a1_extension/api/classify_text.py --text "三天见效，再也不用吃降压药，今天下单买三送一" --pretty
```

### 1.2 MacBERT + 规则融合(需要 torch/transformers)

```bash
# 第一次跑时装依赖到独立目录(避免污染主环境)
python -m pip install --target work/macbert_deps torch transformers scikit-learn tqdm

# 设置依赖路径和模型路径
export A1_PYTHON_DEPS="$PWD/work/macbert_deps"
export PYTHONPATH="$A1_PYTHON_DEPS"

# 推理
python a1_extension/api/classify_macbert.py \
  --models-dir a1_extension/models \
  --deps-path "$A1_PYTHON_DEPS" \
  --text "专家推荐，三天见效，可根治高血压，现在购买立减500元，服用后不用再吃降压药。" \
  --pretty
```

> Windows PowerShell 把 `export` 换成 `$env:A1_PYTHON_DEPS = "..."`、`$env:PYTHONPATH = "..."`。

### 1.3 直接对 OCR/ASR/Video JSON 调用

```bash
python a1_extension/api/classify_ocr_payload_macbert.py \
  --models-dir a1_extension/models \
  --deps-path "$A1_PYTHON_DEPS" \
  --input-json a1_extension/examples/ocr_payload_high_risk.json \
  --pretty
```

`examples/` 目录里有 4 个代表性样例(普通聊天、高风险广告、提醒语境、中风险广告)。

---

## 二、输出协议

```json
{
  "full_text": "...",
  "content_type": "ad",
  "is_ad": 1,
  "ad_score": 0.95,
  "risk_level": 2,
  "final_label": 2,
  "risk_tags": ["诱导停止或替换现有药物或治疗"],
  "evidence_spans": [
    {
      "text": "再也不用吃降压药",
      "risk_tag": "诱导停止或替换现有药物或治疗",
      "start": 12,
      "end": 28,
      "rule_id": "stop_treatment_001"
    }
  ],
  "abstain": 0,
  "needs_review": false
}
```

字段含义:

| 字段 | 取值 | 说明 |
| --- | --- | --- |
| `is_ad` | `0` / `1` / `null` | 是否广告。`null` 表示 abstain(交给人工) |
| `ad_score` | `0.0 ~ 1.0` | 广告判定置信度 |
| `risk_level` | `0` / `1` / `2` / `null` | 低 / 中 / 高风险。**非广告时固定为 `null`,不会被强行标低风险** |
| `final_label` | `0` / `1` / `2` / `3` | 同 risk_level;`3` 表示 abstain |
| `risk_tags` | 字符串列表 | 命中的风险类型(空列表表示未命中任何已知风险) |
| `evidence_spans` | 对象列表 | 证据片段:原文片段 + 风险标签 + 起止偏移 + 规则 ID |
| `abstain` | `0` / `1` | 是否需要人工复核 |
| `needs_review` | `bool` | 同 `abstain`,更直观的别名 |
| `review_reasons` | 字符串列表 | 需要复核的具体原因(如「文本过短」「风险分级证据不足」) |

**风险等级与标签的语义**(共 6 大类):

- `绝对疗效承诺` — 「根治」「三天见效」「无效退款」
- `将保健食品描述为治病` — 「降血压」「治疗」「修复关节」
- `利用疾病后果制造恐慌` — 「再不...就晚了」「严重后果」
- `诱导停止或替换现有药物或治疗` — 「停药」「不用再吃降压药」
- `假借医生、专家或患者背书` — 「医生推荐」「院士」「临床验证」
- `限时付款、加群领疗程等高压交易动作` — 「今天下单」「买三送一」「加群」

**两道防误杀闸门**(融合层):

1. `is_warning_or_quoted_ad_context`:命中「提醒/辟谣/反诈/引用广告原文」语境时**强制降级**——老人在群里转发的反诈提醒不会被误判为广告。
2. `is_high_confidence_safety_fallback`:只有完整营销语义(疗效承诺 + 目标疾病 + 行动诱导,或停药 + 替代品)**同时出现**时才升级 high——避免单关键词触发。

---

## 三、代码结构

```
a1_extension/
├── backend/risk/
│   ├── classifier.py             # 规则层:12 条正则 + 评分 + 风险等级判定
│   ├── fusion.py                 # 融合层:语义模型 + 规则 + 两道闸门
│   ├── macbert_classifier.py     # MacBERT 头微调 + 进程内单例(get_default_pipeline)
│   ├── adapter.py                # 对接上游 OCR/ASR/Video 响应(不改契约)
│   └── hashing_model.py          # [DEPRECATED] 早期 hashing+LR 基线,保留做对照
├── api/
│   ├── classify_text.py          # 纯规则命令行入口
│   ├── classify_macbert.py       # MacBERT 命令行入口
│   ├── classify_ocr_payload_macbert.py  # 对 OCR/ASR/Video JSON 调用
│   └── classify_with_model.py    # [DEPRECATED] 早期 hashing 入口
├── training/                     # 训练/评估脚本(详见第五节)
├── tests/                        # 单元测试
├── models/                       # 已分发的 MacBERT 权重(随代码)
├── docs/                         # 训练报告 / 迭代报告 / 校验指南
└── examples/                     # OCR/ASR 输入样例 JSON
```

---

## 四、单元测试与冒烟

```bash
# 单元测试(规则 + adapter)
export PYTHONPATH="$PWD/a1_extension"
python -m unittest discover a1_extension/tests -v

# 跑冒烟示例(对照 examples/ 下的 4 个 JSON)
powershell -ExecutionPolicy Bypass -File a1_extension\examples\run_smoke_examples.ps1
```

测试覆盖:
- `tests/test_classifier.py` — 规则高风险识别、普通聊天不判广告、短文本 abstain、adapter 读上游响应、restricted safety fallback 正/反例
- `tests/test_macbert_pipeline.py` — MacBERT 高风险识别、warning context 不误杀(需设 `A1_MACBERT_MODELS_DIR` 和 `A1_PYTHON_DEPS`)

---

## 五、模型评估(工程检查,非生产指标)

### 5.1 在 validation 上跑规则基线

```bash
# v2 数据包校验
python a1_extension/training/check_v2_dataset.py \
  --data-dir <v2_package_path> \
  --output-json <output_dir>/dataset_check.json

# 在 validation 上跑规则(不是 test,不是 HOLDOUT)
python a1_extension/training/evaluate_v2_rule_baseline.py \
  --data-dir <v2_package_path> \
  --output-json <output_dir>/rules_validation.json \
  --errors-csv <output_dir>/rules_validation_errors.csv
```

### 5.2 训练 MacBERT(可选,仅当你想重新训练时)

```bash
# 准备 v2 数据包 + 装依赖(参见 1.2)
export A1_PYTHON_DEPS="$PWD/work/macbert_deps"
export PYTHONPATH="$A1_PYTHON_DEPS"

# 训练(冻结编码器,只训任务头;CPU 友好)
python a1_extension/training/train_macbert.py \
  --data-dir <v2_package_path> \
  --output-dir <output_dir> \
  --deps-path "$A1_PYTHON_DEPS" \
  --epochs 1 --batch-size 16 --lr 5e-4 \
  --max-length 256 --freeze-encoder --train-task-d
```

> **HOLDOUT 严格隔离**:`taskB_risk_test_strong_HOLDOUT.csv` **不可**用于调参、规则修改、阈值选择或训练;只在模型和阈值完全冻结后跑一次最终评估。

---

## 六、当前实现的局限

- MacBERT **冻结编码器,只训任务头**,不是 full-parameter fine-tune。
- Task B validation 只有 13 条样本,样本极小,Macro-F1 在 0.33–0.42 区间。
- Task A 缺乏真实人工确认的非广告验证集,只在训练集上 self-eval。
- Task D 多标签模型未达可用阈值,线上 `risk_tags` 主要由规则层提供。
- 端到端图片样本测试因缺代表性图片样本被 block,详见 `docs/v2_iteration_report.md`。
- HOLDOUT 未使用——所有调参都基于 validation。

完整报告:
- `docs/macbert_training_report.md` — 训练配置 + 各基线对比
- `docs/v2_iteration_report.md` — v2 迭代报告(M0/M1/M2 实验 + Task D 审计)
- `docs/validation.md` — 三层校验指南(协议 / 数据 / 集成)

---

## 七、报错时怎么排查

| 现象 | 排查 |
| --- | --- |
| `A1 依赖缺失(torch/transformers)` (HTTP 50310) | 设置 `$env:A1_PYTHON_DEPS` 指向已 pip install 的目录;或检查该目录下有 `torch/transformers` |
| `A1 模型加载失败` (HTTP 50311) | 检查 `--models-dir` 或 `$env:A1_MODELS_DIR` 指向的目录;里面应有 `macbert_ad/`, `macbert_risk/`, `macbert_multilabel/` 三个子目录 |
| `ModuleNotFoundError: No module named 'backend'` | 跑测试/脚本前设 `PYTHONPATH=$PWD/a1_extension` |
| MacBERT 输出 `risk_tags` 为空 | Task D 模型在当前数据上预测概率 max < 0.5;改用规则层结果(`fusion.py` 的 evidence 已自动取规则) |
| `is_ad=1` 但 `risk_level=0` | 合法状态——广告但风险证据不足,标低风险供后续复核 |

---

## 八、限制与下一步

如果你准备在生产环境使用:
- 真实广告图测试:用 `POST /api/v1/a1/classify` 跑一张真广告图,核对 `a1.risk_level` 和 `a1.risk_tags` 是否合理。
- 扩充训练数据:当前 MacBERT 在小样本上跑不过纯规则,**关键是扩数据**(目标:Task A 真实非广告验证集、Task B ≥ 200 条 validation、Task D 真实多标签)。
- 替换 MacBERT 为更强模型:在 GPU 上 full fine-tune `hfl/chinese-macbert-base` 或换 `hfl/chinese-macbert-large`。

详细的训练数据组织、baseline 对比、融合层迭代历史 → 看 `docs/` 下的三份报告。
