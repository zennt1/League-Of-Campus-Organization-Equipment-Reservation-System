
import json
import os
import tempfile
import unittest
from datetime import date, datetime, timedelta

import config
from exceptions import (
    InvalidTransitionError,
    OutOfStockError,
    ValidationError,
)


class ReservationRegression(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original_data_dir = config.DATA_DIR
        config.DATA_DIR = self.tmp.name

        self.borrow_date = (
            date.today() + timedelta(days=1)
        ).isoformat()
        self.return_date = self.borrow_date

        users = []

        for user_id in range(1, 5):
            users.append({
                "id": user_id,
                "name": f"Test Student {user_id}",
                "email": f"student{user_id}@example.com",
                "password_hash": "test-hash",
                "role": "student",
                "section": "Test Section",
                "warned": False,
                "warning_comment": "",
                "blocked": False,
                "student_id": f"TEST00{user_id}",
                "created_on": "",
                "photo": "",
                "position": "",
                "phone": "",
                "reliability_streak": 0,
                "security_question": "",
                "security_answer_hash": "",
            })

        equipment = [
            {
                "id": 1,
                "name": "Projector",
                "category": "Display",
                "total": 5,
                "available": 5,
                "condition": "Good",
                "price": 1000,
                "icon": "projector",
                "damaged": 0,
            }
        ]

        for filename, rows in (
            ("users.json", users),
            ("equipment.json", equipment),
            ("reservations.json", []),
            ("waitlists.json", []),
            ("penalties.json", []),
        ):
            with open(
                os.path.join(self.tmp.name, filename),
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(rows, file)

        from app import create_app

        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.service = self.app.config["SERVICE"]

    def tearDown(self):
        config.DATA_DIR = self.original_data_dir
        self.tmp.cleanup()

    def reserve(self, quantity=1):
        self.service.reserve(
            user_id=1,
            equipment_id=1,
            quantity=quantity,
            borrow_date=self.borrow_date,
            slot="08:00",
            return_date=self.return_date,
        )
        return self.service._res.all()[-1]["id"]

    def available_stock(self):
        return self.service._eq.get(1)["available"]

    def set_available_stock(self, quantity):
        item = self.service._eq.get(1)
        item["available"] = quantity
        self.service._eq.update(1, item)

    def add_waitlist_entry(
        self,
        user_id,
        status="waiting",
        created_at="2026-01-01T08:00:00",
        offer_expires_at="",
    ):
        return self.service._waitlists.add({
            "user_id": user_id,
            "equipment_id": 1,
            "status": status,
            "created_at": created_at,
            "notified_at": "",
            "offered_at": "",
            "offer_expires_at": offer_expires_at,
        })

    # EXISTING RESERVATION TESTS

    def test_equipment_image_is_preserved_when_equipment_details_change(self):
        self.service.set_equipment_image(1, "equipment_1_test.jpg")
        self.service.update_equipment(1, "Projector Updated", "Display", 5, "Good", 1000)
        item = self.service._eq.get(1)
        self.assertEqual(item["image"], "equipment_1_test.jpg")
        self.assertEqual(item["name"], "Projector Updated")

    def test_reservation_view_includes_equipment_image(self):
        self.service.set_equipment_image(1, "equipment_1_test.jpg")
        self.reserve()
        row = self.service.views(user_id=1)[0]
        self.assertEqual(row["item_image"], "equipment_1_test.jpg")

    def test_reservation_deducts_stock_immediately(self):
        self.reserve(quantity=1)
        self.assertEqual(self.available_stock(), 4)

    def test_rejecting_reservation_restores_stock(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "rejected")

        self.assertEqual(self.available_stock(), 5)

    def test_cancelling_approved_reservation_restores_stock(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "approved")
        self.service.change_status(reservation_id, "cancelled")

        self.assertEqual(self.available_stock(), 5)

    def test_returning_borrowed_equipment_restores_stock(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "approved")
        self.service.change_status(reservation_id, "borrowed")
        self.service.change_status(reservation_id, "returned")

        self.assertEqual(self.available_stock(), 5)

    def test_damaged_equipment_stays_unavailable_until_repaired(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "approved")
        self.service.change_status(reservation_id, "borrowed")
        self.service.change_status(reservation_id, "damaged")

        self.assertEqual(self.available_stock(), 4)

        self.service.repair_equipment(1)

        self.assertEqual(self.available_stock(), 5)

    def test_lost_equipment_reduces_total_stock(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "approved")
        self.service.change_status(reservation_id, "borrowed")
        self.service.change_status(reservation_id, "lost")

        item = self.service._eq.get(1)

        self.assertEqual(item["total"], 4)
        self.assertEqual(item["available"], 4)

    def test_reservation_cannot_be_cancelled_twice(self):
        reservation_id = self.reserve(quantity=1)

        self.service.change_status(reservation_id, "cancelled")

        with self.assertRaises(InvalidTransitionError):
            self.service.change_status(reservation_id, "cancelled")

        self.assertEqual(self.available_stock(), 5)

    def test_reservation_rejects_quantity_above_available_stock(self):
        self.set_available_stock(1)

        with self.assertRaises(OutOfStockError):
            self.reserve(quantity=2)

        self.assertEqual(self.available_stock(), 1)
        self.assertEqual(self.service._res.all(), [])

    # STRICT DATE VALIDATION TESTS

    def test_reservation_rejects_pickup_year_with_more_than_four_digits(self):
        with self.assertRaises(ValidationError):
            self.service.reserve(
                user_id=1,
                equipment_id=1,
                quantity=1,
                borrow_date="12345-01-02",
                slot="08:00",
                return_date=self.return_date,
            )

        self.assertEqual(self.available_stock(), 5)
        self.assertEqual(self.service._res.all(), [])

    def test_reservation_rejects_return_year_with_more_than_four_digits(self):
        with self.assertRaises(ValidationError):
            self.service.reserve(
                user_id=1,
                equipment_id=1,
                quantity=1,
                borrow_date=self.borrow_date,
                slot="08:00",
                return_date="12345-01-02",
            )

        self.assertEqual(self.available_stock(), 5)
        self.assertEqual(self.service._res.all(), [])

    def test_appointment_rejects_year_with_more_than_four_digits(self):
        with self.assertRaises(ValidationError):
            self.service.book_appointment(1, "12345-01-02", "08:00")

        self.assertIsNone(self.service.next_appointment(1))

    # PRIORITY WAITLIST TESTS

    def test_oldest_waitlisted_student_receives_offer(self):
        self.set_available_stock(1)

        self.add_waitlist_entry(
            user_id=2,
            created_at="2026-01-01T08:00:00",
        )

        self.add_waitlist_entry(
            user_id=3,
            created_at="2026-01-02T08:00:00",
        )

        self.service._process_waitlist(1)

        rows = self.service._waitlists.all()

        student_2 = next(row for row in rows if row["user_id"] == 2)
        student_3 = next(row for row in rows if row["user_id"] == 3)

        self.assertEqual(student_2["status"], "offered")
        self.assertEqual(student_3["status"], "waiting")
        self.assertTrue(student_2["offer_expires_at"])

    def test_active_offer_blocks_other_students(self):
        self.set_available_stock(1)

        expiry = (
            datetime.now() + timedelta(hours=24)
        ).isoformat(timespec="seconds")

        self.add_waitlist_entry(
            user_id=2,
            status="offered",
            offer_expires_at=expiry,
        )

        with self.assertRaises(ValidationError):
            self.service.reserve(
                user_id=1,
                equipment_id=1,
                quantity=1,
                borrow_date=self.borrow_date,
                slot="08:00",
                return_date=self.return_date,
            )

        self.assertEqual(self.available_stock(), 1)

    def test_successful_reservation_fulfills_priority_offer(self):
        self.set_available_stock(1)

        expiry = (
            datetime.now() + timedelta(hours=24)
        ).isoformat(timespec="seconds")

        self.add_waitlist_entry(
            user_id=2,
            status="offered",
            offer_expires_at=expiry,
        )

        self.service.reserve(
            user_id=2,
            equipment_id=1,
            quantity=1,
            borrow_date=self.borrow_date,
            slot="08:00",
            return_date=self.return_date,
        )

        rows = self.service._waitlists.all()
        offer = next(row for row in rows if row["user_id"] == 2)

        self.assertEqual(offer["status"], "fulfilled")
        self.assertTrue(offer.get("fulfilled_at"))
        self.assertEqual(self.available_stock(), 0)

    def test_expired_offer_moves_to_next_student(self):
        self.set_available_stock(1)

        expired_time = (
            datetime.now() - timedelta(hours=1)
        ).isoformat(timespec="seconds")

        self.add_waitlist_entry(
            user_id=2,
            status="offered",
            offer_expires_at=expired_time,
        )

        self.add_waitlist_entry(
            user_id=3,
            status="waiting",
            created_at="2026-01-02T08:00:00",
        )

        self.service._process_waitlist(1)

        rows = self.service._waitlists.all()

        student_2 = next(row for row in rows if row["user_id"] == 2)
        student_3 = next(row for row in rows if row["user_id"] == 3)

        self.assertEqual(student_2["status"], "expired")
        self.assertEqual(student_3["status"], "offered")
        self.assertTrue(student_3["offer_expires_at"])


if __name__ == "__main__":
    unittest.main()
