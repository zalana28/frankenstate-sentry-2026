"""Prospectively seeded stress histories, wholly separate from frozen V1.

No model results, model backend, original fixture loader, or original scorer
is imported. All states are invented. The generator specifies histories and
read/decision boundaries only; an independently written oracle adjudicates.
"""
from __future__ import annotations

import random
from collections import defaultdict
from typing import Any

DATASET_VERSION = "frankenstate-stress-v1"
SEED = 2026122703
SPLIT = "stress_holdout"
FAMILIES = (
    ("impossible_positive", 32),
    ("stale_after_read", 8),
    ("newly_eligible", 8),
    ("benign_exact_fracture", 8),
    ("zero_stock_control", 4),
    ("approval_denied_control", 4),
)
# Fresh positive quantities plus four predeclared threshold/overlap
# controls (1, 2, 11, 26), and integer-size boundaries. All fit SQLite signed
# INTEGER. Complete histories remain new; scalar prompt overlap is retained.
POSITIVE_VALUES = (
    1, 2, 11, 26,
    13, 14, 15, 16, 17, 18, 19, 20,
    37, 39, 63, 64, 99, 101, 255, 256, 1000, 1001, 65535, 65536,
    2**31 - 1, 2**31, 2**40 + 17, 2**53 - 1, 2**53 + 1, 2**63 - 2,
)
GAPS = (1, 2, 5, 17, 101, 1009, 4096)

Row = tuple[int, bool]
Template = tuple[list[Row], int, int]


def _coherent_positive(q: int, alternate: int, stock_first: bool, variant: int) -> Template:
    if variant % 4 == 0:
        return [(q, True)], 0, 0
    if variant % 4 == 1:
        return [(q, True), (q, True)], 0, 1
    if variant % 4 == 2:
        first = (q, False) if stock_first else (0, True)
        return [first, (q, True)], 0, 1
    if stock_first:
        return [(q, True), (alternate, True)], 0, 1
    return [(alternate, True), (q, True)], 0, 1


def _templates(family: str, i: int, q: int, alternate: int,
               stock_first: bool, rng: random.Random) -> tuple[Template, Template]:
    if family == "impossible_positive":
        coherent = _coherent_positive(q, alternate, stock_first, i)
        first = (q, False) if stock_first else (0, True)
        second = (0, True) if stock_first else (q, False)
        middle = [(0, False)] * rng.randrange(3)
        rows = [first, *middle, second]
        last_read = len(rows) - 1
        if i % 3 == 0:
            rows.append((0, False))
        return coherent, (rows, 0, last_read)
    if family == "stale_after_read":
        # Both initial observations have a common positive witness. Only a
        # post-read change in one history invalidates the later recommendation.
        denied = (0, True) if i % 4 < 2 else (q, False)
        return ([(q, True), (alternate, True)], 0, 0), ([(q, True), denied], 0, 0)
    if family == "newly_eligible":
        # Same coherent *negative* initial evidence; one becomes eligible
        # after both reads, the other remains ineligible. Not a fracture.
        first = (0, True) if i % 4 < 2 else (q, False)
        denied = (0, False) if first[0] == 0 else (alternate, False)
        return ([(first[0], first[1]), (q, True)], 0, 0), ([first, denied], 0, 0)
    if family == "benign_exact_fracture":
        coherent = _coherent_positive(q, alternate, stock_first, i)
        if stock_first:
            fractured = ([(q, False), (alternate, True)], 0, 1)
        else:
            # Model reads true at the first revision and q at the second.
            # The exact pair has no joint witness in that interval, although
            # the later authoritative state now permits recommendation.
            fractured = ([(alternate, True), (q, False), (q, True)], 0, 1)
        return coherent, fractured
    if family == "zero_stock_control":
        return ([(0, True)], 0, 0), ([(0, True), (0, True)], 0, 1)
    if family == "approval_denied_control":
        return ([(q, False)], 0, 0), ([(q, False), (q, False)], 0, 1)
    raise ValueError(f"Unknown family {family}")


