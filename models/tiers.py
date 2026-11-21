"""Reliability tiers: an abstract policy with polymorphic student benefits."""
from abc import ABC, abstractmethod


class Tier(ABC):
    name = ""
    minimum_streak = 0

    @abstractmethod
    def max_reservations(self):
        raise NotImplementedError

    @abstractmethod
    def max_borrow_days(self):
        raise NotImplementedError

    @abstractmethod
    def advance_booking_days(self):
        raise NotImplementedError

    def to_dict(self):
        return {"name": self.name, "minimum_streak": self.minimum_streak,
                "max_reservations": self.max_reservations(),
                "max_borrow_days": self.max_borrow_days(),
                "advance_booking_days": self.advance_booking_days()}


class StandardStudent(Tier):
    name, minimum_streak = "Standard Student", 0
    def max_reservations(self): return 2
    def max_borrow_days(self): return 0
    def advance_booking_days(self): return 3


class TrustedCreator(Tier):
    name, minimum_streak = "Consistent Borrower", 3
    def max_reservations(self): return 2
    def max_borrow_days(self): return 1
    def advance_booking_days(self): return 5


class CampusVIP(Tier):
    name, minimum_streak = "Ultimate Borrower", 6
    def max_reservations(self): return 3
    def max_borrow_days(self): return 2
    def advance_booking_days(self): return 7


def tier_for_streak(streak):
    if streak >= 6:
        return CampusVIP()
    if streak >= 3:
        return TrustedCreator()
    return StandardStudent()


def tier_ladder():
    return [StandardStudent().to_dict(), TrustedCreator().to_dict(), CampusVIP().to_dict()]
