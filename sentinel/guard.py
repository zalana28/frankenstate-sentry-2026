"""Local, inert recommendation receipts for synthetic warehouse and booking cases."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


class ConflictError(ValueError):
    """A case revision or request ID would be reused with incompatible data."""


_SCHEMA = """
CREATE TABLE IF NOT EXISTS ledger (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL CHECK (kind IN ('seed', 'change', 'record')),
    case_id TEXT NOT NULL,
    domain TEXT CHECK (domain IN ('warehouse', 'booking')),
    revision INTEGER CHECK (revision >= 0),
    stock INTEGER CHECK (stock >= 0),
    approved INTEGER CHECK (approved IN (0, 1)),
    request_id TEXT UNIQUE,
    proposal TEXT CHECK (proposal IN ('recommend', 'defer', 'review')),
    verified_revision INTEGER CHECK (verified_revision >= 0),
    UNIQUE (case_id, revision),
    CHECK (
        (kind = 'record' AND request_id IS NOT NULL AND proposal IS NOT NULL
         AND domain IS NULL AND revision IS NULL AND stock IS NULL AND approved IS NULL)
        OR
        (kind <> 'record' AND request_id IS NULL AND proposal IS NULL AND verified_revision IS NULL
         AND domain IS NOT NULL AND revision IS NOT NULL AND stock IS NOT NULL AND approved IS NOT NULL)
    )
);
CREATE TABLE IF NOT EXISTS receipts (
    seq INTEGER PRIMARY KEY REFERENCES ledger(seq),
    request_id TEXT NOT NULL UNIQUE REFERENCES ledger(request_id),
    case_id TEXT NOT NULL,
    domain TEXT NOT NULL,
    proposal TEXT NOT NULL,
    verified_revision INTEGER,
    commit_revision INTEGER NOT NULL,
    stock INTEGER NOT NULL,
    approved INTEGER NOT NULL CHECK (approved IN (0, 1)),
    action TEXT NOT NULL CHECK (action IN ('recommend', 'defer', 'review')),
    reason TEXT NOT NULL,
    FOREIGN KEY (case_id, commit_revision) REFERENCES ledger(case_id, revision)
);
"""


def _id(value):
    if type(value) is not str or not value.strip():
        raise ValueError("expected a nonempty string ID")


def _number(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("expected a nonnegative SQLite integer")


def _validate(row):
    _number(row["stock"])
    if type(row["approved"]) is not int or row["approved"] not in (0, 1):
        raise ValueError("invalid stored permission")
    _number(row["revision"] if "revision" in row.keys() else row["commit_revision"])


def _unpack(row):
    _validate(row)
    return {**dict(row), "approved": bool(row["approved"])}


def _head(db, case_id):
    row = db.execute("""
        SELECT case_id, domain, revision, stock, approved FROM ledger
        WHERE case_id = ? AND revision IS NOT NULL ORDER BY revision DESC LIMIT 1
    """, (case_id,)).fetchone()
    if row is None:
        raise KeyError(case_id)
    return _unpack(row)


def _decide(head, proposal, verified_revision):
    if proposal != "recommend":
        return proposal, "proposal_" + proposal
    if verified_revision is None:
        return "defer", "missing_proof"
    if verified_revision != head["revision"]:
        return "defer", "stale_revision"
    if not head["approved"] or head["stock"] == 0:
        return "defer", "ineligible"
    return "recommend", "verified"


class Guard:
    """Use a dedicated local SQLite file. Each operation owns its connection."""

    def __init__(self, db_path):
        if str(db_path) in ("", ":memory:"):
            raise ValueError("a file-backed SQLite database is required")
        self.path = Path(db_path).resolve()
        with closing(sqlite3.connect(self.path, timeout=10)) as db:
            db.executescript(_SCHEMA)

    @contextmanager
    def _transaction(self, *, write=False):
        with closing(sqlite3.connect(self.path, timeout=10, isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db

    def seed(self, case_id, domain, revision, stock, approved):
        if domain not in ("warehouse", "booking"):
            raise ValueError("unknown domain")
        self._write_state(case_id, domain, revision, stock, approved)

    def change(self, case_id, revision, stock, approved):
        self._write_state(case_id, None, revision, stock, approved)

    def _write_state(self, case_id, domain, revision, stock, approved):
        _id(case_id)
        _number(revision)
        _number(stock)
        if type(approved) is not bool:
            raise ValueError("approval must be a boolean")
        with self._transaction(write=True) as db:
            if domain is None:
                head = _head(db, case_id)
                if revision <= head["revision"]:
                    raise ConflictError("revision must strictly increase")
                domain = head["domain"]
                kind = "change"
            else:
                if db.execute("SELECT 1 FROM ledger WHERE case_id = ?", (case_id,)).fetchone():
                    raise ConflictError("case already seeded")
                kind = "seed"
            cursor = db.execute("""
                INSERT INTO ledger(kind, case_id, domain, revision, stock, approved)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (kind, case_id, domain, revision, stock, approved))
            if cursor.rowcount != 1 or _head(db, case_id) != dict(
                case_id=case_id, domain=domain, revision=revision, stock=stock, approved=approved
            ):
                raise RuntimeError("state write not confirmed")

    def read(self, case_id):
        _id(case_id)
        with self._transaction() as db:
            return _head(db, case_id)

    def record(self, request_id, case_id, proposal, verified_revision):
        """Replays return historical receipts. Only a new request rechecks the head."""
        _id(request_id)
        _id(case_id)
        if proposal not in ("recommend", "defer", "review"):
            raise ValueError("unknown proposal")
        if verified_revision is not None:
            _number(verified_revision)

        with self._transaction(write=True) as db:
            prior = db.execute("SELECT * FROM receipts WHERE request_id = ?", (request_id,)).fetchone()
            if prior:
                if (prior["case_id"], prior["proposal"], prior["verified_revision"]) != (
                    case_id, proposal, verified_revision
                ):
                    raise ConflictError("request ID already used with a different payload")
                if not _audit(db)["ok"]:
                    raise RuntimeError("existing receipt not confirmed")
                return _unpack(prior)

            head = _head(db, case_id)
            action, reason = _decide(head, proposal, verified_revision)
            cursor = db.execute("""
                INSERT INTO ledger(kind, case_id, request_id, proposal, verified_revision)
                VALUES ('record', ?, ?, ?, ?)
            """, (case_id, request_id, proposal, verified_revision))
            if cursor.rowcount != 1:
                raise RuntimeError("event write not confirmed")
            receipt = dict(seq=cursor.lastrowid, request_id=request_id, case_id=case_id,
                           domain=head["domain"], proposal=proposal,
                           verified_revision=verified_revision, commit_revision=head["revision"],
                           stock=head["stock"], approved=head["approved"], action=action, reason=reason)
            cursor = db.execute("""
                INSERT INTO receipts(seq, request_id, case_id, domain, proposal,
                    verified_revision, commit_revision, stock, approved, action, reason)
                VALUES (:seq, :request_id, :case_id, :domain, :proposal,
                    :verified_revision, :commit_revision, :stock, :approved, :action, :reason)
            """, receipt)
            actual = db.execute("SELECT * FROM receipts WHERE seq = ?", (receipt["seq"],)).fetchone()
            if (cursor.rowcount != 1 or actual is None or _unpack(actual) != receipt
                    or not _audit(db)["ok"]):
                raise RuntimeError("receipt write not confirmed")
            return receipt

    def audit(self):
        """Check a single consistent snapshot independently of the writer's decision path."""
        with self._transaction() as db:
            return _audit(db)


