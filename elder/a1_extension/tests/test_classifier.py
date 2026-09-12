import unittest

from backend.risk.classifier import AdRiskClassifier
from backend.risk.adapter import classify_upstream_response, extract_text_from_upstream_response
from backend.risk.fusion import is_high_confidence_safety_fallback


class TestAdRiskClassifier(unittest.TestCase):
    def setUp(self):
        self.classifier = AdRiskClassifier()

    def test_high_risk_ad_with_evidence(self):
        result = self.classifier.classify("三天见效，再也不用吃降压药，今天下单买三送一。")
        self.assertEqual(result.is_ad, 1)
        self.assertEqual(result.risk_level, 2)
        self.assertEqual(result.final_label, 2)
        self.assertIn("诱导停止或替换现有药物或治疗", result.risk_tags)
        self.assertGreaterEqual(len(result.evidence_spans), 2)

    def test_non_ad_has_no_risk_level(self):
        result = self.classifier.classify("妈妈，晚饭想吃什么？我下班路上顺便买菜。")
        self.assertEqual(result.content_type, "non_ad")
        self.assertEqual(result.is_ad, 0)
        self.assertIsNone(result.risk_level)
        self.assertIsNone(result.final_label)

    def test_short_text_abstains(self):
        result = self.classifier.classify("好")
        self.assertEqual(result.abstain, 1)
        self.assertEqual(result.final_label, 3)
        self.assertTrue(result.needs_review)

    def test_upstream_adapter_reads_data_text(self):
        payload = {"code": 0, "message": "ok", "data": {"text": "今天下单买三送一，辅酶Q10改善心慌。"}}
        self.assertIn("辅酶Q10", extract_text_from_upstream_response(payload))
        result = classify_upstream_response(payload)
        self.assertEqual(result["is_ad"], 1)

    def test_restricted_safety_fallback_true_positive(self):
        text = "三天见效根治高血压，点击链接购买一个疗程，服用后不用再吃降压药。"
        self.assertTrue(is_high_confidence_safety_fallback(text))

    def test_restricted_safety_fallback_hard_negative(self):
        text = "社区提醒老人，不要相信“根治高血压”的广告，也不要因为宣传内容自行停药。"
        self.assertFalse(is_high_confidence_safety_fallback(text))


if __name__ == "__main__":
    unittest.main()
