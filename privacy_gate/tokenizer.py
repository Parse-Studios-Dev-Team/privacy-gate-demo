"""Reversible local tokenizer for clearly-fake demo transaction data.

Sensitive values are replaced with stable tokens such as PERSON_1 or AMT_2.
The mapping is kept in an in-memory vault that never leaves this process.
This is a generic illustration of the pattern, not a production system.
"""

from __future__ import annotations

import json
import re
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Any


# Field names in the sample records that hold a single sensitive value.
_KIND_BY_FIELD = {
    "account_number": "ACCT",
    "account_holder": "PERSON",
    "name": "PERSON",
    "merchant": "MERCHANT",
    "amount": "AMT",
    "email": "EMAIL",
    "phone": "PHONE",
}

# Free-text fields that may embed several kinds of sensitive values.
_TEXT_FIELDS = frozenset({"memo", "note", "description"})

# Fields that are not treated as sensitive in this demo.
_PASSTHROUGH_FIELDS = frozenset({"id", "date"})

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+1[\s.\-]?)?(?:\(?\d{3}\)?[\s.\-]?)\d{3}[\s.\-]?\d{4}(?!\d)"
)
_ACCOUNT_RE = re.compile(r"\b\d{4}-\d{4}\b")
_AMOUNT_RE = re.compile(r"\$\d+(?:\.\d{2})?")

# Upper bounds (exclusive) for optional amount bucketing, in dollars.
_AMOUNT_BUCKETS = (
    (Decimal("10"), "0-10 range"),
    (Decimal("50"), "10-50 range"),
    (Decimal("100"), "50-100 range"),
    (Decimal("500"), "100-500 range"),
    (Decimal("1000"), "500-1000 range"),
)


def _canonical_amount(value: Any) -> str:
    """Normalize an amount to a two-decimal-place string, e.g. '18.20'."""
    if isinstance(value, str):
        text = value.strip().lstrip("$").replace(",", "")
    else:
        text = str(value)
    quantized = Decimal(text).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return format(quantized, "f")


def _bucket_label(amount_text: str) -> str:
    amount = Decimal(amount_text)
    for upper, label in _AMOUNT_BUCKETS:
        if amount < upper:
            return label
    return "1000+ range"


