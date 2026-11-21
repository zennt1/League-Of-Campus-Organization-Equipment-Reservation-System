"""Penalties for damaged or lost items. They are settled in person at the LCO office."""
from datetime import datetime
import config


class PenaltyService:
    def __init__(self, storage):
        self._store = storage

    def create(self, reservation, item, kind):
        rate = 1 if kind == "lost" else config.DAMAGE_RATE
        self._store.add({
            "user_id": reservation.user_id, "reservation_id": reservation.id, "item": item.name,
            "quantity": reservation.quantity, "kind": kind,
            "amount": round(item.price * reservation.quantity * rate, 2), "status": "unsettled",
            "created_on": datetime.now().strftime("%Y-%m-%d"), "resolved_on": ""})

    def outstanding(self, user_id):
        return next((p for p in self._store.all() if p["user_id"] == user_id and p["status"] == "unsettled"), None)

    def list_all(self):
        return self._store.all()

    def settle(self, user_id):
        for penalty in self._store.all():
            if penalty["user_id"] == user_id and penalty["status"] == "unsettled":
                penalty.update(status="settled", resolved_on=datetime.now().strftime("%Y-%m-%d %H:%M"))
                self._store.update(penalty["id"], penalty)
