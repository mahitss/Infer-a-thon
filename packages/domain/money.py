"""Decimal-safe money. No floating-point arithmetic is used."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")


@dataclass(frozen=True)
class Money:
    amount_minor: int
    currency: str = "INR"
    exponent: int = 2

    @classmethod
    def from_string(cls, value: str, currency: str = "INR") -> "Money":
        try:
            dec = Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)
        except (InvalidOperation, ValueError) as exc:
            raise ValueError("invalid money value") from exc
        return cls(int(dec * 100), currency, 2)

    @classmethod
    def zero(cls, currency: str = "INR") -> "Money":
        return cls(0, currency, 2)

    def add(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        return Money(self.amount_minor + other.amount_minor, self.currency, self.exponent)

    def multiply(self, factor: int) -> "Money":
        if type(factor) is not int:
            raise TypeError("quantity must be an integer")
        return Money(self.amount_minor * factor, self.currency, self.exponent)

    def subtract(self, other: "Money") -> "Money":
        self._assert_same_currency(other)
        return Money(self.amount_minor - other.amount_minor, self.currency, self.exponent)

    def _assert_same_currency(self, other: "Money") -> None:
        if self.currency != other.currency or self.exponent != other.exponent:
            raise ValueError("currency mismatch")

    def display(self) -> str:
        sign = "-" if self.amount_minor < 0 else ""
        minor = abs(self.amount_minor)
        return f"{sign}{self.currency} {minor // 100}.{minor % 100:02d}"

    def to_dict(self) -> dict:
        return {"amount_minor": self.amount_minor, "currency": self.currency,
                "exponent": self.exponent, "display": self.display()}

    @classmethod
    def from_dict(cls, data: dict) -> "Money":
        return cls(int(data["amount_minor"]), str(data.get("currency", "INR")),
                   int(data.get("exponent", 2)))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Money) and (self.amount_minor, self.currency) == (other.amount_minor, other.currency)

    def _compare(self, other: "Money") -> int:
        self._assert_same_currency(other)
        return (self.amount_minor > other.amount_minor) - (self.amount_minor < other.amount_minor)

    def __lt__(self, other: "Money") -> bool:
        return self._compare(other) < 0

    def __le__(self, other: "Money") -> bool:
        return self._compare(other) <= 0

    def __gt__(self, other: "Money") -> bool:
        return self._compare(other) > 0

    def __ge__(self, other: "Money") -> bool:
        return self._compare(other) >= 0
