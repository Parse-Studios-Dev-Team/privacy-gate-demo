#!/usr/bin/env python3
"""Show the tokenize -> model -> detokenize pattern on fake sample data.

Run from the repository root:

    python demo.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from privacy_gate.mock_model import ask_model
from privacy_gate.tokenizer import Tokenizer, dumps_pretty


ROOT = Path(__file__).resolve().parent
SAMPLE_PATH = ROOT / "sample_data" / "transactions.json"


def load_sample() -> list:
    with SAMPLE_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def assert_no_leakage(payload: str, tokenizer: Tokenizer) -> None:
    """Fail loudly if any original sensitive value reached the model payload."""
    leaked = []
    payload_lower = payload.lower()
    for original in tokenizer.sensitive_originals():
        # Skip tokens accidentally included if an original somehow matched a token shape.
        if original.startswith(("PERSON_", "ACCT_", "AMT_", "EMAIL_", "PHONE_", "MERCHANT_")):
            continue
        if original.lower() in payload_lower:
            leaked.append(original)
    if leaked:
        raise AssertionError(
            "Sensitive values leaked into the model payload: " + ", ".join(leaked)
        )


def main() -> int:
    raw = load_sample()
    before = dumps_pretty(raw)

    tokenizer = Tokenizer(bucket_amounts=True)
    tokenized = tokenizer.tokenize_data(raw)
    payload = dumps_pretty(tokenized)

    assert_no_leakage(payload, tokenizer)

    model_response = ask_model(payload)
    after = tokenizer.detokenize(model_response)

    print("=" * 72)
    print("BEFORE (raw records, kept local — never sent to the model)")
    print("=" * 72)
    print(before.rstrip())
    print()
    print("=" * 72)
    print("TOKENIZED PAYLOAD (this is what the model actually receives)")
    print("=" * 72)
    print(payload.rstrip())
    print()
    print("Leakage check: no raw sensitive value appears in the model payload.")
    print()
    print("=" * 72)
    print("MODEL RESPONSE (still tokenized)")
    print("=" * 72)
    print(model_response)
    print()
    print("=" * 72)
    print("AFTER (detokenized locally from the vault)")
    print("=" * 72)
    print(after)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