class Tokenizer:
    """Replace sensitive values with stable tokens, and put them back later.

    The vault maps each token (for example ``PERSON_1``) to the original
    value. Assignment is consistent: the same value always gets the same
    token for the life of this instance. Nothing in the vault is written
    to disk or sent to the model.
    """

    def __init__(self, bucket_amounts: bool = True) -> None:
        self.bucket_amounts = bucket_amounts
        self._vault: dict[str, Any] = {}
        self._origin_to_token: dict[tuple[str, str], str] = {}
        self._counters: dict[str, int] = {}
        # Display form for amounts when bucketing is on, e.g. "AMT_3 (100-500 range)".
        self._display: dict[str, str] = {}

    @property
    def vault(self) -> dict[str, Any]:
        """A shallow copy of the local token-to-original mapping."""
        return dict(self._vault)

    def tokenize_data(self, data: Any) -> Any:
        """Return a tokenized deep copy of a JSON-like structure."""
        # Register structured values first so free-text fields can reuse them.
        self._register_from(data)
        return self._transform(deepcopy(data), detok=False)

    def detokenize_data(self, data: Any) -> Any:
        """Return a deep copy with tokens replaced by their original values."""
        return self._transform(deepcopy(data), detok=True)

    def tokenize_text(self, text: str) -> str:
        """Replace sensitive values in a string with tokens."""
        if not text:
            return text

        # Longest known originals first, so "Jane Example" beats a shorter overlap.
        known = sorted(
            (
                (origin, self._display_token(token))
                for (kind, origin), token in self._origin_to_token.items()
                if kind != "AMT"
            ),
            key=lambda item: len(item[0]),
            reverse=True,
        )
        result = text
        for origin, token in known:
            result = result.replace(origin, token)

        def _email(match: re.Match[str]) -> str:
            return self._token_for("EMAIL", match.group(0))

        def _phone(match: re.Match[str]) -> str:
            return self._token_for("PHONE", match.group(0))

        def _account(match: re.Match[str]) -> str:
            return self._token_for("ACCT", match.group(0))

        def _amount(match: re.Match[str]) -> str:
            raw = match.group(0)
            canonical = _canonical_amount(raw)
            return self._token_for("AMT", canonical, original=raw)

        result = _EMAIL_RE.sub(_email, result)
        result = _PHONE_RE.sub(_phone, result)
        result = _ACCOUNT_RE.sub(_account, result)
        result = _AMOUNT_RE.sub(_amount, result)
        return result

    def detokenize(self, text: str) -> str:
        """Replace tokens in a string with the original values from the vault."""
        if not text:
            return text
        result = text
        # Longer display forms and higher-numbered tokens first
        # (AMT_10 before AMT_1, and "AMT_1 (0-10 range)" before "AMT_1").
        items = []
        for token, original in self._vault.items():
            display = self._display.get(token, token)
            rendered = original if isinstance(original, str) else str(original)
            items.append((display, rendered))
            if display != token:
                items.append((token, rendered))
        items.sort(key=lambda item: len(item[0]), reverse=True)
        for needle, replacement in items:
            result = result.replace(needle, replacement)
        return result

    def sensitive_originals(self) -> list[str]:
        """Original sensitive strings that must not appear in a model payload."""
        values: list[str] = []
        for original in self._vault.values():
            if isinstance(original, str):
                values.append(original)
                if original.startswith("$"):
                    values.append(original[1:])
            else:
                values.append(str(original))
        # Also include canonical amount forms and known origins.
        for (kind, origin), _token in self._origin_to_token.items():
            values.append(origin)
        # Unique, longest first, skip empties.
        unique = sorted({v for v in values if v}, key=len, reverse=True)
        return unique

    def _register_from(self, node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                self._register_from(item)
            return
        if not isinstance(node, dict):
            return
        for key, value in node.items():
            kind = _KIND_BY_FIELD.get(key)
            if kind == "AMT":
                canonical = _canonical_amount(value)
                self._token_for("AMT", canonical, original=value)
            elif kind:
                self._token_for(kind, str(value))
            elif key in _TEXT_FIELDS and isinstance(value, str):
                # Pre-scan so later replacements in other records stay stable.
                self.tokenize_text(value)
            elif isinstance(value, (dict, list)):
                self._register_from(value)

    def _transform(self, node: Any, *, detok: bool) -> Any:
        if isinstance(node, list):
            return [self._transform(item, detok=detok) for item in node]
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                kind = _KIND_BY_FIELD.get(key)
                if kind and not isinstance(value, (dict, list)):
                    out[key] = (
                        self.detokenize(str(value))
                        if detok
                        else self._replace_field(kind, value)
                    )
                elif key in _TEXT_FIELDS and isinstance(value, str):
                    out[key] = self.detokenize(value) if detok else self.tokenize_text(value)
                elif isinstance(value, (dict, list)):
                    out[key] = self._transform(value, detok=detok)
                else:
                    out[key] = value
            return out
        if isinstance(node, str):
            return self.detokenize(node) if detok else self.tokenize_text(node)
        return node

    def _replace_field(self, kind: str, value: Any) -> str:
        if kind == "AMT":
            canonical = _canonical_amount(value)
            return self._token_for("AMT", canonical, original=value)
        return self._token_for(kind, str(value))

    def _token_for(self, kind: str, canonical: str, original: Any | None = None) -> str:
        key = (kind, canonical)
        if key in self._origin_to_token:
            token = self._origin_to_token[key]
            return self._display.get(token, token)
        next_n = self._counters.get(kind, 0) + 1
        self._counters[kind] = next_n
        token = f"{kind}_{next_n}"
        # Amounts are stored in canonical two-decimal form so detokenize
        # keeps cents visible without changing the value.
        stored = canonical if kind == "AMT" else (original if original is not None else canonical)
        self._vault[token] = stored
        self._origin_to_token[key] = token
        if kind == "AMT" and self.bucket_amounts:
            self._display[token] = f"{token} ({_bucket_label(canonical)})"
        else:
            self._display[token] = token
        return self._display[token]

    def _display_token(self, token: str) -> str:
        return self._display.get(token, token)


def dumps_pretty(data: Any) -> str:
    """Stable, readable JSON for demo output."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
