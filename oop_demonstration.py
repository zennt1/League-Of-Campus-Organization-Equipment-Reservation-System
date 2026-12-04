"""
OOP Demonstration — League of Campus Organization Equipment Reservation System

READ-ONLY: loads existing JSON records and reconstructs model objects.
It does not instantiate JsonStorage or call methods that modify stored data.
Sensitive credentials and security-answer hashes are never displayed.
"""
import json
from pathlib import Path

from models import User, Equipment, Reservation
from models.tiers import (
    Tier, StandardStudent, TrustedCreator, CampusVIP, tier_for_streak
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def load_records(filename):
    path = DATA_DIR / filename
    if not path.exists():
        print(f"[SKIP] {filename} not found.")
        return []
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        print(f"[SKIP] {filename} is not a list of records.")
        return []
    return data


def demonstrate_encapsulation():
    print("\n1. ENCAPSULATION")
    records = load_records("users.json")
    if not records:
        print("No user records available.")
        return
    user = User.from_dict(records[0])
    print(f"User name: {user.name}")
    print(f"Role: {user.role}")
    print(f"Reliability streak: {user.reliability_streak}")
    print("Public properties provide controlled access to internal attributes.")
    print("Password and security hashes are intentionally not displayed.")


def demonstrate_abstraction():
    print("\n2. ABSTRACTION")
    print("Storage is an abstract base class defining all(), get(), add(), update(), delete().")
    print("JsonStorage implements that interface using JSON files.")
    print("This demonstration does not instantiate JsonStorage or write to storage.")


def demonstrate_inheritance_and_polymorphism():
    print("\n3. INHERITANCE AND POLYMORPHISM")
    tiers = [StandardStudent(), TrustedCreator(), CampusVIP()]
    for tier in tiers:
        print(
            f"{tier.name}: reservations={tier.max_reservations()}, "
            f"borrow days={tier.max_borrow_days()}, "
            f"advance booking days={tier.advance_booking_days()}"
        )
    print(f"All tier objects implement Tier: {all(isinstance(t, Tier) for t in tiers)}")
    for streak in (0, 3, 6):
        print(f"Streak {streak} -> {tier_for_streak(streak).name}")


def demonstrate_model_reconstruction():
    print("\n4. OBJECT RECONSTRUCTION FROM EXISTING JSON")
    users = [User.from_dict(r) for r in load_records("users.json")]
    equipment = [Equipment.from_dict(r) for r in load_records("equipment.json")]
    reservations = [Reservation.from_dict(r) for r in load_records("reservations.json")]
    print(f"User objects reconstructed: {len(users)}")
    print(f"Equipment objects reconstructed: {len(equipment)}")
    print(f"Reservation objects reconstructed: {len(reservations)}")
    if equipment:
        item = equipment[0]
        print(f"Example equipment: {item.name} (available={item.available}, total={item.total})")
    if reservations:
        reservation = reservations[0]
        print(
            f"Example reservation: ID={reservation.id}, "
            f"quantity={reservation.quantity}, status={reservation.status}"
        )


def main():
    print("=" * 64)
    print("LCO EQUIPMENT RESERVATION SYSTEM — OOP DEMONSTRATION")
    print("=" * 64)
    demonstrate_encapsulation()
    demonstrate_abstraction()
    demonstrate_inheritance_and_polymorphism()
    demonstrate_model_reconstruction()
    print("\nDEMONSTRATION COMPLETE — NO DATA WAS MODIFIED.")


if __name__ == "__main__":
    main()
