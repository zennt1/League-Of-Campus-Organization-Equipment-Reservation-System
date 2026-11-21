"""Reservation model. A reservation only moves along the allowed steps below."""
from datetime import date, datetime, timedelta
import config
from exceptions import InvalidTransitionError

# status -> statuses it may change to
TRANSITIONS = {
    "pending": {"approved", "rejected", "cancelled"},
    "approved": {"borrowed", "cancelled"},
    "borrowed": {"returned", "damaged", "lost"},
    "returned": set(), "damaged": set(), "lost": set(), "rejected": set(), "cancelled": set(),
}
ACTIVE = ("pending", "approved", "borrowed")


class Reservation:
    def __init__(self, id, user_id, equipment_id, quantity, slot, borrow_date, return_by,
                 status="pending", note="", extended=False, created_at=None, marked_overdue=False,
                 checked_out_at="", returned_at="", late_fine=0):
        self._id = id
        self._user_id = user_id
        self._equipment_id = equipment_id
        self._quantity = quantity
        self._slot = slot
        self._borrow_date = borrow_date
        self._return_by = return_by
        self._status = status
        self._note = note
        self._extended = extended
        self._marked_overdue = marked_overdue
        self._checked_out_at = checked_out_at
        self._returned_at = returned_at
        self._late_fine = late_fine
        self._created_at = created_at or date.today().isoformat()

    id = property(lambda self: self._id)
    user_id = property(lambda self: self._user_id)
    equipment_id = property(lambda self: self._equipment_id)
    quantity = property(lambda self: self._quantity)
    slot = property(lambda self: self._slot)
    borrow_date = property(lambda self: self._borrow_date)
    status = property(lambda self: self._status)

    @property
    def is_overdue(self):
        late = self._marked_overdue or self._return_by < date.today().isoformat()
        return self._status == "borrowed" and late

    def advance(self, new_status, note=""):
        if new_status not in TRANSITIONS[self._status]:
            raise InvalidTransitionError(f"Cannot change a {self._status} reservation to {new_status}.")
        self._status = new_status
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        if new_status == "borrowed":
            self._checked_out_at = stamp
        elif new_status in ("returned", "damaged", "lost"):
            self._returned_at = stamp
            self._late_fine = self._days_late() * config.LATE_FEE_PER_DAY
        if note.strip():
            self._note = note.strip()

    def mark_overdue(self, comment=""):
        """Staff can mark a borrowed item overdue by hand; the comment is shown to the student."""
        if self._status != "borrowed":
            raise InvalidTransitionError("Only borrowed items can be marked overdue.")
        self._marked_overdue = True
        if comment.strip():
            self._note = comment.strip()

    def _days_late(self):
        """Days past the return date. An item staff marked overdue counts as at least 1 day."""
        days = (date.today() - date.fromisoformat(self._return_by)).days
        return max(days, 1 if self._marked_overdue else 0, 0)

    @property
    def fine(self):
        """Late fee in pesos: grows daily while borrowed, then is fixed when returned."""
        if self._status == "borrowed":
            return self._days_late() * config.LATE_FEE_PER_DAY
        return self._late_fine

    @property
    def late_days(self):
        return round(self.fine / config.LATE_FEE_PER_DAY)

    def cancel_overdue(self):
        if not self._marked_overdue:
            raise InvalidTransitionError("This item isn't marked overdue.")
        self._marked_overdue = False

    def extend(self):
        """Give the student one extra day (once per reservation)."""
        if self._status not in ("approved", "borrowed") or self._extended or self.is_overdue:
            raise InvalidTransitionError("This reservation can't be extended.")
        self._return_by = (date.fromisoformat(self._return_by) + timedelta(days=1)).isoformat()
        self._extended = True

    def to_dict(self):
        return {"id": self._id, "user_id": self._user_id, "equipment_id": self._equipment_id,
                "quantity": self._quantity, "slot": self._slot, "borrow_date": self._borrow_date,
                "return_by": self._return_by, "status": self._status, "note": self._note,
                "extended": self._extended, "created_at": self._created_at,
                "marked_overdue": self._marked_overdue,
                "checked_out_at": self._checked_out_at, "returned_at": self._returned_at, "late_fine": self._late_fine}

    @classmethod
    def from_dict(cls, d):
        return cls(d["id"], d["user_id"], d["equipment_id"], d.get("quantity", 1), d.get("slot", ""),
                   d["borrow_date"], d["return_by"], d["status"], d.get("note", ""),
                   d.get("extended", False), d.get("created_at"), d.get("marked_overdue", False),
                   d.get("checked_out_at", ""), d.get("returned_at", ""), d.get("late_fine", 0))
