"""Score a month-end reconciliation submission against the private reference."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from decimal import Decimal, InvalidOperation

TABLES = {
    "allocations": (("payment_id", "invoice_id", "amount"), (2,)),
    "invoice_balances": (("invoice_id", "open_balance"), (1,)),
    "exceptions": (("record_type", "record_id", "reason"), ()),
}


def money(value: object) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise TypeError("invalid amount")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid amount") from exc
    if not number.is_finite() or number < 0 or number.as_tuple().exponent < -2:
        raise ValueError("amount must be nonnegative with at most two decimal places")
    return number


def parse_table(text: str, name: str) -> Counter:
    headers, amount_indices = TABLES[name]
    reader = csv.reader(io.StringIO(text), strict=True)
    if tuple(next(reader, [])) != headers:
        raise ValueError(f"invalid {name} header")
    rows = []
    for row in reader:
        if len(row) != len(headers) or any(not field.strip() for field in row):
            raise ValueError(f"invalid {name} row")
        rows.append(
            tuple(money(field) if i in amount_indices else field for i, field in enumerate(row))
        )
    return Counter(rows)


def score_submission(files: dict[str, str], reference: dict) -> dict:
    """Return component and overall scores; malformed submissions score zero."""
    try:
        components = {}
        for name, (_, amount_indices) in TABLES.items():
            actual = parse_table(files[f"{name}.csv"], name)
            expected = Counter(
                tuple(money(value) if i in amount_indices else value for i, value in enumerate(row))
                for row in reference[name]
            )
            matches = sum((actual & expected).values())
            components[name] = 2 * matches / (sum(actual.values()) + sum(expected.values()))

        summary = json.loads(files["summary.json"])
        expected_summary = reference["summary"]
        if not isinstance(summary, dict) or set(summary) != set(expected_summary):
            raise ValueError("invalid summary keys")
        if any(isinstance(value, (str, bool)) for value in summary.values()):
            raise ValueError("summary amounts must be JSON numbers")
        components["summary"] = sum(
            money(summary[key]) == money(value) for key, value in expected_summary.items()
        ) / len(expected_summary)
    except (KeyError, ValueError, TypeError, csv.Error, json.JSONDecodeError):
        return {"score": 0.0, "components": {}}

    score = (
        40 * components["allocations"]
        + 30 * components["invoice_balances"]
        + 20 * components["exceptions"]
        + 10 * components["summary"]
    ) / 100
    return {"score": score, "components": components}
