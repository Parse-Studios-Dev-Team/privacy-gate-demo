#!/usr/bin/env python3
"""Unit tests for the demo tokenizer: round-trip, no leakage, stable tokens."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from privacy_gate.mock_model import ask_model
from privacy_gate.tokenizer import Tokenizer, dumps_pretty


SAMPLE_PATH = ROOT / "sample_data" / "transactions.json"


def _load_sample():
    with SAMPLE_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


class TestTokenizer(unittest.TestCase):
    def test_round_trip_structured_data(self):
        raw = _load_sample()
        tokenizer = Tokenizer(bucket_amounts=True)
        tokenized = tokenizer.tokenize_data(raw)
        restored = tokenizer.detokenize_data(tokenized)

        self.assertEqual(len(restored), len(raw))
        for original, back in zip(raw, restored):
            self.assertEqual(back["id"], original["id"])
            self.assertEqual(back["date"], original["date"])
            self.assertEqual(back["account_number"], original["account_number"])
            self.assertEqual(back["account_holder"], original["account_holder"])
            self.assertEqual(back["merchant"], original["merchant"])
            self.assertEqual(back["memo"], original["memo"])
            # Amounts are restored as their canonical two-decimal string, or
            # as the original number's string form stored in the vault.
            self.assertIn(
                str(original["amount"]),
                {str(back["amount"]), str(back["amount"]).replace("$", "")},
            )
            # The canonical numeric value must match.
            self.assertEqual(float(back["amount"]), float(original["amount"]))

    def test_round_trip_model_response(self):
        raw = _load_sample()
        tokenizer = Tokenizer(bucket_amounts=True)
        payload = dumps_pretty(tokenizer.tokenize_data(raw))
        response = ask_model(payload)
        after = tokenizer.detokenize(response)

        for record in raw:
            self.assertIn(record["account_holder"], after)
            self.assertIn(record["merchant"], after)
        # Token prefixes should be gone after detokenization.
        for prefix in ("PERSON_", "MERCHANT_", "AMT_", "ACCT_", "EMAIL_", "PHONE_"):
            self.assertNotIn(prefix, after)

    def test_no_leakage_in_model_payload(self):
        raw = _load_sample()
        tokenizer = Tokenizer(bucket_amounts=True)
        payload = dumps_pretty(tokenizer.tokenize_data(raw))

        forbidden = [
            "Jane Example",
            "John Sample",
            "Alex Demo",
            "0000-1234",
            "0000-5678",
            "9999-0001",
            "jane.example@email.invalid",
            "john.sample@example.test",
            "alex.demo@email.invalid",
            "(555) 010-4422",
            "555-010-8899",
            "(555) 010-8899",
            "555-010-2211",
            "Fictional Coffee Co",
            "Made-Up Market",
            "Pretend Transit",
            "Example Hardware",
            "Placeholder Pharmacy",
            "Demo Utilities",
            "Imaginary Books",
            "Sample Gym",
            "4.75",
            "86.40",
            "2.50",
            "124.99",
            "18.20",
            "142.00",
            "49.00",
        ]
        for value in forbidden:
            with self.subTest(value=value):
                self.assertNotIn(value, payload)

        # The generic helper used by demo.py should agree.
        leaked = [value for value in tokenizer.sensitive_originals() if value.lower() in payload.lower() and not value.startswith(("PERSON_", "ACCT_", "AMT_", "EMAIL_", "PHONE_", "MERCHANT_"))]
        self.assertEqual(leaked, [])

    def test_stable_tokens_for_repeated_values(self):
        raw = _load_sample()
        tokenizer = Tokenizer(bucket_amounts=True)
        tokenized = tokenizer.tokenize_data(raw)

        jane_tokens = {row["account_holder"] for row in tokenized if "PERSON_" in row["account_holder"]}
        # Jane appears in records 1, 2, and 6 — one shared person token.
        jane_rows = [row for row, original in zip(tokenized, raw) if original["account_holder"] == "Jane Example"]
        self.assertEqual(len(jane_rows), 3)
        self.assertEqual({row["account_holder"] for row in jane_rows}, {jane_rows[0]["account_holder"]})

        acct_rows = [row for row, original in zip(tokenized, raw) if original["account_number"] == "0000-1234"]
        self.assertEqual(len(acct_rows), 3)
        self.assertEqual({row["account_number"] for row in acct_rows}, {acct_rows[0]["account_number"]})

        # The same dollar amount on two different records shares one amount token.
        amount_rows = [row for row, original in zip(tokenized, raw) if float(original["amount"]) == 18.20]
        self.assertEqual(len(amount_rows), 2)
        self.assertEqual(amount_rows[0]["amount"], amount_rows[1]["amount"])

        # A second tokenizer instance is independent, but is internally stable too.
        other = Tokenizer(bucket_amounts=True)
        again = other.tokenize_data(raw)
        self.assertEqual(tokenized, again)

    def test_amount_bucketing_display(self):
        tokenizer = Tokenizer(bucket_amounts=True)
        tokenized = tokenizer.tokenize_data(_load_sample())
        # 4.75 belongs in the 0-10 range; 124.99 in the 100-500 range.
        coffee = next(row for row in tokenized if row["id"] == "txn-001")
        hardware = next(row for row in tokenized if row["id"] == "txn-004")
        self.assertIn("(0-10 range)", coffee["amount"])
        self.assertIn("(100-500 range)", hardware["amount"])
        self.assertTrue(coffee["amount"].startswith("AMT_"))
        self.assertTrue(hardware["amount"].startswith("AMT_"))

    def test_detokenize_without_bucketing(self):
        tokenizer = Tokenizer(bucket_amounts=False)
        raw = _load_sample()
        tokenized = tokenizer.tokenize_data(raw)
        coffee = next(row for row in tokenized if row["id"] == "txn-001")
        self.assertEqual(coffee["amount"], "AMT_1")
        self.assertNotIn("range", coffee["amount"])
        restored = tokenizer.detokenize_data(tokenized)
        self.assertEqual(float(restored[0]["amount"]), 4.75)


if __name__ == "__main__":
    unittest.main()
