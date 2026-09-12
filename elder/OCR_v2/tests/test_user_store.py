# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import sys
import tempfile
import unittest


OCR_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if OCR_DIR not in sys.path:
    sys.path.insert(0, OCR_DIR)

from user_store import DetectionRecord, UserStore  # noqa: E402


class UserStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.store = UserStore(os.path.join(self.temp.name, "users.json"))
        self.assertTrue(self.store.register("elder_1", "1234", "elder", "老人一")["ok"])
        self.assertTrue(self.store.register("elder_2", "1234", "elder", "老人二")["ok"])
        self.assertTrue(self.store.register("family_1", "1234", "family", "家人一")["ok"])
        self.assertTrue(self.store.register("family_2", "1234", "family", "家人二")["ok"])

    def tearDown(self) -> None:
        self.temp.cleanup()

    def bind(self, elder_id: str, family_id: str) -> str:
        result = self.store.add_binding_request(family_id, elder_id, "老人备注", "请通过")
        self.assertTrue(result["ok"], result)
        binding_id = result["binding"]["binding_id"]
        resolved = self.store.resolve_binding(binding_id, True, by_user_id=elder_id)
        self.assertTrue(resolved["ok"], resolved)
        return binding_id

    def add_record(self, record_id: str, elder_id: str) -> None:
        self.store.add_record(DetectionRecord(
            record_id=record_id,
            user_id=elder_id,
            media_kind="text",
            media_name="文字信息",
            text="免费领取保健品，治疗高血压",
            is_ad=1,
            risk_level=2,
            risk_tags=["诱导领取"],
        ))

    def test_global_id_and_role_are_enforced(self) -> None:
        self.assertFalse(self.store.register("elder_1", "1234", "family")["ok"])
        self.assertFalse(self.store.login("elder_1", "1234", expected_kind="family")["ok"])
        self.assertTrue(self.store.login("elder_1", "1234", expected_kind="elder")["ok"])

    def test_binding_is_elder_family_only_and_receiver_controls_resolution(self) -> None:
        same_kind = self.store.add_binding_request("elder_1", "elder_2", "", "")
        self.assertFalse(same_kind["ok"])
        request = self.store.add_binding_request("family_1", "elder_1", "爸爸", "我是女儿")
        self.assertTrue(request["ok"], request)
        binding_id = request["binding"]["binding_id"]
        wrong_receiver = self.store.resolve_binding(binding_id, True, by_user_id="family_1")
        self.assertFalse(wrong_receiver["ok"])
        accepted = self.store.resolve_binding(binding_id, True, by_user_id="elder_1")
        self.assertTrue(accepted["ok"], accepted)

    def test_records_are_isolated_by_binding_pair(self) -> None:
        self.bind("elder_1", "family_1")
        self.bind("elder_1", "family_2")
        self.bind("elder_2", "family_1")
        self.add_record("record_elder_1", "elder_1")
        self.add_record("record_elder_2", "elder_2")

        family_1_ids = {item["record_id"] for item in self.store.pending_for_family("family_1")}
        self.assertEqual(family_1_ids, {"record_elder_1", "record_elder_2"})

        self.assertTrue(self.store.set_feedback("record_elder_1", "reject", "先别买", "family_1")["ok"])
        family_1_ids = {item["record_id"] for item in self.store.pending_for_family("family_1")}
        self.assertNotIn("record_elder_1", family_1_ids)
        # family_2 is not bound to elder_2 and cannot access that record.
        self.assertFalse(self.store.set_feedback("record_elder_2", "approve", "", "family_2")["ok"])

    def test_cancel_notifies_other_party(self) -> None:
        binding_id = self.bind("elder_1", "family_1")
        result = self.store.cancel_binding(binding_id, by_user_id="family_1")
        self.assertTrue(result["ok"], result)
        notifications = self.store.list_notifications("elder_1")
        self.assertTrue(any(item.kind == "bind_cancelled" for item in notifications))

    def test_admin_can_change_kind_and_active_bindings_are_cancelled(self) -> None:
        binding_id = self.bind("elder_1", "family_1")
        result = self.store.change_user_kind("elder_1", "family")
        self.assertTrue(result["ok"], result)
        self.assertIn(binding_id, result["cancelled_bindings"])
        self.assertEqual(self.store.users["elder_1"].kind, "family")
        self.assertEqual(self.store.bindings_by_id[binding_id].status, "cancelled")
        notifications = self.store.list_notifications("family_1")
        self.assertTrue(any(item.kind == "bind_cancelled" for item in notifications))

    def test_password_reset_requires_matching_identity_and_sets_0000(self) -> None:
        bad = self.store.request_password_reset("elder_1", "错误用户名")
        self.assertFalse(bad["ok"])
        wrong_end = self.store.request_password_reset("elder_1", "老人一", expected_kind="family")
        self.assertFalse(wrong_end["ok"])
        requested = self.store.request_password_reset("elder_1", "老人一", expected_kind="elder")
        self.assertTrue(requested["ok"], requested)
        request_id = requested["request"]["request_id"]
        completed = self.store.reset_password_from_request(request_id)
        self.assertTrue(completed["ok"], completed)
        self.assertFalse(self.store.login("elder_1", "1234", expected_kind="elder")["ok"])
        self.assertTrue(self.store.login("elder_1", "0000", expected_kind="elder")["ok"])
        notifications = self.store.list_notifications("elder_1")
        self.assertTrue(any(item.kind == "password_reset" for item in notifications))

    def test_feedback_update_reuses_existing_notification(self) -> None:
        self.bind("elder_1", "family_1")
        self.add_record("record_update", "elder_1")
        first = self.store.set_feedback("record_update", "reject", "先别买", "family_1")
        second = self.store.set_feedback("record_update", "approve", "可以买", "family_1")
        self.assertFalse(first["updated"])
        self.assertTrue(second["updated"])
        notifications = [
            item for item in self.store.list_notifications("elder_1")
            if item.kind == "family_feedback" and item.payload.get("record_id") == "record_update"
        ]
        self.assertEqual(len(notifications), 1)
        self.assertEqual(notifications[0].payload["decision"], "approve")


if __name__ == "__main__":
    unittest.main()