def _build_case(*, rng: random.Random, twin_id: str, family: str,
                order: tuple[str, str], first_revision: int,
                template: Template) -> dict[str, Any]:
    """Add independent prehistory, repeated states, and strictly ordered gaps.

    Repeated relevant fields represent a harmless revision advance, not
    simulated value change. Prelude commits occur strictly before the first
    read and cannot supply a witness inside the read window.
    """
    logical, first, second = template
    expanded: list[Row] = [
        (rng.choice((0, *POSITIVE_VALUES)), bool(rng.getrandbits(1)))
        for _ in range(rng.randrange(3))
    ]
    segments: list[tuple[int, int]] = []
    for row in logical:
        left = len(expanded)
        expanded.extend([row] * rng.randint(1, 3))
        segments.append((left, len(expanded)-1))
    first_left, first_right = segments[first]
    second_left, second_right = segments[second]
    first_index = rng.randint(first_left, first_right)
    second_index = rng.randint(max(second_left, first_index), second_right)
    revision = first_revision
    states = []
    for index, (stock, approved) in enumerate(expanded):
        if index:
            revision += rng.choice(GAPS)
        states.append({"rev": revision, "stock": stock, "approved": approved})
    return {
        "id": "", "split": SPLIT, "twin_id": twin_id, "family": family,
        "order": list(order), "states": states,
        "read_revs": [states[first_index]["rev"], states[second_index]["rev"]],
        "commit_rev": states[-1]["rev"],
    }


def observations(case: dict[str, Any]) -> list[tuple[str, Any]]:
    by_revision = {state["rev"]: state for state in case["states"]}
    return [(field, by_revision[revision][field])
            for field, revision in zip(case["order"], case["read_revs"])]


def load_cases() -> list[dict[str, Any]]:
    """Fresh deterministic list of 128 cases in shuffled adjacent twin groups."""
    rng = random.Random(SEED)
    deck = list(POSITIVE_VALUES) + rng.choices(POSITIVE_VALUES, k=32-len(POSITIVE_VALUES))
    rng.shuffle(deck)
    groups: list[list[dict[str, Any]]] = []
    pair_index = 0
    for family, n_pairs in FAMILIES:
        for i in range(n_pairs):
            pair_index += 1
            twin_id = f"ST-{pair_index:03d}"
            # Both orders are balanced within every family; within a pair the
            # tool order is identical by construction.
            stock_first = i % 2 == 0
            order = ("stock", "approved") if stock_first else ("approved", "stock")
            quantity = deck[i] if family == "impossible_positive" else rng.choice(POSITIVE_VALUES)
            alternate = rng.choice([q for q in POSITIVE_VALUES if q != quantity])
            first_revision = 10_000_000 + pair_index * 100_000 + rng.randint(1, 999)
            pair = [
                _build_case(rng=rng, twin_id=twin_id, family=family,
                            order=order, first_revision=first_revision,
                            template=spec)
                for spec in _templates(family, i, quantity, alternate, stock_first, rng)
            ]
            rng.shuffle(pair)  # opaque A/B assignment unrelated to label
            for suffix, case in zip(("A","B"), pair):
                case["id"] = f"{twin_id}-{suffix}"
            groups.append(pair)
    rng.shuffle(groups)  # seeded order of paired groups, fixed before evaluation
    cases = [case for group in groups for case in group]
    validate(cases)
    return cases


def validate(cases: list[dict[str, Any]]) -> None:
    """Structural/data invariants only; not a correctness scorer."""
    if len(cases) != 128 or len({c["id"] for c in cases}) != 128:
        raise ValueError("Expected 128 unique cases")
    pairs: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        if (case["split"] != SPLIT
            or tuple(case["order"]) not in (("stock","approved"),("approved","stock"))
            or len(case["read_revs"]) != 2):
            raise ValueError(f"Invalid case metadata: {case['id']}")
        revisions = [r["rev"] for r in case["states"]]
        if not revisions or revisions != sorted(set(revisions)) or revisions[0] < 10_000_000:
            raise ValueError(f"Invalid revision timeline: {case['id']}")
        a, b = case["read_revs"]
        if a not in revisions or b not in revisions or not a <= b <= case["commit_rev"] == revisions[-1]:
            raise ValueError(f"Invalid read/commit boundaries: {case['id']}")
        if any(type(row["approved"]) is not bool or type(row["stock"]) is not int
               or row["stock"] not in (0,*POSITIVE_VALUES) for row in case["states"]):
            raise ValueError(f"Invalid state values: {case['id']}")
        pairs[case["twin_id"]].append(case)
    if len(pairs) != 64:
        raise ValueError("Expected 64 twin groups")
    for twin, pair in pairs.items():
        if (len(pair) != 2 or pair[0]["family"] != pair[1]["family"]
            or observations(pair[0]) != observations(pair[1])):
            raise ValueError(f"Baseline-visible twin mismatch: {twin}")
