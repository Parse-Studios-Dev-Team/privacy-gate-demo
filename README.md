# Privacy Gate Demo

A small, self-contained demonstration of a simple pattern: sensitive values in financial records are replaced with stable tokens *before* any text is shown to a language model. The model only ever sees tokens. The original values stay in a local vault and are written back into the model's answer afterward.

This is a simplified demonstration of the approach used in Brandon McGhee's / Parse Studios' financial pipeline work. Every transaction in this repository is obviously fake. The production implementation stays private.

## Why I built this

My budgeting app, No More Regret (NMR), uses MCP servers so my AI accountant, Louis, can connect to it and read and update it directly. Louis is hard on me about my spending — the same way that, when I was a kid, my mom had an accountant who would call her and yell at her for spending money on stupid things.

I'm honestly bad at managing my own money and budget. It's much easier to have an accountant handle it through the MCP-connected tool, and I can just talk to it. That only works if my real financial data stays private, which is why the tokenization pattern in this demo matters: the model sees tokens, not real values.

## About this demo

This repository is a demo for application purposes only. Everything lives in a private repository on Cursor Origin. A lot of the other work is intentionally kept private because I don't want to share it all yet.

## How the pattern works

1. Raw records stay on the local machine.
2. A tokenizer replaces account numbers, names, emails, phone numbers, merchants, and amounts with stable tokens such as `ACCT_1`, `PERSON_1`, or `AMT_4 (100-500 range)`. Repeated values get the same token.
3. Only the tokenized payload is given to the model.
4. The model replies in tokens.
5. A local detokenize step puts the original values back, using the vault that never left this process.

```mermaid
flowchart LR
  A[Raw records<br/>kept local] --> B[Tokenizer<br/>local vault]
  B --> C[Tokenized payload]
  C --> D[Model sees<br/>tokens only]
  D --> E[Tokenized reply]
  E --> F[Detokenize<br/>local vault]
  F --> G[Readable result]
```

Amounts can optionally be shown as a range instead of the exact figure (`AMT_4 (100-500 range)`), so the model can still reason about size without seeing the precise value. The exact amount stays in the local vault and is restored on the way back out.

## What's in this repo

| Path | Role |
| --- | --- |
| `demo.py` | Loads the sample data, prints before / tokenized / model / after, and asserts that no raw sensitive value appears in the model payload |
| `sample_data/transactions.json` | Eight obviously fake transactions |
| `privacy_gate/tokenizer.py` | Reversible tokenizer with a local vault and optional amount bucketing |
| `privacy_gate/mock_model.py` | A rule-based stand-in for a model call — no network, no API keys |
| `tests/test_tokenizer.py` | `unittest` checks for round-trip, no leakage, and stable tokens |
| `LICENSE` | MIT |

The mock model is only a stand-in. A commented placeholder in `privacy_gate/mock_model.py` shows where a real model (for example the xAI Grok API, using an API key from an environment variable) would plug in. This demo does not read that variable and does not make any HTTP request.

## Running the demo

Python 3 is the only requirement. There is nothing to install.

```bash
python demo.py
python -m unittest tests.test_tokenizer -v
```

## Sample run

The output below is the real output of `python demo.py` in this repository:

