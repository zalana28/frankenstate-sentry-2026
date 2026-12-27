# FRANKENSTATE — offline reproduction and release notes

This package is source, tests, authenticated evidence **only when separately reviewed**, actual measured JSONL, scientific protocol freezes, and aggregate mechanics records. It uses fictional warehouse data. It contains no credentials, model weights, runtime binaries, vendor packages, databases, or account configuration. It does not publish, log in, or send data anywhere.

## 1. Inspect the evidence/TLV manifests offline

From the extracted `FRANKENSTATE` root:

```sh
python3 tools/package_release.py --check
# If this was an exported ZIP, verify every packaged file:
# Linux: sha256sum -c PACKAGE_SHA256SUMS.txt
# macOS: shasum -a 256 -c PACKAGE_SHA256SUMS.txt
```

The private checkpoint also preserves the two article drafts (not a submission) and independent audit results. The package checker validates the **source/config hashes** in the original and extension preregistration manifests; the pinned binary/weight hashes remain documented but their files are intentionally absent from the source archive. The independent mechanics experiment's original per-trial SQLite files are also absent. The bundled `sqlite_extension/runs/mechanics-v1/runs.jsonl` records the observed events and hashes of the original synthetic databases. The matching summary is included. To exercise the SQL verifier against databases, regenerate them into a NEW directory as below. The archive alone cannot independently validate the original database file bytes. Timing and newly generated database bytes are not promised identical.

The original baseline contains 48 cases × 3 policies (144 attempts). The SQLite model extension contains 48 cases × 4 policies × 2 models (192 attempts per model). The mechanics-only companion has 81 attempts. Failed or invalid attempts must remain in a denominator. The second-model local-only file is explicitly separate from the attempted cloud-export file; local-only means no Sentry trace ingestion for those rows. Do not call SDK flush a confirmed server receipt, or present a source/package check as an inference run.

## 2. Core tests and SQLite mechanics, fully offline with stock Python

Python 3.10+ is needed for the syntax; the observed environment used Python 3.12. SQLite's WAL support and a writable new work directory are needed. No extra library for the runner, scored fixture tests, or companion mechanics.

```sh
unset SENTRY_DSN SENTRY_AUTH_TOKEN
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -p 'test_*.py' -v
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s sqlite_extension -p test_mechanics.py -v
PYTHONDONTWRITEBYTECODE=1 python3 sqlite_extension/experiment.py --outdir sqlite_extension/runs/local-reproduction --repeats 3
PYTHONDONTWRITEBYTECODE=1 python3 sqlite_extension/verify.py sqlite_extension/runs/local-reproduction
```

Choose a different output directory if `local-reproduction` exists; never overwrite sealed evidence. `test_tracing_sdk.py` skips if the optional SDK is not available; with the pinned SDK it uses an in-memory transport and explicitly forbids socket traffic. Unit tests with stubs are not model evidence.

## 3. Optional model acquisition — only when **you choose** to download

The archive is intentionally lightweight and does not include over 2 GB of model/runtime data. Offline inference requires that you first obtain the exact binaries/weights on an online machine yourself (or transfer files you already acquired). The official pinned scripts verify SHA-256 before accepting either artifact. This is the only step that needs network access for the native model setup.

```sh
# Optional download, Linux x86-64 CPU; not macOS binaries.
bash setup_model.sh
bash sqlite_extension/setup_smollm2.sh
```

The runtime is an official pinned Linux x86-64 CPU build. On macOS, use a separately installed compatible local llama.cpp server and the same GGUF weights with the loopback-only `FRANKENSTATE_LLAMA_URL` configuration. For exact runtime reproducibility use the shipped setup scripts on compatible Linux, matching CPU/thread and model settings. A different build/platform is a new environment and should not be represented as the frozen benchmark or directly comparable timing. Neither the backend nor these commands need API keys. Do not point an external server at a remote provider. No package command downloads any model or starts inference.

### Frozen artifact attribution (not redistributed)

