"""Brute-force protection with escalating temporary lockouts."""
import hashlib
import hmac
import math
import random
from datetime import datetime, timedelta

import config
from exceptions import LockedError

MAX_FAILS = 5                 # failed attempts on one account before it locks
IP_MAX_FAILS = 15             # higher limit per address: a school lab shares one IP
BASE_LOCK = 3 * 60            # first lock: 3 minutes, then it doubles each time
MAX_LOCK = 3 * 60 * 60        # never lock longer than 3 hours
CAPTCHA_AFTER = 3             # login asks the math question after this many failures
FAIL_WINDOW = 30 * 60         # failures older than 30 minutes are forgotten
LEVEL_MEMORY = 24 * 60 * 60   # the doubling resets after a day without failures

SECURITY_QUESTIONS = [
    "What was the name of your first pet?",
    "What is the name of your elementary school?",
    "What is your mother's maiden name?",
    "What city or town were you born in?",
    "What was your childhood nickname?",
    "What is the name of your best friend in grade school?",
]


def norm_answer(text):
    """Security answers ignore capitals and extra spaces."""
    return " ".join(str(text or "").lower().split())


def pretty_wait(seconds):
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min {secs} s" if minutes else f"{secs} s"


class LoginGuard:
    """Counts failures per key ('login:<id>', 'reset:<id>', 'ip:<address>') and locks them."""

    def __init__(self, storage):
        self._store = storage

    def _row(self, key):
        return next((r for r in self._store.all() if r["key"] == key), None)

    def _save(self, row):
        self._store.update(row["id"], row) if "id" in row else self._store.add(row)

    def wait(self, *keys):
        """Seconds left on the longest lock among these keys (0 = not locked)."""
        longest, now = 0, datetime.now()
        for key in keys:
            row = self._row(key)
            if row and row["locked_until"]:
                left = (datetime.fromisoformat(row["locked_until"]) - now).total_seconds()
                longest = max(longest, math.ceil(left))
        return max(0, longest)

    def check(self, *keys):
        seconds = self.wait(*keys)
        if seconds:
            raise LockedError(f"Too many failed attempts. Try again in {pretty_wait(seconds)}.")

    def fail(self, key, limit=MAX_FAILS):
        now = datetime.now()
        row = self._row(key) or {"key": key, "fails": 0, "level": 0, "last_fail": "", "locked_until": ""}
        if row["last_fail"]:
            idle = (now - datetime.fromisoformat(row["last_fail"])).total_seconds()
            if idle > FAIL_WINDOW:
                row["fails"] = 0
            if idle > LEVEL_MEMORY:
                row["level"] = 0
        row["last_fail"] = now.isoformat(timespec="seconds")
        row["fails"] += 1
        if row["fails"] >= limit:
            seconds = min(BASE_LOCK * 2 ** row["level"], MAX_LOCK)
            row.update(fails=0, level=row["level"] + 1,
                       locked_until=(now + timedelta(seconds=seconds)).isoformat(timespec="seconds"))
        self._save(row)

    def succeed(self, key):
        row = self._row(key)
        if row:
            self._store.delete(row["id"])

    def attempts_left(self, key, limit=MAX_FAILS):
        row = self._row(key)
        return max(0, limit - (row["fails"] if row else 0))


