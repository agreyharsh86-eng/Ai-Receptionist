"""Security, RBAC, User-Level Data Isolation (IDOR), Cookie/CSRF & WebSocket Auth Tests."""

import asyncio
import unittest
from datetime import date, timedelta
from fastapi.testclient import TestClient

import app.config as config
from app.main import app
from app.database_mongo import upsert_user_on_login, save_call_log
from app.services.auth_service import create_access_token
from datetime import datetime, timezone


class TestSecurityAndIsolation(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        # Ensure ADMIN_EMAILS includes our test admin only
        config.ADMIN_EMAILS.add("admin.owner@hrenterprises.com")

        async def setup_users():
            # First user registered is a normal patient (must NOT become admin!)
            user_a = await upsert_user_on_login("usera.privacy@gmail.com", "email", "User Alpha")
            user_b = await upsert_user_on_login("userb.privacy@gmail.com", "email", "User Beta")
            admin = await upsert_user_on_login("admin.owner@hrenterprises.com", "email", "Clinic Admin")
            return user_a, user_b, admin

        cls.user_a, cls.user_b, cls.admin = asyncio.run(setup_users())
        cls.token_a = create_access_token(cls.user_a)
        cls.token_b = create_access_token(cls.user_b)
        cls.token_admin = create_access_token(cls.admin)

        cls.headers_a = {"Authorization": f"Bearer {cls.token_a}"}
        cls.headers_b = {"Authorization": f"Bearer {cls.token_b}"}
        cls.headers_admin = {"Authorization": f"Bearer {cls.token_admin}"}

    def test_01_first_user_is_not_auto_admin(self):
        self.assertEqual(self.user_a.get("role"), "patient")
        self.assertEqual(self.user_b.get("role"), "patient")
        self.assertEqual(self.admin.get("role"), "admin")

    def test_02_unauthenticated_requests_and_guest_browsing(self):
        # Guest browsing endpoints must work without login
        self.assertEqual(self.client.get("/api/doctors").status_code, 200)
        self.assertEqual(self.client.get("/api/company").status_code, 200)
        guest_stats = self.client.get("/api/stats")
        self.assertEqual(guest_stats.status_code, 200)
        self.assertEqual(guest_stats.json()["total_appointments"], 0)

        # Unauthenticated booking must be rejected by backend (401)
        unauth_book = self.client.post(
            "/api/appointments",
            json={
                "visitor_name": "Guest Intruder",
                "contact_info": "guest@example.com",
                "staff_or_department": "Dr. Arun Prakash Sharma",
                "date": (date.today() + timedelta(days=5)).isoformat(),
                "time_slot": "10:00 AM",
            },
        )
        self.assertEqual(unauth_book.status_code, 401)

        for method, path in [
            ("GET", "/api/appointments"),
            ("GET", "/api/patients"),
            ("GET", "/api/messages"),
            ("GET", "/api/call-logs"),
            ("GET", "/api/analytics"),
            ("GET", "/api/admin/users"),
            ("GET", "/api/admin/overview"),
        ]:
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 401, f"{method} {path} should require auth")

    def test_03_user_a_vs_user_b_profile_isolation(self):
        res_a = self.client.get("/api/auth/me", headers=self.headers_a)
        res_b = self.client.get("/api/auth/me", headers=self.headers_b)
        self.assertEqual(res_a.status_code, 200)
        self.assertEqual(res_b.status_code, 200)
        self.assertEqual(res_a.json()["user"]["email"], "usera.privacy@gmail.com")
        self.assertEqual(res_b.json()["user"]["email"], "userb.privacy@gmail.com")
        self.assertNotEqual(res_a.json()["user"]["_id"], res_b.json()["user"]["_id"])

    def test_04_appointment_isolation_and_idor_prevention(self):
        target_date = (date.today() + timedelta(days=12)).isoformat()
        # User A creates an appointment
        res_create_a = self.client.post(
            "/api/appointments",
            headers=self.headers_a,
            json={
                "visitor_name": "User Alpha",
                "contact_info": "usera.privacy@gmail.com",
                "staff_or_department": "Dr. Arun Prakash Sharma",
                "date": target_date,
                "time_slot": "09:00 AM",
                "purpose": "Private Consultation A",
            },
        )
        self.assertEqual(res_create_a.status_code, 200)
        appt_a_id = str(res_create_a.json()["appointment_id"])

        # User B creates an appointment
        res_create_b = self.client.post(
            "/api/appointments",
            headers=self.headers_b,
            json={
                "visitor_name": "User Beta",
                "contact_info": "userb.privacy@gmail.com",
                "staff_or_department": "Dr. Priyanka Venkatesh",
                "date": target_date,
                "time_slot": "10:00 AM",
                "purpose": "Private Consultation B",
            },
        )
        self.assertEqual(res_create_b.status_code, 200)
        appt_b_id = str(res_create_b.json()["appointment_id"])

        # User A lists appointments -> must NOT see User B's appointment
        list_a = self.client.get("/api/appointments", headers=self.headers_a).json()
        ids_a = {str(a.get("id") or a.get("_id")) for a in list_a}
        self.assertIn(appt_a_id, ids_a)
        self.assertNotIn(appt_b_id, ids_a)

        # User A lists patients -> must NOT see User Beta
        patients_a = self.client.get("/api/patients", headers=self.headers_a).json()
        self.assertFalse(any(p.get("name") == "User Beta" for p in patients_a))

        # User A tries to modify or cancel User B's appointment (IDOR) -> 403 Forbidden
        patch_idor = self.client.patch(
            f"/api/appointments/{appt_b_id}/status",
            headers=self.headers_a,
            json={"status": "Cancelled"},
        )
        self.assertEqual(patch_idor.status_code, 403)

        del_idor = self.client.delete(f"/api/appointments/{appt_b_id}", headers=self.headers_a)
        self.assertEqual(del_idor.status_code, 403)

        # Cleanup by owners
        self.assertEqual(self.client.delete(f"/api/appointments/{appt_a_id}", headers=self.headers_a).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/appointments/{appt_b_id}", headers=self.headers_b).status_code, 200)

    def test_05_message_and_call_log_isolation(self):
        # User B leaves a private message
        res_msg = self.client.post(
            "/api/messages",
            headers=self.headers_b,
            json={
                "caller_name": "User Beta",
                "contact_info": "userb.privacy@gmail.com",
                "recipient_name": "Priya Nair",
                "message": "Confidential message from B",
                "urgency": "Normal",
            },
        )
        self.assertEqual(res_msg.status_code, 200)
        msg_b_id = str(res_msg.json()["message_id"])

        # User A cannot see or modify User B's message
        msgs_a = self.client.get("/api/messages", headers=self.headers_a).json()
        self.assertFalse(any(str(m.get("id") or m.get("_id")) == msg_b_id for m in msgs_a))
        self.assertEqual(self.client.patch(f"/api/messages/{msg_b_id}/read", headers=self.headers_a).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/messages/{msg_b_id}", headers=self.headers_a).status_code, 403)

        # Call log isolation
        asyncio.run(save_call_log(
            session_id="sec-test-call-b",
            caller_identifier="User Beta",
            started_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            duration_seconds=30,
            summary="User B private call",
            full_transcript="Secret B",
            actions_taken="[]",
            user_id=str(self.user_b["_id"]),
        ))
        calls_a = self.client.get("/api/call-logs", headers=self.headers_a).json()
        self.assertFalse(any(c.get("session_id") == "sec-test-call-b" for c in calls_a))

    def test_06_admin_routes_blocked_for_normal_users_and_allowed_for_admin(self):
        # Normal user blocked from admin routes
        self.assertEqual(self.client.get("/api/admin/users", headers=self.headers_a).status_code, 403)
        self.assertEqual(self.client.get("/api/admin/overview", headers=self.headers_a).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/doctors",
                headers=self.headers_a,
                json={"name": "Fake Doc", "specialization": "Test", "department": "Test", "qualification": "MD"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/config/key", headers=self.headers_a, json={"api_key": "evil_key_12345"}).status_code,
            403,
        )

        # Admin allowed
        res_users = self.client.get("/api/admin/users", headers=self.headers_admin)
        self.assertEqual(res_users.status_code, 200)
        emails = {u.get("email") for u in res_users.json()["users"]}
        self.assertIn("usera.privacy@gmail.com", emails)
        self.assertIn("userb.privacy@gmail.com", emails)

        res_overview = self.client.get("/api/admin/overview", headers=self.headers_admin)
        self.assertEqual(res_overview.status_code, 200)

    def test_07_httponly_cookie_and_csrf_protection(self):
        cookie_client = TestClient(app)
        from unittest.mock import patch, AsyncMock
        with patch("app.api.auth_routes.generate_otp", return_value="123456"), \
             patch("app.api.auth_routes.deliver_otp", new=AsyncMock(return_value={"delivered": True, "provider": "mock"})):
            res_send = cookie_client.post("/api/auth/send-otp", json={"identifier": "cookie.user@gmail.com", "channel": "email"})
            self.assertEqual(res_send.status_code, 200)
        res_verify = cookie_client.post(
            "/api/auth/verify-otp",
            json={"identifier": "cookie.user@gmail.com", "otp": "123456", "name": "Cookie User"},
        )
        self.assertEqual(res_verify.status_code, 200)
        self.assertIn(config.SESSION_COOKIE_NAME, res_verify.cookies)
        self.assertIn(config.CSRF_COOKIE_NAME, res_verify.cookies)
        csrf_val = res_verify.cookies.get(config.CSRF_COOKIE_NAME)

        # Cookie-authenticated GET works without CSRF header
        self.assertEqual(cookie_client.get("/api/auth/me").status_code, 200)

        # Cookie-authenticated PATCH without X-CSRF-Token is blocked (403)
        self.assertEqual(cookie_client.patch("/api/auth/me", json={"name": "Hack"}).status_code, 403)

        # Cookie-authenticated PATCH with valid X-CSRF-Token succeeds (200)
        res_ok = cookie_client.patch(
            "/api/auth/me",
            headers={"X-CSRF-Token": csrf_val},
            json={"name": "Verified Cookie User"},
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.json()["user"]["name"], "Verified Cookie User")

    def test_08_websocket_requires_authentication(self):
        with self.assertRaises(Exception):
            with self.client.websocket_connect("/ws/live") as ws:
                ws.receive_text()

    def test_09_custom_domain_cors_and_trusted_hosts(self):
        from unittest.mock import patch
        import os

        # 1. Default free Render subdomain via RENDER_EXTERNAL_URL
        with patch.dict(os.environ, {
            "APP_ENV": "production",
            "RENDER_EXTERNAL_URL": "https://ai-receptionist.onrender.com",
        }):
            origins = config.get_allowed_origins()
            hosts = config.get_allowed_hosts()
            self.assertIn("https://ai-receptionist.onrender.com", origins)
            self.assertIn("*.onrender.com", hosts)

        # 2. Optional CUSTOM_DOMAIN support
        with patch.object(config, "CUSTOM_DOMAIN", "jackaireceptionist.in"):
            with patch.dict(os.environ, {"APP_ENV": "production"}):
                origins = config.get_allowed_origins()
                hosts = config.get_allowed_hosts()
                self.assertIn("https://jackaireceptionist.in", origins)
                self.assertIn("https://www.jackaireceptionist.in", origins)
                self.assertIn("jackaireceptionist.in", hosts)
                self.assertIn("www.jackaireceptionist.in", hosts)


if __name__ == "__main__":
    unittest.main()