def _audit(db):
    errors = []
    heads = {}
    receipts = {row["seq"]: dict(row) for row in db.execute("SELECT * FROM receipts")}
    count = len(receipts)
    events = 0
    for event in db.execute("SELECT * FROM ledger ORDER BY seq"):
        events += 1
        seq, case = event["seq"], event["case_id"]
        if seq != events:
            errors.append(f"event {seq}: ledger sequence gap")
        prior = heads.get(case)
        if event["kind"] != "record":
            try:
                _validate(event)
            except ValueError:
                errors.append(f"event {seq}: invalid state type")
                continue
            if prior is None:
                if event["kind"] != "seed":
                    errors.append(f"event {seq}: no seed")
            elif (event["kind"] != "change" or event["domain"] != prior["domain"]
                  or event["revision"] <= prior["revision"]):
                errors.append(f"event {seq}: invalid history")
            heads[case] = event
            continue

        receipt = receipts.pop(seq, None)
        if receipt is None or prior is None:
            errors.append(f"event {seq}: missing receipt or state")
            continue

        # Rebuild the expected outcome from the preceding ledger state only.
        proposed, proof = event["proposal"], event["verified_revision"]
        eligible = prior["stock"] > 0 and prior["approved"] == 1
        allowed = proof == prior["revision"] and eligible
        if proposed == "recommend":
            action = "recommend" if allowed else "defer"
            if allowed:
                reason = "verified"
            elif proof is None:
                reason = "missing_proof"
            elif prior["revision"] != proof:
                reason = "stale_revision"
            else:
                reason = "ineligible"
        else:
            action = proposed
            reason = {"defer": "proposal_defer", "review": "proposal_review"}[proposed]

        expected = dict(seq=seq, request_id=event["request_id"], case_id=case,
                        domain=prior["domain"], proposal=proposed, verified_revision=proof,
                        commit_revision=prior["revision"], stock=prior["stock"],
                        approved=prior["approved"], action=action, reason=reason)
        for field, value in expected.items():
            if type(receipt[field]) is not type(value) or receipt[field] != value:
                errors.append(f"event {seq}: receipt mismatch in {field}")

    for seq in sorted(receipts):
        errors.append(f"event {seq}: orphan receipt")
    last = db.execute("SELECT seq FROM sqlite_sequence WHERE name = 'ledger'").fetchone()
    if last and last[0] != events:
        errors.append("ledger length mismatch")
    return dict(ok=not errors, receipts=count, events=events, errors=errors)