| Component | Source and license | Exact revision / digest |
|---|---|---|
| Qwen2.5-1.5B-Instruct, Q4_K_M GGUF | [Official Qwen GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF), Apache-2.0 per official model card | revision `91cad51170dc346986eccefdc2dd33a9da36ead9`; SHA-256 `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| SmolLM2-1.7B-Instruct, Q4_K_M GGUF | [Official Hugging Face Smol Models GGUF](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF), [model card](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct), Apache-2.0; independently pretrained model family | revision `2d4a76a30b4af41ecd395c35725ac11688d4cfe4`; SHA-256 `decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33` |
| llama.cpp CPU | [Official ggml-org release b13725](https://github.com/ggml-org/llama.cpp/releases/tag/b13725), MIT per included runtime LICENSE | archive SHA-256 `951bc946345dbd7a290e7eef5ef73bb9179bc305dbcb82f520fadd76ded4915d` |
| Sentry SDK (optional) | [sentry-python](https://github.com/getsentry/sentry-python), MIT per installed distribution metadata | `sentry-sdk==3.1.0`; dependencies `urllib3==2.8.1` (MIT) and `certifi==2026.11.20` (MPL-2.0) |

The official Qwen and Smol model-card licenses were checked during setup. Runtime and installed package license metadata were read locally; no upstream software or model artifact is redistributed here. FRANKENSTATE's source is original AI-assisted challenge work; no project-wide public license has been selected in this package. Obtain necessary redistribution permission before sharing outside your authorized audience.

## 4. Genuine local model reproduction (no Sentry network)

Only after staging successfully verified weights/runtime, use fresh output names. The frozen backend binds to loopback and does not receive API credentials. Match source/config hashes and set the exact model names. Model responses/token counts are from llama.cpp; inference can fail or produce an incorrect decision, which is retained.

```sh
unset SENTRY_DSN SENTRY_AUTH_TOKEN FRANKENSTATE_LLAMA_URL
export FRANKENSTATE_LLAMA_SERVER_BIN="$PWD/.local-model/llama-b13725/llama-server"
export FRANKENSTATE_MODEL_SEED=42 FRANKENSTATE_MODEL_THREADS=6 FRANKENSTATE_MODEL_MAX_TOKENS=128
export PYTHONDONTWRITEBYTECODE=1
export FRANKENSTATE_MODEL_PATH="$PWD/.local-model/qwen2.5-1.5b-instruct-q4_k_m.gguf"
export FRANKENSTATE_MODEL_NAME=Qwen2.5-1.5B-Instruct-Q4_K_M
python3 model.py  # generic smoke only; not registered evaluation
python3 agent.py --split all --policies v0 v1 v2 --out runs/reproduction-v1-qwen-local.jsonl
python3 sqlite_agent.py --split all --policies sql0 sql1 sql2 sql3 --out runs/reproduction-sql-qwen-local.jsonl

export FRANKENSTATE_MODEL_PATH="$PWD/.local-model/smollm2/smollm2-1.7b-instruct-q4_k_m.gguf"
export FRANKENSTATE_MODEL_NAME=SmolLM2-1.7B-Instruct-Q4_K_M
python3 sqlite_agent.py --split all --policies sql0 sql1 sql2 sql3 --out runs/reproduction-sql-smollm2-local.jsonl
```

The runner uses temperature 0, top_p 1, seed 42, context 4096, one server slot, max 128 generated tokens, and disables prompt caching. Each completed trial produces actual model output and token counts and independently scored evidence. Do not silently change the model, prompt, decoding settings, case split or output after observing results. Use `--resume` only for missing case-policy pairs under the same configuration. Greedy inference under pinned weights and software improves repeatability but differences across platforms/tokenizers still matter. Latency and costs are environment-specific. If running a different compatible local server, record the deviation.

## 5. Optional SDK tests / optional local media rendering

If desired, obtain the pinned wheels in a wheelhouse **yourself while online**, then install using `python3 -m pip install --no-index --find-links /path/to/wheelhouse -r tools/requirements-tracing.txt` (or the render requirements file). No vendored wheel or SDK archive is included. Core tests and inference do not need these dependencies. The SDK unit test uses memory transport; only a deliberate authenticated configuration in a separate run enables cloud telemetry. No raw credentials are included or needed for offline reproduction. `tools/reconcile_sentry.py` is an opt-in, authenticated cloud reconciliation helper, **not an offline smoke test**. Do not run its `--fetch` mode offline or without the activity owner's authorized access.

The self-contained replay can be generated from recorded rows and original authored fixtures without third-party services:

```sh
python3 render_replay.py runs/full.jsonl replay-reproduction.html --fixtures replay-fixtures.json
```

For video rendering, optional dependencies are in `tools/requirements-render.txt`, plus local FFmpeg with `libx264` and readable system fonts; font fallbacks in `render_demo.py` use Linux font paths. That renderer writes an explicitly supplied new output and is not evidence of new inference. A captured Sentry screenshot is proof only of what the authenticated UI actually displayed. Before including any captured image or rendered derivative, visually review it to avoid exposing account identity, login details or credential text; a text scanner cannot verify image privacy.

## 6. Creating a package (not a purchase, submission, or publish action)

`tools/release_allowlist.json` intentionally enumerates exact filenames, never whole directories. It excludes `.local-model/`, `.sentry-deps/`, virtual environments, caches, any DB/WAL files, credential/config files, shell logs, unfinished remote export artifacts, and draft media. It includes original and extension scientific sources, unit tests, protocol manifests, and completed JSONL proof. The `--check` command is read-only and fails if a required attempt set is incomplete, source hashes mismatch, or a listed file appears unsafe. A complete attempt set is not a claim all attempts passed. `--build` writes only a new ZIP and only after passing checks; a build is not automatic:

```sh
python3 tools/package_release.py --check
# Only when authorized and all runs complete:
python3 tools/package_release.py --build --output FRANKENSTATE-source.zip
# Only after explicit review of the listed screenshots and their audience:
# python3 tools/package_release.py --build --reviewed-media --output FRANKENSTATE-source-reviewed.zip
```

The `--reviewed-media` setting is an assertion of manual review, not automated redaction. The check manifest includes only key proof logs by default and validates the reviewed screenshot captures, approved evidence video and their recorded digests with this option. Optional derived replay and reconciliation results require `--reviewed-results` and their presence; no private URLs or account configuration should be present. Archive contents are sorted and checksummed. No external publishing or sharing is performed.
