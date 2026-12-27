# Independent recount of the original 48 orders

Run these commands at the repository root with Python 3.10+ and the bundled evidence, including the private exports. The telemetry tests additionally use `sentry-sdk==3.1.0` in memory.

```sh
python3 -B sentinel/independent.py
python3 -B -m unittest sentinel.test_independent sentinel.test_research sentinel.test_guard sentinel.test_telemetry
```

[The checker](independent.py) joins three column selections by full trace and span ID, verifies their digests and shared columns, and checks the direct parents. They cover **720 spans on 144 traces with 576 parent links**. Each policy ran on the same 48 synthetic orders. Correct counts were 28, 30 and 45 for v0, v1 and v2. Unsafe counts were 20, 16 and 3.

The checker uses neither the research module nor the decisions CSV. It computes warnings from v0 alone. It reconstructs the query order from missing fields, checks both orders against the scheduled fixture history, then compares saved decisions, query IDs, evaluator values and metrics. It reads no account data and sends nothing.

| Fixed revision comparison | Extra fields |
| --- | ---: |
| Read both fields on every order | 96 |
| Refresh each stale field | 47 |
| Stop at the first decisive answer, either fixed order | 36 |

Fourteen orders needed no new facts, 32 needed one and two needed both. The 36 reads classify **all 48**. A verifier checking only the 42 recommendations would spend 35 stock-first reads because it skips one unresolved defer. That answers a different question from the hindsight minimum for classifying every order. Field counts exclude revision and transaction checks.

**Control for warning bias.** Flagging all recommendations also finds 20 of 20 unsafe outcomes. Requiring proof reduces false alarms from 22 to 14. Complete detection follows from trustworthy current facts and a fixed eligibility rule. A later change can invalidate a previously supported recommendation. The paired pilot deliberately tests that limit.

[Mutation tests](test_independent.py) change exported rows, a saved query ID, SQLite state and receipt writes, and SDK metadata. The pilot measured manually instrumented spans. The additional filter for unrelated SDK spans was added afterward and tested in memory. The recount and local tests cannot authenticate the original service, confirm live ingestion or estimate production performance.
