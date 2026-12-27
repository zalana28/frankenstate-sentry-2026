# FRANKENSTATE — final release assembly and offline verification

This is the separately gated **final-release workflow**. It does not overwrite the earlier review checkpoint, does not upload, publish or contact Sentry, and does not bundle models, runtime binaries, SDK packages, SQLite databases, credentials, raw auth configuration or process logs. Previous checkpoint identity: SHA-256 `97f66222bf04a9566306dfa860b828a7c54411ebe6ee3e648ed3b8131c6aa5e2`. The original checkpoint remains a separate file and is not nested in the final ZIP.

## Evidence boundaries

- The original registered benchmark and same-case SQLite extension remain distinct datasets; all original run hashes and source/configuration freezes are retained.
- The prospective stress protocol contributes 128 independently generated synthetic histories, 64 twin pairs, 4 policies, 2 local models, **1,024 assigned attempts** only when both runs are complete (512 each). No Sentry DSN, trace IDs, cloud uploads, reconciliation or cloud receipt claims apply to these stress rows. SmolLM2 parity results also remain explicitly local-only.
- `stress_extension/cases.json` contains exact stocks up to SQLite signed-integer boundaries, including `9007199254740993` and `9223372036854775806`. The final checker validates raw and canonical frozen manifest hashes; validates strict Python integers/booleans without float coercion; checks every observed tool/committed writer/witness value against the frozen history. The ZIP contains original JSON/JSONL bytes rather than reserialization. Read/display the values with a lossless integer-aware parser; JavaScript Number is not safe above 2^53. If the reviewed Explorer is included, the final checker parses its embedded JSON, rejects unsafe JavaScript integer literals, compares the embedded stress fixture histories and every one of the 1,024 raw stress records against the exact original data with the documented decimal-string encoding, confirms both raw/audit source digests and rejects incorrect cloud status. That is a payload check; human/browser review of its visual behavior remains separate.
- `stress_extension/PREFREEZE_DRAFT.sha256` documents an earlier planning draft and is not falsely asserted to match later frozen source. The committed fixture source and protocol version history are separately verified against `stress_extension/FIXTURE_SHA256SUMS.txt`, `runs/stress-prebenchmark-manifest.txt` and the stress preregistration checksums.

## Validate an extracted final ZIP offline

From the extracted `FRANKENSTATE` folder, with stock Python 3.10+ (tested 3.12) and no credential environment:

```sh
unset SENTRY_DSN SENTRY_AUTH_TOKEN
# Linux: sha256sum -c PACKAGE_SHA256SUMS.txt
# macOS: shasum -a 256 -c PACKAGE_SHA256SUMS.txt
PYTHONDONTWRITEBYTECODE=1 python3 tools/final_release.py --verify-extracted --reviewed-media --reviewed-results
```

Use the same reviewed flags chosen at build time to check exact packaged paths (omit flags for an unreviewed-media source-only ZIP). The final package verifier never needs the old checkpoint ZIP; that file's identity is checked before assembly and recorded in the allowlist. It checks complete attempt coverage, exact large integer preservation, model/prompt manifest provenance, no-DSN/null trace status and independent audit/source hash linkage; it does not execute new model trials or verify cloud ingestion. The earlier `tools/package_release.py` is the checkpoint build workflow, not a final verifier.

Core tests and the independent original database mechanics verification remain as documented in `tools/OFFLINE_SETUP.md`; use new output directories. For the new prospective stress layer:

