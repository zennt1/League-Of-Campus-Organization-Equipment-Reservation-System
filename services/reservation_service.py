"""Business rules live here, not in the routes."""
from collections import Counter
from datetime import date, datetime, timedelta
from werkzeug.security import check_password_hash, generate_password_hash

import config
from exceptions import AuthError, BadCredentialsError, LimitError, OutOfStockError, ValidationError
from .security_service import SECURITY_QUESTIONS, norm_answer
from models import User, Equipment, Reservation
from models.reservation import ACTIVE
from models.tiers import tier_for_streak, tier_ladder
from utils import pretty_time


class ReservationService:
    LIMIT = config.BORROW_LIMIT

    def __init__(self, users, equipment, reservations, settings, penalties, appointments, waitlists=None):
        self._users, self._eq, self._res = users, equipment, reservations
        self._settings, self._penalties, self._appointments = settings, penalties, appointments
        self._waitlists = waitlists

    # ---------- accounts
    def login(self, email, password):
        """Authenticate credentials and return the account's actual role."""
        login_id = str(email or "").strip().lower()
        for data in self._users.all():
            identifiers = (str(data.get("email", "")).lower(),
                           str(data.get("student_id", "")).lower())
            if login_id and login_id in identifiers and check_password_hash(data["password_hash"], password):
                return User.from_dict(data)
        raise BadCredentialsError("Wrong ID or password.")

    def get_user(self, user_id):
        return User.from_dict(self._users.get(user_id))

    def student_tier(self, user_id):
        user = self.get_user(user_id)
        tier = tier_for_streak(user.reliability_streak)
        data = tier.to_dict()
        data["streak"] = user.reliability_streak
        data["next_tier"] = next((t for t in tier_ladder() if t["minimum_streak"] > user.reliability_streak), None)
        return data

    @staticmethod
    def tier_ladder():
        return tier_ladder()

    def _active_reservation_groups(self, user_id):
        rows = [r for r in self._res.all() if r["user_id"] == user_id and r["status"] in ACTIVE]
        return {r.get("kit_id") or f"reservation-{r['id']}" for r in rows}

    def _save_streak(self, user_id, returned_on_time):
        user = self.get_user(user_id)
        user.reliability_streak = user.reliability_streak + 1 if returned_on_time else 0
        self._users.update(user_id, user.to_dict())

    def list_students(self):
        overdue = Counter(v["user_id"] for v in self.views() if v["overdue"])
        students = [User.from_dict(d) for d in self._users.all() if d["role"] == "student"]
        return [{"user": u, "overdue": overdue[u.id], "penalty": self._penalties.outstanding(u.id),
                 "appointment": self._appointments.next_for(u.id)} for u in students]

    def set_user_status(self, user_id, field, value):
        if field != "blocked":
            raise ValidationError("Unknown user setting.")
        user = User.from_dict(self._users.get(user_id))
        setattr(user, field, value)
        if field == "blocked" and value:
            user.warned = False             # a blocked student no longer carries a warning
            user.warning_comment = ""
        self._users.update(user_id, user.to_dict())

    def set_warning(self, user_id, warned, comment=""):
        """A warned student may only reserve 1 item per day until the warning is removed."""
        user = User.from_dict(self._users.get(user_id))
        user.warned = warned
        user.warning_comment = comment if warned else ""
        self._users.update(user_id, user.to_dict())

    def sections(self):
        return sorted({d.get("section") for d in self._users.all() if d["role"] == "student" and d.get("section")})

    # ---------- equipment CRUD
    def list_equipment(self):
        return [Equipment.from_dict(d) for d in self._eq.all()]

    def add_equipment(self, name, category, total, condition="Good", price=0, icon="📦", image=""):
        item = Equipment(0, name, category, total, condition=self._condition(condition), price=self._price(price), icon=icon, image=image)
        return self._eq.add(item.to_dict())["id"]

    def update_equipment(self, equipment_id, name, category, total, condition="Good", price=0, icon="📦", image=None):
        item = Equipment.from_dict(self._eq.get(equipment_id))
        item.name, item.category, item.total = name, category, total
        item.condition = self._condition(condition)
        item.price = self._price(price)
        item.icon = icon  # Legacy compatibility; equipment icons are no longer shown.
        if image is not None:
            item.image = image
        self._eq.update(equipment_id, item.to_dict())
        self._notify_waitlist(equipment_id)

    def set_equipment_image(self, equipment_id, filename):
        item = Equipment.from_dict(self._eq.get(equipment_id))
        old_filename = item.image
        item.image = filename or ""
        self._eq.update(equipment_id, item.to_dict())
        return old_filename

    def delete_equipment(self, equipment_id):
        if any(r["equipment_id"] == equipment_id and r["status"] in ACTIVE for r in self._res.all()):
            raise ValidationError("This item has active reservations.")
        self._eq.delete(equipment_id)

    # ---------- accounts, holds and appointments
    def register_student(self, student_id, name, email, section, password, confirm, question="", answer=""):
        student_id, name, email = student_id.strip(), name.strip(), email.strip().lower()
        if not (student_id and name and email and section.strip()):
            raise ValidationError("Please fill in every field.")
        if "@" not in email:
            raise ValidationError("Enter your school email, for example kean.mocho@gmail.csucc.edu.ph.")
        self._check_password(password, confirm)
        self._check_security(question, answer)
        for data in self._users.all():
            if data["email"] == email or data.get("student_id", "").lower() == student_id.lower():
                raise ValidationError("An account with that student ID or email already exists.")
        user = User(0, name, email, generate_password_hash(password), "student", section.strip(),
                    student_id=student_id, created_on=date.today().isoformat(),
                    security_question=question, security_answer_hash=generate_password_hash(norm_answer(answer)))
        self._users.add(user.to_dict())

    # ---------- passwords and security question (Phase 1)
    @staticmethod
    def _check_password(password, confirm):
        if len(password) < 8:
            raise ValidationError("Your password needs at least 8 characters.")
        if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
            raise ValidationError("Your password needs at least one letter and one number.")
        if password != confirm:
            raise ValidationError("The two passwords don't match.")

    @staticmethod
    def _check_security(question, answer):
        if question not in SECURITY_QUESTIONS:
            raise ValidationError("Choose a security question.")
        if len(norm_answer(answer)) < 2:
            raise ValidationError("Type an answer to your security question.")

    def change_password(self, user_id, current_password, new_password, confirm):
        """Allow any authenticated account role to change its own password."""
        user = self.get_user(user_id)
        if not check_password_hash(user._password_hash, current_password):
            raise AuthError("Your current password is not correct.")
        self._check_password(new_password, confirm)
        if check_password_hash(user._password_hash, new_password):
            raise ValidationError("Your new password must be different from your current password.")
        user.set_password_hash(generate_password_hash(new_password))
        self._users.update(user_id, user.to_dict())

    def reset_password(self, student_id, email, question, answer, new_password, confirm):
        """Students only. Needs student ID + school email + the security question and its answer."""
        self._check_password(new_password, confirm)
        student_id, email = student_id.strip().lower(), email.strip().lower()
        for data in self._users.all():
            if data["role"] == "student" and data.get("student_id", "").lower() == student_id and data["email"] == email:
                stored = data.get("security_answer_hash", "")
                if stored and data.get("security_question") == question and check_password_hash(stored, norm_answer(answer)):
                    data["password_hash"] = generate_password_hash(new_password)
                    self._users.update(data["id"], data)
                    return
                break
        raise BadCredentialsError("Those details don't match our records.")

    def set_security(self, user_id, current_password, question, answer):
        user = self.get_user(user_id)
        if not check_password_hash(user._password_hash, current_password):
            raise AuthError("Your current password is not correct.")
        self._check_security(question, answer)
        user.set_security(question, generate_password_hash(norm_answer(answer)))
        self._users.update(user_id, user.to_dict())

    def on_hold(self, user_id):
        """A student is on hold when blocked or when a damaged/lost item is still unsettled."""
        return self.get_user(user_id).blocked or self._penalties.outstanding(user_id) is not None

    def settle_student(self, user_id):
        self._penalties.settle(user_id)
        self.set_user_status(user_id, "blocked", False)
        self._appointments.mark_done(user_id)

    def book_appointment(self, user_id, day, time):
        self._appointments.book(user_id, day, time)

    def next_appointment(self, user_id):
        return self._appointments.next_for(user_id)

    def set_photo(self, user_id, filename):
        user = self.get_user(user_id)
        user.photo = filename
        self._users.update(user_id, user.to_dict())

    def repair_equipment(self, equipment_id):
        item = Equipment.from_dict(self._eq.get(equipment_id))
        item.repair()
        self._eq.update(equipment_id, item.to_dict())
        self._notify_waitlist(equipment_id)

    # ---------- admin accounts (only the superadmin creates these)
    def register_admin(self, name, email, position, phone, password):
        name, email = name.strip(), email.strip().lower()
        if not (name and email and position.strip()):
            raise ValidationError("Please fill in the name, email and position.")
        if "@" not in email:
            raise ValidationError("Enter a valid email address.")
        if len(password) < 6:
            raise ValidationError("The password needs at least 6 characters.")
        if any(d["email"] == email for d in self._users.all()):
            raise ValidationError("An account with that email already exists.")
        admin = User(0, name, email, generate_password_hash(password), "admin", created_on=date.today().isoformat(),
                     position=position.strip(), phone=phone.strip())
        self._users.add(admin.to_dict())

    def list_admins(self):
        return [User.from_dict(d) for d in self._users.all() if d["role"] == "admin"]

    def update_admin_info(self, user_id, name, position, phone):
        admin = self.get_user(user_id)
        if not name.strip():
            raise ValidationError("Name can't be empty.")
        admin.name, admin.position, admin.phone = name, position, phone
        self._users.update(user_id, admin.to_dict())

    def cancel_overdue(self, reservation_id):
        res = Reservation.from_dict(self._res.get(reservation_id))
        res.cancel_overdue()
        self._res.update(reservation_id, res.to_dict())

    # ---------- live tracker + calendar (the browser asks for this every few seconds)
    def live(self, user_id=None):
        rows = self.views(user_id=user_id)
        count = Counter(r["status"] for r in rows)
        stats = {"pending": count["pending"], "approved": count["approved"], "borrowed": count["borrowed"],
                 "overdue": sum(r["overdue"] for r in rows), "in_stock": sum(e.available for e in self.list_equipment())}
        events = [{"date": r["borrow_date"], "time": pretty_time(r["slot"]), "who": r["student"],
                   "title": f'{r["item"]} × {r["quantity"]}',
                   "status": "overdue" if r["overdue"] else r["status"]}
                  for r in rows if r["status"] not in ("cancelled", "rejected")]
        names = {u["id"]: u["name"] for u in self._users.all()}
        for a in self._appointments.list_all():
            if a["status"] == "scheduled" and user_id in (None, a["user_id"]):
                events.append({"date": a["date"], "time": pretty_time(a["time"]), "who": names.get(a["user_id"], ""),
                               "title": "🏢 Office visit", "status": "appointment"})
        return {"stats": stats, "events": events, "now": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    # ---------- borrowing times (staff decide which hours are open)
    def _closed_hours(self):
        rows = self._settings.all()
        return rows[0]["unavailable"] if rows else []

    def time_slots(self):
        closed = self._closed_hours()
        return [{"value": h, "label": pretty_time(h), "period": "AM" if int(h[:2]) < 12 else "PM",
                 "open": h not in closed} for h in config.HOURS]

    def set_open_hours(self, open_hours):
        data = {"unavailable": [h for h in config.HOURS if h not in open_hours]}
        rows = self._settings.all()
        self._settings.update(rows[0]["id"], data) if rows else self._settings.add(data)

    def _check_time(self, slot, day):
        if slot not in config.HOURS:
            raise ValidationError("Choose a pick-up time.")
        if slot in self._closed_hours():
            raise ValidationError(f"{pretty_time(slot)} isn't available for borrowing. Please pick another time.")
        if day == date.today() and slot <= datetime.now().strftime("%H:%M"):
            raise ValidationError("That time has already passed today.")

    # ---------- reservations
    def _validate_borrowing(self, user_id, borrow_date, slot, return_date="", item_count=1):
        user = self.get_user(user_id)
        if user.blocked:
            raise AuthError("Your account is blocked. Please see the LCO staff.")
        start = self._parse_date(borrow_date, "pick-up date")
        end = self._parse_date(return_date, "return date") if return_date else start
        tier = tier_for_streak(user.reliability_streak)
        if start < date.today():
            raise ValidationError("Pick-up date can't be in the past.")
        if (start - date.today()).days > tier.advance_booking_days():
            raise ValidationError(f"Your {tier.name} tier allows booking only {tier.advance_booking_days()} days ahead.")
        if end < start:
            raise ValidationError("Return date can't be before the pick-up date.")
        if (end - start).days > tier.max_borrow_days():
            raise ValidationError(f"Your {tier.name} tier allows a maximum borrowing period of {tier.max_borrow_days()} day(s).")
        self._check_time(slot, start)
        if any(r["overdue"] for r in self.views(user_id=user_id)):
            raise LimitError("You have an overdue item. Please return it before borrowing again.")
        if self._penalties.outstanding(user_id):
            raise LimitError("Please settle your damaged or lost item before borrowing again.")
        same_day = sum(int(r.get("quantity", 1)) for r in self._res.all()
                       if r["user_id"] == user_id and r["borrow_date"] == start.isoformat()
                       and r["status"] in ACTIVE)
        daily_limit = 1 if user.warned else 2
        if same_day + item_count > daily_limit:
            message = ("You have a warning from staff, so you can only borrow 1 item per day."
                       if user.warned else "You may borrow a maximum of 2 items per day.")
            raise LimitError(message)
        held = len(self._active_reservation_groups(user_id))
        if held + 1 > tier.max_reservations():
            raise LimitError(f"Your {tier.name} tier allows {tier.max_reservations()} active reservation(s) at a time.")
        return user, start, end, tier

   
    def reserve(self, user_id, equipment_id, quantity, borrow_date, slot, return_date=""):
        qty = self._positive_int(quantity)

        # Expire old offers and issue new offers before checking stock.
        self._process_waitlist(equipment_id)

        active_offers = [
            w for w in (self._waitlists.all() if self._waitlists else [])
            if w.get("equipment_id") == equipment_id
            and w.get("status") == "offered"
        ]

        # If priority offers exist, only students holding an offer may reserve.
        if active_offers:
            my_offers = [
                w for w in active_offers
                if w.get("user_id") == user_id
            ]

            if not my_offers:
                raise ValidationError(
                    "This equipment is currently reserved for students on the priority waitlist."
                )

            if qty > len(my_offers):
                raise ValidationError(
                    "Your priority offer only allows you to reserve the quantity offered."
                )

        self._validate_borrowing(
            user_id, borrow_date, slot, return_date, item_count=qty
        )

        item = Equipment.from_dict(self._eq.get(equipment_id))

        if qty > item.available:
            raise OutOfStockError(
                f"Only {item.available} {item.name} left in stock."
            )

        item.take(qty)
        self._eq.update(item.id, item.to_dict())

        self._res.add(
            Reservation(
                0, user_id, equipment_id, qty, slot, borrow_date,
                return_date or borrow_date
            ).to_dict()
        )

        self._fulfill_waitlist(user_id, equipment_id)
        self._process_waitlist(equipment_id)


    WAITLIST_OFFER_HOURS = 24

    def join_waitlist(self, user_id, equipment_id):
        if self._waitlists is None:
            raise ValidationError("The waitlist is not configured.")

        self._process_waitlist(equipment_id)

        item = Equipment.from_dict(self._eq.get(equipment_id))

        if item.available > 0:
            raise ValidationError(
                "This item is currently available. You can reserve it now."
            )

        existing = [
            w for w in self._waitlists.all()
            if w["user_id"] == user_id
            and w["equipment_id"] == equipment_id
            and w["status"] in ("waiting", "offered")
        ]

        if existing:
            raise ValidationError(
                "You are already on the waitlist for this item."
            )

        self._waitlists.add({
            "user_id": user_id,
            "equipment_id": equipment_id,
            "status": "waiting",
            "priority": 0,
            "comment": "",
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "notified_at": "",
            "offered_at": "",
            "offer_expires_at": "",
        })
    
    def _waitlist_user_is_eligible(self, user_id, users_by_id):
        """Check whether a student can currently receive a priority offer."""
        user = users_by_id.get(user_id)

        if not user or user.get("role") != "student":
            return False

        if user.get("blocked", False):
            return False

        if self._penalties and self._penalties.outstanding(user_id):
            return False

        if any(row.get("overdue") for row in self.views(user_id=user_id)):
            return False

        return True

   
    def _process_waitlist(self, equipment_id):
        """Expire old offers and offer available stock to eligible students."""
        if self._waitlists is None:
            return

        now = datetime.now()
        rows = self._waitlists.all()
        users_by_id = {
            user["id"]: user for user in self._users.all()
        }

        # Expire offers that have passed their deadline or whose
        # recipients are no longer eligible.
        for row in rows:
            if (
                row.get("equipment_id") != equipment_id
                or row.get("status") != "offered"
            ):
                continue

            expires_at = row.get("offer_expires_at", "")

            try:
                if not expires_at:
                    expired = True
                else:
                    expiry = datetime.fromisoformat(expires_at)

                    if expiry.tzinfo is not None:
                        expiry = expiry.astimezone().replace(tzinfo=None)

                    expired = expiry <= now

            except (ValueError, TypeError):
                expired = True

            eligible = self._waitlist_user_is_eligible(
                row.get("user_id"), users_by_id
            )

            if expired or not eligible:
                row["status"] = "expired"
                row["expired_at"] = now.isoformat(timespec="seconds")

                if not eligible:
                    row["expiration_reason"] = "student_ineligible"

                self._waitlists.update(row["id"], row)

        # Reload after expired offers have been released.
        rows = self._waitlists.all()

        item = Equipment.from_dict(self._eq.get(equipment_id))

        active_offers = [
            row for row in rows
            if row.get("equipment_id") == equipment_id
            and row.get("status") == "offered"
        ]

        # Each active offer protects one available unit.
        remaining = max(0, item.available - len(active_offers))

        if remaining == 0:
            return

        waiting = sorted(
            (
                row for row in rows
                if row.get("equipment_id") == equipment_id
                and row.get("status") == "waiting"
                and self._waitlist_user_is_eligible(
                    row.get("user_id"), users_by_id
                )
            ),
            key=lambda row: (
                row.get("created_at", ""),
                row.get("id", 0),
            ),
        )

        # Skip ineligible students and offer stock to the next
        # eligible students in their original queue order.
        for row in waiting[:remaining]:
            row["status"] = "offered"
            row["offered_at"] = now.isoformat(timespec="seconds")
            row["offer_expires_at"] = (
                now + timedelta(hours=self.WAITLIST_OFFER_HOURS)
            ).isoformat(timespec="seconds")
            row["notified_at"] = row["offered_at"]

            self._waitlists.update(row["id"], row)

    def _notify_waitlist(self, equipment_id):
        """Process priority offers whenever equipment becomes available."""
        self._process_waitlist(equipment_id)

    def _fulfill_waitlist(self, user_id, equipment_id):
        if self._waitlists is None:
            return

        for row in self._waitlists.all():
            if (
                row.get("user_id") == user_id
                and row.get("equipment_id") == equipment_id
                and row.get("status") == "offered"
            ):
                row["status"] = "fulfilled"
                row["fulfilled_at"] = datetime.now().isoformat(
                    timespec="seconds"
                )
                self._waitlists.update(row["id"], row)


    def waitlist_for(self, user_id):
        if self._waitlists is None:
            return []

        # Refresh priority offers and expire outdated ones.
        for equipment in self.list_equipment():
            self._process_waitlist(equipment.id)

        names = {
            equipment.id: equipment.name
            for equipment in self.list_equipment()
        }

        return [
            dict(w, item=names.get(w["equipment_id"], "Equipment"))
            for w in reversed(self._waitlists.all())
            if w["user_id"] == user_id
        ]

    def admin_waitlists(self):
        if self._waitlists is None: return []   
        names = {e.id: e.name for e in self.list_equipment()}
        users = {u["id"]: u for u in self._users.all()}
        rows = []
        for w in self._waitlists.all():
            u = users.get(w.get("user_id"), {})
            rows.append(dict(w, item=names.get(w.get("equipment_id"), "Equipment"),
                             student=u.get("name", "Unknown"), student_id=u.get("student_id", ""),
                             section=u.get("section", "")))
        return sorted(rows, key=lambda w: (w.get("created_at", ""), w.get("id", 0)))

    def update_waitlist(self, waitlist_id, status=None, comment=None, priority=None):
        if self._waitlists is None: raise ValidationError("The waitlist is not configured.")
        row = self._waitlists.get(waitlist_id)
        if status is not None:
            if status not in ("waiting", "approved", "rejected"):
                raise ValidationError("Invalid waitlist status.")
            row["status"] = status
        if comment is not None: row["comment"] = comment.strip()[:500]
        self._waitlists.update(waitlist_id, row)

    def change_status(self, reservation_id, new_status, user_id=None, note=""):
        res = Reservation.from_dict(self._res.get(reservation_id))
        if user_id is not None and res.user_id != user_id:
            raise AuthError("That reservation isn't yours.")
        item = Equipment.from_dict(self._eq.get(res.equipment_id))
        res.advance(new_status, note)
        if new_status in ("rejected", "cancelled", "returned"):
            item.give_back(res.quantity)    # back on the shelf
        if new_status == "damaged":
            item.mark_damaged(res.quantity)
        elif new_status == "lost":
            item.write_off(res.quantity)
        if new_status in ("damaged", "lost"):
            self._penalties.create(res, item, new_status)
        self._eq.update(item.id, item.to_dict())
        self._res.update(reservation_id, res.to_dict())
        if new_status in ("damaged", "lost"):
            self._save_streak(res.user_id, False)
        elif new_status == "returned":
            kit_id = res.to_dict().get("kit_id")
            if kit_id:
                kit_rows = [r for r in self._res.all() if r.get("kit_id") == kit_id]
                # A composite kit counts as one successful return, not one per component.
                if kit_rows and all(r["status"] == "returned" for r in kit_rows):
                    on_time = all(date.today().isoformat() <= r["return_by"] and not r.get("marked_overdue", False)
                                  for r in kit_rows)
                    self._save_streak(res.user_id, on_time)
            else:
                self._save_streak(res.user_id, date.today().isoformat() <= res.to_dict()["return_by"]
                                  and not res.to_dict().get("marked_overdue", False))
        if new_status in ("rejected", "cancelled", "returned"):
            self._notify_waitlist(item.id)

    def mark_overdue(self, reservation_id, comment=""):
        res = Reservation.from_dict(self._res.get(reservation_id))
        res.mark_overdue(comment)
        self._res.update(reservation_id, res.to_dict())
        item_name = self._eq.get(res.equipment_id)["name"]
        self.set_warning(res.user_id, True, comment.strip() or f"{item_name} was not returned on time.")

    def extend(self, reservation_id, user_id):
        res = Reservation.from_dict(self._res.get(reservation_id))
        if res.user_id != user_id:
            raise AuthError("That reservation isn't yours.")
        res.extend()
        self._res.update(reservation_id, res.to_dict())

    # ---------- read models for pages
    def views(self, user_id=None, status=None, date_from=None, date_to=None, section=None):
        equipment = self.list_equipment()
        names = {e.id: e.name for e in equipment}
        images = {e.id: e.image for e in equipment}
        users = {u["id"]: u for u in self._users.all()}
        rows = []
        for data in reversed(self._res.all()):
            res = Reservation.from_dict(data)
            row = res.to_dict()
            student = users.get(res.user_id, {})
            row.update(item=names.get(res.equipment_id, "Deleted item"), item_image=images.get(res.equipment_id, ""),
                       student_id=student.get("student_id", ""), student=student.get("name", "Unknown"), email=student.get("email", ""),
                       section=student.get("section", ""), overdue=res.is_overdue,
                       fine=res.fine, late_days=res.late_days)
            if user_id and res.user_id != user_id: continue
            if status == "overdue" and not row["overdue"]: continue
            if status and status != "overdue" and row["status"] != status: continue
            if date_from and row["borrow_date"] < date_from: continue
            if date_to and row["borrow_date"] > date_to: continue
            if section and row["section"] != section: continue
            rows.append(row)
        return rows

    def student_stats(self, user_id):
        rows = self.views(user_id=user_id)
        count = Counter(r["status"] for r in rows)
        return {"pending": count["pending"], "approved": count["approved"], "borrowed": count["borrowed"],
                "overdue": sum(r["overdue"] for r in rows),
                "used": len(self._active_reservation_groups(user_id)), "limit": tier_for_streak(self.get_user(user_id).reliability_streak).max_reservations()}

    def admin_stats(self):
        rows, items = self.views(), self.list_equipment()
        return {"pending": [r for r in rows if r["status"] == "pending"],
                "out": sum(r["status"] == "borrowed" for r in rows),
                "overdue": [r for r in rows if r["overdue"]],
                "due_today": [r for r in rows if r["status"] == "borrowed" and r["return_by"] == date.today().isoformat()],
                "in_stock": sum(e.available for e in items), "equipment": items,
                "top": Counter(r["item"] for r in rows).most_common(4)}

    def admin_dashboard_data(self):
        """Real reservation and inventory summaries for the admin dashboard."""
        rows, items = self.views(), self.list_equipment()
        statuses = Counter(r["status"] for r in rows)
        today = date.today()
        months = []
        for offset in range(5, -1, -1):
            month_index = today.month - 1 - offset
            year = today.year + month_index // 12
            month = month_index % 12 + 1
            months.append((year, month))
        trends = []
        for year, month in months:
            count = sum(1 for r in rows if r.get("borrow_date", "").startswith(f"{year:04d}-{month:02d}-"))
            trends.append({"label": date(year, month, 1).strftime("%b %Y"), "count": count})
        inventory = {
            "available": sum(e.available for e in items),
            "damaged": sum(e.damaged for e in items),
            "unavailable": sum(max(0, e.total - e.available - e.damaged) for e in items),
        }
        return {
            "pending": [r for r in rows if r["status"] == "pending"][:8],
            "status_counts": {key: statuses[key] for key in ("pending", "approved", "borrowed", "returned", "damaged", "lost", "rejected", "cancelled")},
            "monthly": trends,
            "inventory": inventory,
            "overdue": [r for r in rows if r["overdue"]][:5],
            "due_today": [r for r in rows if r["status"] == "borrowed" and r["return_by"] == today.isoformat()][:5],
        }

    def superadmin_dashboard_data(self):
        """System-wide account, reservation, inventory and activity summaries."""
        users = self._users.all()
        rows, items = self.views(), self.list_equipment()
        statuses = Counter(r["status"] for r in rows)
        # Count physical units by their equipment condition, not equipment records.
        # This keeps the pie-chart total consistent with the Total units summary.
        conditions = Counter()
        for equipment in items:
            units = max(0, int(equipment.total))
            if units:
                conditions[str(equipment.condition or "Unknown")] += units
        today = date.today()
        months = []
        for offset in range(5, -1, -1):
            month_index = today.month - 1 - offset
            year = today.year + month_index // 12
            month = month_index % 12 + 1
            months.append({
                "label": date(year, month, 1).strftime("%b %Y"),
                "count": sum(1 for r in rows if r.get("borrow_date", "").startswith(f"{year:04d}-{month:02d}-")),
            })
        return {
            "students": sum(u.get("role") == "student" for u in users),
            "admins": sum(u.get("role") == "admin" for u in users),
            "reservations": len(rows),
            "active_reservations": sum(r["status"] in ACTIVE for r in rows),
            "equipment_types": len(items),
            "equipment_units": sum(e.total for e in items),
            "available_units": sum(e.available for e in items),
            "damaged_units": sum(e.damaged for e in items),
            "status_counts": {key: statuses[key] for key in ("pending", "approved", "borrowed", "returned", "damaged", "lost", "rejected", "cancelled")},
            "monthly": months,
            "conditions": dict(conditions),
            "activity": rows[:8],
        }

    def report(self, date_from=None, date_to=None, section=None):
        rows = [r for r in self.views(date_from=date_from, date_to=date_to, section=section)
                if r["status"] not in ("cancelled", "rejected")]
        top, by_day = Counter(), Counter()
        for r in rows:
            top[r["item"]] += r["quantity"]
            by_day[r["borrow_date"]] += 1
        return {"rows": rows, "top": top.most_common(5), "by_day": sorted(by_day.items())}

    # ---------- small validators
    @staticmethod
    def _positive_int(value):
        try:
            number = int(value)
        except (TypeError, ValueError):
            raise ValidationError("Quantity must be a number.")
        if number < 1:
            raise ValidationError("Quantity must be at least 1.")
        return number

    @staticmethod
    def _parse_date(text, label):
        # HTML date inputs must arrive as exactly YYYY-MM-DD. Reject extended
        # years and alternate ISO formats before parsing them.
        import re
        if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            raise ValidationError(f"Choose a valid {label} using a four-digit year.")
        try:
            return date.fromisoformat(text)
        except ValueError:
            raise ValidationError(f"Choose a valid {label}.")

    @staticmethod
    def _condition(value):
        if value not in config.CONDITIONS:
            raise ValidationError("Choose a valid condition.")
        return value

    @staticmethod
    def _price(value):
        try:
            price = float(value or 0)
        except ValueError:
            raise ValidationError("Price must be a number.")
        if price < 0:
            raise ValidationError("Price cannot be negative.")
        return price
