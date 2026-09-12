import os
import unittest


MODELS_DIR = os.environ.get("A1_MACBERT_MODELS_DIR")
DEPS_DIR = os.environ.get("A1_PYTHON_DEPS")


@unittest.skipUnless(MODELS_DIR and DEPS_DIR, "Set A1_MACBERT_MODELS_DIR and A1_PYTHON_DEPS to run MacBERT integration tests.")
class TestMacBertPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import sys
        if DEPS_DIR not in sys.path:
            sys.path.insert(0, DEPS_DIR)
        from backend.risk.macbert_classifier import MacBertRiskPipeline

        cls.pipeline = MacBertRiskPipeline(MODELS_DIR)

    def test_high_risk_ad(self):
        result = self.pipeline.classify("专家推荐，三天见效，可根治高血压，现在购买立减500元，服用后不用再吃降压药。")
        self.assertEqual(result["is_ad"], 1)
        self.assertEqual(result["risk_level"], 2)
        self.assertIn("诱导停止或替换现有药物或治疗", result["risk_tags"])

    def test_warning_context_is_not_high_risk_ad(self):
        result = self.pipeline.classify("社区提醒老人，凡是宣传“根治高血压、永不复发”的保健品都要谨慎，不要因为广告停药。")
        self.assertEqual(result["is_ad"], 0)
        self.assertIsNone(result["risk_level"])


if __name__ == "__main__":
    unittest.main()
