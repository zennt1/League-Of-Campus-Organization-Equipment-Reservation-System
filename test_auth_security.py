"""Authentication regression tests; use a temporary data folder and never touch real JSON data."""
import json
import os
import tempfile
import unittest

from werkzeug.security import generate_password_hash as h

import config
from services.security_service import norm_answer

Q = "What was the name of your first pet?"


class AuthSecurity(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        config.DATA_DIR = self.tmp.name
        users = [
            {"id": 1, "name": "Staff", "email": "admin@lco.edu", "password_hash": h("admin123"), "role": "admin"},
            {"id": 2, "name": "Student", "email": "student@lco.edu", "password_hash": h("student123"),
             "role": "student", "student_id": "2024-0001", "section": "10-A",
             "security_question": Q, "security_answer_hash": h(norm_answer("Bantay"))},
            {"id": 3, "name": "Super Admin", "email": "root@lco.edu", "password_hash": h("root123"),
             "role": "superadmin"},
        ]
        with open(os.path.join(self.tmp.name, "users.json"), "w", encoding="utf-8") as f:
            json.dump(users, f)
        from app import create_app
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.c = self.app.test_client()
        self.guard = self.app.config["GUARD"]

    def tearDown(self):
        self.tmp.cleanup()

    def login(self, uid, pw):
        return self.c.post("/login", data={"email": uid, "password": pw}, follow_redirects=False)

    def test_unified_login_redirects_by_actual_role(self):
        self.assertEqual(self.login("2024-0001", "student123").headers["Location"], "/dashboard")
        self.c.post("/logout")
        self.assertEqual(self.login("admin@lco.edu", "admin123").headers["Location"], "/admin/dashboard")
        self.c.post("/logout")
        self.assertEqual(self.login("root@lco.edu", "root123").headers["Location"], "/admin/admins")

    def test_wrong_role_is_not_selected_by_login_url(self):
        # The old staff URL is only a compatibility redirect, not a second login flow.
        response = self.c.get("/admin/login")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")

    def test_shared_session_cookie_and_role_aware_home(self):
        response = self.login("admin@lco.edu", "admin123")
        cookie_headers = response.headers.getlist("Set-Cookie")
        self.assertTrue(any(header.startswith("session=") for header in cookie_headers))
        self.assertFalse(any("lco_admin_session" in header or "lco_student_session" in header
                             for header in cookie_headers))
        self.assertEqual(self.c.get("/").headers["Location"], "/admin/dashboard")

    def test_login_page_has_no_math_captcha_or_staff_login(self):
        html = self.c.get("/login").get_data(as_text=True)
        self.assertNotIn("Security check", html)
        self.assertNotIn("Staff login", html)
        self.assertIn("Student ID or school email", html)

    def test_failed_login_lockout_still_works_without_captcha(self):
        for _ in range(5):
            response = self.login("2024-0001", "wrong")
        self.assertIn("Try again in", response.get_data(as_text=True))
        locked = self.login("2024-0001", "student123")
        self.assertEqual(locked.status_code, 200)
        self.assertIn("Too many failed attempts", locked.get_data(as_text=True))

    def test_lock_doubles_and_success_resets(self):
        key = "login:2024-0001"
        for _ in range(5):
            self.guard.fail(key)
        self.assertTrue(175 <= self.guard.wait(key) <= 180)
        from datetime import datetime, timedelta
        row = self.guard._row(key)
        row["locked_until"] = (datetime.now() - timedelta(seconds=1)).isoformat()
        self.guard._save(row)
        for _ in range(5):
            self.guard.fail(key)
        self.assertTrue(355 <= self.guard.wait(key) <= 360)
        self.guard.succeed(key)
        self.assertEqual(self.guard.wait(key), 0)

    def test_signup_works_without_captcha(self):
        form = {
            "student_id": "2024-0099", "name": "New Kid", "email": "new@csucc.edu.ph",
            "section": "9-A", "password": "Passw0rdOK", "confirm": "Passw0rdOK",
            "security_question": Q, "security_answer": "Rex",
        }
        response = self.c.post("/signup", data=form)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.login("2024-0099", "Passw0rdOK").status_code, 302)

    def test_password_reset_works_without_captcha_and_keeps_security_question(self):
        form = {
            "student_id": "2024-0001", "email": "student@lco.edu",
            "security_question": Q, "security_answer": "  bantay ",
            "new_password": "NewPass123", "confirm": "NewPass123",
        }
        self.assertEqual(self.c.post("/forgot-password", data=form).status_code, 302)
        self.assertEqual(self.login("2024-0001", "NewPass123").status_code, 302)

    def test_role_protection_and_shared_logout(self):
        self.login("2024-0001", "student123")
        self.assertEqual(self.c.get("/admin/dashboard").status_code, 302)
        self.assertEqual(self.c.post("/logout").headers["Location"], "/login")
        self.assertEqual(self.c.get("/dashboard").status_code, 302)

    def test_favicon_and_logo(self):
        for path in ("/login", "/signup", "/forgot-password"):
            self.assertIn("favicon-32.png", self.c.get(path).get_data(as_text=True))
        self.assertEqual(self.c.get("/favicon.ico").status_code, 301)


if __name__ == "__main__":
    unittest.main()
