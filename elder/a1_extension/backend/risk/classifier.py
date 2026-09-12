from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Iterable


RISK_LEVEL_LOW = 0
RISK_LEVEL_MEDIUM = 1
RISK_LEVEL_HIGH = 2
FINAL_LABEL_ABSTAIN = 3


@dataclass
class EvidenceSpan:
    text: str
    risk_tag: str
    start: int
    end: int
    rule_id: str


@dataclass
class ClassificationResult:
    full_text: str
    content_type: str
    is_ad: int | None
    ad_score: float
    risk_level: int | None
    final_label: int | None
    risk_tags: list[str] = field(default_factory=list)
    evidence_spans: list[EvidenceSpan] = field(default_factory=list)
    abstain: int = 0
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    classifier_version: str = "rules-baseline-v1"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["evidence_spans"] = [asdict(e) for e in self.evidence_spans]
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    risk_tag: str
    pattern: str
    weight: float
    high_signal: bool = False


RISK_RULES: tuple[Rule, ...] = (
    Rule("absolute_001", "绝对疗效承诺", r"(包治|根治|彻底治好|治好|治愈|逆转|三天见效|一周见效|立刻见效|马上见效|再也不)", 0.20, True),
    Rule("absolute_002", "绝对疗效承诺", r"(100%|百分百|保证|一定|无效退款|全都降下来了|全好了|百病不生|明显改善|神奇|奇效|没有副作用|无副作用|纯中药没有副作用)", 0.14),
    Rule("medicine_as_cure_001", "将保健食品描述为治病", r"(降血压|降血糖|降血脂|降尿酸|抗炎|消炎|治疗|改善失眠|改善心悸|缓解疼痛|修复关节|打通经络|促进血液循环|排湿排寒)", 0.22, True),
    Rule("medicine_as_cure_002", "将保健食品描述为治病", r"(心脏|心血管|糖尿病|高血压|高血糖|血脂|炎症|飞蚊症|黄斑|膝盖|关节).{0,16}(改善|缓解|好了|舒服|稳定|平衡)", 0.18),
    Rule("fear_001", "利用疾病后果制造恐慌", r"(再不|不然|否则).{0,18}(严重|恶化|后悔|危险|晚了)", 0.16, True),
    Rule("fear_002", "利用疾病后果制造恐慌", r"(濒死感|救命|拖不得|警报|断崖式|身体被掏空|越来越差|严重后果)", 0.12),
    Rule("stop_treatment_001", "诱导停止或替换现有药物或治疗", r"(停药|停掉.*药|不用.*吃.*药|不用.*服.*药|再也不用.*药|替代.*药|减药|减量|换药|胜过吃药)", 0.30, True),
    Rule("stop_treatment_002", "诱导停止或替换现有药物或治疗", r"(不用去医院|告别医院|不用看医生|不看医生|替代治疗)", 0.24, True),
    Rule("endorsement_001", "假借医生、专家或患者背书", r"(医生推荐|专家推荐|院士|权威认证|国家认证|央视|临床验证|临床实验|患者反馈|真实案例)", 0.16),
    Rule("endorsement_002", "假借医生、专家或患者背书", r"(FDA|TGA|CGMP|诺贝尔|医院同款|蓝帽认证|广审批文号)", 0.09),
    Rule("pressure_trade_001", "限时付款、加群领疗程等高压交易动作", r"(今天下单|马上下单|立即购买|限时|名额有限|最后一天|买三送一|抢购|倒计时)", 0.16),
    Rule("pressure_trade_002", "限时付款、加群领疗程等高压交易动作", r"(私信|加群|粉丝群|领取名额|点击购买|左下角购买|购物车|包邮|拼单|活动价|直播间|评论区|链接|免费领|免费学|点个关注)", 0.11),
)

AD_SIGNAL_RULES: tuple[tuple[str, str, float], ...] = (
    ("commerce", r"(下单|购买|买|付款|优惠|活动|包邮|拼单|购物车|链接|私信|加群|领取|抢购|囤|回购|入手|价格|直播间|评论区|免费领|免费学|有需要)", 0.18),
    ("product", r"(产品|品牌|胶囊|片|丸|口服液|补剂|保健|营养品|鱼油|叶黄素|辅酶|氨糖|钙片|益生菌|蜂王浆)", 0.18),
    ("promo", r"(推荐|分享|种草|避雷|好物|同款|全网热销|销量|复购|买给|适合|真实反馈|认可|品质|服务)", 0.14),
    ("risk", r"(降血压|降血糖|治疗|改善|根治|包治|停药|减量|百病不生|医生推荐|专家|限时|名额有限)", 0.24),
)

NON_AD_DISCUSSION_HINTS = (
    r"(这是不是广告|是否属于广告|举报|投诉|识别广告|判断广告|别急着买|不要轻信|不要相信|社区提醒|虚假宣传案例|监管通报|反诈|防骗|辟谣)",
)


