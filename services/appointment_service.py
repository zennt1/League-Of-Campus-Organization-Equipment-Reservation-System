"""Office appointments: a student on hold picks a day and time to come and settle."""
from datetime import date
import re
import config
from exceptions import ValidationError


class AppointmentService:
    def __init__(self, storage):
        self._store = storage

    def book(self, user_id, day, time):
        if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            raise ValidationError("Choose a valid appointment date using a four-digit year.")
        try:
            when = date.fromisoformat(day)
        except ValueError:
            raise ValidationError("Choose a valid appointment date.")
        if when < date.today():
            raise ValidationError("The appointment date can't be in the past.")
        if time not in config.HOURS:
            raise ValidationError("Choose an appointment time.")
        record = {"user_id": user_id, "date": day, "time": time, "status": "scheduled",
                  "created_on": date.today().isoformat()}
        current = self.next_for(user_id)
        if current:                      # booking again simply changes the appointment
            self._store.update(current["id"], record)
        else:
            self._store.add(record)

    def list_all(self):
        return self._store.all()

    def next_for(self, user_id):
        mine = [a for a in self._store.all() if a["user_id"] == user_id and a["status"] == "scheduled"]
        return mine[-1] if mine else None

    def mark_done(self, user_id):
        for appointment in self._store.all():
            if appointment["user_id"] == user_id and appointment["status"] == "scheduled":
                appointment["status"] = "done"
                self._store.update(appointment["id"], appointment)
