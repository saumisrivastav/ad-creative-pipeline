"""Checks ad copy against the rules in brand.yml before any picture is paid for."""
from __future__ import annotations

import re

PRICE = re.compile(r"(?:₹|\bRs\.?|\bINR\b|\$|€|£)\s*\d|\b\d+\s*%\s*off\b", re.I)


def check(text, rules):
    why = []
    for word in rules.get("banned_words") or []:
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.I):
            why.append(f"banned wording: {word!r}")
    if rules.get("prices_allowed") is False and PRICE.search(text):
        why.append("a price or discount figure, and prices are switched off")
    offer = re.compile(r"\bfree\b|\bpay for\b|\boff\b(?!-)", re.I)
    allowed = [a.lower() for a in rules.get("allowed_offers") or []]
    if allowed and offer.search(text) and not any(a in text.lower() for a in allowed):
        why.append(f"offer wording is not one of: {'; '.join(rules['allowed_offers'])}")
    return why