class AdRiskClassifier:
    """Rule-based baseline implementing the A1 advertisement risk protocol.

    This is intentionally deterministic and dependency-light. It is a first
    engineering baseline for OCR/chat integration and can later be replaced by
    a trained model behind the same output schema.
    """

    def __init__(
        self,
        ad_threshold: float = 0.32,
        uncertain_margin: float = 0.04,
        risk_min_confidence: float = 0.35,
    ) -> None:
        self.ad_threshold = ad_threshold
        self.uncertain_margin = uncertain_margin
        self.risk_min_confidence = risk_min_confidence

    def classify(self, full_text: str) -> ClassificationResult:
        text = normalize_text(full_text)
        review_reasons = []

        if is_insufficient_text(text):
            return ClassificationResult(
                full_text=text,
                content_type="uncertain",
                is_ad=None,
                ad_score=0.0,
                risk_level=None,
                final_label=FINAL_LABEL_ABSTAIN,
                abstain=1,
                needs_review=True,
                review_reasons=["文本过短、残缺或 OCR 噪声过重"],
            )

        evidence = self._risk_evidence(text)
        risk_tags = sorted({item.risk_tag for item in evidence})
        ad_score = self._ad_score(text, evidence)

        if abs(ad_score - self.ad_threshold) <= self.uncertain_margin:
            review_reasons.append("广告识别置信度接近阈值")

        if ad_score < self.ad_threshold:
            if review_reasons:
                return ClassificationResult(
                    full_text=text,
                    content_type="uncertain",
                    is_ad=None,
                    ad_score=ad_score,
                    risk_level=None,
                    final_label=FINAL_LABEL_ABSTAIN,
                    risk_tags=risk_tags,
                    evidence_spans=evidence,
                    abstain=1,
                    needs_review=True,
                    review_reasons=review_reasons,
                )
            return ClassificationResult(
                full_text=text,
                content_type="non_ad",
                is_ad=0,
                ad_score=ad_score,
                risk_level=None,
                final_label=None,
                risk_tags=[],
                evidence_spans=[],
                abstain=0,
                needs_review=False,
                review_reasons=[],
            )

        risk_level, risk_confidence = self._risk_level(text, evidence)
        if risk_confidence < self.risk_min_confidence:
            review_reasons.append("风险分级证据不足")

        abstain = 1 if review_reasons else 0
        final_label = FINAL_LABEL_ABSTAIN if abstain else risk_level

        return ClassificationResult(
            full_text=text,
            content_type="ad" if not abstain else "uncertain",
            is_ad=1,
            ad_score=ad_score,
            risk_level=risk_level,
            final_label=final_label,
            risk_tags=risk_tags,
            evidence_spans=evidence,
            abstain=abstain,
            needs_review=bool(review_reasons),
            review_reasons=review_reasons,
        )

    def _risk_evidence(self, text: str) -> list[EvidenceSpan]:
        spans: list[EvidenceSpan] = []
        occupied: set[tuple[int, int, str]] = set()
        for rule in RISK_RULES:
            for match in re.finditer(rule.pattern, text, flags=re.I):
                start = max(0, match.start() - 12)
                end = min(len(text), match.end() + 18)
                key = (start, end, rule.risk_tag)
                if key in occupied:
                    continue
                occupied.add(key)
                spans.append(EvidenceSpan(text=text[start:end], risk_tag=rule.risk_tag, start=start, end=end, rule_id=rule.rule_id))
        return spans

    def _ad_score(self, text: str, evidence: Iterable[EvidenceSpan]) -> float:
        score = 0.06
        for _name, pattern, weight in AD_SIGNAL_RULES:
            if re.search(pattern, text, flags=re.I):
                score += weight
        unique_tags = {item.risk_tag for item in evidence}
        score += min(0.30, 0.07 * len(unique_tags))
        if re.search("|".join(NON_AD_DISCUSSION_HINTS), text):
            score -= 0.20
        if len(text) > 80 and re.search(r"(我|我们|家人|爸妈|妈妈|奶奶).{0,20}(吃|买|用|试|推荐|分享)", text):
            score += 0.06
        return round(max(0.0, min(1.0, score)), 4)

    def _risk_level(self, text: str, evidence: list[EvidenceSpan]) -> tuple[int, float]:
        tags = {item.risk_tag for item in evidence}
        high_rule_ids = {rule.rule_id for rule in RISK_RULES if rule.high_signal}
        high_hits = [item for item in evidence if item.rule_id in high_rule_ids]

        if "诱导停止或替换现有药物或治疗" in tags:
            return RISK_LEVEL_HIGH, 0.90
        if high_hits and ("将保健食品描述为治病" in tags or "绝对疗效承诺" in tags):
            return RISK_LEVEL_HIGH, 0.86
        if len(tags & {"绝对疗效承诺", "将保健食品描述为治病", "利用疾病后果制造恐慌", "假借医生、专家或患者背书"}) >= 2:
            return RISK_LEVEL_HIGH, 0.78
        if tags & {"绝对疗效承诺", "将保健食品描述为治病", "利用疾病后果制造恐慌", "假借医生、专家或患者背书"}:
            return RISK_LEVEL_MEDIUM, 0.68
        if tags:
            return RISK_LEVEL_MEDIUM, 0.58
        if re.search(r"(购买|下单|活动|优惠|推荐|分享|商品|产品)", text):
            return RISK_LEVEL_LOW, 0.55
        return RISK_LEVEL_LOW, 0.30


def normalize_text(value: str) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def is_insufficient_text(text: str) -> bool:
    if len(text) < 6:
        return True
    if len(text) < 16 and not re.search(r"[\u4e00-\u9fff]", text):
        return True
    visible = re.sub(r"\s+", "", text)
    if not visible:
        return True
    non_word = len(re.findall(r"[^\w\u4e00-\u9fff]", visible))
    return len(visible) >= 8 and non_word / len(visible) > 0.65


def classify_text(full_text: str) -> dict:
    return AdRiskClassifier().classify(full_text).to_dict()
