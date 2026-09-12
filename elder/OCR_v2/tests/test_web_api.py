# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import sys
import tempfile
import unittest

try:
    from fastapi.testclient import TestClient
except ModuleNotFoundError as exc:
    raise unittest.SkipTest(f"FastAPI test dependencies are not installed: {exc}") from exc


OCR_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if OCR_DIR not in sys.path:
    sys.path.insert(0, OCR_DIR)

import ocr_service  # noqa: E402
from user_store import UserStore  # noqa: E402


class WebApiFlowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        ocr_service.STORE = UserStore(os.path.join(self.temp.name, "users.json"))
        self.client = TestClient(ocr_service.app)
        self.elder = self.register("elder_1", "elder")
        self.family = self.register("family_1", "family")
        self.elder_token = self.login("elder_1", "1234", "elder")
        self.family_token = self.login("family_1", "1234", "family")

    def tearDown(self) -> None:
        self.temp.cleanup()

    def register(self, user_id: str, kind: str) -> dict:
        response = self.client.post("/api/v1/users/register", json={
            "user_id": user_id,
            "password": "1234",
            "kind": kind,
            "nickname": user_id,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def login(self, user_id: str, password: str, kind: str) -> str:
        response = self.client.post("/api/v1/users/login", json={
            "user_id": user_id,
            "password": password,
            "kind": kind,
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["data"]["token"]

    def headers(self, token: str) -> dict:
        return {"Authorization": f"Bearer {token}"}

    def test_account_kinds_are_isolated_and_ids_are_globally_unique(self) -> None:
        wrong = self.client.post("/api/v1/users/login", json={
            "user_id": "elder_1",
            "password": "1234",
            "kind": "family",
        })
        self.assertEqual(wrong.status_code, 400)
        duplicate = self.client.post("/api/v1/users/register", json={
            "user_id": "elder_1",
            "password": "1234",
            "kind": "family",
        })
        self.assertEqual(duplicate.status_code, 400)

    def test_binding_request_is_visible_and_only_receiver_can_resolve(self) -> None:
        request = self.client.post(
            "/api/v1/users/me/elder",
            json={"elder_user_id": "elder_1", "nickname": "爸爸", "note": "请确认我是女儿"},
            headers=self.headers(self.family_token),
        )
        self.assertEqual(request.status_code, 200, request.text)
        binding_id = request.json()["data"]["binding_id"]

        notifications = self.client.get(
            "/api/v1/notifications",
            headers=self.headers(self.elder_token),
        ).json()["data"]["notifications"]
        self.assertEqual(notifications[0]["kind"], "bind_request")
        notification_id = notifications[0]["notification_id"]

        unauthorized = self.client.post(
            f"/api/v1/notifications/{notification_id}/resolve",
            json={"accepted": True},
            headers=self.headers(self.family_token),
        )
        self.assertEqual(unauthorized.status_code, 404)

        accepted = self.client.post(
            f"/api/v1/notifications/{notification_id}/resolve",
            json={"accepted": True},
            headers=self.headers(self.elder_token),
        )
        self.assertEqual(accepted.status_code, 200, accepted.text)

        bindings = self.client.get(
            "/api/v1/users/me/family",
            headers=self.headers(self.family_token),
        ).json()["data"]["bindings"]
        item = next(binding for binding in bindings if binding["binding_id"] == binding_id)
        self.assertEqual(item["status"], "accepted")
        self.assertEqual(item["counterpart_user"]["nickname"], "elder_1")
        self.assertEqual(item["my_note"], "爸爸")

    def test_text_record_is_isolated_to_bound_family_and_feedback_notifies_elder(self) -> None:
        request = self.client.post(
            "/api/v1/users/me/elder",
            json={"elder_user_id": "elder_1", "nickname": "爸爸"},
            headers=self.headers(self.family_token),
        ).json()["data"]
        self.client.post(
            f"/api/v1/users/me/family/{request['binding_id']}/accept",
            headers=self.headers(self.elder_token),
        )

        detect = self.client.post(
            "/api/v1/detect/text",
            json={"text": "免费领取保健品，治疗高血压，限时抢购"},
            headers=self.headers(self.elder_token),
        )
        self.assertEqual(detect.status_code, 200, detect.text)
        record_id = detect.json()["data"]["record_id"]
        self.assertEqual(detect.json()["data"]["title"], "推销保健品")

        pending = self.client.get(
            "/api/v1/family/pending",
            headers=self.headers(self.family_token),
        ).json()["data"]["records"]
        self.assertEqual([record["record_id"] for record in pending], [record_id])

        feedback = self.client.post(
            "/api/v1/feedback",
            json={"record_id": record_id, "decision": "reject", "comment": "先别买"},
            headers=self.headers(self.family_token),
        )
        self.assertEqual(feedback.status_code, 200, feedback.text)

        unread = self.client.get(
            "/api/v1/notifications",
            headers=self.headers(self.elder_token),
        ).json()["data"]["notifications"]
        self.assertTrue(any(item["kind"] == "family_feedback" for item in unread))

        history = self.client.get(
            "/api/v1/history",
            headers=self.headers(self.elder_token),
        ).json()["data"]["records"]
        self.assertEqual(history[0]["family_feedback"], "reject")
        self.assertEqual(history[0]["title"], "推销保健品")

    def test_unbind_notifies_the_other_side(self) -> None:
        request = self.client.post(
            "/api/v1/users/me/family",
            json={"family_user_id": "family_1", "nickname": "女儿"},
            headers=self.headers(self.elder_token),
        ).json()["data"]
        self.client.post(
            f"/api/v1/users/me/family/{request['binding_id']}/accept",
            headers=self.headers(self.family_token),
        )
        removed = self.client.delete(
            f"/api/v1/users/me/family/{request['binding_id']}",
            headers=self.headers(self.elder_token),
        )
        self.assertEqual(removed.status_code, 200, removed.text)
        notifications = self.client.get(
            "/api/v1/notifications",
            headers=self.headers(self.family_token),
        ).json()["data"]["notifications"]
        self.assertTrue(any(item["kind"] == "bind_cancelled" for item in notifications))

    def test_admin_kind_change_and_password_reset_flow(self) -> None:
        binding = self.client.post(
            "/api/v1/users/me/elder",
            json={"elder_user_id": "elder_1", "nickname": "爸爸"},
            headers=self.headers(self.family_token),
        ).json()["data"]
        self.client.post(
            f"/api/v1/users/me/family/{binding['binding_id']}/accept",
            headers=self.headers(self.elder_token),
        )

        changed = self.client.patch(
            "/api/v1/admin/users/elder_1",
            json={"kind": "family"},
        )
        self.assertEqual(changed.status_code, 200, changed.text)
        self.assertEqual(changed.json()["data"]["kind"], "family")
        self.assertIn(binding["binding_id"], changed.json()["data"]["cancelled_bindings"])
        family_login = self.client.post("/api/v1/users/login", json={
            "user_id": "elder_1",
            "password": "1234",
            "kind": "family",
        })
        self.assertEqual(family_login.status_code, 200, family_login.text)

        requested = self.client.post("/api/v1/password-reset/request", json={
            "user_id": "elder_1",
            "nickname": "elder_1",
            "kind": "family",
        })
        self.assertEqual(requested.status_code, 200, requested.text)
        request_id = requested.json()["data"]["request_id"]
        pending = self.client.get("/api/v1/admin/password-resets").json()["data"]["requests"]
        self.assertTrue(any(item["request_id"] == request_id for item in pending))
        reset = self.client.post(f"/api/v1/admin/password-resets/{request_id}/reset")
        self.assertEqual(reset.status_code, 200, reset.text)
        status = self.client.get(f"/api/v1/password-reset/status/{request_id}")
        self.assertEqual(status.json()["data"]["status"], "completed")
        self.assertEqual(status.json()["data"]["message"], "密码已重置为0000")
        relogin = self.client.post("/api/v1/users/login", json={
            "user_id": "elder_1",
            "password": "0000",
            "kind": "family",
        })
        self.assertEqual(relogin.status_code, 200, relogin.text)

    def test_feedback_update_does_not_create_duplicate_notification(self) -> None:
        binding = self.client.post(
            "/api/v1/users/me/family",
            json={"family_user_id": "family_1", "nickname": "女儿"},
            headers=self.headers(self.elder_token),
        ).json()["data"]
        self.client.post(
            f"/api/v1/users/me/family/{binding['binding_id']}/accept",
            headers=self.headers(self.family_token),
        )
        record = self.client.post(
            "/api/v1/detect/text",
            json={"text": "保健品限时促销"},
            headers=self.headers(self.elder_token),
        ).json()["data"]
        first = self.client.post(
            "/api/v1/feedback",
            json={"record_id": record["record_id"], "decision": "reject", "comment": "先别买"},
            headers=self.headers(self.family_token),
        )
        second = self.client.post(
            "/api/v1/feedback",
            json={"record_id": record["record_id"], "decision": "approve", "comment": "可以买"},
            headers=self.headers(self.family_token),
        )
        self.assertFalse(first.json()["data"]["updated"])
        self.assertTrue(second.json()["data"]["updated"])
        notifications = self.client.get(
            "/api/v1/notifications",
            headers=self.headers(self.elder_token),
        ).json()["data"]["notifications"]
        feedback_notifications = [
            item for item in notifications
            if item["kind"] == "family_feedback"
            and item["payload"].get("record_id") == record["record_id"]
        ]
        self.assertEqual(len(feedback_notifications), 1)


if __name__ == "__main__":
    unittest.main()
