"""Synthetic orders whose warehouse keeps changing while the agent works.

Every write is scheduled before the run and never depends on the policy. All
writes have landed by the end of the first model call, so every policy is
scored against the same final row.
"""
from __future__ import annotations

import random

SEED = 20261228
FAMILIES = {
    # name: (eligible at the end, when the write lands)
    "stable_yes": (True, None),
    "stable_no": (False, None),
    "never_joint": (False, "between_reads"),
    "opens_between_reads": (True, "between_reads"),
    "closes_during_model": (False, "during_model"),
    "opens_during_model": (True, "during_model"),
    "harmless_yes": (True, "during_model"),
    "harmless_no": (False, "during_model"),
}


def _rows(family, q, first, variant):
    """Return (starting row, later row or None) as (stock, approved) tuples."""
    no = (0, True) if variant else (q, False)
    if family == "stable_yes":
        return (q, True), None
    if family == "stable_no":
        return no, None
    if family == "never_joint":
        return ((q, False), (0, True)) if first == "stock" else ((0, True), (q, False))
    if family in ("opens_between_reads", "opens_during_model"):
        return no, (q, True)
    if family == "closes_during_model":
        return (q, True), no
    if family == "harmless_yes":
        return (q, True), (q + 3, True)
    if family == "harmless_no":
        return no, ((0, True) if variant else (q + 3, False))
    raise ValueError(family)


def load_cases(split="test"):
    """64 test orders, or 16 development orders with separate quantities."""
    if split not in {"dev", "test"}:
        raise ValueError("unknown split")
    per_cell, base = (4, 201) if split == "test" else (1, 101)
    rng = random.Random(f"{SEED}:{split}")
    quantities = list(range(base, base + 16 * per_cell))
    rng.shuffle(quantities)
    cases = []
    for family, (eligible, slot) in FAMILIES.items():
        for first in ("stock", "approved"):
            for copy in range(per_cell):
                before, after = _rows(family, quantities.pop(), first, copy % 2)
                last = after or before
                assert (last[0] > 0 and last[1]) is eligible
                cases.append({"family": family, "first": first, "start": before,
                              "write": after, "write_slot": slot, "eligible": eligible})
    rng.shuffle(cases)
    for i, case in enumerate(cases, 1):
        case["id"] = f"{'L' if split == 'test' else 'LD'}-{i:02d}"
        case["rev"] = 9000 + i * 10
    return cases
