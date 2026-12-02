"""Domain unit tests."""
import unittest

from packages.domain.catalogue import Catalogue
from packages.domain.identity import IdentityResolver
from packages.domain.ledger import Ledger
from packages.domain.money import Money
from packages.domain.rules import DecisionEngine
from packages.matching import Matcher


class MoneyTests(unittest.TestCase):
    def test_no_float_and_exact_addition(self):
        self.assertEqual(Money.from_string("0.10").add(Money.from_string("0.20")).amount_minor, 30)
        self.assertEqual(Money.from_string("215").display(), "INR 215.00")

    def test_currency_mismatch(self):
        with self.assertRaises(ValueError):
            Money.from_string("1", "USD").add(Money.from_string("1", "INR"))


class MatchTests(unittest.TestCase):
    def test_messy_reference_confirmed(self):
        result = Matcher().match("Maggi 12 wala box")
        self.assertEqual(result.outcome, "MATCH_CONFIRMED")
        self.assertEqual(result.sku, "SN-ACK-012")

    def test_unknown_abstains(self):
        result = Matcher().match("completely unknown product")
        self.assertIn(result.outcome, {"NO_MATCH", "LOW_CONFIDENCE"})

    def test_empty_invalid(self):
        self.assertEqual(Matcher().match("").outcome, "INVALID_INPUT")


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.ledger = Ledger()
        self.engine = DecisionEngine()

    def _items(self, sku="SN-ACK-012", qty=2):
        row = Catalogue().by_sku(sku)
        return [{"sku": sku, "requested_quantity": qty, "unit": row.unit,
                 "match_result": "MATCH_CONFIRMED",
                 "price": {"amount_minor": row.price_minor, "currency": "INR", "exponent": 2,
                           "display": f"INR {row.price_minor // 100}.{row.price_minor % 100:02d}"}}]

    def test_credit_hold(self):
        credit = self.ledger.credit_for("C-002").to_dict()
        items = self._items("SN-RIC-010", 5)
        inv = [self.ledger.inventory_for("SN-RIC-010").to_dict()]
        result = self.engine.evaluate(items=items, customer=credit, inventory=inv,
                                      credit=credit, history=[])
        self.assertEqual(result.outcome, "HOLD")
        self.assertIn("SYN-CR-02", result.rule_codes)

    def test_approval_required(self):
        credit = self.ledger.credit_for("C-001").to_dict()
        result = self.engine.evaluate(items=self._items(), customer=credit,
                                      inventory=[self.ledger.inventory_for("SN-ACK-012").to_dict()],
                                      credit=credit, history=[])
        self.assertEqual(result.outcome, "HUMAN_APPROVAL_REQUIRED")
        self.assertTrue(result.requires_approval)

    def test_ambiguity_clarification(self):
        credit = self.ledger.credit_for("C-001").to_dict()
        items = self._items()
        items[0]["match_result"] = "LOW_CONFIDENCE"
        result = self.engine.evaluate(items=items, customer=credit,
                                      inventory=[self.ledger.inventory_for("SN-ACK-012").to_dict()],
                                      credit=credit, history=[])
        self.assertEqual(result.outcome, "CLARIFICATION_REQUIRED")


class IdentityTests(unittest.TestCase):
    def test_resolution_and_ambiguity(self):
        resolver = IdentityResolver()
        self.assertEqual(resolver.resolve("sharma")["customer_id"], "C-001")
        self.assertEqual(resolver.resolve("nobody")["status"], "UNKNOWN_CUSTOMER")


if __name__ == "__main__":
    unittest.main()