```sh
# No actual model inference, no telemetry:
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_final_release_checks.py
PYTHONDONTWRITEBYTECODE=1 python3 audit/verify_combined_semantics.py
PYTHONDONTWRITEBYTECODE=1 python3 test_evidence_explorer.py
# If Node.js is already locally installed, test browser-style DOM rendering without external packages:
node test_evidence_explorer_dom.js
PYTHONDONTWRITEBYTECODE=1 python3 audit/test_stress_runner.py
(cd stress_extension && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_stress_fixtures)
PYTHONDONTWRITEBYTECODE=1 python3 audit/audit_stress.py \
  --raw-sha 9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92 \
  --canonical-sha e5bc3418a147b49087dad43000325ee58327f29fb750930d375bf7d3ab74b70c \
  --manifest-only
PYTHONDONTWRITEBYTECODE=1 python3 audit/audit_stress.py \
  --raw-sha 9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92 \
  --canonical-sha e5bc3418a147b49087dad43000325ee58327f29fb750930d375bf7d3ab74b70c \
  --runs runs/stress-qwen-local.jsonl --model Qwen2.5-1.5B-Instruct-Q4_K_M
PYTHONDONTWRITEBYTECODE=1 python3 audit/audit_stress.py \
  --raw-sha 9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92 \
  --canonical-sha e5bc3418a147b49087dad43000325ee58327f29fb750930d375bf7d3ab74b70c \
  --runs runs/stress-smollm2-local.jsonl --model SmolLM2-1.7B-Instruct-Q4_K_M
```

The supplemental paired analysis has its own source/protocol freeze and checks 512 aligned rows per model against both raw and independent-audit SHA-256. Its whole-twin resampling intervals are descriptive sensitivity ranges, not population confidence intervals. The stress audit inherits a separate frozen independent log/SQL-event/receipt verifier. It may verify run evidence without running an LLM or opening the old temporary SQLite databases. Preserve original logs and independently verified outputs. Failed/invalid attempts are not removed. Test doubles are unit-test evidence only, never model data.

## Optional genuine stress reproduction after intentionally staging pinned models

The official model setup scripts and exact local configuration in `tools/OFFLINE_SETUP.md` remain the authorized model acquisition path. No new download is automatic. On compatible Linux x86-64, after the model files are available and verified, select Qwen then Smol with the exact environmental configuration documented there. Use new output names, not the packaged measured originals. Make sure `SENTRY_DSN` and any auth token are unset. With the correct selected local model:

```sh
# Qwen selected:
python3 audit/stress_runner.py --fixtures stress_extension/cases.json \
  --fixture-sha256 9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92 \
  --expect-model Qwen2.5-1.5B-Instruct-Q4_K_M --out runs/reproduction-stress-qwen-local.jsonl
# Smol selected (set FRANKENSTATE_MODEL_PATH and NAME specifically):
python3 audit/stress_runner.py --fixtures stress_extension/cases.json \
  --fixture-sha256 9ffb51a0fd0a06ffb59320c510a10b08ee839dffa80329a082735e7187489e92 \
  --expect-model SmolLM2-1.7B-Instruct-Q4_K_M --out runs/reproduction-stress-smollm2-local.jsonl
```

Each model runs one full pass over all 512 assigned case-policy pairs. No resume, partial cherry-picking or results-driven prompt changes, and no retries hidden in the denominators. A new run produces new evidence under its own labels; the package does not assert hardware-independent latency.

## Release owner only: create a new final artifact

The current final-release allowlist enumerates source/evidence paths and independently audited raw runs. The final source/archive review requires the final article (`SUBMISSION_FINAL.md`), final README, completed stress outputs, verified independent audits and a frozen `runs/final-release-evidence.sha256` manifest after all referenced artifacts are finalized. The manifest pins exact SHA-256 for those final paths and may also pin explicitly approved media/explorer files.

```sh
python3 tools/final_release.py --check --reviewed-media --reviewed-results
# Only after independent audits, complete counts, final file/privacy review,
# finalized SHA manifest, and explicit release-owner approval:
python3 tools/final_release.py --build --reviewed-media --reviewed-results --output FRANKENSTATE-final.zip
```

Do not make an archive from incomplete stress evidence. The checklist must show both 512-row runs and corresponding 512-row independent audits, exact frozen hashes, no unsupported cloud receipt claims. The `--reviewed-media` flag only asserts manual review of captured screenshots and visual proof for the intended audience; it cannot redact account or login details. The `--reviewed-results` flag adds explicitly listed reviewed standalone exploratory HTML or other optional outputs if present. Preserve high-range stocks in decimal-string/BigInt display. All ZIP bytes are checked against the audited snapshot and a SHA-256 payload manifest; no model artifacts or checkpoint ZIP are included. A final archive is still not a public submission or published project.
