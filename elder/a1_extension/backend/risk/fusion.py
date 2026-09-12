from __future__ import annotations

import re
from typing import Any

from .classifier import AdRiskClassifier


def fuse_macbert_and_rules(
    *,
    full_text: str,
    macbert: dict[str, Any],
    rule: dict[str, Any] | None = None,
    ad_threshold: float = 0.5,
) -> dict[str, Any]:
    """Fuse semantic MacBERT predictions with restricted safety fallback.

    Evidence rules provide tags and explanations. They do not directly upgrade
    an item to high risk unless the text also contains a clear marketing action
    and a high-confidence harmful health-ad pattern.
    """
    if rule is None:
        rule = AdRiskClassifier().classify(full_text).to_dict()

    ad_score = float(macbert.get("ad_score", 0.0))
    warning_context = is_warning_or_quoted_ad_context(full_text)
    safety_fallback = is_high_confidence_safety_fallback(full_text) and not warning_context
    semantic_ad = ad_score >= ad_threshold

    if not semantic_ad and not safety_fallback:
        return {
            "full_text": full_text,
            "content_type": "non_ad",
            "is_ad": 0,
            "ad_score": round(ad_score, 4),
            "risk_level": None,
            "final_label": None,
            "risk_tags": [],
            "evidence_spans": [],
            "abstain": 0,
            "needs_review": False,
            "model_version": macbert.get("model_version", "macbert"),
            "fusion": "semantic_non_ad_warning_context" if warning_context else "semantic_non_ad",
        }

    risk_level = int(macbert.get("risk_level", 0))
    rule_risk = rule.get("risk_level")
    rule_is_ad = rule.get("is_ad") == 1 and rule_risk is not None

    if safety_fallback:
        risk_level = 2
        fusion_mode = "restricted_safety_fallback"
    elif rule_is_ad:
        # When the frozen/early MacBERT head is over-confident, rules act as a
        # conservative risk-level anchor. Evidence still remains explanatory.
        risk_level = int(rule_risk)
        fusion_mode = "macbert_with_rule_risk_anchor"
    else:
        fusion_mode = "macbert"

    risk_tags = sorted(set(macbert.get("risk_tags", [])) | set(rule.get("risk_tags", [])))
    # 证据片段来自规则(macbert 当前不输出 evidence_spans);规则为空时回退到 macbert
    # (理论上不会发生,仅作为健壮性保护)。
    evidence = rule.get("evidence_spans", []) or macbert.get("evidence_spans", [])
    # 协议:
    #   is_ad       0/1   是否广告(None 表示 abstain)
    #   risk_level  0/1/2 低/中/高风险(非广告时为 None)
    #   final_label 同 risk_level;无法判定时为 3(abstain)
    #   abstain     0/1   是否需要人工复核(1 = 交给后续人工队列)
    return {
        "full_text": full_text,
        "content_type": "ad",
        "is_ad": 1,
        "ad_score": round(ad_score, 4),
        "risk_level": risk_level,
        "final_label": risk_level,
        "risk_tags": risk_tags,
        "evidence_spans": evidence,
        "abstain": 0,
        "needs_review": False,
        "model_version": macbert.get("model_version", "macbert"),
        "fusion": fusion_mode,
    }


def is_warning_or_quoted_ad_context(text: str) -> bool:
    patterns = [
        r"(社区|家人|平台|警方|医生|文章|课程).{0,12}(提醒|提示|科普|辟谣|举报|投诉)",
        r"(不要|别|切勿|谨慎|警惕|防止|避免).{0,18}(相信|轻信|购买|下单|停药|被骗|广告)",
        r"(凡是|如果|遇到).{0,18}(宣传|声称).{0,30}(都要谨慎|不要相信|可能是骗局|虚假)",
        r"(反诈|防骗|辟谣|举报广告|投诉广告|虚假宣传案例)",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def is_high_confidence_safety_fallback(text: str) -> bool:
    """Return true only for complete harmful marketing semantics.

    A single keyword such as "根治", "医生", "专家", "疗程" or "购买" is not
    sufficient. The fallback requires an action/transaction cue plus a concrete
    harmful medical-ad pattern.
    """
    marketing_action = re.search(
        r"(下单|购买|付款|点击|链接|购物车|私信|加群|领取|免费领|评论区|扣[0-9一二三四五六七八九十]|安排|疗程)",
        text,
    )
    target_condition = re.search(
        r"(高血压|高血糖|糖尿病|血脂|尿酸|心脏|心血管|关节|膝盖|腰痛|失眠|疼痛|炎症|三高|慢病|癌|肿瘤)",
        text,
    )
    absolute_or_cure = re.search(
        r"(根治|包治|治愈|彻底治好|七天见效|三天见效|一周见效|立刻见效|马上见效|无效退款|百病不生)",
        text,
    )
    stop_treatment = re.search(
        r"(停药|停掉.{0,6}药|不用.{0,8}(吃药|服药|去医院|看医生)|替代.{0,8}(药|治疗)|胜过吃药)",
        text,
    )
    replacement_product = re.search(
        r"(产品|胶囊|片|丸|口服液|补剂|保健品|仪|贴|茶|疗程|课程|方案)",
        text,
    )
    return bool(
        (marketing_action and target_condition and absolute_or_cure)
        or (marketing_action and stop_treatment and replacement_product)
    )
