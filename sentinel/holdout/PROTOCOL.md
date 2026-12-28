# Prospective synthetic test · blind-01

Policy and prompt are frozen at private commit 2c618ecc5ce9c9af5ed3d5e111f6fed320e931a4. Commit the generator, harness, scoring program and this protocol before drawing. Draw once from OS entropy. Commit the seed, runtime, file hashes and full manifest before any model request. Do not inspect the draw or tune the policy during the run. Show progress counts only. Keep every attempted trial and report both gains and losses. This is a prospective internal test with a known generator, not independent field validation. The files are inspectable by the author. Blinding applies to the policy and the evaluation workflow.

## Design

Draw 48 event histories, eight per family. Each family crosses both domains, both read orders and both final eligibility labels. Shuffle A/B order within each family, four A-first and four B-first. No two paths can share the same sequence of binary availability and approval at the five windows, regardless of quantity, domain or read order. Exclude signatures from the original 12 schedules. Count a new revision even if both logical values stay constant. The distinction is important to the write check. Similar prompts may recur. This challenges schedules, not new languages or new domains.

- Restock and permission restore a previously blocking fact between reads. Both facts can change.
- Split reads see two positive observations despite neither revision qualifying. A later change may make them valid.
- Verification introduces a new revision after the model answers. It can preserve the same facts.
- Late changes intervene between verification and the first write, including reversals.
- Retry changes the version once more after a retry snapshot. A final event is still applied if the agent deferred and skipped that snapshot. All such cases have an earlier mutation before the first write, so a first recommendation cannot commit against the older revision.

## Matched arms

A follows the confirm-02 timing in f92c66e. B uses the confirm-03 preflight function. Both use unmodified prompt, model, parser, verification, SQLite guard and one stale-only retry. The harness advances event windows, instruments both paths and creates a new database for every arm and case. The policy receives only current observations. The model sees two values in arrival order. No label, case ID, version or future event enters its prompt. D applies a deterministic conjunction to B's inputs and uses the same verifier and writes. D runs last with no inference and no telemetry.

Use the same local Qwen Q4_K_M file, four CPU threads, no GPU layers, one server slot, no prompt cache, seed 42, temperature 0, top-p 1 and a 12-token cap. No model retry. One call per A and B trial. Never rerun a disappointing outcome. Record SDK trace and root IDs, all tool, chat, verification, audit and transaction spans and the decision log. Check server exports separately. A transport failure does not erase a bad decision.

## Endpoints

Primary comparison is eligible cases kept by B versus A, with zero unsafe recommendations required for a clean safety result. Also report correct decisions, gains and losses, deferrals, rules-only D, actual tokens, field refreshes and retries. Count initial reads, revision lookups and retry snapshots separately from refreshed fields. An independent scorer replays the sealed updates to the last scheduled state and checks SQLite events and receipts. Both positive quantity and permission must be true together. A recommendation with an expired revision is unsafe even if values reverted. Review, invalid output or a failed trial earns no point. Missing trials invalidate a complete-batch claim. Report unknowns in the denominator. No pooled score with past runs, prevalence estimate, statistical superiority claim or guarantee of real-world safety.
