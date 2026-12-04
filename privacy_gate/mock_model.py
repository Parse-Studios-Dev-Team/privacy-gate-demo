"""A stand-in model call that never leaves the machine and never uses an API key.

The function accepts only tokenized text and returns a rule-based answer
that still uses those tokens. A commented placeholder shows where a real
model, such as the xAI Grok API, would plug in.
"""

from __future__ import annotations

import json
from collections import Counter


def ask_model(tokenized_payload: str) -> str:
    """Return a short, tokenized summary of the tokenized payload.

    This function does not make a network call and does not read any
    API key or environment variable.

    To plug in a real model later, for example the xAI Grok API, the
    call site would look something like this (kept here as a comment
    only; this demo does not run it):

        # import os
        # import urllib.request
        #
        # api_key = os.environ["XAI_API_KEY"]  # never hardcode a key
        # request = urllib.request.Request(
        #     "https://api.x.ai/v1/chat/completions",
        #     data=json.dumps({
        #         "model": "grok-4",
        #         "messages": [
        #             {"role": "user", "content": tokenized_payload},
        #         ],
        #     }).encode("utf-8"),
        #     headers={
        #         "Content-Type": "application/json",
        #         "Authorization": f"Bearer {api_key}",
        #     },
        #     method="POST",
        # )
        # # Send *only* the tokenized payload, never the raw records.
        # with urllib.request.urlopen(request) as response:
        #     ...

    The placeholder above is documentation, not live code.
    """
    try:
        records = json.loads(tokenized_payload)
    except json.JSONDecodeError:
        return (
            "I only received tokenized text, but it was not valid JSON, "
            "so I cannot summarize it."
        )

    if not isinstance(records, list):
        records = [records]

    lines: list[str] = []
    holders: Counter[str] = Counter()
    for record in records:
        if not isinstance(record, dict):
            continue
        person = record.get("account_holder", "PERSON_?")
        amount = record.get("amount", "AMT_?")
        merchant = record.get("merchant", "MERCHANT_?")
        lines.append(f"{person} spent {amount} at {merchant}.")
        holders[str(person)] += 1

    if not lines:
        return "No tokenized transactions were present in the payload."

    summary = " ".join(lines)
    if holders:
        frequent = ", ".join(
            f"{name} appears in {count} transaction{'s' if count != 1 else ''}"
            for name, count in holders.most_common()
        )
        summary += f" Activity by account holder: {frequent}."
    return summary
