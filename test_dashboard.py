"""Dashboard regression tests using temporary JSON data only."""
import json
import os
import re
import tempfile
import unittest
from datetime import date, timedelta

import config


class DashboardRegression(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        config.DATA_DIR = self.tmp.name
        today = date.today()
        self.overdue_day = (today - timedelta(days=1)).isoformat()
        self.near_day = (today + timedelta(days=1)).isoformat()
        self.second_day = (today + timedelta(days=2)).isoformat()
        self.later_day = (today + timedelta(days=3)).isoformat()

        users = [
            {"id": 1, "name": "Student Test", "email": "student@test.edu", "password_hash": "unused",
             "role": "student", "student_id": "S-1", "section": "10-A"},
            {"id": 2, "name": "Admin Test", "email": "admin@test.edu", "password_hash": "unused",
             "role": "admin", "position": "Staff"},
            {"id": 3, "name": "Superadmin Test", "email": "superadmin@test.edu", "password_hash": "unused",
             "role": "superadmin", "position": "System"},
        ]
        equipment = [
            {"id": 1, "name": "Projector", "category": "Display", "total": 5,
             "available": 1, "condition": "Good", "price": 100, "icon": "📽️", "damaged": 0}
        ]
        reservations = []
        for rid, due in enumerate((self.later_day, self.overdue_day, self.second_day, self.near_day), start=1):
            reservations.append({
                "id": rid, "user_id": 1, "equipment_id": 1, "quantity": 1,
                "slot": "08:00", "borrow_date": today.isoformat(), "return_by": due,
                "status": "borrowed", "note": "", "extended": False,
                "created_at": today.isoformat(), "marked_overdue": False,
                "checked_out_at": "", "returned_at": "", "late_fine": 0,
            })

        for filename, rows in (("users.json", users), ("equipment.json", equipment),
                               ("reservations.json", reservations)):
            with open(os.path.join(self.tmp.name, filename), "w", encoding="utf-8") as f:
                json.dump(rows, f)

        from app import create_app
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def sign_in_as(self, role, uid):
        with self.client.session_transaction() as sess:
            sess["uid"] = uid
            sess["role"] = role
            sess["name"] = {"student": "Student Test", "admin": "Admin Test", "superadmin": "Superadmin Test"}[role]

    def test_student_due_soon_shows_nearest_non_overdue_returns(self):
        self.sign_in_as("student", 1)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        start = html.index('<h2>Due soon</h2>')
        end = html.index('</section>', start)
        due_panel = html[start:end]
        self.assertLess(due_panel.index(self.near_day), due_panel.index(self.second_day))
        self.assertNotIn(self.overdue_day, due_panel)
        self.assertNotIn(self.later_day, due_panel)

    def test_admin_live_count_is_labeled_as_current_items_out(self):
        self.sign_in_as("admin", 2)
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Items currently out", response.data)
        self.assertNotIn(b"Items out today", response.data)

        live = self.client.get("/admin/api/live")
        self.assertEqual(live.status_code, 200)
        self.assertEqual(live.get_json()["stats"]["borrowed"], 4)


    def test_student_dashboard_has_recent_activity_and_calendar_without_graphs(self):
        self.sign_in_as("student", 1)
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)
        html = response.get_data(as_text=True)
        self.assertIn(b"Recent reservation activity", response.data)
        self.assertIn(b"Your calendar", response.data)
        self.assertNotIn(b"Monthly reservation trends", response.data)

    def test_admin_dashboard_has_real_graph_sections_and_pending_details(self):
        self.sign_in_as("admin", 2)
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Pending reservation requests", response.data)
        self.assertIn(b"Reservation status distribution", response.data)
        self.assertIn(b"Monthly reservation trends", response.data)
        self.assertIn(b"Equipment availability", response.data)
        self.assertIn(b'data-chart-type="pie"', response.data)
        self.assertIn(b'data-chart-type="line"', response.data)
        self.assertIn(b"Reservation status distribution", response.data)

    def test_superadmin_dashboard_is_separate_and_system_wide(self):
        self.sign_in_as("superadmin", 3)
        response = self.client.get("/admin/superadmin/dashboard")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"System Control Center", response.data)
        self.assertIn(b"Student accounts", response.data)
        self.assertIn(b"Equipment condition overview", response.data)
        self.assertIn(b'Physical units grouped by equipment condition', response.data)
        # Parse the chart's JSON payload instead of depending on Jinja's
        # whitespace formatting (tojson may emit either compact or spaced JSON).
        condition_chart = re.search(
            rb"<h2>Equipment condition overview</h2>.*?data-chart-data='([^']+)'",
            response.data,
            re.DOTALL,
        )
        self.assertIsNotNone(condition_chart)
        condition_data = json.loads(condition_chart.group(1))
        self.assertEqual(condition_data["labels"], ["Good"])
        self.assertEqual(condition_data["values"], [5])
        self.assertIn(b'data-chart-type="pie"', response.data)
        self.assertIn(b'data-chart-type="line"', response.data)
        self.assertIn(b"System calendar", response.data)
        self.assertIn(b"4", response.data)  # four active borrowed reservations in the fixture
        self.assertEqual(self.client.get("/admin/superadmin/api/live").status_code, 200)

    def test_base_includes_styled_confirmation_dialog_and_calendar_time_only(self):
        self.sign_in_as("admin", 2)
        response = self.client.get("/admin/equipment")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="action-confirm-dialog"', response.data)
        self.assertIn(b'data-confirm-accept', response.data)
        self.assertIn(b'data-confirm="Are you sure you want to delete', response.data)
        self.assertIn(b'id="cal-time"', self.client.get("/admin/dashboard").data)

        app_js = os.path.join(config.BASE_DIR, "static", "js", "app.js")
        with open(app_js, encoding="utf-8") as source:
            self.assertNotIn("confirm(", source.read())

    def test_live_api_requires_a_session(self):
        response = self.client.get("/api/live")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/login")


if __name__ == "__main__":
    unittest.main()