```
========================================================================
BEFORE (raw records, kept local — never sent to the model)
========================================================================
[
  {
    "id": "txn-001",
    "date": "2026-01-15",
    "account_number": "0000-1234",
    "account_holder": "Jane Example",
    "merchant": "Fictional Coffee Co",
    "amount": "4.75",
    "memo": "Morning latte. Questions to jane.example@email.invalid"
  },
  {
    "id": "txn-002",
    "date": "2026-01-16",
    "account_number": "0000-1234",
    "account_holder": "Jane Example",
    "merchant": "Made-Up Market",
    "amount": "86.40",
    "memo": "Weekly groceries. Call store at (555) 010-4422 if a bag was left behind."
  },
  {
    "id": "txn-003",
    "date": "2026-01-17",
    "account_number": "0000-5678",
    "account_holder": "John Sample",
    "merchant": "Pretend Transit",
    "amount": "2.50",
    "memo": "City bus fare for John Sample"
  },
  {
    "id": "txn-004",
    "date": "2026-01-18",
    "account_number": "0000-5678",
    "account_holder": "John Sample",
    "merchant": "Example Hardware",
    "amount": "124.99",
    "memo": "Replacement hinge. Receipt emailed to john.sample@example.test"
  },
  {
    "id": "txn-005",
    "date": "2026-01-19",
    "account_number": "9999-0001",
    "account_holder": "Alex Demo",
    "merchant": "Placeholder Pharmacy",
    "amount": "18.20",
    "memo": "Vitamins. Refill reminder: 555-010-8899"
  },
  {
    "id": "txn-006",
    "date": "2026-01-20",
    "account_number": "0000-1234",
    "account_holder": "Jane Example",
    "merchant": "Demo Utilities",
    "amount": "142.00",
    "memo": "Electric bill for account 0000-1234"
  },
  {
    "id": "txn-007",
    "date": "2026-01-21",
    "account_number": "9999-0001",
    "account_holder": "Alex Demo",
    "merchant": "Imaginary Books",
    "amount": "18.20",
    "memo": "Paperback order. Support: alex.demo@email.invalid or (555) 010-8899"
  },
  {
    "id": "txn-008",
    "date": "2026-01-22",
    "account_number": "0000-5678",
    "account_holder": "John Sample",
    "merchant": "Sample Gym",
    "amount": "49.00",
    "memo": "Monthly membership. Contact John Sample at 555-010-2211"
  }
]

========================================================================
TOKENIZED PAYLOAD (this is what the model actually receives)
========================================================================
[
  {
    "id": "txn-001",
    "date": "2026-01-15",
    "account_number": "ACCT_1",
    "account_holder": "PERSON_1",
    "merchant": "MERCHANT_1",
    "amount": "AMT_1 (0-10 range)",
    "memo": "Morning latte. Questions to EMAIL_1"
  },
  {
    "id": "txn-002",
    "date": "2026-01-16",
    "account_number": "ACCT_1",
    "account_holder": "PERSON_1",
    "merchant": "MERCHANT_2",
    "amount": "AMT_2 (50-100 range)",
    "memo": "Weekly groceries. Call store at PHONE_1 if a bag was left behind."
  },
  {
    "id": "txn-003",
    "date": "2026-01-17",
    "account_number": "ACCT_2",
    "account_holder": "PERSON_2",
    "merchant": "MERCHANT_3",
    "amount": "AMT_3 (0-10 range)",
    "memo": "City bus fare for PERSON_2"
  },
  {
    "id": "txn-004",
    "date": "2026-01-18",
    "account_number": "ACCT_2",
    "account_holder": "PERSON_2",
    "merchant": "MERCHANT_4",
    "amount": "AMT_4 (100-500 range)",
    "memo": "Replacement hinge. Receipt emailed to EMAIL_2"
  },
  {
    "id": "txn-005",
    "date": "2026-01-19",
    "account_number": "ACCT_3",
    "account_holder": "PERSON_3",
    "merchant": "MERCHANT_5",
    "amount": "AMT_5 (10-50 range)",
    "memo": "Vitamins. Refill reminder: PHONE_2"
  },
  {
    "id": "txn-006",
    "date": "2026-01-20",
    "account_number": "ACCT_1",
    "account_holder": "PERSON_1",
    "merchant": "MERCHANT_6",
    "amount": "AMT_6 (100-500 range)",
    "memo": "Electric bill for account ACCT_1"
  },
  {
    "id": "txn-007",
    "date": "2026-01-21",
    "account_number": "ACCT_3",
    "account_holder": "PERSON_3",
    "merchant": "MERCHANT_7",
    "amount": "AMT_5 (10-50 range)",
    "memo": "Paperback order. Support: EMAIL_3 or PHONE_3"
  },
  {
    "id": "txn-008",
    "date": "2026-01-22",
    "account_number": "ACCT_2",
    "account_holder": "PERSON_2",
    "merchant": "MERCHANT_8",
    "amount": "AMT_7 (10-50 range)",
    "memo": "Monthly membership. Contact PERSON_2 at PHONE_4"
  }
]

Leakage check: no raw sensitive value appears in the model payload.

========================================================================
MODEL RESPONSE (still tokenized)
========================================================================
PERSON_1 spent AMT_1 (0-10 range) at MERCHANT_1. PERSON_1 spent AMT_2 (50-100 range) at MERCHANT_2. PERSON_2 spent AMT_3 (0-10 range) at MERCHANT_3. PERSON_2 spent AMT_4 (100-500 range) at MERCHANT_4. PERSON_3 spent AMT_5 (10-50 range) at MERCHANT_5. PERSON_1 spent AMT_6 (100-500 range) at MERCHANT_6. PERSON_3 spent AMT_5 (10-50 range) at MERCHANT_7. PERSON_2 spent AMT_7 (10-50 range) at MERCHANT_8. Activity by account holder: PERSON_1 appears in 3 transactions, PERSON_2 appears in 3 transactions, PERSON_3 appears in 2 transactions.

========================================================================
AFTER (detokenized locally from the vault)
========================================================================
Jane Example spent 4.75 at Fictional Coffee Co. Jane Example spent 86.40 at Made-Up Market. John Sample spent 2.50 at Pretend Transit. John Sample spent 124.99 at Example Hardware. Alex Demo spent 18.20 at Placeholder Pharmacy. Jane Example spent 142.00 at Demo Utilities. Alex Demo spent 18.20 at Imaginary Books. John Sample spent 49.00 at Sample Gym. Activity by account holder: Jane Example appears in 3 transactions, John Sample appears in 3 transactions, Alex Demo appears in 2 transactions.
```

## What this is not

This is a short illustration, not the production system. It does not encrypt data, it does not talk to a real model, it does not connect to a bank or a live ledger, and it does not implement an MCP server. Please do not treat the tokenizer as ready for real financial data.

## License

MIT. See [LICENSE](LICENSE).
