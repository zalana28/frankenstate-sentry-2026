# Independent proof-receipt audit (local, not inference evidence)

Scope: frozen SQLite parity implementation and completed Qwen SQLite trial
records. No runner/model/fixture or empirical record was edited. No LLM,
external target, production action or network telemetry was invoked.

## Reproduction

From the project directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python audit/verify_receipts.py runs/sqlite-full-qwen.jsonl
PYTHONDONTWRITEBYTECODE=1 python audit/test_receipt_controls.py
```

The negative controls use temporary fictional SQLite databases and explicitly
injected model doubles for parser/decision cases. They are not examples of a
live model's performance.

The completed Qwen JSONL SHA-256 at audit time was
`f30e97e27ce08e9c0796292603e26ea12747c3abe48a1078155791613b29b592`.
The SQLite runner SHA-256 remains
`e40ba427332f5ce553ee9e9b13e8cc8d2c4c405107dbb82aa03d76f774bcff31`.

## Findings

- **192/192 complete rows** satisfy the independent verifier: fixture identity,
  independently reconstructed prompt digests, twin prompt identity, SQL-event
  schedule, raw and delivered scores from an independent state-based oracle,
  action/receipt consistency, and proof-witness agreement.
- For Qwen: sql0 28/48 correct (20 unsafe); sql1 30/48 (16 unsafe, 2 explicit
  false refusals); sql2 45/48 (3 unsafe); sql3 raw 45/48 (3 unsafe), delivered
  48/48 (0 unsafe, three vetoes, 25 proof receipts). No invalid outputs in this
  completed file.
- The verifier checks recorded trace IDs are distinct hexadecimal IDs. It
  does not independently authenticate model execution or verify Sentry
  ingestion.
- **14 unittest cases passed.** This includes controls expected to detect
  changed observations, incorrect current eligibility, stale revisions,
  missing/mixed evidence, failed witness insertion, and receipt readback
  mismatch, and tests explicitly documenting limitations below. It is not a
  claim of 14 independently certified security properties.

## Genuine limits

1. The writer inserts the witness and inert receipt inside one SQLite
   transaction; a synthetic witness insertion error rolls back both. An
   induced *post-commit readback mismatch* is detected but the transaction
   already committed. Therefore a failed readback is not proof of rollback.
2. Current helper input is trusted to come from the validated runner. Calling
   it directly with an out-of-contract duplicated observation or stock=True
   when the SQLite stock is 1 is accepted. The actual live row eligibility
   check still prevents an ineligible recommendation, but these are schema
   validation gaps, not evidence of adversarially robust proof handling.
3. The helper persists the caller-supplied evidence digest; it does not
   independently recompute or authenticate it. For all 192 real Qwen rows the
   independent local verifier reconstructed the exact expected digest and
   confirmed the recorded value. A receipt is local transactional evidence,
   not a cryptographic signature or proof against untrusted administrators.
4. A valid receipt is about the current revision at its recording
   transaction. A later writer can change eligibility; this is not a token
   granting future fulfillment. The controlled parity suite deliberately
   schedules no subsequent writer during the decision/mutation boundary. The
   model cannot mutate inventory or perform a real fulfillment.
5. Temporary parity SQLite databases are not retained. JSONL preserves the
   emitted SQL-event ledger, reported readback and proof fields, not a
   separate persistent copy of each original database. This audit verifies
   those records' consistency and runs fresh unit controls; it is not a replay
   of the historical database.

## Potential hardening (proposal only; not implemented or benchmarked)

A separately pre-registered next iteration could strictly reject duplicated
fields and non-integer/boolean alias values or revisions, reconstruct the
canonical evidence digest inside the receipt verifier, enforce schema-based
constraints on proof fields, verify records inside the transaction before
commit, retain an append-only diagnostic database, and expose separate
pre-commit rollback and post-commit verification status. Test against
pre-registered malformed/tampered fixtures before measuring model runs.
Do not relabel the current results as evidence for these proposed changes.
