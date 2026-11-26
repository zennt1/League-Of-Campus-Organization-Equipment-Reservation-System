"""Equipment model. Stock can only change through take(), give_back() or the total setter."""
from exceptions import OutOfStockError, ValidationError


class Equipment:
    def __init__(self, id, name, category, total, available=None, condition="Good", price=0, icon="📦", damaged=0, image=""):
        self._id = id
        self.name = name
        self.category = category
        self._total = self._check_quantity(total)
        self._available = self._total if available is None else available
        self.condition = condition
        self.price = price
        self.icon = icon  # Retained only to read older JSON records; no longer displayed.
        self.image = image or ""
        self._damaged = damaged

    @property
    def id(self):
        return self._id

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        if not str(value).strip():
            raise ValidationError("Item name is required.")
        self._name = str(value).strip()

    @property
    def total(self):
        return self._total

    @total.setter
    def total(self, value):
        new_total = self._check_quantity(value)
        change = new_total - self._total          # adding stock also adds to what's on the shelf
        self._available = max(0, min(new_total, self._available + change))
        self._total = new_total

    @property
    def available(self):
        return self._available

    def take(self, quantity=1):
        """Units leave the shelf (item checked out)."""
        if self._available < quantity:
            raise OutOfStockError(f"Only {self._available} {self._name} on the shelf right now.")
        self._available -= quantity

    def give_back(self, quantity=1):
        """Units return to the shelf."""
        self._available = min(self._available + quantity, self._total)

    def write_off(self, quantity=1):
        """Lost items are removed from the total."""
        self._total = max(0, self._total - quantity)

    @property
    def damaged(self):
        return self._damaged

    def mark_damaged(self, quantity=1):
        """Damaged units stay off the shelf until staff set them back to Good."""
        self._damaged += quantity
        self.condition = "Needs repair"

    def repair(self):
        self._available = min(self._available + self._damaged, self._total)
        self._damaged = 0
        self.condition = "Good"

    @staticmethod
    def _check_quantity(value):
        try:
            quantity = int(value)
        except (TypeError, ValueError):
            raise ValidationError("Quantity must be a number.")
        if quantity < 0:
            raise ValidationError("Quantity cannot be negative.")
        return quantity

    def to_dict(self):
        return {"id": self._id, "name": self._name, "category": self.category,
                "total": self._total, "available": self._available, "condition": self.condition, "price": self.price,
                "icon": self.icon, "image": self.image, "damaged": self._damaged}

    @classmethod
    def from_dict(cls, data):
        return cls(data["id"], data["name"], data["category"], data["total"], data["available"], data.get("condition", "Good"), data.get("price", 0),
                   data.get("icon", "📦"), data.get("damaged", 0), data.get("image", ""))
